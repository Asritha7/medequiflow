import { ApiError } from "../api/client";
import type { ForecastResult } from "../api/types";

function incomplete(): never {
  throw new ApiError("invalid_response", "The forecast response has incomplete or inconsistent dated projections.");
}

export function projectionView(result: ForecastResult) {
  const { estimate, projections } = result;
  if (estimate.reference_date !== result.context.origin) incomplete();
  if (estimate.status === "insufficient_evidence") {
    if (projections.length || result.envelope !== null) incomplete();
    return null;
  }
  const base = projections.find(p => p.demand_case === "base");
  const stress = projections.find(p => p.demand_case === "assumed_stress");
  if (projections.length !== 2 || !base || !stress || base.reserve_units !== stress.reserve_units ||
      [estimate.dates, estimate.base_units, estimate.assumed_stress_units, base.days, stress.days].some(a => a.length !== 7)) incomplete();
  const rows = estimate.dates.map((date, i) => {
    const b = base.days[i], s = stress.days[i];
    if (Date.parse(date) !== Date.parse(estimate.reference_date) + i * 86400000 ||
        date !== b.day || date !== s.day || estimate.base_units[i] !== b.demand || estimate.assumed_stress_units[i] !== s.demand) incomplete();
    return { date, base: b.closing_usable, stress: s.closing_usable, reserve: base.reserve_units };
  });
  return { rows, base, stress };
}
export type ProjectionView = NonNullable<ReturnType<typeof projectionView>>;
