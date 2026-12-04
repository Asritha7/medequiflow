"""Independent seven-day replay of a fixed, simulated development allocation."""
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from importlib.metadata import version
import hashlib
import json
from fractions import Fraction
from itertools import product
from math import ceil, floor, isfinite
from time import monotonic
from typing import Literal, NamedTuple, NotRequired, TypedDict

from pydantic import ConfigDict, Field, TypeAdapter

from .forecasting import DailyForecast, ForecastPolicy, InsufficientEvidence, forecast
from .models import Batch, Closure, Dataset, Delay, Demand, Id, Pair, Receipt, Record, Route, Snapshot, Units
from .optimization import Allocation, Candidate, Exclusion, NetworkCase, Objectives, ScreeningLimits, StageResult, TransitDelay
from .validation import batch_eligible, digest as snapshot_digest, require, unique, validate


class Operational(Record):
    source: Literal["forecast"]
    estimates: tuple[DailyForecast | InsufficientEvidence, ...] = ()


class AuthoredWeek(Demand):
    case: Id


class Demonstration(Record):
    source: Literal["authored_demo"]
    version: Literal["demo-v1"]
    assumptions: str = Field(min_length=1)
    snapshot_hash: str
    dates: tuple[date, ...]
    loads: tuple[AuthoredWeek, ...]


class ReplayRequest(Record):
    snapshot_hash: str
    origin: date
    facilities: tuple[Id, ...]
    skus: tuple[Id, ...]
    cases: tuple[NetworkCase, ...]
    policy: ForecastPolicy
    demand: Operational | Demonstration = Field(discriminator="source")
    limits: ScreeningLimits = ScreeningLimits()
    optimizer_version: Literal["lex-fefo-v1", "primary-fefo-v1"]
    forecast_version: Literal["rolling-mean-v1"] = "rolling-mean-v1"
    projection_version: Literal["daily-fefo-v1"] = "daily-fefo-v1"
    screen_version: Literal["candidate-screen-v1"] = "candidate-screen-v1"
    replay_version: Literal["network-replay-v1"] = "network-replay-v1"


class _ProducerMetadata(Record):
    # Only the independently checked fields are loaded into these header records.
    model_config = ConfigDict(extra="ignore")
    snapshot_hash: str
    origin: date
    seed: Units
    policy: ForecastPolicy
    cases: tuple[NetworkCase, ...]


class _ScreenClaims(_ProducerMetadata):
    model_version: str
    snapshot_version: str
    policy_version: str
    split: str
    limits: ScreeningLimits
    forecasts: tuple[DailyForecast | InsufficientEvidence, ...]


class _AllocationReceipt(Record):
    model_config = ConfigDict(extra="ignore")
    allocations: tuple[Allocation, ...]


class _PlanClaims(_ProducerMetadata):
    model_version: str
    scenario_weights: dict[str, int]
    screening: _ScreenClaims | None
    allocations: tuple[Allocation, ...]


class _AssessedScreen(_ScreenClaims):
    recipients: tuple[Pair, ...]
    candidates: tuple[Candidate, ...]
    exclusions: tuple[Exclusion, ...]


class _AssessmentClaims(_PlanClaims):
    screening: _AssessedScreen | None
    solver_version: str
    workers: int
    solver_seed: int
    best_bound: int | None
    reason: str = Field(min_length=1)
    budget_seconds: float
    runtime_seconds: float = Field(ge=0)
    construction_seconds: float = Field(ge=0)
    status: Literal["candidate_unvalidated", "no_transfer", "rejected", "insufficient_evidence"]
    solver_status: Literal["NOT_RUN", "OPTIMAL", "FEASIBLE", "UNKNOWN", "INFEASIBLE", "MODEL_INVALID"]
    baseline_objectives: Objectives | None
    returned_objectives: Objectives | None
    baseline_score: Units | None
    returned_score: Units | None
    stages: tuple[StageResult, ...]
    incomplete_stages: tuple[str, ...]
    lexicographic_optimal: bool


_SOLVER_VERSION = version("ortools")
_FRACTION_FIELDS = ("exact_unmet", "exact_service", "exact_expiry")
_EXACT_FIELDS = {*_FRACTION_FIELDS, "mean_units_per_day", "assumed_stress_multiplier"}


class _Unavailable(ValueError):
    pass


@dataclass(frozen=True)
class OriginalRequest:
    """Capture the original dataset and ReplayRequest as immutable JSON bytes."""
    dataset: bytes
    manifest: bytes


class LotDay(NamedTuple):
    facility: str
    sku: str
    day: date
    batch: str
    opening: int
    dispatched: int
    external: int
    incoming: int
    expired: int
    rejected: int
    consumed: int
    closing: int
    usable: int


class PairDay(NamedTuple):
    facility: str
    sku: str
    day: date
    demand: int
    served: int
    unmet: int
    usable: int
    reserve_shortfall: int


class TransitDay(NamedTuple):
    source: str
    destination: str
    batch: str
    day: date
    opening: int
    dispatched: int
    delivered: int
    closing: int


class Balance(NamedTuple):
    batch: str
    day: date
    opening_with_transit: int
    external: int
    expired: int
    rejected: int
    consumed: int
    onsite: int
    transit: int


@dataclass(frozen=True)
class Arm:
    lots: tuple[LotDay, ...]
    pairs: tuple[PairDay, ...]
    transit: tuple[TransitDay, ...]
    conservation: tuple[Balance, ...]


class MatchedCase(NamedTuple):
    case: str
    baseline: Arm
    candidate: Arm


def _time(deadline):
    if monotonic() >= deadline:
        raise TimeoutError("DEADLINE: incomplete network replay")


def _object(items):
    obj = dict(items)
    require(len(obj) == len(items), "duplicate JSON key")
    return obj


def _decimal_text(number):
    # Avoid Decimal.normalize(), which can round under the active decimal context.
    text = format(number, "f")
    return text.rstrip("0").rstrip(".") if "." in text else text


def _check_json(raw, deadline):
    # Validate ambiguity and depth before constructing typed domain records.
    try:
        root = json.loads(raw, object_pairs_hook=_object, parse_float=Decimal, parse_constant=_invalid_number)
    except (RecursionError, OverflowError) as exc:
        raise ValueError("JSON input limit") from exc

    def visit(node, depth):
        require(depth <= 32, "JSON depth limit")
        if isinstance(node, (list, dict)):
            items = node.items() if isinstance(node, dict) else enumerate(node)
            for index, (key, item) in enumerate(items):
                if index % 512 == 0 and len(node) >= 512:
                    _time(deadline)
                if key in ("runtime_seconds", "construction_seconds", "seconds") and isinstance(item, (int, Decimal)):
                    require(item >= 0, "negative reported time")
                if key in _EXACT_FIELDS and isinstance(item, (str, Decimal)):
                    # Bound the exponent before a rational parser can expand it.
                    token = str(item)
                    require(len(token) <= 4096, "exact number length limit")
                    if "/" not in token or key == "assumed_stress_multiplier":
                        try:
                            number = Decimal(token)
                        except InvalidOperation as exc:
                            raise ValueError("invalid exact number") from exc
                        require(number.is_finite() and abs(number.as_tuple().exponent) <= 4096,
                                "invalid exact decimal")
                    node[key] = _decimal_text(number) if key == "assumed_stress_multiplier" else token
                elif isinstance(item, Decimal):
                    require(key != "budget_seconds" or item == 5, "solver budget mismatch")
                    value = float(item)
                    require(isfinite(value), "nonfinite number")
                    node[key] = value
                else:
                    visit(item, depth + 1)
        elif type(node) is int:
            require(abs(node) < 2**60, "integer limit")

    visit(root, 0)
    return root


def _record(schema, payload):
    # JSON-mode validation preserves strict ISO dates and array-to-tuple handling.
    return schema.model_validate_json(json.dumps(payload, separators=(",", ":"), allow_nan=False))


def _invalid_number(value):
    raise ValueError(f"invalid JSON number {value}")


def _demand(s, req, pairs, dates, deadline, reported):
    histories = defaultdict(list)
    for row in s.history:
        histories[row.facility, row.sku].append(row)
    if isinstance(req.demand, Demonstration):
        demo = req.demand
        require(demo.snapshot_hash == req.snapshot_hash and demo.dates == dates, "demo provenance")
        loads = unique(demo.loads, "case", "facility", "sku")
        require(set(loads) == {(c.id, *p) for c in req.cases for p in pairs}, "demo coverage")
        for pair, claim in reported.items():
            _time(deadline)
            template = forecast(histories[pair], req.origin, req.policy)
            require(isinstance(template, DailyForecast) and isinstance(claim, DailyForecast)
                    and claim == template.model_copy(update={"base_units": claim.base_units,
                                                             "assumed_stress_units": claim.assumed_stress_units}),
                    "demo forecast template mismatch")
            require(all(len(week) == 7 and all(n >= 0 for n in week)
                        for week in (claim.base_units, claim.assumed_stress_units)), "invalid demo demand vector")
            for case in req.cases:
                vector = claim.base_units if case.demand_case == "base" else claim.assumed_stress_units
                require(tuple(loads[case.id, *pair].units) == vector, "authored demand mismatch")
        return {key: tuple(row.units) for key, row in loads.items()}

    supplied = unique(req.demand.estimates, "facility", "sku")
    require(supplied.keys() <= set(pairs), "forecast outside scope")
    vectors = {}
    missing = []
    for pair in pairs:
        _time(deadline)
        prediction = forecast(histories[pair], req.origin, req.policy)
        require(pair not in supplied or supplied[pair] == prediction, "forecast mismatch")
        require(pair not in reported or reported[pair] == prediction, "reported forecast mismatch")
        if isinstance(prediction, InsufficientEvidence):
            missing.append(pair)
            continue
        for case in req.cases:
            vector = prediction.base_units if case.demand_case == "base" else prediction.assumed_stress_units
            vectors[case.id, *pair] = vector
    if missing:
        raise _Unavailable(f"insufficient forecast evidence: {missing}")
    return vectors


