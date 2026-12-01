from datetime import timedelta
from itertools import product
from time import monotonic

import pytest
from ortools.sat.python import cp_model

from medequiflow import optimization as opt

from medequiflow.forecasting import ForecastPolicy, InsufficientEvidence
from medequiflow.models import Closure, Delay, Receipt, Route, Stock
from medequiflow.optimization import NetworkCase, ScreeningLimits, TransitDelay, generate_candidates
from medequiflow.synthetic import OUTPUT
from medequiflow.validation import digest, load_dataset


@pytest.fixture(scope="module")
def published():
    return load_dataset(OUTPUT)


@pytest.fixture
def data(published):
    return published.model_copy(deep=True)


def screen(data, **kwargs):
    return generate_candidates(data, facilities=("F03", "F02", "F01"), skus=("S01",), **kwargs)


def rehash(data):
    data.snapshot_hash = digest(data.snapshot)


def lot(data, suffix):
    return next(b for b in data.snapshot.batches if b.id == "F03-S01-" + suffix)


def stock(data, batch):
    return next(s for s in data.snapshot.inventory if s.batch == batch)


def late(days):
    delay = TransitDelay(source="F03", destination="F01", days=days)
    return NetworkCase(id="late", transit_delays=(delay,))


def test_shared_physical_bounds_exact_sku_order_and_provenance(data):
    for n in ("0", "1"):
        stock(data, "F02-S01-" + n).quantity = 0
    rehash(data)
    before = data.model_dump_json()
    result = screen(data, stresses=(late(1),))
    assert data.model_dump_json() == before
    assert result.status == "screened"
    assert result.snapshot_hash == data.snapshot_hash
    assert result.policy == ForecastPolicy() and result.cases == (
        NetworkCase(id="base", demand_case="base"), late(1))
    assert [r.facility for r in result.recipients] == ["F01", "F02"]
    assert [(c.source, c.destination, c.batch) for c in result.candidates] == [
        ("F03", dst, "F03-S01-" + n) for dst in ("F01", "F02") for n in ("0", "1")]
    for c in result.candidates:
        assert c.sku == "S01"
        assert c.physical_upper_bound == stock(data, c.batch).quantity
        assert c.arrivals["base"] == result.origin + timedelta(days=1)
        assert c.arrivals["late"] == result.origin + timedelta(days=1 + (c.destination == "F01"))
        assert c.trip_cost_minor_units == 100
    data.snapshot.routes.reverse()
    data.snapshot.inventory.reverse()
    data.snapshot.history.reverse()
    data.snapshot.demand[0].units = [0] * 7
    data.scenarios[0].demand_overrides = []
    rehash(data)
    again = screen(data, stresses=(late(1),))
    assert again.candidates == result.candidates
    assert again.forecasts == result.forecasts
    assert again.baselines == result.baselines


def test_stale_forecast_same_origin_and_policy_mismatch(data):
    cached = screen(data).forecasts[0]
    key = cached.facility, cached.sku
    assert screen(data, supplied_forecasts={key: cached}).status == "screened"
    with pytest.raises(ValueError, match="differs"):
        screen(data, policy=ForecastPolicy(minimum_observations=20), supplied_forecasts={key: cached})
    for row in data.snapshot.history:
        if (row.facility, row.sku) == key and row.state == "observed":
            row.quantity += 1
    rehash(data)
    with pytest.raises(ValueError, match="differs"):
        screen(data, supplied_forecasts={key: cached})


def test_insufficient_history_abstains_for_entire_scope(data):
    for row in data.snapshot.history:
        if (row.facility, row.sku) == ("F02", "S01"):
            row.state, row.quantity = "missing", None
    rehash(data)
    result = screen(data)
    assert result.status == "insufficient_evidence"
    assert not result.candidates and not result.baselines and not result.recipients
    abstention, = (f for f in result.forecasts if isinstance(f, InsufficientEvidence))
    assert (abstention.facility, abstention.observed_days, abstention.missing_days) == ("F02", 0, 90)


