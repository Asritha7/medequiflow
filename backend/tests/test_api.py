"""Exercise the ASGI boundary with stdlib messages, including streamed bodies."""
import asyncio
import json
from hashlib import sha256
from pathlib import Path

import pytest

from medequiflow import api, api_service as service

SELECT = "profile=signature&revision=" + service.REVISION
DEV = SELECT.replace("signature", "development")


async def memory_delivery(send, message):
    # The in-process test sink consumes the whole message before returning.
    await send(message)


def get(path, query="", chunks=(b"",), headers=(), method="GET", raw=False):
    async def exchange():
        incoming = iter(chunks)
        messages = []
        async def receive():
            if not incoming.__length_hint__():
                await asyncio.Future()  # Connected peer, waiting for the response.
            chunk = next(incoming)
            return {"type": "http.request", "body": chunk, "more_body": incoming.__length_hint__() > 0}

        async def send(message):
            messages.append(message)

        await api.app({"state": {"deliver_response": memory_delivery}, "type": "http", "asgi": {"version": "3.0"}, "method": method,
                       "http_version": "1.1", "scheme": "http", "path": path,
                       "query_string": query.encode(), "headers": list(headers),
                       "server": ("test", 80), "client": ("test", 1), "root_path": ""},
                      receive, send)
        body = b"".join(m["body"] for m in messages[1:])
        if raw:
            return messages[0]["status"], dict(messages[0]["headers"]), body
        return messages[0]["status"], json.loads(body)
    return asyncio.run(exchange())


def success(path, query=""):
    status, body = get(path, query)
    assert status == 200, body
    return body


def test_discovery_and_wire_models():
    paths = success("/openapi.json")["paths"]
    models = (api.Health, api.Catalogue, api.Facilities, api.Medicines, api.Inventory, api.Benchmarks)
    for name, model in zip(("health", "scenarios", "facilities", "medicines", "inventory", "benchmarks"),
                           models, strict=True):
        operation = paths.pop("/api/" + name)
        assert set(operation) == {"get"}
        responses = operation["get"]["responses"]
        for code, expected in (("200", model), ("422", api.ErrorResponse)):
            assert responses[code]["content"]["application/json"]["schema"]["$ref"].endswith(
                "/" + expected.__name__)
    for name, model in (("forecast", service.ForecastResult), ("optimize", service.PlanResult),
                        ("validate", service.ValidationResult), ("simulate", service.SimulationResult)):
        operation = paths.pop("/api/" + name)["post"]
        assert operation["responses"]["200"]["content"]["application/json"]["schema"]["$ref"].endswith(
            "/" + model.__name__)
    types = paths.pop("/api/reports")["post"]["responses"]["200"]["content"]
    assert set(types) == {"application/json", "text/plain"}
    assert not paths
    info = success("/api/scenarios")["items"]
    assert [i["profile"] for i in info] == ["development", "signature"]
    assert [[c["id"] for c in i["required_cases"]] for i in info] == [["base", "stress"], ["base", "delayed"]]
    assert [i["demand_source"] for i in info] == ["forecast", "authored_demo"]
    assert all(i["revision"] == service.REVISION and len(i["exploratory_ids"]) == 6 for i in info)


@pytest.mark.parametrize("selector,sites,skus", [(SELECT, 3, 1), (DEV, 12, 20)])
def test_scoped_catalogues(selector, sites, skus):
    for name, count in (("facilities", sites), ("medicines", skus)):
        body = success("/api/" + name, selector)
        ids = [r["id"] for r in body["items"]]
        assert len(ids) == count and ids == sorted(ids)
        ctx = body["context"]
        assert ctx["synthetic"] is True and ctx["seed"] == 1000 and ctx["origin"] == "2026-12-01"
        assert ctx["snapshot_hash"] == service.SNAPSHOTS[ctx["profile"]]


def test_inventory_pages_and_isolation():
    path = "/api/inventory"
    dev = success(path, DEV + "&facility=F03&sku=S01")
    first = success(path, SELECT + "&limit=3")
    second = success(path, SELECT + "&limit=3&offset=3")
    assert first["total"] == 6 and first["next_offset"] == 3 and second["next_offset"] is None
    rows = first["items"] + second["items"]
    assert [r["quantity"] for r in rows] == [120, 0, 500, 0, 700, 0]
    keys = [(r["facility"], r["sku"], r["batch"]) for r in rows]
    assert keys == sorted(keys)
    assert set(rows[0]) == {"facility", "sku", "batch", "quantity", "as_of", "expiry", "status"}
    assert success(path, SELECT + "&offset=480")["items"] == []
    assert success(path, DEV)["total"] == 480
    assert success(path, DEV + "&facility=F03&sku=S01") == dev and dev["total"] == 2
    assert sha256(service.OUTPUT.read_bytes()).hexdigest() == service.FILE_HASH