def _external_arrivals(origin, receipts, delays, pairs):
    external = Counter()
    for r in receipts.values():
        if (r.facility, r.sku) in pairs and r.status == "confirmed":
            offset = (r.arrival - origin).days + (delays[r.id].days if r.id in delays else 0)
            if offset < 7:
                external[offset, r.facility, r.batch] += r.quantity
    return external


def _movements(s, req, case, lines, opening, batches, routes, receipts, pairs):
    closed = unique(case.closures, "source", "destination")
    extra = unique(case.transit_delays, "source", "destination")
    delays = unique(case.delays, "receipt_id")
    require(closed.keys() <= routes.keys() and extra.keys() <= routes.keys(), "unknown case edge")
    require(delays.keys() <= receipts.keys(), "unknown delayed receipt")
    external = _external_arrivals(req.origin, receipts, delays, pairs)

    outgoing = Counter()
    schedule = []
    for a in lines:
        edge = a.source, a.destination
        require((a.source, a.sku) in pairs and (a.destination, a.sku) in pairs, "line outside scope")
        require(a.batch in batches and batches[a.batch].sku == a.sku, "line batch SKU")
        route = routes.get(edge)
        require(route is not None and route.available and edge not in closed, "route unavailable")
        lead = route.lead_days + (extra[edge].days if edge in extra else 0)
        require(1 <= lead <= 6 and a.dispatch == req.origin, "invalid movement date")
        arrival = req.origin + timedelta(days=lead)
        require(a.arrivals.get(case.id) == arrival, "arrival mismatch")
        batch = batches[a.batch]
        if not batch_eligible(batch, arrival, s.min_arrival_shelf_days):
            if batch.status != "released":
                finding = Finding("BATCH_STATUS", "batch status", batch.status, "released", case.id,
                                  a.destination, a.sku, arrival, a.batch)
            else:
                finding = Finding("SHELF_LIFE", "remaining days", (batch.expiry-arrival).days,
                                  s.min_arrival_shelf_days, case.id, a.destination, a.sku, arrival, a.batch)
            raise _MovementError("batch ineligible at arrival", finding)
        key = a.source, a.batch
        outgoing[key] += a.units
        if outgoing[key] > opening.get(key, 0):
            raise _MovementError("opening batch overdraw", Finding("BATCH_OVERDRAW", "joint dispatch units",
                                 outgoing[key], opening.get(key, 0), case.id, a.source, a.sku, req.origin, a.batch))
        require(a.physical_upper_bound == opening[key] and a.trip_cost_minor_units == route.cost_minor_units,
                "physical bound or trip cost mismatch")
        schedule.append((a, lead))
    return external, schedule


def _arm(case, dates, pairs, opening, batches, reserves, margin, external, schedule, demand, deadline):
    stock = opening.copy()
    for _, site, lot in external:
        stock.setdefault((site, lot), 0)
    for line, _ in schedule:
        stock.setdefault((line.destination, line.batch), 0)
    lots = defaultdict(list)
    network = Counter()
    for (site, lot), quantity in stock.items():
        lots[site, batches[lot].sku].append(lot)
        network[lot] += quantity
    for ids in lots.values():
        ids.sort(key=lambda lot: (batches[lot].expiry, lot))
    lots_out, pairs_out, transit_out, checks = [], [], [], []
    in_flight = Counter()
    for index, day in enumerate(dates):
        _time(deadline)
        dispatched, incoming, transit = Counter(), Counter(), Counter()
        for line, lead in schedule:
            key = line.source, line.destination, line.batch
            before = in_flight[key]
            sent = line.units if index == 0 else 0
            received = line.units if index == lead else 0
            after = before + sent - received
            require(after >= 0 and (index < lead or after == 0), "transit reconciliation")
            in_flight[key] = after
            transit[line.batch] += after
            dispatched[line.source, line.batch] += sent
            incoming[line.destination, line.batch] += received
            transit_out.append(TransitDay(*key, day, before, sent, received, after))

        receipts, waste, refused, service, onsite = (Counter() for _ in range(5))
        for site, sku in pairs:
            _time(deadline)
            load = demand[case.id, site, sku][index]
            remaining, usable = load, 0
            for lot in lots[site, sku]:
                key = site, lot
                batch = batches[lot]
                start = stock[key]
                sent, arrived = dispatched[key], incoming[key]
                raw = external[index, site, lot]
                available = start - sent
                require(available >= 0, "negative opening after dispatch")
                expired = rejected = 0
                if batch.expiry <= day:
                    expired = available + raw + arrived
                    available = 0
                elif batch_eligible(batch, day, margin):
                    available += raw + arrived
                else:
                    rejected = raw + arrived
                released = batch.status == "released" and batch.expiry > day
                consumed = min(available, remaining) if released else 0
                remaining -= consumed
                close = available - consumed
                stock[key] = close
                eligible = close if released else 0
                usable += eligible
                require(start + raw + arrived == sent + expired + rejected + consumed + close,
                        "site batch reconciliation")
                lots_out.append(LotDay(site, sku, day, lot, start, sent, raw, arrived, expired,
                                       rejected, consumed, close, eligible))
                receipts[lot] += raw
                waste[lot] += expired
                refused[lot] += rejected
                service[lot] += consumed
                onsite[lot] += close
            pairs_out.append(PairDay(site, sku, day, load, load - remaining, remaining, usable,
                                     max(0, reserves[site] - usable)))
        for lot in sorted(network):
            total = onsite[lot] + transit[lot]
            require(network[lot] + receipts[lot] == total + waste[lot] + refused[lot] + service[lot],
                    "network batch reconciliation")
            checks.append(Balance(lot, day, network[lot], receipts[lot], waste[lot], refused[lot],
                                  service[lot], onsite[lot], transit[lot]))
            network[lot] = total
    return Arm(tuple(lots_out), tuple(pairs_out), tuple(transit_out), tuple(checks))


_LINE_TYPE = TypeAdapter(tuple[Allocation, ...])


def replay(original: OriginalRequest, allocations: bytes) -> tuple[MatchedCase, ...]:
    """Replay serialized Phase 4 allocation lines against a separately captured original."""
    return _replay(original, allocations, with_claims=False)


def replay_plan(original: OriginalRequest, plan: bytes) -> tuple[MatchedCase, ...]:
    """Check a serialized PrimaryPlan's input claims before replaying its allocation."""
    return _replay(original, plan, with_claims=True)


