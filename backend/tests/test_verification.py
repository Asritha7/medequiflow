"""Independent arithmetic examples and comparisons against Phase 4 claims."""
from datetime import date, timedelta
import json

import pytest

from medequiflow import optimization as opt, verification as v
from medequiflow.forecasting import ForecastPolicy, forecast
from medequiflow.models import Receipt
from medequiflow.synthetic import OUTPUT
from medequiflow.validation import digest, load_dataset
from scripts.verification_evidence import (BASE, D, DATES, challenge_manifest, computed_plan, demo, original,
                                           representative_challenges, request)


def line(src, dst, lot, count, bound, lead):
    return dict(source=src, destination=dst, sku="S01", batch=lot, units=count, dispatch=str(D),
                arrivals={"base": str(DATES[lead])}, physical_upper_bound=bound, trip_cost_minor_units=100)


@pytest.fixture(scope="module")
def hand():
    data = load_dataset(OUTPUT)
    s = data.snapshot
    for r in s.inventory:
        if r.facility in ("F03", "F04") and "-S01-" in r.batch:
            r.quantity = 5 if r.batch == "F03-S01-0" else 0
    lot = "F03-S01-0"
    for b in s.batches:
        if b.id in (lot, "F04-S01-0"):
            b.expiry = DATES[4]  # equality at the margin on day 2
        if b.id == "F04-S01-1":
            b.status = "quarantined"
    for rid, batch, units, day, status in (
        ("ext", lot, 1, 2, "confirmed"), ("tie", "F04-S01-0", 2, 2, "confirmed"),
        ("short", lot, 3, 3, "confirmed"), ("expired", lot, 4, 4, "confirmed"),
        ("blocked", "F04-S01-1", 6, 2, "confirmed"), ("pending", lot, 8, 0, "unconfirmed"),
    ):
        s.receipts.append(Receipt(id=rid, facility="F04", sku="S01", batch=batch,
                                  quantity=units, arrival=DATES[day], status=status))
    data.snapshot_hash = digest(s)
    vectors = {"F03": [0]*7, "F04": [0, 0, 2, 1, 1, 0, 0], "F02": [0]*7}
    req = request(data, vectors, ["S01"], (BASE,), demo(data, vectors, (BASE,)))
    return original(data, req), line("F03", "F04", lot, 3, 5, 2)


def test_hand_replay_and_input_immutability(hand):
    frozen, alloc = hand
    raw = json.dumps([alloc]).encode()
    before = frozen.dataset, frozen.manifest, raw
    result, = v.replay(frozen, raw)
    assert (result,) == v.replay(frozen, raw)
    assert before == (frozen.dataset, frozen.manifest, raw)
    arm = result.candidate
    assert [r.closing for r in arm.transit] == [3, 3, 0, 0, 0, 0, 0]
    lot = [r for r in arm.lots if r.facility == "F04" and r.batch == alloc["batch"]]
    assert (lot[2].external, lot[2].incoming, lot[2].consumed, lot[2].closing) == (1, 3, 2, 2)
    assert (lot[3].rejected, lot[3].consumed, lot[3].closing) == (3, 1, 1)
    assert (lot[4].expired, lot[4].rejected) == (5, 0)
    assert sum(r.rejected for r in arm.lots) == 9
    assert sum(r.expired for r in arm.lots) == 9
    assert sum(r.unmet for r in arm.pairs) == 1
    assert sum(r.expired for r in result.baseline.lots) == 9
    for arm in (result.baseline, arm):
        for r in arm.conservation:
            assert r.opening_with_transit + r.external == r.expired + r.rejected + r.consumed + r.onsite + r.transit


@pytest.mark.parametrize("change,reason", [
    ("duplicate", "duplicate"), ("overdraw", "overdraw"), ("relay", "overdraw"),
    ("same_day", "overdraw"), ("closed", "route unavailable"), ("shelf", "ineligible"),
    ("stale", "stale"), ("prohibited", "unsupported product"), ("bool", "integer"),
    ("negative", "greater than"), ("dispatch", "movement date"), ("wrong_case", "coverage"),
    ("wrong_lot", "batch SKU"), ("bound", "physical bound"), ("digest", "provenance"),
    ("dates", "demo provenance"), ("coverage", "demo coverage"), ("visits", "lot-day-case"),
    ("source", "extra_forbidden"), ("duplicate_json", "duplicate JSON key"),
])
def test_rejects_corruption(hand, change, reason):
    frozen, allocation = hand
    lines = [allocation.copy()]
    a = lines[0]
    req = json.loads(frozen.manifest)
    raw_data = frozen.dataset
    if change == "duplicate":
        lines.append(a)
    elif change == "overdraw":
        lines.append(line("F03", "F02", a["batch"], 3, 5, 1))
    elif change in ("relay", "same_day", "stale", "prohibited", "shelf", "closed"):
        data = v.Dataset.model_validate_json(raw_data)
        s = data.snapshot
        if change in ("relay", "same_day"):
            s.routes.append(opt.Route(source="F04", destination="F02", lead_days=1,
                                      cost_minor_units=100, available=True))
            if change == "same_day":
                next(r for r in s.receipts if r.id == "ext").arrival = D
            lines.append(line("F04", "F02", a["batch"], 1, 1, 1))
        elif change == "shelf":
            next(b for b in s.batches if b.id == a["batch"]).expiry = DATES[3]
        elif change == "closed":
            next(r for r in s.routes if r.destination == "F04").available = False
        elif change == "stale":
            s.inventory[0].as_of = D - timedelta(days=s.max_age_days + 1)
        else:
            object.__setattr__(s.skus[0], "controlled", True)
        data.snapshot_hash = req["snapshot_hash"] = req["demand"]["snapshot_hash"] = digest(s)
        raw_data = data.model_dump_json().encode()
    elif change in ("bool", "negative"):
        a["units"] = True if change == "bool" else -1
    elif change == "dispatch":
        a["dispatch"] = str(DATES[1])
    elif change == "wrong_case":
        a["arrivals"] = {}
    elif change == "wrong_lot":
        a["batch"] = "F03-S02-0"
    elif change == "bound":
        a["physical_upper_bound"] = 10
    elif change == "digest":
        req["snapshot_hash"] = "0"*64
    elif change == "dates":
        req["demand"]["dates"].reverse()
    elif change == "coverage":
        req["demand"]["loads"].pop()
    elif change == "visits":
        req["limits"]["lot_day_cases"] = 1
    elif change == "source":
        req["demand"]["source"] = "forecast"
    raw_lines = json.dumps(lines).encode()
    if change == "duplicate_json":
        raw_lines = raw_lines.replace(b'"units": 3', b'"units": 1, "units": 3')
    with pytest.raises(ValueError, match=reason):
        v.replay(v.OriginalRequest(raw_data, json.dumps(req).encode()), raw_lines)