@pytest.mark.parametrize("path,query,status,field", [
    ("health", "x=1", 422, None), ("scenarios", "profile=signature", 422, None),
    ("inventory", SELECT + "&offset=2.0", 422, "offset"),
    ("inventory", SELECT + "&offset=481", 422, "offset"),
    ("inventory", SELECT + "&limit=0", 422, "limit"), ("inventory", SELECT + "&limit=201", 422, "limit"),
    ("inventory", SELECT + "&limit=%2B1", 422, "limit"),
    ("inventory", SELECT + "&facility=F01", 422, "facility"),
    ("inventory", SELECT + "&sku=ZZ", 404, "sku"),
    ("facilities", SELECT + "&%70rofile=development", 400, None),
    ("facilities", SELECT + "&private=x", 422, None),
    ("medicines", "revision=v1", 422, "profile"),
    ("benchmarks", SELECT.replace("signature", "held_out"), 404, "profile"),
    ("facilities", SELECT.replace(service.REVISION, "obsolete"), 409, "revision"),
    ("inventory", "profile=%ZZ", 400, None), ("inventory", "profile=%ff", 400, None),
    ("inventory", "x" * 1025, 413, None), ("unknown", "", 404, None),
])
def test_rejections(path, query, status, field):
    actual, body = get("/api/" + path, query)
    assert actual == status
    detail = api.ErrorResponse.model_validate(body).error
    assert detail.field == field and not detail.retryable


def test_get_body_and_method():
    for kwargs in ({"chunks": (b"", b"x")}, {"headers": ((b"content-length", b"999999"),)}):
        status, body = get("/api/health", **kwargs)
        assert status == 413 and body["error"]["code"] == "input_limit"
    status, body = get("/api/health", method="POST")
    assert status == 405 and body["error"]["code"] == "method_not_allowed"


@pytest.mark.parametrize("missing", [True, False])
def test_fixture_fails_closed_and_liveness_is_independent(tmp_path, monkeypatch, missing):
    path = tmp_path / "private-name.json"
    if not missing:
        path.write_bytes(b'{"snapshot":{}}')
    monkeypatch.setattr(service, "OUTPUT", path)
    assert success("/api/health") == {"status": "ok", "api_version": "v1", "synthetic": True}
    for name in ("scenarios", "facilities", "benchmarks"):
        status, body = get("/api/" + name, "" if name == "scenarios" else SELECT)
        assert status == 500 and body["error"]["code"] == "fixture_integrity"
        assert str(path) not in str(body)


def test_benchmarks_match_published_table():
    doc = Path(__file__).resolve().parents[2] / "docs/OPTIMIZATION_BENCHMARK.md"
    table = doc.read_text().split("## Matched outcomes")[1].split("**Daily donor check.**")[0]
    published = [line.strip("|").split("|")[1:] for line in table.splitlines()
                 if line.startswith("| ")][1:]
    for selector, offset in ((SELECT, 0), (DEV, 5)):
        result = success("/api/benchmarks", selector)
        assert result["status"] == "preliminary" and result["held_out_status"] == "unavailable"
        assert result["source"] == "docs/OPTIMIZATION_BENCHMARK.md"
        assert len(result["rows"]) == 10
        if selector == SELECT:
            assert "18 and 60" in " ".join(result["limitations"])
        for i, strategy in enumerate(("none", "nearest", "largest", "primary", "full")):
            rows = [r for r in result["rows"] if r["strategy"] == strategy]
            assert [r["case"] for r in rows] == ["base", "delayed" if selector == SELECT else "stress"]
            columns = [" / ".join(str(r[key]) for r in rows)
                       for key in ("unmet_units", "worst_service", "expiry_units")]
            for row in rows:
                actual = columns + [str(row["trip_cost_minor_units"]), f"{row['dispatch_units']} / {row['lines']}"]
                assert actual == [cell.strip() for cell in published[offset + i]]
                assert row["unmet_by_sku"] == (
                    [{"sku": "S01", "units": row["unmet_units"]}] if selector == SELECT else None)


def test_rehashed_invalid_reference_still_fails_domain_validation(tmp_path, monkeypatch):
    data = service.Dataset.model_validate_json(service.OUTPUT.read_bytes())
    data.snapshot.inventory[0].batch = "absent"
    from medequiflow.validation import digest
    data.snapshot_hash = digest(data.snapshot)
    raw = data.model_dump_json().encode()
    path = tmp_path / "invalid-reference.json"
    path.write_bytes(raw)
    monkeypatch.setattr(service, "OUTPUT", path)
    monkeypatch.setattr(service, "FILE_HASH", sha256(raw).hexdigest())
    status, body = get("/api/inventory", DEV)
    assert status == 500 and body["error"]["code"] == "fixture_integrity"


JSON_HEADERS = ((b"content-type", b"application/json"),)


def post(operation, profile="development", **fields):
    payload = dict(profile=profile, revision=service.REVISION, **fields)
    return get("/api/" + operation, method="POST", chunks=(json.dumps(payload).encode(),), headers=JSON_HEADERS)