def test_transient_stress_deficiency_and_same_day_receipts(data):
    s = data.snapshot
    for n in ("0", "1"):
        stock(data, "F03-S01-" + n).quantity = 0
    s.receipts.append(Receipt(id="restock", facility="F03", sku="S01", batch="F03-S01-0",
                              quantity=300, arrival=s.reference_date, status="confirmed"))
    rehash(data)
    base = screen(data, stresses=())
    assert not base.candidates
    assert any("opening 0" in e.reason and e.facility == "F03" for e in base.exclusions)
    stock(data, "F03-S01-0").quantity = 1
    rehash(data)
    assert screen(data, stresses=()).candidates[0].physical_upper_bound == 1
    stress = NetworkCase(id="delay", delays=(Delay(receipt_id="restock", days=1),))
    result = screen(data, stresses=(stress,))
    failure, = [e for e in result.exclusions if e.facility == "F03" and e.case == "delay"]
    assert failure.day == s.reference_date and "15 reserve shortfall" in failure.reason
    assert not result.candidates
    p = next(b.projection for b in result.baselines if b.facility == "F03" and b.case == "delay")
    assert p.days[-1].reserve_shortfall == 0


@pytest.mark.parametrize("status,life,eligible", [
    ("released", 4, True), ("released", 3, False), ("released", 0, False),
    ("quarantined", 50, False), ("recalled", 50, False)])
def test_opening_status_and_arrival_boundaries(data, status, life, eligible):
    b = lot(data, "0")
    b.status = status
    b.expiry = data.snapshot.reference_date + timedelta(days=life)
    stock(data, lot(data, "1").id).quantity = 300
    rehash(data)
    result = screen(data, stresses=(late(1),))
    assert any(c.batch == b.id for c in result.candidates) == eligible
    if not eligible:
        exclusion, = [e for e in result.exclusions if e.batch == b.id and e.destination == "F01"]
        assert "90" in exclusion.reason
        if life == 3:
            assert exclusion.case == "late" and "1 shelf days below 2" in exclusion.reason


@pytest.mark.parametrize("case,reason", [
    (NetworkCase(id="closed", closures=(Closure(source="F03", destination="F01"),)), "0 dispatchable"),
    (late(6), "offset 7")])
def test_all_cases_must_admit_route(data, case, reason):
    result = screen(data, stresses=(case,))
    assert not result.candidates
    assert any(e.case == case.id and reason in e.reason for e in result.exclusions)


@pytest.mark.parametrize("field,value,reason", [
    ("cases", 1, "2 exceeds"), ("facilities", 2, "3 exceeds"), ("candidates", 1, "2 exceeds"),
    ("lot_day_cases", 167, "168 exceeds"), ("lot_day_cases", 181, "182 exceeds")])
def test_caps_prevent_partial_result(data, field, value, reason):
    with pytest.raises(ValueError, match=reason):
        screen(data, limits=ScreeningLimits(**{field: value}))


def test_stale_stock_and_digest(data):
    stock(data, "F03-S01-0").as_of -= timedelta(days=10)
    with pytest.raises(ValueError, match="hash mismatch"):
        screen(data)
    rehash(data)
    with pytest.raises(ValueError, match="stale or future"):
        screen(data)


@pytest.mark.parametrize("flag", ["controlled", "temperature_sensitive"])
def test_prohibited_sku_fails_boundary(data, flag):
    object.__setattr__(data.snapshot.skus[0], flag, True)
    rehash(data)
    with pytest.raises(ValueError, match="unsupported product"):
        screen(data)


def test_reject_malformed_cases(data):
    with pytest.raises(ValueError, match="duplicate"):
        screen(data, stresses=(NetworkCase(id="base"),))
    with pytest.raises(ValueError, match="unknown transit"):
        screen(data, stresses=(NetworkCase(id="bad", transit_delays=(
            TransitDelay(source="F01", destination="F03", days=1),)),))


# CP 4.3 cases use only in-memory copies of the development snapshot.
def set_pair(data, site, amounts, demand, reserve):
    for n, units in enumerate(amounts):
        stock(data, f"{site}-S01-{n}").quantity = units
    next(f for f in data.snapshot.facilities if f.id == site).reserve_units_per_sku = reserve
    for row in data.snapshot.history:
        if row.facility == site and row.sku == "S01":
            row.state, row.quantity = "observed", demand


