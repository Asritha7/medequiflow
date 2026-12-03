import { useEffect, useRef, useState } from "react";
import { CartesianGrid, Line, LineChart, ResponsiveContainer, XAxis, YAxis } from "recharts";
import type { Allocation, ChallengeView, Finding, PlanRef, ProfileInfo, RequiredView, RiskDayView, SimulationResult } from "../api/types";
import { Recovery } from "../ConnectionControls";
import { Badge, Button, SelectField, Skeleton } from "../components";
import { useWorkspace } from "../state/context";
import { Ledger } from "./PlannerEvidence";
import "./radar.css";
import "./planner.css";

const plannerLink = <a className="radar-link" href="#/continuity-planner">Open Continuity Planner →</a>;
const names: Record<string, string> = {
  combined: "Combined disruption", transport: "Transport delay", expiry: "Earlier batch expiry",
  receipt: "Receipt delay", surge: "Demand surge", closed: "Route closure", stale: "Stale inventory"
};
const label = (id: string) => names[id] ?? id;
export const requiredLabels = {
  passed_modeled_checks: "Passed required modeled checks", no_transfer: "Assessed no-transfer decision",
  abstained: "Insufficient evidence", rejected: "Rejected"
};
const tone = (status: ChallengeView["status"]) =>
  status === "rejected" ? "danger" : status === "evaluated" ? "neutral" : "warning";

export function Findings({ title, findings }: { title: string; findings: readonly Finding[] }) {
  if (!findings.length) return null;
  return <details><summary>{title} ({findings.length})</summary>
    <Ledger caption={title} columns={["Finding", "Metric", "Observed", "Expected", "Case", "Facility", "SKU", "Date", "Batch"]}
      rows={findings.map(f => [f.code, f.metric, f.observed, f.expected, f.case, f.facility, f.sku, f.day, f.batch])} />
  </details>;
}

export function ScenarioLaboratory() {
  const { state: { catalogue, selected, plan, assessment, error } } = useWorkspace();
  const ref = plan?.plan_ref;
  const message = useRef<HTMLDivElement>(null);
  useEffect(() => { if (error?.code === "decision_conflict") message.current?.focus(); }, [error]);
  if (catalogue.status === "loading") return <Skeleton label="Discovering registered scenarios" />;
  if (!selected || !plan || !ref) return <section className="radar-panel"><h2>Fixed decision needed</h2>
    {error?.code === "decision_conflict" ? <div role="alert" tabIndex={-1} ref={message}>The decision reference is stale. {error.message}</div>
      : <p>{plan?.continuation_reason ?? "Generate a candidate and independently check it in Continuity Planner."}</p>}{plannerLink}</section>;
  return <Laboratory key={ref.decision_digest + ref.profile + ref.revision} profile={selected} fixed={ref} lines={plan.allocations}
    required={assessment?.ref === ref ? assessment.data : null} />;
}

