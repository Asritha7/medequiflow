"""Release-only metadata, privacy and static admission."""
import asyncio
import json
import re

from starlette.responses import Response

from medequiflow import release


async def exchange(path, method="GET", query=b"", payload=b""):
    messages = []

    consumed = False

    async def receive():
        nonlocal consumed
        if consumed:
            await asyncio.Future()
        consumed = True
        return {"type": "http.request", "body": payload}

    async def deliver(send, message):
        await send(message)

    async def send(message):
        messages.append(message)

    await release.app({"type": "http", "state": {"deliver_response": deliver}, "method": method, "path": path, "root_path": "",
                       "query_string": query, "scheme": "http", "http_version": "1.1",
                       "headers": [(b"content-type", b"application/json"), (b"x-request-id", b"private-marker"),
                                   (b"authorization", b"private-marker")]}, receive, send)
    return messages[0]["status"], dict(messages[0]["headers"]), messages[-1]["body"]


def test_private_inputs_and_failure_correlation(monkeypatch):
    logs = []
    monkeypatch.setattr(release.logger, "info", logs.append)

    async def broken(scope, receive, send):
        raise RuntimeError("private-marker")

    monkeypatch.setattr(release, "frontend", broken)
    responses = [asyncio.run(exchange("/private-marker", "PRIVATE-MARKER")),
                 asyncio.run(exchange("/api/health", query=b"private-marker=x")),
                 asyncio.run(exchange("/api/health"))]
    assert [r[0] for r in responses] == [500, 422, 200]
    events = [json.loads(line) for line in logs]
    assert [e["category"] for e in events] == ["internal", "invalid_request", "ok"]
    assert events[0]["method"] == "other" and events[0]["route"] == "static"
    assert len({e["request_id"] for e in events}) == 3
    for (status, headers, body), event in zip(responses, events, strict=True):
        assert headers[b"x-request-id"].decode() == event["request_id"]
        assert re.fullmatch(r"[a-f0-9]{32}", event["request_id"])
        assert headers[b"x-content-type-options"] == b"nosniff"
        assert b"frame-ancestors 'none'" in headers[b"content-security-policy"]
        assert headers[b"cache-control"] == b"no-store"
        assert event["bytes"] == len(body) and event["status"] == status and event["duration_ms"] >= 0
        assert b"private-marker" not in body
    assert "private-marker" not in "".join(logs).lower()


def test_static_admission_releases_slots_and_caches_only_versioned_assets(monkeypatch):
    async def exercise():
        entered = asyncio.Event()
        finish = asyncio.Event()

        async def held(scope, receive, send):
            if release.static_active == 8:
                entered.set()
            await finish.wait()
            await Response(b"asset")(scope, receive, send)

        monkeypatch.setattr(release, "frontend", held)
        work = [asyncio.create_task(exchange("/assets/index-abcd1234.js")) for _ in range(8)]
        await asyncio.wait_for(entered.wait(), 2)
        status, headers, body = await exchange("/appearance.js")
        assert status == 503 and headers[b"retry-after"] == b"1"
        assert json.loads(body)["error"]["code"] == "busy"
        assert (await exchange("/api/health"))[0] == 200
        finish.set()
        for status, headers, _ in await asyncio.gather(*work):
            assert status == 200 and b"immutable" in headers[b"cache-control"]
        assert (await exchange("/appearance.js"))[1][b"cache-control"] == b"no-cache"
        assert release.static_active == 0

    asyncio.run(exercise())

def test_worker_events_share_the_response_id(monkeypatch):
    logs = []
    monkeypatch.setattr(release.logger, "info", logs.append)
    status, headers, _ = asyncio.run(exchange("/api/optimize", "POST",
                                              payload=b'{"profile":"signature","revision":"cp6.2-v1"}'))
    assert status == 200
    started, reaped, request = map(json.loads, logs)
    assert [started["event"], reaped["event"], request["event"]] == ["worker_started", "worker_reaped", "request"]
    assert started["request_id"] == reaped["request_id"] == request["request_id"] == headers[b"x-request-id"].decode()
    assert started["pid"] == reaped["pid"] and reaped["returncode"] == 0
    assert request["route"] == "/api/optimize" and request["category"] == "ok"
