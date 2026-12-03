import { ApiClient, ApiError, type Evidence } from "../api/client";
import { checkSummary, packetMetadata, type PacketMetadata } from "../api/packet";
import type * as W from "../api/types";

export type ReadState<T> = { status: "loading" } | { status: "error"; error: ApiError } | { status: "ready"; data: T };
type Bound<T> = { ref: W.PlanRef; data: T; challenge?: string };
type Snapshot = {
  radarPair: { facility: string; sku: string } | null;
  health: ReadState<W.Health>; catalogue: ReadState<W.Catalogue>; selected: W.ProfileInfo | null;
  context: W.Context | null; plan: W.PlanResult | null; assessment: Bound<W.RequiredView> | null;
  simulation: Bound<W.SimulationResult> | null; report: (Bound<Evidence> & { metadata?: PacketMetadata }) | null;
  pending: string | null; error: ApiError | null;
};
const cleared = { radarPair: null, context: null, plan: null, assessment: null, simulation: null, report: null, pending: null, error: null };
const failure = (e: unknown) => e instanceof ApiError ? e : new ApiError("unexpected", "Request failed.");
const cancelled = () => new ApiError("cancelled", "This request no longer owns the selected view.");
export const sameRef = (a: W.PlanRef, b: W.PlanRef) =>
  a.profile === b.profile && a.revision === b.revision && a.decision_digest === b.decision_digest;

