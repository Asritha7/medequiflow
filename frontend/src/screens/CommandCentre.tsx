import { useCallback, useMemo, useState } from "react";
import { ApiError } from "../api/client";
import type { InventoryRow, ProfileInfo, SKU } from "../api/types";
import { Badge, Button, SelectField, SharedStatus, Skeleton } from "../components";
import { Recovery } from "../ConnectionControls";
import { useWorkspace } from "../state/context";
import { useRead } from "../state/useRead";
import { allBatches, eligibility, loadNetwork, matchingPages, pageSize, type Filters, type Network } from "./inventory";
import "./command-centre.css";

export function CommandCentre() {
  const { state: { selected, catalogue } } = useWorkspace();
  if (catalogue.status === "loading") return <Skeleton label="Discovering synthetic profiles" />;
  if (!selected) return <SharedStatus kind="unavailable" detail="Opening inventory requires an available synthetic profile." />;
  return <Dashboard key={selected.profile + "/" + selected.revision} profile={selected} />;
}

function Dashboard({ profile }: { profile: ProfileInfo }) {
  const { workspace, state: { context } } = useWorkspace();
  const load = useCallback((signal: AbortSignal) => loadNetwork(workspace, signal), [workspace]);
  const { state, retry } = useRead(load);
  if (state.status === "loading") return <Skeleton label="Loading catalogues and dated opening lots" />;
  if (state.status === "error") return <Recovery error={state.error} retry={retry} />;
  const network = state.data;
  return <div className="command">
    <section className="network-overview" aria-label="Network overview">
      <dl className="network-metrics">
        <div><dt>Facilities</dt><dd>{network.facilities.length}</dd></div>
        <div><dt>Medicine SKUs</dt><dd>{network.medicines.length}</dd></div>
        <div><dt>Inventory batches</dt><dd>{network.batches}</dd></div>
      </dl>
      <details className="provenance"><summary>Snapshot provenance · Reference date <time>{profile.origin}</time></summary>
        <dl><div><dt>Profile / revision</dt><dd>{profile.profile} / {profile.revision}</dd></div>
          <div><dt>Demand source</dt><dd>{profile.demand_source === "authored_demo" ? "Authored signature demand" : "Development forecast"}</dd></div>
          <div><dt>Required cases</dt><dd>{profile.required_cases.map(c => c.id).join(", ") || "None registered"}</dd></div>
          <div><dt>Snapshot SHA-256</dt><dd><code>{context?.snapshot_hash ?? "Unavailable"}</code></dd></div></dl>
        <p>{profile.assumptions}</p>
      </details>
    </section>
    <Ledger network={network} />
  </div>;
}

function skuLabel(medicine: SKU) {
  return `${medicine.name} · ${medicine.strength} ${medicine.formulation}`;
}

