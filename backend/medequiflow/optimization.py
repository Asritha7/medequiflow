"""Development-only day-zero screening and lexicographic continuity optimization."""
from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, timedelta
from fractions import Fraction
from time import monotonic
from typing import Literal

import ortools
from ortools.sat.python import cp_model
from pydantic import Field

from .envelope import PlanningCase
from .forecasting import DailyForecast, ForecastPolicy, InsufficientEvidence, forecast
from .models import Batch, Closure, Dataset, Delay, Id, Pair, Positive, Receipt, Record, Route, Units
from .projection import Projection, project
from .validation import batch_eligible, require, unique, validate


class TransitDelay(Closure):
    days: Units


class NetworkCase(Record):
    id: Id
    demand_case: Literal["base", "assumed_stress"] = "assumed_stress"
    delays: tuple[Delay, ...] = ()
    closures: tuple[Closure, ...] = ()
    transit_delays: tuple[TransitDelay, ...] = ()

    def for_source(self, source: str) -> PlanningCase:
        return PlanningCase(id=self.id, demand_case=self.demand_case, delays=self.delays,
                            closures=self.closures, transit_delays={
                                d.destination: d.days for d in self.transit_delays if d.source == source
                            })


class Candidate(Record):
    source: Id
    destination: Id
    sku: Id
    batch: Id
    physical_upper_bound: Positive
    arrivals: dict[str, date]
    trip_cost_minor_units: Units


class Exclusion(Pair):
    destination: Id | None = None
    batch: Id | None = None
    case: Id | None = None
    day: date | None = None
    reason: str


class Baseline(Pair):
    case: Id
    projection: Projection


class ScreeningLimits(Record):
    facilities: int = Field(default=12, ge=1, le=12)
    skus: int = Field(default=20, ge=1, le=20)
    cases: int = Field(default=4, ge=1, le=4)
    candidates: int = Field(default=2000, ge=1, le=2000)
    lot_day_cases: int = Field(default=100_000, ge=1, le=100_000)


class Screening(Record):
    model_version: Literal["candidate-screen-v1"] = "candidate-screen-v1"
    status: Literal["screened", "insufficient_evidence"]
    snapshot_hash: str
    snapshot_version: str
    policy_version: str
    split: Literal["development", "held_out"]
    seed: Units
    origin: date
    policy: ForecastPolicy
    cases: tuple[NetworkCase, ...]
    limits: ScreeningLimits
    forecasts: tuple[DailyForecast | InsufficientEvidence, ...]
    baselines: tuple[Baseline, ...] = ()
    recipients: tuple[Pair, ...] = ()
    candidates: tuple[Candidate, ...] = ()
    exclusions: tuple[Exclusion, ...] = ()


def _cap(label, count, limit):
    require(count <= limit, f"{label}: {count} exceeds limit {limit}")


def _scope(requested, known, limit, label):
    values = tuple(known if requested is None else requested)
    _cap(label, len(values), limit)
    require(values and len(values) == len(set(values)) and set(values) <= known,
            f"empty, duplicate or unknown {label}")
    return sorted(values)


def _route_arrivals(src: str, dst: str, route: Route | None, cases: list[PlanningCase], origin: date):
    arrivals = {}
    for case in cases:
        closed = any(c.source == src and c.destination == dst for c in case.closures)
        if not route or not route.available or closed:
            return {}, dict(case=case.id, day=origin, reason="unavailable direct route: 0 dispatchable units")
        days = route.lead_days + case.transit_delays.get(dst, 0)
        if days > 6:
            return {}, dict(case=case.id, day=origin, reason=f"arrival offset {days} exceeds last modeled offset 6")
        arrivals[case.id] = origin + timedelta(days=days)
    return arrivals, None


def _lot_exclusion(batch: Batch, quantity: int, origin: date, arrivals: dict[str, date], margin: int):
    if quantity == 0 or not batch_eligible(batch, origin, 1):
        return dict(day=origin, reason=f"opening {quantity}, {batch.status}, {(batch.expiry - origin).days} shelf days")
    for case_id, arrival in arrivals.items():
        if not batch_eligible(batch, arrival, margin):
            remaining = (batch.expiry - arrival).days
            return dict(case=case_id, day=arrival, reason=f"exclude {quantity} units: {remaining} shelf days below {margin}")
    return None


