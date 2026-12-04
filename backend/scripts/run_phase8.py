"""CP 8.3 local execution. Run from backend with .venv/bin/python -m scripts.run_phase8."""
from collections import defaultdict
from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import gzip
import json
import os
from pathlib import Path
import platform
import resource
import subprocess
import sys
import tempfile
from time import monotonic
from importlib.metadata import version

from medequiflow import evaluation as ev, optimization as opt, verification as v
from medequiflow.evaluation_fixtures import ROOT, STRATEGIES, SEEDS, KINDS, encode, load_freeze, sha
from medequiflow.forecasting import forecast
from medequiflow.models import Dataset
from medequiflow.validation import digest, require, validate

PIN = "4accd8fc7a3673ef33d2268231297fdaa828d6d9493dda146ea57584e7be2b41"
INPUT = ROOT / "artifacts/phase8"
OUT = INPUT / "execution"
CASES = (*KINDS, "combined", "stale")
MODULE = "scripts.run_phase8"


def utc():
    return datetime.now(timezone.utc).isoformat()


def rss():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (1024**2 if sys.platform == "darwin" else 1024)


def atomic(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        try:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
            os.link(f.name, path)  # Atomic, write-once publication on the same filesystem.
        finally:
            os.unlink(f.name)


def save(path, row):
    atomic(path, encode({"sha256": sha(encode(row)), "record": row}) + b"\n")


def read(path):
    wrapped = json.loads(path.read_bytes())
    require(sha(encode(wrapped["record"])) == wrapped["sha256"], f"record integrity: {path}")
    return wrapped["record"]


def blob(raw):
    key = sha(raw)
    path = OUT / "objects" / key[:2] / (key + ".gz")
    if not path.exists():
        atomic(path, gzip.compress(raw, compresslevel=1, mtime=0))
    return key


def unblob(key):
    path = OUT / "objects" / key[:2] / (key + ".gz")
    raw = gzip.decompress(path.read_bytes())
    require(sha(raw) == key, f"object integrity: {key}")
    return raw


def preflight():
    entries = load_freeze(INPUT, PIN)
    config = json.loads((INPUT/"freeze.json").read_bytes())["configuration"]
    require(platform.python_version() == config["python"] and
            all(version(k) == val for k, val in config["versions"].items()), "frozen environment mismatch")
    for name, fingerprint in config["sources"].items():
        path = ROOT / ("docs/EVALUATION_SPEC_CP8_1.md" if name == "docs/EVALUATION_SPEC.md" else name)
        require(sha(path.read_bytes()) == fingerprint, f"source mismatch: {name}")
    for f in entries:
        origin = json.loads(f.read(INPUT, "origin"))
        target = json.loads(f.read(INPUT, "realization"))
        require(origin["snapshot"]["seed"] == f.seed and origin["snapshot"]["split"] == f.split
                and not origin["snapshot"]["demand"] and not origin["scenarios"], "origin partition mismatch")
        require(tuple(s["id"] for s in target["scenarios"]) == KINDS and
                all(sha(encode(s)) == f.scenario_sha256[s["id"]] for s in target["scenarios"]), "overlay mismatch")
        origin["snapshot"]["demand"] = target["demand"]
        origin.update(scenarios=target["scenarios"], snapshot_hash=f.snapshot_sha256)
        ds = Dataset.model_validate_json(encode(origin))
        require(digest(ds.snapshot) == f.snapshot_sha256 and sha(ds.model_dump_json().encode()) == f.dataset_sha256,
                f"original dataset mismatch: {f.seed}")
    return entries


def order(seed):
    index = (seed - SEEDS.start) % len(STRATEGIES)
    return STRATEGIES[index:] + STRATEGIES[:index]


def seed_dir(seed):
    return OUT / "seeds" / str(seed)


def plan_path(seed, strategy):
    return seed_dir(seed) / ("decision-" + strategy + ".json")


def case_path(seed, strategy, case):
    return seed_dir(seed) / strategy / (case + ".json")


@contextmanager
def observe_sections():
    """Time just the specified Python calls. The frozen implementations execute unchanged."""
    totals, starts = defaultdict(float), {}
    monitor = sys.monitoring
    slot = monitor.PROFILER_ID
    monitor.use_tool_id(slot, "phase8-wall-time")
    codes = {fn.__code__: name for fn, name in [(opt.generate_candidates, "screen_s"),
                                                (v._bounded_assessment, "required_replay_s")]}
    def begin(code, offset):
        starts[code] = monotonic()
    def end(code, offset, retval):
        totals[codes[code]] += monotonic() - starts.pop(code)
    try:
        monitor.register_callback(slot, monitor.events.PY_START, begin)
        monitor.register_callback(slot, monitor.events.PY_RETURN, end)
        for code in codes:
            monitor.set_local_events(slot, code, monitor.events.PY_START | monitor.events.PY_RETURN)
        yield totals
    finally:
        for code in codes:
            monitor.set_local_events(slot, code, 0)
        monitor.free_tool_id(slot)


def plan_one(f, strategy):
    raw = f.read(INPUT, "origin")
    data = Dataset.model_validate_json(raw)
    validate(data, offline_origin=True)
    require((data.snapshot.seed, data.snapshot.split) == (f.seed, f.split), "planning identity")
    with observe_sections() as metrics:
        decision = ev._decide(data, strategy, f.origin_sha256)
    row = decision.record()
    if decision.producer is not None:
        require(blob(decision.producer) == row["producer_sha256"], "producer binding")
        p = json.loads(decision.producer)
        require(p["allocations"] == row["allocations"], "native producer receipt mismatch")
        metrics.update(build_s=p["construction_seconds"], solver_s=sum(s["seconds"] for s in p["stages"]))
    save(plan_path(f.seed, strategy), dict(seed=f.seed, decision=row, metrics=dict(metrics, peak_rss_mib=rss())))


def restore(f):
    decisions = []
    for key in order(f.seed):
        saved = read(plan_path(f.seed, key))
        r = saved["decision"]
        require(saved["seed"] == f.seed and r["strategy"] == key and r["origin_sha256"] == f.origin_sha256,
                "saved decision identity mismatch")
        d = ev.Decision(key, r["origin_sha256"], r["producer_status"], r["required"], tuple(r["reasons"]),
                        encode(r["allocations"]), unblob(r["producer_sha256"]) if r["producer_sha256"] else None,
                        r["native_verdict"], tuple(map(tuple, r["eligible_recipients"])), r["planning_seconds"])
        require(encode(d.record()) == encode(r), "saved decision reconstruction mismatch")
        decisions.append(d)
    ds = tuple(decisions)
    return ev.SealedSeed(f, ds, ev._seal(f, ds))


def forecast_record(f):
    data = Dataset.model_validate_json(f.read(INPUT, "origin"))
    groups = defaultdict(list)
    for row in data.snapshot.history:
        groups[row.facility, row.sku].append(row)
    predictions = []
    for (site, sku), history in sorted(groups.items()):
        prediction = forecast(history, data.snapshot.reference_date)
        observed = [r for r in history if r.state == "observed"]
        predictions.append(dict(facility=site, sku=sku, rolling=prediction.model_dump(mode="json"),
                                persistence=max(observed, key=lambda r:r.day).quantity if observed else None))
    return dict(seed=f.seed, origin_sha256=f.origin_sha256, predictions=predictions)


def replay_one(f, strategy):
    sealed = restore(f)
    require(read(seed_dir(f.seed)/"seal.json") == json.loads(encode(sealed.record())), "sealed set mismatch")
    for case in CASES:
        path = case_path(f.seed, strategy, case)
        if path.exists():
            prior = read(path)
            require(prior["decision_set_sha256"] == sealed.digest, "stale replay checkpoint")
            continue
        start = monotonic()
        row = ev.replay_case(sealed, INPUT, strategy, case)
        require(not (row["reason"] and ("integrity" in row["reason"] or "mismatch" in row["reason"])),
                f"replay integrity failure: {row['reason']}")
        row["replay_s"] = monotonic() - start
        row["process_peak_rss_mib"] = rss()
        row["panel"] = "primary" if case in KINDS else "diagnostic"
        evidence = row["evidence"]
        if evidence:
            for arm in ("baseline", "candidate"):
                if evidence[arm] is not None:
                    evidence[arm] = {"object_sha256": blob(encode(evidence[arm]))}
        save(path, row)


def command(*args):
    return [sys.executable, "-m", *args]


def host_info():
    def output(*args):
        return subprocess.check_output(args, text=True).strip()
    return dict(python=sys.version, os=platform.platform(), arch=platform.machine(),
                cpu=os.environ["EVAL_CPU_MODEL"], logical_cpus=os.cpu_count(),
                physical_memory_bytes=int(os.environ["EVAL_RAM_BYTES"]), rss="getrusage(RUSAGE_SELF), Darwin bytes / 2^20",
                git=output("git","rev-parse","HEAD"), 
                backend_lock=sha((ROOT/"backend/uv.lock").read_bytes()), frontend_lock=sha((ROOT/"frontend/package-lock.json").read_bytes()))


def child(args, timing, limit):
    start = monotonic()
    result = subprocess.run(args, capture_output=True, timeout=limit)
    seconds = monotonic()-start
    require(result.returncode == 0, result.stderr.decode()[-4000:])
    row = dict(argv=args, whole_process_s=seconds, finished=utc())
    if result.stdout.strip():
        row["observation"] = json.loads(result.stdout)
    save(timing, row)


def plan_checkpoint(seed, strategy):
    dest = plan_path(seed, strategy)
    timing = seed_dir(seed) / f"plan-time-{strategy}.json"
    args = command(MODULE, "plan", str(seed), strategy)
    if not dest.exists():
        require(not timing.exists(), "orphaned plan timing")
        child(args, timing, 90)
    saved = read(dest)
    require(saved["seed"] == seed and saved["decision"]["strategy"] == strategy,
            "checkpoint decision identity mismatch")
    if not timing.exists():
        # Child published the decision, but the parent never recorded wall time.
        save(timing, dict(argv=args, whole_process_s=None, finished=None,
                          reason="interrupted after decision publication"))
    read(timing)


def run():
    entries = preflight()
    OUT.mkdir(exist_ok=True)
    with (OUT/"execution.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        identity = dict(freeze_sha256=PIN, runner_sha256=sha(Path(__file__).read_bytes()), host=host_info(),
                        versions={k:version(k) for k in ("numpy","pydantic","ortools")})
        meta = OUT/"execution.json"
        if meta.exists():
            require(read(meta)["identity"] == identity, "resume environment or configuration mismatch")
        else:
            save(meta, dict(identity=identity, started=utc(), command=command(MODULE),
                            git_status=subprocess.check_output(["git","status","--porcelain"],text=True), hash_seed=os.getenv("PYTHONHASHSEED"),
                            ledger_columns={k:t._fields for k,t in [("pairs",v.PairDay),("lots",v.LotDay),
                                                                    ("transit",v.TransitDay),("conservation",v.Balance)]}))
        for fixture in ("signature","development"):
            for repeat in range(1,6):
                dest = OUT/"demos"/f"{fixture}-{repeat}.json"
                if not dest.exists():
                    child(command("scripts.benchmark_optimization",fixture,"full"), dest, 60)
                read(dest)
        for f in entries:
            folder = seed_dir(f.seed)
            for key in order(f.seed):
                plan_checkpoint(f.seed, key)
            forecast_file = folder/"forecasts.json"
            if not forecast_file.exists():
                save(forecast_file, forecast_record(f))
            sealed = restore(f)
            dest = folder/"seal.json"
            if not dest.exists():
                save(dest, sealed.record())
            require(read(dest) == json.loads(encode(sealed.record())), "prior seal mismatch")
            for key in order(f.seed):
                timing = folder/f"replay-time-{key}.json"
                if not timing.exists():
                    child(command(MODULE,"replay",str(f.seed),key), timing, 180)
                for case in CASES:
                    require(case_path(f.seed,key,case).exists(), "missing replay")
            if (f.seed+1)%10 == 0:
                print("Completed through seed", f.seed, utc(), flush=True)
        if not (OUT/"completed.json").exists():
            save(OUT/"completed.json", dict(finished=utc(), seeds=len(entries)))


if __name__ == "__main__":
    if len(sys.argv) == 1:
        run()
    else:
        action, seed, strategy = sys.argv[1:]
        require(strategy in STRATEGIES and int(seed) in SEEDS, "unknown worker identity")
        fixture = load_freeze(INPUT, PIN)[int(seed)-SEEDS.start]
        if action == "plan":
            plan_one(fixture,strategy)
        elif action == "replay":
            replay_one(fixture,strategy)
        else:
            raise ValueError("unknown worker operation")
