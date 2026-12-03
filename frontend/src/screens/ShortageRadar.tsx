import { useCallback, useEffect, useRef, useState } from "react";
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { ApiError } from "../api/client";
import type { Envelope, Facility, ForecastResult, Projection, SKU } from "../api/types";
import { Badge, Button, SelectField, SharedStatus, Skeleton } from "../components";
import { Recovery } from "../ConnectionControls";
import { useWorkspace } from "../state/context";
import { useRead } from "../state/useRead";
import { projectionView, type ProjectionView } from "./projection";
import "./radar.css";

export function ShortageRadar() {
  const { state: { selected, catalogue, radarPair } } = useWorkspace();
  if (catalogue.status === "loading") return <Skeleton label="Discovering forecast profiles" />;
  if (!selected) return <SharedStatus kind="unavailable" detail="Select an available synthetic profile." />;
  if (selected.demand_source === "authored_demo") return <section className="radar-panel signature-radar">
    <Badge tone="unavailable">Historical forecast unavailable</Badge><h2>Signature uses authored demand</h2>
    <p>The signature scenario specifies seven days of demand and delayed arrivals. Its matched assessment belongs in Continuity Planner.</p>
    {radarPair && <p>Selected facility {radarPair.facility} · SKU {radarPair.sku}</p>}
    <a className="radar-link" href="#/continuity-planner">Open Continuity Planner →</a>
  </section>;
  return <Development key={selected.profile + "/" + selected.revision} />;
}

type RadarSelection = { facility: string; sku: string; destination?: string };

function Development() {
  const { workspace, state: { radarPair } } = useWorkspace();
  const [selection, setSelection] = useState<RadarSelection | null>(radarPair);
  const read = useCallback(async () => {
    const [facilities, medicines] = await Promise.all([workspace.facilities(), workspace.medicines()]);
    return { facilities: facilities.items, medicines: medicines.items };
  }, [workspace]);
  const { state, retry } = useRead(read);
  if (state.status === "loading") return <Skeleton label="Loading facility and medicine catalogues" />;
  if (state.status === "error") return <Recovery error={state.error} retry={retry} />;
  if (!state.data.facilities.length || !state.data.medicines.length) return <SharedStatus kind="empty" detail="No facility and medicine pair is available." />;
  return <ForecastForm {...state.data} selection={selection} refresh={current => { setSelection(current); retry(); }} />;
}

type Result = { forecast: ForecastResult; view: ProjectionView | null };
function ForecastForm({ facilities, medicines, selection, refresh }: {
  facilities: readonly Facility[]; medicines: readonly SKU[]; selection: RadarSelection | null;
  refresh: (current: RadarSelection) => void;
}) {
  const { workspace, state: { pending } } = useWorkspace();
  const [facility, setFacility] = useState(facilities.find(f => f.id === selection?.facility)?.id ?? facilities[0].id);
  const [sku, setSku] = useState(medicines.find(m => m.id === selection?.sku)?.id ?? medicines[0].id);
  const [destination, setDestination] = useState(facilities.find(f => f.id === selection?.destination && f.id !== facility)?.id ?? "");
  const [result, setResult] = useState<Result | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [cancelled, setCancelled] = useState(false);
  const errorBox = useRef<HTMLDivElement>(null);
  useEffect(() => { if (error) errorBox.current?.focus(); }, [error]);
  const generation = useRef(0);
  useEffect(() => () => { generation.current++; }, []);
  function reset() {
    generation.current++;
    workspace.cancelScreen();
    setResult(null); setError(null); setCancelled(false);
  }
  async function run() {
    const token = ++generation.current;
    setResult(null); setError(null); setCancelled(false);
    try {
      const forecast = await workspace.forecast({ facility, sku, ...(destination && { destination }) });
      if (generation.current === token) setResult({ forecast, view: projectionView(forecast) });
    } catch (cause) {
      if (generation.current === token) setError(cause instanceof ApiError ? cause : new ApiError("unavailable", "Forecast unavailable."));
    }
  }
  const medicine = medicines.find(m => m.id === sku)!;
  return <div className="radar">
    <form className="radar-panel radar-selectors" onSubmit={e => { e.preventDefault(); if (!pending && !error) void run(); }}>
      <SelectField label="Facility" value={facility} onChange={e => { reset(); setFacility(e.target.value); setDestination(""); }}>
        {facilities.map(f => <option key={f.id} value={f.id}>{f.id} · {f.name}</option>)}</SelectField>
      <SelectField label="Medicine" value={sku} onChange={e => { reset(); setSku(e.target.value); }}>
        {medicines.map(m => <option key={m.id} value={m.id}>{m.id} · {m.name} · {m.strength} {m.formulation}</option>)}</SelectField>
      <SelectField label="Route destination" value={destination} onChange={e => { reset(); setDestination(e.target.value); }}>
        <option value="">Projection only</option>{facilities.filter(f => f.id !== facility).map(f => <option key={f.id} value={f.id}>{f.id} · {f.name}</option>)}</SelectField>
      <Button type="submit" disabled={!!pending || !!error}>Run forecast</Button>
    </form>
    {pending === "forecast" && <div className="radar-actions"><Skeleton label="Computing forecast and matched projections" />
      <Button onClick={() => { reset(); setCancelled(true); }}>Cancel</Button></div>}
    {error && <div ref={errorBox} tabIndex={-1}><Recovery error={error} retry={() => {
      if (error.status !== 404) void run();
      else if (error.field === "profile") void workspace.refresh("catalogue");
      else refresh({ facility, sku, destination });
    }} />
      {error.status === 404 && <p>Retry refreshes the catalogue. Review the available selections before running another forecast.</p>}
      {error.code === "delivery_unavailable" && <p>From backend/, start the local backend with <code>uv run --locked uvicorn medequiflow.api:app --host 127.0.0.1 --loop asyncio --http medequiflow.api:DeliveryProtocol</code>, then retry.</p>}
    </div>}
    {cancelled && <p role="status">Forecast cancelled.</p>}
    {!result && !error && !cancelled && !pending && <p>Run the forecast to inspect the selected pair’s seven-day outlook. Choose a destination to assess the donor route.</p>}
    {result && <ForecastEvidence {...result} unit={medicine.unit} requestedEnvelope={!!destination} />}
    <a className="radar-link" href="#/continuity-planner" onClick={() => workspace.setRadarPair(facility, sku)}>Open Continuity Planner for {facility} · {sku} →</a>
  </div>;
}

