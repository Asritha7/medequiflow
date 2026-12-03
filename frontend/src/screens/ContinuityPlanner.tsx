import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError } from "../api/client";
import type { Envelope, Facility, ProfileInfo, SKU } from "../api/types";
import { Badge, Button, SelectField, SharedStatus, Skeleton } from "../components";
import { Recovery } from "../ConnectionControls";
import { useWorkspace } from "../state/context";
import { useRead } from "../state/useRead";
import { Assessment, Candidate, Ledger } from "./PlannerEvidence";
import { EnvelopePanel } from "./ShortageRadar";
import "./planner.css";

export function ContinuityPlanner() {
  const { state: { selected, catalogue } } = useWorkspace();
  if (catalogue.status === "loading") return <Skeleton label="Discovering planning scope" />;
  if (!selected) return <SharedStatus kind="unavailable" detail="Select an available synthetic profile revision." />;
  return <Planner key={selected.profile + "/" + selected.revision} profile={selected} />;
}

function Planner({ profile }: { profile: ProfileInfo }) {
  const { workspace, state: { plan, assessment, pending } } = useWorkspace();
  const load = useCallback(async () => {
    const [sites, medicines] = await Promise.all([workspace.facilities(), workspace.medicines()]);
    return { sites: sites.items, medicines: medicines.items };
  }, [workspace]);
  const catalog = useRead(load);
  const [failure, setFailure] = useState<{ error: ApiError; retry: () => void } | null>(null);
  const [notice, setNotice] = useState("");
  const [stockOpen, setStockOpen] = useState(false);
  const generation = useRef(0);
  const errorBox = useRef<HTMLDivElement>(null);
  useEffect(() => () => { generation.current++; }, []);
  useEffect(() => { if (failure) errorBox.current?.focus(); }, [failure]);
  const ref = plan?.plan_ref;
  const checked = assessment?.ref === ref ? assessment?.data : null;
  const eligible = ref && (checked?.status === "passed_modeled_checks" || checked?.status === "no_transfer");
  const cases = profile.required_cases.map(c => c.id);
  async function run(action: () => Promise<unknown>) {
    const owner = ++generation.current;
    setFailure(null); setNotice("");
    try { await action(); } catch (cause) {
      if (owner !== generation.current) return;
      const error = cause instanceof ApiError ? cause : new ApiError("unavailable", "Operation unavailable.");
      setFailure({
        error, retry: () => {
          if (error.code === "decision_conflict") void run(() => workspace.optimize());
          else if (error.status === 404) void workspace.refresh("catalogue"); else void run(action);
        }
      });
    }
  }
  const busy = !!pending || !!failure;
  const ready = catalog.state.status === "ready";
  return <div className="planner radar"><section className="planner-hero radar-panel">
    <div className="planner-heading"><h2>ContinuityProof</h2><Badge>Simulated review pending</Badge></div>
    <p>Does the proposed movement shift the shortage?</p>
    <div className="scope-strip"><div><small>Planning scope</small><strong>{profile.profile} · {profile.revision}</strong></div>
      <div><small>Required cases</small><strong>{cases.join(" / ")}</strong></div><div><small>Demand source</small><strong>{profile.demand_source === "forecast" ? "Operational forecast" : "Authored loads"}</strong></div></div>
    <p>{profile.assumptions} The solver uses the full registered scope.</p>
    <ol className="plan-steps"><li><Button disabled={busy || !ready} onClick={() => void run(() => workspace.optimize())}>{plan ? "Generate new candidate" : "Generate candidate"}</Button></li>
      <li><Button disabled={busy || !ref} onClick={() => { if (ref) void run(() => workspace.validate(ref)); }}>Check this decision</Button></li>
      <li>{eligible && !busy ? <a className="radar-link" href="#/scenario-laboratory">Examine residual risk →</a> : <span>Examine residual risk</span>}</li></ol>
    <div aria-live="polite">{pending && <div className="planner-controls"><Skeleton label={pending + " · " + profile.profile + " / " + profile.revision} /><Button onClick={() => { generation.current++; workspace.cancelHeavy(); setNotice("Request cancelled."); }}>Cancel</Button></div>}
      {notice}{plan && !pending && <p>{plan.continuation_reason ?? (checked ? "Independent assessment returned." : "Awaiting independent verification.")}</p>}</div>
    {ref && <details><summary>Decision reference · {ref.decision_digest.slice(0, 12)}</summary><code>{ref.profile} / {ref.revision} / {ref.decision_digest}</code></details>}
    {failure && <div ref={errorBox} tabIndex={-1}><Recovery error={failure.error} retry={failure.retry} />
      {[400, 413, 415, 422].includes(failure.error.status) && <Button onClick={() => void workspace.refresh("catalogue")}>Reset to registered profiles</Button>}
      {failure.error.code === "delivery_unavailable" && <p>Start the backend from backend/ with <code>uv run --locked uvicorn medequiflow.api:app --host 127.0.0.1 --loop asyncio --http medequiflow.api:DeliveryProtocol</code></p>}</div>}
    <small>Synthetic modeled outcomes · No real dispatch authority</small>
  </section>
    {catalog.state.status === "loading" && <Skeleton label="Loading planning catalogues" />}
    {catalog.state.status === "error" && <Recovery error={catalog.state.error} retry={catalog.retry} />}
    {checked && plan && <Assessment key={ref?.decision_digest} value={checked} plan={plan} cases={cases} />}
    {plan && catalog.state.status === "ready" && <Candidate plan={plan} medicines={catalog.state.data.medicines} />}
    <details className="radar-panel" onToggle={e => { if (e.currentTarget.open) setStockOpen(true); }}><summary>Opening stock and route envelope</summary>
      {profile.demand_source === "authored_demo" ? <p>Signature uses authored loads. The shipment schedule identifies the selected opening batches. A forecast envelope is unavailable.</p> :
        stockOpen && catalog.state.status === "ready" && <Stock sites={catalog.state.data.sites} medicines={catalog.state.data.medicines} disabled={busy} run={run} />}</details>
  </div>;
}

