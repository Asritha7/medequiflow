"""Synthetic fixture binding, domain adapters and bounded worker entry point."""
import json
import sys
from time import monotonic
from dataclasses import dataclass, replace
from fractions import Fraction
from datetime import date
from hashlib import sha256
from typing import Annotated, Literal

from pydantic import MISSING, BeforeValidator, ConfigDict, Field, TypeAdapter

from .models import Dataset, Facility, Record, SKU, Stock, Units
from . import optimization as opt, planning_fixtures as recipes, verification as verification
from .optimization import NetworkCase
from .forecasting import DailyForecast, InsufficientEvidence, forecast
from .projection import Projection, project
from .envelope import Envelope, envelope
from .synthetic import OUTPUT, REFERENCE, apply_signature_opening
from .validation import validate

Id = Annotated[str, Field(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9_.-]+$")]
Profile = Literal["development", "signature"]
DemandSource = Literal["forecast", "authored_demo"]
REVISION = "cp6.2-v1"
FILE_HASH = "0925b6f5ce458945ff19d4950a3a94381bb182d05904d54dfb1d635c454e4a72"
SNAPSHOTS = {
    "development": "21fe57fb0a1a7ec44b4bd0b5a05abdc83c9b964b3a65d5458b40cac46814b431",
    "signature": "9bb8ba9ed4556e71028c5143fc00adce3b979edd473be15687675bb561165de4",
}


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str, field: str | None = None):
        super().__init__(message)
        self.status, self.code, self.field = status, code, field


_ID_ADAPTER = TypeAdapter(Id)


def resolve_profile(value):
    profile = _ID_ADAPTER.validate_python(value)
    if profile not in SNAPSHOTS:
        raise ApiError(404, "unknown_resource", "Unknown profile.", "profile")
    return profile


SelectorProfile = Annotated[Profile, BeforeValidator(resolve_profile)]


class Context(Record):
    profile: Profile
    revision: Id
    snapshot_hash: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    origin: date
    seed: int
    synthetic: Literal[True] = True
    demand_source: DemandSource


class ProfileInfo(Record):
    profile: Profile
    revision: Id
    origin: date
    demand_source: DemandSource
    assumptions: str
    required_cases: list[NetworkCase]
    exploratory_ids: list[Id]


class InventoryRow(Stock):
    sku: Id
    expiry: date
    status: Literal["released", "quarantined", "recalled"]


class UnitRow(Record):
    sku: Id
    units: Units


class BenchmarkRow(Record):
    strategy: Id
    case: Id
    unmet_by_sku: list[UnitRow] | None
    unmet_units: Units
    worst_service: str | None
    expiry_units: Units
    trip_cost_minor_units: Units
    dispatch_units: Units
    lines: Units


@dataclass
class Fixture:
    data: Dataset
    context: Context
    facilities: list[Facility]
    medicines: list[SKU]
    inventory: list[InventoryRow]
    all_facilities: set[str]
    all_skus: set[str]


def read_fixture(profile: str, revision: str) -> Fixture:
    resolve_profile(profile)
    if revision != REVISION:
        raise ApiError(409, "revision_conflict", "Unavailable revision.", "revision")
    try:
        with OUTPUT.open("rb") as stream:
            raw = stream.read(3_339_762 + 1)
        if sha256(raw).hexdigest() != FILE_HASH:
            raise ValueError("unpublished fixture")
        data = Dataset.model_validate_json(raw)
        validate(data)
        s = data.snapshot
        if profile == "signature":
            apply_signature_opening(data)
        if (s.seed, s.split, s.reference_date, data.snapshot_hash) != (
            1000, "development", REFERENCE, SNAPSHOTS[profile]
        ):
            raise ValueError("invalid fixture binding")
    except (OSError, ValueError) as exc:
        raise ApiError(500, "fixture_integrity", "Synthetic fixture failed validation.") from exc
    sites = {f.id for f in s.facilities}
    skus = {m.id for m in s.skus}
    scope = sites if profile == "development" else {"F02", "F03", "F04"}
    products = skus if profile == "development" else {"S01"}
    batches = {b.id: b for b in s.batches}
    inventory = []
    for stock in s.inventory:
        batch = batches[stock.batch]
        if stock.facility in scope and batch.sku in products:
            inventory.append(InventoryRow(**stock.model_dump(), sku=batch.sku,
                                          expiry=batch.expiry, status=batch.status))
    return Fixture(
        data,
        Context(profile=profile, revision=revision, snapshot_hash=data.snapshot_hash,
                origin=s.reference_date, seed=s.seed,
                demand_source="forecast" if profile == "development" else "authored_demo"),
        sorted((f for f in s.facilities if f.id in scope), key=lambda f: f.id),
        sorted((m for m in s.skus if m.id in products), key=lambda m: m.id),
        sorted(inventory, key=lambda row: (row.facility, row.sku, row.batch)), sites, skus,
    )