function Laboratory({ profile, fixed, lines, required }: {
  profile: ProfileInfo; fixed: PlanRef; lines: readonly Allocation[]; required: RequiredView | null
}) {
  const { workspace, state: { simulation, pending, error } } = useWorkspace();
  const previous = simulation?.ref === fixed ? simulation : null;
  const [choice, setChoice] = useState(previous ? previous.challenge ?? "" : profile.exploratory_ids.includes("combined") ? "combined" : "");
  const [cancelled, setCancelled] = useState(false);
  const failure = useRef<HTMLDivElement>(null);
  useEffect(() => { if (error) failure.current?.focus(); }, [error]);
  const result = previous && (previous.challenge ?? "") === choice ? previous.data : null;
  const eligible = required?.status === "passed_modeled_checks" || required?.status === "no_transfer";
  const run = async () => {
    if (!eligible || pending) return;
    setCancelled(false);
    try { await workspace.simulate(fixed, choice || undefined); }
    catch { /* The workspace exposes the error only while its request still owns the decision. */ }
  };
  return <div className="radar planner lab">
    <section className="radar-panel planner-hero"><div className="planner-heading"><h2>Fixed decision</h2>
      <Badge tone={eligible ? "neutral" : "warning"}>{required ? requiredLabels[required.status] : "Awaiting independent verification"}</Badge></div>
      <p>{fixed.profile} · {fixed.revision} · Required cases {profile.required_cases.map(c => c.id).join(" / ")}</p>
      <details><summary>Decision reference · {fixed.decision_digest.slice(0, 12)}</summary><code>{fixed.decision_digest}</code></details>
      {lines.length ? <Ledger caption="Original shipments held fixed during replay" columns={["Route", "Exact SKU", "Batch", "Tablets", "Dispatch"]}
        rows={lines.map(a => [a.source + " → " + a.destination, a.sku, a.batch, a.units, a.dispatch])} /> : <p>No shipments in this fixed decision.</p>}
      {required && <Findings title="Required findings" findings={required.reasons} />}
      <p>{profile.assumptions} Exploratory disruptions are uncalibrated assumptions. Both arms replay the same disruption.</p>
      <p>Simulated human review pending · No real dispatch authority</p>
    </section>
    <section className="radar-panel"><h2>Explore a disruption</h2>
      {!eligible && <p>Exploration requires a completed independent assessment eligible for continuation. {plannerLink}</p>}
      {profile.exploratory_ids.length ? <><div className="planner-controls"><SelectField label="Exploratory scenario" value={choice}
        onChange={e => { workspace.clearExploration(); setCancelled(false); setChoice(e.target.value); }}>
        <option value="">Full registered suite</option>{profile.exploratory_ids.map(id => <option key={id} value={id}>{label(id)}</option>)}</SelectField>
        <Button disabled={!eligible || !!pending || !!error} onClick={run}>Run simulation</Button></div>
        {choice === "combined" && <p>{profile.profile === "signature" ? "Demand surge and delayed transport." : "Demand surge, delayed transport and delayed replenishment."}</p>}</> :
        <p>No exploratory scenarios registered for this revision.</p>}
      <div aria-live="polite">{pending === "simulate" && <div className="planner-controls"><Skeleton label={"Replaying " + (choice ? label(choice) : "full suite") + " · " + fixed.profile} />
        <Button onClick={() => { workspace.cancelHeavy(); setCancelled(true); }}>Cancel</Button></div>}
        {cancelled && <p>Simulation cancelled.</p>}{result && <p>{result.exploratory.length} exploratory outcomes returned.</p>}</div>
      {error && <div ref={failure} tabIndex={-1}><Recovery error={error} retry={() => error.status === 404 ? void workspace.refresh("catalogue") : void run()} />
        {error.code === "delivery_unavailable" && <p>Start the local backend from backend/ with <code>uv run --locked uvicorn medequiflow.api:app --host 127.0.0.1 --loop asyncio --http medequiflow.api:DeliveryProtocol</code></p>}</div>}
    </section>
    {result && <><Results result={result} profile={profile.profile} />
      <a className="radar-link" href="#/impact-evidence">Open Impact &amp; Evidence for this scope →</a></>}
  </div>;
}

export function Results({ result, profile }: { result: SimulationResult; profile: ProfileInfo["profile"] }) {
  const outcomes = result.exploratory;
  const [id, setId] = useState(outcomes.find(c => c.id === "combined")?.id ?? outcomes[0]?.id);
  const inspected = outcomes.find(c => c.id === id);
  const scope = profile === "signature" ? "S01" : "all scoped tablet SKUs";
  return <section className="radar-panel lab-results"><div className="planner-heading"><h2>Exploratory outcomes</h2>
    <Badge tone={result.review_required || result.incomplete ? "warning" : "neutral"}>{result.review_required ? "Exploratory review required" : "Exploratory review flag clear"}</Badge></div>
    <p>{result.incomplete ? "Assessment incomplete" : "Assessment complete"} · Required assessment: {requiredLabels[result.required.status]}</p>
    <Findings title="Simulation findings" findings={result.reasons} />
    {outcomes.length ? <><Ledger caption={"Network unmet demand · " + scope + " · tablets"} columns={["Scenario", "Outcome", "Baseline", "Candidate", "Blocked lines"]}
      rows={outcomes.map(c => [label(c.id), c.status, c.baseline_unmet_units, c.candidate_unmet_units, c.blocked.length])} />
      {outcomes.length > 1 && <SelectField label="Inspect returned scenario" value={id} onChange={e => setId(e.target.value)}>
        {outcomes.map(c => <option key={c.id} value={c.id}>{label(c.id)}</option>)}</SelectField>}
      {inspected && <Challenge key={id} outcome={inspected} scope={scope} />}</> : <p>No exploratory cases returned.</p>}
  </section>;
}

export function skuOutcomes(days: readonly RiskDayView[]) {
  const totals = new Map<string, { baseline: number; candidate: number }>();
  for (const d of days) {
    const sku = d.baseline.sku;
    const row = totals.get(sku) ?? { baseline: 0, candidate: 0 };
    row.baseline += d.baseline.unmet;
    row.candidate += d.candidate.unmet;
    totals.set(sku, row);
  }
  return [...totals].sort(([a], [b]) => a.localeCompare(b));
}

