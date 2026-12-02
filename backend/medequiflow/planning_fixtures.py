"""Versioned synthetic planning inputs shared by the API and local evidence drivers."""
import json
from datetime import date, timedelta
from . import optimization as opt, verification as v
from .forecasting import ForecastPolicy, forecast

SIGNATURE_LOADS = {"F02": (40,)*7, "F03": (43,)*6 + (42,), "F04": (50,)*7}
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


def required_cases(profile):
    if profile == "signature":
        return BASE.model_copy(deep=True), opt.NetworkCase(id="delayed", demand_case="base", transit_delays=(
            opt.TransitDelay(source="F04", destination="F02", days=1),))
    if profile == "development":
        return BASE.model_copy(deep=True), opt.NetworkCase(id="stress")
    raise ValueError("unknown planning profile")


def signature_screen(data):
    s = data.snapshot
    policy = ForecastPolicy()
    vectors = SIGNATURE_LOADS
    predictions = {}
    for site, vector in vectors.items():
        history = (r for r in s.history if (r.facility, r.sku) == (site, "S01"))
        # Projection uses the existing dated record shape. Both vectors here are
        # authored loads, independent of the history-derived estimate or targets.
        template = forecast(history, s.reference_date, policy)
        predictions[site, "S01"] = template.model_copy(update={"base_units": vector, "assumed_stress_units": vector})
    return lambda deadline: opt._screen_predictions(data, sorted(vectors), predictions, required_cases("signature"),
                                                   policy, opt.ScreeningLimits(), deadline)


def compute(data, profile, *, deadline=None):
    """Freeze the original before running the planner on its own working copy."""
    cases = required_cases(profile)
    if profile == "signature":
        req = request(data, SIGNATURE_LOADS, ["S01"], cases, demo(data, SIGNATURE_LOADS, cases))
    else:
        req = request(data, [f.id for f in data.snapshot.facilities], [s.id for s in data.snapshot.skus],
                      cases, v.Operational(source="forecast"))
    frozen = original(data, req)
    if profile == "signature":
        def prepare(snapshot_data, limit):
            return signature_screen(snapshot_data)(limit)
        plan = opt._solve_with_screen(data, prepare, req.policy, cases[1:], False, deadline)
    else:
        plan = opt.optimize(data, facilities=req.facilities, skus=req.skus, stresses=cases[1:],
                            policy=req.policy, limits=req.limits, outer_deadline=deadline)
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