def _replay(original, candidate, *, with_claims, assessment=False, deadline=None, offline_origin=False):
    if deadline is None:
        deadline = monotonic() + 5.0
    blobs = original.dataset, original.manifest, candidate
    require(all(type(raw) is bytes for raw in blobs), "immutable JSON bytes required")
    require(sum(map(len, blobs)) <= 64 * 1024**2, "input byte limit")
    _check_json(original.dataset, deadline)
    req = _record(ReplayRequest, _check_json(original.manifest, deadline))
    payload = _check_json(candidate, deadline)
    _time(deadline)
    data = Dataset.model_validate_json(original.dataset)
    validate(data, offline_origin=offline_origin)
    s = data.snapshot
    require((offline_origin or s.split == "development") and s.reference_date == req.origin and data.snapshot_hash == req.snapshot_hash,
            "original snapshot provenance mismatch")
    sites = unique(s.facilities, "id")
    skus = unique(s.skus, "id")
    for ids, known, cap in ((req.facilities, sites, req.limits.facilities), (req.skus, skus, req.limits.skus)):
        require(0 < len(ids) <= cap and len(set(ids)) == len(ids) and set(ids) <= known.keys(), "invalid scope")
    require(0 < len(req.cases) <= req.limits.cases and req.cases[0] == NetworkCase(id="base", demand_case="base"),
            "invalid required cases")
    cases = unique(req.cases, "id")
    pairs = sorted(product(req.facilities, req.skus))
    pair_set = set(pairs)
    reported = {}
    plan = None
    if with_claims:
        schema = _AssessmentClaims if assessment else _PlanClaims
        plan = _record(schema, payload)
        screen = plan.screening
        for header in ((plan, screen) if screen is not None else (plan,)):
            require((header.snapshot_hash, header.origin, header.seed, header.policy, header.cases)
                    == (req.snapshot_hash, req.origin, s.seed, req.policy, req.cases), "plan provenance mismatch")
        require(plan.model_version == req.optimizer_version and plan.scenario_weights == dict.fromkeys(cases, 1),
                "plan mode or weights mismatch")
        if assessment:
            require("outcomes" in payload, "missing outcome claims")
            require(plan.stages or (plan.best_bound is None and plan.solver_status == "NOT_RUN"
                                    and not plan.lexicographic_optimal), "unrun solver metadata mismatch")
            require((plan.workers, plan.solver_seed, plan.solver_version, plan.budget_seconds)
                    == (1, 25, _SOLVER_VERSION, 5), "solver settings mismatch")
        if screen is None:
            if (assessment and plan.status == "no_transfer" and not plan.allocations
                    and plan.solver_status == "NOT_RUN" and not plan.stages
                    and plan.baseline_objectives is None and plan.returned_objectives is None
                    and plan.baseline_score is None and plan.returned_score is None and not payload.get("outcomes")):
                raise _Unavailable("no assessed upstream screen")
            raise ValueError("missing upstream screen")
        require((screen.model_version, screen.snapshot_version, screen.policy_version, screen.split, screen.limits)
                == (req.screen_version, s.version, s.policy_version, s.split, req.limits), "screen provenance mismatch")
        if assessment:
            records = [plan.policy, screen.policy, screen.limits, *plan.cases, *screen.cases,
                       *screen.forecasts, *(f.policy for f in screen.forecasts)]
            require(all(r.model_fields_set == type(r).model_fields.keys() for r in records),
                    "missing producer metadata")
            require(bool(plan.allocations) == (plan.status == "candidate_unvalidated"), "disposition conflicts with allocation")
            require(payload["screening"].get("status") in ("screened", "insufficient_evidence"), "unknown screen status")
        reported = unique(screen.forecasts, "facility", "sku")
        require(reported.keys() == pair_set, "reported scope mismatch")
        lines = plan.allocations
    else:
        lines = _LINE_TYPE.validate_json(candidate)
    require(len(lines) <= req.limits.candidates, "allocation limit")
    keyed = unique(lines, "source", "destination", "batch")
    lines = tuple(keyed[key] for key in sorted(keyed))
    require(all(a.arrivals.keys() == cases.keys() for a in lines), "arrival case coverage")
    dates = tuple(req.origin + timedelta(days=i) for i in range(7))
    # Bound Decimal exponent before the estimator converts the multiplier to a Fraction.
    multiplier = req.policy.assumed_stress_multiplier
    require(abs(multiplier.as_tuple().exponent) <= 60 and multiplier < 2**60, "forecast multiplier limit")
    try:
        demand = _demand(s, req, pairs, dates, deadline, reported)
    except _Unavailable:
        if plan is not None and assessment:
            require(plan.status == "insufficient_evidence" and payload["screening"].get("status") == "insufficient_evidence"
                    and not (plan.allocations or plan.stages or screen.candidates or screen.exclusions or screen.recipients
                             or payload["screening"].get("baselines") or payload["outcomes"])
                    and all(value is None for value in (plan.returned_objectives, plan.baseline_objectives,
                                                        plan.returned_score, plan.baseline_score)),
                    "claims conflict with insufficient forecast evidence")
        raise
    demand_totals = Counter()
    for (case_id, _, sku), week in demand.items():
        demand_totals[case_id, sku] += sum(week)
    require(all(n * 10001 < 2**60 for n in demand_totals.values()), "scaled demand limit")
    batches = unique(s.batches, "id")
    opening = {(r.facility, r.batch): r.quantity for r in s.inventory
               if (r.facility, batches[r.batch].sku) in pair_set}
    routes = unique(s.routes, "source", "destination")
    receipts = unique(s.receipts, "id")
    local = set(opening)
    local.update((r.facility, r.batch) for r in receipts.values() if r.status == "confirmed"
                 and (r.facility, r.sku) in pair_set and (r.arrival - req.origin).days < 7)
    arrivals = {(a.destination, a.batch) for a in lines}
    visits = (2 * len(local) + len(arrivals - local)) * 7 * len(cases)
    require(visits <= req.limits.lot_day_cases, "lot-day-case limit")
    require(visits + 7 * len(cases) * len(lines) <= 300_000, "combined visit limit")
    reserves = {site: sites[site].reserve_units_per_sku for site in req.facilities}
    donors = {(a.source, a.sku) for a in lines}
    withdrawals = Counter()
    for a in lines:
        withdrawals[a.source, a.batch] += a.units
    if assessment:
        donor_open = {key: qty - withdrawals[key] for key, qty in opening.items()
                      if (key[0], batches[key[1]].sku) in donors}
        donor_visits = sum((site, batches[lot].sku) in donors for site, lot in local) * 7 * len(cases)
        require(visits + donor_visits + 7 * len(cases) * len(lines) <= 300_000, "assessment visit limit")
    donor_days = {}
    results = []
    for case in req.cases:
        _time(deadline)
        external, schedule = _movements(s, req, case, lines, opening, batches, routes, receipts, pair_set)
        supply = Counter()
        for (_, lot), quantity in opening.items():
            supply[batches[lot].sku] += quantity
        for (_, _, lot), quantity in external.items():
            supply[batches[lot].sku] += quantity
        require(all(n * 10001 < 2**60 for n in supply.values()), "scaled supply limit")
        args = case, dates, pairs, opening, batches, reserves, s.min_arrival_shelf_days, external
        baseline = _arm(*args, (), demand, deadline)
        candidate = _arm(*args, schedule, demand, deadline)
        results.append(MatchedCase(case.id, baseline, candidate))
        if assessment and donors:
            own_receipts = {key: qty for key, qty in external.items() if (key[1], batches[key[2]].sku) in donors}
            isolated = _arm(case, dates, sorted(donors), donor_open, batches, reserves,
                            s.min_arrival_shelf_days, Counter(own_receipts), (), demand, deadline)
            donor_days[case.id] = {row[:3]: row for row in isolated.pairs}
    if assessment:
        return _assessment(req, s, tuple(results), lines, routes, donor_days, plan, payload, deadline)
    _time(deadline)
    return tuple(results)


@dataclass(frozen=True)
class Finding:
    code: str
    metric: str
    observed: int | Fraction | str | None
    expected: int | Fraction | str | None
    case: str | None = None
    facility: str | None = None
    sku: str | None = None
    day: date | None = None
    batch: str | None = None


class _MovementError(ValueError):
    def __init__(self, message: str, finding: Finding):
        super().__init__(message)
        self.finding = finding


class DailyComparison(NamedTuple):
    case: str
    baseline: PairDay
    candidate: PairDay
    donor_only: PairDay | None
    unmet_change: int
    reserve_change: int
    incremental_unmet: int
    incremental_reserve: int


class PairService(NamedTuple):
    case: str
    facility: str
    sku: str
    demand: int
    served: int
    unresolved: int
    service: Fraction | None
    first_unmet: date | None
    stockout_days: int


@dataclass(frozen=True)
class Metrics:
    scores: Objectives
    pairs: tuple[PairService, ...]
    expiry_by_case_sku: dict[tuple[str, str], int]


@dataclass(frozen=True)
class Assessment:
    status: Literal["rejected", "abstained", "no_transfer", "passed_modeled_checks"]
    reasons: tuple[Finding, ...]
    daily: tuple[DailyComparison, ...] = ()
    baseline: Metrics | None = None
    candidate: Metrics | None = None
    replayed: tuple[MatchedCase, ...] = field(default=(), repr=False, compare=False)


def assess(original: OriginalRequest, allocations: bytes) -> Assessment:
    """Assess explicit fixed movements under the original required cases."""
    return _bounded_assessment(original, allocations, with_claims=False)


def _verification_deadline(outer_deadline):
    limit = monotonic() + 5.0
    return min(limit, outer_deadline) if outer_deadline is not None else limit


def assess_plan(original: OriginalRequest, plan: bytes, *, outer_deadline: float | None = None) -> Assessment:
    """Assess a Phase 4 candidate and compare its published numerical claims."""
    return _bounded_assessment(original, plan, with_claims=True, deadline=_verification_deadline(outer_deadline))


def _bounded_assessment(original, candidate, *, with_claims, deadline=None, offline_origin=False):
    if deadline is None:
        deadline = monotonic() + 5.0
    try:
        result = _replay(original, candidate, with_claims=with_claims, assessment=True, deadline=deadline,
                         offline_origin=offline_origin)
    except _MovementError as exc:
        result = Assessment("rejected", (exc.finding,))
    except _Unavailable as exc:
        result = Assessment("abstained", (Finding("INSUFFICIENT_EVIDENCE", str(exc), None, None),))
    except TimeoutError:
        result = None
    except (ValueError, OverflowError) as exc:
        result = Assessment("rejected", (Finding("INVALID_INPUT", str(exc), None, None),))
    if result is None or monotonic() >= deadline:
        return Assessment("abstained", (Finding("DEADLINE", "verification budget seconds", 5, 5),))
    return result


def _summarize(cases, arm_name, lines, routes, deadline):
    pairs = []
    waste = Counter()
    unmet_points = expiry_points = 0
    exact_unmet = Fraction()
    exact_expiry = Fraction()
    for matched in cases:
        _time(deadline)
        arm = getattr(matched, arm_name)
        weeks = defaultdict(list)
        for row in arm.pairs:
            weeks[row.facility, row.sku].append(row)
        demands, unresolved, supply = Counter(), Counter(), Counter()
        for (site, sku), week in sorted(weeks.items()):
            total = sum(row.demand for row in week)
            deficit = sum(row.unmet for row in week)
            dates = [row.day for row in week if row.unmet]
            served = total - deficit
            pairs.append(PairService(matched.case, site, sku, total, served, deficit,
                                     Fraction(served, total) if total else None,
                                     dates[0] if dates else None, len(dates)))
            demands[sku] += total
            unresolved[sku] += deficit
        origin = arm.pairs[0].day
        for lot in matched.baseline.lots:
            supply[lot.sku] += lot.external + (lot.opening if lot.day == origin else 0)
        for lot in arm.lots:
            waste[matched.case, lot.sku] += lot.expired
        for sku, demand in demands.items():
            if demand:
                ratio = Fraction(unresolved[sku], demand)
                exact_unmet += ratio
                unmet_points += ceil(10000 * ratio)
            if supply[sku]:
                ratio = Fraction(waste[matched.case, sku], supply[sku])
                exact_expiry += ratio
                expiry_points += ceil(10000 * ratio)
    equity = min((p.service for p in pairs if p.service is not None), default=None)
    cost = sum(routes[edge].cost_minor_units for edge in {(a.source, a.destination) for a in lines})
    scores = Objectives(unmet=unmet_points, service=None if equity is None else floor(10000 * equity),
                        expiry=expiry_points, cost=cost, units=sum(a.units for a in lines), lines=len(lines),
                        exact_unmet=exact_unmet, exact_service=equity, exact_expiry=exact_expiry)
    return Metrics(scores, tuple(pairs), dict(waste))


