import * as wire from "./types";
import { choice, id, invalid, range, type Reader } from "./readers";

export const responseLimit = 4 * 1024 * 1024;
const developmentExportLimit = "Full development JSON exceeds 4 MiB. Request the complete verified summary.";
export class ApiError extends Error {
  constructor(readonly code: string, message: string, readonly status = 0,
    readonly field: string | null = null, readonly retryable = false, readonly retryAt = 0) {
    super(message);
  }
}

function selector(scope: wire.Selector) {
  return { profile: choice("signature", "development")(scope.profile), revision: id(scope.revision) };
}

function scoped<T extends { context: wire.Context }>(scope: wire.Selector, reader: Reader<T>): Reader<T> {
  return raw => {
    const value = reader(raw);
    const ctx = value.context;
    if (ctx.profile !== scope.profile || ctx.revision !== scope.revision ||
        ctx.demand_source !== (ctx.profile === "signature" ? "authored_demo" : "forecast")) invalid();
    return value;
  };
}

async function boundedBody(response: Response) {
  const declared = response.headers.get("content-length");
  if (declared !== null && (!/^\d+$/.test(declared) || Number(declared) > responseLimit))
    throw new ApiError("output_limit", "Response exceeds the delivery limit or has an invalid length.");
  if (!response.body) throw new ApiError("invalid_response", "Missing response body.", response.status);
  const reader = response.body.getReader();
  const chunks: Uint8Array<ArrayBufferLike>[] = [];
  let count = 0;
  try {
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      count += value.byteLength;
      if (count > responseLimit) throw new ApiError("output_limit", "Response exceeds 4 MiB.");
      chunks.push(value);
    }
  } finally { reader.releaseLock(); }
  if (declared !== null && (!response.headers.has("content-encoding") || response.headers.get("content-encoding") === "identity")
      && Number(declared) !== count) invalid();
  const bytes = new Uint8Array(count);
  let offset = 0;
  for (const chunk of chunks) { bytes.set(chunk, offset); offset += chunk.length; }
  return bytes;
}

type Body = { text: string; bytes: Uint8Array<ArrayBuffer>; media: string };
function json<T>(read: Reader<T>) {
  return ({ text, media }: Body) => {
    if (media !== "application/json") invalid();
    return read(JSON.parse(text));
  };
}
export type Evidence =
  | { format: "summary"; summary: string; file: Blob }
  | { format: "json"; envelope: wire.EvidenceEnvelope; file: Blob };

async function evidence(body: Body, format: wire.ReportRequest["format"]): Promise<Evidence> {
  const { text, bytes, media } = body;
  const file = new Blob([bytes], { type: media });
  if (format === "summary") {
    if (media !== "text/plain" || !text.startsWith("Synthetic assessment ") || !text.includes("Simulated review pending.")) invalid();
    return { format, summary: text, file };
  }
  const envelope = json(wire.EvidenceEnvelope)(body);
  if (envelope.payload.schema_version !== "continuityproof-evidence-v1") invalid();
  // Hash the original canonical payload substring. JS reserialization can change numeric tokens.
  const prefix = '{"content_digest":"' + envelope.content_digest + '","human_review":"pending_simulated_review","payload":';
  const end = text.lastIndexOf(',"summary":');
  if (!text.startsWith(prefix) || end <= prefix.length) invalid();
  const hash = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text.slice(prefix.length, end)));
  if (Array.from(new Uint8Array(hash), x => x.toString(16).padStart(2, "0")).join("") !== envelope.content_digest) invalid();
  return { format, envelope, file };
}

function delayUntil(header: string | null) {
  if (!header) return 0;
  if (/^\d+$/.test(header)) return Date.now() + Number(header) * 1000;
  return Date.parse(header) || 0;
}

export class ApiClient {
  private heavy = false;
  private reads = new Set<AbortController>();
  private retryAt = 0;
  constructor(private readonly transport: typeof fetch = globalThis.fetch.bind(globalThis)) {}

  private async request<T>(path: string, build: () => Record<string, unknown>, post: boolean,
    decode: (body: Body) => T | Promise<T>, signal?: AbortSignal): Promise<T> {
    if ((post && this.heavy) || (!post && this.reads.size >= 3) || this.retryAt > Date.now())
      throw new ApiError("busy", "Another request is active or the backend requested a retry delay.", 503, null, true, this.retryAt);
    let params: Record<string, unknown>;
    try { params = build(); } catch { throw new ApiError("invalid_request", "Invalid request selector."); }
    const query = new URLSearchParams();
    if (!post) for (const [k, v] of Object.entries(params)) query.set(k, String(v));
    const body = post ? JSON.stringify(params) : undefined;
    if (query.toString().length > 1024 || (body && new TextEncoder().encode(body).length > 4096))
      throw new ApiError("invalid_request", "Request exceeds the input limit.");
    const controller = new AbortController();
    if (post) this.heavy = true; else this.reads.add(controller);
    let timedOut = false;
    const abort = () => {
      controller.abort();
      this.reads.delete(controller);
    };
    const timer = setTimeout(() => { timedOut = true; abort(); }, post ? 35000 : 10000);
    signal?.addEventListener("abort", abort, { once: true });
    try {
      if (signal?.aborted) abort();
      controller.signal.throwIfAborted();
      const response = await this.transport("/api/" + path + (query.size ? "?" + query : ""), {
        method: post ? "POST" : "GET", headers: post ? { "Content-Type": "application/json" } : undefined,
        body, signal: controller.signal, cache: "no-store", redirect: "error"
      });
      controller.signal.throwIfAborted();
      const media = response.headers.get("content-type")?.split(";")[0].trim() ?? "";
      const retryAt = response.status === 503 ? delayUntil(response.headers.get("retry-after")) : 0;
      this.retryAt = Math.max(this.retryAt, retryAt);
      const bytes = await boundedBody(response);
      try {
        const text = new TextDecoder("utf-8", { fatal: true }).decode(bytes);
        const content = { text, media, bytes };
        if (response.status !== 200) {
          const { error } = json(wire.ErrorResponse)(content);
          throw new ApiError(error.code, error.message, response.status, error.field, error.retryable, retryAt);
        }
        const result = await decode(content);
        controller.signal.throwIfAborted();
        return result;
      } catch (e) {
        if (e instanceof ApiError) throw e;
        throw new ApiError("invalid_response", "Response does not match the API contract.", response.status);
      }
    } catch (e) {
      if (controller.signal.aborted) throw new ApiError(timedOut ? "timeout" : "cancelled", timedOut ? "Request timed out." : "Request cancelled.");
      if (e instanceof ApiError) throw e;
      throw new ApiError("transport", "Connection failed or the complete response could not be read.");
    } finally {
      abort();
      clearTimeout(timer);
      signal?.removeEventListener("abort", abort);
      if (post) this.heavy = false;
    }
  }

