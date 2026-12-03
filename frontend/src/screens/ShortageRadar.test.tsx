import { renderToStaticMarkup } from "react-dom/server";
import { expect, it, vi } from "vitest";
import { ApiClient } from "../api/client";
import type { DailyForecast, Envelope, ForecastResult, ProfileInfo, Projection } from "../api/types";
import { Workspace } from "../state/decision";
import { EnvelopePanel, ForecastEvidence } from "./ShortageRadar";
import { projectionView } from "./projection";

const dates = Array.from({ length: 7 }, (_, i) => "2026-12-0" + (i + 1));
const estimate: DailyForecast = { status: "forecast", facility: "F01", sku: "S01", reference_date: dates[0],
  model_version: "rolling-mean-v1", policy: { minimum_observations: 14, assumed_stress_multiplier: "1.30" },
  window_start: "2026-11-03", window_end: "2026-11-30", observed_days: 24, observed_units: 0, missing_days: 3,
  censored_days: 1, fallback_used: false, limitation: "Test limitation", mean_units_per_day: "0", dates,
  base_units: dates.map(() => 0), assumed_stress_units: dates.map(() => 0) };
const projection: Projection = { facility: "F01", sku: "S01", model_version: "daily-fefo-v1", demand_case: "base", reserve_units: 4,
  days: dates.map(day => ({ day, batches: [], demand: 0, consumed: 0, unmet: 0, closing_usable: 0, reserve_shortfall: 4,
    opening: 0, arrivals: 0, expiry_waste: 0, closing: 0 })), first_unmet_date: null, total_unmet: 0, reserve_breach_dates: dates };
const result: ForecastResult = { context: { profile: "development", revision: "rev", origin: dates[0], seed: 1,
  synthetic: true, snapshot_hash: "a".repeat(64), demand_source: "forecast" }, estimate,
  projections: [projection, { ...projection, demand_case: "assumed_stress" }], envelope: null };

it("aligns seven chart dates and keeps zero closing and reserve shortfalls distinct from unmet demand", () => {
  const view = projectionView({ ...result, projections: [...result.projections].reverse() })!;
  expect(view.rows).toEqual(dates.map(date => ({ date, base: 0, stress: 0, reserve: 4 })));
  const html = renderToStaticMarkup(<ForecastEvidence forecast={result} view={view} requestedEnvelope={false} unit="tablet" />);
  for (const text of ["None in modeled horizon", "Reserve shortfall", "Usable closing", "Observed zero-consumption", "uncalibrated 30% uplift", "Stockout-censored"])
    expect(html).toContain(text);
});
it.each([[], [projection], [projection, projection], [projection, { ...projection, demand_case: "assumed_stress" as const, days: projection.days.slice(1) }]])(
  "rejects missing, duplicate or shortened projections", (...projections) => {
    expect(() => projectionView({ ...result, projections: projections as Projection[] })).toThrow();
  });