export function ForecastEvidence({ forecast, view, unit, requestedEnvelope }: Result & { unit: string; requestedEnvelope: boolean }) {
  const e = forecast.estimate;
  return <>
    {view && <ProjectionPanel view={view} unit={unit} multiplier={e.policy.assumed_stress_multiplier} />}
    <section className="radar-panel evidence-panel"><h2>Historical evidence</h2>
      <p>Selected window <time>{e.window_start}</time> through <time>{e.window_end}</time> · {e.fallback_used ? "Extended lookback" : "Standard lookback"}</p>
      <dl className="radar-counts">
        <div><dt>Usable observations</dt><dd>{e.observed_days} days</dd></div>
        <div><dt>Missing</dt><dd>{e.missing_days} days</dd></div>
        <div><dt>Stockout-censored</dt><dd>{e.censored_days} days</dd></div>
        <div><dt>Observed consumption</dt><dd>{e.observed_units} {unit} units</dd></div>
      </dl>
      <p>Observed zero-consumption days count toward the mean. Their separate count is unavailable. Missing and stockout-censored days are excluded.</p>
      {e.status === "forecast" ? <p>Rolling mean <strong>{e.mean_units_per_day} {unit} units/day</strong>.</p> :
        <SharedStatus kind="insufficient_evidence" detail={e.reason} />}
      <details><summary>Forecast provenance</summary><p>{e.model_version} · Origin {e.reference_date} · Minimum {e.policy.minimum_observations} usable days.</p>
        <p>{forecast.context.profile} / {forecast.context.revision} · Seed {forecast.context.seed}</p><code>{forecast.context.snapshot_hash}</code><p>{e.limitation}</p></details>
    </section>
    {requestedEnvelope && (forecast.envelope ? <EnvelopePanel envelope={forecast.envelope} unit={unit} /> :
      <SharedStatus kind="unavailable" detail="The response contains no assessed route maximum." />)}
  </>;
}