def generate_candidates(
    data: Dataset, *, facilities: tuple[str, ...] | None = None, skus: tuple[str, ...] | None = None,
    policy: ForecastPolicy = ForecastPolicy(), stresses: tuple[NetworkCase, ...] = (NetworkCase(id="stress"),),
    supplied_forecasts: Mapping[tuple[str, str], DailyForecast | InsufficientEvidence] | None = None,
    limits: ScreeningLimits = ScreeningLimits(), _deadline: float | None = None, _offline_origin: bool = False,
) -> Screening:
    """Raise ValueError on invalid input or exceeded caps; never return a partial screen."""
    limits = ScreeningLimits.model_validate(limits.model_dump())
    policy = ForecastPolicy.model_validate(policy.model_dump())
    s = data.snapshot
    require(_offline_origin or s.split == "development", "development split required")
    _cap("facilities", len(s.facilities), 12)
    _cap("skus", len(s.skus), 20)
    _cap("cases", 1 + len(stresses), limits.cases)
    # Records are mutable. Check field-level invariants again before cross-record validation.
    data = Dataset.model_validate(data.model_dump())
    validate(data, offline_origin=_offline_origin)
    s = data.snapshot
    sites = _scope(facilities, {f.id for f in s.facilities}, limits.facilities, "facilities")
    products = _scope(skus, {k.id for k in s.skus}, limits.skus, "skus")
    pairs = [(i, k) for i in sites for k in products]
    cases = (NetworkCase(id="base", demand_case="base"),
             *(NetworkCase.model_validate(c.model_dump()) for c in stresses))
    unique(cases, "id")
    edges = unique(s.routes, "source", "destination")
    receipts = unique(s.receipts, "id")
    for case in cases:
        require(unique(case.closures, "source", "destination").keys() <= edges.keys(), "unknown closure")
        require(unique(case.transit_delays, "source", "destination").keys() <= edges.keys(), "unknown transit delay")
        require(unique(case.delays, "receipt_id").keys() <= receipts.keys(), "unknown receipt delay")

    history = {pair: [] for pair in pairs}
    for row in s.history:
        key = row.facility, row.sku
        if key in history:
            history[key].append(row)
    predictions = {pair: forecast(rows, s.reference_date, policy) for pair, rows in history.items()}
    supplied = supplied_forecasts if supplied_forecasts is not None else {}
    require(supplied.keys() <= predictions.keys(), "forecast outside planning scope")
    for pair, cached in supplied.items():
        require(cached == predictions[pair], f"{pair}: forecast differs from current history or policy")
    return _screen_predictions(data, sites, predictions, cases, policy, limits, _deadline)


