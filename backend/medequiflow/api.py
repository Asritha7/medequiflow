"""Local synthetic planning API. Use the Uvicorn DeliveryProtocol launch command in docs/API_SPEC.md."""
import asyncio
import re
import json
import sys
from time import monotonic
from typing import Annotated, Literal
from urllib.parse import parse_qsl

from fastapi import FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from pydantic import MISSING, BaseModel, ConfigDict, Field, field_validator
from starlette.exceptions import HTTPException
from uvicorn.protocols.http.h11_impl import H11Protocol

from . import api_service as service
from .api_service import ApiError, BenchmarkRow, Context, Id, InventoryRow, ProfileInfo
from .models import Facility, Record, SKU


class Health(Record):
    status: Literal["ok"] = "ok"
    api_version: Literal["v1"] = "v1"
    synthetic: Literal[True] = True


class Catalogue(Record):
    synthetic: Literal[True] = True
    items: list[ProfileInfo]


class Facilities(Record):
    context: Context
    items: list[Facility]


class Medicines(Record):
    context: Context
    items: list[SKU]


class Inventory(Record):
    context: Context
    items: list[InventoryRow]
    total: int
    next_offset: int | None


class Benchmarks(Record):
    context: Context
    status: Literal["preliminary", "unavailable"]
    source: str
    rows: list[BenchmarkRow]
    held_out_status: Literal["unavailable"] = "unavailable"
    limitations: list[str]


class Select(BaseModel):
    model_config = ConfigDict(extra="forbid")
    profile: service.SelectorProfile
    revision: Id


class InventorySelect(Select):
    facility: Id | MISSING = MISSING
    sku: Id | MISSING = MISSING
    offset: Annotated[int, Field(ge=0, le=480)] = 0
    limit: Annotated[int, Field(ge=1, le=200)] = 100

    @field_validator("offset", "limit", mode="before")
    @classmethod
    def decimal_integer(cls, value):
        if isinstance(value, str) and not re.fullmatch(r"[0-9]+", value):
            raise ValueError("expected decimal integer")
        return value


class ErrorDetail(Record):
    code: Id
    message: str
    field: Id | None
    retryable: bool


class ErrorResponse(Record):
    error: ErrorDetail


def failure(status, code, message, field=None):
    body = ErrorResponse(error=ErrorDetail(code=code, message=message, field=field,
                                          retryable=status in (503, 504)))
    return JSONResponse(body.model_dump(), status_code=status,
                        headers={"Retry-After": "1"} if status == 503 else None)


HEAVY_PATHS = {"/api/forecast", "/api/optimize", "/api/validate", "/api/simulate", "/api/reports"}
OUTER_SECONDS = 20


async def post_body(scope, receive):
    if scope["query_string"]:
        raise ApiError(422, "invalid_contract", "Unexpected query parameter.")
    headers = {}
    for name, value in scope["headers"]:
        if name in (b"content-type", b"content-length", b"content-encoding"):
            if name in headers:
                raise ApiError(400, "malformed_headers", "Duplicate content header.")
            headers[name] = value.lower().strip()
    length = headers.get(b"content-length", b"0")
    if not length.isdigit():
        raise ApiError(400, "malformed_headers", "Invalid content length.")
    if len(length) > 10 or int(length) > 4096:
        raise ApiError(413, "input_limit", "Body exceeds size limit.")
    if (not re.fullmatch(rb'application/json(?:\s*;\s*charset=(?:utf-8|"utf-8"))?', headers.get(b"content-type", b""))
            or headers.get(b"content-encoding", b"identity") != b"identity"):
        raise ApiError(415, "unsupported_content", "Expected identity-encoded UTF-8 JSON.")
    body = bytearray()
    async with asyncio.timeout(5):
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                raise ApiError(400, "disconnected", "Request disconnected.")
            chunk = message.get("body", b"")
            if len(chunk) + len(body) > 4096:
                raise ApiError(413, "input_limit", "Body exceeds size limit.")
            body.extend(chunk)
            if not message.get("more_body"):
                break
    if b"content-length" in headers and len(body) != int(length):
        raise ApiError(400, "malformed_headers", "Content length mismatch.")

    def unique(pairs):
        obj = dict(pairs)
        if len(obj) != len(pairs):
            raise ValueError
        return obj

    def invalid_number(value):
        raise ValueError

    try:
        obj = json.loads(body.decode("utf-8"), object_pairs_hook=unique, parse_constant=invalid_number)
    except (ValueError, RecursionError):
        raise ApiError(400, "malformed_json", "Malformed JSON object.") from None
    if not isinstance(obj, dict):
        raise ApiError(422, "invalid_contract", "Expected a selector object.")
    for key, value in obj.items():
        if key == "plan_ref" and scope["path"] in ("/api/validate", "/api/simulate", "/api/reports"):
            if isinstance(value, dict) and all(isinstance(v, str) for v in value.values()):
                continue
        if not isinstance(value, str):
            raise ApiError(422, "invalid_contract", "Invalid selector value.")
    return bytes(body)