@pytest.mark.parametrize("profile,quantities,locks", [("development", [33, 24], 10), ("signature", [40, 120], 8)])
def test_plan_matches_domain_and_regenerates_across_processes(profile, quantities, locks):
    from scripts.verification_evidence import computed_plan
    status, wire = post("optimize", profile)
    assert status == 200 and wire["status"] == "candidate_unvalidated"
    original, domain = computed_plan(profile)
    assert [line["units"] for line in wire["allocations"]] == quantities
    assert wire["allocations"] == [line.model_dump(mode="json") for line in domain.allocations]
    assert wire["baseline"] == domain.baseline_objectives.model_dump(mode="json")
    assert wire["returned"] == domain.returned_objectives.model_dump(mode="json")
    solver = wire["solver"]
    assert solver["solver_status"] == "OPTIMAL" and solver["workers"] == 1 and solver["budget_seconds"] == 5
    assert len(solver["stages"]) == locks and all(s["locked"] for s in solver["stages"])
    ref = service.PlanRef.model_validate(wire["plan_ref"])
    decision = service.regenerate(ref, api.monotonic() + 20)
    assert decision.original == original and json.loads(decision.receipt) == wire["allocations"]
    assert json.loads(decision.producer)["allocations"] == wire["allocations"]


def test_changed_decision_and_manifest_cannot_continue(monkeypatch):
    select = service.PlanSelect(profile="signature", revision=service.REVISION)
    ref = service.plan_decision(select, api.monotonic() + 20).view.plan_ref
    compute = service.recipes.compute
    def altered(*args, **kwargs):
        original, plan = compute(*args, **kwargs)
        if alter_manifest:
            original = service.verification.OriginalRequest(original.dataset, original.manifest + b" ")
        else:
            plan.allocations[0].units += 1
        return original, plan
    monkeypatch.setattr(service.recipes, "compute", altered)
    for alter_manifest in (False, True):
        with pytest.raises(service.ApiError) as exc:
            service.regenerate(ref, api.monotonic() + 20)
        assert exc.value.status == 409


def test_interrupted_solver_and_regeneration(monkeypatch):
    select = service.PlanSelect(profile="signature", revision=service.REVISION)
    ref = service.plan_decision(select, api.monotonic() + 20).view.plan_ref
    cp = service.opt.cp_model
    monkeypatch.setattr(cp.CpSolver, "solve", lambda self, model: cp.UNKNOWN)
    wire = service.worker("optimize", select.model_dump_json(), api.monotonic() + 20)
    assert wire.startswith(b"200")
    body = json.loads(wire[3:])
    assert body["status"] == "no_transfer" and body["allocations"] == []
    assert body["solver"]["solver_status"] == "UNKNOWN" and body["solver"]["incomplete_stages"]
    assert body["solver"]["best_bound"] is None and body["plan_ref"] is None
    assert body["continuation_reason"] and body["baseline"] == body["returned"]
    with pytest.raises(service.ApiError) as exc:
        service.regenerate(ref, api.monotonic() + 20)
    assert exc.value.status == 409


@pytest.mark.parametrize("site,destination", [("F03", "F01"), ("F01", None)])
def test_forecast_projections_and_envelope_match_domain(site, destination):
    fields = {"destination": destination} if destination else {}
    status, body = post("forecast", facility=site, sku="S01", **fields)
    assert status == 200
    s = service.read_fixture("development", service.REVISION).data.snapshot
    estimate = service.forecast((r for r in s.history if (r.facility, r.sku) == (site, "S01")), s.reference_date)
    assert body["estimate"] == estimate.model_dump(mode="json")
    assert body["projections"] == [service.project(s, estimate, demand_case=c).model_dump(mode="json")
                                   for c in ("base", "assumed_stress")]
    if destination:
        assert body["envelope"] == service.envelope(s, estimate, destination).model_dump(mode="json")
        assert body["envelope"]["maximum_units"] == 61
    else:
        assert [p["total_unmet"] for p in body["projections"]] == [19, 33]
        assert body["envelope"] is None


def test_insufficient_history_projection_abstains(monkeypatch):
    from medequiflow.validation import digest, validate
    fixture = service.read_fixture("development", service.REVISION)
    for row in fixture.data.snapshot.history:
        if (row.facility, row.sku) == ("F03", "S01"):
            row.state, row.quantity = "missing", None
    fixture.context.snapshot_hash = fixture.data.snapshot_hash = digest(fixture.data.snapshot)
    validate(fixture.data)
    monkeypatch.setattr(service, "read_fixture", lambda *_: fixture)
    query = service.ForecastSelect(profile="development", revision=service.REVISION, facility="F03",
                                   sku="S01", destination="F01")
    wire = service.worker("forecast", query.model_dump_json(), api.monotonic() + 20)
    assert wire.startswith(b"200")
    body = json.loads(wire[3:])
    assert body["estimate"]["status"] == "insufficient_evidence" and body["estimate"]["observed_days"] == 0
    assert body["estimate"]["reason"] and body["projections"] == [] and body["envelope"] is None


@pytest.mark.parametrize("operation,profile,fields,status", [
    ("forecast", "signature", dict(facility="F03", sku="S01"), 422),
    ("forecast", "development", dict(facility="F03", sku="S01", destination="F03"), 422),
    ("forecast", "development", dict(facility="F03", sku="unknown"), 404),
    ("forecast", "development", dict(facility="F03", sku=1), 422),
    ("optimize", "development", dict(decision_digest="0"*64), 422),
    ("optimize", "held_out", {}, 404),
    ("optimize", "development", dict(_offline_origin=True, seed=9000), 422),
    ("forecast", "held_out", dict(facility="F03", sku="S01"), 404),
])
def test_heavy_selector_errors(operation, profile, fields, status):
    actual, body = post(operation, profile, **fields)
    assert actual == status and api.ErrorResponse.model_validate(body)