export class Workspace {
  private value: Snapshot = { health: { status: "loading" }, catalogue: { status: "loading" }, selected: null, ...cleared };
  private listeners = new Set<() => void>();
  private requests = new Map<string, AbortController>();
  constructor(private readonly api = new ApiClient()) {}
  snapshot = () => this.value;
  subscribe = (listener: () => void) => { this.listeners.add(listener); return () => { this.listeners.delete(listener); }; };
  private update(fields: Partial<Snapshot>) {
    this.value = { ...this.value, ...fields };
    this.listeners.forEach(listener => listener());
  }
  private start(key: string) {
    this.requests.get(key)?.abort();
    const controller = new AbortController();
    this.requests.set(key, controller);
    return controller;
  }
  cancelScreen() {
    for (const [key, request] of this.requests) {
      if (key !== "health" && key !== "catalogue") { request.abort(); this.requests.delete(key); }
    }
    this.update({ pending: null, error: null });
  }
  cancelHeavy() {
    this.requests.get("heavy")?.abort();
    this.requests.delete("heavy");
    this.update({ pending: null, error: null });
  }
  dispose() {
    this.requests.forEach(controller => controller.abort());
    this.requests.clear();
  }
  async refresh(key: "health" | "catalogue") {
    const request = this.start(key);
    if (key === "catalogue") {
      this.cancelScreen();
      this.update({ selected: null, ...cleared, catalogue: { status: "loading" } });
    } else this.update({ health: { status: "loading" } });
    try {
      if (key === "health") {
        const data = await this.api.health(request.signal);
        if (!request.signal.aborted) this.update({ health: { status: "ready", data } });
      } else {
        const data = await this.api.scenarios(request.signal);
        if (request.signal.aborted) return;
        if (new Set(data.items.map(x => x.profile + "/" + x.revision)).size !== data.items.length)
          throw new ApiError("invalid_response", "Duplicate catalogue selector.");
        this.update({ catalogue: { status: "ready", data }, selected: data.items.find(x => x.profile === "signature") ?? data.items[0] ?? null });
      }
    } catch (e) {
      if (!request.signal.aborted) this.update({ [key]: { status: "error", error: failure(e) } });
    } finally { if (this.requests.get(key) === request) this.requests.delete(key); }
  }
  select(profile: W.Selector) {
    const catalogue = this.value.catalogue;
    const selected = catalogue.status === "ready" && catalogue.data.items.find(p => p.profile === profile.profile && p.revision === profile.revision);
    if (!selected) throw new ApiError("unknown_resource", "Select an available profile revision.");
    if (selected === this.value.selected) return;
    this.cancelScreen();
    this.update({ selected, ...cleared });
  }
  setRadarPair(facility: string, sku: string) {
    this.scope();
    this.update({ radarPair: { facility, sku } });
  }
  private scope() {
    if (!this.value.selected) throw new ApiError("unavailable", "Select a profile revision first.");
    return this.value.selected;
  }
  private bind(ctx: W.Context) {
    const selected = this.scope();
    const old = this.value.context;
    if (ctx.profile !== selected.profile || ctx.revision !== selected.revision || ctx.origin !== selected.origin ||
        ctx.demand_source !== selected.demand_source || (old && (old.snapshot_hash !== ctx.snapshot_hash || old.seed !== ctx.seed)))
      throw new ApiError("revision_conflict", "Response provenance changed. Rediscover the profile.");
    this.update({ context: ctx });
  }
  private ref(expected: W.PlanRef) {
    const ref = this.value.plan?.plan_ref;
    if (!ref || !sameRef(ref, expected)) throw new ApiError("decision_conflict", "Select the current completed decision.");
    return ref;
  }
  private challenge(id?: string) {
    if (id !== undefined && !this.scope().exploratory_ids.includes(id)) throw new ApiError("invalid_request", "Choose a registered challenge.");
  }
  private async run<T>(name: string, heavy: boolean, call: (signal: AbortSignal) => Promise<T>, commit: (value: T) => void) {
    const key = heavy ? "heavy" : name;
    if (heavy && this.requests.has(key)) throw new ApiError("busy", "An operation is already in progress.", 503);
    const request = this.start(key);
    if (heavy) this.update({ pending: name, error: null });
    try {
      const value = await call(request.signal);
      if (request.signal.aborted) throw cancelled();
      commit(value);
      return value;
    } catch (e) {
      if (request.signal.aborted) throw cancelled();
      const error = failure(e);
      if (error.code === "decision_conflict") this.update({ plan: null, assessment: null, simulation: null, report: null });
      if (error.code === "revision_conflict") void this.refresh("catalogue");
      else this.update({ error });
      throw error;
    } finally {
      if (this.requests.get(key) === request) {
        this.requests.delete(key);
        if (heavy) this.update({ pending: null });
      }
    }
  }
  facilities() { return this.run("facilities", false, s => this.api.facilities(this.scope(), s), v => this.bind(v.context)); }
  medicines() { return this.run("medicines", false, s => this.api.medicines(this.scope(), s), v => this.bind(v.context)); }
  benchmarks() { return this.run("benchmarks", false, s => this.api.benchmarks(this.scope(), s), v => this.bind(v.context)); }
  inventory(filters: Omit<W.InventoryQuery, keyof W.Selector> = {}) {
    return this.run("inventory", false, s => this.api.inventory({ ...filters, ...this.scope() }, s), v => this.bind(v.context));
  }
  forecast(filters: Omit<W.ForecastRequest, keyof W.Selector>) {
    if (this.scope().demand_source !== "forecast") return Promise.reject(new ApiError("unavailable", "This profile uses authored demand."));
    return this.run("forecast", true, s => this.api.forecast({ ...filters, ...this.scope() }, s), v => this.bind(v.context));
  }
  optimize() {
    return this.run("optimize", true, s => {
      this.update({ plan: null, assessment: null, simulation: null, report: null });
      return this.api.optimize(this.scope(), s);
    }, plan => { this.bind(plan.context); if (plan.plan_ref) Object.freeze(plan.plan_ref); this.update({ plan }); });
  }
  validate(expected: W.PlanRef) {
    const ref = this.ref(expected);
    return this.run("validate", true, s => {
      this.update({ assessment: null, simulation: null, report: null });
      return this.api.validate({ plan_ref: ref }, s);
    }, value => {
      this.bind(value.context);
      const result = value.required;
      this.checkRequired(result);
      this.update({ assessment: { ref, data: result } });
    });
  }
  private checkRequired(result: W.RequiredView) {
    const cases = this.scope().required_cases;
    const matches = (a: W.PairDayView, b: W.PairDayView) =>
      a.day === b.day && a.facility === b.facility && a.sku === b.sku;
    if (result.daily.some(d => !cases.some(c => c.id === d.case) || !matches(d.baseline, d.candidate) ||
        (d.donor_only && !matches(d.baseline, d.donor_only))))
      throw new ApiError("invalid_response", "Independent daily rows do not match the requested comparison.");
    if (result.status === "passed_modeled_checks" || result.status === "no_transfer") {
      if (!result.baseline || !result.candidate || !cases.length ||
          cases.some(c => !result.daily.some(d => d.case === c.id) ||
            !result.baseline?.pairs.some(p => p.case === c.id) || !result.candidate?.pairs.some(p => p.case === c.id)) ||
          (result.status === "no_transfer") !== (this.value.plan?.status === "no_transfer"))
        throw new ApiError("invalid_response", "The positive verdict lacks matching required evidence.");
    }
  }
  clearExploration() {
    this.cancelHeavy();
    this.update({ simulation: null, report: null });
  }
  simulate(expected: W.PlanRef, challenge?: string) {
    const ref = this.ref(expected);
    this.challenge(challenge);
    return this.run("simulate", true, s => {
      this.update({ simulation: null, report: null });
      return this.api.simulate({ plan_ref: ref, challenge_id: challenge }, s);
    }, data => {
      this.bind(data.context);
      const ids = data.exploratory.map(row => row.id).sort();
      const expectedIds = challenge === undefined ? [...this.scope().exploratory_ids].sort() : [challenge];
      this.checkRequired(data.required);
      const diagnosedEmpty = ids.length === 0 && data.reasons.length > 0 &&
        (data.incomplete || data.required.status === "rejected");
      if (!diagnosedEmpty && JSON.stringify(ids) !== JSON.stringify(expectedIds)) throw new ApiError("invalid_response", "Challenge scope mismatch.");
      for (const outcome of data.exploratory) {
        for (const { allocation } of outcome.blocked) {
          const original = this.value.plan?.allocations.find(a =>
            a.source === allocation.source && a.destination === allocation.destination &&
            a.sku === allocation.sku && a.batch === allocation.batch);
          if (!original || original.units !== allocation.units || original.dispatch !== allocation.dispatch ||
              original.trip_cost_minor_units !== allocation.trip_cost_minor_units ||
              original.physical_upper_bound !== allocation.physical_upper_bound ||
              Object.keys(original.arrivals).length !== Object.keys(allocation.arrivals).length ||
              Object.entries(original.arrivals).some(([id, date]) => allocation.arrivals[id] !== date))
            throw new ApiError("invalid_response", "Blocked shipment differs from the fixed decision.");
        }
        if (outcome.status === "blocked" && outcome.candidate_unmet_units !== null)
          throw new ApiError("invalid_response", "A blocked shipment has a candidate total.");
        if (outcome.daily === null) continue;
        const seen = new Set<string>();
        let baselineTotal = 0, candidateTotal = 0;
        for (const { baseline, candidate } of outcome.daily) {
          const key = JSON.stringify([baseline.facility, baseline.sku, baseline.day]);
          if (seen.has(key) || baseline.facility !== candidate.facility ||
              baseline.sku !== candidate.sku || baseline.day !== candidate.day)
            throw new ApiError("invalid_response", "Exploratory facility, SKU or date mismatch.");
          seen.add(key);
          baselineTotal += baseline.unmet;
          candidateTotal += candidate.unmet;
        }
        if (baselineTotal !== outcome.baseline_unmet_units || candidateTotal !== outcome.candidate_unmet_units)
          throw new ApiError("invalid_response", "Daily exploratory rows do not match the returned totals.");
      }
      this.update({ assessment: { ref, data: data.required }, simulation: { ref, data, challenge } });
    });
  }
  clearReport() {
    if (this.value.pending === "reports") this.cancelHeavy();
    this.update({ report: null, error: null });
  }
  reports(expected: W.PlanRef, format: W.ReportRequest["format"], challenge?: string) {
    const ref = this.ref(expected);
    this.challenge(challenge);
    return this.run("reports", true, s => {
      const previous = this.value.report;
      if (previous?.ref !== ref || previous.challenge !== challenge || previous.data.format === format)
        this.update({ report: null });
      return this.api.reports({ plan_ref: ref, format, challenge_id: challenge }, s);
    }, data => {
      try {
        const metadata = data.format === "json" ? packetMetadata(data.envelope, this.value.plan!, this.scope(), challenge) : undefined;
        if (data.format === "summary") checkSummary(data.summary, this.scope(), challenge);
        this.update({ report: { ref, data, challenge, metadata } });
      } catch {
        throw new ApiError("invalid_response", "Evidence does not match the fixed decision and requested scope.");
      }
    });
  }
}
