// Contracts transcribed from the locked FastAPI response schemas. Defaults are emitted on the wire.
import { object, list, choice, boolean, date, dictionary, digest, domainId, either, finite, fraction, id, integer, matching, nullable, range, string, type Output } from "./readers";

export const Health = object({
  status: choice("ok"),
  api_version: choice("v1"),
  synthetic: choice(true),
});
export type Health = Output<typeof Health>;

export const Delay = object({
  receipt_id: domainId,
  days: range(1),
});
export type Delay = Output<typeof Delay>;

export const Closure = object({
  source: domainId,
  destination: domainId,
});
export type Closure = Output<typeof Closure>;

export const TransitDelay = object({
  source: domainId,
  destination: domainId,
  days: range(0),
});
export type TransitDelay = Output<typeof TransitDelay>;

export const NetworkCase = object({
  id: domainId,
  demand_case: choice("base", "assumed_stress"),
  delays: list(Delay),
  closures: list(Closure),
  transit_delays: list(TransitDelay),
});
export type NetworkCase = Output<typeof NetworkCase>;

export const ProfileInfo = object({
  profile: choice("development", "signature"),
  revision: id,
  origin: date,
  demand_source: choice("forecast", "authored_demo"),
  assumptions: string,
  required_cases: list(NetworkCase),
  exploratory_ids: list(id),
});
export type ProfileInfo = Output<typeof ProfileInfo>;

export const Catalogue = object({
  synthetic: choice(true),
  items: list(ProfileInfo),
});
export type Catalogue = Output<typeof Catalogue>;

export const Context = object({
  profile: choice("development", "signature"),
  revision: id,
  snapshot_hash: digest,
  origin: date,
  seed: integer,
  synthetic: choice(true),
  demand_source: choice("forecast", "authored_demo"),
});
export type Context = Output<typeof Context>;

export const Facility = object({
  id: domainId,
  name: domainId,
  type: choice("clinic", "hub"),
  reserve_units_per_sku: range(0),
});
export type Facility = Output<typeof Facility>;

export const Facilities = object({
  context: Context,
  items: list(Facility),
});
export type Facilities = Output<typeof Facilities>;

export const SKU = object({
  id: domainId,
  name: domainId,
  strength: matching(/^(?:[1-9][0-9]*(?:\.[0-9]+)?|0\.0*[1-9][0-9]*)(?:mcg|mg|g)(?:\/(?:(?:[1-9][0-9]*(?:\.[0-9]+)?|0\.0*[1-9][0-9]*))?mL)?$/),
  formulation: choice("tablet"),
  unit: choice("tablet"),
  controlled: choice(false),
  temperature_sensitive: choice(false),
});
export type SKU = Output<typeof SKU>;

export const Medicines = object({
  context: Context,
  items: list(SKU),
});
export type Medicines = Output<typeof Medicines>;

export const InventoryRow = object({
  facility: domainId,
  batch: domainId,
  quantity: range(0),
  as_of: date,
  sku: id,
  expiry: date,
  status: choice("released", "quarantined", "recalled"),
});
export type InventoryRow = Output<typeof InventoryRow>;

export const Inventory = object({
  context: Context,
  items: list(InventoryRow),
  total: integer,
  next_offset: nullable(integer),
});
export type Inventory = Output<typeof Inventory>;

export const UnitRow = object({
  sku: id,
  units: range(0),
});
export type UnitRow = Output<typeof UnitRow>;

export const BenchmarkRow = object({
  strategy: id,
  case: id,
  unmet_by_sku: nullable(list(UnitRow)),
  unmet_units: range(0),
  worst_service: nullable(fraction),
  expiry_units: range(0),
  trip_cost_minor_units: range(0),
  dispatch_units: range(0),
  lines: range(0),
});
export type BenchmarkRow = Output<typeof BenchmarkRow>;

export const Benchmarks = object({
  context: Context,
  status: choice("preliminary", "unavailable"),
  source: string,
  rows: list(BenchmarkRow),
  held_out_status: choice("unavailable"),
  limitations: list(string),
});
export type Benchmarks = Output<typeof Benchmarks>;

export const ForecastPolicy = object({
  minimum_observations: range(1, 90),
  assumed_stress_multiplier: matching(/^\d+(?:\.\d+)?$/),
});
export type ForecastPolicy = Output<typeof ForecastPolicy>;

