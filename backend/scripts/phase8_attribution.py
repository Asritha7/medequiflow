"""CP 8.6 readback of frozen records. No planning or replay."""
from collections import Counter, defaultdict
from fractions import Fraction
from functools import lru_cache
import json

from medequiflow.validation import require
from scripts.run_phase8 import INPUT, KINDS, read, unblob

PASS = {"passed_modeled_checks", "no_transfer"}
SOLVERS = {"primary", "base_only", "full"}


@lru_cache(maxsize=128)
def ledger(digest):
    arm = json.loads(unblob(digest))
    daily = defaultdict(lambda: [0, 0])
    for facility, sku, _, demand, served, unmet, *_ in arm["ledger"]["pairs"]:
        require(demand-served == unmet, "daily service accounting")
        acc = daily[facility, sku]
        acc[0] += demand
        acc[1] += served
    weekly = {(w["facility"], w["sku"]): (w["demand"], w["served"]) for w in arm["weekly"]}
    require(len(weekly) == len(arm["weekly"]) == 240 and
            weekly == {k:tuple(v) for k,v in daily.items()}, "daily/weekly attribution mismatch")
    balances = arm["ledger"]["conservation"]
    conserved = bool(balances) and all(
        opening + external == expired + rejected + consumed + onsite + transit
        for _, _, opening, external, expired, rejected, consumed, onsite, transit in balances)
    return weekly, conserved


def integrity(decisions, rows, expected, controls, balance):
    """Count unique executed decisions contradicted by their assessments or stored ledgers."""
    accepted, violations, incomplete, failed_baselines = set(), set(), set(), set()
    for (seed, strategy, case), row in rows.items():
        key = seed, strategy
        d = decisions[key]
        evidence = row["evidence"] or {}
        candidate = evidence.get("candidate")
        baseline = evidence.get("baseline")
        arm = row["policy_arm"]
        if baseline and not balance(baseline["object_sha256"]):
            failed_baselines.add((seed,case))
        if case in KINDS and (not baseline or arm is None):
            incomplete.add((seed,strategy,case))
        if arm != "candidate" and not candidate:
            continue
        accepted.add(key)
        if not candidate or not baseline:
            incomplete.add((seed,strategy,case))
            continue
        expected_gate = "passed_modeled_checks" if d["allocations"] else "no_transfer"
        gates = [d["required"], row["required"]]
        if strategy in SOLVERS:
            gates.append(d["native_verdict"])
        if (arm != "candidate" or row["status"] not in {"evaluated","risk"} or row["fallback_reason"]
                or row["receipt_sha256"] != d["receipt_sha256"]
                or d["producer_status"] != row["producer_status"]
                or d["producer_status"] not in {"proposed","candidate_unvalidated","no_transfer"}
                or not balance(candidate["object_sha256"])
                or any(g not in {None, "abstained", expected_gate} for g in gates)):
            violations.add(key)
        if any(g is None or g == "abstained" for g in gates):
            incomplete.add((seed,strategy,case))
    invalid = {k for k,v in expected.items() if v=="rejected"}
    accepted_invalid = sum(controls.get(k) in PASS for k in invalid)
    valid_wrong = sum(controls.get(k)=="rejected" for k in expected.keys()-invalid)
    missing = bool(incomplete) or controls != expected
    failed = violations or failed_baselines or accepted_invalid or valid_wrong
    return dict(status="not met" if failed else "inconclusive" if missing else "met",
                accepted_invalid=accepted_invalid, invalid_submitted=len(invalid), controls=controls,
                valid_wrongly_rejected=valid_wrong, accepted_decisions=len(accepted),
                required_violations_among_accepted=len(violations), incomplete_records=len(incomplete),
                failed_baseline_balances=len(failed_baselines),
                violating_decisions=sorted(violations))


def frozen_integrity(decisions, rows):
    directory = INPUT/"execution"/"controls"
    expected = read(directory/"expected.json")
    actual = {name: read(directory/(name+".json"))["actual"] for name in expected}
    return integrity(decisions, rows, expected, actual, lambda digest: ledger(digest)[1])


def weekly_attribution(weekly, recipients):
    service = {pair:Fraction(served,demand) for pair,(demand,served) in weekly.items() if demand}
    minimum = min(service.values(), default=None)
    ties = sorted(pair for pair,value in service.items() if value==minimum)
    unmet = Counter()
    for pair in recipients:
        demand,served = weekly[pair]
        unmet[pair[1]] += demand-served
    unresolved = sum(served<demand for demand,served in weekly.values())
    return unresolved, ties, unmet


def supplemental_tables(decisions, rows, stats, table, out):
    counts, worst, benefits = [], [], []
    groups = defaultdict(Counter)
    for (seed,strategy,case), row in rows.items():
        if case not in KINDS:
            continue
        arm = row["policy_arm"]
        require(arm in ("baseline","candidate"), "approved primary policy missing")
        key = dict(seed=seed,strategy=strategy,scenario=case,policy_arm=arm)
        recipients = {tuple(p) for p in decisions[seed,"none"]["eligible_recipients"]}
        parts = {}
        for label,ref in (("baseline","baseline"),("policy",arm)):
            digest = row["evidence"][ref]["object_sha256"]
            weekly = ledger(digest)[0]
            unresolved,ties,unmet = weekly_attribution(weekly,recipients)
            counts.append(dict(**key,view=label,facility_skus=len(weekly),unresolved=unresolved,
                               positive_demand_pairs=sum(d>0 for d,_ in weekly.values()),worst_ties=len(ties)))
            for facility,sku in ties:
                demand,served = weekly[facility,sku]
                worst.append(dict(**key,view=label,facility=facility,sku=sku,served=served,demand=demand))
            parts[label] = unmet
        # Emit all twenty exact SKUs, including zero origin-eligible recipients.
        population = Counter(sku for _,sku in recipients)
        net = 0
        for sku in sorted({sku for _,sku in weekly}):
            b,p = parts["baseline"][sku],parts["policy"][sku]
            net += b-p
            benefits.append(dict(**key,sku=sku,screened_pairs=population[sku],baseline_unmet_tablets=b,
                                 policy_unmet_tablets=p,benefit_tablets=b-p))
        groups[strategy]["recipient_unmet"] += sum(parts["policy"].values())
        groups[strategy]["benefit_cases"] += net>0
    for strategy,totals in groups.items():
        field = "candidate_mean" if strategy=="full" else "comparator_mean"
        comp = "none" if strategy=="full" else strategy
        r = stats["comparisons_full_minus_comparator"][comp]["overall"]["recipient_unmet"]
        require(abs(totals["recipient_unmet"]-r[field]*r["paired"])<1e-7, "recipient denominator mismatch")
        c = stats["profiles"][strategy]["counts"]
        require(totals["benefit_cases"]==c.get("benefit_without_harm",0)+c.get("benefit_with_harm",0),
                "recipient benefit case mismatch")
    table(out/"unresolved_pairs.csv",counts)
    table(out/"worst_service_ties.csv",worst)
    table(out/"recipient_benefit_by_sku.csv",benefits)