def tiny(data, supply=(3, 4), reserve=1):
    set_pair(data, "F03", supply, 0, reserve)
    set_pair(data, "F01", (0, 0), 1, 0)
    set_pair(data, "F02", (0, 0), 1, 0)
    rehash(data)
    return dict(facilities=("F01", "F02", "F03"), skus=("S01",), stresses=())


@pytest.mark.parametrize("supply,reserve", [((3, 4), 1), ((2, 2), 2), ((1, 3), 0)])
def test_primary_matches_exhaustive_four_line_allocations(data, supply, reserve):
    opts = tiny(data, supply, reserve)
    plan = opt.optimize(data, **opts)
    assert plan.status == "candidate_unvalidated" and plan.solver_status == "OPTIMAL"
    # Enumerate all four line quantities. Each empty recipient can serve six days after arrival.
    feasible = [14 - min(a+b, 6) - min(c+d, 6)
                for a, b, c, d in product(range(supply[0]+1), range(supply[1]+1),
                                          range(supply[0]+1), range(supply[1]+1))
                if a+c <= supply[0] and b+d <= supply[1] and a+b+c+d <= sum(supply)-reserve]
    assert sum(b.projection.total_unmet for b in plan.outcomes) == min(feasible)
    assert plan.returned_score == (10_000 * min(feasible) + 13) // 14
    assert plan.baseline_score == 10_000
    assert plan.snapshot_hash == data.snapshot_hash and plan.screening.origin == plan.origin
    assert sum(line.units for line in plan.allocations) <= sum(supply)-reserve


@pytest.mark.parametrize("fixed", [(2, 0, 2, 0), (2, 2, 1, 2)])
def test_forced_joint_overdraw_or_reserve_breach_is_infeasible(data, fixed):
    opts = tiny(data)
    sc = generate_candidates(data, **opts)
    primary = opt._build_primary(data.snapshot, sc, monotonic()+5)
    for var, units in zip(primary.variables, fixed, strict=True):
        primary.model.add(var == units)
    solver = cp_model.CpSolver()
    solver.parameters.num_search_workers = 1
    assert solver.solve(primary.model) == cp_model.INFEASIBLE


def test_transient_donor_floor_and_receipt_cannot_fund_dispatch(data):
    opts = tiny(data, (2, 0), reserve=1)
    s = data.snapshot
    s.receipts.append(Receipt(id="later", facility="F03", sku="S01", batch="F03-S01-0",
                              arrival=s.reference_date, quantity=100, status="confirmed"))
    rehash(data)
    base = opt.optimize(data, **opts)
    assert sum(x.units for x in base.allocations) == 2
    opts["stresses"] = (NetworkCase(id="later", demand_case="base", delays=(Delay(receipt_id="later", days=1),)),)
    late_plan = opt.optimize(data, **opts)
    assert sum(x.units for x in late_plan.allocations) == 1
    assert all(not b.projection.reserve_breach_dates for b in late_plan.outcomes if b.facility == "F03")


def test_fefo_tie_expiry_and_same_lot_receipt(data):
    opts = tiny(data, (4, 0), reserve=0)
    set_pair(data, "F01", (1, 4), 2, 0)
    s = data.snapshot
    for b in s.batches:
        if b.id.startswith("F01-S01"):
            b.expiry = s.reference_date + timedelta(days=2)
    # Same lot already exists at the destination. A confirmed expired receipt counts once.
    s.inventory.append(Stock(facility="F01", batch="F03-S01-0", quantity=1, as_of=s.reference_date))
    s.receipts.append(Receipt(id="expired", facility="F01", sku="S01", batch="F01-S01-0",
                              arrival=s.reference_date+timedelta(days=2), quantity=3, status="confirmed"))
    rehash(data)
    plan = opt.optimize(data, **{**opts, "facilities": ("F01", "F03")})
    assert plan.status == "candidate_unvalidated"
    p = next(b.projection for b in plan.outcomes if b.facility == "F01")
    assert [(r.batch, r.consumed) for r in p.days[0].batches] == [
        ("F01-S01-0", 1), ("F01-S01-1", 1), ("F03-S01-0", 0)]
    assert p.days[2].expiry_waste == 4
    assert p.total_unmet == 5