def profile_info(context: Context) -> ProfileInfo:
    signature = context.profile == "signature"
    return ProfileInfo(
        **context.model_dump(include={"profile", "revision", "origin", "demand_source"}),
        assumptions=("Three synthetic sites, S01, authored seven-day loads and delayed arrival."
                     if signature else "Seed 1000, operational forecasts and assumed 1.30 stress."),
        required_cases=list(recipes.required_cases(context.profile)),
        exploratory_ids=sorted(c["id"] for c in recipes.representative_challenges(context.profile)),
    )


# CP 4.5 matched outcomes in docs/OPTIMIZATION_BENCHMARK.md. Each strategy used
# one allocation across both cases. Development publishes aggregate unmet only.
def benchmark_rows(profile: Profile) -> list[BenchmarkRow]:
    signature = profile == "signature"
    if signature:
        cases, expiry = ("base", "delayed"), (0, 0)
        observations = [
            ("none", (160, 160), ("3/7", "3/7"), 0, 0, 0),
            ("nearest", (0, 0), ("1", "1"), 100, 160, 1),
            ("largest", (0, 40), ("1", "6/7"), 100, 160, 1),
            ("primary", (0, 0), ("1", "1"), 200, 160, 2),
            ("full", (0, 0), ("1", "1"), 200, 160, 2),
        ]
    else:
        cases, expiry = ("base", "stress"), (128, 124)
        observations = [
            ("none", (22, 57), ("23/42", "23/56"), 0, 0, 0),
            ("nearest", (0, 0), ("1", "1"), 200, 57, 2),
            ("largest", (0, 0), ("1", "1"), 200, 57, 2),
            ("primary", (0, 0), ("1", "1"), 200, 96, 4),
            ("full", (0, 0), ("1", "1"), 200, 57, 2),
        ]
    return [
        BenchmarkRow(strategy=strategy, case=case, unmet_units=unmet[i],
                     unmet_by_sku=[UnitRow(sku="S01", units=unmet[i])] if signature else None,
                     worst_service=service[i], expiry_units=expiry[i], trip_cost_minor_units=cost,
                     dispatch_units=units, lines=lines)
        for strategy, unmet, service, cost, units, lines in sorted(observations)
        for i, case in enumerate(cases)
    ]


class PlanSelect(Record):
    profile: SelectorProfile
    revision: Id


class ForecastSelect(PlanSelect):
    facility: Id
    sku: Id
    destination: Id | MISSING = MISSING


class ForecastResult(Record):
    context: Context
    estimate: DailyForecast | InsufficientEvidence
    projections: tuple[Projection, ...]
    envelope: Envelope | None