class ResponseLimitError(Exception):
    """Reject a prepared response before handing its headers to ASGI send."""


class DeliveryTimeout(OSError):
    """The response exceeded its transport-write budget."""


class DeliveryProtocol(H11Protocol):
    """Keep the HTTP cycle open until its content-length body leaves asyncio's buffer."""

    def connection_made(self, transport):
        super().connection_made(transport)
        transport.set_write_buffer_limits(high=0, low=0)
        self.closed = asyncio.Event()
        # Uvicorn copies this connection's state into each HTTP request scope.
        self.app_state = {**self.app_state, "deliver_response": self.deliver_response}

    def connection_lost(self, exc):
        super().connection_lost(exc)
        self.closed.set()

    async def deliver_response(self, send, message):
        final = message["type"] == "http.response.body" and not message.get("more_body", False)
        try:
            # Delay EndOfMessage so pipelining and keep-alive cannot start the next
            # cycle while this response still owns buffered bytes.
            await send({**message, "more_body": True} if final else message)
            await self.flow.drain()
            if self.closed.is_set():
                self.scope["delivery_outcome"] = "disconnected"
                return
            if self.transport.get_write_buffer_size():
                raise OSError("Transport did not drain.")
            if final:
                # All API responses have Content-Length, so this adds no body bytes.
                await send({"type": "http.response.body", "body": b""})
        except BaseException:
            self.transport.abort()
            await self.closed.wait()
            raise


class ReadAdmission:
    """One event loop per process. Hold the slot through response delivery."""
    def __init__(self, app):
        self.app = app
        self.active = 0
        self.heavy = False
        self.pending = set()

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        heavy = scope["method"] == "POST" and scope["path"] in HEAVY_PATHS
        if self.active >= 8 or (heavy and self.heavy):
            async with asyncio.timeout(5):
                return await failure(503, "busy", "Service is busy.")(scope, receive, send)
        if heavy and "deliver_response" not in scope.get("state", {}):
            async with asyncio.timeout(5):
                return await failure(503, "delivery_unavailable", "Delivery transport unavailable.")(scope, receive, send)
        if heavy:
            self.heavy = True
            scope["planning_deadline"] = monotonic() + OUTER_SECONDS
        self.active += 1
        task = asyncio.create_task(self.serve(scope, receive, send, heavy))
        self.pending.add(task)

        def release(done):
            self.pending.remove(done)
            self.active -= 1
            if heavy:
                self.heavy = False
            if not done.cancelled():
                done.exception()  # Observe failures even if the HTTP caller has gone away.

        task.add_done_callback(release)
        try:
            await asyncio.shield(task)
        except asyncio.CancelledError:
            # Synchronous GET handlers must retain their slots until their threads finish.
            if heavy:
                task.cancel()
                await asyncio.shield(task)
            raise

    async def serve(self, scope, receive, send, heavy):
        write_deadline = None
        deliver = scope.get("state", {}).get("deliver_response")

        async def bounded_send(message):
            nonlocal write_deadline
            if message["type"] == "http.response.start":
                headers = dict(message["headers"])
                if int(headers.get(b"content-length", 0)) > service.RESPONSE_LIMIT and message["status"] == 200:
                    raise ResponseLimitError
                if heavy and message["status"] == 200 and monotonic() >= scope["planning_deadline"]:
                    raise TimeoutError
                write_deadline = monotonic() + 5
            try:
                async with asyncio.timeout(write_deadline - monotonic()):
                    if deliver is None:
                        await send(message)
                    else:
                        await deliver(send, message)
            except TimeoutError:
                # Headers may already be on the wire. Abort the transport without a second response.
                scope["delivery_outcome"] = "write_timeout"
                raise DeliveryTimeout("Response delivery timed out.") from None

        try:
            if len(scope["query_string"]) > 1024:
                raise ApiError(413, "input_limit", "Query exceeds size limit.")
            if heavy:
                async with asyncio.timeout(scope["planning_deadline"] - monotonic()):
                    body = await post_body(scope, receive)
                network_receive = receive
                body_delivered = False

                async def replay():
                    nonlocal body_delivered
                    if body_delivered:
                        return await network_receive()
                    body_delivered = True
                    return {"type": "http.request", "body": body, "more_body": False}

                receive = replay
            if scope["method"] == "GET":
                await self.check_get(scope, receive)
            await self.app(scope, receive, bounded_send)
        except ResponseLimitError:
            await failure(500, "output_limit", "Result exceeds size limit.")(scope, receive, bounded_send)
        except TimeoutError:
            await failure(504, "deadline", "Operation timed out.")(scope, receive, bounded_send)
        except ApiError as exc:
            await failure(exc.status, exc.code, str(exc), exc.field)(scope, receive, bounded_send)

    @staticmethod
    async def check_get(scope, receive):
        raw = scope["query_string"]
        if len(raw) > 1024:
            raise ApiError(413, "input_limit", "Query exceeds size limit.")
        try:
            if re.search(rb"%(?![0-9a-fA-F]{2})", raw):
                raise ValueError
            pairs = parse_qsl(raw.decode("ascii"), keep_blank_values=True,
                              strict_parsing=True, errors="strict")
        except ValueError:
            raise ApiError(400, "malformed_query", "Malformed query.") from None
        if len({key for key, _ in pairs}) != len(pairs):
            raise ApiError(400, "malformed_query", "Duplicate query parameter.")
        if pairs and scope["path"] in ("/api/health", "/api/scenarios", "/openapi.json"):
            raise ApiError(422, "invalid_contract", "Unexpected query parameter.")
        for name, value in scope["headers"]:
            if name == b"content-length" and value != b"0":
                raise ApiError(413, "input_limit", "GET bodies are prohibited.")
        try:
            async with asyncio.timeout(5):
                while True:
                    message = await receive()
                    if message["type"] == "http.disconnect":
                        raise ApiError(400, "disconnected", "Request disconnected.")
                    if message.get("body"):
                        raise ApiError(413, "input_limit", "GET bodies are prohibited.")
                    if not message.get("more_body"):
                        break
        except TimeoutError:
            raise ApiError(504, "deadline", "Body read timed out.") from None