def test_deadline_discards_results(hand, monkeypatch):
    frozen, alloc = hand
    clock = iter([0.0, 5.0])
    monkeypatch.setattr(v, "monotonic", lambda: next(clock))
    with pytest.raises(TimeoutError, match="DEADLINE"):
        v.replay(frozen, json.dumps([alloc]).encode())


def test_operational_provenance(hand):
    frozen, _ = hand
    data = v.Dataset.model_validate_json(frozen.dataset)
    req = v.ReplayRequest.model_validate_json(frozen.manifest)
    estimate = forecast([r for r in data.snapshot.history if (r.facility, r.sku) == ("F04", "S01")],
                        D, req.policy)
    estimate.base_units = (42,)*7
    req.demand = v.Operational(source="forecast", estimates=(estimate,))
    with pytest.raises(ValueError, match="forecast mismatch"):
        v.replay(original(data, req), b"[]")


def compare_rows(arm, claimed, case):
    expected_pairs, expected_lots = {}, {}
    for record in claimed:
        if record.case != case:
            continue
        for day in record.projection.days:
            key = record.facility, record.sku, day.day
            expected_pairs[key] = (day.demand, day.consumed, day.unmet, day.closing_usable, day.reserve_shortfall)
            for b in day.batches:
                expected_lots[*key, b.batch] = (b.opening, b.withdrawn, b.arrivals, b.expired,
                                                 b.rejected_arrivals, b.consumed, b.closing, b.usable_closing)
    assert {r[:3]: r[3:] for r in arm.pairs} == expected_pairs
    assert {r[:4]: (r.opening, r.dispatched, r.external + r.incoming, r.expired, r.rejected,
                    r.consumed, r.closing, r.usable) for r in arm.lots} == expected_lots


@pytest.mark.parametrize("fixture", ["signature", "development"])
def test_matched_phase_four_evidence(fixture):
    frozen, plan = computed_plan(fixture)
    assert tuple(a.units for a in plan.allocations) == ((40, 120) if fixture == "signature" else (33, 24))
    actual = v.replay_plan(frozen, plan.model_dump_json().encode())
    for i, case in enumerate(actual):
        compare_rows(case.baseline, plan.screening.baselines, case.case)
        compare_rows(case.candidate, plan.outcomes, case.case)
        assert sum(r.unmet for r in case.baseline.pairs) == ((160, 160) if fixture == "signature" else (22, 57))[i]
        assert sum(r.unmet for r in case.candidate.pairs) == 0
        assert sum(r.expired for r in case.candidate.lots) == ((0, 0) if fixture == "signature" else (128, 124))[i]


def test_delayed_and_beyond_horizon_external_receipts(hand):
    frozen, alloc = hand
    req = json.loads(frozen.manifest)
    req["cases"].append(dict(id="late", demand_case="base", delays=[
        {"receipt_id": "ext", "days": 1}, {"receipt_id": "tie", "days": 7}]))
    req["demand"]["loads"] += [dict(row, case="late") for row in req["demand"]["loads"]]
    alloc = dict(alloc, arrivals={"base": str(DATES[2]), "late": str(DATES[2])})
    _, late = v.replay(v.OriginalRequest(frozen.dataset, json.dumps(req).encode()), json.dumps([alloc]).encode())
    for arm in (late.baseline, late.candidate):
        lot = [r for r in arm.lots if r.facility == "F04" and r.batch == alloc["batch"]]
        assert (lot[2].external, lot[3].external, lot[3].rejected) == (0, 4, 4)
        assert sum(r.external for r in arm.lots if r.batch == "F04-S01-0") == 0
    assert late.candidate.transit[2].delivered == 3


def test_late_complete_candidate_is_discarded(hand, monkeypatch):
    frozen, alloc = hand
    real_arm = v._arm
    clock = 0.0

    def finish_late(*args):
        nonlocal clock
        arm = real_arm(*args)
        if arm.transit:
            clock = 5.0
        return arm

    monkeypatch.setattr(v, "_arm", finish_late)
    monkeypatch.setattr(v, "monotonic", lambda: clock)
    with pytest.raises(TimeoutError, match="DEADLINE"):
        v.replay(frozen, json.dumps([alloc]).encode())


