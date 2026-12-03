import { useState, type ReactNode } from "react";
import { Line, LineChart, ResponsiveContainer, XAxis, YAxis, CartesianGrid } from "recharts";
import type { Allocation, DailyComparisonView, MetricsView, PlanResult, RequiredView, SKU } from "../api/types";
import { Badge, SelectField } from "../components";

const missing = "Unavailable";
export function Ledger({ caption, columns, rows }: { caption: string; columns: string[]; rows: ReactNode[][] }) {
  return <div className="radar-scroll" role="region" aria-label={caption} tabIndex={0}><table>
    <caption>{caption}</caption><thead><tr>{columns.map(c => <th scope="col" key={c}>{c}</th>)}</tr></thead>
    <tbody>{rows.map((row, i) => <tr key={i}>{row.map((v, j) => j ? <td key={j}>{v ?? missing}</td> : <th key={j} scope="row">{v}</th>)}</tr>)}</tbody>
  </table></div>;
}

export function networkRoutes(lines: readonly Allocation[]) {
  const routes = new Map<string, Pick<Allocation, "source" | "destination" | "sku"> & { units: number }>();
  for (const { source, destination, sku, units } of lines) {
    const key = JSON.stringify([source, destination, sku]);
    const existing = routes.get(key);
    if (existing) existing.units += units;
    else routes.set(key, { source, destination, sku, units });
  }
  return [...routes.values()];
}

function Network({ lines }: { lines: readonly Allocation[] }) {
  const routes = networkRoutes(lines);
  const donors = [...new Set(routes.map(r => r.source))], recipients = [...new Set(routes.map(r => r.destination))];
  const h = Math.max(134, routes.length * 54 + 40);
  const y = (i: number, count: number) => 30 + (i + .5) * (h - 38) / count;
  return <svg className="route-map" viewBox={'0 0 420 ' + h} role="img" aria-label="Proposed shipments from donor facilities to recipients. Exact batches and case arrivals follow in the shipment table.">
    <text x="42" y="21">Donors</text><text x="378" y="21">Recipients</text>
    {routes.map((r, i) => {
      const left = y(donors.indexOf(r.source), donors.length), right = y(recipients.indexOf(r.destination), recipients.length), mid = y(i, routes.length);
      return <g key={i}><path d={`M74 ${left} C120 ${left} 118 ${mid} 155 ${mid} H265 C302 ${mid} 300 ${right} 342 ${right}`} />
        <polygon points={`335,${right - 4} 343,${right} 335,${right + 4}`} />
        <rect x="145" y={mid - 13} width="130" height="26" rx="13" /><text x="210" y={mid + 5}>{r.sku} · {r.units} tablets</text></g>;
    })}
    {[donors, recipients].map((nodes, side) => nodes.map((node, i) => <g key={side + node} className="facility-node">
      <rect x={side ? 345 : 9} y={y(i, nodes.length) - 16} width="65" height="32" rx={side ? 5 : 16} />
      <text x={side ? 378 : 42} y={y(i, nodes.length) + 5}>{node}</text></g>))}
  </svg>;
}

export function Candidate({ plan, medicines }: { plan: PlanResult; medicines: readonly SKU[] }) {
  const s = plan.solver;
  const names = { candidate_unvalidated: "Unvalidated solver candidate", no_transfer: "No transfer proposed", rejected: "Producer rejected", insufficient_evidence: "Insufficient evidence" };
  return <section className="radar-panel"><div className="planner-heading"><h2>Proposed movement</h2><Badge tone={plan.status === "rejected" ? "danger" : "neutral"}>{names[plan.status]}</Badge></div>
    <p>{plan.reason}</p>
    {plan.allocations.length > 0 && <><Network lines={plan.allocations} />
      <Ledger caption="Batch-level shipment schedule" columns={["Route", "Exact medicine", "Batch", "Quantity", "Dispatch", "Modeled arrival by case", "Trip cost (minor units)"]} rows={plan.allocations.map(a => {
        const m = medicines.find(m => m.id === a.sku);
        return [a.source + " → " + a.destination, [a.sku, m?.name, m?.strength, m?.formulation].filter(Boolean).join(" · "), a.batch, a.units + " tablets", a.dispatch,
        Object.entries(a.arrivals).map(([id, date]) => <div key={id}>{id} · {date}</div>), a.trip_cost_minor_units];
      })} /></>}
    <details><summary>Solver evidence · {s.solver_status}</summary>
      <p>Producer · {s.solver_version} · {s.runtime_seconds} seconds of {s.budget_seconds} · {s.workers} worker · seed {s.solver_seed}</p>
      <p>{s.stages.filter(v => v.locked).length} locked stages · Primary bound {s.best_bound ?? missing} · Producer lexicographic optimality claim {s.lexicographic_optimal ? "reported" : "unresolved"}.</p>
      <p>Incomplete stages · {s.incomplete_stages.join(", ") || "None reported"}. Independent replay assesses fixed shipments. Global optimality remains a solver claim.</p>
      <Ledger caption="Producer objective stages" columns={["Objective", "Direction", "Status", "Value", "Bound", "Locked", "Seconds"]} rows={s.stages.map(v => [v.name, v.maximize ? "Maximize" : "Minimize", v.status, v.value, v.bound, v.locked ? "Yes" : "No", v.seconds])} />
      <Ledger caption="Producer scores across required cases" columns={["Objective", "Baseline", "Candidate"]} rows={[
        ["Normalized unmet (exact)", plan.baseline?.exact_unmet, plan.returned?.exact_unmet],
        ["Worst facility-SKU service (exact)", plan.baseline?.exact_service, plan.returned?.exact_service],
        ["Normalized expiry (exact)", plan.baseline?.exact_expiry, plan.returned?.exact_expiry],
        ["Transport cost (minor units)", plan.baseline?.cost, plan.returned?.cost]]} />
      <p>Objectives rank feasible shipments. Eligibility, expiry, routes, conservation and donor protection constrain the allocation.</p>
    </details></section>;
}