app = FastAPI(title="MedEquiFlow synthetic planning API", version="v1", docs_url=None,
              redoc_url=None, redirect_slashes=False,
              responses={code: {"model": ErrorResponse} for code in
                         (400, 404, 405, 409, 413, 415, 422, 500, 503, 504)})
app.add_middleware(ReadAdmission)


@app.exception_handler(ApiError)
async def api_error(request: Request, exc: ApiError):
    return failure(exc.status, exc.code, str(exc), exc.field)


@app.exception_handler(RequestValidationError)
async def invalid_contract(request: Request, exc: RequestValidationError):
    key = exc.errors()[0]["loc"][-1]
    return failure(422, "invalid_contract", "Invalid request parameter.",
                   key if key in InventorySelect.model_fields else None)


@app.exception_handler(HTTPException)
async def http_error(request: Request, exc: HTTPException):
    if exc.status_code == 405:
        return failure(405, "method_not_allowed", "Method unavailable.")
    return failure(exc.status_code, "unknown_resource", "Unknown resource.")


@app.exception_handler(Exception)
async def internal_error(request: Request, exc: Exception):
    return failure(500, "internal_error", "Internal integrity failure.")


@app.get("/api/health")
async def health() -> Health:
    return Health()


@app.get("/api/scenarios")
def scenarios() -> Catalogue:
    return Catalogue(items=[service.profile_info(service.read_fixture(p, service.REVISION).context)
                            for p in sorted(service.SNAPSHOTS)])


@app.get("/api/facilities")
def facilities(query: Annotated[Select, Query()]) -> Facilities:
    fixture = service.read_fixture(query.profile, query.revision)
    return Facilities(context=fixture.context, items=fixture.facilities)


@app.get("/api/medicines")
def medicines(query: Annotated[Select, Query()]) -> Medicines:
    fixture = service.read_fixture(query.profile, query.revision)
    return Medicines(context=fixture.context, items=fixture.medicines)


@app.get("/api/inventory")
def inventory(query: Annotated[InventorySelect, Query()]) -> Inventory:
    fixture = service.read_fixture(query.profile, query.revision)
    for field, value, known, scoped in (
        ("facility", query.facility, fixture.all_facilities, fixture.facilities),
        ("sku", query.sku, fixture.all_skus, fixture.medicines),
    ):
        if value is not MISSING:
            if value not in known:
                raise ApiError(404, "unknown_resource", "Unknown identifier.", field)
            if all(value != row.id for row in scoped):
                raise ApiError(422, "invalid_contract", "Outside selected scope.", field)
    rows = [r for r in fixture.inventory if query.facility in (MISSING, r.facility)
            and query.sku in (MISSING, r.sku)]
    end = query.offset + query.limit
    return Inventory(context=fixture.context, items=rows[query.offset:end], total=len(rows),
                     next_offset=end if end < len(rows) else None)