def _screen_predictions(data, sites, predictions, cases, policy, limits, _deadline):
    """Screen validated inputs with dated operational or benchmark-authored vectors."""
    s = data.snapshot
    edges = unique(s.routes, "source", "destination")
    evidence = dict(snapshot_hash=data.snapshot_hash, snapshot_version=s.version, policy_version=s.policy_version,
                    split=s.split, seed=s.seed, origin=s.reference_date, cases=cases, policy=policy, limits=limits,
                    forecasts=tuple(predictions.values()))
    if any(isinstance(p, InsufficientEvidence) for p in predictions.values()):
        return Screening(status="insufficient_evidence", **evidence)
    batches = unique(s.batches, "id")
    opening = defaultdict(dict)
    lots = {pair: set() for pair in predictions}
    for stock in s.inventory:
        pair = stock.facility, batches[stock.batch].sku
        if pair in lots:
            opening[pair][stock.batch] = stock.quantity
            lots[pair].add(stock.batch)
    for r in s.receipts:
        pair = r.facility, r.sku
        if pair in lots and r.status == "confirmed" and (r.arrival - s.reference_date).days < 7:
            lots[pair].add(r.batch)
    # Conservatively count all local lots in network and donor copies across all cases.
    visits_per_lot = 7 * len(cases)
    visits = 2 * visits_per_lot * sum(map(len, lots.values()))
    _cap("lot-day-case visits", visits, limits.lot_day_cases)
    baselines, exclusions = [], []
    deficient, recipients = set(), set()
    for pair, prediction in predictions.items():
        for case in cases:
            _check_time(_deadline)
            projection = project(s, prediction, demand_case=case.demand_case, delays=case.delays)
            baselines.append(Baseline(facility=pair[0], sku=pair[1], case=case.id, projection=projection))
            if projection.total_unmet:
                recipients.add(pair)
            breach = next((d for d in projection.days if d.unmet or d.reserve_shortfall), None)
            if breach:
                deficient.add(pair)
                exclusions.append(Exclusion(facility=pair[0], sku=pair[1], case=case.id, day=breach.day,
                                            reason=f"donor baseline: {breach.unmet} unmet, "
                                                   f"{breach.reserve_shortfall} reserve shortfall"))

    candidates = []
    for src in sites:
        _check_time(_deadline)
        local_cases = [case.for_source(src) for case in cases]
        for dst, sku in sorted(recipients):
            if src == dst or (src, sku) in deficient:
                continue
            context = dict(facility=src, destination=dst, sku=sku)
            route = edges.get((src, dst))
            arrivals, denied = _route_arrivals(src, dst, route, local_cases, s.reference_date)
            if denied:
                exclusions.append(Exclusion(**context, **denied))
                continue
            for lot, quantity in sorted(opening[src, sku].items()):
                denied = _lot_exclusion(batches[lot], quantity, s.reference_date, arrivals,
                                        s.min_arrival_shelf_days)
                if denied:
                    exclusions.append(Exclusion(**context, batch=lot, **denied))
                    continue
                _cap("eligible variables", len(candidates) + 1, limits.candidates)
                if lot not in lots[dst, sku]:
                    visits += visits_per_lot
                    _cap("lot-day-case visits", visits, limits.lot_day_cases)
                    lots[dst, sku].add(lot)
                candidates.append(Candidate(source=src, destination=dst, sku=sku, batch=lot,
                                            physical_upper_bound=quantity, arrivals=arrivals,
                                            trip_cost_minor_units=route.cost_minor_units))
    return Screening(status="screened", **evidence, baselines=tuple(baselines),
                     recipients=tuple(Pair(facility=i, sku=k) for i, k in sorted(recipients)),
                     candidates=tuple(sorted(candidates, key=lambda c: (c.source, c.destination, c.batch))),
                     exclusions=tuple(exclusions))


SCALE = 10_000
SECONDS = 5.0


def _check_time(deadline):
    if deadline is not None and monotonic() >= deadline:
        raise TimeoutError("five-second planning budget exhausted")


class Allocation(Candidate):
    dispatch: date
    units: Positive


class Objectives(Record):
    unmet: Units
    service: Units | None
    expiry: Units
    cost: Units
    units: Units
    lines: Units
    exact_unmet: Fraction
    exact_service: Fraction | None
    exact_expiry: Fraction

    def order(self):
        return self.unmet, -(self.service or 0), self.expiry, self.cost, self.units, self.lines


class StageResult(Record):
    name: str
    maximize: bool
    status: str
    value: int | None = None
    bound: int | None = None
    locked: bool = False
    seconds: float = 0


class PrimaryPlan(Record):
    model_version: Literal["primary-fefo-v1", "lex-fefo-v1"] = "primary-fefo-v1"
    baseline_objectives: Objectives | None = None
    returned_objectives: Objectives | None = None
    stages: tuple[StageResult, ...] = ()
    incomplete_stages: tuple[str, ...] = ()
    lexicographic_optimal: bool = False
    status: Literal["candidate_unvalidated", "no_transfer", "insufficient_evidence", "rejected"]
    reason: str
    solver_status: Literal["NOT_RUN", "OPTIMAL", "FEASIBLE", "UNKNOWN", "INFEASIBLE", "MODEL_INVALID"]
    solver_version: str = ortools.__version__
    workers: Literal[1] = 1
    solver_seed: Literal[25] = 25
    construction_seconds: float = 0
    budget_seconds: float = SECONDS
    runtime_seconds: float
    scenario_weights: dict[str, Positive]
    seed: Units
    policy: ForecastPolicy
    cases: tuple[NetworkCase, ...]
    snapshot_hash: str
    origin: date
    screening: Screening | None
    baseline_score: Units | None = None
    returned_score: Units | None = None
    best_bound: int | None = None
    allocations: tuple[Allocation, ...] = ()
    # Local fixed-allocation projections, including unresolved demand by site, SKU, case and day.
    outcomes: tuple[Baseline, ...] = ()


