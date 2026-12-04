"""Offline, per-seed planning and replay primitives. No public endpoint or benchmark runner."""
from collections import defaultdict
from dataclasses import dataclass
from datetime import timedelta
import json
from time import monotonic

from scripts.benchmark_optimization import greedy
from . import optimization as opt, verification as v
from .envelope import envelope, _prefix
from .evaluation_fixtures import Fixture, STRATEGIES, encode, sha
from .models import Dataset, Demand, KINDS, Scenario
from .planning_fixtures import original, request, required_cases
from .validation import require, unique, validate

PASS = ("passed_modeled_checks", "no_transfer")


def _request(data, cases, mode="lex-fefo-v1"):
    s = data.snapshot
    req = request(data, [f.id for f in s.facilities], [k.id for k in s.skus], cases, v.Operational(source="forecast"))
    return req.model_copy(update={"optimizer_version": mode})


def _safe_greedy(s, screen, deadline, skips):
    forecasts = unique(screen.forecasts, "facility", "sku")
    lots = unique(screen.candidates, "source", "destination", "batch")
    routes = sorted({(c.destination, c.sku, c.arrivals["base"], c.source) for c in screen.candidates})
    remaining = defaultdict(int)
    for row in screen.baselines:
        pair = row.facility, row.sku
        remaining[pair] = max(remaining[pair], row.projection.total_unmet)
    committed = defaultdict(dict)
    accepted = ()
    score = opt._scores(screen.baselines)[1]
    for dest, sku, _, src in routes:
        opt._check_time(deadline)
        if not remaining[dest, sku]:
            continue
        capacity = envelope(s, forecasts[src, sku], dest, policy=screen.policy,
                            stresses=tuple(c.for_source(src) for c in screen.cases[1:]), committed=committed[src, sku])
        units = min(remaining[dest, sku], capacity.maximum_units or 0)
        witness = _prefix(capacity.withdrawal, units)
        if not witness:
            skips.append([src, dest, sku, capacity.reason])
            continue
        trial = accepted + tuple(opt.Allocation(**lots[src, dest, lot].model_dump(), units=n, dispatch=screen.origin)
                                 for lot, n in witness.items())
        rows = opt._fixed_outcomes(s, screen, trial, deadline)
        donors = {(a.source, a.sku) for a in trial}
        protected = all(not r.projection.total_unmet and not r.projection.reserve_breach_dates
                        for r in rows if (r.facility, r.sku) in donors)
        improved = opt._scores(rows)[1]
        if protected and improved < score:
            accepted, score = trial, improved
            remaining[dest, sku] -= units
            committed[src, sku][dest] = witness
        else:
            skips.append([src, dest, sku, "donor check failed" if not protected else "no strict unmet improvement"])
    return accepted


@dataclass(frozen=True)
class Decision:
    strategy: str
    origin_digest: str
    status: str
    required: str
    reasons: tuple[str, ...]
    receipt: bytes
    producer: bytes | None
    native_verdict: str | None
    eligible_recipients: tuple[tuple[str, str], ...]
    planning_seconds: float

    def record(self):
        semantic = [self.origin_digest, self.strategy, self.status, self.required, self.native_verdict, sha(self.receipt)]
        return dict(semantic_sha256=sha(encode(semantic)), version="phase8-decision-v1", strategy=self.strategy, origin_sha256=self.origin_digest,
                    producer_status=self.status, native_verdict=self.native_verdict, required=self.required,
                    reasons=self.reasons, allocations=json.loads(self.receipt), receipt_sha256=sha(self.receipt),
                    producer_sha256=sha(self.producer) if self.producer is not None else None,
                    eligible_recipients=self.eligible_recipients, planning_seconds=self.planning_seconds)


def _decide(data, strategy, origin_digest):
    common = required_cases("development")
    cases = common[:1] if strategy == "base_only" else common
    producer = None
    native = None
    reasons = []
    receipt = b"[]"
    eligible = ()
    required = "abstained"
    start = monotonic()
    elapsed = None
    deadline = start + opt.SECONDS
    try:
        screen = opt.generate_candidates(data, stresses=cases[1:], _offline_origin=True, _deadline=deadline)
        if strategy in ("primary", "full", "base_only"):
            plan = opt._primary_plan(data.snapshot, screen, start, deadline, primary_only=strategy == "primary")
            lines = plan.allocations
            status = plan.status
            receipt = encode([a.model_dump(mode="json") for a in lines])
            elapsed = monotonic() - start
            producer = plan.model_dump_json().encode()
            req = _request(data, cases, plan.model_version)
            assessment = v._bounded_assessment(original(data, req), producer, with_claims=True, offline_origin=True)
            native = assessment.status
            reasons.extend(f.code + ": " + f.metric for f in assessment.reasons)
            if plan.incomplete_stages and status not in ("insufficient_evidence", "rejected"):
                status = "incomplete"
            reasons.append(plan.reason)
        else:
            status = "proposed" if screen.status == "screened" else "insufficient_evidence"
            if strategy == "safe_greedy":
                skips = []
                lines = _safe_greedy(data.snapshot, screen, deadline, skips)
                reasons.extend(" / ".join(row) for row in skips)
            elif strategy == "none":
                lines = ()
            else:
                lines = greedy(data.snapshot, screen, strategy)
            receipt = encode([a.model_dump(mode="json") for a in lines])
            opt._check_time(deadline)
            elapsed = monotonic() - start
        # The control's base-only receipt stays intact. Stress has the same route
        # times by protocol; independent replay checks both projected arrival dates.
        common_receipt = receipt
        if strategy == "base_only":
            common_receipt = encode([dict(a, arrivals={**a["arrivals"], "stress": a["arrivals"]["base"]})
                                     for a in json.loads(receipt)])
        assessment = v._bounded_assessment(original(data, _request(data, common)), common_receipt,
                                            with_claims=False, offline_origin=True)
        required = assessment.status
        eligible = tuple(sorted({(p.facility, p.sku) for p in assessment.baseline.pairs if p.unresolved}
                                if assessment.baseline else set()))
        reasons.extend(f.code + ": " + f.metric for f in assessment.reasons)
    except (ValueError, TimeoutError, OverflowError) as exc:
        status = "incomplete" if isinstance(exc, TimeoutError) else "rejected"
        reasons.append(str(exc))
    return Decision(strategy, origin_digest, status, required, tuple(reasons), receipt, producer, native, eligible,
                    elapsed if elapsed is not None else monotonic() - start)