export const DailyForecast = object({
  facility: domainId,
  sku: domainId,
  model_version: choice("rolling-mean-v1"),
  policy: ForecastPolicy,
  reference_date: date,
  window_start: date,
  window_end: date,
  fallback_used: boolean,
  observed_days: range(0),
  missing_days: range(0),
  censored_days: range(0),
  observed_units: range(0),
  limitation: string,
  status: choice("forecast"),
  mean_units_per_day: fraction,
  dates: list(date),
  base_units: list(integer),
  assumed_stress_units: list(integer),
});
export type DailyForecast = Output<typeof DailyForecast>;

export const InsufficientEvidence = object({
  facility: domainId,
  sku: domainId,
  model_version: choice("rolling-mean-v1"),
  policy: ForecastPolicy,
  reference_date: date,
  window_start: date,
  window_end: date,
  fallback_used: boolean,
  observed_days: range(0),
  missing_days: range(0),
  censored_days: range(0),
  observed_units: range(0),
  limitation: string,
  status: choice("insufficient_evidence"),
  reason: string,
});
export type InsufficientEvidence = Output<typeof InsufficientEvidence>;

export const BatchDay = object({
  batch: string,
  opening: range(0),
  withdrawn: range(0),
  arrivals: range(0),
  rejected_arrivals: range(0),
  expired: range(0),
  consumed: range(0),
  closing: range(0),
  usable_closing: range(0),
});
export type BatchDay = Output<typeof BatchDay>;

export const ProjectionDay = object({
  day: date,
  batches: list(BatchDay),
  demand: range(0),
  consumed: range(0),
  unmet: range(0),
  closing_usable: range(0),
  reserve_shortfall: range(0),
  opening: integer,
  arrivals: integer,
  expiry_waste: integer,
  closing: integer,
});
export type ProjectionDay = Output<typeof ProjectionDay>;

export const Projection = object({
  facility: domainId,
  sku: domainId,
  model_version: choice("daily-fefo-v1"),
  demand_case: choice("base", "assumed_stress"),
  reserve_units: range(0),
  days: list(ProjectionDay),
  first_unmet_date: nullable(date),
  total_unmet: range(0),
  reserve_breach_dates: list(date),
});
export type Projection = Output<typeof Projection>;

export const Envelope = object({
  facility: domainId,
  sku: domainId,
  destination: domainId,
  status: choice("verified", "no_transferable_stock", "insufficient_evidence"),
  maximum_units: nullable(range(0)),
  eligible_units: dictionary(integer),
  withdrawal: dictionary(integer),
  committed_by_batch: dictionary(integer),
  limiting_case: nullable(string),
  limiting_date: nullable(date),
  reason: string,
  eligibility_reasons: list(string),
  baseline: dictionary(Projection),
  candidate: dictionary(Projection),
});
export type Envelope = Output<typeof Envelope>;

export const ForecastResult = object({
  context: Context,
  estimate: either(DailyForecast, InsufficientEvidence),
  projections: list(Projection),
  envelope: nullable(Envelope),
});
export type ForecastResult = Output<typeof ForecastResult>;

export const Allocation = object({
  source: domainId,
  destination: domainId,
  sku: domainId,
  batch: domainId,
  physical_upper_bound: range(1),
  arrivals: dictionary(date),
  trip_cost_minor_units: range(0),
  dispatch: date,
  units: range(1),
});
export type Allocation = Output<typeof Allocation>;

export const StageResult = object({
  name: string,
  maximize: boolean,
  status: string,
  value: nullable(integer),
  bound: nullable(integer),
  locked: boolean,
  seconds: finite,
});
export type StageResult = Output<typeof StageResult>;

export const SolverView = object({
  source: choice("producer"),
  solver_status: choice("NOT_RUN", "OPTIMAL", "FEASIBLE", "UNKNOWN", "INFEASIBLE", "MODEL_INVALID"),
  solver_version: string,
  workers: choice(1),
  solver_seed: integer,
  budget_seconds: finite,
  runtime_seconds: finite,
  best_bound: nullable(integer),
  stages: list(StageResult),
  incomplete_stages: list(string),
  lexicographic_optimal: boolean,
});
export type SolverView = Output<typeof SolverView>;

export const Objectives = object({
  unmet: range(0),
  service: nullable(range(0)),
  expiry: range(0),
  cost: range(0),
  units: range(0),
  lines: range(0),
  exact_unmet: fraction,
  exact_service: nullable(fraction),
  exact_expiry: fraction,
});
export type Objectives = Output<typeof Objectives>;

export const PlanRef = object({
  profile: choice("development", "signature"),
  revision: id,
  decision_digest: digest,
});
export type PlanRef = Output<typeof PlanRef>;

export const PlanResult = object({
  context: Context,
  status: choice("candidate_unvalidated", "no_transfer", "insufficient_evidence", "rejected"),
  reason: string,
  allocations: list(Allocation),
  solver: SolverView,
  baseline: nullable(Objectives),
  returned: nullable(Objectives),
  plan_ref: nullable(PlanRef),
  continuation_reason: nullable(string),
});
export type PlanResult = Output<typeof PlanResult>;

