import { renderToStaticMarkup } from "react-dom/server";
import { expect, it } from "vitest";
import { BenchmarkPanel, difference, RequiredImpact } from "./ImpactEvidence";
import type { Benchmarks, ProfileInfo, RequiredView } from "../api/types";

const context = { profile: "development", revision: "r", origin: "2026-12-01", seed: 1, snapshot_hash: "a".repeat(64), synthetic: true, demand_source: "forecast" } as const;
const profile: ProfileInfo = { ...context, required_cases: [{ id: "base", demand_case: "base", delays: [], closures: [], transit_delays: [] }], exploratory_ids: ["closed"], assumptions: "Synthetic" };
const result: Benchmarks = {
  context, status: "preliminary", source: "published source", held_out_status: "unavailable", limitations: ["Only aggregate unmet is published."],
  rows: ["none", "nearest", "largest", "primary", "full"].map(strategy => ({ case: "base", strategy, unmet_units: 9, unmet_by_sku: null, worst_service: "1/3", expiry_units: 0, trip_cost_minor_units: 15, dispatch_units: 5, lines: 1 }))
};

it("renders five separately named strategies with published granularity, source and caveats", () => {
  const html = renderToStaticMarkup(<BenchmarkPanel value={result} />);
  for (const phrase of ["No transfer", "Nearest-first", "Largest-surplus-first", "Primary-only optimization", "Full ContinuityProof optimization",
    "published source", "Only aggregate unmet is published.", "1/3", "Unavailable", "minor units", "Held-out evaluation"]) expect(html).toContain(phrase);
});
it("keeps unavailable benchmark responses free of successful comparison rows", () => {
  const html = renderToStaticMarkup(<BenchmarkPanel value={{ ...result, status: "unavailable", rows: [] }} />);
  expect(html).toContain("Benchmark results unavailable"); expect(html).not.toContain("<table");
});
it("preserves signs, equal values, unavailable arms and large exact rational differences", () => {
  expect(difference(7, 0)).toBe("-7"); expect(difference("3/7", "1")).toBe("+4/7");
  expect(difference("1/7", "1/7")).toBe("0"); expect(difference(null, 0)).toBeNull();
  expect(difference("9007199254740992/9007199254740993", "1")).toBe("+1/9007199254740993");
});
it("keeps an abstention and its dated finding visible with unavailable matched effects", () => {
  const v: RequiredView = { status: "abstained", baseline: null, candidate: null, daily: [], reasons: [{ code: "INPUT_MISSING", metric: "evidence", observed: null, expected: 1, case: "base", facility: "A", sku: "X", day: context.origin, batch: null }] };
  const html = renderToStaticMarkup(<RequiredImpact value={v} profile={profile} />);
  expect(html).toContain("INPUT_MISSING"); expect(html).toContain(context.origin); expect(html).toContain("Unavailable");
  expect(html).not.toContain("<strong>0</strong>");
});
