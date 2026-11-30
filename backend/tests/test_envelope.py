from itertools import product

import pytest

from medequiflow.envelope import PlanningCase, envelope
from medequiflow.forecasting import ForecastPolicy, forecast
from medequiflow.models import Closure, Consumption, Delay, Facility, Route
from medequiflow.projection import project
from medequiflow.synthetic import OUTPUT
from medequiflow.validation import digest, load_dataset, validate
from test_projection import D, day, prediction, receipt, snapshot


def network(*lots, units=4, **kwargs):
    s = snapshot(*lots, **kwargs)
    s.history = [Consumption(facility="F", sku="S", day=day(-i), state="observed", quantity=units)
                 for i in range(1, 91)]
    for dest in ("X", "Y"):
        s.facilities.append(Facility(id=dest, name=dest, type="clinic", reserve_units_per_sku=0))
        s.routes.append(Route(source="F", destination=dest, lead_days=1, cost_minor_units=1,
                              available=True))
    return s


def test_stress_limited_and_matched_evidence():
    s = network(("A", 60, 20, "released"), reserve=5)
    f = prediction(4)
    r = envelope(s, f, "X")
    assert envelope(s, f, "X", stresses=()).maximum_units == 27
    assert (r.maximum_units, r.withdrawal, r.eligible_units) == (13, {"A": 13}, {"A": 60})
    assert (r.limiting_case, r.limiting_date) == ("stress", day(6))
    assert "14 additional units" in r.reason and "reserve shortfall 1" in r.reason
    for case in r.baseline:
        for base, candidate in zip(r.baseline[case].days, r.candidate[case].days):
            assert base.demand == candidate.demand
            assert candidate.unmet == candidate.reserve_shortfall == 0


@pytest.mark.parametrize(("opening", "reserve", "reason"), [
    (30, 0, "unmet"), (42, 1, "baseline deficient"), (42, 0, "1 additional units"),
])
def test_deficient_and_zero_surplus(opening, reserve, reason):
    r = envelope(network(("A", opening, 20, "released"), reserve=reserve), prediction(), "X")
    assert r.status == "no_transferable_stock" and r.maximum_units == 0
    assert reason in r.reason and r.limiting_case == "stress"


@pytest.mark.parametrize(("opening", "maximum"), [(14, 1), (12, 0)])
def test_temporary_breach_with_delayed_replenishment(opening, maximum):
    s = network(("A", opening, 20, "released"), receipts=[receipt("supply", "A", 60, 1)], reserve=1)
    case = PlanningCase(id="late", demand_case="base", delays=(Delay(receipt_id="supply", days=2),))
    r = envelope(s, prediction(), "X", stresses=(case,))
    assert (r.maximum_units, r.limiting_case, r.limiting_date) == (maximum, "late", day(2))
    assert r.baseline["late"].days[-1].reserve_shortfall == 0
    assert ("baseline deficient" in r.reason) == (maximum == 0)


def test_arrival_expiry_and_exact_sku():
    s = network(("A", 11, 3, "released"), ("B", 2, 20, "released"), ("Q", 3, 20, "quarantined"),
                ("foreign", 500, 20, "released"), units=0)
    s.skus.append(s.skus[0].model_copy(update={"id": "T", "name": "T"}))
    s.batches[-1].sku = "T"
    f = prediction(0)
    assert envelope(s, f, "X").maximum_units == 13
    late = PlanningCase(id="late", transit_delays={"X": 2})
    r = envelope(s, f, "X", stresses=(late,))
    assert r.eligible_units == r.withdrawal == {"B": 2}
    assert any("0 shelf days" in reason and "late" in reason for reason in r.eligibility_reasons)
    with pytest.raises(ValueError, match="committed lot"):
        envelope(s, f, "X", committed={"Y": {"foreign": 1}})