@pytest.mark.parametrize("opening", [120, 100])
def test_authored_signature_computed_under_both_arrivals(data, opening):
    from scripts.benchmark_optimization import signature

    s = data.snapshot
    assert str(s.reference_date) == "2026-12-01"
    sc = signature(data, opening)(monotonic() + 5)
    start = monotonic()
    plan = opt._primary_plan(s, sc, start, start + 5)
    assert plan.solver_status == "OPTIMAL" and plan.status == "candidate_unvalidated"
    assert plan.returned_score == 0 and plan.baseline_score > 0
    by_source = {a.source: a for a in plan.allocations}
    assert 160-opening <= by_source["F03"].units <= 100
    assert by_source["F04"].units <= 250
    assert sum(a.units for a in plan.allocations) >= 280-opening
    assert by_source["F04"].arrivals == {"base": s.reference_date+timedelta(days=3),
                                         "delayed": s.reference_date+timedelta(days=4)}
    assert all(not b.projection.total_unmet and not b.projection.reserve_breach_dates for b in plan.outcomes)


@pytest.mark.parametrize("raw,expected", [(cp_model.UNKNOWN, "no_transfer"), (cp_model.INFEASIBLE, "rejected"),
                                         (cp_model.MODEL_INVALID, "rejected")])
def test_nonincumbent_status_never_reads_solution(data, monkeypatch, raw, expected):
    opts = tiny(data)
    monkeypatch.setattr(cp_model.CpSolver, "solve", lambda self, model: raw)
    plan = opt.optimize(data, **opts)
    assert (plan.status, plan.solver_status, plan.allocations) == (expected, raw.name, ())
    assert plan.returned_score == plan.baseline_score and plan.outcomes == plan.screening.baselines


def test_feasible_incumbent_and_expired_budget(data, monkeypatch):
    opts = tiny(data)
    original = cp_model.CpSolver.solve

    def feasible(solver, model):
        assert solver.parameters.num_search_workers == 1 and solver.parameters.random_seed == 25
        assert 0 < solver.parameters.max_time_in_seconds < 5
        assert original(solver, model) == cp_model.OPTIMAL
        return cp_model.FEASIBLE

    monkeypatch.setattr(cp_model.CpSolver, "solve", feasible)
    plan = opt.optimize(data, **opts)
    assert plan.solver_status == "FEASIBLE" and plan.status == "candidate_unvalidated"
    start = monotonic()
    expired = opt._primary_plan(data.snapshot, plan.screening, start, start)
    assert expired.solver_status == "NOT_RUN" and not expired.allocations


def test_insufficient_abstains_before_solve(data):
    opts = tiny(data)
    for r in data.snapshot.history:
        if r.facility == "F01" and r.sku == "S01":
            r.state, r.quantity = "missing", None
    rehash(data)
    p = opt.optimize(data, **opts)
    assert p.status == "insufficient_evidence" and p.solver_status == "NOT_RUN"
    assert p.returned_score is None and not p.allocations and not p.outcomes


def test_deadline_after_solve_discards_incumbent(data, monkeypatch):
    opts = tiny(data)
    clock = [0.0]
    monkeypatch.setattr(opt, "monotonic", lambda: clock[0])
    original = cp_model.CpSolver.solve

    def past_deadline(solver, model):
        status = original(solver, model)
        clock[0] = 5.1
        return status

    monkeypatch.setattr(cp_model.CpSolver, "solve", past_deadline)
    plan = opt.optimize(data, **opts)
    assert plan.solver_status == "OPTIMAL" and plan.status == "no_transfer"
    assert plan.stages[0].bound is None and plan.best_bound is None
    assert not plan.allocations and "budget" in plan.reason
    assert plan.returned_score == plan.baseline_score