def test_plan_provenance_is_checked_independently(hand):
    frozen, _ = hand
    req = json.loads(frozen.manifest)
    header = {key: req[key] for key in ("origin", "snapshot_hash", "policy", "cases")}
    header["seed"] = 1000
    screen = dict(header, model_version="candidate-screen-v1", snapshot_version="cp2.4-v1",
                  policy_version="synthetic-v1", split="development", limits=req["limits"], forecasts=[])
    claim = dict(header, model_version="lex-fefo-v1", scenario_weights={"base": 1}, screening=screen, allocations=[])
    with pytest.raises(ValueError, match="reported scope mismatch"):
        v.replay_plan(frozen, json.dumps(claim).encode())
    claim["origin"] = "2026-11-30"
    with pytest.raises(ValueError, match="plan provenance mismatch"):
        v.replay_plan(frozen, json.dumps(claim).encode())


@pytest.fixture(scope="module")
def signature_plan():
    return computed_plan("signature")


@pytest.mark.parametrize("fixture", ["signature", "development"])
def test_assessment_of_computed_plans(fixture):
    original, plan = computed_plan(fixture)
    result = v.assess_plan(original, plan.model_dump_json().encode())
    assert result.status == "passed_modeled_checks", result.reasons[:2]
    assert result.baseline.scores == plan.baseline_objectives
    assert result.candidate.scores == plan.returned_objectives
    assert all(r.incremental_unmet == r.incremental_reserve == 0 for r in result.daily if r.donor_only)


def test_signature_heuristics(signature_plan):
    original, plan = signature_plan
    a, b = [row.model_dump(mode="json") for row in plan.allocations]
    for line in (a, b):
        line["units"] = 160
    nearest = v.assess(original, json.dumps([a]).encode())
    assert nearest.status == "rejected"
    violations = [(f.day, f.observed) for f in nearest.reasons if f.case == "delayed" and f.code == "DONOR_ONLY"]
    assert violations == [(DATES[5], 18), (DATES[6], 60)]
    assert nearest.candidate.scores.unmet == 0
    distant = v.assess(original, json.dumps([b]).encode())
    assert distant.status == "passed_modeled_checks"
    recipient = next(p for p in distant.candidate.pairs if p.case == "delayed" and p.facility == "F02")
    assert (recipient.unresolved, recipient.first_unmet, recipient.service) == (40, DATES[3], v.Fraction(6, 7))


@pytest.mark.parametrize("change,code", [("exact", "OBJECTIVE_MISMATCH"), ("scaled", "OBJECTIVE_MISMATCH"),
    ("primary", "PRIMARY_SCORE_MISMATCH"), ("lock", "LOCK_MISMATCH"), ("line_lock", "LOCK_MISMATCH"),
    ("row", "PROJECTION_MISMATCH"), ("missing_stage", "INVALID_INPUT"), ("missing_batch", "INVALID_INPUT")])
def test_rejects_false_numerical_claim(signature_plan, change, code):
    original, plan = signature_plan
    claim = plan.model_dump(mode="json")
    if change in ("exact", "scaled"):
        field = "exact_unmet" if change == "exact" else "unmet"
        claim["baseline_objectives"][field] = "1/9" if change == "exact" else 1
    elif change == "primary":
        claim["returned_score"] = 1
    elif change in ("lock", "line_lock"):
        stage = claim["stages"][0 if change == "lock" else -1]
        stage["value"] += 1
        stage["bound"] = stage["value"]
    elif change == "row":
        claim["outcomes"][0]["projection"]["days"][0]["unmet"] += 1
    elif change == "missing_batch":
        claim["outcomes"][0]["projection"]["days"][0]["batches"].pop()
    else:
        claim["stages"].pop()
    result = v.assess_plan(original, json.dumps(claim).encode())
    assert result.status == "rejected"
    assert code in {r.code for r in result.reasons}


def test_rounded_improvement_protects_exact_metrics():
    # Two equal-weight SKU groups. Rounding moves burden into the larger ratio.
    base = v.Objectives(unmet=2, exact_unmet=v.Fraction(2, 100000), service=9999,
                        exact_service=v.Fraction(99999, 100000), expiry=1, exact_expiry=v.Fraction(1, 100000),
                        cost=0, units=0, lines=0)
    proposed = base.model_copy(update={"unmet": 1, "exact_unmet": v.Fraction(9, 100000)})
    assert v._improvement(base, proposed, False).code == "EXACT_UNMET_WORSE"
    proposed = base.model_copy(update={"expiry": 0, "exact_expiry": 0, "exact_service": v.Fraction(99998, 100000)})
    assert v._improvement(base, proposed, False).code == "EXACT_SERVICE_WORSE"
    assert v._improvement(base, base, False).code == "NO_QUALIFYING_IMPROVEMENT"


def test_donor_masking_and_transient_breach(signature_plan):
    frozen, plan = signature_plan
    data = v.Dataset.model_validate_json(frozen.dataset)
    req = v.ReplayRequest.model_validate_json(frozen.manifest)
    data.snapshot.routes.append(opt.Route(source="F04", destination="F03", lead_days=1, available=True,
                                          cost_minor_units=100))
    a, b = [r.model_dump(mode="json") for r in plan.allocations]
    a["units"] = 160
    b.update(destination="F03", units=100, arrivals=dict.fromkeys(("base", "delayed"), str(DATES[1])))
    # A receives external stock on day six, after an 18-unit day-five breach.
    data.snapshot.receipts.append(Receipt(id="recover", facility="F03", sku="S01", batch=a["batch"],
                                          quantity=100, arrival=DATES[6], status="confirmed"))
    data.snapshot_hash = req.snapshot_hash = req.demand.snapshot_hash = digest(data.snapshot)
    result = v.assess(original(data, req), json.dumps([a, b]).encode())
    assert result.status == "rejected"
    masked = next(r for r in result.daily if r.case == "base" and r.baseline.facility == "F03"
                  and r.baseline.day == DATES[5])
    assert (masked.baseline.reserve_shortfall, masked.candidate.reserve_shortfall, masked.donor_only.reserve_shortfall) == (0, 0, 18)
    assert [(r.code, r.observed) for r in result.reasons if r.day == DATES[5] and r.case == "base"] == [("DONOR_ONLY", 18)]
    assert any(r.code == "INBOUND_OUTBOUND_OVERLAP" for r in result.reasons)