def forecast_pair(query: ForecastSelect) -> ForecastResult:
    fixture = read_fixture(query.profile, query.revision)
    if fixture.context.demand_source != "forecast":
        raise ApiError(422, "invalid_contract", "Historical forecast unavailable for profile.", "profile")
    for field, known in (("facility", fixture.all_facilities), ("sku", fixture.all_skus),
                         ("destination", fixture.all_facilities)):
        value = getattr(query, field)
        if value is not MISSING and value not in known:
            raise ApiError(404, "unknown_resource", "Unknown identifier.", field)
    if query.destination == query.facility:
        raise ApiError(422, "invalid_contract", "Destination must differ from donor.", "destination")
    s = fixture.data.snapshot
    estimate = forecast((r for r in s.history if (r.facility, r.sku) == (query.facility, query.sku)),
                        s.reference_date)
    timelines, capacity = (), None
    if isinstance(estimate, DailyForecast):
        timelines = tuple(project(s, estimate, demand_case=case) for case in ("base", "assumed_stress"))
        if query.destination is not MISSING:
            capacity = envelope(s, estimate, query.destination)
    return ForecastResult(context=fixture.context, estimate=estimate, projections=timelines, envelope=capacity)


class PlanRef(Record):
    profile: SelectorProfile
    revision: Id
    decision_digest: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]


class SolverView(Record):
    source: Literal["producer"] = "producer"
    solver_status: Literal["NOT_RUN", "OPTIMAL", "FEASIBLE", "UNKNOWN", "INFEASIBLE", "MODEL_INVALID"]
    solver_version: str
    workers: Literal[1]
    solver_seed: int
    budget_seconds: float
    runtime_seconds: float
    best_bound: int | None
    stages: tuple[opt.StageResult, ...]
    incomplete_stages: tuple[str, ...]
    lexicographic_optimal: bool


class PlanResult(Record):
    context: Context
    status: Literal["candidate_unvalidated", "no_transfer", "insufficient_evidence", "rejected"]
    reason: str
    allocations: tuple[opt.Allocation, ...]
    solver: SolverView
    baseline: opt.Objectives | None
    returned: opt.Objectives | None
    plan_ref: PlanRef | None
    continuation_reason: str | None


@dataclass(frozen=True)
class Decision:
    view: PlanResult
    original: verification.OriginalRequest
    receipt: bytes
    producer: bytes
    challenges: bytes
    binding: verification.SimulationBinding


def canonical(value) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def plan_decision(query: PlanSelect, deadline: float) -> Decision:
    fixture = read_fixture(query.profile, query.revision)
    original, plan = recipes.compute(fixture.data, query.profile, deadline=deadline)
    receipt = canonical([line.model_dump(mode="json") for line in plan.allocations])
    producer = plan.model_dump_json().encode()
    suite = recipes.challenge_manifest(recipes.representative_challenges(query.profile))
    binding = verification.SimulationBinding.capture(original, producer, suite)
    claims = json.loads(producer)
    if canonical(claims["allocations"]) != receipt:
        raise ApiError(500, "plan_integrity", "Allocation receipt mismatch.")
    ref = None
    if (plan.status in ("candidate_unvalidated", "no_transfer") and plan.lexicographic_optimal
            and plan.solver_status == "OPTIMAL" and not plan.incomplete_stages):
        del claims["runtime_seconds"], claims["construction_seconds"]
        for stage in claims["stages"]:
            del stage["seconds"]
        fingerprint = canonical(["cp6.3-decision-v1", query.model_dump(), binding.dataset.hex(),
                                 binding.request.hex(), binding.exploration.hex(), sha256(receipt).hexdigest(),
                                 sha256(canonical(claims)).hexdigest()])
        ref = PlanRef(**query.model_dump(), decision_digest=sha256(fingerprint).hexdigest())
    solver = SolverView(**{key: getattr(plan, key) for key in SolverView.model_fields if key != "source"})
    view = PlanResult(context=fixture.context, status=plan.status, reason=plan.reason, allocations=plan.allocations,
                      solver=solver, baseline=plan.baseline_objectives, returned=plan.returned_objectives,
                      plan_ref=ref, continuation_reason=None if ref else "No reproducible completed decision.")
    if monotonic() >= deadline:
        raise ApiError(504, "deadline", "Operation timed out.")
    return Decision(view, original, receipt, producer, suite, binding)


def regenerate(ref: PlanRef, deadline: float) -> Decision:
    decision = plan_decision(PlanSelect(profile=ref.profile, revision=ref.revision), deadline)
    if decision.view.plan_ref != ref:
        raise ApiError(409, "decision_conflict", "Decision could not be reproduced.")
    return decision


