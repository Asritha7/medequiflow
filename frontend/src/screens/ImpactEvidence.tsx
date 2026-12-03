import { useCallback, useEffect, useRef, useState } from "react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, XAxis, YAxis } from "recharts";
import { ApiError, type Evidence } from "../api/client";
import type { PacketMetadata } from "../api/packet";
import type { Benchmarks, PlanRef, ProfileInfo, RequiredView } from "../api/types";
import { Badge, Button, SelectField, Skeleton } from "../components";
import { Recovery } from "../ConnectionControls";
import { useWorkspace } from "../state/context";
import { useRead } from "../state/useRead";
import { caseTotals, Ledger } from "./PlannerEvidence";
import { Findings, requiredLabels } from "./ScenarioLaboratory";
import "./radar.css";
import "./planner.css";
import "./impact.css";

const unavailable = "Unavailable";
const planner = <a className="radar-link" href="#/continuity-planner">Open Continuity Planner →</a>;
type Amount = number | string | undefined | null;

// Service is an exact rational on the wire. Keep the signed change exact too.
export function difference(baseline: Amount, candidate: Amount) {
  if (baseline == null || candidate == null) return null;
  function ratio(value: number | string) {
    const [n, d = "1"] = String(value).split("/");
    return [BigInt(n), BigInt(d)];
  }
  const [a, b] = ratio(baseline), [c, d] = ratio(candidate);
  const n = c * b - a * d, denominator = b * d;
  let x = n < 0n ? -n : n, y = denominator;
  while (y) [x, y] = [y, x % y];
  return (n > 0n ? "+" : "") + String(n / x) + (denominator === x ? "" : "/" + String(denominator / x));
}

export function ImpactEvidence() {
  const { state: { selected, catalogue } } = useWorkspace();
  if (catalogue.status === "loading") return <Skeleton label="Discovering evidence profiles" />;
  if (!selected) return <p>Select an available synthetic profile to inspect evidence.</p>;
  return <Impact key={selected.profile + "/" + selected.revision} profile={selected} />;
}

function Impact({ profile }: { profile: ProfileInfo }) {
  const { workspace, state: { plan, assessment, simulation, error, context } } = useWorkspace();
  const read = useCallback(() => workspace.benchmarks(), [workspace]);
  const bench = useRead(read);
  const fixed = plan?.plan_ref;
  const required = assessment && assessment.ref === fixed ? assessment.data : null;
  const exploration = simulation && simulation.ref === fixed ? simulation : null;
  const conflict = useRef<HTMLParagraphElement>(null);
  useEffect(() => { if (error?.code === "decision_conflict") conflict.current?.focus(); }, [error]);
  return <div className="radar planner impact">
    <section className="radar-panel planner-hero"><div className="planner-heading"><h2>Decision evidence</h2>
      <Badge tone={required?.status === "passed_modeled_checks" ? "success" : required?.status === "rejected" ? "danger" : "neutral"}>{required ? requiredLabels[required.status] : "Independent assessment unavailable"}</Badge></div>
      <div className="scope-strip"><div><small>Synthetic profile</small><strong>{profile.profile} · {profile.revision}</strong></div>
        <div><small>Model origin</small><strong>{profile.origin}</strong></div><div><small>Human review</small><strong>Pending · simulated</strong></div></div>
      {error?.code === "decision_conflict" && <p role="alert" ref={conflict} tabIndex={-1}>The decision reference is stale. {error.message}</p>}
      {fixed && <details><summary>Planner decision reference · {fixed.decision_digest.slice(0, 12)}</summary><code>{fixed.decision_digest}</code></details>}
      {required && fixed ? <RequiredImpact key={fixed.decision_digest} value={required} profile={profile} /> :
        <p>{plan?.continuation_reason ?? "Generate and independently check a fixed decision to inspect its matched outcomes."} {planner}</p>}
      <details><summary>Model provenance and limitations</summary><p>{profile.assumptions}</p>
        <p>Required cases · {profile.required_cases.map(c => c.id).join(", ")} · Demand source · {profile.demand_source} · Seed {context?.seed ?? unavailable}</p>
        {context && <p>Snapshot SHA-256 · <code>{context.snapshot_hash}</code></p>}
        <p>Held-out evaluation unavailable. Real-world healthcare effectiveness unvalidated. No real dispatch authority.</p></details>
    </section>
    {fixed && required && <Exports key={fixed.decision_digest} fixed={fixed} profile={profile} />}
    {exploration && <section className="radar-panel"><h2>Exploratory findings</h2><p>Laboratory replay · {exploration.challenge ?? "Full registered suite"} · {exploration.data.review_required ? "Review required" : "Review flag clear"} · {exploration.data.incomplete ? "Incomplete" : "Complete"}</p>
      <Ledger caption="Exploratory scenario outcomes" columns={["Scenario", "Status", "Baseline unmet tablets", "Candidate unmet tablets", "Blocked shipments"]}
        rows={exploration.data.exploratory.map(c => [c.id, c.status, c.baseline_unmet_units, c.candidate_unmet_units, c.blocked.length])} />
      <Findings title="Suite findings" findings={exploration.data.reasons} />
      {exploration.data.exploratory.map(c => <Findings key={c.id} title={c.id + " findings"} findings={c.reasons} />)}</section>}
    {bench.state.status === "loading" ? <Skeleton label="Loading preliminary benchmarks" /> : bench.state.status === "error" ? <Recovery error={bench.state.error} retry={bench.retry} /> : <BenchmarkPanel value={bench.state.data} />}
  </div>;
}

