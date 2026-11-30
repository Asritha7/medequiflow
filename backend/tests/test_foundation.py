from collections import Counter
from datetime import timedelta

import pytest
from pydantic import ValidationError

from medequiflow.models import Batch, Consumption, EVENTS, SKU
from medequiflow.synthetic import OUTPUT, generate
from medequiflow.validation import batch_eligible, digest, load_dataset, validate


@pytest.fixture(scope="module")
def data():
    return load_dataset(OUTPUT)


def test_reproducible_artifact(data):
    rebuilt = generate()
    assert rebuilt.model_dump_json(indent=2) + "\n" == OUTPUT.read_text()
    assert rebuilt.snapshot_hash == data.snapshot_hash
    assert generate(1001).snapshot_hash != data.snapshot_hash


def test_partition(data):
    with pytest.raises(ValueError, match="seed outside assigned split"):
        generate(seed=9000, split="development")
    with pytest.raises(ValueError, match="seed outside assigned split"):
        generate(seed=1000, split="held_out")
    assert data.snapshot.split == "development"


def test_dimensions_and_observations(data):
    s = data.snapshot
    assert (len(s.facilities), len(s.skus), len(s.batches), len(s.inventory)) == (12, 20, 480, 480)
    assert set(Counter((r.facility, r.sku) for r in s.history).values()) == {90}
    assert len(s.history) == 21600 and len(s.demand) == 240
    assert all(len(r.units) == 7 for r in s.demand)
    assert tuple(s.events) == EVENTS
    assert any(r.state == "missing" and r.quantity is None for r in s.history)
    assert any(r.state == "observed" and r.quantity == 0 for r in s.history)
    assert any(r.state == "stockout" and r.quantity == 0 for r in s.history)


@pytest.mark.parametrize("patch", [{"quantity": -1}, {"quantity": True}, {"quantity": "4"},
                                   {"state": "missing", "quantity": 0}, {"quantity": None},
                                   {"unknown": True}])
def test_strict_history(data, patch):
    row = data.snapshot.history[0].model_dump() | {"state": "observed", "quantity": 2} | patch
    with pytest.raises(ValidationError):
        Consumption(**row)


@pytest.mark.parametrize("field", ["controlled", "temperature_sensitive"])
def test_product_exclusions(data, field):
    with pytest.raises(ValidationError):
        SKU(**(data.snapshot.skus[0].model_dump() | {field: True}))


def test_requires_eligibility(data):
    batch = data.snapshot.batches[0].model_dump()
    del batch["status"]
    with pytest.raises(ValidationError):
        Batch(**batch)


@pytest.mark.parametrize(("mutation", "message"), [
    ("stale", "stale or future"), ("future", "stale or future"), ("foreign", "inventory reference"),
    ("duplicate", "duplicate"), ("receipt", "receipt reference"), ("gap", "incomplete daily"),
    ("date", "invalid history key"), ("route", "invalid route"), ("order", "event order"),
    ("closure", "unknown route closure"), ("delay", "unknown delayed"), ("override", "unknown demand"),
])
def test_independent_rejections(data, mutation, message):
    # Re-sign structurally valid but inconsistent input to reach the relational checks.
    broken = data.model_copy(deep=True)
    s = broken.snapshot
    match mutation:
        case "stale": s.inventory[0].as_of -= timedelta(days=s.max_age_days + 1)
        case "future": s.inventory[0].as_of += timedelta(days=1)
        case "foreign": s.inventory[0].batch = "unknown"
        case "duplicate": s.inventory.append(s.inventory[0])
        case "receipt": s.receipts[0].sku = "S02"
        case "gap": s.history.pop()
        case "date": s.history[0].day = s.reference_date
        case "route": s.routes[0].destination = s.routes[0].source
        case "order": s.events.reverse()
        case "closure": next(x for x in broken.scenarios if x.closures).closures[0].source = "F99"
        case "delay": next(x for x in broken.scenarios if x.delays).delays[0].receipt_id = "R99"
        case "override": next(x for x in broken.scenarios if x.demand_overrides).demand_overrides[0].sku = "S99"
    broken.snapshot_hash = digest(s)
    with pytest.raises(ValueError, match=message):
        validate(broken)


def test_snapshot_integrity(data):
    broken = data.model_copy(update={"snapshot_hash": "0" * 64})
    with pytest.raises(ValueError, match="hash mismatch"):
        validate(broken)


