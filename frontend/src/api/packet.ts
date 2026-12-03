import { Allocation, Finding, type EvidenceEnvelope, type PlanResult, type ProfileInfo } from "./types";
import { choice, digest, id, integer, list, record, string, invalid } from "./readers";

function fields(value: unknown) {
  if (!record(value)) invalid();
  return value;
}

function finding(value: unknown) {
  const f = fields(value);
  function scalar(v: unknown) {
    return record(v) ? integer(v.numerator) + "/" + integer(v.denominator) : v;
  }
  return Finding({ ...f, observed: scalar(f.observed), expected: scalar(f.expected) });
}

function sameSet(actual: readonly string[], expected: readonly string[]) {
  return JSON.stringify([...actual].sort()) === JSON.stringify([...expected].sort());
}

export function checkSummary(text: string, profile: ProfileInfo, challenge?: string) {
  const cases = (group: string) => [...text.matchAll(new RegExp("^" + group + " ([\\w.-]+) \\(", "gm"))].map(m => m[1]);
  if (!text.startsWith("Synthetic assessment " + profile.origin + " through ") ||
    !text.split("\n")[0].endsWith("(" + profile.demand_source + ").") ||
    !sameSet(cases("Required"), profile.required_cases.map(c => c.id)) ||
    !sameSet(cases("Exploratory"), challenge ? [challenge] : profile.exploratory_ids)) invalid();
}

export function packetMetadata(envelope: EvidenceEnvelope, plan: PlanResult, profile: ProfileInfo, challenge?: string) {
  const p = envelope.payload;
  const required = fields(p.required);
  const lines = list(Allocation)(fields(p.decision).allocations);
  const outcomes = list(value => {
    const c = fields(value);
    return { id: id(c.id), status: choice("evaluated", "risk", "blocked", "rejected", "incomplete")(c.status), reasons: list(finding)(c.reasons) };
  })(p.exploratory);
  if (p.snapshot_digest !== plan.context.snapshot_hash || !sameSet(outcomes.map(c => c.id), challenge ? [challenge] : profile.exploratory_ids)) invalid();
  const identity = (a: Allocation) => JSON.stringify([a.source, a.destination, a.sku, a.batch, a.units, a.dispatch,
  a.physical_upper_bound, a.trip_cost_minor_units, Object.entries(a.arrivals).sort()]);
  if (!sameSet(lines.map(identity), plan.allocations.map(identity))) invalid();
  checkSummary(envelope.summary, profile, challenge);
  return {
    disposition: choice("passed_modeled_checks", "no_transfer", "review_required", "rejected", "incomplete", "abstained")(p.status),
    verdict: choice("passed_modeled_checks", "no_transfer", "abstained", "rejected")(required.decision),
    schema: string(p.schema_version), requestDigest: digest(p.original_request_digest),
    packetDecisionDigest: digest(p.decision_digest), checks: list(string)(required.checks_performed),
    reasons: list(finding)(required.reasons), suiteReasons: list(finding)(p.suite_reasons),
    limitations: list(string)(p.limitations), outcomes
  };
}
export type PacketMetadata = ReturnType<typeof packetMetadata>;