def test_baseline_deficient_and_non_improving(hand):
    frozen, a = hand
    data = v.Dataset.model_validate_json(frozen.dataset)
    req = v.ReplayRequest.model_validate_json(frozen.manifest)
    next(f for f in data.snapshot.facilities if f.id == "F03").reserve_units_per_sku = 6
    data.snapshot_hash = req.snapshot_hash = req.demand.snapshot_hash = digest(data.snapshot)
    result = v.assess(original(data, req), json.dumps([a]).encode())
    assert result.status == "rejected"
    assert any(f.code == "DONOR_BASELINE" and f.facility == "F03" and f.day == D and f.observed == 1
               for f in result.reasons)
    for row in req.demand.loads:
        row.units = [0]*7
    result = v.assess(original(data, req), json.dumps([a]).encode())
    assert any(f.code == "NO_QUALIFYING_IMPROVEMENT" for f in result.reasons)


def test_assessment_discards_late_metrics(signature_plan, monkeypatch):
    original, plan = signature_plan
    real_locks = v._locks
    clock = 0.0

    def late(*args):
        nonlocal clock
        clock = 5.0
        return real_locks(*args)

    monkeypatch.setattr(v, "monotonic", lambda: clock)
    monkeypatch.setattr(v, "_locks", late)
    result = v.assess_plan(original, plan.model_dump_json().encode())
    assert (result.status, result.reasons[0].code, result.daily, result.candidate) == ("abstained", "DEADLINE", (), None)


def test_assessed_zero_and_unscreened_zero(signature_plan):
    original, plan = signature_plan
    assessed = v.assess(original, b"[]")
    assert assessed.status == "no_transfer" and assessed.baseline == assessed.candidate
    claim = plan.model_dump(mode="json")
    claim.update(allocations=[], screening=None, status="no_transfer", solver_status="NOT_RUN", stages=[], best_bound=None, lexicographic_optimal=False,
                 returned_score=None, baseline_score=None, baseline_objectives=None, returned_objectives=None, outcomes=[])
    assert v.assess_plan(original, json.dumps(claim).encode()).status == "abstained"


def test_combined_withdrawals_spend_same_reserve(signature_plan):
    orig, plan = signature_plan
    data = v.Dataset.model_validate_json(orig.dataset)
    req = v.ReplayRequest.model_validate_json(orig.manifest)
    a, b = [r.model_dump(mode="json") for r in plan.allocations]
    stocks = {r.batch: r for r in data.snapshot.inventory if r.facility == "F03"}
    stocks[a["batch"]].quantity = 250
    other = "F03-S01-1"
    stocks[other].quantity = 250
    a.update(units=60, physical_upper_bound=250)
    second = dict(a, batch=other)
    data.snapshot_hash = req.snapshot_hash = req.demand.snapshot_hash = digest(data.snapshot)
    frozen = original(data, req)
    for single in (a, second):
        assert v.assess(frozen, json.dumps([single]).encode()).status == "passed_modeled_checks"
    result = v.assess(frozen, json.dumps([a, second]).encode())
    assert (result.status, result.candidate.scores.cost, result.candidate.scores.lines) == ("rejected", 100, 2)
    assert any(f.code == "DONOR_ONLY" and f.day == DATES[6] and f.observed == 20 for f in result.reasons)


def test_assessment_interrupted_with_unattributed_lock(signature_plan):
    frozen, plan = signature_plan
    claim = plan.model_dump(mode="json")
    last = claim["stages"][-1]
    last.update(status="UNKNOWN", value=None, bound=None, locked=False)
    claim.update(lexicographic_optimal=False, solver_status="UNKNOWN", incomplete_stages=[last["name"]])
    assert v.assess_plan(frozen, json.dumps(claim).encode()).status == "passed_modeled_checks"
    claim["stages"][-2]["value"] -= 1
    claim["stages"][-2]["bound"] -= 1
    result = v.assess_plan(frozen, json.dumps(claim).encode())
    assert (result.status, result.candidate, result.reasons[0].code) == ("abstained", None, "LOCK_MISMATCH")


def test_no_transfer_producer_fallback():
    data = load_dataset(OUTPUT)
    req = request(data, ["F03"], ["S01"], (BASE,), v.Operational(source="forecast"))
    frozen = original(data, req)
    plan = opt.optimize(data, facilities=req.facilities, skus=req.skus, stresses=())
    result = v.assess_plan(frozen, plan.model_dump_json().encode())
    assert result.status == "no_transfer", result.reasons
    assert result.candidate == result.baseline


def test_assessment_independent_of_producer_paths(signature_plan, monkeypatch):
    frozen, plan = signature_plan
    def forbidden(*args, **kwargs):
        pytest.fail("assessment called a producer calculation")
    for name in ("project", "generate_candidates", "_fixed_outcomes", "_checked_outcomes", "_metrics", "_qualifies"):
        monkeypatch.setattr(opt, name, forbidden)
    assert v.assess_plan(frozen, plan.model_dump_json().encode()).status == "passed_modeled_checks"


