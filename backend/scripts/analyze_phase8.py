"""Read-only CP 8.4 analysis of authenticated synthetic replay and timing records."""
from collections import Counter, defaultdict
from functools import lru_cache
from itertools import product
from pathlib import Path
import argparse
import json
import platform

import numpy as np

from medequiflow.evaluation_fixtures import SEEDS, STRATEGIES, encode, sha
from medequiflow.models import KINDS
from medequiflow.validation import require
from scripts.phase8_attribution import frozen_integrity
from scripts.run_phase8 import CASES, INPUT, PIN, atomic, read, unblob

RUN = "5bcf3141851e03b791a913dd5ed23520d93405a73729c8275cdaf82357f976cc"
HIGHER = {"normalized_service", "worst_service"}
TARGETS = {"unmet": 30, "stockout_days": 30, "expiry": 20}


def grid(name, fields, dimensions):
    result = {}
    for line in (INPUT/"execution"/(name+".jsonl")).read_bytes().splitlines():
        row = json.loads(line)
        key = tuple(row[field] for field in fields)
        require(key not in result, "duplicate " + name)
        result[key] = row
    require(set(result) == set(product(*dimensions)), "incomplete " + name)
    return result


def verified(manifest):
    raw = manifest.read_bytes()
    require(manifest.resolve() == INPUT/"run.json" and sha(raw) == RUN, "execution manifest mismatch")
    run = json.loads(raw)
    frozen = (INPUT/"freeze.json").read_bytes()
    require(sha(frozen) == run["freeze_sha256"] == PIN, "freeze mismatch")
    freeze = json.loads(frozen)
    cfg = freeze["configuration"]
    require((cfg["case_weight"], cfg["seed_weight"]) == ("1/8", "1/100") and
            cfg["scenarios"] == list(KINDS) and cfg["strategies"] == list(STRATEGIES) and
            cfg["seeds"] == list(SEEDS), "population or weights mismatch")
    for entry in freeze["fixtures"]:
        for part in ("origin", "realization"):
            require(sha((INPUT/str(entry["seed"])/(part+".json")).read_bytes()) == entry[part+"_sha256"], part)
    for name, checksum in run["files"].items():
        require(sha((INPUT/name).read_bytes()) == checksum, "execution artifact mismatch: "+name)
    decisions = grid("decisions", ("seed", "strategy"), (SEEDS, STRATEGIES))
    seals = grid("seeds", ("seed",), (SEEDS,))
    rows = grid("scenarios", ("seed", "strategy", "scenario"), (SEEDS, STRATEGIES, CASES))
    for (seed, strategy, case), row in rows.items():
        require(row["split"] == "held_out" and row["panel"] == ("primary" if case in KINDS else "diagnostic")
                and row["decision_set_sha256"] == seals[seed,]["decision_set_sha256"]
                and row["receipt_sha256"] == decisions[seed,strategy]["receipt_sha256"], "row binding mismatch")
    return run["coverage"], decisions, rows


@lru_cache(maxsize=100)
def arm_summary(obj, recipients):
    arm = json.loads(unblob(obj))
    sku = defaultdict(Counter)
    supply = recipient = 0
    for w in arm["weekly"]:
        k = sku[w["sku"]]
        for field in ("unmet", "served", "demand", "stockout_days"):
            k[field] += w[field]
        if (w["facility"], w["sku"]) in recipients:
            recipient += w["unmet"]
    for site, code, day, batch, opening, sent, external, incoming, expired, *_ in arm["ledger"]["lots"]:
        supply += external + (opening if day == "2026-12-01" else 0)
        sku[code]["expiry"] += expired
    reserve = sum(p[-1] for p in arm["ledger"]["pairs"])
    require(sum(k["expiry"] for k in sku.values()) == arm["expiry"] and
            sum(k["unmet"] for k in sku.values()) == arm["unmet"], "SKU totals differ")
    service = [k["served"]/k["demand"] for k in sku.values() if k["demand"]]
    worst = arm["worst_service"]
    metrics = dict(unmet=arm["unmet"], recipient_unmet=recipient, expiry=arm["expiry"],
                   stockout_days=sum(k["stockout_days"] for k in sku.values()), reserve_unit_days=reserve,
                   expiry_fraction=arm["expiry"]/supply if supply else None,
                   normalized_service=float(np.mean(service)) if service else None,
                   worst_service=worst["numerator"]/worst["denominator"] if worst else None)
    return metrics, sku