@pytest.mark.parametrize("chunks,query,headers,status", [
    ((b'{"profile":"signature","profile":"development"}',), "", JSON_HEADERS, 400),
    ((b'{"x":NaN}',), "", JSON_HEADERS, 400), ((b'\xff',), "", JSON_HEADERS, 400),
    ((b" "*3000, b" "*1097), "", JSON_HEADERS, 413),
    ((b"{}",), "", JSON_HEADERS + ((b"content-length", b"4097"),), 413),
    ((b"{}",), "x"*1025, JSON_HEADERS, 413), ((b"{}",), "x=1", JSON_HEADERS, 422),
    ((b"{}",), "", JSON_HEADERS + ((b"content-encoding", b"gzip"),), 415),
    ((b"{}",), "", (), 415), ((b" "*4094 + b"{}",), "", JSON_HEADERS, 422),
])
def test_post_transport_caps(chunks, query, headers, status):
    actual, body = get("/api/optimize", query, chunks, headers, "POST")
    assert actual == status and api.ErrorResponse.model_validate(body)


def test_outer_timeout_and_output_limit_cleanup(monkeypatch):
    monkeypatch.setattr(api, "OUTER_SECONDS", .01)
    status, body = post("optimize", "signature")
    assert status == 504 and body["error"]["retryable"]
    monkeypatch.setattr(api, "OUTER_SECONDS", 20)
    monkeypatch.setattr(service, "RESPONSE_LIMIT", 100)
    status, body = post("optimize", "signature")
    assert status == 500 and body["error"]["code"] == "output_limit"


def test_repeated_signature_opening_is_private():
    private = service.read_fixture("signature", service.REVISION).data
    other = service.read_fixture("signature", service.REVISION).data
    service.apply_signature_opening(private, 121)
    assert private.snapshot_hash != other.snapshot_hash
    service.apply_signature_opening(private)
    service.apply_signature_opening(private)
    assert private == other
    assert other.snapshot_hash == service.SNAPSHOTS["signature"]
    assert service.read_fixture("development", service.REVISION).context.snapshot_hash == service.SNAPSHOTS["development"]


def test_concurrent_admission_holds_slots_until_delivery():
    async def exercise():
        release = asyncio.Event()
        async def application(scope, receive, send):
            await release.wait()
        gate = api.ReadAdmission(application)
        async def exchange(method, path):
            scope = dict(state={"deliver_response": memory_delivery}, type="http", method=method, path=path, query_string=b"", headers=JSON_HEADERS)
            messages = []
            async def send(message):
                messages.append(message)
            async def receive():
                return dict(type="http.request", body=b"{}" if method == "POST" else b"")
            await gate(scope, receive, send)
            return messages
        heavy = asyncio.create_task(exchange("POST", "/api/optimize"))
        await asyncio.sleep(0)
        assert (await exchange("POST", "/api/forecast"))[0]["status"] == 503
        reads = [asyncio.create_task(exchange("GET", "/api/health")) for _ in range(7)]
        await asyncio.sleep(0)
        rejected = await exchange("GET", "/api/health")
        assert rejected[0]["status"] == 503 and (b"retry-after", b"1") in rejected[0]["headers"]
        release.set()
        await asyncio.gather(heavy, *reads)
        assert gate.active == 0 and not gate.heavy
    asyncio.run(exercise())


@pytest.fixture(scope="module")
def completed_plans():
    plans = {}
    for profile in ("signature", "development"):
        status, plans[profile] = post("optimize", profile)
        assert status == 200 and plans[profile]["plan_ref"]
    return plans


def continuation(operation, ref, **fields):
    raw = json.dumps(dict(plan_ref=ref, **fields)).encode()
    return get("/api/" + operation, method="POST", chunks=(raw,), headers=JSON_HEADERS)