def test_overdraw_finding_quantifies_joint_lines(hand):
    frozen, a = hand
    b = line("F03", "F02", a["batch"], 4, 5, 1)
    result = v.assess(frozen, json.dumps([a, b]).encode())
    assert result.status == "rejected"
    assert result.reasons == (v.Finding("BATCH_OVERDRAW", "joint dispatch units", 7, 5,
                                        "base", "F03", "S01", D, a["batch"]),)


@pytest.mark.parametrize("fixture", ["signature", "development"])
def test_representative_explorations(fixture):
    original, plan = computed_plan(fixture)
    raw = plan.model_dump_json().encode()
    manifests = representative_challenges(fixture)
    exploration = challenge_manifest(manifests)
    binding = v.SimulationBinding.capture(original, raw, exploration)
    result = v.simulate_plan(original, raw, exploration, binding=binding)
    assert result.required == v.assess_plan(original, raw)
    assert result.required.status == "passed_modeled_checks" and result.review_required and not result.incomplete
    assert [r.case.id for r in result.exploratory] == [c["id"] for c in manifests]
    first, delayed, combined, closed, expiry, stale = result.exploratory
    assert first.daily and delayed.daily and combined.daily
    recipient = "F02" if fixture == "signature" else "F01"
    rows = [r for r in combined.daily if (r.baseline.facility, r.baseline.sku) == (recipient, "S01")]
    reference = [r for r in result.required.daily if (r.case, r.baseline.facility, r.baseline.sku)
                 == ("base", recipient, "S01")]
    assert [r.baseline.demand for r in rows] == [r.baseline.demand + 10 for r in reference]
    assert all(r.baseline.demand == r.candidate.demand for r in rows)
    if fixture == "signature":
        assert sum(r.candidate.unmet for r in rows) == 90
        assert sum(r.baseline.unmet for r in rows) == 230
    else:
        for arm in (combined.baseline, combined.candidate, first.baseline, first.candidate):
            assert [(b.day, b.external) for b in arm.lots if b.external] == [(DATES[6], 80)]
    for r, code in ((closed, "ROUTE_CLOSED"), (expiry, "SHELF_LIFE")):
        assert r.status == "blocked" and r.baseline and r.candidate is None and r.daily is None
        assert len(r.blocked) == 1 and r.blocked[0].reason.code == code
        assert r.blocked[0].allocation in plan.allocations
    assert stale.status == "rejected" and stale.baseline is None and stale.candidate is None
    assert stale.reasons[0].code == "STALE_INVENTORY"
    assert binding == v.SimulationBinding.capture(original, raw, exploration)


def test_case_isolation_and_donor_displacement(signature_plan):
    original, plan = signature_plan
    raw = plan.model_dump_json().encode()
    donor = dict(id="donor_surge", extra_demand=[dict(facility="F03", sku="S01", units=[40]*7)])
    closure = representative_challenges("signature")[3]
    first = v.simulate_plan(original, raw, challenge_manifest([donor, closure]))
    reverse = v.simulate_plan(original, raw, challenge_manifest([closure, donor]))
    assert first.required == reverse.required
    assert first.exploratory == tuple(reversed(reverse.exploratory))
    rows = [r for r in first.exploratory[0].daily if r.donor and r.baseline.facility == "F03"]
    assert sum(r.incremental_unmet for r in rows) == 40
    assert max(r.incremental_reserve for r in rows) > 0


def test_multi_line_block_and_unchanged_expiry_accounting(signature_plan):
    original, plan = signature_plan
    manifest = challenge_manifest([
        dict(id="multi", closures=[dict(source="F03", destination="F02")],
             transport_delays=[dict(source="F04", destination="F02", days=5)]),
        dict(id="local_expiry", expiry=[dict(batch="F02-S01-0", expiry=str(DATES[1]))]),
    ])
    blocked, evaluated = v.simulate_plan(original, plan.model_dump_json().encode(), manifest).exploratory
    assert [b.reason.code for b in blocked.blocked] == ["ROUTE_CLOSED", "ARRIVAL_OUTSIDE_HORIZON"]
    assert not blocked.candidate and not blocked.daily and blocked.baseline
    assert sum(r.baseline_expiry for r in evaluated.daily) == sum(r.candidate_expiry for r in evaluated.daily) == 80


@pytest.mark.parametrize("field", ["units", "batch", "route", "scope", "digest", "policy", "provenance",
                                   "cases", "objective", "lock", "rehashed_stale"])
def test_simulation_rejects_rebound_tampering(signature_plan, field):
    original, plan = signature_plan
    claim = plan.model_dump(mode="json")
    a = claim["allocations"][0]
    if field == "units":
        a["units"] += 1
    elif field == "batch":
        a["batch"] = "F04-S01-0"
    elif field == "route":
        a["destination"] = "F04"
    elif field == "scope":
        claim["screening"]["forecasts"].pop()
    elif field == "digest":
        claim["snapshot_hash"] = "a"*64
    elif field == "policy":
        for row in (claim, claim["screening"]):
            row["policy"]["minimum_observations"] += 1
    elif field == "provenance":
        req = json.loads(original.manifest)
        req["demand"] = {"source": "forecast"}
        original = v.OriginalRequest(original.dataset, json.dumps(req).encode())
    elif field == "cases":
        for row in (claim, claim["screening"]):
            row["cases"][1]["transit_delays"][0]["days"] += 1
    elif field == "objective":
        claim["returned_objectives"]["exact_unmet"] = "1/100000"
    elif field == "lock":
        claim["stages"][-1]["value"] += 1
        claim["stages"][-1]["bound"] += 1
    else:
        data = v.Dataset.model_validate_json(original.dataset)
        data.snapshot.inventory[0].as_of = D-timedelta(days=10)
        data.snapshot_hash = digest(data.snapshot)
        req = json.loads(original.manifest)
        req["snapshot_hash"] = req["demand"]["snapshot_hash"] = data.snapshot_hash
        claim["snapshot_hash"] = claim["screening"]["snapshot_hash"] = data.snapshot_hash
        original = v.OriginalRequest(data.model_dump_json().encode(), json.dumps(req).encode())
    raw = json.dumps(claim).encode()
    suite = challenge_manifest(representative_challenges("signature")[:1])
    # Recompute every local byte fingerprint against the altered bytes.
    result = v.simulate_plan(original, raw, suite, binding=v.SimulationBinding.capture(original, raw, suite))
    assert result.required.status == "rejected" and result.review_required
    assert result.exploratory[0].status == "incomplete" and result.exploratory[0].candidate is None


