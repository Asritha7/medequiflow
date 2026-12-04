"""Verify CP 8.3 identities, raw accounting and artifact digests; emit row indexes without fitting statistics."""
from collections import Counter
from datetime import datetime, timedelta
import json
from pathlib import Path
from time import monotonic

from medequiflow import planning_fixtures as pf, verification as v
from medequiflow.synthetic import OUTPUT, apply_signature_opening
from medequiflow.validation import digest, load_dataset, require
from scripts.run_phase8 import (CASES, INPUT, KINDS, OUT, PIN, ROOT, STRATEGIES, atomic, case_path,
                               encode, plan_path, preflight, read, restore, save, seed_dir, sha, unblob)

CONTROLS = {"valid_split": "passed_modeled_checks", "empty": "no_transfer", "overdraw": "rejected",
            "wrong_sku_batch": "rejected", "expired_arrival": "rejected", "closed_route": "rejected",
            "stale_stock": "rejected", "donor_breach": "rejected"}


def controls():
    directory = OUT/"controls"
    spec = directory/"expected.json"
    if not spec.exists():
        save(spec, CONTROLS)
    require(read(spec) == CONTROLS, "control specification mismatch")
    for name, expected in CONTROLS.items():
        path = directory/(name+".json")
        if not path.exists():
            data = load_dataset(OUTPUT)
            apply_signature_opening(data)
            s = data.snapshot
            cases = pf.required_cases("signature")
            lines = []
            for src, qty, stock, normal, late in [("F03",40,500,1,1), ("F04",120,700,3,4)]:
                lines.append(dict(source=src, destination="F02", sku="S01", batch=src+"-S01-0", units=qty,
                                  dispatch=str(pf.D), arrivals=dict(base=str(pf.DATES[normal]), delayed=str(pf.DATES[late])),
                                  physical_upper_bound=stock, trip_cost_minor_units=100))
            if name == "empty":
                lines = []
            elif name == "overdraw":
                lines[0]["units"] = 501
            elif name == "wrong_sku_batch":
                lines[0]["batch"] = "F03-S02-0"
            elif name == "expired_arrival":
                next(b for b in s.batches if b.id == lines[0]["batch"]).expiry = pf.DATES[1]
            elif name == "closed_route":
                next(r for r in s.routes if (r.source,r.destination) == ("F03","F02")).available = False
            elif name == "stale_stock":
                s.inventory[0].as_of = pf.D-timedelta(days=s.max_age_days+1)
            elif name == "donor_breach":
                lines = [dict(lines[0], units=160)]
            data.snapshot_hash = digest(s)
            req = pf.request(data, pf.SIGNATURE_LOADS, ["S01"], cases, pf.demo(data,pf.SIGNATURE_LOADS,cases))
            start = monotonic()
            assessment = v.assess(pf.original(data, req), encode(lines))
            save(path, dict(control=name, expected=expected, actual=assessment.status, elapsed_s=monotonic()-start,
                            reasons=[v._reason(r) for r in assessment.reasons], snapshot_hash=data.snapshot_hash,
                            request_sha256=sha(req.model_dump_json().encode()), lines=lines))
        require(read(path)["actual"] == expected, f"development control mismatch: {name}")


def publish(path, raw):
    if path.exists():
        require(path.read_bytes() == raw, f"prior audit differs: {path}")
    else:
        atomic(path, raw)


def trips(lines):
    routes = {}
    for a in lines:
        route = a["source"], a["destination"]
        require(routes.setdefault(route, a["trip_cost_minor_units"]) == a["trip_cost_minor_units"], "route cost")
    return dict(line_count=len(lines), trips=len(routes), cost_minor_units=sum(routes.values()),
                dispatched_units=sum(a["units"] for a in lines))


def arm_movements(raw):
    arm = json.loads(raw)
    ledger = arm["ledger"]
    for _, _, opening, external, expired, rejected, consumed, onsite, transit in ledger["conservation"]:
        require(opening + external == expired + rejected + consumed + onsite + transit, "batch conservation")
    require(len(ledger["pairs"]) == 12*20*7 and len(arm["weekly"]) == 12*20, "arm coverage")
    moved = Counter()
    for src,dst,lot,_,_,sent,_,_ in ledger["transit"]:
        if sent:
            moved[src,dst,lot] += sent
    return moved


