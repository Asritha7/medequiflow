"""Same-origin release boundary and privacy-preserving operational events."""
import asyncio
import json
import logging
import re
import sys
from datetime import UTC, datetime
from pathlib import Path
from time import monotonic
from uuid import uuid4

from starlette.applications import Starlette
from starlette.routing import Mount
from starlette.staticfiles import StaticFiles
from starlette.types import Receive, Scope, Send

from .api import HEAVY_PATHS, DeliveryTimeout, app as api, failure

dist = Path(__file__).resolve().parents[2] / "frontend" / "dist"
frontend = Starlette(routes=[Mount("/", app=StaticFiles(directory=dist, html=True, check_dir=False))])
routes = HEAVY_PATHS | {"/api/health", "/api/scenarios", "/api/facilities", "/api/medicines",
                        "/api/inventory", "/api/benchmarks", "/openapi.json"}
security = [
    (b"x-content-type-options", b"nosniff"),
    (b"referrer-policy", b"no-referrer"),
    (b"permissions-policy", b"camera=(), microphone=(), geolocation=()"),
    (b"content-security-policy", b"default-src 'none'; script-src 'self'; connect-src 'self'; "
     b"style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self'; "
     b"base-uri 'none'; form-action 'none'; frame-ancestors 'none'"),
]
logger = logging.getLogger("medequiflow.operations")
logger.setLevel(logging.INFO)
logger.addHandler(logging.StreamHandler(sys.stdout))
logger.propagate = False
static_active = 0


def error_category(status, body):
    if status < 400:
        return "ok"
    # Inspect only small error envelopes produced by this service. Emit fixed categories.
    code = None
    if len(body) <= 1024 and body.startswith(b'{"error":'):
        try:
            code = json.loads(body)["error"]["code"]
        except (ValueError, KeyError, TypeError):
            pass
    if code in ("busy", "delivery_unavailable", "input_limit", "output_limit", "disconnected"):
        return code
    if code in ("fixture_integrity", "plan_integrity", "evidence_integrity"):
        return "integrity"
    if status == 504:
        return "timeout"
    return "invalid_request" if status < 500 else "internal"


async def app(scope: Scope, receive: Receive, send: Send) -> None:
    global static_active
    if scope["type"] != "http":
        return await api(scope, receive, send)
    path = scope["path"]
    is_api = path in ("/api", "/openapi.json") or path.startswith("/api/")
    route = path if path in routes else ("unknown_api" if is_api else "static")
    request_id = uuid4().hex
    started = monotonic()
    status = None
    size = 0
    category = "internal"
    complete = False

    def event(name, **fields):
        logger.info(json.dumps({"utc": datetime.now(UTC).isoformat(timespec="milliseconds"),
                                "release": "cp9.4", "request_id": request_id, "route": route,
                                "event": name, **fields}, separators=(",", ":")))

    scope["worker_event"] = event

    async def observed_send(message):
        nonlocal status, size, category, complete
        if message["type"] == "http.response.start":
            status = message["status"]
            cache = b"no-store" if is_api or status >= 400 else b"no-cache"
            if status in (200, 304) and re.fullmatch(r"/assets/[\w-]+-[\w-]{8}\.(js|css)", path):
                cache = b"public, max-age=31536000, immutable"
            message = {**message, "headers": [*message["headers"], *security,
                       (b"cache-control", cache), (b"x-request-id", request_id.encode("ascii"))]}
        await send(message)
        if message["type"] == "http.response.body":
            body = message.get("body", b"")
            size += len(body)
            if not message.get("more_body"):
                complete = True
            # DeliveryProtocol can send a separate empty end-of-message.
            if body or size == 0:
                category = error_category(status, body)

    admitted_static = False
    try:
        if is_api:
            await api(scope, receive, observed_send)
        elif static_active >= 8:
            async with asyncio.timeout(5):
                await failure(503, "busy", "Service is busy.")(scope, receive, observed_send)
        else:
            static_active += 1
            admitted_static = True
            async with asyncio.timeout(5):
                await frontend(scope, receive, observed_send)
    except asyncio.CancelledError:
        category = "cancelled"
        raise
    except (DeliveryTimeout, TimeoutError):
        category = "write_timeout"
        if status is None:
            async with asyncio.timeout(5):
                await failure(504, "deadline", "Operation timed out.")(scope, receive, observed_send)
        elif not complete:
            raise RuntimeError("Response interrupted") from None
    except Exception:
        if status is None:
            await failure(500, "internal_error", "Operation failed.")(scope, receive, observed_send)
        elif complete and status < 400:
            category = "internal"
        elif not complete:
            category = "interrupted"
            raise RuntimeError("Response interrupted") from None
    finally:
        if admitted_static:
            static_active -= 1
        method = scope["method"]
        event("request", method=method if method in ("GET", "POST", "HEAD") else "other",
              status=status, category=scope.get("delivery_outcome", category), bytes=size,
              duration_ms=round((monotonic() - started) * 1000, 2))