def test_suite_binding_and_limits(signature_plan):
    original, plan = signature_plan
    raw = plan.model_dump_json().encode()
    manifests = representative_challenges("signature")
    suite = challenge_manifest(manifests)
    binding = v.SimulationBinding.capture(original, raw, suite)
    for invalid in (challenge_manifest(manifests[::-1]), challenge_manifest(manifests + [dict(id="extra")])):
        result = v.simulate_plan(original, raw, invalid, binding=binding if invalid == challenge_manifest(manifests[::-1]) else None)
        assert result.required.status == "passed_modeled_checks" and result.incomplete and result.review_required
        assert result.reasons
    req = json.loads(original.manifest)
    req["limits"]["lot_day_cases"] = 250
    claim = plan.model_dump(mode="json")
    claim["screening"]["limits"] = req["limits"]
    result = v.simulate_plan(v.OriginalRequest(original.dataset, json.dumps(req).encode()), json.dumps(claim).encode(), suite)
    assert result.required.status == "passed_modeled_checks"
    assert result.incomplete and all(r.candidate is None for r in result.exploratory)


def test_orchestration_timeout_preserves_required_and_completed_cases(signature_plan, monkeypatch):
    original, plan = signature_plan
    raw = plan.model_dump_json().encode()
    suite = challenge_manifest(representative_challenges("signature"))
    clock = 0.
    run_case = v._explore
    def finish_late(*args):
        nonlocal clock
        r = run_case(*args)
        if r.case.id == "transport":
            clock = 5.
        return r
    monkeypatch.setattr(v, "monotonic", lambda: clock)
    monkeypatch.setattr(v, "_explore", finish_late)
    report = v.simulate_plan(original, raw, suite)
    assert report.required.status == "passed_modeled_checks" and report.incomplete and report.review_required
    assert report.exploratory[0].daily
    assert all(r.status == "incomplete" and r.daily is None and r.reasons[0].code == "DEADLINE"
               for r in report.exploratory[1:])


def test_invalid_exploration_cannot_change_sibling_or_required(signature_plan):
    original, plan = signature_plan
    case = dict(id="unknown", receipt_delays=[dict(receipt_id="unscoped", days=1)])
    result = v.simulate_plan(original, plan.model_dump_json().encode(),
                             challenge_manifest([case, representative_challenges("signature")[0]]))
    invalid, surge = result.exploratory
    assert invalid.status == "rejected" and invalid.candidate is None and invalid.baseline is None
    assert result.required.status == "passed_modeled_checks" and surge.status == "risk"


def test_required_budget_exhaustion_stops_simulation(signature_plan, monkeypatch):
    original, plan = signature_plan
    raw = plan.model_dump_json().encode()
    clock = iter([0., 5.])
    monkeypatch.setattr(v, "monotonic", lambda: next(clock, 5.))
    result = v.simulate_plan(original, raw, challenge_manifest(representative_challenges("signature")))
    assert result.required.status == "abstained" and result.required.candidate is None
    assert result.incomplete and result.reasons[0].code == "DEADLINE"
    assert all(r.candidate is None for r in result.exploratory)


def canonical_json(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=True, separators=(",", ":"), allow_nan=False).encode()


def captured_lines(plan):
    return canonical_json([line.model_dump(mode="json") for line in plan.allocations])


def test_evidence_round_trip_and_digest_scope(signature_plan):
    frozen, plan = signature_plan
    raw = plan.model_dump_json().encode()
    suite = challenge_manifest(representative_challenges("signature"))
    report = v.build_evidence(frozen, raw, suite)
    decoded = json.loads(report.json_bytes)
    assert canonical_json(decoded) == report.json_bytes
    assert v.verify_evidence(report.json_bytes, frozen, raw, captured_lines(plan), suite) == report
    assert report.content_digest == v.hashlib.sha256(canonical_json(decoded["payload"])).hexdigest()
    p = decoded["payload"]
    assert p["required"]["decision"] == "passed_modeled_checks" and report.status == "review_required"
    assert len(p["required"]["donor_days"]) == 28 and len(p["producer"]["stages"]) == 8
    assert all(s["matches_returned_lock"] for s in p["producer"]["stages"])
    assert all(p["required"]["objective_matches"]["baseline"].values())
    assert p["required"]["independent"]["baseline"]["exact_unmet"] == dict(numerator=32, denominator=93)
    assert p["required"]["baseline_donor_exclusions"] and p["producer"]["reported_screen_exclusions"]
    cases = {c["id"]: c for c in p["exploratory"]}
    assert cases["closed"]["candidate"] is None and cases["closed"]["baseline"]["unmet"] == 160
    assert cases["stale"]["baseline"] is None and cases["stale"]["candidate"] is None
    assert cases["closed"]["blocked"][0]["allocation"]["units"] == 120
    assert cases["combined"]["candidate"]["unmet"] == 90