@pytest.mark.parametrize("closure", ["static", "scenario", "unlisted"])
def test_route_closures(closure):
    s = network(("A", 20, 20, "released"), units=0)
    cases = ()
    if closure == "static":
        s.routes[0].available = False
    elif closure == "scenario":
        cases = (PlanningCase(id="closure", closures=(Closure(source="F", destination="X"),)),)
    else:
        s.routes.pop(0)
    r = envelope(s, prediction(0), "X", stresses=cases)
    assert r.maximum_units == 0 and r.limiting_date == D
    assert r.limiting_case == ("closure" if cases else "base")


def test_joint_capacity_and_rejection():
    s = network(("A", 60, 20, "released"), reserve=5)
    f = prediction()
    assert envelope(s, f, "Y").maximum_units == 13
    r = envelope(s, f, "X", committed={"Y": {"A": 10}})
    assert r.maximum_units == 3 and r.eligible_units == {"A": 50}
    assert r.candidate["stress"].days[0].batches[0].withdrawn == 13
    for qty, reason in [(7, "protection"), (55, "opening stock")]:
        with pytest.raises(ValueError, match=reason):
            envelope(s, f, "X", committed={"X": {"A": qty}, "Y": {"A": 10}})


@pytest.mark.parametrize(("a", "b", "expiry"), [(6, 12, 3), (8, 10, 5), (3, 5, 10), (8, 8, 10)])
def test_small_exhaustive_reference(a, b, expiry):
    s = network(("B", b, 12, "released"), ("A", a, expiry, "released"), units=1)
    f = prediction(1)
    r = envelope(s, f, "X")
    feasible = set()
    for x, y in product(range(a + 1), range(b + 1)):
        results = [project(s, f, withdrawals={"A": x, "B": y}, demand_case=case)
                   for case in ("base", "assumed_stress")]
        if all(p.total_unmet == 0 and not p.reserve_breach_dates for p in results):
            feasible.add((x, y))
    prefix = [(min(n, a), max(0, n - a)) for n in range(a + b + 1)]
    safe = [sum(pair) for pair in prefix if pair in feasible]
    assert safe == list(range(len(safe)))
    assert r.maximum_units == max(safe, default=0)
    assert r.maximum_units == max((x + y for x, y in feasible), default=0)


def test_insufficient_evidence_is_unassessed():
    rows = [Consumption(facility="F", sku="S", day=day(-i), state="missing", quantity=None)
            for i in range(1, 91)]
    s = network(("A", 100, 20, "released"))
    s.history = rows
    r = envelope(s, forecast(rows, D), "X")
    assert r.status == "insufficient_evidence" and r.maximum_units is None
    assert not r.withdrawal and not r.candidate


def test_stale_donor_forecast_after_all_observations_become_missing():
    data = load_dataset(OUTPUT)
    s = data.snapshot
    rows = [r for r in s.history if (r.facility, r.sku) == ("F03", "S01")]
    original = forecast(rows, s.reference_date)
    assert len(rows) == 90
    assert envelope(s, original, "F01").maximum_units == 61
    s.history = [Consumption(**(r.model_dump() | {"state": "missing", "quantity": None}))
                 if (r.facility, r.sku) == ("F03", "S01") else r for r in s.history]
    data.snapshot_hash = digest(s)
    validate(data)
    result = envelope(s, original, "F01")
    assert result.status == "insufficient_evidence"
    assert result.maximum_units is None and not result.withdrawal and not result.candidate


def test_envelope_requires_current_policy_and_consistent_forecast():
    s = load_dataset(OUTPUT).snapshot
    rows = [r for r in s.history if (r.facility, r.sku) == ("F03", "S01")]
    policy = ForecastPolicy(minimum_observations=20)
    custom = forecast(rows, s.reference_date, policy)
    with pytest.raises(ValueError, match="forecast"):
        envelope(s, custom, "F01")
    assert envelope(s, custom, "F01", policy=policy).maximum_units == 61
    inconsistent = custom.model_copy(update={"base_units": (0,) * 7})
    with pytest.raises(ValueError, match="forecast"):
        envelope(s, inconsistent, "F01", policy=policy)