@pytest.mark.parametrize("profile,base_totals,challenges", [
    ("signature", {"base": 160, "delayed": 160}, {
        "surge": (230, 70), "transport": (160, 40), "combined": (230, 90),
        "closed": (160, None), "expiry": (460, None), "stale": (None, None)}),
    ("development", {"base": 22, "stress": 57}, {
        "receipt": (43, 21), "transport": (22, 0), "combined": (113, 77),
        "closed": (22, None), "expiry": (22, None), "stale": (None, None)}),
])
def test_required_and_fixed_challenges(completed_plans, profile, base_totals, challenges):
    plan = completed_plans[profile]
    ref = plan["plan_ref"]
    status, validated = continuation("validate", ref)
    assert status == 200 and validated["context"] == plan["context"]
    req = validated["required"]
    assert req["status"] == "passed_modeled_checks" and not req["reasons"]
    for arm, scores in (("baseline", "baseline"), ("candidate", "returned")):
        assert req[arm]["scores"] == plan[scores]
        for case, units in base_totals.items():
            pairs = [p for p in req[arm]["pairs"] if p["case"] == case]
            assert sum(p["unresolved"] for p in pairs) == (units if arm == "baseline" else 0)
    assert len(req["daily"]) == (42 if profile == "signature" else 3360)
    donors = [row for row in req["daily"] if row["donor_only"] is not None]
    assert len(donors) == 28
    assert all(r["donor_only"]["unmet"] == r["donor_only"]["reserve_shortfall"] ==
               r["incremental_unmet"] == r["incremental_reserve"] == 0 for r in donors)

    status, simulated = continuation("simulate", ref)
    assert status == 200 and simulated["required"] == req
    assert simulated["review_required"] and not simulated["incomplete"]
    for result in (validated, simulated):
        assert result["dispatch_authorized"] is False and result["human_review"] == "pending_simulated_review"
    cases = {r["id"]: r for r in simulated["exploratory"]}
    assert list(cases) == list(challenges)
    for name, expected in challenges.items():
        case = cases[name]
        assert (case["baseline_unmet_units"], case["candidate_unmet_units"]) == expected
    assert cases["combined"]["status"] == "risk" and cases["combined"]["daily"]
    for name, code in (("closed", "ROUTE_CLOSED"), ("expiry", "SHELF_LIFE")):
        case = cases[name]
        assert case["status"] == "blocked" and case["daily"] is None
        line, = case["blocked"]
        assert line["allocation"] in plan["allocations"] and line["reason"]["code"] == code
        assert line["reason"]["batch"] == line["allocation"]["batch"]
    assert cases["stale"]["status"] == "rejected" and cases["stale"]["daily"] is None
    assert cases["stale"]["reasons"][0]["code"] == "STALE_INVENTORY"
    status, one = continuation("simulate", ref, challenge_id="combined")
    assert status == 200 and one["required"] == req and one["exploratory"] == [cases["combined"]]
    assert sha256(service.OUTPUT.read_bytes()).hexdigest() == service.FILE_HASH


@pytest.mark.parametrize("operation,change,fields,expected", [
    ("validate", {"revision": "retired"}, {}, 409), ("simulate", {"profile": "development"}, {}, 409),
    ("validate", {"decision_digest": "0"*64}, {}, 409), ("simulate", {"allocations": []}, {}, 422),
    ("simulate", {}, {"challenge_id": "receipt"}, 422), ("simulate", {}, {"challenge_id": "unknown"}, 404),
    ("simulate", {}, {"challenge_id": None}, 422), ("validate", {}, {"challenge_id": "surge"}, 422),
    ("validate", {}, {"original": {}}, 422),
])
def test_continuation_contract(completed_plans, operation, change, fields, expected):
    ref = completed_plans["signature"]["plan_ref"] | change
    status, body = continuation(operation, ref, **fields)
    assert status == expected and set(body) == {"error"}


@pytest.mark.parametrize("component", ["receipt", "producer", "challenges", "original"])
def test_verification_rejects_substituted_regenerated_inputs(completed_plans, monkeypatch, component):
    from dataclasses import replace
    ref = service.PlanRef.model_validate(completed_plans["signature"]["plan_ref"])
    decision = service.regenerate(ref, api.monotonic() + 20)
    if component == "original":
        bad = replace(decision.original, manifest=decision.original.manifest + b" ")
    else:
        bad = getattr(decision, component) + b" "
    monkeypatch.setattr(service, "regenerate", lambda *_: replace(decision, **{component: bad}))
    for cls in (service.ValidationSelect, service.SimulationSelect):
        with pytest.raises(service.ApiError) as exc:
            service.verify_decision(cls(plan_ref=ref), api.monotonic() + 20)
        assert exc.value.status == 409
    with pytest.raises(service.ApiError) as exc:
        service.verified_report(service.ReportSelect(plan_ref=ref, format="json"), api.monotonic() + 20)
    assert exc.value.status == 409


def test_incomplete_regeneration_blocks_both_replays(completed_plans, monkeypatch):
    cp = service.opt.cp_model
    monkeypatch.setattr(cp.CpSolver, "solve", lambda self, model: cp.UNKNOWN)
    payload = json.dumps({"plan_ref": completed_plans["signature"]["plan_ref"]})
    for operation in ("validate", "simulate", "reports"):
        if operation == "reports":
            payload = json.dumps({"plan_ref": completed_plans["signature"]["plan_ref"], "format": "summary"})
        output = service.worker(operation, payload, api.monotonic() + 20)
        assert output.startswith(b"409") and json.loads(output[3:])["error"]["code"] == "decision_conflict"


def test_completed_solver_claim_requires_independent_objective_check(monkeypatch):
    compute = service.recipes.compute
    def false_score(*args, **kwargs):
        original, plan = compute(*args, **kwargs)
        plan.returned_objectives.cost += 1
        return original, plan
    monkeypatch.setattr(service.recipes, "compute", false_score)
    query = service.PlanSelect(profile="signature", revision=service.REVISION)
    plan = service.plan_decision(query, api.monotonic() + 20).view
    assert plan.solver.lexicographic_optimal
    result = service.verify_decision(service.SimulationSelect(plan_ref=plan.plan_ref), api.monotonic() + 20)
    assert result.required.status == "rejected"
    assert any(r.code == "OBJECTIVE_MISMATCH" and r.observed == 201 and r.expected == 200
               for r in result.required.reasons)
    assert result.incomplete and all(c.status == "incomplete" and c.candidate_unmet_units is None
                                     for c in result.exploratory)