class ValidationSelect(Record):
    plan_ref: PlanRef


class SimulationSelect(ValidationSelect):
    challenge_id: Id | MISSING = MISSING


class ReportSelect(SimulationSelect):
    format: Literal["json", "summary"]


class RowView(Record):
    # Domain ledgers use named tuples. Serialize their named attributes as JSON objects.
    model_config = ConfigDict(from_attributes=True)


class PairDayView(RowView):
    facility: Id
    sku: Id
    day: date
    demand: int
    served: int
    unmet: int
    usable: int
    reserve_shortfall: int


class DailyComparisonView(RowView):
    case: Id
    baseline: PairDayView
    candidate: PairDayView
    donor_only: PairDayView | None
    unmet_change: int
    reserve_change: int
    incremental_unmet: int
    incremental_reserve: int


class PairServiceView(RowView):
    case: Id
    facility: Id
    sku: Id
    demand: int
    served: int
    unresolved: int
    service: Fraction | None
    first_unmet: date | None
    stockout_days: int


class ExpiryRow(UnitRow):
    case: Id


class MetricsView(Record):
    scores: opt.Objectives
    pairs: tuple[PairServiceView, ...]
    expiry_by_case_sku: tuple[ExpiryRow, ...]


class RequiredView(Record):
    status: Literal["rejected", "abstained", "no_transfer", "passed_modeled_checks"]
    reasons: tuple[verification.Finding, ...]
    baseline: MetricsView | None
    candidate: MetricsView | None
    daily: tuple[DailyComparisonView, ...]


class RiskDayView(RowView):
    baseline: PairDayView
    candidate: PairDayView
    donor: bool
    recipient: bool
    incremental_unmet: int
    incremental_reserve: int
    baseline_expiry: int
    candidate_expiry: int


class BlockedLineView(RowView):
    allocation: opt.Allocation
    reason: verification.Finding


class ChallengeView(Record):
    id: Id
    status: Literal["evaluated", "risk", "blocked", "rejected", "incomplete"]
    reasons: tuple[verification.Finding, ...]
    blocked: tuple[BlockedLineView, ...]
    daily: tuple[RiskDayView, ...] | None
    baseline_unmet_units: int | None
    candidate_unmet_units: int | None


class ValidationResult(Record):
    context: Context
    required: RequiredView
    human_review: Literal["pending_simulated_review"] = "pending_simulated_review"
    dispatch_authorized: Literal[False] = False


class SimulationResult(ValidationResult):
    exploratory: tuple[ChallengeView, ...]
    reasons: tuple[verification.Finding, ...]
    review_required: bool
    incomplete: bool


def metrics_view(metrics: verification.Metrics | None):
    if metrics is None:
        return None
    expiry = tuple(ExpiryRow(case=case, sku=sku, units=qty)
                   for (case, sku), qty in sorted(metrics.expiry_by_case_sku.items()))
    return MetricsView(scores=metrics.scores, pairs=metrics.pairs, expiry_by_case_sku=expiry)


def check_replay_deadline(reasons):
    if any(reason.code == "DEADLINE" for reason in reasons):
        raise ApiError(504, "deadline", "Independent replay timed out.")


def required_view(result: verification.Assessment):
    check_replay_deadline(result.reasons)
    return RequiredView(status=result.status, reasons=result.reasons, baseline=metrics_view(result.baseline),
                        candidate=metrics_view(result.candidate), daily=result.daily)


def unmet_units(arm: verification.Arm | None):
    return None if arm is None else sum(row.unmet for row in arm.pairs)


def challenge_view(case: verification.Exploration):
    return ChallengeView(id=case.case.id, status=case.status, reasons=case.reasons, blocked=case.blocked,
                         daily=case.daily, baseline_unmet_units=unmet_units(case.baseline),
                         candidate_unmet_units=unmet_units(case.candidate))


def bound_decision(ref: PlanRef, deadline: float):
    decision = regenerate(ref, deadline)
    captured = verification.SimulationBinding.capture(decision.original, decision.producer, decision.challenges)
    if captured != decision.binding or canonical(json.loads(decision.producer)["allocations"]) != decision.receipt:
        raise ApiError(409, "decision_conflict", "Regenerated decision inputs differ.")
    return decision