def _improvement(base, plan, primary_only):
    # The first improved substantive stage must improve in both scales.
    if plan.exact_unmet > base.exact_unmet:
        return Finding("EXACT_UNMET_WORSE", "exact_unmet", plan.exact_unmet, base.exact_unmet)
    if plan.unmet != base.unmet or primary_only:
        if plan.unmet < base.unmet and plan.exact_unmet < base.exact_unmet:
            return None
        field = "exact_unmet" if plan.unmet < base.unmet else "unmet"
    elif base.exact_service is not None and plan.exact_service < base.exact_service:
        return Finding("EXACT_SERVICE_WORSE", "exact_service", plan.exact_service, base.exact_service)
    elif plan.service != base.service:
        if plan.service > base.service and plan.exact_service > base.exact_service:
            return None
        field = "service"
    elif plan.expiry < base.expiry and plan.exact_expiry < base.exact_expiry:
        return None
    else:
        field = "exact_expiry" if plan.expiry < base.expiry else "expiry"
    return Finding("NO_QUALIFYING_IMPROVEMENT", field, getattr(plan, field), getattr(base, field))


def _screen_claims(req, snapshot, routes, recipients, deficient, cases, screen, deadline):
    """Reconstruct the producer screen from replay and inventory, including zero-stock exclusions."""
    require(unique(screen.recipients, "facility", "sku").keys() == recipients, "recipient claims mismatch")
    candidates = unique(screen.candidates, "source", "destination", "batch")
    require(len(candidates) <= req.limits.candidates, "candidate universe limit")
    remaining = candidates.copy()
    # Index the submitted exclusions, consuming each exactly once as its independent reason is established.
    exclusions = unique(screen.exclusions, "facility", "sku", "destination", "batch", "case")

    def excluded(facility, sku, day, reason, *, destination=None, batch=None, case=None):
        claim = exclusions.pop((facility, sku, destination, batch, case), None)
        require(claim is not None and (claim.day, claim.reason) == (day, reason), "screen exclusion mismatch")

    for matched in cases:
        seen = set()
        for row in matched.baseline.pairs:
            pair = row.facility, row.sku
            if pair not in seen and (row.unmet or row.reserve_shortfall):
                seen.add(pair)
                excluded(*pair, row.day, f"donor baseline: {row.unmet} unmet, {row.reserve_shortfall} reserve shortfall",
                         case=matched.case)

    batches = unique(snapshot.batches, "id")
    stock = defaultdict(list)
    for row in snapshot.inventory:
        stock[row.facility, batches[row.batch].sku].append((batches[row.batch], row.quantity))
    disruptions = [(c.id, unique(c.closures, "source", "destination"),
                    unique(c.transit_delays, "source", "destination")) for c in req.cases]
    for destination, sku in sorted(recipients):
        for source in req.facilities:
            _time(deadline)
            if source == destination or (source, sku) in deficient:
                continue
            edge = source, destination
            route = routes.get(edge)
            arrivals = {}
            for case, closures, delays in disruptions:
                if route is None or not route.available or edge in closures:
                    excluded(source, sku, req.origin, "unavailable direct route: 0 dispatchable units",
                             destination=destination, case=case)
                    break
                lead = route.lead_days + (delays[edge].days if edge in delays else 0)
                if lead > 6:
                    excluded(source, sku, req.origin, f"arrival offset {lead} exceeds last modeled offset 6",
                             destination=destination, case=case)
                    break
                arrivals[case] = req.origin + timedelta(days=lead)
            if len(arrivals) != len(disruptions):
                continue
            for batch, units in stock[source, sku]:
                if units == 0 or not batch_eligible(batch, req.origin, 1):
                    days = (batch.expiry - req.origin).days
                    excluded(source, sku, req.origin, f"opening {units}, {batch.status}, {days} shelf days",
                             destination=destination, batch=batch.id)
                    continue
                for case, arrival in arrivals.items():
                    days = (batch.expiry - arrival).days
                    if days < snapshot.min_arrival_shelf_days:
                        excluded(source, sku, arrival,
                                 f"exclude {units} units: {days} shelf days below {snapshot.min_arrival_shelf_days}",
                                 destination=destination, batch=batch.id, case=case)
                        break
                else:
                    claim = remaining.pop((source, destination, batch.id), None)
                    require(claim is not None and (claim.sku, claim.physical_upper_bound, claim.arrivals,
                            claim.trip_cost_minor_units) == (sku, units, arrivals, route.cost_minor_units),
                            "candidate claims mismatch")
    require(not remaining and not exclusions, "unexpected candidate or exclusion")
    return sorted(candidates)


def _locks(plan, scores, baseline_scores, keys, lines, reasons):
    values = {"unmet": scores.unmet}
    if plan.model_version == "lex-fefo-v1":
        if scores.service is not None:
            values["service"] = scores.service
        values.update(expiry=scores.expiry, cost=scores.cost, units=scores.units, lines=scores.lines)
        quantities = {(a.source, a.destination, a.batch): a.units for a in lines}
        for key in keys:
            values["x/" + "/".join(key)] = quantities.get(key, 0)
    eligible = plan.screening.candidates
    trips = {(c.source, c.destination): c.trip_cost_minor_units for c in eligible}
    stock = {(c.source, c.batch): c.physical_upper_bound for c in eligible}
    group_cap = 10_000 * len(plan.cases) * len({f.sku for f in plan.screening.forecasts})
    maximum = dict(unmet=group_cap, expiry=group_cap, service=10_000, cost=sum(trips.values()),
                   units=sum(stock.values()), lines=len(eligible))
    maximum.update({f"x/{c.source}/{c.destination}/{c.batch}": c.physical_upper_bound for c in eligible})
    # Both independently replayed allocations are witnesses until a preceding lock excludes them.
    baseline_values = {name: 0 if name.startswith("x/") else getattr(baseline_scores, name) for name in values}
    witnesses = [baseline_values]
    if not reasons:
        witnesses.append(values)
    order = tuple(values)
    names = tuple(s.name for s in plan.stages)
    locked = tuple(s.name for s in plan.stages if s.locked)
    require(names == order[:len(names)] and locked == names[:len(locked)], "invalid stage sequence")
    require(plan.incomplete_stages == order[len(locked):], "incomplete stage coverage mismatch")
    require(not plan.lexicographic_optimal or (not plan.incomplete_stages and plan.model_version == "lex-fefo-v1"),
            "inconsistent completion claim")
    require(plan.solver_status == (plan.stages[-1].status if plan.stages else "NOT_RUN"), "solver status mismatch")
    require(not lines or any(s.locked or (s.status == "FEASIBLE" and s.value is not None) for s in plan.stages),
            "candidate lacks a checked stage")
    require(keys or not plan.stages, "unexpected solve without eligible lines")
    primary_bound = plan.stages[0].bound if plan.stages else None
    if plan.best_bound != primary_bound:
        reasons.append(Finding("BOUND_MISMATCH", "best_bound", plan.best_bound, primary_bound))
    unattributed = []
    for i, stage in enumerate(plan.stages):
        require(stage.model_fields_set == StageResult.model_fields.keys() and stage.seconds >= 0,
                "incomplete or invalid stage metadata")
        require(stage.value is None or 0 <= stage.value <= maximum[stage.name], "stage value outside objective domain")
        require(stage.maximize == (stage.name == "service"), "stage direction mismatch")
        if stage.status == "OPTIMAL" and stage.value is not None and witnesses:
            best = (max if stage.maximize else min)(w[stage.name] for w in witnesses)
            if (best > stage.value if stage.maximize else best < stage.value):
                reasons.append(Finding("OPTIMUM_CONTRADICTED", stage.name, stage.value, best))
        if not stage.locked:
            require(i == len(plan.stages)-1, "continued after unlocked stage")
            if stage.status in ("UNKNOWN", "MODEL_INVALID", "INFEASIBLE"):
                require(stage.value is None and stage.bound is None, "stage without incumbent has value or bound")
            elif stage.status == "OPTIMAL":
                require(stage.bound is None, "unlocked optimal stage cannot report a bound")
            elif stage.status == "FEASIBLE":
                if stage.bound is not None:
                    require(stage.value is not None and abs(stage.bound) < 2**53, "invalid feasible bound")
                    feasible_values = [stage.value, *(w[stage.name] for w in witnesses)]
                    require(all(stage.bound >= w if stage.maximize else stage.bound <= w for w in feasible_values),
                            "bound contradicts a feasible witness")
            else:
                raise ValueError("unknown stage status")
            if i == 0 and lines and stage.status == "FEASIBLE" and stage.value != scores.unmet:
                reasons.append(Finding("STAGE_VALUE_MISMATCH", stage.name, stage.value, scores.unmet))
            continue
        require(stage.status == "OPTIMAL" and stage.value is not None and stage.bound == stage.value,
                "invalid completed stage lock")
        witnesses = [w for w in witnesses if w[stage.name] == stage.value]
        if values[stage.name] != stage.value:
            finding = Finding("LOCK_MISMATCH", stage.name, stage.value, values[stage.name])
            if plan.lexicographic_optimal or plan.model_version == "primary-fefo-v1" and lines:
                reasons.append(finding)
            else:
                # An interrupted solve may return a different checked incumbent.
                unattributed.append(finding)
    if not plan.incomplete_stages and plan.model_version == "lex-fefo-v1" and not unattributed:
        require(plan.lexicographic_optimal, "completion flag conflicts with completed locks")
    return unattributed


