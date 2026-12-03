import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiClient, responseLimit } from "./client";
import type { PlanRef, Selector } from "./types";

const scope: Selector = { profile: "signature", revision: "rev-1" };
const ref: PlanRef = { ...scope, decision_digest: "1".repeat(64) };
const context = { ...scope, snapshot_hash: "2".repeat(64), origin: "2026-12-01", seed: 1, synthetic: true, demand_source: "authored_demo" };
const emptyPage = { context, items: [], total: 0, next_offset: null };
const error = { error: { code: "busy", field: null, retryable: true, message: "Heavy request active." } };
const summary = "Synthetic assessment for the test. Simulated review pending.";
afterEach(() => vi.useRealTimers());

describe("wire boundary", () => {
  it("constructs relative GETs with no body, preserving zero and omitting unused selectors", async () => {
    const send = vi.fn<typeof fetch>().mockResolvedValue(Response.json(emptyPage));
    const client = new ApiClient(send);
    expect(await client.inventory({ ...scope, offset: 0, limit: 1 })).toEqual(emptyPage);
    expect(send.mock.calls[0][0]).toBe("/api/inventory?profile=signature&revision=rev-1&offset=0&limit=1");
    expect(send.mock.calls[0][1]?.body).toBeUndefined();
    await expect(client.inventory({ ...scope, offset: 481 })).rejects.toMatchObject({ code: "invalid_request" });
    expect(send).toHaveBeenCalledTimes(1);
  });
  it.each([
    { ...emptyPage, next_offset: "0" }, { ...emptyPage, total: 2 ** 53 },
    { ...emptyPage, next_offset: undefined }, { ...emptyPage, context: { ...context, revision: "old" } },
    { ...emptyPage, context: { ...context, origin: "2026-02-31" } }, { ...emptyPage, items: [{ quantity: null }] }
  ])("rejects malformed or mismatched inventory", async page => {
    const client = new ApiClient(async () => Response.json(page));
    await expect(client.inventory(scope)).rejects.toMatchObject({ code: "invalid_response" });
  });
  it("sends only the exact continuation, scope and requested format", async () => {
    const send = vi.fn<typeof fetch>().mockImplementation(async () => new Response(summary, { headers: { "content-type": "text/plain" } }));
    const client = new ApiClient(send);
    for (const challenge_id of [undefined, "closed"]) {
      const result = await client.reports({ plan_ref: ref, format: "summary", challenge_id });
      expect(await result.file.text()).toBe(summary);
    }
    const bodies = send.mock.calls.map(([, init]) => JSON.parse(String(init?.body)));
    expect(bodies).toEqual([{ plan_ref: ref, format: "summary" }, { plan_ref: ref, challenge_id: "closed", format: "summary" }]);
  });
  it("keeps a heavy slot through body delivery and releases it for the next explicit request", async () => {
    let finish!: () => void;
    const send = vi.fn<typeof fetch>().mockImplementation(async () => new Response(new ReadableStream({
      start(controller) { finish = () => { controller.enqueue(new TextEncoder().encode(summary)); controller.close(); }; }
    }), { headers: { "content-type": "text/plain" } }));
    const client = new ApiClient(send);
    const first = client.reports({ plan_ref: ref, format: "summary" });
    await expect(client.optimize(scope)).rejects.toMatchObject({ code: "busy" });
    expect(send).toHaveBeenCalledTimes(1);
    finish(); await first;
    const second = client.reports({ plan_ref: ref, format: "summary" });
    finish(); await second;
    expect(send).toHaveBeenCalledTimes(2);
  });
  it("preserves server status, Retry-After and JSON errors on a text export without automatic retries", async () => {
    vi.useFakeTimers();
    const send = vi.fn<typeof fetch>().mockImplementation(async () => Response.json(error, { status: 503, headers: { "retry-after": "2" } }));
    const client = new ApiClient(send);
    await expect(client.reports({ plan_ref: ref, format: "summary" })).rejects.toMatchObject({ ...error.error, status: 503, retryAt: Date.now() + 2000 });
    await expect(client.optimize(scope)).rejects.toMatchObject({ code: "busy" });
    await vi.advanceTimersByTimeAsync(2100);
    expect(send).toHaveBeenCalledTimes(1);
    await expect(client.optimize(scope)).rejects.toMatchObject({ status: 503 });
    expect(send).toHaveBeenCalledTimes(2);
  });
  it("distinguishes timeout, explicit abort and network failure", async () => {
    vi.useFakeTimers();
    const send: typeof fetch = (_, init) => new Promise((_, reject) => init?.signal?.addEventListener("abort", () => reject(Error())));
    const client = new ApiClient(send);
    const timed = expect(client.health()).rejects.toMatchObject({ code: "timeout" });
    await vi.advanceTimersByTimeAsync(10000); await timed;
    const controller = new AbortController();
    const cancelled = client.optimize(scope, controller.signal);
    controller.abort();
    await expect(cancelled).rejects.toMatchObject({ code: "cancelled" });
    await expect(new ApiClient(async () => { throw Error(); }).health()).rejects.toMatchObject({ code: "transport" });
  });
  it("rejects oversized streamed and truncated evidence, and typed development export limits", async () => {
    const send = vi.fn<typeof fetch>()
      .mockResolvedValueOnce(new Response(new Uint8Array(responseLimit + 1)))
      .mockResolvedValueOnce(new Response(summary, { headers: { "content-length": "999", "content-type": "text/plain" } }))
      .mockResolvedValueOnce(Response.json({ error: { ...error.error, code: "output_limit", retryable: false } }, { status: 500 }));
    const client = new ApiClient(send);
    for (const code of ["output_limit","transport","output_limit"])
      await expect(client.reports({ plan_ref: ref, format: "json" })).rejects.toMatchObject({ code });
    expect(send).toHaveBeenCalledTimes(3);
  });
  it("preserves canonical numeric bytes and rejects digest mismatch", async () => {
    const payload = '{"schema_version":"continuityproof-evidence-v1","value":1.00}';
    const hash = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(payload));
    const digest = Buffer.from(hash).toString("hex");
    const packet = '{"content_digest":"' + digest + '","human_review":"pending_simulated_review","payload":' + payload + ',"summary":"summary"}';
    for (const changed of [false, true]) {
      const client = new ApiClient(async () => new Response(changed ? packet.replace("1.00","2.00") : packet, { headers: { "content-type": "application/json" } }));
      const result = client.reports({ plan_ref: ref, format: "json" });
      if (changed) await expect(result).rejects.toMatchObject({ code: "invalid_response" });
      else expect(await (await result).file.text()).toBe(packet);
    }
  });
});

