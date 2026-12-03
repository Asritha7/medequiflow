import { expect, it, vi } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import { ApiClient } from "../api/client";
import type { Facility, InventoryRow, ProfileInfo, SKU } from "../api/types";
import { Workspace } from "../state/decision";
import { InventoryTable } from "./CommandCentre";
import { allBatches, eligibility, loadNetwork, matchingPages, type Network } from "./inventory";

const signature: ProfileInfo = { profile: "signature", revision: "test", origin: "2026-11-30", demand_source: "authored_demo",
  assumptions: "Test", required_cases: [], exploratory_ids: [] };
const development: ProfileInfo = { ...signature, profile: "development", demand_source: "forecast" };
const context = { profile: "signature", revision: "test", origin: signature.origin, demand_source: signature.demand_source,
  seed: 1, synthetic: true, snapshot_hash: "a".repeat(64) };
const site: Facility = { id: "F01", name: "Clinic", type: "clinic", reserve_units_per_sku: 10 };
const medicine: SKU = { id: "S01", name: "Medicine", strength: "25mg", formulation: "tablet", unit: "tablet", controlled: false, temperature_sensitive: false };
const lot: InventoryRow = { batch: "B01", facility: site.id, sku: medicine.id, status: "released",
  quantity: 0, as_of: "2026-11-28", expiry: "2027-06-01" };
const network: Network = { facilities: [site], medicines: [medicine], rows: [lot], batches: 1 };
async function setup() {
  const send = vi.fn<typeof fetch>().mockResolvedValueOnce(Response.json({ synthetic: true, items: [signature, development] }));
  const store = new Workspace(new ApiClient(send)); await store.refresh("catalogue");
  return { send, store };
}
function catalogues(send: ReturnType<typeof vi.fn<typeof fetch>>) {
  send.mockResolvedValueOnce(Response.json({ context, items: [site, { ...site, id: "F02" }] }))
    .mockResolvedValueOnce(Response.json({ context, items: [medicine] }));
}
it("derives profile-wide distinct batch and catalogue counts across server pages", async () => {
  const { send, store } = await setup(); catalogues(send);
  const first = Array.from({ length: 200 }, (_, i) => ({ ...lot, batch: "B" + i }));
  send.mockResolvedValueOnce(Response.json({ context, items: first, total: 201, next_offset: 200 }))
    .mockResolvedValueOnce(Response.json({ context, items: [{ ...first[0], facility: "F02" }], total: 201, next_offset: null }));
  const result = await loadNetwork(store, new AbortController().signal);
  expect([result.facilities.length, result.medicines.length, result.batches]).toEqual([2, 1, 200]);
  expect(result.rows).toHaveLength(201);
  expect(send.mock.calls.at(-1)?.[0]).toContain("offset=200");
});
it("uses filtered server offsets even when a matching status first appears on a later page", () => {
  const rows = Array.from({ length: 32 }, (_, i) => ({ ...lot, facility: i < 4 ? "F02" : "F01", status: i === 29 ? "recalled" as const : lot.status }));
  const matched = matchingPages(rows, { facility: "F01", sku: "S01", status: "recalled" });
  expect(matched).toMatchObject({ matches: 1, offsets: [24] });
  expect(matchingPages(rows, allBatches).offsets).toEqual([0, 12, 24]);
  expect(matchingPages(rows, { ...allBatches, status: "quarantined" })).toMatchObject({ matches: 0, offsets: [] });
});
it("keeps row dates, exact strength and physical units alongside unresolved eligibility", () => {
  const html = renderToStaticMarkup(<InventoryTable rows={[lot]} network={network} onRadar={() => {}} />);
  for (const value of [lot.as_of, lot.expiry, medicine.strength, medicine.unit, "Opening quantity", "Requires route and donor checks"]) expect(html).toContain(value);
  expect(eligibility({ ...lot, quantity: 900, status: "quarantined" })).toContain("Excluded");
  expect(eligibility({ ...lot, expiry: lot.as_of })).toContain("Expired");
});
it("rejects incomplete pages and allows an explicit retry returning a genuine empty inventory", async () => {
  const { send, store } = await setup(); catalogues(send);
  send.mockResolvedValueOnce(Response.json({ context, items: [], total: 9, next_offset: null }));
  await expect(loadNetwork(store, new AbortController().signal)).rejects.toMatchObject({ code: "invalid_response" });
  catalogues(send); send.mockResolvedValueOnce(Response.json({ context, items: [], total: 0, next_offset: null }));
  expect(await loadNetwork(store, new AbortController().signal)).toMatchObject({ batches: 0, rows: [] });
});
it("discards late inventory after a profile switch and clears the Radar pair", async () => {
  const { send, store } = await setup(); catalogues(send);
  let finish!: (response: Response) => void;
  send.mockImplementationOnce(() => new Promise(resolve => { finish = resolve; }));
  const network = loadNetwork(store, new AbortController().signal);
  await vi.waitFor(() => expect(send).toHaveBeenCalledTimes(4));
  store.setRadarPair(site.id, medicine.id); store.select(development);
  finish(Response.json({ context, items: [lot], total: 1, next_offset: null }));
  await expect(network).rejects.toMatchObject({ code: "cancelled" });
  expect(store.snapshot()).toMatchObject({ selected: development, context: null, radarPair: null });
});