def _projection_claims(records, cases, arm_name, req, reserves, deadline):
    """Match every producer projection field by pair/date/batch, including derived totals."""
    require(isinstance(records, list), "missing projection claims")
    expected = {}
    for case, matched in zip(req.cases, cases, strict=True):
        arm = getattr(matched, arm_name)
        lots = defaultdict(dict)
        for r in arm.lots:
            lots[r.facility, r.sku, r.day][r.batch] = dict(batch=r.batch, opening=r.opening, withdrawn=r.dispatched,
                arrivals=r.external+r.incoming, rejected_arrivals=r.rejected, expired=r.expired, consumed=r.consumed,
                closing=r.closing, usable_closing=r.usable)
        for r in arm.pairs:
            key = case.id, r.facility, r.sku
            if key not in expected:
                expected[key] = dict(facility=r.facility, sku=r.sku, model_version=req.projection_version,
                    demand_case=case.demand_case, reserve_units=reserves[r.facility], first_unmet_date=None,
                    total_unmet=0, reserve_breach_dates=[], days={})
            projection = expected[key]
            day = r.day.isoformat()
            rows = lots[r.facility, r.sku, r.day]
            projection["days"][day] = dict(day=day, demand=r.demand, consumed=r.served, unmet=r.unmet,
                closing_usable=r.usable, reserve_shortfall=r.reserve_shortfall, batches=rows,
                opening=sum(b["opening"] for b in rows.values()), arrivals=sum(b["arrivals"] for b in rows.values()),
                expiry_waste=sum(b["expired"] for b in rows.values()), closing=sum(b["closing"] for b in rows.values()))
            projection["total_unmet"] += r.unmet
            if r.unmet and projection["first_unmet_date"] is None:
                projection["first_unmet_date"] = day
            if r.reserve_shortfall:
                projection["reserve_breach_dates"].append(day)
    for record in records:
        _time(deadline)
        require(isinstance(record, dict) and all(isinstance(record.get(k), str) for k in ("case", "facility", "sku")),
                "invalid projection identity")
        key = record["case"], record["facility"], record["sku"]
        require(key in expected, "duplicate or unexpected projection")
        truth = expected.pop(key)
        claim = record.get("projection")
        require(isinstance(claim, dict) and isinstance(claim.get("days"), list), "invalid projection days")
        for path, correct in truth.items():
            if path != "days":
                yield from _field(claim, path, correct, key)
        days = truth["days"]
        for day in claim["days"]:
            require(isinstance(day, dict) and isinstance(day.get("day"), str) and isinstance(day.get("batches"), list),
                    "invalid dated projection")
            iso = day["day"]
            require(iso in days, "duplicate or unexpected projection day")
            daily = days.pop(iso)
            for field, correct in daily.items():
                if field != "batches":
                    yield from _field(day, field, correct, key, date.fromisoformat(iso))
            batches = daily["batches"]
            for batch in day["batches"]:
                require(isinstance(batch, dict) and isinstance(batch.get("batch"), str), "invalid projected lot")
                lot = batch["batch"]
                require(lot in batches, "duplicate or unexpected projected lot")
                for field, correct in batches.pop(lot).items():
                    yield from _field(batch, field, correct, key, date.fromisoformat(iso), lot)
            require(not batches, "missing projected lot")
        require(not days, "missing projection day")
    require(not expected, "missing projection pair")


def _field(record, field, expected, key, day=None, lot=None):
    require(field in record, f"missing projection field {field}")
    observed = record[field]
    if type(observed) is not type(expected) or observed != expected:
        yield Finding("PROJECTION_MISMATCH", field, observed if type(observed) is int else str(observed),
                      expected if type(expected) is int else str(expected), *key, day, lot)


def _assessment(req, snapshot, cases, lines, routes, donor_days, plan, payload, deadline):
    reasons = []
    daily = []
    donors = {(a.source, a.sku) for a in lines}
    destinations = {(a.destination, a.sku) for a in lines}
    deficient, recipients = set(), set()
    for case in cases:
        _time(deadline)
        for base, proposed in zip(case.baseline.pairs, case.candidate.pairs, strict=True):
            pair = base.facility, base.sku
            donor = donor_days.get(case.case, {}).get(base[:3])
            u = proposed.unmet - base.unmet
            v = proposed.reserve_shortfall - base.reserve_shortfall
            daily.append(DailyComparison(case.case, base, proposed, donor, u, v, max(0, u), max(0, v)))
            if base.unmet:
                recipients.add(pair)
            if base.unmet or base.reserve_shortfall:
                deficient.add(pair)
            if donor is not None:
                for code, row in (("DONOR_BASELINE", base), ("DONOR_NETWORK", proposed), ("DONOR_ONLY", donor)):
                    for metric in ("unmet", "reserve_shortfall"):
                        value = getattr(row, metric)
                        if value:
                            reasons.append(Finding(code, metric, value, 0, case.case, *pair, base.day))
    for pair in sorted(destinations & donors):
        reasons.append(Finding("INBOUND_OUTBOUND_OVERLAP", "dispatching recipient", 1, 0, facility=pair[0], sku=pair[1]))
    for pair in sorted(destinations - recipients):
        reasons.append(Finding("NOT_SHORTAGE_RECIPIENT", "baseline unmet units", 0, "positive",
                               facility=pair[0], sku=pair[1]))
    baseline = _summarize(cases, "baseline", (), routes, deadline)
    candidate = _summarize(cases, "candidate", lines, routes, deadline)
    if lines:
        failure = _improvement(baseline.scores, candidate.scores, req.optimizer_version == "primary-fefo-v1")
        if failure:
            reasons.append(failure)

    unattributed = []
    if plan is not None:
        if plan.status == "rejected" or plan.solver_status in ("MODEL_INVALID", "INFEASIBLE"):
            reasons.append(Finding("UPSTREAM_REJECTED", "status", plan.status, "assessable"))
        if plan.status == "insufficient_evidence":
            if lines:
                raise ValueError("allocations supplied with abstention")
            raise ValueError("upstream abstention conflicts with reconstructible forecasts")
        require(payload["screening"].get("status") == "screened", "reported screen conflicts with current forecasts")
        if plan.baseline_objectives is None and plan.returned_objectives is None and not lines and not reasons:
            require(not plan.stages and plan.baseline_score is None and plan.returned_score is None,
                    "unassessed upstream objectives conflict with reported scores or stages")
            raise _Unavailable("upstream baseline unassessed")
        reserves = {f.id: f.reserve_units_per_sku for f in snapshot.facilities}
        for label, metrics, claim, primary, rows in (
            ("baseline", baseline, plan.baseline_objectives, plan.baseline_score, payload["screening"].get("baselines")),
            ("candidate", candidate, plan.returned_objectives, plan.returned_score, payload.get("outcomes")),
        ):
            require(claim is not None, f"missing {label} objectives")
            for field in Objectives.model_fields:
                observed, expected = getattr(claim, field), getattr(metrics.scores, field)
                if observed != expected:
                    reasons.append(Finding("OBJECTIVE_MISMATCH", f"{label}.{field}", observed, expected))
            if primary != metrics.scores.unmet:
                reasons.append(Finding("PRIMARY_SCORE_MISMATCH", label, primary, metrics.scores.unmet))
            reasons.extend(_projection_claims(rows, cases, label, req, reserves, deadline))
        keys = _screen_claims(req, snapshot, routes, recipients, deficient, cases, plan.screening, deadline)
        unattributed = _locks(plan, candidate.scores, baseline.scores, keys, lines, reasons)
    if reasons:
        status = "rejected"
    elif unattributed:
        return Assessment("abstained", tuple(unattributed))
    else:
        status = "passed_modeled_checks" if lines else "no_transfer"
    return Assessment(status, tuple(reasons), tuple(daily), baseline, candidate, cases)


class ExpiryChange(Record):
    batch: Id
    expiry: date


class InventoryDate(Record):
    facility: Id
    batch: Id
    as_of: date


class ExploratoryCase(Record):
    """Independent synthetic changes relative to the undisrupted base week."""
    id: Id
    extra_demand: tuple[Demand, ...] = ()
    receipt_delays: tuple[Delay, ...] = ()
    transport_delays: tuple[TransitDelay, ...] = ()
    closures: tuple[Closure, ...] = ()
    expiry: tuple[ExpiryChange, ...] = ()
    inventory_dates: tuple[InventoryDate, ...] = ()


class _Explorations(Record):
    version: Literal["exploration-v1"]
    cases: tuple[ExploratoryCase, ...] = Field(min_length=1, max_length=6)