@pytest.mark.parametrize("hook,expected,code", [("_demand", "rejected", "INVALID_INPUT"),
                                              ("_replay", "abstained", "INSUFFICIENT_EVIDENCE")])
def test_verifier_missing_evidence_has_null_metrics(completed_plans, monkeypatch, hook, expected, code):
    def unavailable(*args, **kwargs):
        raise service.verification._Unavailable("insufficient forecast evidence")
    monkeypatch.setattr(service.verification, hook, unavailable)
    payload = json.dumps({"plan_ref": completed_plans["signature"]["plan_ref"]})
    wire = service.worker("validate", payload, api.monotonic() + 20)
    required = json.loads(wire[3:])["required"]
    assert wire.startswith(b"200") and required["status"] == expected
    assert required["baseline"] is required["candidate"] is None and not required["daily"]
    assert required["reasons"][0]["code"] == code


def test_verification_timeouts_discard_partial_success(completed_plans, monkeypatch):
    ref = completed_plans["signature"]["plan_ref"]
    explore = service.verification._explore
    def exhaust(network, case, deadline):
        if case.id == "combined":
            raise TimeoutError
        return explore(network, case, deadline)
    monkeypatch.setattr(service.verification, "_explore", exhaust)
    wire = service.worker("simulate", json.dumps({"plan_ref": ref}), api.monotonic() + 20)
    assert wire.startswith(b"504") and set(json.loads(wire[3:])) == {"error"}

    monkeypatch.setattr(api, "OUTER_SECONDS", .01)
    for op in ("validate", "simulate"):
        status, body = continuation(op, ref)
        assert status == 504 and set(body) == {"error"}


def test_verification_public_deadline_clamps(monkeypatch):
    v = service.verification
    monkeypatch.setattr(v, "monotonic", lambda: 10)
    monkeypatch.setattr(v, "_simulate_plan", lambda *args, **kw: kw["deadline"])
    monkeypatch.setattr(v, "_bounded_assessment", lambda *args, **kw: kw["deadline"])
    for outer, expected in ((None, 15), (12, 12), (50, 15)):
        assert v.assess_plan(None, b"", outer_deadline=outer) == expected
        assert v.simulate_plan(None, b"", b"", outer_deadline=outer) == expected


def test_independent_rejection_of_donor_reserve_breach(monkeypatch):
    compute = service.recipes.compute
    def overdraw_donor(*args, **kwargs):
        original, plan = compute(*args, **kwargs)
        donor, _ = plan.allocations
        plan.allocations = (donor.model_copy(update={"units": 160}),)
        plan.outcomes = service.opt._fixed_outcomes(args[0].snapshot, plan.screening, plan.allocations,
                                                    api.monotonic() + 5)
        return original, plan
    monkeypatch.setattr(service.recipes, "compute", overdraw_donor)
    query = service.PlanSelect(profile="signature", revision=service.REVISION)
    plan = service.plan_decision(query, api.monotonic() + 20).view
    wire = service.worker("validate", json.dumps({"plan_ref": plan.plan_ref.model_dump()}), api.monotonic() + 20)
    required = json.loads(wire[3:])["required"]
    assert wire.startswith(b"200") and required["status"] == "rejected"
    breaches = [(r["day"], r["observed"]) for r in required["reasons"]
                if r["code"] == "DONOR_ONLY" and r["facility"] == "F03" and r["case"] == "base"]
    assert breaches == [("2026-12-06", 18), ("2026-12-07", 60)]


@pytest.mark.parametrize("operation", ["simulate", "validate"])
def test_replay_response_cap_is_all_or_error(monkeypatch, completed_plans, operation):
    assert "/api/" + operation in api.HEAVY_PATHS
    monkeypatch.setattr(service, "RESPONSE_LIMIT", 1000)
    status, body = continuation(operation, completed_plans["signature"]["plan_ref"])
    assert status == 500 and body["error"]["code"] == "output_limit" and set(body) == {"error"}


def report(ref, fmt, **fields):
    payload = json.dumps(dict(plan_ref=ref, format=fmt, **fields)).encode()
    return get("/api/reports", method="POST", headers=JSON_HEADERS, chunks=(payload,), raw=True)


