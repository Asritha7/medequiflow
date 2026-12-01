"""Generate and independently replay the two local synthetic CP 5.5 reports."""
import argparse
from datetime import date, timedelta
import json
from pathlib import Path
from tempfile import NamedTemporaryFile
from time import monotonic

from medequiflow import optimization as opt, verification as v
from medequiflow.forecasting import ForecastPolicy
from medequiflow.synthetic import OUTPUT
from medequiflow.validation import load_dataset
from scripts.benchmark_optimization import signature


D = date(2026, 12, 1)
DATES = tuple(D + timedelta(days=i) for i in range(7))
BASE = opt.NetworkCase(id="base", demand_case="base")


def request(data, sites, skus, cases, demand):
    return v.ReplayRequest(snapshot_hash=data.snapshot_hash, origin=D, facilities=tuple(sites),
                           skus=tuple(skus), cases=cases, policy=ForecastPolicy(),
                           demand=demand, optimizer_version="lex-fefo-v1")


def original(data, req):
    return v.OriginalRequest(data.model_dump_json().encode(), req.model_dump_json().encode())


def demo(data, vectors, cases):
    return v.Demonstration(source="authored_demo", version="demo-v1", snapshot_hash=data.snapshot_hash,
                           dates=DATES, assumptions="Synthetic dated arithmetic reference; no estimated loads.",
                           loads=tuple(v.AuthoredWeek(facility=site, sku="S01", case=c.id, units=list(vec))
                                       for c in cases for site, vec in vectors.items()))


def computed_plan(fixture):
    data = load_dataset(OUTPUT)
    if fixture == "signature":
        prepare = signature(data)
        vectors = {"F02": [40]*7, "F03": [43]*6+[42], "F04": [50]*7}
        cases = (BASE, opt.NetworkCase(id="delayed", demand_case="base", transit_delays=(
            opt.TransitDelay(source="F04", destination="F02", days=1),)))
        req = request(data, vectors, ["S01"], cases, demo(data, vectors, cases))
    else:
        cases = (BASE, opt.NetworkCase(id="stress"))
        req = request(data, [f.id for f in data.snapshot.facilities], [s.id for s in data.snapshot.skus],
                      cases, v.Operational(source="forecast"))
    frozen = original(data, req)
    if fixture == "signature":
        start = monotonic()
        plan = opt._primary_plan(data.snapshot, prepare(start+5), start, start+5, primary_only=False)
    else:
        plan = opt.optimize(data)
    return frozen, plan


def challenge_manifest(cases):
    return json.dumps(dict(version="exploration-v1", cases=cases), sort_keys=True).encode()


def representative_challenges(fixture):
    signature = fixture == "signature"
    recipient = "F02" if signature else "F01"
    src = "F04" if signature else "F03"
    lot = "F04-S01-0" if signature else "F03-S01-1"
    edge = dict(source=src, destination=recipient)
    surge = dict(extra_demand=[dict(facility=recipient, sku="S01", units=[10]*7)])
    transit = dict(transport_delays=[dict(**edge, days=2)])
    receipt = {} if signature else dict(receipt_delays=[dict(receipt_id="R01", days=4)])
    return [
        dict(id="surge", **surge) if signature else dict(id="receipt", **receipt),
        dict(id="transport", **transit),
        dict(id="combined", **surge, **receipt, **transit),
        dict(id="closed", closures=[edge]),
        dict(id="expiry", expiry=[dict(batch=lot, expiry=str(DATES[1]))]),
        dict(id="stale", inventory_dates=[dict(facility=src, batch=lot, as_of=str(D-timedelta(days=2)))]),
    ]



def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixture", choices=("signature", "development"))
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    frozen, plan = computed_plan(args.fixture)
    raw_plan = plan.model_dump_json().encode()
    retained_lines = json.dumps([a.model_dump(mode="json") for a in plan.allocations]).encode()
    suite = challenge_manifest(representative_challenges(args.fixture))
    report = v.build_evidence(frozen, raw_plan, suite)
    v.verify_evidence(report.json_bytes, frozen, raw_plan, retained_lines, suite)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=args.output.parent, delete=False) as tmp:
        temporary = Path(tmp.name)
        try:
            tmp.write(report.json_bytes)
            tmp.flush()
            temporary.replace(args.output)
        finally:
            temporary.unlink(missing_ok=True)
    print(report.summary)
    print(f"SHA-256 {report.content_digest}")


if __name__ == "__main__":
    main()