function Challenge({ outcome: c, scope }: { outcome: ChallengeView; scope: string }) {
  return <section className="lab-case"><div className="planner-heading"><h3>{label(c.id)}</h3><Badge tone={tone(c.status)}>{c.status}</Badge></div>
    <div className="case-grid">{[c.baseline_unmet_units, c.candidate_unmet_units].map((n, i) => <div key={i}><h3>{i ? "Candidate" : "Baseline"}</h3>
      <strong>{n ?? "Unavailable"}</strong><p>Unmet tablets · {scope}</p></div>)}</div>
    {c.blocked.map(({ allocation: a, reason }, i) => <section key={i}><h3>Blocked shipment · {a.source} → {a.destination}</h3>
      <p>{a.units} tablets · SKU {a.sku} · Batch {a.batch} · Dispatch {a.dispatch}</p>
      <p>{reason.code} · {reason.metric}</p><Findings title="Blocked line evidence" findings={[reason]} /></section>)}
    <Findings title="Exploratory findings" findings={c.reasons} />
    {c.daily?.length ? <DailyEvidence days={c.daily} /> : <p>Matched dated outcomes unavailable for this scenario.</p>}
  </section>;
}

function DailyEvidence({ days }: { days: readonly RiskDayView[] }) {
  const totals = skuOutcomes(days);
  const [sku, setSku] = useState(totals.find(([, v]) => v.baseline || v.candidate)?.[0] ?? totals[0][0]);
  const rows = days.filter(d => d.baseline.sku === sku);
  const donors = rows.filter(d => d.donor);
  const [facility, setFacility] = useState("");
  const facilities = [...new Set(rows.map(d => d.baseline.facility))];
  const selected = facility || rows.find(d => d.recipient)?.baseline.facility || facilities[0];
  const pair = rows.filter(d => d.baseline.facility === selected).sort((a, b) => a.baseline.day.localeCompare(b.baseline.day));
  const [metric, setMetric] = useState("unmet");
  return <><details><summary>Unmet demand by exact SKU</summary><Ledger caption="Network totals in tablets per SKU" columns={["SKU", "Baseline", "Candidate"]}
    rows={totals.map(([s, v]) => [s, v.baseline, v.candidate])} /></details>
    <h3>Dated facility comparison</h3><div className="planner-controls">
      <SelectField label="Exact SKU" value={sku} onChange={e => { setSku(e.target.value); setFacility(""); }}>
        {totals.map(([s]) => <option key={s}>{s}</option>)}</SelectField>
      <SelectField label="Facility" value={selected} onChange={e => setFacility(e.target.value)}>{facilities.map(f => {
        const d = rows.find(r => r.baseline.facility === f)!;
        return <option key={f} value={f}>{f}{d.donor ? " · donor" : d.recipient ? " · recipient" : ""}</option>;
      })}</SelectField>
      <SelectField label="Chart metric" value={metric} onChange={e => setMetric(e.target.value)}><option value="unmet">Unmet demand</option><option value="reserve_shortfall">Reserve shortfall</option></SelectField>
    </div>
    <p>Peak incremental donor reserve shortfall · {sku} · <strong>{donors.length ? Math.max(...donors.map(d => d.incremental_reserve)) + " tablets" : "No donor rows"}</strong></p>
    <figure><figcaption>{metric === "unmet" ? "Unmet demand" : "Reserve shortfall"} · {selected} / {sku} · tablets</figcaption>
      <p className="radar-key">● Baseline, solid · ■ Candidate, dashed</p>
      <div className="radar-plot"><ResponsiveContainer width="100%" height="100%" minWidth={0}><LineChart data={pair} accessibilityLayer title={"Matched daily " + metric.replace("_", " ") + " in tablets"}>
        <CartesianGrid vertical={false} stroke="var(--chart-grid)" /><XAxis dataKey="baseline.day" stroke="var(--chart-label)" tickFormatter={d => String(d).slice(5)} />
        <YAxis width={40} allowDecimals={false} stroke="var(--chart-label)" />
        <Line dataKey={"baseline." + metric} stroke="var(--chart-baseline)" strokeWidth={2} dot={{ r: 4 }} isAnimationActive={false} />
        <Line dataKey={"candidate." + metric} stroke="var(--chart-candidate)" strokeWidth={2} strokeDasharray="7 4" isAnimationActive={false}
          dot={p => p.cx === undefined || p.cy === undefined ? <g key={p.index} /> : <rect key={p.index} x={p.cx - 2} y={p.cy - 2} width={4} height={4} fill="var(--chart-candidate)" />} />
      </LineChart></ResponsiveContainer></div></figure>
    <Ledger caption={selected + " / " + sku + " · matched daily tablets"} columns={["Date", "Arm", "Demand", "Served", "Unmet", "Reserve shortfall", "Expiry"]}
      rows={pair.flatMap(d => [d.baseline, d.candidate].map((p, i) => [p.day, i ? "Candidate" : "Baseline", p.demand, p.served, p.unmet, p.reserve_shortfall, i ? d.candidate_expiry : d.baseline_expiry]))} />
    {pair.some(d => d.donor) && <Ledger caption="Incremental donor shortfalls in tablets" columns={["Date", "Incremental unmet", "Incremental reserve shortfall"]}
      rows={pair.filter(d => d.donor).map(d => [d.baseline.day, d.incremental_unmet, d.incremental_reserve])} />}
  </>;
}