@pytest.mark.parametrize("profile,size,digest", [
    ("signature", 111874, "69928c5df9cb0ba032a527337a5350ccebbfe32a94a443e0d977f1d358f3c316"),
    ("development", 5541117, "7e14fb946059380ca8cb45f7fcd46231ad840debf809d0e5318b0fa9ea03fe5b"),
])
def test_reports_reproduce_independent_canonical_bytes(completed_plans, profile, size, digest):
    from scripts.verification_evidence import computed_plan
    original, plan = computed_plan(profile)
    suite = service.recipes.challenge_manifest(service.recipes.representative_challenges(profile))
    evidence = service.verification.build_evidence(original, plan.model_dump_json().encode(), suite)
    assert len(evidence.json_bytes) == size and evidence.content_digest == digest
    assert sha256(service.canonical(json.loads(evidence.json_bytes)["payload"])).hexdigest() == digest
    ref = completed_plans[profile]["plan_ref"]
    for _ in range(2):
        status, headers, body = report(ref, "json")
        assert headers[b"content-type"] == b"application/json"
        if size <= service.RESPONSE_LIMIT:
            assert status == 200 and body == evidence.json_bytes
            assert json.loads(body)["human_review"] == "pending_simulated_review"
        else:
            assert status == 500 and json.loads(body)["error"]["code"] == "output_limit"
        status, headers, body = report(ref, "summary")
        assert status == 200 and headers[b"content-type"] == b"text/plain; charset=utf-8"
        assert body == evidence.summary.encode()
    assert sha256(service.OUTPUT.read_bytes()).hexdigest() == service.FILE_HASH


def test_report_selected_case_isolation(completed_plans):
    ref = completed_plans["development"]["plan_ref"]
    status, _, raw = report(ref, "json", challenge_id="stale")
    assert status == 200
    packet = json.loads(raw)
    stale, = packet["payload"]["exploratory"]
    assert stale["id"] == "stale" and stale["status"] == "rejected"
    assert stale["baseline"] is stale["candidate"] is None
    assert packet["payload"]["required"]["decision"] == "passed_modeled_checks"
    assert report(ref, "summary", challenge_id="stale")[2] == packet["summary"].encode()
    assert report(ref, "json", challenge_id="stale")[2] == raw


@pytest.mark.parametrize("change,fields,status", [
    ({"revision": "retired"}, {}, 409), ({"decision_digest": "1"*64}, {}, 409),
    ({}, {"challenge_id": "receipt"}, 422), ({}, {"challenge_id": "unknown"}, 404),
    ({}, {"payload": {}}, 422), ({}, {"format": "pdf"}, 422), ({}, {"format": None}, 422),
])
def test_report_rejects_unbound_and_malformed_requests(completed_plans, change, fields, status):
    ref = completed_plans["signature"]["plan_ref"] | change
    payload = {"plan_ref": ref, "format": "json"} | fields
    actual, body = get("/api/reports", method="POST", headers=JSON_HEADERS, chunks=(json.dumps(payload).encode(),))
    assert actual == status and set(body) == {"error"}


@pytest.mark.parametrize("alter", ["review", "summary", "payload"])
def test_recomputed_report_rejects_tampering(completed_plans, monkeypatch, alter):
    from dataclasses import replace
    build = service.verification.build_evidence
    def corrupted(*args, **kwargs):
        evidence = build(*args, **kwargs)
        packet = json.loads(evidence.json_bytes)
        if alter == "review":
            packet["human_review"] = "approved"
        elif alter == "summary":
            packet["summary"] += "Approved."
        else:
            packet["payload"]["required"]["donor_days"] = []
            packet["content_digest"] = sha256(service.canonical(packet["payload"])).hexdigest()
        return replace(evidence, json_bytes=service.canonical(packet))
    monkeypatch.setattr(service.verification, "build_evidence", corrupted)
    query = service.ReportSelect(plan_ref=service.PlanRef.model_validate(completed_plans["signature"]["plan_ref"]),
                                 format="summary")
    wire = service.worker("reports", query.model_dump_json(), api.monotonic() + 20)
    assert wire[:3] == b"500" and json.loads(wire[3:])["error"]["code"] == "evidence_integrity"


def test_report_uses_shared_verification_deadline(completed_plans, monkeypatch):
    v = service.verification
    build = v.build_evidence
    times = []
    def capture(*args, outer_deadline):
        times.append(outer_deadline)
        return build(*args, outer_deadline=outer_deadline)
    def exhausted(*args, outer_deadline):
        assert times == [outer_deadline]
        raise TimeoutError("/private/producer")
    monkeypatch.setattr(v, "build_evidence", capture)
    monkeypatch.setattr(v, "verify_evidence", exhausted)
    raw = json.dumps(dict(plan_ref=completed_plans["signature"]["plan_ref"], format="json"))
    end = api.monotonic() + 3
    wire = service.worker("reports", raw, end)
    assert times == [end] and wire[:3] == b"504" and b"/private" not in wire


