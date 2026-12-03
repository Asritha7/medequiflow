import { renderToStaticMarkup } from "react-dom/server";
import { expect, it } from "vitest";
import type { Allocation, MetricsView, PlanResult, RequiredView } from "../api/types";
import { Assessment, Candidate, caseTotals, networkRoutes } from "./PlannerEvidence";

const line: Allocation = { source: "A", destination: "B", sku: "X", units: 7, batch: "L", dispatch: "2026-12-01", arrivals: { base: "2026-12-02", delay: "2026-12-03" }, trip_cost_minor_units: 35, physical_upper_bound: 20 };
const scores = { unmet: 0, service: null, expiry: 0, cost: 35, units: 7, lines: 1, exact_unmet: "0", exact_service: null, exact_expiry: "0" };
const plan: PlanResult = {
  context: { profile: "signature", revision: "test", synthetic: true, origin: line.dispatch, demand_source: "authored_demo", seed: 5, snapshot_hash: "a".repeat(64) },
  status: "candidate_unvalidated", allocations: [line], reason: "Producer returned a candidate.", solver: {
    source: "producer", solver_status: "FEASIBLE", solver_version: "test",
    workers: 1, solver_seed: 1, budget_seconds: 5, runtime_seconds: 5, best_bound: null, stages: [], incomplete_stages: ["service"], lexicographic_optimal: false
  },
  baseline: null, returned: scores, plan_ref: null, continuation_reason: "Incomplete stages."
};
const pair = { case: "base", facility: "A", sku: "X", demand: 10, served: 7, unresolved: 3, service: "7/10", first_unmet: line.dispatch, stockout_days: 1 };
const arm: MetricsView = { scores, pairs: [pair, { ...pair, facility: "B" }, { ...pair, sku: "Y" }, { ...pair, case: "delay" }], expiry_by_case_sku: [{ case: "base", sku: "X", units: 0 }] };

it("combines only identical directed route and SKU quantities across batch lines", () => {
  const extra = { ...line, batch: "L2", units: 5 };
  expect(networkRoutes([line, extra, { ...extra, sku: "Y" }, { ...extra, source: "B", destination: "A" }])).toEqual([
    { source: "A", destination: "B", sku: "X", units: 12 }, { source: "A", destination: "B", sku: "Y", units: 5 }, { source: "B", destination: "A", sku: "X", units: 5 }]);
  expect(networkRoutes([])).toEqual([]);
});
it("compares exact case and SKU rows, preserving zero and unavailable values", () => {
  expect(caseTotals(arm, "base", "X")).toEqual({ unmet: 6, expiry: 0 });
  expect(caseTotals(arm, "delay", "X")).toEqual({ unmet: 3, expiry: null });
  expect(caseTotals(null, "base", "X")).toEqual({ unmet: null, expiry: null });
});
it("retains case-specific arrivals and incomplete producer evidence without a verifier verdict", () => {
  const html = renderToStaticMarkup(<Candidate plan={plan} medicines={[]} />);
  for (const text of ["Unvalidated solver candidate", "Batch-level shipment schedule", "delay · 2026-12-03", "FEASIBLE", "Incomplete stages · service", "Unavailable"])
    expect(html).toContain(text);
  expect(html).not.toContain("Passed required modeled checks");
});
it.each(["abstained", "rejected"] as const)("preserves %s findings and missing arms", status => {
  const value: RequiredView = { status, baseline: arm, candidate: null, daily: [], reasons: [{ code: "TEST_FINDING", metric: "inventory", observed: 0, expected: 5, case: "base", facility: "A", sku: "X", day: line.dispatch, batch: "L" }] };
  const html = renderToStaticMarkup(<Assessment plan={plan} value={value} cases={["base", "delay"]} />);
  expect(html).toContain(status === "abstained" ? "verifier abstained" : "Rejected");
  expect(html).toContain("TEST_FINDING");
  expect(html).toContain("Unavailable");
  expect(html).not.toContain("Passed required modeled checks");
});
it("keeps the no-transfer reason visible without inventing routes", () => {
  const html = renderToStaticMarkup(<Candidate plan={{ ...plan, status: "no_transfer", reason: "Zero dispatch selected.", allocations: [] }} medicines={[]} />);
  expect(html).toContain("Zero dispatch selected.");
  expect(html).not.toContain("route-map");
});