export const Finding = object({
  code: string,
  metric: string,
  observed: nullable(either(integer, string)),
  expected: nullable(either(integer, string)),
  case: nullable(string),
  facility: nullable(string),
  sku: nullable(string),
  day: nullable(date),
  batch: nullable(string),
});
export type Finding = Output<typeof Finding>;

export const PairServiceView = object({
  case: id,
  facility: id,
  sku: id,
  demand: integer,
  served: integer,
  unresolved: integer,
  service: nullable(fraction),
  first_unmet: nullable(date),
  stockout_days: integer,
});
export type PairServiceView = Output<typeof PairServiceView>;

export const ExpiryRow = object({
  sku: id,
  units: range(0),
  case: id,
});
export type ExpiryRow = Output<typeof ExpiryRow>;

export const MetricsView = object({
  scores: Objectives,
  pairs: list(PairServiceView),
  expiry_by_case_sku: list(ExpiryRow),
});
export type MetricsView = Output<typeof MetricsView>;

export const PairDayView = object({
  facility: id,
  sku: id,
  day: date,
  demand: integer,
  served: integer,
  unmet: integer,
  usable: integer,
  reserve_shortfall: integer,
});
export type PairDayView = Output<typeof PairDayView>;

export const DailyComparisonView = object({
  case: id,
  baseline: PairDayView,
  candidate: PairDayView,
  donor_only: nullable(PairDayView),
  unmet_change: integer,
  reserve_change: integer,
  incremental_unmet: integer,
  incremental_reserve: integer,
});
export type DailyComparisonView = Output<typeof DailyComparisonView>;

export const RequiredView = object({
  status: choice("rejected", "abstained", "no_transfer", "passed_modeled_checks"),
  reasons: list(Finding),
  baseline: nullable(MetricsView),
  candidate: nullable(MetricsView),
  daily: list(DailyComparisonView),
});
export type RequiredView = Output<typeof RequiredView>;

export const ValidationResult = object({
  context: Context,
  required: RequiredView,
  human_review: choice("pending_simulated_review"),
  dispatch_authorized: choice(false),
});
export type ValidationResult = Output<typeof ValidationResult>;

export const BlockedLineView = object({
  allocation: Allocation,
  reason: Finding,
});
export type BlockedLineView = Output<typeof BlockedLineView>;

export const RiskDayView = object({
  baseline: PairDayView,
  candidate: PairDayView,
  donor: boolean,
  recipient: boolean,
  incremental_unmet: integer,
  incremental_reserve: integer,
  baseline_expiry: integer,
  candidate_expiry: integer,
});
export type RiskDayView = Output<typeof RiskDayView>;

export const ChallengeView = object({
  id: id,
  status: choice("evaluated", "risk", "blocked", "rejected", "incomplete"),
  reasons: list(Finding),
  blocked: list(BlockedLineView),
  daily: nullable(list(RiskDayView)),
  baseline_unmet_units: nullable(integer),
  candidate_unmet_units: nullable(integer),
});
export type ChallengeView = Output<typeof ChallengeView>;

export const SimulationResult = object({
  context: Context,
  required: RequiredView,
  human_review: choice("pending_simulated_review"),
  dispatch_authorized: choice(false),
  exploratory: list(ChallengeView),
  reasons: list(Finding),
  review_required: boolean,
  incomplete: boolean,
});
export type SimulationResult = Output<typeof SimulationResult>;

export const EvidenceEnvelope = object({
  content_digest: digest,
  human_review: choice("pending_simulated_review"),
  payload: dictionary((item: unknown) => item),
  summary: string,
});
export type EvidenceEnvelope = Output<typeof EvidenceEnvelope>;

export const ErrorDetail = object({
  code: id,
  message: string,
  field: nullable(id),
  retryable: boolean,
});
export type ErrorDetail = Output<typeof ErrorDetail>;

export const ErrorResponse = object({
  error: ErrorDetail,
});
export type ErrorResponse = Output<typeof ErrorResponse>;

export type Selector = Pick<Context, "profile" | "revision">;
export type InventoryQuery = Selector & { facility?: string; sku?: string; offset?: number; limit?: number };
export type ForecastRequest = Selector & { facility: string; sku: string; destination?: string };
export type ValidationRequest = { plan_ref: PlanRef };
export type SimulationRequest = ValidationRequest & { challenge_id?: string };
export type ReportRequest = SimulationRequest & { format: "json" | "summary" };