@dataclass(frozen=True)
class SimulationBinding:
    """Optional independently retained byte fingerprints for local substitution detection."""
    dataset: bytes
    request: bytes
    plan: bytes
    exploration: bytes

    @classmethod
    def capture(cls, original: OriginalRequest, plan: bytes, exploration: bytes):
        blobs = original.dataset, original.manifest, plan, exploration
        require(all(type(b) is bytes for b in blobs), "immutable JSON bytes required")
        require(sum(map(len, blobs)) <= 64 * 1024**2, "input byte limit")
        return cls(*(hashlib.sha256(b).digest() for b in blobs))


class BlockedLine(NamedTuple):
    allocation: Allocation
    reason: Finding


class RiskDay(NamedTuple):
    baseline: PairDay
    candidate: PairDay
    donor: bool
    recipient: bool
    incremental_unmet: int
    incremental_reserve: int
    baseline_expiry: int
    candidate_expiry: int


@dataclass(frozen=True)
class Exploration:
    case: ExploratoryCase
    status: Literal["evaluated", "risk", "blocked", "rejected", "incomplete"]
    reasons: tuple[Finding, ...] = ()
    blocked: tuple[BlockedLine, ...] = ()
    baseline: Arm | None = None
    candidate: Arm | None = None
    daily: tuple[RiskDay, ...] | None = None


@dataclass(frozen=True)
class Simulation:
    required: Assessment
    exploratory: tuple[Exploration, ...]
    reasons: tuple[Finding, ...] = ()

    @property
    def review_required(self) -> bool:
        return bool(self.reasons or self.required.status in ("rejected", "abstained")
                    or any(c.status != "evaluated" for c in self.exploratory))

    @property
    def incomplete(self) -> bool:
        return bool(self.reasons or self.required.status == "abstained"
                    or any(c.status == "incomplete" for c in self.exploratory))


@dataclass(frozen=True)
class _ScenarioNetwork:
    snapshot: Snapshot
    pairs: list[tuple[str, str]]
    dates: tuple[date, ...]
    opening: dict[tuple[str, str], int]
    batches: dict[str, Batch]
    routes: dict[tuple[str, str], Route]
    receipts: dict[str, Receipt]
    reserves: dict[str, int]
    base_week: dict[tuple[str, str], list[int]]
    lines: tuple[Allocation, ...]


def _scenario_network(original, plan, required, challenges, deadline):
    req = _record(ReplayRequest, _check_json(original.manifest, deadline))
    s = Dataset.model_validate_json(original.dataset).snapshot
    require(not ({c.id for c in req.cases} & {c.id for c in challenges}), "exploratory ID overlaps required case")
    base_week = defaultdict(list)
    for row in required.daily:
        if row.case == "base":
            base_week[row.baseline.facility, row.baseline.sku].append(row.baseline.demand)
    lines = _AllocationReceipt.model_validate_json(plan).allocations
    return _scenario_inputs(s, req, base_week, lines, challenges, deadline)


def _scenario_inputs(s, req, base_week, lines, challenges, deadline):
    pairs = sorted(base_week)
    batches = unique(s.batches, "id")
    opening = {(r.facility, r.batch): r.quantity for r in s.inventory if (r.facility, batches[r.batch].sku) in base_week}
    # Read only decision lines here. Required assessment already checked all plan claims.
    lines = sorted(lines, key=lambda a: (a.source, a.destination, a.batch))
    receipts = {r.id: r for r in s.receipts if (r.facility, r.sku) in base_week and r.status == "confirmed"}
    local = set(opening)
    local.update((r.facility, r.batch) for r in receipts.values() if (r.arrival - req.origin).days < 7)
    new_lots = {(a.destination, a.batch) for a in lines} - local
    lot_days = (2 * len(local) + len(new_lots)) * 7
    donors = {(a.source, a.sku) for a in lines}
    isolated_days = sum((site, batches[lot].sku) in donors for site, lot in local) * 7
    case_work = lot_days + len(lines) * 7
    require(lot_days * len(challenges) <= req.limits.lot_day_cases, "exploratory lot-day-case limit")
    require((case_work + isolated_days) * len(req.cases) + case_work * len(challenges) <= 300_000,
            "combined visit limit")
    _time(deadline)
    return _ScenarioNetwork(s, pairs, tuple(req.origin + timedelta(days=i) for i in range(7)), opening, batches,
                            unique(s.routes, "source", "destination"), receipts,
                            {f.id: f.reserve_units_per_sku for f in s.facilities}, base_week, tuple(lines))


def _explore(n, c, deadline, *, realized_week=False):
    additions = unique(c.extra_demand, "facility", "sku")
    receipt_delays = unique(c.receipt_delays, "receipt_id")
    delays = unique(c.transport_delays, "source", "destination")
    closures = unique(c.closures, "source", "destination")
    changes = unique(c.expiry, "batch")
    timestamps = unique(c.inventory_dates, "facility", "batch")
    require(realized_week or any((additions, receipt_delays, delays, closures, changes, timestamps)), "empty exploratory challenge")
    require(additions.keys() <= n.base_week.keys() and all(any(r.units) for r in additions.values()),
            "invalid scoped demand surge")
    require(receipt_delays.keys() <= n.receipts.keys(), "unknown or out-of-scope confirmed receipt")
    require((delays.keys() | closures.keys()) <= n.routes.keys() and all(d.days > 0 for d in delays.values()),
            "invalid exploratory route")
    sites = {site for site, _ in n.pairs}
    require(all(src in sites and dst in sites for src, dst in delays.keys() | closures.keys()), "out-of-scope route")
    require(timestamps.keys() <= n.opening.keys(), "unknown scoped inventory timestamp")
    scope_lots = {lot for _, lot in n.opening} | {r.batch for r in n.receipts.values()}
    require(changes.keys() <= scope_lots, "unknown scoped expiry change")
    batches = n.batches.copy()
    for lot, change in changes.items():
        require(change.expiry < batches[lot].expiry, "expiry challenge must shorten shelf life")
        batches[lot] = batches[lot].model_copy(update={"expiry": change.expiry})
    stale = []
    for (site, lot), stamp in sorted(timestamps.items()):
        age = (n.dates[0] - stamp.as_of).days
        if not 0 <= age <= n.snapshot.max_age_days:
            stale.append(Finding("STALE_INVENTORY" if age >= 0 else "FUTURE_INVENTORY", "inventory age days", age,
                                 n.snapshot.max_age_days if age >= 0 else 0, c.id, site, batches[lot].sku,
                                 n.dates[0], lot))
    if stale:
        return Exploration(c, "rejected", tuple(stale))

    demand = {}
    totals = Counter()
    for pair, base in n.base_week.items():
        week = tuple(a+b for a, b in zip(base, additions[pair].units, strict=True)) if pair in additions else tuple(base)
        demand[c.id, *pair] = week
        totals[pair[1]] += sum(week)
    require(all(total * 10001 < 2**60 for total in totals.values()), "scaled demand limit")
    external = _external_arrivals(n.dates[0], n.receipts, receipt_delays, n.base_week)

    blocked, schedule = [], []
    for a in n.lines:
        edge = a.source, a.destination
        lead = n.routes[edge].lead_days + (delays[edge].days if edge in delays else 0)
        if edge in closures:
            reason = Finding("ROUTE_CLOSED", "edge available", 0, 1, c.id, a.source, a.sku, n.dates[0], a.batch)
        elif lead >= 7:
            reason = Finding("ARRIVAL_OUTSIDE_HORIZON", "arrival day offset", lead, 6, c.id, a.destination,
                             a.sku, n.dates[0], a.batch)
        elif not batch_eligible(batches[a.batch], n.dates[lead], n.snapshot.min_arrival_shelf_days):
            remaining = (batches[a.batch].expiry - n.dates[lead]).days
            reason = Finding("SHELF_LIFE", "remaining shelf days", remaining, n.snapshot.min_arrival_shelf_days,
                             c.id, a.destination, a.sku, n.dates[lead], a.batch)
        else:
            schedule.append((a, lead))
            continue
        blocked.append(BlockedLine(a, reason))
    args = c, n.dates, n.pairs, n.opening, batches, n.reserves, n.snapshot.min_arrival_shelf_days, external
    baseline = _arm(*args, (), demand, deadline)
    if blocked:
        return Exploration(c, "blocked", tuple(b.reason for b in blocked), tuple(blocked), baseline)
    candidate = _arm(*args, schedule, demand, deadline)
    donors = {(a.source, a.sku) for a in n.lines}
    recipients = {(a.destination, a.sku) for a in n.lines}
    require(not donors & recipients, "required donor/recipient disjointness lost")
    waste = []
    for arm in (baseline, candidate):
        by_day = Counter()
        for r in arm.lots:
            by_day[r.facility, r.sku, r.day] += r.expired
        waste.append(by_day)
    rows = []
    risks = []
    for base, plan in zip(baseline.pairs, candidate.pairs, strict=True):
        key = base.facility, base.sku, base.day
        donor = key[:2] in donors
        rows.append(RiskDay(base, plan, donor, key[:2] in recipients, max(0, plan.unmet-base.unmet),
                            max(0, plan.reserve_shortfall-base.reserve_shortfall), waste[0][key], waste[1][key]))
        for field, amount in (("unmet", plan.unmet), ("donor reserve shortfall", plan.reserve_shortfall if donor else 0),
                              ("expiry", waste[1][key])):
            if amount:
                risks.append(Finding("RESIDUAL_RISK", field, amount, 0, c.id, *key))
    return Exploration(c, "risk" if risks else "evaluated", tuple(risks), baseline=baseline,
                       candidate=candidate, daily=tuple(rows))