  health(signal?: AbortSignal) { return this.request("health", () => ({}), false, json(wire.Health), signal); }
  scenarios(signal?: AbortSignal) {
    return this.request("scenarios", () => ({}), false, json(raw => {
      const catalogue = wire.Catalogue(raw);
      if (catalogue.items.some(item => item.demand_source !== (item.profile === "signature" ? "authored_demo" : "forecast"))) invalid();
      return catalogue;
    }), signal);
  }
  facilities(q: wire.Selector, s?: AbortSignal) { return this.request("facilities", () => selector(q), false, json(scoped(q, wire.Facilities)), s); }
  medicines(q: wire.Selector, s?: AbortSignal) { return this.request("medicines", () => selector(q), false, json(scoped(q, wire.Medicines)), s); }
  benchmarks(q: wire.Selector, s?: AbortSignal) { return this.request("benchmarks", () => selector(q), false, json(scoped(q, wire.Benchmarks)), s); }
  inventory(q: wire.InventoryQuery, s?: AbortSignal) {
    return this.request("inventory", () => ({
      ...selector(q), ...optionalId("facility", q.facility), ...optionalId("sku", q.sku),
      ...(q.offset === undefined ? {} : { offset: range(0, 480)(q.offset) }),
      ...(q.limit === undefined ? {} : { limit: range(1, 200)(q.limit) })
    }), false, json(scoped(q, raw => {
      const page = wire.Inventory(raw);
      if (page.total < 0 || page.items.length > (q.limit ?? 100) || page.items.some(row =>
        (q.facility !== undefined && row.facility !== q.facility) || (q.sku !== undefined && row.sku !== q.sku))) invalid();
      return page;
    })), s);
  }
  forecast(q: wire.ForecastRequest, s?: AbortSignal) {
    return this.request("forecast", () => ({
      ...selector(q), facility: id(q.facility), sku: id(q.sku), ...optionalId("destination", q.destination)
    }), true, json(scoped(q, raw => {
      const r = wire.ForecastResult(raw);
      if ([r.estimate, ...r.projections].some(row => row.facility !== q.facility || row.sku !== q.sku) ||
        (r.envelope && (r.envelope.destination !== q.destination || r.envelope.facility !== q.facility || r.envelope.sku !== q.sku))) invalid();
      return r;
    })), s);
  }
  optimize(q: wire.Selector, s?: AbortSignal) {
    return this.request("optimize", () => selector(q), true, json(scoped(q, raw => {
      const p = wire.PlanResult(raw);
      if (p.plan_ref && (p.plan_ref.profile !== q.profile || p.plan_ref.revision !== q.revision || p.solver.solver_status !== "OPTIMAL" ||
        !p.solver.lexicographic_optimal || p.solver.incomplete_stages.length || !["candidate_unvalidated","no_transfer"].includes(p.status))) invalid();
      if (p.status === "no_transfer" && p.allocations.length) invalid();
      if ((p.plan_ref === null) !== (p.continuation_reason !== null)) invalid();
      return p;
    })), s);
  }
  validate(q: wire.ValidationRequest, s?: AbortSignal) {
    return this.request("validate", () => ({ plan_ref: wire.PlanRef(q.plan_ref) }), true, json(scoped(q.plan_ref, wire.ValidationResult)), s);
  }
  simulate(q: wire.SimulationRequest, s?: AbortSignal) {
    return this.request("simulate", () => ({ plan_ref: wire.PlanRef(q.plan_ref), ...optionalId("challenge_id", q.challenge_id) }),
      true, json(scoped(q.plan_ref, wire.SimulationResult)), s);
  }
  async reports(q: wire.ReportRequest, s?: AbortSignal) {
    try {
      return await this.request("reports", () => ({ plan_ref: wire.PlanRef(q.plan_ref), format: choice("json","summary")(q.format),
        ...optionalId("challenge_id", q.challenge_id) }), true, body => evidence(body, q.format), s);
    } catch (e) {
      if (e instanceof ApiError && e.code === "output_limit" && q.plan_ref.profile === "development" && q.format === "json" && q.challenge_id === undefined)
        throw new ApiError(e.code, developmentExportLimit, e.status, e.field, e.retryable, e.retryAt);
      throw e;
    }
  }
}

function optionalId(key: string, value?: string) {
  return value === undefined ? {} : { [key]: id(value) };
}