@dataclass(frozen=True)
class SealedSeed:
    fixture: Fixture
    decisions: tuple[Decision, ...]
    digest: str

    def record(self):
        return dict(version="phase8-seed-v1", split=self.fixture.split, seed=self.fixture.seed,
                    dataset_sha256=self.fixture.dataset_sha256, origin_sha256=self.fixture.origin_sha256,
                    realization_sha256=self.fixture.realization_sha256, decision_set_sha256=self.digest,
                    decisions=[d.record() for d in self.decisions])


def _seal(fixture, decisions):
    return sha(encode([fixture.dataset_sha256, fixture.origin_sha256, fixture.realization_sha256,
                       [d.record() for d in decisions]]))


def plan_seed(fixture, directory):
    raw = fixture.read(directory, "origin")
    data = Dataset.model_validate_json(raw)
    validate(data, offline_origin=True)
    require((data.snapshot.seed, data.snapshot.split) == (fixture.seed, fixture.split), "origin identity mismatch")
    index = (fixture.seed - (9000 if fixture.split == "held_out" else 1000)) % len(STRATEGIES)
    order = STRATEGIES[index:] + STRATEGIES[:index]
    decisions = tuple(_decide(data, key, fixture.origin_sha256) for key in order)
    return SealedSeed(fixture, decisions, _seal(fixture, decisions))


def replay_case(sealed, directory, strategy, case_id):
    """Reveal one frozen realization only after checking the complete decision set."""
    fixture = sealed.fixture
    decisions = unique(sealed.decisions, "strategy")
    require(decisions.keys() == set(STRATEGIES) and all(d.origin_digest == fixture.origin_sha256 for d in decisions.values())
            and _seal(fixture, sealed.decisions) == sealed.digest, "incomplete or mismatched decision seal")
    require(strategy in STRATEGIES and case_id in (*KINDS, "combined", "stale"), "unregistered evaluation key")
    decision = decisions[strategy]
    record = dict(version="phase8-scenario-v1", seed=fixture.seed, split=fixture.split, strategy=strategy,
                  scenario=case_id, decision_set_sha256=sealed.digest, receipt_sha256=sha(decision.receipt),
                  required=decision.required, producer_status=decision.status, status="incomplete",
                  fallback_reason=None, policy_arm=None, donor_harm=None, evidence=None, reason=None)
    try:
        deadline = monotonic() + 5
        data = Dataset.model_validate_json(fixture.read(directory, "origin"))
        realized = json.loads(fixture.read(directory, "realization"))
        s = data.snapshot
        weeks = {(row.facility, row.sku): row.units for row in (Demand.model_validate(r) for r in realized["demand"])}
        overlays = {r["id"]: Scenario.model_validate_json(encode(r)) for r in realized["scenarios"]}
        require(weeks.keys() == {(f.id, k.id) for f in s.facilities for k in s.skus}
                and tuple(overlays) == KINDS, "realization scope mismatch")
        overlay = overlays["demand_surge" if case_id == "combined" else case_id if case_id in KINDS else "ordinary_shortage"]
        weeks.update({(r.facility, r.sku): r.units for r in overlay.demand_overrides})
        delays = overlays["delayed_replenishment"].delays if case_id == "combined" else overlay.delays
        stamps = ()
        if case_id == "stale":
            first = min(s.inventory, key=lambda r: (r.facility, r.batch))
            stamps = (v.InventoryDate(facility=first.facility, batch=first.batch,
                                      as_of=s.reference_date-timedelta(days=s.max_age_days+1)),)
        case = v.ExploratoryCase(id=case_id, receipt_delays=tuple(delays), closures=tuple(overlay.closures),
                                 inventory_dates=stamps)
        usable = (decision.required in PASS and decision.native_verdict in (*PASS, None)
                  and decision.status in ("proposed", "candidate_unvalidated", "no_transfer"))
        lines = v._LINE_TYPE.validate_json(decision.receipt) if usable else ()
        network = v._scenario_inputs(s, _request(data, required_cases("development")), weeks, lines, (case,), deadline)
        outcome = v._explore(network, case, deadline, realized_week=True)
        candidate = outcome.candidate if usable else None
        status = outcome.status if usable or outcome.baseline is None else "fallback"
        evidence = v._case_record(case_id, status, outcome.baseline, candidate, outcome.reasons, outcome.blocked, deadline)
        harm = None
        if candidate is not None:
            harm = [v._daily_values(r.baseline, r.candidate) for r in outcome.daily if r.donor]
        fallback = None if outcome.baseline is None or candidate is not None else (
            "blocked" if usable else "decision unavailable: " + decision.status + "/" + decision.required)
        v._time(deadline)
        record.update(status=status, evidence=evidence, donor_harm=harm, fallback_reason=fallback,
                      policy_arm="baseline" if fallback else "candidate" if candidate is not None else None)
    except (ValueError, OSError, TimeoutError, OverflowError) as exc:
        record.update(reason=str(exc))
    return record