export function caseTotals(arm: MetricsView | null, caseId: string, sku: string) {
  const pairs = arm?.pairs.filter(p => p.case === caseId && p.sku === sku);
  return {
    unmet: pairs?.length ? pairs.reduce((sum, p) => sum + p.unresolved, 0) : null,
    expiry: arm?.expiry_by_case_sku.find(p => p.case === caseId && p.sku === sku)?.units ?? null
  };
}
const verdicts = { passed_modeled_checks: "Passed required modeled checks", abstained: "Insufficient evidence · verifier abstained", rejected: "Rejected", no_transfer: "Assessed no-transfer decision" };

export function Assessment({ value, plan, cases }: { value: RequiredView; plan: PlanResult; cases: readonly string[] }) {
  const [caseId, setCase] = useState(cases[0]);
  const skus = [...new Set([...plan.allocations.map(a => a.sku), ...[value.baseline, value.candidate].flatMap(a => a?.pairs.map(p => p.sku) ?? [])])];
  const [sku, setSku] = useState(skus[0]);
  const arms = [value.baseline, value.candidate];
  const totals = arms.map(a => caseTotals(a, caseId, sku));
  const daily = value.daily.filter(d => d.case === caseId && d.baseline.sku === sku);
  const donorDays = daily.filter(d => plan.allocations.some(a => a.sku === sku && a.source === d.baseline.facility));
  const maxInc = donorDays.length ? Math.max(...donorDays.map(d => d.incremental_reserve)) : null;
  const donorPeak = (side: "baseline" | "candidate") => donorDays.length ?
    Math.max(...donorDays.map(d => d[side].reserve_shortfall)) : null;
  return <section className="radar-panel assessed"><div className="planner-heading"><h2>Independent verification</h2>
    <Badge tone={value.status === "passed_modeled_checks" ? "success" : value.status === "rejected" ? "danger" : "warning"}>{verdicts[value.status]}</Badge></div>
    <p>Matched no-transfer and fixed-shipment replays across required cases · {cases.join(", ")}.</p>
    {value.reasons.length > 0 && <Ledger caption="Verifier findings" columns={["Code", "Metric", "Observed", "Expected", "Case", "Facility", "SKU", "Date", "Batch"]} rows={value.reasons.map(f => [f.code, f.metric, f.observed, f.expected, f.case, f.facility, f.sku, f.day, f.batch])} />}
    <div className="planner-controls"><SelectField label="Required case" value={caseId} onChange={e => setCase(e.target.value)}>{cases.map(c => <option key={c}>{c}</option>)}</SelectField>
      {skus.length > 0 && <SelectField label="Comparison SKU" value={sku} onChange={e => setSku(e.target.value)}>{skus.map(s => <option key={s}>{s}</option>)}</SelectField>}</div>
    <div className="case-grid">{totals.map((t, i) => <div key={i}><h3>{i ? "Candidate" : "Baseline"}</h3><strong>{t.unmet ?? missing} <small>unmet tablets</small></strong><p>{sku} · {caseId}</p></div>)}</div>
    <Ledger caption="Matched outcomes" columns={["Metric", "Baseline", "Candidate"]} rows={[
      ["Peak donor reserve shortfall · " + (sku ?? "SKU unavailable") + " tablets · " + caseId, donorPeak("baseline"), donorPeak("candidate")],
      ["Expiry · " + (sku ?? "SKU unavailable") + " tablets · " + caseId, ...totals.map(t => t.expiry)],
      ["Worst facility-SKU service · all required cases", ...arms.map(a => a?.scores.exact_service)],
      ["Transport cost · fixed plan, minor units", ...arms.map(a => a?.scores.cost)]]} />
    <div className="continuity-panels"><section><h3>Donor continuity</h3><p>Largest incremental donor reserve shortfall · <strong>{maxInc ?? missing}{maxInc !== null && " tablets"}</strong> · {sku} · {caseId}.</p>
    <DayPanel key={caseId + sku + "donor"} rows={donorDays} donor /></section>
    <section><h3>Recipient service</h3>
      <Ledger caption={"Modeled arrivals · " + caseId} columns={["Date", "Recipient", "Batch", "Tablets"]}
        rows={plan.allocations.filter(a => a.sku === sku).map(a => [a.arrivals[caseId] ?? missing, a.destination, a.batch, a.units])} />
      <DayPanel key={caseId + sku + "recipient"} rows={daily.filter(d => plan.allocations.some(a => a.sku === sku && a.destination === d.baseline.facility))} donor={false} /></section></div>
    <details><summary>Facility service and equity · {sku} · {caseId}</summary>
      <Ledger caption="Service for each facility and available arm" columns={["Facility", "Arm", "Served / demand (tablets)", "Service", "Unresolved tablets", "First unmet date", "Stockout days"]} rows={
        [...new Set(arms.flatMap(a => a?.pairs.filter(p => p.case === caseId && p.sku === sku).map(p => p.facility) ?? []))].flatMap(f => arms.map((a, i) => {
          const p = a?.pairs.find(p => p.case === caseId && p.sku === sku && p.facility === f);
          return [f, i ? "Candidate" : "Baseline", p && p.served + " / " + p.demand, p?.service, p?.unresolved, p ? p.first_unmet ?? "None in modeled horizon" : missing, p?.stockout_days];
        }))} /></details>
    <p>Assessment covers the stated synthetic demand and route assumptions. Residual disruption risk remains. Human review is pending and simulated. No real dispatch authority.</p>
  </section>;
}

