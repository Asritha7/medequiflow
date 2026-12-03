import { expect, it, vi } from "vitest";
import { ApiClient } from "../api/client";
import type { PlanResult, ProfileInfo, RequiredView } from "../api/types";
import { Workspace } from "./decision";

const signature: ProfileInfo = { profile: "signature", revision: "rev", origin: "2026-12-01", demand_source: "authored_demo",
  assumptions: "Test", required_cases: [], exploratory_ids: ["closed"] };
const development: ProfileInfo = { ...signature, profile: "development", demand_source: "forecast" };
const context = { profile: signature.profile, revision: signature.revision, origin: signature.origin, demand_source: signature.demand_source,
  synthetic: true as const, seed: 1, snapshot_hash: "a".repeat(64) };
const ref = { profile: signature.profile, revision: signature.revision, decision_digest: "b".repeat(64) };
const plan: PlanResult = { context, status: "no_transfer", reason: "Test", allocations: [], plan_ref: ref, continuation_reason: null, baseline: null,
  returned: null, solver: { source: "producer", solver_status: "OPTIMAL", solver_version: "test", workers: 1, solver_seed: 1, budget_seconds: 5,
    runtime_seconds: 0, best_bound: null, stages: [], incomplete_stages: [], lexicographic_optimal: true } };
const required: RequiredView = { status: "abstained", reasons: [], baseline: null, candidate: null, daily: [] };
const validation = { context, required, human_review: "pending_simulated_review", dispatch_authorized: false };
async function setup() {
  const send = vi.fn<typeof fetch>().mockResolvedValueOnce(Response.json({ synthetic: true, items: [development, signature] }));
  const store = new Workspace(new ApiClient(send));
  await store.refresh("catalogue");
  return { store, send };
}
function pending() {
  let resolve!: (v: Response) => void;
  const promise = new Promise<Response>(r => { resolve = r; });
  return { promise, resolve };
}

it("invalidates an in-flight solve on profile change, even when the transport resolves late", async () => {
  const { store, send } = await setup();
  const delayed = pending(); send.mockReturnValueOnce(delayed.promise);
  const stale = store.optimize();
  store.select(development);
  expect(send.mock.calls[1][1]?.signal?.aborted).toBe(true);
  delayed.resolve(Response.json(plan));
  await expect(stale).rejects.toMatchObject({ code: "cancelled" });
  expect(store.snapshot()).toMatchObject({ selected: development, plan: null, context: null, error: null });
});
it("discards an older inventory page and preserves the newer snapshot", async () => {
  const { store, send } = await setup();
  const delayed = pending();
  const page = { context, items: [], total: 0, next_offset: null };
  send.mockReturnValueOnce(delayed.promise).mockResolvedValueOnce(Response.json(page));
  const first = store.inventory({ offset: 1 });
  await store.inventory({ offset: 0 });
  delayed.resolve(Response.json(page));
  await expect(first).rejects.toMatchObject({ code: "cancelled" });
  expect(store.snapshot().context).toEqual(context);
});
it("binds independent and exploratory assessments to the exact current reference and clears them on re-solve", async () => {
  const { store, send } = await setup();
  send.mockResolvedValueOnce(Response.json(plan)); await store.optimize();
  expect(() => store.validate({ ...ref, decision_digest: "c".repeat(64) })).toThrow();
  expect(() => store.validate({ ...ref, profile: "development" })).toThrow();
  expect(() => store.simulate(ref, "unknown")).toThrow();
  send.mockResolvedValueOnce(Response.json(validation)); await store.validate(ref);
  send.mockResolvedValueOnce(Response.json({ ...validation, exploratory: [{ id: "closed", status: "blocked", daily: null, blocked: [],
    reasons: [], baseline_unmet_units: 0, candidate_unmet_units: null }], reasons: [], review_required: true, incomplete: false }));
  await store.simulate(ref, "closed");
  expect(store.snapshot().assessment).toEqual({ ref, data: required });
  expect(store.snapshot().simulation?.data.exploratory[0].candidate_unmet_units).toBeNull();
  send.mockResolvedValueOnce(Response.json({ ...plan, plan_ref: null, continuation_reason: "Incomplete", solver: { ...plan.solver, incomplete_stages: ["cost"] } }));
  const next = store.optimize();
  expect(store.snapshot()).toMatchObject({ assessment: null, simulation: null, plan: null });
  await next;
  expect(() => store.validate(ref)).toThrow();
});
it("rejects a supplied continuation on an incomplete solve and clears a conflicting decision", async () => {
  const { store, send } = await setup();
  send.mockResolvedValueOnce(Response.json({ ...plan, solver: { ...plan.solver, incomplete_stages: ["cost"] } }));
  await expect(store.optimize()).rejects.toMatchObject({ code: "invalid_response" });
  send.mockResolvedValueOnce(Response.json(plan)); await store.optimize();
  send.mockResolvedValueOnce(Response.json({ error: { code: "decision_conflict", message: "Changed.", field: null, retryable: false } }, { status: 409 }));
  await expect(store.validate(ref)).rejects.toMatchObject({ code: "decision_conflict" });
  expect(store.snapshot().plan).toBeNull();
});