def test_scenario_inputs(data):
    s = data.snapshot
    cases = {x.id: x for x in data.scenarios}
    stock = Counter()
    batches = {b.id: b for b in s.batches}
    for r in s.inventory:
        stock[r.facility, batches[r.batch].sku] += r.quantity
    base = {(d.facility, d.sku): sum(d.units) for d in s.demand}

    def total(case, site):
        scenario = cases[case]
        overrides = {(r.facility, r.sku): sum(r.units) for r in scenario.demand_overrides}
        key = (site, scenario.focus_sku)
        return overrides.get(key, base[key])

    deficit = total("ordinary_shortage", "F01") - stock["F01", "S01"]
    donor = stock["F03", "S01"]
    reserve = next(f.reserve_units_per_sku for f in s.facilities if f.id == "F03")
    surplus = donor - total("ordinary_shortage", "F03") - reserve
    assert 0 < deficit <= surplus
    stressed = total("donor_displacement", "F03")
    assert donor - stressed >= reserve and donor - deficit < stressed
    second = total("competing_recipients", "F02") - stock["F02", "S01"]
    assert 0 < second <= surplus < deficit + second
    ordinary = next(d.units for d in s.demand if (d.facility, d.sku) == ("F01", "S01"))
    assert max(cases["demand_surge"].demand_overrides[0].units) > max(ordinary)
    inbound = [(r.source, r.destination) for r in s.routes if r.available and r.destination == "F01"]
    assert inbound == [("F03", "F01")]
    assert [(r.source, r.destination) for r in cases["unavailable_route"].closures] == inbound
    assert total("no_feasible_transfer", "F03") > donor
    assert all(r.sku != "S01" for r in s.receipts)
    receipt = s.receipts[0]
    delay = cases["delayed_replenishment"].delays[0]
    assert delay.receipt_id == receipt.id and receipt.status == "confirmed"
    days = (receipt.arrival - s.reference_date).days
    consumption = next(d.units for d in s.demand if (d.facility, d.sku) == (receipt.facility, receipt.sku))
    opening = stock[receipt.facility, receipt.sku]
    assert sum(consumption[:days]) <= opening < sum(consumption[:days + delay.days])
    assert opening + receipt.quantity >= sum(consumption)


def test_valid_but_ineligible(data):
    s = data.snapshot
    batches = {b.id: b for b in s.batches}
    route = next(r for r in s.routes if (r.source, r.destination) == ("F03", "F01"))
    arrival = s.reference_date + timedelta(days=route.lead_days)
    sku = next(x.focus_sku for x in data.scenarios if x.id == "near_expiry")
    near = batches[f"F03-{sku}-0"]
    assert batch_eligible(near, s.reference_date, s.min_arrival_shelf_days)
    assert not batch_eligible(near, arrival, s.min_arrival_shelf_days)
    assert batch_eligible(batches[f"F03-{sku}-1"], arrival, s.min_arrival_shelf_days)
    for key in ("F12-S18-0", "F12-S19-0", "F12-S20-0"):
        assert not batch_eligible(batches[key], s.reference_date, 1)


def test_negative_stock_assignment(data):
    row = data.snapshot.inventory[0].model_copy()
    with pytest.raises(ValidationError):
        row.quantity = -1


def test_independent_negative_stock_after_resigning(data):
    broken = data.model_copy(deep=True)
    # model_copy(update=...) deliberately bypasses Pydantic field validation.
    rows = broken.snapshot.inventory
    rows[0] = rows[0].model_copy(update={"quantity": -1})
    broken.snapshot_hash = digest(broken.snapshot)
    with pytest.raises(ValueError, match="inventory quantity"):
        validate(broken)


@pytest.mark.parametrize("change", ["missing", "wrong_destination", "already_closed", "alternate_inbound"])
def test_unavailable_route_requires_disruption(data, change):
    broken = data.model_copy(deep=True)
    scenario = next(s for s in broken.scenarios if s.id == "unavailable_route")
    routes = broken.snapshot.routes
    focal = next(r for r in routes if (r.source, r.destination) == ("F03", "F01"))
    if change == "missing":
        scenario.closures.clear()
    elif change == "wrong_destination":
        scenario.closures[0].destination = "F02"
    elif change == "already_closed":
        focal.available = False
    else:
        routes.append(focal.model_copy(update={"source": "F02"}))
    broken.snapshot_hash = digest(broken.snapshot)
    with pytest.raises(ValueError, match="unavailable_route"):
        validate(broken)


@pytest.mark.parametrize("strength", ["unspecified", "10", "5-10mg", "0mg", "10mg/0mL"])
def test_ambiguous_or_invalid_strength(data, strength):
    with pytest.raises(ValidationError):
        SKU(**(data.snapshot.skus[0].model_dump() | {"strength": strength}))


@pytest.mark.parametrize("strength", ["10mg", "0.25mg", "50mcg", "10mg/mL", "125mg/5mL"])
def test_explicit_strength(data, strength):
    sku = SKU(**(data.snapshot.skus[0].model_dump() | {"strength": strength}))
    assert sku.strength == strength


def test_reserved_seed_rejected_before_generation(monkeypatch):
    def unexpected_random(seed):
        pytest.fail("reserved seed reached the random generator")
    monkeypatch.setattr("medequiflow.synthetic.Random", unexpected_random)
    with pytest.raises(ValueError, match="seed outside assigned split"):
        generate(seed=9000, split="development")


@pytest.mark.parametrize("field", ["controlled", "temperature_sensitive"])
def test_prohibited_assignment_preserves_valid_sku(data, field):
    candidate = data.model_copy(deep=True)
    sku = candidate.snapshot.skus[0]
    with pytest.raises(ValidationError):
        setattr(sku, field, True)
    assert getattr(sku, field) is False
    validate(candidate)


@pytest.mark.parametrize("field", ["controlled", "temperature_sensitive"])
@pytest.mark.parametrize("rehash", [False, True], ids=["stale-hash", "recomputed-hash"])
def test_prohibited_sku_after_validation_bypass(data, field, rehash):
    candidate = data.model_copy(deep=True)
    skus = candidate.snapshot.skus
    skus[0] = skus[0].model_copy(update={field: True})
    if rehash:
        candidate.snapshot_hash = digest(candidate.snapshot)
    with pytest.raises(ValueError, match="unsupported product" if rehash else "snapshot hash mismatch"):
        validate(candidate)