function DayPanel({ rows, donor }: { rows: DailyComparisonView[]; donor: boolean }) {
  const facilities = [...new Set(rows.map(d => d.baseline.facility))];
  const [facility, setFacility] = useState(facilities[0]);
  const days = rows.filter(d => d.baseline.facility === facility);
  if (!days.length) return <p>No matched {donor ? "donor" : "recipient"} days available for this selection.</p>;
  return <div className="day-panel"><SelectField label={donor ? "Donor facility" : "Recipient facility"} value={facility} onChange={e => setFacility(e.target.value)}>{facilities.map(f => <option key={f}>{f}</option>)}</SelectField>
    {donor && <><p>Baseline reserve deficiency · {days.some(d => d.baseline.reserve_shortfall > 0) ? "Present" : "None in modeled days"}. Reserve shortfall measures usable stock below policy reserve.</p>
      <figure><figcaption>Usable donor inventory (tablets)</figcaption><p className="radar-key">● Baseline, solid · ○ Candidate, dashed</p><div className="radar-plot"><ResponsiveContainer width="100%" height="100%" minWidth={0}>
        <LineChart data={days} accessibilityLayer title="Matched donor inventory by date"><CartesianGrid vertical={false} stroke="var(--chart-grid)" />
          <XAxis dataKey="baseline.day" tickFormatter={v => String(v).slice(5)} stroke="var(--chart-label)" /><YAxis width={45} allowDecimals={false} stroke="var(--chart-label)" />
          <Line dataKey="baseline.usable" stroke="var(--chart-baseline)" strokeWidth={2} dot={{ r: 4 }} isAnimationActive={false} />
          <Line dataKey="candidate.usable" stroke="var(--chart-candidate)" strokeWidth={3} strokeDasharray="7 4" dot={{ r: 2 }} isAnimationActive={false} />
        </LineChart></ResponsiveContainer></div></figure></>}
    <details><summary>{donor ? "Donor" : "Recipient"} daily ledger · {facility}</summary>
      <Ledger caption="Matched daily quantities in tablets" columns={["Date", "Arm", "Demand", "Served", "Unmet", "Usable", "Reserve shortfall"]} rows={days.flatMap(d =>
        [d.baseline, d.candidate, ...(donor && d.donor_only ? [d.donor_only] : [])].map((p, i) => [p.day, ["Baseline", "Candidate", "Donor only"][i], p.demand, p.served, p.unmet, p.usable, p.reserve_shortfall]))} />
      {donor && <Ledger caption="Transfer-induced donor shortfalls in tablets" columns={["Date", "Incremental unmet", "Incremental reserve"]} rows={days.map(d => [d.baseline.day, d.incremental_unmet, d.incremental_reserve])} />}</details>
  </div>;
}