@pytest.mark.parametrize("disconnect", [True, False])
def test_abandoned_report_reaped_before_readmission(completed_plans, monkeypatch, disconnect):
    async def exercise():
        spawned, peer_left, cleaning, finish = (asyncio.Event() for _ in range(4))
        children = []
        launch, reap = asyncio.create_subprocess_exec, api.reap_worker

        async def start(*args, **kwargs):
            proc = await launch(*args, **kwargs)
            children.append(proc)
            spawned.set()
            return proc

        async def observed_cleanup(*args):
            cleaning.set()
            await finish.wait()
            await reap(*args)

        monkeypatch.setattr(asyncio, "create_subprocess_exec", start)
        monkeypatch.setattr(api, "reap_worker", observed_cleanup)
        ref = completed_plans["development"]["plan_ref"]
        raw = json.dumps(dict(plan_ref=ref, format="summary")).encode()
        scope = dict(state={"deliver_response": memory_delivery}, type="http", asgi={"version": "3.0"}, http_version="1.1", scheme="http",
                     path="/api/reports", method="POST", query_string=b"", headers=JSON_HEADERS)
        delivered = False
        async def receive():
            nonlocal delivered
            if not delivered:
                delivered = True
                return {"type": "http.request", "body": raw}
            await peer_left.wait()
            return {"type": "http.disconnect"}

        messages = []
        async def send(message):
            messages.append(message)

        active = asyncio.create_task(api.app(dict(scope), receive, send))
        async with asyncio.timeout(10):
            await spawned.wait()
            if disconnect:
                peer_left.set()
            else:
                active.cancel()
            await cleaning.wait()
            await api.app(dict(scope), receive, send)
            assert messages[0]["status"] == 503 and len(children) == 1
            finish.set()
            if disconnect:
                await active
                assert messages[2]["status"] == 400
            else:
                with pytest.raises(asyncio.CancelledError):
                    await active
            assert children[0].returncode is not None
    asyncio.run(exercise())
    assert report(completed_plans["signature"]["plan_ref"], "summary")[0] == 200


def test_read_response_limit_before_headers(monkeypatch):
    monkeypatch.setattr(service, "RESPONSE_LIMIT", 128)
    status, body = get("/api/scenarios")
    assert status == 500 and body["error"]["code"] == "output_limit"


@pytest.mark.parametrize("query,chunks,extra,status", [
    ("x"*1025, (b"{}",), (), 413), ("", (b" "*2048, b" "*2049), (), 413),
    ("", (b"{}",), ((b"content-length", b"8"),), 400),
    ("", (b'{"plan_ref":{"profile":"a","profile":"b"}}',), (), 400),
    ("", (b'{"plan_ref":{},"format":"json","format":"summary"}',), (), 400),
    ("", (b'{}',), ((b"content-encoding", b"gzip"),), 415),
])
def test_report_reuses_strict_transport(query, chunks, extra, status):
    actual, body = get("/api/reports", query, chunks, JSON_HEADERS + extra, "POST")
    assert actual == status and api.ErrorResponse.model_validate(body)


@pytest.mark.parametrize("model,field", [("ForecastSelect", "destination"), ("SimulationSelect", "challenge_id"),
                                         ("ReportSelect", "challenge_id")])
def test_cp66_optional_selector_schema(model, field):
    schema = success("/openapi.json")["components"]["schemas"][model]
    assert field not in schema["required"]
    assert schema["properties"][field].get("type") == "string"
    assert "default" not in schema["properties"][field]
    base = dict(profile="development", revision=service.REVISION)
    ref = base | {"decision_digest": "a"*64}
    selector = {"ForecastSelect": base | {"facility": "F03", "sku": "S01"},
                "SimulationSelect": {"plan_ref": ref}, "ReportSelect": {"plan_ref": ref, "format": "summary"}}[model]
    cls = getattr(service, model)
    assert field not in cls(**selector).model_dump(exclude_unset=True)
    for invalid in (None, "", 1):
        with pytest.raises(ValueError):
            cls(**selector, **{field: invalid})


def test_cp66_unknown_profile_consistency():
    ref = dict(profile="unpublished", revision=service.REVISION, decision_digest="1"*64)
    status, error = post("optimize", ref["profile"])
    assert status == 404 and error["error"]["field"] == "profile"
    for operation in ("validate", "simulate", "reports"):
        options = {"format": "json"} if operation == "reports" else {}
        assert continuation(operation, ref, **options) == (status, error)
        assert continuation(operation, ref | {"profile": "invalid profile"}, **options)[0] == 422


def test_cp66_checkpoint_documentation():
    root = Path(__file__).resolve().parents[2]
    for path in ("AGENTS.md", "docs/API_SPEC.md"):
        intro = (root / path).read_text().split("Do not skip checkpoint gates.")[0].split("## Service boundary")[0]
        assert "CP 6.6" in intro and "CP 6.5" in intro and "approval" in intro



def test_cp66_inventory_optional_schema():
    parameters = success("/openapi.json")["paths"]["/api/inventory"]["get"]["parameters"]
    for name in ("facility", "sku"):
        field, = (p for p in parameters if p["name"] == name)
        assert not field["required"] and field["schema"]["type"] == "string"
        assert get("/api/inventory", SELECT + "&" + name + "=")[0] == 422


def test_cp66_missing_delivery_adapter():
    async def exercise():
        async def unreachable(*args):
            pytest.fail("unconfigured transport admitted heavy work")

        gate = api.ReadAdmission(unreachable)
        messages = []

        async def send(message):
            messages.append(message)

        await gate(dict(type="http", method="POST", path="/api/optimize"), unreachable, send)
        assert messages[0]["status"] == 503
        assert json.loads(messages[1]["body"])["error"]["code"] == "delivery_unavailable"
        assert not gate.heavy and not gate.active
    asyncio.run(exercise())