def policy(row):
    arm = row["policy_arm"]
    if arm is None:
        return None
    evidence = row["evidence"]
    require(arm in ("baseline", "candidate") and bool(row["fallback_reason"]) == (arm == "baseline"),
            "ambiguous fallback")
    require(arm != "baseline" or evidence["candidate"] is None, "fallback has candidate")
    return evidence[arm]["object_sha256"]


def draws(n):
    indices = np.random.Generator(np.random.PCG64(801)).integers(n, size=(10000,n))
    return np.stack([np.bincount(i, minlength=n) for i in indices]).astype(float)


def interval(values):
    valid = values[np.isfinite(values)]
    return dict(ci95=np.percentile(valid, [2.5,97.5]).tolist() if valid.size else None,
                undefined_draws=int(values.size-valid.size))


def contrast(candidate, comparator, weights, higher=False):
    """Rows are independent seeds, columns are matched, equally weighted cases."""
    valid = np.isfinite(candidate) & np.isfinite(comparator)
    n = valid.sum(axis=1)
    # Partial coverage estimates condition on paired cases within each assessable seed.
    def means(x):
        return np.divide(np.where(valid,x,0).sum(axis=1), n, out=np.zeros(len(n)), where=n>0)
    a, b = means(candidate), means(comparator)
    delta = a-b
    sign = 1 if higher else -1
    diff = np.where(valid, candidate-comparator,np.nan)*sign
    counts = weights @ (n>0).astype(float)
    sampled = weights @ np.stack([delta,b],axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        absolute = sampled[:,0]/counts
        rel = sign*100*sampled[:,0]/sampled[:,1]
    ok = n>0
    return dict(candidate_mean=float(a[ok].mean()) if ok.any() else None,
                comparator_mean=float(b[ok].mean()) if ok.any() else None,
                comparator_sum=float(comparator[valid].sum()), paired=int(valid.sum()), scheduled=valid.size,
                wins=int((diff>0).sum()), ties=int((diff==0).sum()), losses=int((diff<0).sum()),
                unknown=int((~valid).sum()), seed_deltas=[float(d) if k else None for d,k in zip(delta,ok)],
                absolute_delta=dict(value=float(delta[ok].mean()) if ok.any() else None, **interval(absolute)),
                relative_improvement_pct=dict(value=float(sign*100*delta.sum()/b.sum()) if b.sum() else None,
                                              **interval(rel)))


def summarize(coverage, decisions, rows):
    profiles, resources, tables = {}, {}, {}
    for strategy in STRATEGIES:
        values = []
        counts = Counter()
        dispositions = Counter()
        scenario_counts = defaultdict(Counter)
        donor_events = []
        movement_units = defaultdict(Counter)
        skus = defaultdict(Counter)
        for seed in SEEDS:
            decision = decisions[seed,strategy]
            recipients = frozenset(map(tuple,decisions[seed,"none"]["eligible_recipients"]))
            dispositions[decision["required"]] += 1
            for case in KINDS:
                row = rows[seed,strategy,case]
                counts["scheduled"] += 1
                counts[row["status"]] += 1
                local = scenario_counts[case]
                local["scheduled"] += 1
                local[row["status"]] += 1
                for a in decision["allocations"]:
                    movement_units[a["sku"]+"/"+a["batch"]]["proposed"] += a["units"]
                obj = policy(row)
                if obj is None:
                    local["unknown"] += 1
                    counts["unknown"] += 1
                    values.append({})
                    continue
                metrics, by_sku = arm_summary(obj, recipients)
                for code, fields in by_sku.items():
                    skus[code].update(fields)
                moves = row["policy_movements"]
                fallback = row["policy_arm"] == "baseline"
                harm = [] if fallback else row["donor_harm"]
                require(harm is not None, "missing donor accounting")
                daily = {k:sum(d[k] for d in harm) for k in ("incremental_unmet","incremental_shortfall")}
                affected = sum(bool(d["incremental_unmet"] or d["incremental_shortfall"]) for d in harm)
                baseline = arm_summary(row["evidence"]["baseline"]["object_sha256"], recipients)[0]
                benefit = baseline["recipient_unmet"]-metrics["recipient_unmet"]
                outcome = ("benefit_with_harm" if affected else "benefit_without_harm") if benefit>0 else (
                    "worsening" if benefit<0 else "no_benefit_tie")
                local[outcome] += 1
                local["policy_fallback"] += fallback
                local["dispatches"] += bool(moves["dispatched_units"])
                local["donor_harm"] += bool(affected)
                if affected:
                    event = dict(seed=seed, scenario=case, affected_pair_days=affected)
                    for field in daily:
                        positive = [d for d in harm if d[field]]
                        event[field] = dict(total=daily[field], peak=max((d[field] for d in positive),default=0),
                                            first=min((d["day"] for d in positive),default=None))
                    donor_events.append(event)
                if not fallback:
                    for a in decision["allocations"]:
                        movement_units[a["sku"]+"/"+a["batch"]]["executed"] += a["units"]
                counts[outcome] += 1
                counts["donor_harm"] += bool(affected)
                if moves["dispatched_units"]:
                    counts["dispatches"] += 1
                    counts["dispatch_"+outcome] += 1
                counts["policy_fallback"] += fallback
                counts["candidate_unavailable"] += row["evidence"]["candidate"] is None
                blocked = row["evidence"]["blocked"]
                for line in blocked:
                    a = line["allocation"]
                    movement_units[a["sku"]+"/"+a["batch"]]["blocked"] += a["units"]
                values.append(dict(**metrics, **daily, affected_donor_pair_days=affected, **moves,
                                   proposed_units=decision["proposed"]["dispatched_units"],
                                   blocked_line_units=sum(line["allocation"]["units"] for line in blocked)))
        profiles[strategy] = dict(scheduled_cases=800, decisions=100, counts=counts, required=dispositions,
                                  sku_sums=skus, movement_units=movement_units, donor_events=donor_events,
                                  by_case=scenario_counts, required_rejection_rate=dispositions["rejected"]/100,
                                  fallback_rate=counts["policy_fallback"]/800,
                                  outcomes={k:dict(all_cases=counts[k]/800,
                                                   dispatched=counts["dispatch_"+k]/counts["dispatches"]
                                                   if counts["dispatches"] else None)
                                            for k in ("benefit_with_harm","benefit_without_harm","worsening","no_benefit_tie")})
        ds = [decisions[s,strategy] for s in SEEDS]
        resources[strategy] = {}
        for field, sample in dict(planning_seconds=[d["planning_seconds"] for d in ds],
                                  plan_process_s=[d["plan_process_s"] for d in ds],
                                  replay_batch_process_s=[d["replay_batch_process_s"] for d in ds],
                                  peak_rss_mib=[d["metrics"]["peak_rss_mib"] for d in ds],
                                  replay_s=[rows[s,strategy,c]["replay_s"] for s,c in product(SEEDS,KINDS)]).items():
            observed = [x for x in sample if x is not None]
            resources[strategy][field] = dict(n=len(observed), median=float(np.median(observed)) if observed else None,
                                              p95=float(np.percentile(observed,95)) if observed else None,
                                              maximum=max(observed, default=None))
            if len(observed) != len(sample):
                resources[strategy][field]["unavailable"] = len(sample)-len(observed)
        for field in sorted(set().union(*(d["metrics"] for d in ds)) - {"peak_rss_mib"}):
            sample = [d["metrics"][field] for d in ds if field in d["metrics"]]
            resources[strategy][field] = dict(n=len(sample), median=float(np.median(sample)),
                                              p95=float(np.percentile(sample,95)))
        tables[strategy] = values
    weights = draws(len(SEEDS))
    metrics = sorted(set().union(*(v.keys() for v in tables["none"])))
    comparisons = {}
    for strategy in STRATEGIES:
        if strategy == "full":
            continue
        contrasts = {}
        for metric in metrics:
            def matrix(key):
                return np.array([r.get(metric) for r in tables[key]], dtype=float).reshape(len(SEEDS),len(KINDS))
            a,b = matrix("full"),matrix(strategy)
            for i,group in enumerate(("overall",*KINDS)):
                subset = slice(None) if not i else slice(i-1,i)
                contrasts.setdefault(group,{})[metric] = contrast(a[:,subset],b[:,subset],weights,metric in HIGHER)
        comparisons[strategy] = contrasts
    targets = {}
    for metric,threshold in TARGETS.items():
        comparison = comparisons["none"]["overall"][metric]
        r = comparison["relative_improvement_pct"]
        status = "inconclusive" if comparison["unknown"] or r["value"] is None else (
                 "met" if r["value"] >= threshold else "not met")
        targets[metric] = dict(status=status, threshold_pct=threshold, **r,
                               lower_bound_reaches_target=r["ci95"][0]>=threshold if r["ci95"] else None)
    demos = {}
    for fixture,samples in coverage["observations"].items():
        times = [s["planning_s"] for s in samples]
        median = float(np.median(times))
        demos[fixture] = dict(samples=times, median=median, range=[min(times),max(times)],
                              status="inconclusive" if len(times)!=5 or not all(s["complete"] for s in samples)
                              else "met" if median<3 else "not met")
    return dict(profiles=profiles, comparisons_full_minus_comparator=comparisons, targets=targets,
                local_demo_seconds=demos, held_out_resources=resources, execution_coverage=coverage)


def forecast_scores():
    totals = defaultdict(Counter)
    coverage = Counter()
    for seed in SEEDS:
        forecasts = read(INPUT/"execution"/"seeds"/str(seed)/"forecasts.json")["predictions"]
        targets = json.loads((INPUT/str(seed)/"realization.json").read_bytes())["demand"]
        weeks = {(r["facility"],r["sku"]):r["units"] for r in targets}
        require(len(weeks)==len(forecasts)==240, "forecast population")
        for f in forecasts:
            week = weeks.pop((f["facility"],f["sku"]))
            rolling = f["rolling"]
            coverage["origins"] += 1
            for k in ("missing_days","censored_days","observed_days"):
                coverage[k] += rolling[k]
            # Preserve the unrounded empirical mean from its integer sufficient statistics.
            mean = rolling["observed_units"]/rolling["observed_days"] if rolling["status"]=="forecast" else None
            for method,value in (("rolling",mean),("persistence",f["persistence"])):
                coverage[method+"_abstentions"] += value is None
                for i,target in enumerate(week,1):
                    acc = totals[f"{method}/{f['sku']}/day-{i}"]
                    acc["eligible"] += 1
                    if value is None:
                        continue
                    err = value-target
                    acc.update(dict(n=1, actual=target, error=err, absolute=abs(err), squared=err**2))
            coverage["common_target_days"] += len(week) if mean is not None and f["persistence"] is not None else 0
    for acc in totals.values():
        n = acc["n"]
        acc.update(dict(mae=acc["absolute"]/n if n else None, rmse=(acc["squared"]/n)**0.5 if n else None,
                        bias=acc["error"]/n if n else None, wape=acc["absolute"]/acc["actual"] if acc["actual"] else None))
    return dict(coverage=coverage, sku_horizon=totals)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True,type=Path)
    path = parser.parse_args().manifest
    coverage, decisions, rows = verified(path)
    result = summarize(coverage, decisions, rows)
    result["synthetic_daily_forecasts"] = forecast_scores()
    result["integrity_target"] = frozen_integrity(decisions, rows)
    result["execution_environment"] = read(INPUT/"execution"/"execution.json")["identity"]
    result["reproduction"] = dict(version="phase8-statistics-v1", execution_sha256=RUN, freeze_sha256=PIN,
                                  analysis_sha256=sha(Path(__file__).read_bytes()), numpy=np.__version__,
                                  python=platform.python_version(), bootstrap="10,000 paired whole-seed draws; PCG64 801; linear percentiles",
                                  seeds=list(SEEDS), cases=list(KINDS), case_weight="1/8", seed_weight="1/100",
                                  diagnostic_weight=0, primary_comparator="none", other_contrasts="descriptive",
                                  convention="absolute full minus comparator; lower preferred except normalized and worst service; movement differences describe utilization",
                                  historical_monthly="docs/FORECAST_EVALUATION.md (separate published track)",
                                  command="cd backend && .venv/bin/python -m scripts.analyze_phase8 --manifest ../artifacts/phase8/run.json")
    target = INPUT/"analysis"/"statistics-v2.json"
    data = encode(result)
    if target.exists():
        require(target.read_bytes()==data, "prior derived statistics differ")
    else:
        atomic(target,data)
    print(target,sha(data))


if __name__ == "__main__":
    main()