it("rejects mismatched dated series and demand vectors", () => {
  expect(() => projectionView({ ...result, estimate: { ...estimate, dates: [...dates].reverse() } })).toThrow();
  expect(() => projectionView({ ...result, estimate: { ...estimate, base_units: dates.map(() => 9) } })).toThrow();
});
it("retains the abstention reason and observed coverage without presenting a projection or assessed maximum", () => {
  const adjusted: ForecastResult = { ...result, projections: [], estimate: {
    facility: estimate.facility, sku: estimate.sku, reference_date: estimate.reference_date, model_version: estimate.model_version,
    policy: estimate.policy, window_start: estimate.window_start, window_end: estimate.window_end, observed_days: 2, observed_units: 0,
    missing_days: 25, censored_days: 1, fallback_used: true, limitation: estimate.limitation, status: "insufficient_evidence", reason: "Only two usable days"
  } };
  const view = projectionView(adjusted);
  expect(view).toBeNull();
  const html = renderToStaticMarkup(<ForecastEvidence forecast={adjusted} view={view} requestedEnvelope unit="tablet" />);
  expect(html).toContain("Only two usable days");
  expect(html).toContain("no assessed route maximum");
  expect(html).not.toContain("None in modeled horizon");
});
it("displays the route witness and distinguishes a confirmed zero from an unassessed maximum", () => {
  const e: Envelope = { facility: "F03", destination: "F01", sku: "S01", status: "verified", maximum_units: 4,
    reason: "5 additional units breach reserve", eligible_units: { B1: 9 }, withdrawal: { B1: 4 }, committed_by_batch: {},
    eligibility_reasons: [], limiting_case: "stress", limiting_date: dates[6], baseline: {}, candidate: {} };
  const html = renderToStaticMarkup(<EnvelopePanel envelope={e} unit="tablet" />);
  for (const text of ["B1", "4 tablet units", "4 modeled withdrawal", "stress", dates[6], e.reason, "cannot be added"]) expect(html).toContain(text);
  for (const [maximum_units, label] of [[0, "0 tablet units"], [null, "Unavailable"]] as const) {
    expect(renderToStaticMarkup(<EnvelopePanel unit="tablet" envelope={{ ...e, status: maximum_units === null ? "insufficient_evidence" : "no_transferable_stock", maximum_units }} />)).toContain(label);
  }
});
it("rejects authored forecasts, clears cross-profile handoff and recovers only on explicit forecast retry", async () => {
  const dev: ProfileInfo = { profile: "development", revision: "rev", origin: dates[0], demand_source: "forecast", required_cases: [], exploratory_ids: [], assumptions: "test" };
  const signature: ProfileInfo = { ...dev, profile: "signature", demand_source: "authored_demo" };
  const send = vi.fn<typeof fetch>().mockResolvedValueOnce(Response.json({ synthetic: true, items: [dev, signature] }));
  const workspace = new Workspace(new ApiClient(send));
  await workspace.refresh("catalogue");
  const pair = { facility: "F01", sku: "S01" };
  await expect(workspace.forecast(pair)).rejects.toMatchObject({ code: "unavailable" });
  expect(send).toHaveBeenCalledTimes(1);
  workspace.setRadarPair(pair.facility, pair.sku);
  expect(workspace.snapshot().radarPair).toEqual(pair);
  workspace.select(dev);
  expect(workspace.snapshot().radarPair).toBeNull();
  send.mockRejectedValueOnce(new Error()).mockResolvedValueOnce(Response.json(result));
  await expect(workspace.forecast(pair)).rejects.toMatchObject({ code: "transport" });
  expect(send).toHaveBeenCalledTimes(2);
  expect(projectionView(await workspace.forecast(pair))?.rows).toHaveLength(7);
  expect(JSON.parse(String(send.mock.calls[2][1]?.body))).toEqual({ profile: "development", revision: "rev", ...pair });
});

it("cancels a pending development forecast when its profile is replaced and rejects a late response", async () => {
  const development: ProfileInfo = { profile: "development", revision: "rev", origin: dates[0], demand_source: "forecast",
    required_cases: [], exploratory_ids: [], assumptions: "test" };
  const signature: ProfileInfo = { ...development, profile: "signature", demand_source: "authored_demo" };
  const send = vi.fn<typeof fetch>().mockResolvedValueOnce(Response.json({ synthetic: true, items: [development, signature] }));
  const workspace = new Workspace(new ApiClient(send));
  await workspace.refresh("catalogue");
  workspace.select(development);
  let finish!: (response: Response) => void;
  send.mockImplementationOnce(() => new Promise(resolve => { finish = resolve; }));
  const pair = { facility: "F01", sku: "S01" };
  const late = workspace.forecast(pair);
  await expect(workspace.forecast(pair)).rejects.toMatchObject({ code: "busy" });
  workspace.select(signature);
  expect(send.mock.calls[1][1]?.signal?.aborted).toBe(true);
  finish(Response.json(result));
  await expect(late).rejects.toMatchObject({ code: "cancelled" });
  expect(workspace.snapshot()).toMatchObject({ selected: signature, context: null, error: null, pending: null });
});