@dataclass
class _Ledger:
    # Daily expressions in BatchDay field order (excluding the batch ID).
    rows: list[dict]
    unmet: list


def _ledger(model, baseline, batches, margin, outgoing, incoming, incoming_bounds, deadline):
    """Use fixed no-transfer receipt events and variable internal movements for a single site/case."""
    first = baseline.days[0]
    balances = {b.batch: b.opening for b in first.batches}
    lots = sorted(set(balances) | incoming_bounds.keys(), key=lambda b: (batches[b].expiry, b))
    caps = {lot: balances.get(lot, 0) + incoming_bounds.get(lot, 0) for lot in lots}
    receipts = []
    for day in baseline.days:
        receipts.append({b.batch: b.arrivals for b in day.batches})
        for b in day.batches:
            caps[b.batch] += b.arrivals
    # A donor has no incoming candidate for this SKU: recipients have deficient baselines.
    # This ledger therefore also enforces the donor-only daily protection copy.
    require(not (outgoing and incoming_bounds), "incoming transfers cannot fund donor protection")
    rows, unmet = [], []
    for offset, day in enumerate(baseline.days):
        _check_time(deadline)
        remaining = day.demand
        daily = {}
        usable = []
        for lot in lots:
            _check_time(deadline)
            batch = batches[lot]
            opening = balances.get(lot, 0)
            withdrawn = outgoing.get(lot, 0) if offset == 0 else 0
            raw = receipts[offset].get(lot, 0) + incoming.get((day.day, lot), 0)
            available = opening - withdrawn
            expired = rejected = consumed = 0
            if batch.expiry <= day.day:
                expired = available + raw
                available = 0
            elif batch_eligible(batch, day.day, margin):
                available += raw
            else:
                rejected = raw
            if batch.status == "released" and batch.expiry > day.day:
                consumed = model.new_int_var(0, min(day.demand, caps[lot]), "served")
                model.add_min_equality(consumed, [available, remaining])
                after_service = model.new_int_var(0, day.demand, "remaining_demand")
                model.add(after_service == remaining - consumed)
                remaining = after_service
            closing = model.new_int_var(0, caps[lot], "closing")
            model.add(closing == available - consumed)
            usable_close = closing if batch.status == "released" else 0
            usable.append(usable_close)
            daily[lot] = (opening, withdrawn, raw, rejected, expired, consumed, closing, usable_close)
            balances[lot] = closing
        if outgoing:
            # All source baselines already satisfy these floors even with zero dispatch.
            model.add(remaining == 0)
            model.add(sum(usable) >= baseline.reserve_units)
        rows.append(daily)
        unmet.append(remaining)
    return _Ledger(rows, unmet)


def _totals(baselines):
    totals = defaultdict(lambda: [0, 0])
    for b in baselines:
        group = totals[b.case, b.sku]
        group[0] += sum(d.demand for d in b.projection.days)
        group[1] += b.projection.total_unmet
    return totals