def test_scaled_primary_uses_each_sku_and_case_denominator(data):
    opts = tiny(data)
    set_pair(data, "F02", (0, 0), 3, 0)
    rehash(data)
    opts.update(skus=("S01", "S03"), stresses=(late(2),))
    p = opt.optimize(data, **opts)
    assert p.status == "candidate_unvalidated"
    assert p.scenario_weights == {"base": 1, "late": 1}
    for rows, expected in [(p.screening.baselines, p.baseline_score), (p.outcomes, p.returned_score)]:
        total = 0
        for case in ("base", "late"):
            for sku in opts["skus"]:
                projections = [r.projection for r in rows if r.case == case and r.sku == sku]
                demand = sum(day.demand for proj in projections for day in proj.days)
                unmet = sum(proj.total_unmet for proj in projections)
                total += (unmet * 10_000 + demand - 1) // demand
        assert expected == total


def test_solver_optimum_equal_to_baseline_returns_empty(data):
    opts = tiny(data, (1, 1), reserve=2)
    p = opt.optimize(data, **opts)
    assert p.solver_status == "OPTIMAL" and p.status == "no_transfer" and not p.allocations
    assert p.baseline_score == p.returned_score == 10_000


def test_inbound_supply_cannot_enable_onward_release(data):
    opts = tiny(data)
    s = data.snapshot
    set_pair(data, "F01", (1, 0), 1, 1)
    s.routes.append(Route(source="F01", destination="F02", lead_days=1, available=True, cost_minor_units=5))
    rehash(data)
    plan = opt.optimize(data, **opts)
    assert plan.status == "candidate_unvalidated"
    assert any(r.facility == "F01" for r in plan.screening.recipients)
    assert all(c.source == "F03" for c in plan.screening.candidates)
    assert all(a.source == "F03" for a in plan.allocations)


@pytest.mark.parametrize("supply,reserve", [((3, 4), 1), ((2, 2), 1), ((1, 3), 0)])
def test_all_stages_match_exhaustive_equity_and_canonical_vector(data, supply, reserve):
    opts = tiny(data, supply, reserve)
    p = opt.optimize(data, **opts)
    ref = []
    for x in product(*(range(n+1) for n in (*supply, *supply))):
        a, b, c, d = x
        if a+c > supply[0] or b+d > supply[1] or sum(x) > sum(supply)-reserve:
            continue
        served = (min(a+b, 6), min(c+d, 6))
        ref.append(((10_000 * (14-sum(served))+13)//14, -(10_000*min(served)//7), 0,
                    100 * sum(q > 0 for q in (a+b, c+d)), sum(x), sum(q > 0 for q in x), x))
    amounts = {(a.destination, a.batch): a.units for a in p.allocations}
    vector = tuple(amounts.get((c.destination, c.batch), 0) for c in p.screening.candidates)
    assert (*p.returned_objectives.order(), vector) == min(ref)
    assert p.lexicographic_optimal and not p.incomplete_stages
    assert p.returned_score == p.stages[0].value
    assert all(stage.locked and stage.bound == stage.value for stage in p.stages)
    data.snapshot.inventory.reverse()
    rehash(data)
    assert opt.optimize(data, **opts).allocations == p.allocations


def test_expiry_priority_can_require_two_lines(data):
    opts = tiny(data, (8, 8), 0)
    opts["facilities"] = ("F01", "F03")
    lot(data, "0").expiry = data.snapshot.reference_date + timedelta(days=4)
    rehash(data)
    p = opt.optimize(data, **opts)
    assert p.lexicographic_optimal
    assert [(a.batch, a.units) for a in p.allocations] == [("F03-S01-0", 3), ("F03-S01-1", 3)]
    assert p.returned_objectives.expiry == 3125  # five of sixteen units expire
    assert p.baseline_objectives.expiry == 5000
    assert (p.returned_score, p.returned_objectives.service) == (1429, 8571)


def test_equal_service_can_improve_expiry_alone(data):
    opts = tiny(data, (4, 0), 0)
    opts["facilities"] = ("F01", "F03")
    s = data.snapshot
    lot(data, "0").expiry = s.reference_date + timedelta(days=4)
    s.receipts.append(Receipt(id="restock", facility="F01", sku="S01", batch="F01-S01-0",
                              arrival=s.reference_date+timedelta(days=1), quantity=6, status="confirmed"))
    rehash(data)
    p = opt.optimize(data, **opts)
    assert p.status == "candidate_unvalidated" and p.lexicographic_optimal
    assert p.baseline_score == p.returned_score == 1429
    assert p.baseline_objectives.service == p.returned_objectives.service == 8571
    assert (p.baseline_objectives.expiry, p.returned_objectives.expiry) == (4000, 1000)
    assert p.returned_objectives.units == 3