def test_evidence_stable_under_timing_and_keyed_row_order(signature_plan):
    frozen, plan = signature_plan
    claim = plan.model_dump(mode="json")
    first = v.build_evidence(frozen, canonical_json(claim))
    claim["runtime_seconds"] = 1234.5
    claim["stages"][0]["seconds"] = 19.0
    claim["allocations"].reverse()
    claim["screening"]["exclusions"].reverse()
    claim["screening"]["forecasts"].reverse()
    req = json.loads(frozen.manifest)
    req["facilities"].reverse()
    req["demand"]["loads"].reverse()
    reordered = v.OriginalRequest(frozen.dataset, canonical_json(req))
    assert v.build_evidence(reordered, canonical_json(claim)) == first
    req["demand"]["assumptions"] += " Distinct authored manifest."
    revised = v.build_evidence(v.OriginalRequest(frozen.dataset, canonical_json(req)), canonical_json(claim))
    assert revised.content_digest != first.content_digest


@pytest.mark.parametrize("field", ["metric", "exclusion", "summary", "decision", "review"])
def test_rehashed_evidence_requires_replay(signature_plan, field):
    frozen, plan = signature_plan
    raw = plan.model_dump_json().encode()
    packet = json.loads(v.build_evidence(frozen, raw).json_bytes)
    body = packet["payload"]
    if field == "metric":
        body["required"]["donor_days"][0]["incremental_unmet"] = 20
    elif field == "exclusion":
        body["required"]["baseline_donor_exclusions"].pop()
    elif field == "summary":
        packet["summary"] = "Changed summary."
    elif field == "decision":
        body["decision"]["allocations"][0]["units"] += 1
        body["decision_digest"] = v.hashlib.sha256(canonical_json(body["decision"])).hexdigest()
    else:
        packet["human_review"] = "approved"
    packet["content_digest"] = v.hashlib.sha256(canonical_json(body)).hexdigest()
    with pytest.raises(ValueError, match="independent recomputation"):
        v.verify_evidence(canonical_json(packet), frozen, raw, captured_lines(plan))


def test_evidence_uses_independent_allocation_receipt(signature_plan):
    frozen, plan = signature_plan
    raw = plan.model_dump_json().encode()
    report = v.build_evidence(frozen, raw)
    other = json.loads(captured_lines(plan))
    other[0]["units"] += 1
    with pytest.raises(ValueError, match="independent allocation mismatch"):
        v.verify_evidence(report.json_bytes, frozen, raw, canonical_json(other))


def test_evidence_rejected_and_unassessed_inputs(signature_plan):
    frozen, plan = signature_plan
    claim = plan.model_dump(mode="json")
    claim["returned_objectives"]["exact_unmet"] = "1/17"
    rejected = v.build_evidence(frozen, canonical_json(claim))
    payload = json.loads(rejected.json_bytes)["payload"]
    assert rejected.status == "rejected" and not payload["required"]["objective_matches"]["candidate"]["exact_unmet"]
    assert payload["required"]["reasons"][0]["code"] == "OBJECTIVE_MISMATCH"
    claim.update(status="no_transfer", screening=None, allocations=[], solver_status="NOT_RUN", stages=[], outcomes=[],
                 best_bound=None, lexicographic_optimal=False,
                 baseline_objectives=None, returned_objectives=None, baseline_score=None, returned_score=None)
    incomplete = v.build_evidence(frozen, canonical_json(claim), challenge_manifest(representative_challenges("signature")))
    payload = json.loads(incomplete.json_bytes)["payload"]
    assert incomplete.status == "incomplete" and payload["required"]["decision"] == "abstained"
    assert not payload["required"]["checks_performed"] and payload["required"]["independent"]["candidate"] is None
    assert all(c["status"] == "incomplete" and c["candidate"] is None for c in payload["exploratory"])


def test_incomplete_exploration_cannot_export_overall_pass(signature_plan):
    frozen, plan = signature_plan
    suite = challenge_manifest([{"id": "base", "closures": [{"source":"F03", "destination":"F02"}]}])
    result = v.build_evidence(frozen, plan.model_dump_json().encode(), suite)
    payload = json.loads(result.json_bytes)["payload"]
    assert result.status == "incomplete" and payload["required"]["decision"] == "passed_modeled_checks"
    assert payload["suite_reasons"] and payload["exploratory"][0]["candidate"] is None


def test_late_export_is_discarded(signature_plan, monkeypatch):
    frozen, plan = signature_plan
    clock = 0.
    render = v._render_evidence
    def late(payload):
        nonlocal clock
        clock = 5.
        return render(payload)
    monkeypatch.setattr(v, "monotonic", lambda: clock)
    monkeypatch.setattr(v, "_render_evidence", late)
    with pytest.raises(TimeoutError, match="DEADLINE"):
        v.build_evidence(frozen, plan.model_dump_json().encode())


@pytest.fixture(scope="module")
def archived_signature(signature_plan):
    frozen, plan = signature_plan
    return v.build_evidence(frozen, plan.model_dump_json().encode()).json_bytes


@pytest.mark.parametrize("change", ["underflow", "rounded_service", "no_candidates", "no_recipients",
    "candidate_cost", "best_bound", "no_exclusions", "wrong_exclusion", "workers", "seed", "budget",
    "solver_version", "missing_budget", "min_bound", "max_bound", "unknown_value", "demo_dates",
    "demo_counts", "demo_unused", "demo_mean"])