it("keeps the original reference across failed verification, manual retry and rejection", async () => {
  const {store,send}=await setup();
  send.mockResolvedValueOnce(Response.json(plan));
  const fixed=(await store.optimize()).plan_ref!;
  expect(store.snapshot().assessment).toBeNull();
  send.mockRejectedValueOnce(new TypeError("offline"));
  await expect(store.validate(fixed)).rejects.toMatchObject({code:"transport"});
  expect(store.snapshot().plan?.plan_ref).toBe(fixed);
  send.mockResolvedValueOnce(Response.json({...validation,required:{...required,status:"rejected"}}));
  await store.validate(fixed);
  expect(JSON.parse(String(send.mock.lastCall?.[1]?.body))).toEqual({plan_ref:fixed});
  expect(store.snapshot().assessment?.ref).toBe(fixed);
  expect(store.snapshot().assessment?.data.status).toBe("rejected");
  expect(store.snapshot().error).toBeNull();
});

it("discards a late verification after changing profiles and blocks overlapping heavy operations", async () => {
  const {store,send}=await setup();
  send.mockResolvedValueOnce(Response.json(plan));
  const fixed=(await store.optimize()).plan_ref!;
  const delayed=pending();send.mockReturnValueOnce(delayed.promise);
  const check=store.validate(fixed);
  await expect(store.optimize()).rejects.toMatchObject({code:"busy"});
  store.select(development);
  delayed.resolve(Response.json(validation));
  await expect(check).rejects.toMatchObject({code:"cancelled"});
  expect(store.snapshot()).toMatchObject({selected:development,plan:null,assessment:null,pending:null});
});

it("withholds a positive assessment when matched evidence is absent", async () => {
  const {store,send}=await setup();
  send.mockResolvedValueOnce(Response.json(plan));
  const fixed=(await store.optimize()).plan_ref!;
  send.mockResolvedValueOnce(Response.json({...validation,required:{...required,status:"passed_modeled_checks"}}));
  await expect(store.validate(fixed)).rejects.toMatchObject({code:"invalid_response"});
  expect(store.snapshot().assessment).toBeNull();
});

const day = { facility: "A", sku: "T", day: "2026-12-01", demand: 2, served: 1, unmet: 1, usable: 0, reserve_shortfall: 2 };
const matched = { baseline: day, candidate: day, donor: false, recipient: true, incremental_unmet: 0,
  incremental_reserve: 0, baseline_expiry: 0, candidate_expiry: 0 };
const outcome = { id: "closed", status: "risk", reasons: [], blocked: [], daily: [matched],
  baseline_unmet_units: 1, candidate_unmet_units: 1 };
const simulation = { ...validation, exploratory: [outcome], reasons: [], review_required: true, incomplete: false };

it.each([
  { ...outcome, daily: [{ ...matched, candidate: { ...day, day: "2026-12-02" } }] },
  { ...outcome, daily: [matched, matched] },
  { ...outcome, baseline_unmet_units: 9 },
  { ...outcome, status: "blocked" },
  { ...outcome, id: "unexpected" },
])("rejects inconsistent exploratory evidence without replacing the required assessment", async bad => {
  const { store, send } = await setup();
  send.mockResolvedValueOnce(Response.json(plan)); await store.optimize();
  send.mockResolvedValueOnce(Response.json(validation)); await store.validate(ref);
  const original = store.snapshot().assessment;
  send.mockResolvedValueOnce(Response.json({ ...simulation, exploratory: [bad] }));
  await expect(store.simulate(ref, "closed")).rejects.toMatchObject({ code: "invalid_response" });
  expect(store.snapshot().simulation).toBeNull();
  expect(store.snapshot().assessment).toBe(original);
});

it("cancels an old exploration on scope change and retries the fixed reference with full-suite omission", async () => {
  const { store, send } = await setup();
  send.mockResolvedValueOnce(Response.json(plan)); const fixed = (await store.optimize()).plan_ref!;
  const delayed = pending(); send.mockReturnValueOnce(delayed.promise);
  const first = store.simulate(fixed, "closed");
  expect(JSON.parse(String(send.mock.lastCall?.[1]?.body))).toEqual({ plan_ref: fixed, challenge_id: "closed" });
  store.clearExploration();
  delayed.resolve(Response.json(simulation));
  await expect(first).rejects.toMatchObject({ code: "cancelled" });
  expect(store.snapshot().simulation).toBeNull();
  send.mockRejectedValueOnce(new TypeError("offline"));
  await expect(store.simulate(fixed)).rejects.toMatchObject({ code: "transport" });
  send.mockResolvedValueOnce(Response.json(simulation)); await store.simulate(fixed);
  expect(JSON.parse(String(send.mock.lastCall?.[1]?.body))).toEqual({ plan_ref: fixed });
  expect(store.snapshot().simulation?.ref).toBe(fixed);
  expect(store.snapshot().plan?.allocations).toEqual([]);
});