def simulate_plan(original: OriginalRequest, plan: bytes, exploration: bytes, *,
                  binding: SimulationBinding | None = None, outer_deadline: float | None = None) -> Simulation:
    """Assess required cases first, then stress the fixed lines under one five-second budget."""
    return _simulate_plan(original, plan, exploration, binding=binding, deadline=_verification_deadline(outer_deadline))


def _simulate_plan(original, plan, exploration, *, binding, deadline):
    # Check the combined size before parsing. A bad exploration cannot erase an
    # independently assessable required decision.
    blobs = original.dataset, original.manifest, plan, exploration
    admitted = all(type(b) is bytes for b in blobs) and sum(map(len, blobs)) <= 64 * 1024**2
    required = _bounded_assessment(original, plan, with_claims=True, deadline=deadline)
    results = []
    cases = ()
    try:
        require(admitted, "combined input must be immutable JSON within the byte limit")
        if binding is not None:
            _time(deadline)
            observed = SimulationBinding.capture(original, plan, exploration)
            if (binding.dataset, binding.request, binding.plan) != (observed.dataset, observed.request, observed.plan):
                reason = Finding("INPUT_SUBSTITUTION", "frozen required inputs", "different", "identical")
                return Simulation(Assessment("rejected", (reason,)), (), (reason,))
            require(binding.exploration == observed.exploration, "exploratory manifest binding mismatch")
        _check_json(exploration, deadline)
        cases = _Explorations.model_validate_json(exploration).cases
        unique(cases, "id")
        _time(deadline)
        if required.status not in ("passed_modeled_checks", "no_transfer"):
            return Simulation(required, tuple(Exploration(c, "incomplete", required.reasons) for c in cases))
        network = _scenario_network(original, plan, required, cases, deadline)
        for case in cases:
            _time(deadline)
            try:
                outcome = _explore(network, case, deadline)
            except (ValueError, OverflowError) as exc:
                outcome = Exploration(case, "rejected", (Finding("INVALID_EXPLORATION", str(exc), None, None, case.id),))
            _time(deadline)
            results.append(outcome)
        return Simulation(required, tuple(results))
    except TimeoutError:
        reason = Finding("DEADLINE", "shared simulation budget seconds", 5, 5)
    except (ValueError, OverflowError) as exc:
        reason = Finding("INVALID_EXPLORATION", str(exc), None, None)
    results.extend(Exploration(c, "incomplete", (reason,)) for c in cases[len(results):])
    return Simulation(required, tuple(results), (reason,))


_EVIDENCE_LIMIT = 64 * 1024**2


class CaseEvidence(TypedDict):
    id: str
    status: str
    baseline: dict | None
    candidate: dict | None
    reasons: list[dict]
    blocked: list[dict]
    deltas: dict | None
    donor_days: NotRequired[list[dict] | None]


@dataclass(frozen=True)
class VerificationEvidence:
    """Immutable canonical export. Integrity requires matching an independent replay."""
    content_digest: str
    status: str
    summary: str
    json_bytes: bytes = field(repr=False)


def _canonical(value, deadline):
    encoder = json.JSONEncoder(sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)
    out = bytearray()
    for index, chunk in enumerate(encoder.iterencode(value)):
        if index % 4096 == 0:
            _time(deadline)
        require(len(out) + len(chunk) <= _EVIDENCE_LIMIT, "evidence byte limit")
        out.extend(chunk.encode("ascii"))
    return bytes(out)


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _ratio(value):
    if value is None:
        return None
    f = Fraction(value)
    return {"numerator": f.numerator, "denominator": f.denominator}


def _objectives(scores):
    if scores is None:
        return None
    out = scores.model_dump(mode="json") if isinstance(scores, Objectives) else dict(scores)
    for name in _FRACTION_FIELDS:
        out[name] = _ratio(out[name])
    return out


def _reason(f):
    result = vars(f).copy()
    result["day"] = f.day.isoformat() if f.day else None
    for name in ("observed", "expected"):
        if isinstance(result[name], Fraction):
            result[name] = _ratio(result[name])
    return result


def _sort_manifest(manifest):
    """Normalize only keyed sets. Case order and the seven calendar positions are meaningful."""
    keys = {"loads": ("case", "facility", "sku"), "estimates": ("facility", "sku"),
            "extra_demand": ("facility", "sku"), "delays": ("receipt_id",), "receipt_delays": ("receipt_id",),
            "closures": ("source", "destination"), "transit_delays": ("source", "destination"),
            "transport_delays": ("source", "destination"), "expiry": ("batch",),
            "inventory_dates": ("facility", "batch")}
    if isinstance(manifest, list):
        return [_sort_manifest(row) for row in manifest]
    if not isinstance(manifest, dict):
        return manifest
    out = {}
    for name, value in manifest.items():
        if name in keys and isinstance(value, list):
            value = sorted(value, key=lambda row: tuple(row[k] for k in keys[name]))
        elif name in ("facilities", "skus") and isinstance(value, list):
            value = sorted(value)
        elif name == "assumed_stress_multiplier":
            value = _decimal_text(Decimal(value))
        elif name == "mean_units_per_day":
            value = _ratio(value)
        out[name] = _sort_manifest(value)
    return out


def _ledger_evidence(arm, deadline):
    if arm is None:
        return None
    # A column dictionary in the envelope describes these lossless row arrays.
    tables = {}
    for name in ("pairs", "lots", "transit", "conservation"):
        rows = getattr(arm, name)
        table = []
        for i, row in enumerate(rows):
            if i % 512 == 0:
                _time(deadline)
            table.append([v.isoformat() if isinstance(v, date) else v for v in row])
        tables[name] = table
    totals = defaultdict(lambda: [0, 0, 0, None])
    for row in arm.pairs:
        counts = totals[row.facility, row.sku]
        counts[0] += row.demand
        counts[1] += row.unmet
        if row.unmet:
            counts[2] += 1
            if counts[3] is None:
                counts[3] = row.day.isoformat()
    weekly = []
    worst = None
    for (site, sku), (demand, unmet, days, first) in sorted(totals.items()):
        service = Fraction(demand-unmet, demand) if demand else None
        if service is not None and (worst is None or service < worst):
            worst = service
        weekly.append(dict(facility=site, sku=sku, demand=demand, served=demand-unmet, unmet=unmet,
                           service=_ratio(service), stockout_days=days, first_unmet=first))
    return dict(unmet=sum(r.unmet for r in arm.pairs), expiry=sum(r.expired for r in arm.lots),
                worst_service=_ratio(worst), weekly=weekly, ledger=tables)


def _case_record(case_id, status, baseline, candidate, reasons, blocked, deadline) -> CaseEvidence:
    base = _ledger_evidence(baseline, deadline)
    proposed = _ledger_evidence(candidate, deadline)
    deltas = None if base is None or proposed is None else {key: proposed[key] - base[key] for key in ("unmet", "expiry")}
    return CaseEvidence(id=case_id, status=status, baseline=base, candidate=proposed, deltas=deltas,
                        reasons=[_reason(f) for f in reasons],
                        blocked=[dict(allocation=b.allocation.model_dump(mode="json"), reason=_reason(b.reason))
                                 for b in blocked])


def _daily_values(base, candidate, isolated=None):
    return dict(day=base.day.isoformat(), facility=base.facility, sku=base.sku,
                baseline_unmet=base.unmet, candidate_unmet=candidate.unmet,
                baseline_shortfall=base.reserve_shortfall, candidate_shortfall=candidate.reserve_shortfall,
                unmet_delta=candidate.unmet-base.unmet, shortfall_delta=candidate.reserve_shortfall-base.reserve_shortfall,
                incremental_unmet=max(0, candidate.unmet-base.unmet),
                incremental_shortfall=max(0, candidate.reserve_shortfall-base.reserve_shortfall),
                donor_only_unmet=isolated.unmet if isolated else None,
                donor_only_shortfall=isolated.reserve_shortfall if isolated else None)


def _render_evidence(payload):
    request = payload["request"]["planning"]
    required = payload["required"]
    end = date.fromisoformat(request["origin"]) + timedelta(days=6)
    sku_label = "SKU" if len(request["skus"]) == 1 else "SKUs"
    lines = [f"Synthetic assessment {request['origin']} through {end} across {len(request['facilities'])} facilities "
             f"and {len(request['skus'])} {sku_label} ({request['demand']['source']}).",
             f"Required decision {required['decision']}. Overall disposition {payload['status']}. Simulated review pending."]
    for group, rows in (("Required", required["cases"]), ("Exploratory", payload["exploratory"])):
        for case in rows:
            values = []
            for arm in ("baseline", "candidate"):
                record = case[arm]
                if record is None:
                    values.append(f"{arm} unavailable")
                else:
                    service = record["worst_service"]
                    fraction = f"{service['numerator']}/{service['denominator']}" if service else "undefined"
                    values.append(f"{arm} {record['unmet']} unmet, {record['expiry']} expired, worst service {fraction}")
            lines.append(f"{group} {case['id']} ({case['status']}) — " + ", ".join(values) + ".")
            for entry in case["blocked"]:
                a = entry["allocation"]
                lines.append(f"  {entry['reason']['code']} blocked {a['units']} units of {a['batch']} "
                             f"from {a['source']} to {a['destination']}.")
    scores = required["independent"]["candidate"]
    if scores is not None:
        days = required["donor_days"]
        lines.append(f"{scores['units']} units on {scores['lines']} allocation lines, costing {scores['cost']} minor units. "
                     f"Donor incremental unmet {sum(r['incremental_unmet'] for r in days)} units across required cases, "
                     f"peak incremental reserve shortfall {max((r['incremental_shortfall'] for r in days), default=0)} units.")
    for reason in required["reasons"] + payload["suite_reasons"]:
        lines.append(f"{reason['code']} — {reason['metric']}.")
    return "\n".join(lines)