@app.get("/api/benchmarks")
def benchmarks(query: Annotated[Select, Query()]) -> Benchmarks:
    context = service.read_fixture(query.profile, query.revision).context
    limitations = [
        "Preliminary Phase 4 synthetic FEFO comparisons over seven modeled days.",
        "Held-out results unavailable. Clinical effectiveness unassessed.",
    ]
    if context.profile == "signature":
        limitations.append("Nearest donor F03 breached its 100-tablet reserve by 18 and 60 "
                           "tablets on December 6 and 7 in both cases.")
    else:
        limitations.append("Only aggregate unmet units were published across the 20 SKUs.")
    return Benchmarks(context=context, status="preliminary", source="docs/OPTIMIZATION_BENCHMARK.md",
                      rows=service.benchmark_rows(context.profile), limitations=limitations)


async def heavy_response(request: Request, query: Record, operation: str) -> Response:
    # A separate process allows the outer deadline to stop native CP-SAT as well as Python work.
    deadline = request.scope["planning_deadline"]
    event = request.scope.get("worker_event")

    async def start_worker():
        process = await asyncio.create_subprocess_exec(
            sys.executable, "-m", "medequiflow.api_service", operation, str(deadline),
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
        if event:
            event("worker_started", pid=process.pid)
        return process

    spawn = asyncio.create_task(start_worker())
    disconnect = asyncio.create_task(request.receive())
    read = None
    try:
        async with asyncio.timeout(deadline - monotonic()):
            process = await asyncio.shield(spawn)
            process.stdin.write(query.model_dump_json(exclude_none=True).encode())
            process.stdin.close()
            # An extra byte proves overflow. Never buffer unbounded worker output.
            read = asyncio.create_task(process.stdout.readexactly(service.RESPONSE_LIMIT + 4))
            done, _ = await asyncio.wait((disconnect, read), return_when=asyncio.FIRST_COMPLETED)
            if disconnect in done:
                if disconnect.result()["type"] == "http.disconnect":
                    raise ApiError(400, "disconnected", "Request disconnected.")
                raise ApiError(400, "malformed_body", "Unexpected request body.")
            try:
                read.result()
            except asyncio.IncompleteReadError as exc:
                output = exc.partial
            else:
                raise ApiError(500, "output_limit", "Result exceeds size limit.")
            if await process.wait() or len(output) < 3 or not output[:3].isdigit():
                raise ApiError(500, "internal_error", "Operation failed.")
            status = int(output[:3])
            summary = status == 200 and isinstance(query, service.ReportSelect) and query.format == "summary"
            return Response(output[3:], status_code=status, media_type="text/plain" if summary else "application/json")
    finally:
        cleanup = asyncio.create_task(reap_worker(spawn, disconnect, read, event))
        try:
            await asyncio.shield(cleanup)
        except asyncio.CancelledError:
            await cleanup
            raise


async def reap_worker(spawn, disconnect, read, event=None):
    tasks = [disconnect] if read is None else [disconnect, read]
    for task in tasks:
        task.cancel()
    await asyncio.gather(*tasks, return_exceptions=True)
    process = await spawn
    if process.returncode is None:
        try:
            process.kill()
        except ProcessLookupError:
            pass
        # A full stdout pipe can delay wait() even after the OS process has exited.
        while await process.stdout.read(65536):
            pass
    await process.wait()
    if event:
        event("worker_reaped", pid=process.pid, returncode=process.returncode)


@app.post("/api/forecast", response_model=service.ForecastResult)
async def forecast(request: Request, query: service.ForecastSelect):
    return await heavy_response(request, query, "forecast")


@app.post("/api/optimize", response_model=service.PlanResult)
async def optimize(request: Request, query: service.PlanSelect):
    return await heavy_response(request, query, "optimize")


@app.post("/api/validate", response_model=service.ValidationResult)
async def validate_plan(request: Request, query: service.ValidationSelect):
    return await heavy_response(request, query, "validate")


@app.post("/api/simulate", response_model=service.SimulationResult)
async def simulate(request: Request, query: service.SimulationSelect):
    return await heavy_response(request, query, "simulate")


class EvidenceEnvelope(Record):
    content_digest: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    human_review: Literal["pending_simulated_review"]
    payload: dict
    summary: str


@app.post("/api/reports", response_model=EvidenceEnvelope,
          responses={200: {"content": {"text/plain": {"schema": {"type": "string"}}}}})
async def reports(request: Request, query: service.ReportSelect):
    return await heavy_response(request, query, "reports")
