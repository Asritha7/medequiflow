"""One fresh-process preliminary benchmark observation (JSON on stdout)."""
import argparse
from collections import Counter
from fractions import Fraction
import json
import resource
import sys
from time import monotonic

from medequiflow import optimization as opt
from medequiflow.planning_fixtures import signature_screen
from medequiflow.synthetic import OUTPUT, apply_signature_opening
from medequiflow.validation import load_dataset


def signature(data, opening=120):
    """Author the approved three-site scope on an in-memory development snapshot."""
    apply_signature_opening(data, opening)
    return signature_screen(data)


def greedy(snapshot, screen, strategy):
    need = Counter()
    surplus = {}
    for b in screen.baselines:
        pair = b.facility, b.sku
        p = b.projection
        need[pair] = max(need[pair], p.total_unmet)
        headroom = p.days[-1].closing_usable - p.reserve_units
        surplus[pair] = min(surplus.get(pair, headroom), headroom)
    expiry = {b.id: b.expiry for b in snapshot.batches}
    def order(c):
        rank = c.arrivals["base"] if strategy == "nearest" else -surplus[c.source, c.sku]
        return c.destination, c.sku, rank, c.source, expiry[c.batch], c.batch
    used = Counter()
    lines = []
    for c in sorted(screen.candidates, key=order):
        key = c.source, c.batch
        dest = c.destination, c.sku
        units = min(need[dest], c.physical_upper_bound - used[key])
        if units:
            used[key] += units
            need[dest] -= units
            lines.append(opt.Allocation(**c.model_dump(), units=units, dispatch=screen.origin))
    return tuple(lines)


def observe(fixture, strategy):
    data = load_dataset(OUTPUT)
    prepare = signature(data) if fixture == "signature" else lambda deadline: opt.generate_candidates(data, _deadline=deadline)
    start = monotonic()
    deadline = start + opt.SECONDS
    screen = prepare(deadline)
    screened = monotonic()
    plan = None
    if strategy in ("primary", "full"):
        plan = opt._primary_plan(data.snapshot, screen, start, deadline, primary_only=strategy == "primary")
        rows, lines = plan.outcomes, plan.allocations
    else:
        lines = greedy(data.snapshot, screen, strategy) if strategy != "none" else ()
        rows = opt._fixed_outcomes(data.snapshot, screen, lines, deadline)
    elapsed = monotonic() - start
    objectives = opt._metrics(rows, lines, opt._supply_denominators(screen.baselines))
    donors = {(a.source, a.sku) for a in lines}
    cases = {}
    for case in screen.cases:
        selected = [b for b in rows if b.case == case.id]
        fractions = []
        breaches = []
        for b in selected:
            p = b.projection
            demand = sum(day.demand for day in p.days)
            if demand:
                fractions.append(Fraction(demand - p.total_unmet, demand))
            if (b.facility, b.sku) in donors:
                breaches.extend((b.facility, b.sku, str(d.day), d.unmet, d.reserve_shortfall)
                                for d in p.days if d.reserve_shortfall or d.unmet)
        cases[case.id] = dict(unmet=sum(b.projection.total_unmet for b in selected),
                              service=str(min(fractions)) if fractions else None, donor_breaches=breaches,
                              expiry=sum(d.expiry_waste for b in selected for d in b.projection.days))
    vector = {f"x/{a.source}/{a.destination}/{a.batch}": a.units for a in lines}
    locks = {r.name: r.value for r in plan.stages if r.locked} if plan else {}
    mismatches = [k for k,v in locks.items() if getattr(objectives, k, vector.get(k, 0)) != v]
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return dict(fixture=fixture, strategy=strategy, snapshot_hash=data.snapshot_hash,
                objectives=objectives.model_dump(mode="json"), cases=cases, allocations=vector,
                status=plan.status if plan else "reference", solver=plan.solver_status if plan else "NOT_RUN",
                complete=plan.lexicographic_optimal if plan else False,
                incomplete=plan.incomplete_stages if plan else (), locks_mismatched=mismatches,
                stages=[r.model_dump() for r in plan.stages] if plan else [],
                screen_s=screened-start, build_s=plan.construction_seconds if plan else None,
                solver_s=sum(r.seconds for r in plan.stages) if plan else None, total_s=elapsed,
                rss_mib=rss/(1024**2 if sys.platform == "darwin" else 1024))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixture", choices=("signature", "development"))
    parser.add_argument("strategy", choices=("none", "nearest", "largest", "primary", "full"))
    args = parser.parse_args()
    print(json.dumps(observe(args.fixture, args.strategy), sort_keys=True))