def build_evidence(original: OriginalRequest, plan: bytes, exploration: bytes | None = None, *,
                   outer_deadline: float | None = None) -> VerificationEvidence:
    """Build from independently supplied input bytes. No supplied Assessment is accepted."""
    return _build_evidence(original, plan, exploration, _verification_deadline(outer_deadline))


def _build_evidence(original, plan, exploration, deadline):
    blobs = (original.dataset, original.manifest, plan) + (() if exploration is None else (exploration,))
    require(all(type(b) is bytes for b in blobs) and sum(map(len, blobs)) <= _EVIDENCE_LIMIT, "evidence input limit")
    if exploration is None:
        assessment = _bounded_assessment(original, plan, with_claims=True, deadline=deadline)
        sim = Simulation(assessment, ())
    else:
        sim = _simulate_plan(original, plan, exploration, binding=None, deadline=deadline)
    _time(deadline)
    assessment = sim.required
    req = _record(ReplayRequest, _check_json(original.manifest, deadline))
    data = Dataset.model_validate_json(original.dataset)
    claims = _record(_AssessmentClaims, _check_json(plan, deadline))
    request = {"domain": "continuityproof-request-v1", "planning": _sort_manifest(req.model_dump(mode="json")),
               "exploration": None if exploration is None else _sort_manifest(
                   _Explorations.model_validate_json(exploration).model_dump(mode="json"))}
    request_digest = _sha(_canonical(request, deadline))
    allocations = [a.model_dump(mode="json") for a in sorted(claims.allocations, key=lambda a: (a.source, a.destination, a.batch))]
    decision = dict(domain="continuityproof-decision-v1", request_digest=request_digest,
                    mode=claims.model_version, disposition=claims.status, allocations=allocations)
    matched = {c.case: c for c in assessment.replayed}
    required_cases = []
    for case in req.cases:
        replay = matched.get(case.id)
        required_cases.append(_case_record(case.id, "replayed" if replay else "unavailable",
                                           replay.baseline if replay else None, replay.candidate if replay else None,
                                           (), (), deadline))
    exploratory = []
    for c in sim.exploratory:
        record = _case_record(c.case.id, c.status, c.baseline, c.candidate, c.reasons, c.blocked, deadline)
        record["donor_days"] = None if c.daily is None else [_daily_values(r.baseline, r.candidate, r.candidate)
                                                              for r in c.daily if r.donor]
        exploratory.append(record)
    donor_days = []
    exclusions = []
    for r in assessment.daily:
        if r.donor_only is not None:
            donor_days.append(dict(case=r.case, **_daily_values(r.baseline, r.candidate, r.donor_only)))
        if r.baseline.unmet or r.baseline.reserve_shortfall:
            b = r.baseline
            exclusions.append(dict(rule="baseline_deficient_donor", case=r.case, day=b.day.isoformat(),
                                   facility=b.facility, sku=b.sku, unmet=b.unmet, reserve_shortfall=b.reserve_shortfall))
    reported_exclusions = [r.model_dump(mode="json") for r in claims.screening.exclusions] if claims.screening else []
    producer_exclusions = sorted(reported_exclusions, key=lambda r: (
        r["facility"], r["sku"], r.get("destination") or "", r.get("batch") or "",
        r.get("case") or "", r.get("day") or "", r["reason"]))
    independent = {name: _objectives(metric.scores) if metric else None for name, metric in
                   (("baseline", assessment.baseline), ("candidate", assessment.candidate))}
    reported = dict(baseline=_objectives(claims.baseline_objectives), candidate=_objectives(claims.returned_objectives))
    # Keep attributed solver observations separate from the values reproduced by fixed-plan replay.
    stages = []
    line_units = {f"x/{a.source}/{a.destination}/{a.batch}": a.units for a in claims.allocations}
    for stage in claims.stages:
        observation = stage.model_dump(exclude={"seconds"})
        value = None
        if assessment.candidate is not None and stage.locked:
            value = (line_units.get(stage.name, 0) if stage.name.startswith("x/")
                     else independent["candidate"].get(stage.name))
        observation.update(independent_returned_value=value,
                           matches_returned_lock=None if value is None else value == stage.value)
        stages.append(observation)
    comparisons = {}
    for arm in ("baseline", "candidate"):
        actual, claim = independent[arm], reported[arm]
        comparisons[arm] = None if actual is None or claim is None else {k: claim[k] == v for k, v in actual.items()}
    status = ("rejected" if assessment.status == "rejected" else "incomplete" if sim.incomplete
              else "review_required" if sim.review_required else assessment.status)
    payload = dict(schema_version="continuityproof-evidence-v1", status=status, snapshot_digest=snapshot_digest(data.snapshot),
                   original_request_digest=request_digest, request=request, decision=decision,
                   decision_digest=_sha(_canonical(decision, deadline)), origin_metadata=dict(
                       schema=data.snapshot.version, inventory_policy=data.snapshot.policy_version,
                       seed=data.snapshot.seed, split=data.snapshot.split, margin_days=data.snapshot.min_arrival_shelf_days,
                       freshness_days=data.snapshot.max_age_days, events=data.snapshot.events),
                   required=dict(decision=assessment.status, reasons=[_reason(f) for f in assessment.reasons],
                                 cases=required_cases, independent=independent, producer_objectives=reported, objective_matches=comparisons,
                                 donor_days=donor_days if matched else None,
                                 checks_performed=((["matched_replay", "batch_and_transit_conservation", "projection_and_objective_comparison",
                                                     "screen_candidates_recipients_exclusions", "solver_metadata_consistency"]
                                                    + (["daily_donor_continuity", "qualifying_improvement"] if allocations else [])
                                                    + (["completed_lock_comparison"] if any(s.locked for s in claims.stages) else []))
                                                   if matched else []),
                                 baseline_donor_exclusions=exclusions if matched else None),
                   producer=dict(solver_version=claims.solver_version, status=claims.solver_status,
                                 budget_seconds=claims.budget_seconds, best_bound=claims.best_bound,
                                 lexicographic_optimal=claims.lexicographic_optimal,
                                 seed=claims.solver_seed, workers=claims.workers,
                                 reported_forecasts=(_sort_manifest({"estimates": [f.model_dump(mode="json")
                                     for f in claims.screening.forecasts]})["estimates"] if claims.screening else None),
                                 weights=claims.scenario_weights, reason=claims.reason, stages=stages,
                                 incomplete_stages=claims.incomplete_stages, reported_screen_exclusions=producer_exclusions),
                   exploratory=exploratory, suite_reasons=[_reason(f) for f in sim.reasons],
                   ledger_columns={k: t._fields for k, t in (("pairs", PairDay), ("lots", LotDay),
                                                             ("transit", TransitDay), ("conservation", Balance))},
                   limitations=["Synthetic seven-day assumptions and equal planning weights.",
                                "A reserve shortfall measures inventory policy, not patient outcomes.",
                                "Fixed-plan replay cannot establish solver optimality or real-world safety.",
                                "Exploratory challenges have no assigned probabilities."])
    canonical = _canonical(payload, deadline)
    digest = _sha(canonical)
    summary = _render_evidence(payload)
    # Assemble sorted envelope keys around the already bounded canonical body.
    suffix = _canonical(summary, deadline)
    header = b'{"content_digest":"' + digest.encode("ascii") + b'","human_review":"pending_simulated_review","payload":'
    require(len(header) + len(canonical) + len(b',"summary":}') + len(suffix) <= _EVIDENCE_LIMIT, "evidence byte limit")
    envelope = header + canonical + b',"summary":' + suffix + b'}'
    _time(deadline)
    return VerificationEvidence(digest, status, summary, envelope)


def verify_evidence(raw: bytes, original: OriginalRequest, plan: bytes, allocations: bytes,
                    exploration: bytes | None = None, *, outer_deadline: float | None = None) -> VerificationEvidence:
    """Verify the canonical packet and summary by recomputation; return the recomputed result."""
    deadline = _verification_deadline(outer_deadline)
    require(type(raw) is bytes and len(raw) <= _EVIDENCE_LIMIT, "evidence byte limit")
    inputs = (original.dataset, original.manifest, plan, allocations) + (() if exploration is None else (exploration,))
    require(all(type(b) is bytes for b in inputs) and sum(map(len, inputs)) <= _EVIDENCE_LIMIT, "integrity input limit")
    _check_json(allocations, deadline)
    retained = _LINE_TYPE.validate_json(allocations)
    submitted = _AllocationReceipt.model_validate_json(plan).allocations
    require(unique(retained, "source", "destination", "batch") == unique(submitted, "source", "destination", "batch"),
            "independent allocation mismatch")
    expected = _build_evidence(original, plan, exploration, deadline)
    require(raw == expected.json_bytes, "evidence differs from independent recomputation")
    _time(deadline)
    return expected