it("invokes the native browser fetch with the global receiver", async () => {
  vi.stubGlobal("fetch", function (this: unknown) {
    if (this !== globalThis) throw new TypeError("Illegal invocation");
    return Promise.resolve(Response.json({ status: "ok", api_version: "v1", synthetic: true }));
  });
  try { expect((await new ApiClient().health()).status).toBe("ok"); }
  finally { vi.unstubAllGlobals(); }
});

it("admits new profile reads immediately after cancellation and ignores stale backoff", async () => {
  let release!: (response: Response) => void;
  const slow = new Promise<Response>(resolve => { release = resolve; });
  const send = vi.fn<typeof fetch>().mockReturnValueOnce(slow).mockReturnValueOnce(slow).mockReturnValueOnce(slow)
    .mockImplementation(async () => Response.json({ status: "ok", api_version: "v1", synthetic: true }));
  const api = new ApiClient(send);
  const owner = new AbortController();
  const reads = Promise.allSettled(Array.from({length:3}, () => api.health(owner.signal)));
  await expect(api.health()).rejects.toMatchObject({code:"busy"});
  owner.abort();
  await expect(api.health()).resolves.toMatchObject({status:"ok"});
  release(Response.json(error,{status:503,headers:{"Retry-After":"20"}}));
  expect((await reads).every(result => result.status==="rejected" && result.reason.code==="cancelled")).toBe(true);
  await expect(api.health()).resolves.toMatchObject({status:"ok"});
});