function Stock({ sites, medicines, disabled, run }: { sites: readonly Facility[]; medicines: readonly SKU[]; disabled: boolean; run: (action: () => Promise<unknown>) => Promise<void> }) {
  const { workspace, state: { radarPair } } = useWorkspace();
  const [facility, setFacility] = useState(sites.find(f => f.id === radarPair?.facility)?.id ?? sites[0]?.id);
  const [sku, setSku] = useState(medicines.find(m => m.id === radarPair?.sku)?.id ?? medicines[0]?.id);
  const [destination, setDestination] = useState("");
  const [envelope, setEnvelope] = useState<Envelope | null | undefined>();
  const read = useCallback(() => workspace.inventory({ facility, sku, limit: 200 }), [workspace, facility, sku]);
  const { state, retry } = useRead(read);
  return <><div className="planner-controls"><SelectField label="Opening facility" disabled={disabled} value={facility} onChange={e => { setFacility(e.target.value); setDestination(""); setEnvelope(undefined); }}>
    {sites.map(f => <option key={f.id} value={f.id}>{f.id} · {f.name}</option>)}</SelectField>
    <SelectField label="Opening SKU" disabled={disabled} value={sku} onChange={e => { setSku(e.target.value); setEnvelope(undefined); }}>{medicines.map(m => <option key={m.id} value={m.id}>{m.id} · {m.name}</option>)}</SelectField>
    <SelectField label="Envelope destination" disabled={disabled} value={destination} onChange={e => { setDestination(e.target.value); setEnvelope(undefined); }}>
      <option value="">Select destination</option>{sites.filter(f => f.id !== facility).map(f => <option key={f.id}>{f.id}</option>)}</SelectField></div>
    {state.status === "ready" ? <Ledger caption="Dated physical opening stock" columns={["Batch", "Quantity (tablets)", "As of", "Expiry", "Status"]} rows={state.data.items.map(r => [r.batch, r.quantity, r.as_of, r.expiry, r.status])} /> :
      state.status === "error" ? <Recovery error={state.error} retry={retry} /> : <Skeleton label="Loading opening lots" />}
    <Button disabled={disabled || !destination} onClick={() => void run(async () => { setEnvelope(undefined); const result = await workspace.forecast({ facility, sku, destination }); setEnvelope(result.envelope); })}>Assess route envelope</Button>
    {envelope === null && <p>Route envelope unavailable.</p>}{envelope && <EnvelopePanel envelope={envelope} unit="tablet" />}</>;
}