def test_trip_cost_consolidates_batches_and_skus(data):
    opts = tiny(data, (3, 3), 0)
    s = data.snapshot
    set_pair(data, "F04", (6, 0), 0, 0)
    opts.update(facilities=("F02", "F03", "F04"), skus=("S01", "S02"))
    for site, amounts, demand in (("F02", (0, 0), 1), ("F03", (0, 6), 0), ("F04", (0, 0), 0)):
        for n, q in enumerate(amounts):
            stock(data, f"{site}-S02-{n}").quantity = q
        for row in s.history:
            if (row.facility, row.sku) == (site, "S02"):
                row.state, row.quantity = "observed", demand
    s.routes.append(Route(source="F04", destination="F02", lead_days=1, available=True, cost_minor_units=50))
    rehash(data)
    p = opt.optimize(data, **opts)
    assert p.lexicographic_optimal
    assert {a.source for a in p.allocations} == {"F03"}
    assert {a.sku for a in p.allocations} == {"S01", "S02"}
    assert (p.returned_objectives.cost, p.returned_objectives.units, p.returned_objectives.lines) == (100, 12, 3)


def test_zero_demand_scope_has_undefined_service(data):
    opts = tiny(data)
    p = opt.optimize(data, **{**opts, "facilities": ("F03",)})
    assert p.status == "no_transfer" and p.baseline_score == 0
    assert p.returned_objectives.service is None and "service" not in p.incomplete_stages


@pytest.mark.parametrize("interrupt", ["deadline", "feasible", "unknown"])
def test_later_stage_retains_checked_improvement_and_remaining_budget(data, monkeypatch, interrupt):
    opts = tiny(data)
    clock = [0.0]
    limits = []
    monkeypatch.setattr(opt, "monotonic", lambda: clock[0])
    original = cp_model.CpSolver.solve

    def limited(solver, model):
        limits.append(solver.parameters.max_time_in_seconds)
        clock[0] += 0.4
        status = original(solver, model)
        if len(limits) == 2:
            if interrupt == "deadline":
                clock[0] = 5.001
            elif interrupt == "feasible":
                return cp_model.FEASIBLE
            else:
                return cp_model.UNKNOWN
        return status

    monkeypatch.setattr(cp_model.CpSolver, "solve", limited)
    p = opt.optimize(data, **opts)
    assert len(limits) == 2 and limits[1] < limits[0] < 5
    assert not p.lexicographic_optimal and p.incomplete_stages[0] == "service"
    assert p.status == "candidate_unvalidated" and p.returned_score == p.stages[0].value
    assert p.stages[0].locked and not p.stages[1].locked
    if interrupt == "feasible":
        assert p.stages[1].value == p.returned_objectives.service
        assert p.stages[1].bound is not None


def test_secondary_integer_overflow_fails_closed(data):
    opts = tiny(data)
    next(r for r in data.snapshot.routes if r.destination == "F02").cost_minor_units = 1 << 62
    rehash(data)
    p = opt.optimize(data, **opts)
    assert p.status == "rejected" and not p.allocations and "integer range" in p.reason


def test_expiry_scores_use_separate_sku_denominators(data):
    opts = tiny(data, (8, 8), 0)
    opts.update(facilities=("F01", "F03"), skus=("S01", "S02"))
    lot(data, "0").expiry = data.snapshot.reference_date + timedelta(days=4)
    for site in opts["facilities"]:
        stock(data, f"{site}-S02-0").quantity = 50
        stock(data, f"{site}-S02-1").quantity = 0
    for row in data.snapshot.history:
        if row.sku == "S02" and row.facility in opts["facilities"]:
            row.state, row.quantity = "observed", 0
    rehash(data)
    p = opt.optimize(data, **opts)
    # S02 loses 50/100. S01 loses 5/16 under the checked allocation.
    assert p.baseline_objectives.expiry == 10_000
    assert p.returned_objectives.expiry == 5000 + 3125
    assert p.lexicographic_optimal and p.returned_objectives.service == 8571