export function RequiredImpact({ value, profile }: { value: RequiredView; profile: ProfileInfo }) {
  const arms = [value.baseline, value.candidate];
  const [caseId, setCase] = useState(profile.required_cases[0]?.id ?? "");
  const skus = [...new Set(arms.flatMap(a => a?.pairs.filter(p => p.case === caseId).map(p => p.sku) ?? []))];
  const [chosen, setChosen] = useState("");
  const sku = skus.includes(chosen) ? chosen : skus[0];
  const totals = arms.map(a => caseTotals(a, caseId, sku));
  const donors = value.daily.filter(d => d.case === caseId && d.baseline.sku === sku && d.donor_only !== null);
  const metrics: [string, Amount, Amount][] = [
    ["Unmet demand · tablets", totals[0].unmet, totals[1].unmet],
    ["Expiry · tablets", totals[0].expiry, totals[1].expiry],
    ["Donor facility-days below reserve", donors.length ? donors.filter(d => d.baseline.reserve_shortfall > 0).length : null, donors.length ? donors.filter(d => d.candidate.reserve_shortfall > 0).length : null],
    ["Peak donor reserve shortfall · tablets", donors.length ? Math.max(...donors.map(d => d.baseline.reserve_shortfall)) : null, donors.length ? Math.max(...donors.map(d => d.candidate.reserve_shortfall)) : null],
    ["Worst facility-SKU service · all required cases", value.baseline?.scores.exact_service, value.candidate?.scores.exact_service],
    ["Fixed plan cost · minor units", value.baseline?.scores.cost, value.candidate?.scores.cost],
    ["Fixed plan dispatch · tablets across SKUs", value.baseline?.scores.units, value.candidate?.scores.units],
    ["Fixed plan allocation lines", value.baseline?.scores.lines, value.candidate?.scores.lines]
  ];
  return <><div className="planner-controls"><SelectField label="Required case" value={caseId} onChange={e => setCase(e.target.value)}>{profile.required_cases.map(c => <option key={c.id}>{c.id}</option>)}</SelectField>
    {sku && <SelectField label="Exact SKU" value={sku} onChange={e => setChosen(e.target.value)}>{skus.map(s => <option key={s}>{s}</option>)}</SelectField>}</div>
    <div className="case-grid impact-arms">{totals.map((t, i) => <div key={i}><h3>{i ? "Fixed candidate" : "No-transfer baseline"}</h3><strong>{t.unmet ?? unavailable}</strong><p>Unmet tablets · {sku ?? unavailable} · {caseId}</p></div>)}</div>
    <Ledger caption={"Independent matched replay · " + caseId + " / " + (sku ?? unavailable)} columns={["Measure", "Baseline", "Candidate", "Candidate − baseline"]}
      rows={metrics.map(([metric, b, c]) => [metric, b, c, difference(b, c)])} />
    <p>Peak transfer-induced donor reserve shortfall · {donors.length ? Math.max(...donors.map(d => d.incremental_reserve)) + " tablets" : "Unavailable for this selection"}.</p>
    <Findings title="Independent verification findings" findings={value.reasons} /></>;
}