it("discards a stale simulation reference and its dependent evidence on conflict", async () => {
  const { store, send } = await setup();
  send.mockResolvedValueOnce(Response.json(plan)); await store.optimize();
  send.mockResolvedValueOnce(Response.json({error:{code:"decision_conflict",message:"Decision changed.",field:null,retryable:false}},{status:409}));
  await expect(store.simulate(ref)).rejects.toMatchObject({code:"decision_conflict"});
  expect(store.snapshot()).toMatchObject({plan:null,simulation:null,assessment:null,pending:null});
});

const summaryFor = (scope: string) => "Synthetic assessment "+context.origin+" through 2026-12-07 across 1 facilities and 1 SKU ("+
  context.demand_source+").\nRequired decision no_transfer. Overall disposition review_required. Simulated review pending.\nExploratory "+scope+" (blocked) — candidate unavailable.";
const summaryResponse = (scope:string) => new Response(summaryFor(scope),{headers:{"content-type":"text/plain"}});

it("binds verified summaries to the exact request and clears report scope without discarding the decision",async()=>{
  const {store,send}=await setup();
  send.mockResolvedValueOnce(Response.json(plan));const fixed=(await store.optimize()).plan_ref!;
  send.mockResolvedValueOnce(summaryResponse("closed"));await store.reports(fixed,"summary","closed");
  expect(store.snapshot().report?.ref).toBe(fixed);
  expect(JSON.parse(String(send.mock.lastCall?.[1]?.body))).toEqual({plan_ref:fixed,challenge_id:"closed",format:"summary"});
  expect(await store.snapshot().report?.data.file.text()).toBe(summaryFor("closed"));
  store.clearReport();expect(store.snapshot().report).toBeNull();expect(store.snapshot().plan?.plan_ref).toBe(fixed);
  send.mockResolvedValueOnce(summaryResponse("different"));
  await expect(store.reports(fixed,"summary","closed")).rejects.toMatchObject({code:"invalid_response"});
  expect(store.snapshot().report).toBeNull();
});
it("retains an existing same-scope verified summary after JSON fails and releases it on profile change",async()=>{
  const {store,send}=await setup();
  send.mockResolvedValueOnce(Response.json(plan));const fixed=(await store.optimize()).plan_ref!;
  send.mockResolvedValueOnce(summaryResponse("closed"));await store.reports(fixed,"summary");
  const summary=store.snapshot().report;
  send.mockResolvedValueOnce(Response.json({error:{code:"output_limit",message:"Too large.",field:null,retryable:false}},{status:500}));
  await expect(store.reports(fixed,"json")).rejects.toMatchObject({code:"output_limit"});
  expect(store.snapshot().report).toBe(summary);
  store.select(development);expect(store.snapshot().report).toBeNull();
});
it("discards a late export after a scope change or profile switch",async()=>{
  const {store,send}=await setup();
  send.mockResolvedValueOnce(Response.json(plan));const fixed=(await store.optimize()).plan_ref!;
  for(const change of [()=>store.clearReport(),()=>store.select(development)]){
    const delayed=pending();send.mockReturnValueOnce(delayed.promise);
    const run=store.reports(fixed,"summary","closed");change();delayed.resolve(summaryResponse("closed"));
    await expect(run).rejects.toMatchObject({code:"cancelled"});
    expect(store.snapshot().report).toBeNull();
  }
});

it("rejects a digest-consistent JSON packet for a different fixed allocation", async()=>{
  const {store,send}=await setup();
  send.mockResolvedValueOnce(Response.json(plan));await store.optimize();
  const allocation={source:"A",destination:"B",sku:"T",batch:"L",units:1,dispatch:context.origin,arrivals:{base:context.origin},physical_upper_bound:1,trip_cost_minor_units:1};
  const payload=JSON.stringify({schema_version:"continuityproof-evidence-v1",snapshot_digest:context.snapshot_hash,
    required:{decision:"no_transfer",checks_performed:[],reasons:[]},decision:{allocations:[allocation]},
    exploratory:[{id:"closed",status:"blocked",reasons:[]}],status:"review_required",original_request_digest:context.snapshot_hash,
    decision_digest:context.snapshot_hash,suite_reasons:[],limitations:[]});
  const hash=Buffer.from(await crypto.subtle.digest("SHA-256",new TextEncoder().encode(payload))).toString("hex");
  const packet='{"content_digest":"'+hash+'","human_review":"pending_simulated_review","payload":'+payload+',"summary":'+JSON.stringify(summaryFor("closed"))+'}';
  send.mockResolvedValueOnce(new Response(packet,{headers:{"content-type":"application/json"}}));
  await expect(store.reports(ref,"json","closed")).rejects.toMatchObject({code:"invalid_response"});
  expect(store.snapshot().report).toBeNull();expect(store.snapshot().plan?.plan_ref).toEqual(ref);
});