@pytest.mark.parametrize("strategy,source,normal,delayed", [
    ("nearest", "F03", 0, 0), ("largest", "F04", 0, 40)])
def test_signature_greedy_comparators(strategy, source, normal, delayed):
    from scripts.benchmark_optimization import observe

    report = observe("signature", strategy)
    line, = report["allocations"]
    assert line.startswith(f"x/{source}/") and report["allocations"][line] == 160
    assert report["cases"]["base"]["unmet"] == normal
    assert report["cases"]["delayed"]["unmet"] == delayed
    for case in report["cases"].values():
        deficits = [(day, reserve) for _, _, day, _, reserve in case["donor_breaches"]]
        assert deficits == ([("2026-12-06", 18), ("2026-12-07", 60)] if strategy == "nearest" else [])


def test_unknown_service_bound_with_attainable_improvement(data, monkeypatch):
    opts = tiny(data, (6, 0), 0)
    completed = opt.optimize(data, **opts)
    assert completed.lexicographic_optimal and completed.returned_objectives.service == 4285

    clock = [0.0]
    original = opt._checked_outcomes

    def exhaust_after_primary(*args):
        rows = original(*args)
        # Leave the actual service solve 0.1 microseconds after its checking allowance.
        clock[0] = 4.9499999
        return rows

    monkeypatch.setattr(opt, "monotonic", lambda: clock[0])
    monkeypatch.setattr(opt, "_checked_outcomes", exhaust_after_primary)
    partial = opt.optimize(data, **opts)
    primary, service = partial.stages
    assert primary.locked and primary.value == completed.returned_score == partial.returned_score
    assert partial.allocations and partial.returned_objectives.service == 0
    assert service.status == "UNKNOWN" and service.value is None and not service.locked
    assert service.bound is None and not partial.lexicographic_optimal


@pytest.mark.parametrize("interrupt_cost", [False, True])
def test_large_integer_cost_bound(data, monkeypatch, interrupt_cost):
    opts = tiny(data, (6, 0), 0)
    opts["facilities"] = ("F02", "F03")
    cost = (1 << 55) + 5
    next(r for r in data.snapshot.routes if r.destination == "F02").cost_minor_units = cost
    rehash(data)
    if interrupt_cost:
        original = cp_model.CpSolver.solve
        calls = []

        def feasible_cost(solver, model):
            status = original(solver, model)
            calls.append(status)
            assert status == cp_model.OPTIMAL
            return cp_model.FEASIBLE if len(calls) == 4 else status

        monkeypatch.setattr(cp_model.CpSolver, "solve", feasible_cost)
    plan = opt.optimize(data, **opts)
    stage = next(r for r in plan.stages if r.name == "cost")
    assert stage.value == plan.returned_objectives.cost == cost
    if interrupt_cost:
        assert not stage.locked and (stage.bound is None or stage.bound <= cost)
    else:
        assert stage.locked and stage.bound == cost and type(stage.bound) is int


@pytest.mark.parametrize("mismatch", ["history", "identity", "policy"])
def test_supplied_forecast_checked_before_abstention(data, mismatch):
    opts = tiny(data)
    cached = opt.generate_candidates(data, **opts).forecasts[0]
    key = cached.facility, cached.sku
    assert key == ("F01", "S01")
    for row in data.snapshot.history:
        if (row.facility, row.sku) == ("F02", "S01"):
            row.state, row.quantity = "missing", None
        elif mismatch == "history" and (row.facility, row.sku) == key:
            row.quantity += 2
    if mismatch == "identity":
        cached = cached.model_copy(update={"facility": "F03"})
    if mismatch == "policy":
        opts["policy"] = ForecastPolicy(minimum_observations=20)
    rehash(data)
    with pytest.raises(ValueError, match="differs from current history or policy"):
        opt.optimize(data, supplied_forecasts={key: cached}, **opts)
    current = opt.generate_candidates(data, **opts).forecasts
    result = opt.optimize(data, supplied_forecasts={(p.facility, p.sku): p for p in current}, **opts)
    assert result.status == "insufficient_evidence" and not result.allocations