const strategies: Record<string, string> = { none: "No transfer", nearest: "Nearest-first", largest: "Largest-surplus-first", primary: "Primary-only optimization", full: "Full ContinuityProof optimization" };
const order = Object.keys(strategies);
const measures = { unmet_units: "Unmet demand · tablets", expiry_units: "Expiry · tablets", trip_cost_minor_units: "Transport cost · minor units", dispatch_units: "Dispatched tablets", lines: "Allocation lines" } as const;
export function BenchmarkPanel({ value }: { value: Benchmarks }) {
  const cases = [...new Set(value.rows.map(r => r.case))];
  const [caseId, setCase] = useState(cases[0]);
  const [metric, setMetric] = useState<keyof typeof measures>("unmet_units");
  const rows = value.rows.filter(r => r.case === caseId).sort((a, b) => order.indexOf(a.strategy) - order.indexOf(b.strategy));
  return <section className="radar-panel benchmarks"><div className="planner-heading"><h2>Strategy benchmarks</h2><Badge>Preliminary synthetic evidence</Badge></div>
    <p>Published comparison · {value.source} · {value.context.profile} / {value.context.revision}</p>
    {value.status === "unavailable" || !rows.length ? <p>Benchmark results unavailable.</p> : <>
      <div className="planner-controls"><SelectField label="Benchmark case" value={caseId} onChange={e => setCase(e.target.value)}>{cases.map(c => <option key={c}>{c}</option>)}</SelectField>
        <SelectField label="Compare measure" value={metric} onChange={e => setMetric(e.target.value as keyof typeof measures)}>{Object.entries(measures).map(([id, label]) => <option key={id} value={id}>{label}</option>)}</SelectField></div>
      <figure><figcaption>{measures[metric]} · {caseId} · profile-wide</figcaption><div className="radar-plot">
        <ResponsiveContainer width="100%" height="100%" minWidth={0}><BarChart accessibilityLayer layout="vertical" data={rows} margin={{ left: 0, right: 28, top: 8, bottom: 4 }} title={measures[metric] + " across published strategies"}>
          <CartesianGrid horizontal={false} stroke="var(--chart-grid)" /><XAxis type="number" allowDecimals={false} stroke="var(--chart-label)" />
          <YAxis type="category" dataKey="strategy" width={140} tick={{ width: 130 }} interval={0}
            stroke="var(--chart-label)" tickFormatter={id => strategies[id] ?? id} />
          <Bar dataKey={metric} fill="var(--chart-candidate)" barSize={14} radius={[0, 4, 4, 0]} isAnimationActive={false} label={{ position: "right", fill: "var(--chart-label)" }} />
        </BarChart></ResponsiveContainer></div></figure>
      <Ledger caption={"Published strategy outcomes · " + caseId} columns={["Strategy", "Unmet tablets", "Unmet by exact SKU (tablets)", "Worst service", "Expiry (tablets)", "Cost (minor units)", "Dispatch (tablets)", "Lines"]}
        rows={rows.map(r => [strategies[r.strategy] ?? r.strategy, r.unmet_units, r.unmet_by_sku?.map(p => p.sku + " · " + p.units).join(", "), r.worst_service, r.expiry_units, r.trip_cost_minor_units, r.dispatch_units, r.lines])} />
    </>}
    <div className="benchmark-notes"><h3>Limits of the comparison</h3>{value.limitations.map(l => <p key={l}>{l}</p>)}<p>Strategy-level donor reserve counts unavailable. Held-out evaluation · {value.held_out_status}.</p></div>
  </section>;
}