def audit():
    entries = preflight()
    completed = read(OUT/"completed.json")
    env = read(OUT/"execution.json")
    require(env["identity"]["runner_sha256"] == sha((ROOT/"backend/scripts/run_phase8.py").read_bytes()),
            "execution runner changed")
    controls()
    summary = {"seeds":len(entries), "primary":Counter(), "diagnostic":Counter(), "required":Counter(),
               "producer":Counter(), "solver":Counter(), "fallback":Counter(), "unavailable":Counter(),
               "incomplete_reasons":Counter(), "observations":{}, "development_controls":CONTROLS}
    indexes = {name:bytearray() for name in ("seeds","decisions","scenarios")}
    referenced = set()
    for f in entries:
        sealed = restore(f)
        require(read(seed_dir(f.seed)/"seal.json") == json.loads(encode(sealed.record())), "seal mismatch")
        forecast = read(seed_dir(f.seed)/"forecasts.json")
        require(forecast["origin_sha256"] == f.origin_sha256 and len(forecast["predictions"])==240, "forecast coverage")
        indexes["seeds"].extend(encode(sealed.record())+b"\n")
        moves = {}
        baselines = {}
        for d in sealed.decisions:
            key = d.strategy
            decision = d.record()
            expected = Counter({(a["source"],a["destination"],a["batch"]):a["units"] for a in decision["allocations"]})
            summary["required"][d.required] += 1
            summary["producer"][d.status] += 1
            if d.producer:
                p = json.loads(d.producer)
                require(p["allocations"] == decision["allocations"], "producer/receipt divergence")
                referenced.add(sha(d.producer))
                summary["solver"][p["solver_status"]] += 1
            metrics = read(plan_path(f.seed,key))["metrics"]
            plan_time = read(seed_dir(f.seed)/f"plan-time-{key}.json")
            replay_time = read(seed_dir(f.seed)/f"replay-time-{key}.json")
            indexes["decisions"].extend(encode(dict(seed=f.seed, **decision, metrics=metrics,
                proposed=trips(decision["allocations"]), plan_process_s=plan_time["whole_process_s"],
                replay_batch_process_s=replay_time["whole_process_s"]))+b"\n")
            directory = seed_dir(f.seed)/key
            require({p.stem for p in directory.glob("*.json")} == set(CASES), "case file grid mismatch")
            for case in CASES:
                row = read(case_path(f.seed,key,case))
                require((row["seed"],row["strategy"],row["scenario"],row["decision_set_sha256"],row["receipt_sha256"])
                        == (f.seed,key,case,sealed.digest,sha(d.receipt)), "case binding mismatch")
                panel = "primary" if case in KINDS else "diagnostic"
                require(row["panel"] == panel and row["required"] == d.required, "case metadata mismatch")
                summary[panel][row["status"]] += 1
                evidence = row["evidence"]
                policy = row["policy_arm"]
                if row["status"] == "incomplete":
                    summary["incomplete_reasons"][str(row["reason"])] += 1
                if policy is None:
                    summary["unavailable"][panel] += 1
                elif policy == "baseline":
                    require(row["fallback_reason"] and evidence["candidate"] is None, "unlabeled fallback")
                    summary["fallback"][panel] += 1
                if policy is not None:
                    require(policy in ("baseline","candidate") and evidence and evidence[policy], "missing policy arm")
                if evidence:
                    require(evidence["id"] == case and evidence["status"] == row["status"], "evidence identity")
                    for arm in ("baseline","candidate"):
                        if evidence[arm] is None:
                            continue
                        obj = evidence[arm]["object_sha256"]
                        referenced.add(obj)
                        if obj not in moves:
                            moves[obj] = arm_movements(unblob(obj))
                        if arm == "baseline":
                            require(not moves[obj] and baselines.setdefault(case,obj)==obj, "unmatched counterfactual")
                        else:
                            require(moves[obj]==expected, "replay changed physical allocation")
                row["policy_movements"] = None if policy is None else trips(decision["allocations"] if policy=="candidate" else [])
                indexes["scenarios"].extend(encode(row)+b"\n")
    for fixture in ("signature","development"):
        samples = [read(OUT/"demos"/f"{fixture}-{i}.json")["observation"] for i in range(1,6)]
        summary["observations"][fixture] = [dict(planning_s=r["total_s"],peak_rss_mib=r["rss_mib"],status=r["status"],
                                                complete=r["complete"]) for r in samples]
    require(sum(summary["primary"].values())==5600 and sum(summary["diagnostic"].values())==1400
            and sum(summary["producer"].values())==700, "incomplete grid")
    require({p.stem for p in (OUT/"objects").glob("*/*.gz")}==referenced, "unreferenced/missing object")
    summary["execution_wall_s"] = (datetime.fromisoformat(completed["finished"])-datetime.fromisoformat(env["started"])).total_seconds()
    for name, data in indexes.items():
        publish(OUT/(name+".jsonl"),data)
    publish(OUT/"coverage.json",encode(summary))
    files = {str(p.relative_to(INPUT)):sha(p.read_bytes()) for p in sorted(OUT.rglob("*"))
             if p.is_file() and p.name != "execution.lock"}
    manifest = dict(version="phase8-run-v1",freeze_sha256=PIN,audit_sha256=sha(Path(__file__).read_bytes()),
                    coverage=summary,files=files)
    publish(INPUT/"run.json",encode(manifest))
    stored = (INPUT/"run.json").read_bytes()
    require(stored == encode(manifest), "run manifest readback mismatch")
    for name, fingerprint in json.loads(stored)["files"].items():
        require(sha((INPUT/name).read_bytes()) == fingerprint, f"final artifact readback mismatch: {name}")
    print("run.json SHA-256",sha(stored), "files",len(files))
    print(json.dumps(summary,indent=2))


if __name__ == "__main__":
    audit()
