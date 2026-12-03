import { renderToStaticMarkup } from "react-dom/server";
import { expect, it } from "vitest";
import type { ChallengeView, RiskDayView, SimulationResult } from "../api/types";
import { Results, skuOutcomes } from "./ScenarioLaboratory";

const baseline = { facility: "F01", sku: "A", day: "2026-12-01", demand: 5, served: 2, unmet: 3, usable: 0, reserve_shortfall: 1 };
const row: RiskDayView = {
  baseline, candidate: { ...baseline, served: 5, unmet: 0 }, donor: false, recipient: true,
  incremental_unmet: 0, incremental_reserve: 0, baseline_expiry: 0, candidate_expiry: 0
};
const challenge: ChallengeView = {
  id: "closed", status: "blocked", daily: null, blocked: [], reasons: [],
  baseline_unmet_units: 3, candidate_unmet_units: null
};
const result: SimulationResult = {
  context: { profile: "signature", revision: "r", snapshot_hash: "a".repeat(64), origin: baseline.day, seed: 1, synthetic: true, demand_source: "authored_demo" },
  required: { status: "passed_modeled_checks", baseline: null, candidate: null, daily: [], reasons: [] },
  exploratory: [challenge], reasons: [], review_required: true, incomplete: false, human_review: "pending_simulated_review", dispatch_authorized: false
};

it("keeps exact-SKU totals distinct across facilities and dates", () => {
  const next = { ...baseline, facility: "F02", sku: "B", unmet: 7 };
  expect(skuOutcomes([row, { ...row, baseline: next, candidate: { ...next, unmet: 2 } }])).toEqual([
    ["A", { baseline: 3, candidate: 0 }], ["B", { baseline: 7, candidate: 2 }]
  ]);
});
it.each([
  ["blocked", 3, null], ["rejected", null, null], ["incomplete", null, null], ["evaluated", 0, 0]
] as const)("shows %s with independent nullable arms and the required verdict", (status, b, c) => {
  const html = renderToStaticMarkup(<Results profile="signature" result={{
    ...result, incomplete: status === "incomplete",
    exploratory: [{ ...challenge, status, baseline_unmet_units: b, candidate_unmet_units: c }]
  }} />);
  expect(html).toContain("<strong>" + (b ?? "Unavailable") + "</strong>");
  expect(html).toContain("<strong>" + (c ?? "Unavailable") + "</strong>");
  expect(html).toContain("Passed required modeled checks");
  expect(html).toContain(status);
  expect(html).toContain("Matched dated outcomes unavailable");
});
it("preserves diagnosed empty results and does not draw a comparison", () => {
  const html = renderToStaticMarkup(<Results profile="development" result={{ ...result, incomplete: true, exploratory: [] }} />);
  expect(html).toContain("Assessment incomplete");
  expect(html).toContain("No exploratory cases returned.");
  expect(html).not.toContain("case-grid");
});
