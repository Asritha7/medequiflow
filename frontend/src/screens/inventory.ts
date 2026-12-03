import { ApiError } from "../api/client";
import type { Facility, InventoryRow, SKU } from "../api/types";
import type { Workspace } from "../state/decision";

export const pageSize = 12;
export type Filters = { facility: string; sku: string; status: InventoryRow["status"] | "" };
export const allBatches: Filters = { facility: "", sku: "", status: "" };
export type Network = {
  facilities: readonly Facility[]; medicines: readonly SKU[]; rows: readonly InventoryRow[]; batches: number;
};

export async function loadNetwork(workspace: Workspace, signal: AbortSignal): Promise<Network> {
  const selected = workspace.snapshot().selected;
  const [facilities, medicines] = await Promise.all([workspace.facilities(), workspace.medicines()]);
  const sites = new Set(facilities.items.map(site => site.id));
  const products = new Set(medicines.items.map(product => product.id));
  const rows: InventoryRow[] = [];
  let offset: number | null = 0;
  let total: number | undefined;
  do {
    signal.throwIfAborted();
    if (workspace.snapshot().selected !== selected) throw new ApiError("cancelled", "Profile selection changed.");
    const page = await workspace.inventory({ offset, limit: 200 });
    signal.throwIfAborted();
    if ((total !== undefined && total !== page.total) || page.total > 480 ||
        page.items.some(row => !sites.has(row.facility) || !products.has(row.sku))) {
      throw new ApiError("invalid_response", "Inventory does not match the selected catalogues.");
    }
    rows.push(...page.items);
    total = page.total;
    offset = page.next_offset;
    if (offset !== null && (!page.items.length || offset !== rows.length || offset >= total))
      throw new ApiError("invalid_response", "Inventory pagination is inconsistent.");
  } while (offset !== null);
  if (rows.length !== total) throw new ApiError("invalid_response", "The inventory snapshot is incomplete.");
  return { facilities: facilities.items, medicines: medicines.items, rows, batches: new Set(rows.map(row => row.batch)).size };
}

// Offsets index the API's facility/SKU-filtered order, before the local status filter.
// Each navigation action requests one original server page, even for sparse statuses.
export function matchingPages(rows: readonly InventoryRow[], filters: Filters) {
  const scoped = rows.filter(row => (!filters.facility || row.facility === filters.facility) && (!filters.sku || row.sku === filters.sku));
  const offsets = new Set<number>();
  let matches = 0;
  scoped.forEach((row, index) => {
    if (!filters.status || row.status === filters.status) {
      offsets.add(Math.floor(index / pageSize) * pageSize);
      matches++;
    }
  });
  return { offsets: [...offsets], matches, scoped };
}
export function eligibility(row: InventoryRow) {
  if (row.status !== "released") return "Excluded by lot status";
  if (row.expiry <= row.as_of) return "Expired by inventory date";
  return "Requires route and donor checks";
}