def selected_suite(decision: Decision, challenge_id: str | MISSING):
    suite, binding = decision.challenges, decision.binding
    if challenge_id is not MISSING:
        cases = [c for c in json.loads(suite)["cases"] if c["id"] == challenge_id]
        if not cases:
            if any(challenge_id == c["id"] for profile in SNAPSHOTS
                   for c in recipes.representative_challenges(profile)):
                raise ApiError(422, "invalid_contract", "Challenge unavailable for this profile.", "challenge_id")
            raise ApiError(404, "unknown_resource", "Unknown challenge.", "challenge_id")
        suite = recipes.challenge_manifest(cases)
        binding = replace(binding, exploration=sha256(suite).digest())
    return suite, binding


def verify_decision(query: ValidationSelect, deadline: float):
    decision = bound_decision(query.plan_ref, deadline)
    verification_deadline = min(deadline, monotonic() + 5.0)
    if not isinstance(query, SimulationSelect):
        required = verification.assess_plan(decision.original, decision.producer, outer_deadline=verification_deadline)
        return ValidationResult(context=decision.view.context, required=required_view(required))

    suite, binding = selected_suite(decision, query.challenge_id)
    result = verification.simulate_plan(decision.original, decision.producer, suite, binding=binding,
                                        outer_deadline=verification_deadline)
    check_replay_deadline(result.reasons)
    return SimulationResult(context=decision.view.context, required=required_view(result.required),
                            exploratory=tuple(challenge_view(case) for case in result.exploratory),
                            reasons=result.reasons, review_required=result.review_required, incomplete=result.incomplete)


def verified_report(query: ReportSelect, deadline: float) -> bytes:
    decision = bound_decision(query.plan_ref, deadline)
    verify_by = min(deadline, monotonic() + 5.0)
    suite, _ = selected_suite(decision, query.challenge_id)
    try:
        packet = verification.build_evidence(decision.original, decision.producer, suite, outer_deadline=verify_by)
        verified = verification.verify_evidence(packet.json_bytes, decision.original, decision.producer,
                                                decision.receipt, suite, outer_deadline=verify_by)
    except TimeoutError:
        raise ApiError(504, "deadline", "Evidence verification timed out.") from None
    except (ValueError, OverflowError):
        raise ApiError(500, "evidence_integrity", "Evidence failed independent verification.") from None
    return verified.json_bytes if query.format == "json" else verified.summary.encode("utf-8")


RESPONSE_LIMIT = 4 * 1024**2


def worker(operation, payload, deadline):
    try:
        if operation == "forecast":
            result = forecast_pair(ForecastSelect.model_validate_json(payload))
        elif operation == "optimize":
            result = plan_decision(PlanSelect.model_validate_json(payload), deadline).view
        elif operation == "validate":
            result = verify_decision(ValidationSelect.model_validate_json(payload), deadline)
        elif operation == "simulate":
            result = verify_decision(SimulationSelect.model_validate_json(payload), deadline)
        elif operation == "reports":
            result = verified_report(ReportSelect.model_validate_json(payload), deadline)
        else:
            raise ValueError("unknown operation")
        body = result if isinstance(result, bytes) else result.model_dump_json().encode()
        if len(body) > RESPONSE_LIMIT:
            message = ("Complete evidence exceeds the response limit. Request summary format."
                       if operation == "reports" else "Result exceeds size limit.")
            raise ApiError(500, "output_limit", message)
        if monotonic() >= deadline:
            raise ApiError(504, "deadline", "Operation timed out.")
        return b"200" + body
    except ApiError as exc:
        return str(exc.status).encode() + canonical({"error": {
            "code": exc.code, "message": str(exc), "field": exc.field, "retryable": exc.status in (503, 504)}})


if __name__ == "__main__":
    sys.stdout.buffer.write(worker(sys.argv[1], sys.stdin.buffer.read(4097), float(sys.argv[2])))