type Format = Evidence["format"];
function Exports({ fixed, profile }: { fixed: PlanRef; profile: ProfileInfo }) {
  const { workspace, state: { simulation, report, pending } } = useWorkspace();
  const [scope, setScope] = useState(() => (report?.ref === fixed ? report.challenge : simulation?.ref === fixed ? simulation.challenge : undefined) ?? "");
  const [format, setFormat] = useState<Format>("summary");
  const [failure, setFailure] = useState<ApiError | null>(null);
  const [notice, setNotice] = useState("");
  const generation = useRef(0);
  const errorBox = useRef<HTMLDivElement>(null);
  useEffect(() => () => { generation.current++; }, []);
  useEffect(() => { if (failure) errorBox.current?.focus(); }, [failure]);
  const current = report?.ref === fixed && (report.challenge ?? "") === scope ? report : null;
  const limited = profile.profile === "development" && !scope;
  async function request(kind: Format) {
    const owner = ++generation.current;
    setFormat(kind); setFailure(null); setNotice("");
    try { await workspace.reports(fixed, kind, scope || undefined); }
    catch (e) { if (owner === generation.current) setFailure(e instanceof ApiError ? e : new ApiError("unavailable", "Report unavailable.")); }
  }
  const overLimit = failure?.code === "output_limit" && format === "json";
  const busy = !!pending;
  return <section className="radar-panel export-panel"><div className="planner-heading"><h2>Verified evidence packet</h2><Badge>Server-recomputed export</Badge></div>
    <p>Choose the disruptions to include with the required assessment. Each scope has its own content digest.</p>
    <div className="planner-controls"><SelectField label="Report scope" value={scope} onChange={e => { generation.current++; workspace.clearReport(); setScope(e.target.value); setFailure(null); setNotice(""); }}>
      <option value="">Full registered suite</option>{profile.exploratory_ids.map(id => <option key={id}>{id}</option>)}</SelectField>
      <Button disabled={busy || (!!failure && !overLimit)} onClick={() => void request("summary")}>Prepare numerical summary</Button>
      <Button className="secondary" disabled={busy || !!failure} onClick={() => void request("json")}>Prepare canonical JSON</Button></div>
    {limited && <p>Full Development JSON exceeds the 4 MiB delivery limit. The complete verified text summary is available for this scope.</p>}
    <div aria-live="polite">{pending === "reports" && <div className="planner-controls"><Skeleton label={"Verifying " + format + " · " + profile.profile + " / " + (scope || "full suite")} />
      <Button onClick={() => { generation.current++; workspace.cancelHeavy(); setNotice("Report request cancelled."); }}>Cancel</Button></div>}{notice}{!busy && current && !failure && <span>Verified {current.data.format === "json" ? "JSON" : "summary"} available to download.</span>}</div>
    {failure && <div ref={errorBox} tabIndex={-1}>{overLimit ? <p role="alert">{failure.message} Choose the numerical summary to export this scope.</p> :
      <Recovery error={failure} retry={() => failure.status === 404 ? void workspace.refresh("catalogue") : void request(format)} />}</div>}
    {current && !busy && <Delivered key={current.data.format + "/" + scope} data={current.data} metadata={current.metadata} fixed={fixed} scope={scope} />}
  </section>;
}

function Delivered({ data, metadata, fixed, scope }: { data: Evidence; metadata?: PacketMetadata; fixed: PlanRef; scope: string }) {
  const [link, setLink] = useState<{ file: Blob; url: string } | null>(null);
  useEffect(() => {
    const url = URL.createObjectURL(data.file);
    setLink({ file: data.file, url });
    return () => URL.revokeObjectURL(url);
  }, [data.file]);
  const filename = [fixed.profile, fixed.revision, fixed.decision_digest, scope || "full-suite"].join("_") + (data.format === "json" ? ".json" : ".txt");
  return <div className="delivered"><div className="planner-heading"><h3>Verified {data.format === "json" ? "canonical JSON" : "numerical summary"}</h3>
    {link?.file === data.file && <a className="radar-link" href={link.url} download={filename}>Download {data.format === "json" ? "JSON" : "text"} · {data.file.size.toLocaleString()} bytes</a>}</div>
    <p>{fixed.profile} / {fixed.revision} · {scope || "Full registered suite"}</p>
    {data.format === "json" && metadata && <><p>Packet disposition · <strong>{metadata.disposition.replaceAll("_", " ")}</strong> · Required decision · {requiredLabels[metadata.verdict]}</p>
      <p>Payload SHA-256<br /><code>{data.envelope.content_digest}</code></p>
      <p>The digest checks content integrity. Cryptographic authenticity is unverified.</p>
      <details><summary>Reproduction metadata and verification findings</summary><p>{metadata.schema}</p><p>Request digest · <code>{metadata.requestDigest}</code></p>
        <p>Packet decision digest · <code>{metadata.packetDecisionDigest}</code></p><p>Independent checks · {metadata.checks.map(c => c.replaceAll("_", " ")).join(", ") || unavailable}</p>
        <Findings title="Packet required findings" findings={metadata.reasons} /><Findings title="Packet suite findings" findings={metadata.suiteReasons} />
        {metadata.outcomes.map(c => <div key={c.id}><p>{c.id} · {c.status}</p><Findings title={c.id + " findings"} findings={c.reasons} /></div>)}
        {metadata.limitations.map(l => <p key={l}>{l}</p>)}</details></>}
    {data.format === "summary" && <p>Payload SHA-256 is supplied with the canonical JSON.</p>}
    <pre className="report-summary">{data.format === "summary" ? data.summary : data.envelope.summary}</pre>
  </div>;
}