def test_cp56_claim_integrity(signature_plan, archived_signature, change):
    frozen, plan = signature_plan
    claim = plan.model_dump(mode="json")
    screen = claim["screening"]
    template = screen["forecasts"][0]
    if change in ("underflow", "rounded_service"):
        key = "exact_unmet" if change == "underflow" else "exact_service"
        claim["returned_objectives"][key] = "replace-number"
    elif change == "no_candidates":
        screen["candidates"] = []
    elif change == "no_recipients":
        screen["recipients"] = []
    elif change == "candidate_cost":
        screen["candidates"][0]["trip_cost_minor_units"] += 1
    elif change == "best_bound":
        claim["best_bound"] = 99999
    elif change == "no_exclusions":
        screen["exclusions"].clear()
    elif change == "wrong_exclusion":
        screen["exclusions"][0]["day"] = "2026-12-07"
    elif change in ("workers", "seed", "budget", "solver_version"):
        field = {"workers":"workers", "seed":"solver_seed", "budget":"budget_seconds",
                 "solver_version":"solver_version"}[change]
        claim[field] = "unknown" if change == "solver_version" else -1
    elif change == "missing_budget":
        del claim["budget_seconds"]
    elif change in ("min_bound", "max_bound", "unknown_value"):
        index = 0 if change == "min_bound" else 1
        stage = claim["stages"][index]
        status = "UNKNOWN" if change == "unknown_value" else "FEASIBLE"
        stage.update(locked=False, status=status,
                     bound=None if status == "UNKNOWN" else stage["value"] + (-1 if stage["maximize"] else 1))
        claim.update(solver_status=status, lexicographic_optimal=False,
                     incomplete_stages=[s["name"] for s in claim["stages"][index:]],
                     stages=claim["stages"][:index+1], best_bound=claim["stages"][0]["bound"])
    elif change == "demo_dates":
        template["window_end"] = "2099-01-01"
    elif change == "demo_counts":
        template["observed_days"] = 999
    elif change == "demo_mean":
        template["mean_units_per_day"] = "5/8"
    else:
        template["assumed_stress_units"] = [-1]*7
    raw = canonical_json(claim).replace(b'"replace-number"', b'1e-400' if change == "underflow"
                                        else b'1.0000000000000000000000000001')
    assert v.assess_plan(frozen, raw).status == "rejected"
    with pytest.raises(ValueError):
        v.verify_evidence(archived_signature, frozen, raw, captured_lines(plan))
    try:
        rebuilt = v.build_evidence(frozen, raw)
    except ValueError:
        return  # Structurally inadmissible claims cannot be exported.
    assert rebuilt.status == "rejected"
    forged = json.loads(rebuilt.json_bytes)
    forged["payload"]["required"]["decision"] = forged["payload"]["status"] = "passed_modeled_checks"
    forged["content_digest"] = v.hashlib.sha256(canonical_json(forged["payload"])).hexdigest()
    with pytest.raises(ValueError):
        v.verify_evidence(canonical_json(forged), frozen, raw, captured_lines(plan))


def test_cp56_exact_policy_canonicalization(signature_plan):
    frozen, plan = signature_plan
    raw = plan.model_dump_json().encode()
    reference = v.build_evidence(frozen, raw)
    for spelling in (b'"1.3000"', b'1.3000'):
        other = v.OriginalRequest(frozen.dataset, frozen.manifest.replace(b'"1.30"', spelling))
        assert v.build_evidence(other, raw.replace(b'"1.30"', spelling)) == reference
    distinct = b'1.3000000000000000000000000001'
    changed = v.OriginalRequest(frozen.dataset, frozen.manifest.replace(b'"1.30"', distinct))
    assert v.assess_plan(changed, raw).status == "rejected"
    revised = v.build_evidence(changed, raw.replace(b'"1.30"', distinct))
    assert revised.status == reference.status and revised.content_digest != reference.content_digest


@pytest.mark.parametrize("stage_name,value,expected", [
    ("service", 9999, "rejected"), ("expiry", 1, "rejected"),
    ("service", 10000, "passed_modeled_checks"), ("service", None, "passed_modeled_checks"),
    ("units", 159, "passed_modeled_checks"),
])
def test_final_cp56_interrupted_optimum(signature_plan, archived_signature, stage_name, value, expected):
    frozen, plan = signature_plan
    claim = plan.model_dump(mode="json")
    names = [stage["name"] for stage in claim["stages"]]
    index = names.index(stage_name)
    claim.update(stages=claim["stages"][:index+1], incomplete_stages=names[index:], lexicographic_optimal=False)
    claim["stages"][-1].update(value=value, bound=None, locked=False)
    raw = canonical_json(claim)
    with pytest.raises(ValueError):
        v.verify_evidence(archived_signature, frozen, raw, captured_lines(plan))
    result = v.build_evidence(frozen, raw)
    assert result.status == expected
    assert v.verify_evidence(result.json_bytes, frozen, raw, captured_lines(plan)) == result


@pytest.mark.parametrize("field", ["runtime_seconds", "construction_seconds", "seconds"])
def test_final_cp56_timing_admission(signature_plan, archived_signature, field):
    frozen, plan = signature_plan
    claim = plan.model_dump(mode="json")
    timing = claim["stages"][-1] if field == "seconds" else claim
    timing[field] = "timing-token"
    template = canonical_json(claim)
    for token in (b"0", b"1e-400", b"0.025"):
        raw = template.replace(b'"timing-token"', token)
        assert v.verify_evidence(archived_signature, frozen, raw, captured_lines(plan)).json_bytes == archived_signature
    for token in (b"-1e-400", b"NaN", b"Infinity", b"-Infinity"):
        raw = template.replace(b'"timing-token"', token)
        assert v.assess_plan(frozen, raw).status == "rejected"
        with pytest.raises(ValueError):
            v.verify_evidence(archived_signature, frozen, raw, captured_lines(plan))
        with pytest.raises(ValueError):
            v.build_evidence(frozen, raw)