function Ledger({ network }: { network: Network }) {
  const { workspace } = useWorkspace();
  const [filters, setFilters] = useState(allBatches);
  const [pageIndex, setPageIndex] = useState(0);
  const { matches, offsets, scoped } = useMemo(() => matchingPages(network.rows, filters), [network, filters]);
  const offset = offsets[pageIndex];
  const load = useCallback(async () => {
    if (offset === undefined) return [];
    const page = await workspace.inventory({ facility: filters.facility || undefined, sku: filters.sku || undefined, offset, limit: pageSize });
    const expected = scoped.slice(offset, offset + pageSize);
    if (page.total !== scoped.length || expected.length !== page.items.length ||
        page.items.some((row, i) => row.batch !== expected[i].batch || row.facility !== expected[i].facility ||
          row.sku !== expected[i].sku || row.status !== expected[i].status))
      throw new ApiError("invalid_response", "The inventory page does not match the dated snapshot.");
    return page.items.filter(row => !filters.status || row.status === filters.status);
  }, [workspace, filters, offset, scoped]);
  const { state, retry } = useRead(load);
  function filter(next: Filters) { setPageIndex(0); setFilters(next); }
  return <>
    <section className="ledger" aria-labelledby="ledger-title">
      <div className="ledger-heading"><div><h2 id="ledger-title" tabIndex={-1}>Opening inventory</h2>
        <p>Physical stock at the recorded date. Transferable stock requires a separate donor and route assessment.</p></div></div>
      <div className="ledger-filters">
        <SelectField label="Facility" value={filters.facility} onChange={e => filter({ ...filters, facility: e.target.value })}>
          <option value="">All facilities</option>{network.facilities.map(f => <option key={f.id} value={f.id}>{f.id} · {f.name}</option>)}
        </SelectField>
        <SelectField label="Medicine" value={filters.sku} onChange={e => filter({ ...filters, sku: e.target.value })}>
          <option value="">All medicines</option>{network.medicines.map(m => <option key={m.id} value={m.id}>{m.id} · {skuLabel(m)}</option>)}
        </SelectField>
        <SelectField label="Batch status" value={filters.status} onChange={e => filter({ ...filters, status: e.target.value as Filters["status"] })}>
          <option value="">All statuses</option>{(["released","quarantined","recalled"] as const).map(s => <option key={s}>{s}</option>)}
        </SelectField>
        <Button className="secondary" disabled={!filters.facility && !filters.sku && !filters.status} onClick={() => filter(allBatches)}>Reset filters</Button>
      </div>
      {state.status === "loading" ? <Skeleton label="Loading inventory page" /> :
        state.status === "error" ? <Recovery error={state.error} retry={retry} /> :
        !state.data.length ? <div className="ledger-empty"><SharedStatus kind="empty" detail="No opening lots match this selection." /></div> :
        <InventoryTable rows={state.data} network={network} onRadar={(row) => workspace.setRadarPair(row.facility, row.sku)} />}
      <div className="ledger-pagination"><span aria-live="polite">{matches} matching lot records{offset !== undefined && ` · Page ${pageIndex + 1} of ${offsets.length}`}</span>
        <div><Button className="secondary" disabled={pageIndex === 0} onClick={() => setPageIndex(i => i - 1)}>Previous</Button>
          <Button className="secondary" disabled={pageIndex + 1 >= offsets.length} onClick={() => setPageIndex(i => i + 1)}>Next</Button></div></div>
    </section>
    <section className="network-catalogues" aria-label="Network catalogues">
      <details><summary>Facility catalogue</summary><ul>{network.facilities.map(f =>
        <li key={f.id}><strong>{f.name}</strong><span>{f.id} · {f.type}</span>
          <button onClick={() => { filter({ ...allBatches, facility: f.id }); document.getElementById("ledger-title")?.focus(); }}>View lots<span className="sr-only"> for {f.id}</span></button></li>)}</ul>
        {!network.facilities.length && <p>No facilities in this catalogue.</p>}</details>
      <details><summary>Medicine catalogue</summary><ul>{network.medicines.map(m =>
        <li key={m.id}><strong>{m.name}</strong><span>{m.id} · {m.strength} · {m.formulation} · unit: {m.unit}</span>
          <button onClick={() => { filter({ ...allBatches, sku: m.id }); document.getElementById("ledger-title")?.focus(); }}>View lots<span className="sr-only"> for {m.id}</span></button></li>)}</ul>
        {!network.medicines.length && <p>No medicines in this catalogue.</p>}</details>
    </section>
    <a className="command-link" href="#/continuity-planner">Continuity Planner →</a>
  </>;
}

export function InventoryTable({ rows, network, onRadar }: {
  rows: readonly InventoryRow[]; network: Network; onRadar: (row: InventoryRow) => void
}) {
  return <div className="ledger-scroll" role="region" aria-label="Opening inventory table" tabIndex={0}>
    <table><caption className="sr-only">Dated physical opening stock by exact SKU, facility and batch. Expand a batch for details.</caption>
      <thead><tr>{["Batch / facility", "Medicine", "Opening quantity", "Expiry", "Lot status"].map(h => <th key={h} scope="col">{h}</th>)}</tr></thead>
      <tbody>{rows.map(row => {
        const medicine = network.medicines.find(m => m.id === row.sku)!;
        const site = network.facilities.find(f => f.id === row.facility)!;
        return <tr key={row.facility + "/" + row.batch}>
          <td data-label="Batch / facility"><details><summary>{row.batch}</summary>
            <div className="lot-detail"><p>{site.name} · {site.type}</p><p>As of <time>{row.as_of}</time></p>
              <p>{eligibility(row)}</p><a href="#/shortage-radar" onClick={() => onRadar(row)}>Open Shortage Radar</a></div>
          </details><small>{row.facility}</small></td>
          <td data-label="Medicine"><strong>{medicine.name}</strong><small>{medicine.id} · {medicine.strength} · {medicine.formulation}</small></td>
          <td className="quantity" data-label="Opening quantity">{row.quantity} <small>{medicine.unit}</small></td>
          <td data-label="Expiry"><time>{row.expiry}</time></td><td data-label="Lot status"><Badge tone={row.status === "released" ? "neutral" : "warning"}>{row.status}</Badge></td>
        </tr>;
      })}</tbody>
    </table>
  </div>;
}