function ProjectionPanel({ view, unit, multiplier }: { view: ProjectionView; unit: string; multiplier: string }) {
  const uplift = Number(((Number(multiplier) - 1) * 100).toFixed(3));
  return <section className="radar-panel projection-panel">
    <h2>Seven-day outlook</h2><p>No-transfer replay · {view.rows[0].date} through {view.rows[6].date}</p>
    <div className="case-grid">{[view.base, view.stress].map(p => <div key={p.demand_case}>
      <h3>{p.demand_case === "base" ? "Base demand" : "Assumed stress"}</h3>
      <strong>{p.total_unmet} <small>{unit} units unmet</small></strong>
      <p>First unmet demand · {p.first_unmet_date ?? "None in modeled horizon"}</p>
    </div>)}</div>
    <p>Stress uses an uncalibrated {uplift}% uplift ({multiplier}× base mean) before integer rounding.</p>
    <figure><figcaption>Usable closing inventory <small>({unit} units)</small></figcaption>
      <div className="radar-key"><span>● Base</span><span>◆ Assumed stress</span><span>┄ Policy reserve · {view.base.reserve_units}</span></div>
      <div className="radar-plot"><ResponsiveContainer width="100%" height="100%" minWidth={0}>
        <LineChart data={view.rows} accessibilityLayer title="No-transfer closing inventory and policy reserve by date" margin={{ top: 12, right: 22, left: 0, bottom: 8 }}>
          <CartesianGrid stroke="var(--chart-grid)" vertical={false} />
          <XAxis dataKey="date" tickFormatter={date => String(date).slice(5)} stroke="var(--chart-label)" minTickGap={10} />
          <YAxis width={42} allowDecimals={false} stroke="var(--chart-label)" domain={[0, "auto"]} />
          <Tooltip contentStyle={{ background: "var(--popover)", color: "var(--popover-foreground)", borderColor: "var(--border)" }} />
          <Line dataKey="reserve" name="Policy reserve" unit={' ' + unit} stroke="var(--chart-label)" strokeDasharray="2 4" dot={false} isAnimationActive={false} />
          <Line dataKey="base" name="Base closing" unit={' ' + unit} stroke="var(--chart-baseline)" strokeWidth={2.5} dot={{ r: 4 }} isAnimationActive={false} />
          <Line dataKey="stress" name="Stress closing" unit={' ' + unit} stroke="var(--chart-candidate)" strokeWidth={2.5} strokeDasharray="7 4"
            dot={props => props.cx === undefined || props.cy === undefined ? <g key={props.index} /> : <rect key={props.index} x={props.cx - 2.5} y={props.cy - 2.5} width={5} height={5} transform={`rotate(45 ${props.cx} ${props.cy})`} fill="var(--chart-candidate)" />} isAnimationActive={false} />
        </LineChart></ResponsiveContainer></div>
    </figure>
    <p>A reserve shortfall measures the gap below policy reserve. Unmet demand measures requested units left unserved. Closing at zero can follow a fully served day.</p>
    <details><summary>Daily forecast and inventory table</summary>
      <div className="radar-tables">{[view.base, view.stress].map(p => <DailyTable key={p.demand_case} projection={p} unit={unit} />)}</div>
    </details>
  </section>;
}

function DailyTable({ projection: p, unit }: { projection: Projection; unit: string }) {
  return <div className="radar-scroll" tabIndex={0} role="region" aria-label={p.demand_case + " daily data"}><table>
    <caption>{p.demand_case === "base" ? "Base" : "Assumed stress"} · {unit} units · Reserve {p.reserve_units}</caption>
    <thead><tr>{["Date","Demand","Unmet","Closing stock","Usable closing","Reserve shortfall"].map(h => <th key={h} scope="col">{h}</th>)}</tr></thead>
    <tbody>{p.days.map(d => <tr key={d.day}><th scope="row">{d.day}</th>{[d.demand,d.unmet,d.closing,d.closing_usable,d.reserve_shortfall].map((v,i) => <td key={i}>{v}</td>)}</tr>)}</tbody></table></div>;
}

export function EnvelopePanel({ envelope: e, unit }: { envelope: Envelope; unit: string }) {
  return <section className="radar-panel envelope-panel"><h2>Conditional transferable stock</h2><p>{e.facility} → {e.destination} · {e.sku}</p>
    <Badge tone={e.status === "verified" ? "success" : "unavailable"}>{e.status === "verified" ? "Verified under modeled conditions" : e.status === "no_transferable_stock" ? "No transferable stock" : "Insufficient evidence"}</Badge>
    <p className="maximum">Conditional maximum <strong>{e.maximum_units === null ? "Unavailable" : e.maximum_units + " " + unit + " units"}</strong></p>
    <p>Limiting case · {e.limiting_case ?? "Unavailable"} &nbsp; Limiting date · {e.limiting_date ?? "Unavailable"}</p><p>{e.reason}</p>
    <p>The model checks donor continuity for this route with zero prior commitments. Route maxima share donor stock and cannot be added together.</p>
    <details><summary>Eligible batches and modeled withdrawal</summary>
      {Object.entries(e.eligible_units).length ? <ul>{Object.entries(e.eligible_units).map(([batch, qty]) =>
        <li key={batch}><strong>{batch}</strong> · {qty} eligible {unit} units · {Object.hasOwn(e.withdrawal,batch) ? e.withdrawal[batch] + " modeled withdrawal" : "No withdrawal recorded"}</li>)}</ul> :
        <p>No eligible batch entries returned.</p>}{e.eligibility_reasons.map(reason => <p key={reason}>{reason}</p>)}</details>
  </section>;
}