def _scores(baselines):
    fractions = [Fraction(u, d) for d, u in _totals(baselines).values() if d]
    return (sum(-(-SCALE * f.numerator // f.denominator) for f in fractions), sum(fractions))


@dataclass
class _PrimaryModel:
    model: cp_model.CpModel
    variables: list
    ledgers: dict
    objective: object


def _build_primary(snapshot, screen, deadline):
    model = cp_model.CpModel()
    batches = unique(snapshot.batches, "id")
    outbound, inbound = defaultdict(lambda: defaultdict(list)), defaultdict(lambda: defaultdict(list))
    inbound_caps = defaultdict(lambda: defaultdict(int))
    variables = []
    stock = {(r.facility, r.batch): r.quantity for r in snapshot.inventory}
    # Conservative arithmetic bounds before constructing OR-Tools integer expressions.
    totals = _totals(screen.baselines)
    bound = sum(stock.values()) + sum(r.quantity for r in snapshot.receipts)
    bound += sum(c.physical_upper_bound for c in screen.candidates)
    bound += sum(f.reserve_units_per_sku for f in snapshot.facilities)
    require(bound < (1 << 60) and all(d * (SCALE + 1) < (1 << 60) for d, _ in totals.values()),
            "model exceeds supported integer range")
    for c in screen.candidates:
        x = model.new_int_var(0, c.physical_upper_bound, f"x_{c.source}_{c.destination}_{c.batch}")
        variables.append(x)
        outbound[c.source, c.sku][c.batch].append(x)
        inbound_caps[c.destination, c.sku][c.batch] += c.physical_upper_bound
        for case, arrival in c.arrivals.items():
            inbound[case, c.destination, c.sku][arrival, c.batch].append(x)
    outgoing = {}
    for pair, by_lot in outbound.items():
        outgoing[pair] = {lot: sum(lines) for lot, lines in by_lot.items()}
        for lot, withdrawal in outgoing[pair].items():
            model.add(withdrawal <= stock[pair[0], lot])
    ledgers = {}
    deficits = defaultdict(list)
    for b in screen.baselines:
        _check_time(deadline)
        pair = b.facility, b.sku
        key = b.case, *pair
        if pair in outgoing or pair in inbound_caps:
            arrivals = {k: sum(v) for k, v in inbound[key].items()}
            ledger = _ledger(model, b.projection, batches, snapshot.min_arrival_shelf_days,
                             outgoing.get(pair, {}), arrivals, inbound_caps.get(pair, {}), deadline)
            ledgers[key] = ledger
            deficits[b.case, b.sku].extend(ledger.unmet)
        else:
            deficits[b.case, b.sku].append(b.projection.total_unmet)
    terms = []
    for group, (demand, _) in totals.items():
        if demand:
            unmet = model.new_int_var(0, demand, "weekly_unmet")
            model.add(unmet == sum(deficits[group]))
            score = model.new_int_var(0, SCALE, "normalized_unmet")
            model.add_division_equality(score, SCALE * unmet + demand - 1, demand)
            terms.append(score)
    objective = sum(terms)
    model.minimize(objective)
    return _PrimaryModel(model, variables, ledgers, objective)


def _fixed_outcomes(snapshot, screen, allocations, deadline):
    """Use site-local projections to score fixed movements in the selected cases."""
    predictions = {(f.facility, f.sku): f for f in screen.forecasts}
    cases = unique(screen.cases, "id")
    withdrawals = defaultdict(lambda: defaultdict(int))
    arriving = defaultdict(list)
    for line in allocations:
        withdrawals[line.source, line.sku][line.batch] += line.units
        arriving[line.destination, line.sku].append(line)
    outcomes = []
    for b in screen.baselines:
        _check_time(deadline)
        pair = b.facility, b.sku
        if pair not in arriving and pair not in withdrawals:
            outcomes.append(b)
            continue
        case = cases[b.case]
        # project() takes site-local movements. Transfer receipts keep batch identity,
        # including when the recipient already holds the same lot.
        receipts = list(snapshot.receipts)
        used_ids = {r.id for r in receipts}
        index = 0
        for line in arriving[pair]:
            while f"T{index}" in used_ids:
                index += 1
            receipts.append(Receipt(id=f"T{index}", facility=b.facility, sku=b.sku, batch=line.batch,
                                    arrival=line.arrivals[b.case], quantity=line.units, status="confirmed"))
            index += 1
        local = snapshot.model_copy(update={"receipts": receipts})
        p = project(local, predictions[pair], demand_case=case.demand_case, delays=case.delays,
                    withdrawals=withdrawals[pair])
        outcomes.append(Baseline(facility=b.facility, sku=b.sku, case=b.case, projection=p))
    return tuple(outcomes)


def _checked_outcomes(snapshot, screen, primary, solver, allocations, deadline):
    outcomes = _fixed_outcomes(snapshot, screen, allocations, deadline)
    donors = {(line.source, line.sku) for line in allocations}
    recipients = {(line.destination, line.sku) for line in allocations}
    require(donors.isdisjoint(recipients), "incoming transfers cannot fund donor protection")
    for b in outcomes:
        ledger = primary.ledgers.get((b.case, b.facility, b.sku))
        if ledger is None:
            continue
        p = b.projection
        for rows, remaining, day in zip(ledger.rows, ledger.unmet, p.days, strict=True):
            expected = {r.batch: (r.opening, r.withdrawn, r.arrivals, r.rejected_arrivals, r.expired,
                                  r.consumed, r.closing, r.usable_closing) for r in day.batches}
            require(expected.keys() <= rows.keys(), "missing solver batch")
            for lot, expressions in rows.items():
                _check_time(deadline)
                actual = tuple(solver.value(e) for e in expressions)
                require(actual == expected.get(lot, (0,) * 8), "solver and local FEFO rows disagree")
            require(solver.value(remaining) == day.unmet, "unmet mismatch")
            if (b.facility, b.sku) in donors:
                require(not day.unmet and not day.reserve_shortfall,
                        "donor protection mismatch")
    return outcomes


def _supply_denominators(rows):
    """Frozen external physical supply per case/SKU, including blocked/expired stock."""
    supply = defaultdict(int)
    for entry in rows:
        days = entry.projection.days
        supply[entry.case, entry.sku] += days[0].opening + sum(d.arrivals for d in days)
    return supply


def _metrics(rows, allocations, supply):
    unmet, exact_unmet = _scores(rows)
    service = None
    waste = defaultdict(int)
    for entry in rows:
        days = entry.projection.days
        demand = sum(d.demand for d in days)
        if demand:
            fraction = Fraction(demand - entry.projection.total_unmet, demand)
            service = fraction if service is None else min(service, fraction)
        waste[entry.case, entry.sku] += sum(d.expiry_waste for d in days)
    expiry = 0
    exact_expiry = Fraction(0)
    for key, amount in waste.items():
        require(amount <= supply[key], "expiry exceeds external supply")
        if supply[key]:
            expiry += (SCALE * amount + supply[key] - 1) // supply[key]
            exact_expiry += Fraction(amount, supply[key])
    trips = {(a.source, a.destination): a.trip_cost_minor_units for a in allocations}
    return Objectives(unmet=unmet, exact_unmet=Fraction(exact_unmet), exact_service=service,
                      service=None if service is None else int(SCALE * service), expiry=expiry,
                      exact_expiry=exact_expiry, cost=sum(trips.values()),
                      units=sum(a.units for a in allocations), lines=len(allocations))


def _qualifies(candidate, baseline):
    if candidate.exact_unmet > baseline.exact_unmet:
        return False
    if candidate.unmet != baseline.unmet:
        return candidate.unmet < baseline.unmet and candidate.exact_unmet < baseline.exact_unmet
    if baseline.exact_service is not None and candidate.exact_service < baseline.exact_service:
        return False
    if candidate.service != baseline.service:
        return candidate.service > baseline.service
    return candidate.expiry < baseline.expiry and candidate.exact_expiry < baseline.exact_expiry


@dataclass
class _Stage:
    name: str
    expression: object
    maximize: bool = False


def _secondary_stages(primary, screen, supply, deadline):
    m = primary.model
    costs = {(c.source, c.destination): c.trip_cost_minor_units for c in screen.candidates}
    require(sum(costs.values()) < (1 << 60) and all(n * (SCALE + 1) < (1 << 60) for n in supply.values()),
            "secondary objective exceeds supported integer range")
    services, expiry_terms = [], []
    waste = defaultdict(list)
    for b in screen.baselines:
        _check_time(deadline)
        ledger = primary.ledgers.get((b.case, b.facility, b.sku))
        demand = sum(day.demand for day in b.projection.days)
        if demand:
            if ledger is None:
                services.append(SCALE * (demand - b.projection.total_unmet) // demand)
            else:
                served = m.new_int_var(0, demand, "weekly_served")
                m.add(served == demand - sum(ledger.unmet))
                score = m.new_int_var(0, SCALE, "service_points")
                m.add_division_equality(score, SCALE * served, demand)
                services.append(score)
        if ledger is None:
            waste[b.case, b.sku].append(sum(d.expiry_waste for d in b.projection.days))
        else:
            for day in ledger.rows:
                waste[b.case, b.sku].extend(row[4] for row in day.values())
    stages = []
    if services:
        worst = m.new_int_var(0, SCALE, "worst_service")
        m.add_min_equality(worst, services)
        stages.append(_Stage("service", worst, True))
    for key, denominator in supply.items():
        if denominator:
            expired = m.new_int_var(0, denominator, "expired_units")
            m.add(expired == sum(waste[key]))
            points = m.new_int_var(0, SCALE, "expiry_points")
            m.add_division_equality(points, SCALE * expired + denominator - 1, denominator)
            expiry_terms.append(points)
    lines = []
    by_route = defaultdict(list)
    ties = []
    for c, x in zip(screen.candidates, primary.variables, strict=True):
        used = m.new_bool_var("line_used")
        m.add(x >= 1).only_enforce_if(used)
        m.add(x == 0).only_enforce_if(used.Not())
        lines.append(used)
        by_route[c.source, c.destination].append(used)
        ties.append(_Stage(f"x/{c.source}/{c.destination}/{c.batch}", x))
    cost_terms = []
    for route, route_lines in by_route.items():
        used = m.new_bool_var("trip_used")
        m.add_max_equality(used, route_lines)
        cost_terms.append(costs[route] * used)
    return stages + [_Stage("expiry", sum(expiry_terms)), _Stage("cost", sum(cost_terms)),
                     _Stage("units", sum(primary.variables)), _Stage("lines", sum(lines))] + ties


def _primary_plan(snapshot, screen, start, deadline, *, primary_only=True):
    version = "primary-fefo-v1" if primary_only else "lex-fefo-v1"
    common = dict(snapshot_hash=screen.snapshot_hash, origin=screen.origin, screening=screen,
                  seed=screen.seed, policy=screen.policy, cases=screen.cases, model_version=version,
                  scenario_weights={case.id: 1 for case in screen.cases})
    construction_seconds = 0.0
    baseline = best = None
    best_vector = (0,) * len(screen.candidates)
    best_lines, best_rows = (), screen.baselines
    reports = []
    required = ["unmet"]
    if not primary_only:
        required.extend(["service", "expiry", "cost", "units", "lines"])
        required.extend(f"x/{c.source}/{c.destination}/{c.batch}" for c in screen.candidates)

    def result(reason, *, rejected=False, insufficient=False, optimal=False):
        returned = baseline if rejected else best
        allocations = () if rejected else best_lines
        status = "candidate_unvalidated" if allocations else "no_transfer"
        if rejected or insufficient:
            status = "rejected" if rejected else "insufficient_evidence"
        locked = {r.name for r in reports if r.locked}
        return PrimaryPlan(**common, construction_seconds=construction_seconds, status=status, reason=reason, stages=tuple(reports),
                           incomplete_stages=tuple(n for n in required if n not in locked),
                           lexicographic_optimal=optimal and not primary_only,
                           solver_status=reports[-1].status if reports else "NOT_RUN",
                           baseline_objectives=baseline, returned_objectives=returned,
                           baseline_score=baseline.unmet if baseline else None,
                           returned_score=returned.unmet if returned else None,
                           best_bound=reports[0].bound if reports else None, allocations=allocations,
                           outcomes=screen.baselines if rejected else best_rows, runtime_seconds=monotonic() - start)

    if screen.status == "insufficient_evidence":
        return result("insufficient current forecast evidence", insufficient=True)
    try:
        supply = _supply_denominators(screen.baselines)
        baseline = best = _metrics(screen.baselines, (), supply)
        if baseline.service is None and "service" in required:
            required.remove("service")
        if not screen.candidates:
            return result("no eligible candidate lines")
        build_start = monotonic()
        try:
            primary = _build_primary(snapshot, screen, deadline)
            stages = [_Stage("unmet", primary.objective)]
            if not primary_only:
                stages.extend(_secondary_stages(primary, screen, supply, deadline))
        finally:
            construction_seconds = monotonic() - build_start
        solver = cp_model.CpSolver()
        solver.parameters.num_search_workers = 1
        solver.parameters.random_seed = 25
        solver.parameters.randomize_search = False
        solver.parameters.absolute_gap_limit = 0
        solver.parameters.relative_gap_limit = 0
        for stage in stages:
            if stage.maximize:
                primary.model.maximize(stage.expression)
            else:
                primary.model.minimize(stage.expression)
            stage_start = monotonic()
            remaining = deadline - stage_start - 0.05
            if remaining <= 0:
                raise TimeoutError("planning budget exhausted before next stage")
            solver.parameters.max_time_in_seconds = remaining
            status = solver.solve(primary.model)
            report = StageResult(name=stage.name, maximize=stage.maximize, status=solver.status_name(status),
                                 seconds=monotonic() - stage_start)
            reports.append(report)
            if status in (cp_model.MODEL_INVALID, cp_model.INFEASIBLE):
                return result(f"{stage.name} returned {report.status}", rejected=True)
            if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
                return result(f"{stage.name} has no solver incumbent")
            _check_time(deadline)
            report.value = solver.value(stage.expression)
            vector = tuple(solver.value(x) for x in primary.variables)
            allocations = tuple(Allocation(**c.model_dump(), dispatch=screen.origin, units=q)
                                for c, q in zip(screen.candidates, vector, strict=True) if q)
            rows = _checked_outcomes(snapshot, screen, primary, solver, allocations, deadline)
            values = _metrics(rows, allocations, supply)
            for metric in stages:
                if metric.name.startswith("x/"):
                    break
                require(solver.value(metric.expression) == getattr(values, metric.name),
                        f"{metric.name} differs from fixed-plan accounting")
            _check_time(deadline)
            if (_qualifies(values, baseline) and (not primary_only or values.unmet < baseline.unmet)
                    and (values.order(), vector) < (best.order(), best_vector)):
                best, best_vector, best_lines, best_rows = values, vector, allocations, rows
            if status == cp_model.FEASIBLE:
                # The dual is exported as binary64. Report only exactly representable
                # integer bounds on the correct side of the checked incumbent.
                dual = solver.best_objective_bound
                if abs(dual) < (1 << 53) and dual.is_integer():
                    if (dual >= report.value if stage.maximize else dual <= report.value):
                        report.bound = int(dual)
                return result(f"{stage.name} incumbent checked; optimum unproven")
            primary.model.add(stage.expression == report.value)
            report.locked = True
            report.bound = report.value
        if best_vector != vector and best_lines:
            return result("final witness failed improvement criteria; retained an earlier checked improvement")
        return result("completed requested objective stages" if best_lines else "no qualifying modeled improvement",
                      optimal=best_vector == vector)
    except TimeoutError as exc:
        return result(str(exc))
    except (ValueError, OverflowError) as exc:
        return result(str(exc), rejected=True)

def optimize(
    data: Dataset, *, facilities: tuple[str, ...] | None = None, skus: tuple[str, ...] | None = None,
    policy: ForecastPolicy = ForecastPolicy(), stresses: tuple[NetworkCase, ...] = (NetworkCase(id="stress"),),
    supplied_forecasts: Mapping[tuple[str, str], DailyForecast | InsufficientEvidence] | None = None,
    limits: ScreeningLimits = ScreeningLimits(), primary_only: bool = False,
    outer_deadline: float | None = None,
) -> PrimaryPlan:
    """Screen a fresh snapshot and solve the requested objective stages within one shared budget."""
    def prepare(snapshot_data, deadline):
        return generate_candidates(snapshot_data, facilities=facilities, skus=skus, policy=policy,
                                   stresses=stresses, supplied_forecasts=supplied_forecasts,
                                   limits=limits, _deadline=deadline)

    return _solve_with_screen(data, prepare, policy, stresses, primary_only, outer_deadline)


def _solve_with_screen(data, prepare, policy, stresses, primary_only, outer_deadline):
    start = monotonic()
    deadline = start + SECONDS if outer_deadline is None else min(start + SECONDS, outer_deadline)
    snapshot_data = data.model_copy(deep=True)
    try:
        screen = prepare(snapshot_data, deadline)
    except TimeoutError as exc:
        cases = (NetworkCase(id="base", demand_case="base"), *stresses)
        return PrimaryPlan(status="no_transfer", solver_status="NOT_RUN", reason=str(exc),
                           model_version="primary-fefo-v1" if primary_only else "lex-fefo-v1",
                           incomplete_stages=("unmet",) if primary_only else
                           ("unmet", "service", "expiry", "cost", "units", "lines", "canonical"),
                           snapshot_hash=snapshot_data.snapshot_hash, origin=snapshot_data.snapshot.reference_date,
                           seed=snapshot_data.snapshot.seed, policy=policy, cases=cases,
                           scenario_weights={case.id: 1 for case in cases},
                           screening=None, runtime_seconds=monotonic() - start)
    return _primary_plan(snapshot_data.snapshot, screen, start, deadline, primary_only=primary_only)
