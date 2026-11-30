"""Conditional day-zero withdrawal capacity for one donor, exact SKU and route."""
from collections import Counter
from datetime import date, timedelta
from typing import Literal

from pydantic import Field

from .forecasting import DailyForecast, ForecastPolicy, InsufficientEvidence, forecast as compute_forecast
from .models import Closure, Delay, Id, Pair, Record, Snapshot, Units
from .projection import Projection, project
from .validation import batch_eligible, require, unique


class PlanningCase(Record):
    id: Id
    demand_case: Literal["base", "assumed_stress"] = "assumed_stress"
    delays: tuple[Delay, ...] = ()
    closures: tuple[Closure, ...] = ()
    # Additional transit days on this donor's edge to the keyed destination.
    transit_delays: dict[Id, Units] = Field(default_factory=dict)


class Envelope(Pair):
    destination: Id
    status: Literal["verified", "no_transferable_stock", "insufficient_evidence"]
    maximum_units: Units | None
    eligible_units: dict[str, int] = Field(default_factory=dict)
    withdrawal: dict[str, int] = Field(default_factory=dict)
    committed_by_batch: dict[str, int] = Field(default_factory=dict)
    limiting_case: str | None = None
    limiting_date: date | None = None
    reason: str
    eligibility_reasons: tuple[str, ...] = ()
    baseline: dict[str, Projection] = Field(default_factory=dict)
    candidate: dict[str, Projection] = Field(default_factory=dict)


def _prefix(eligible, units):
    allocation = {}
    for lot, stock in eligible.items():
        if units == 0:
            break
        allocation[lot] = min(units, stock)
        units -= allocation[lot]
    return allocation


def _breach(projections, baseline):
    for case, replay in projections.items():
        for row, ref in zip(replay.days, baseline[case].days, strict=True):
            if row.unmet or row.reserve_shortfall:
                reason = (f"unmet {row.unmet} units (baseline {ref.unmet}); "
                          f"reserve shortfall {row.reserve_shortfall} units "
                          f"(baseline {ref.reserve_shortfall})")
                return case, row.day, reason
    return None


def envelope(
    snapshot: Snapshot,
    forecast: DailyForecast | InsufficientEvidence,
    destination: str,
    *,
    policy: ForecastPolicy = ForecastPolicy(),
    stresses: tuple[PlanningCase, ...] = (PlanningCase(id="stress"),),
    committed: dict[str, dict[str, int]] | None = None,
) -> Envelope:
    """Return additional capacity after jointly screening all supplied destination allocations."""
    donor = forecast.facility
    origin = snapshot.reference_date
    identity = dict(facility=donor, sku=forecast.sku, destination=destination)
    cases = unique((PlanningCase(id="base", demand_case="base"), *stresses), "id")
    edges = unique(snapshot.routes, "source", "destination")
    facilities = unique(snapshot.facilities, "id")
    committed = {} if committed is None else committed
    targets = {destination, *committed}
    require(donor in facilities and targets <= facilities.keys() and donor not in targets,
            "invalid donor or destination")
    require(forecast.reference_date == origin and forecast.sku in unique(snapshot.skus, "id"),
            "invalid forecast identity or origin")
    history = (row for row in snapshot.history if row.facility == donor and row.sku == forecast.sku)
    current = compute_forecast(history, origin, policy)
    if isinstance(current, InsufficientEvidence):
        return Envelope(**identity, status="insufficient_evidence", maximum_units=None,
                        reason=f"{current.observed_days}/{policy.minimum_observations} usable days")
    require(forecast == current, "forecast differs from current history or policy")
    closures = {}
    for case in cases.values():
        closures[case.id] = unique(case.closures, "source", "destination")
        require(closures[case.id].keys() <= edges.keys(), "unknown closed route")
        require(all((donor, dest) in edges and type(days) is int and days >= 0
                    for dest, days in case.transit_delays.items()), "invalid route delay")

    def replay(withdrawals):
        return {case.id: project(snapshot, current, demand_case=case.demand_case,
                                 delays=case.delays, withdrawals=withdrawals)
                for case in cases.values()}

    baseline = replay({})
    batches = unique(snapshot.batches, "id")
    opening = {row.batch: row.opening for row in baseline["base"].days[0].batches if row.opening}

    def route_limits(dest):
        """Return the modeled arrival dates, or the first case closing this edge."""
        edge = (donor, dest)
        route = edges.get(edge)
        arrivals = {}
        for case in cases.values():
            if route is None or route.available is False or edge in closures[case.id]:
                return {}, (case.id, origin, f"route {donor} to {dest} has 0 dispatchable units")
            require(route.available is True and type(route.lead_days) is int and route.lead_days > 0,
                    "invalid route")
            arrival = origin + timedelta(days=route.lead_days + case.transit_delays.get(dest, 0))
            arrivals[case.id] = arrival
        return arrivals, None

    reserved = Counter()
    for dest, lots in committed.items():
        arrivals, closed = route_limits(dest)
        require(not closed, "committed route unavailable")
        for lot, qty in lots.items():
            require(type(qty) is int and qty > 0 and lot in opening, "invalid committed lot or quantity")
            require(all(batch_eligible(batches[lot], arrival, snapshot.min_arrival_shelf_days)
                        for arrival in arrivals.values()), "ineligible committed batch")
            reserved[lot] += qty
            require(reserved[lot] <= opening[lot], "combined withdrawals exceed opening stock")

    arrivals, limit = route_limits(destination)
    eligible = {}
    exclusions = []
    if arrivals:
        for lot in sorted(opening, key=lambda key: (batches[key].expiry, key)):
            stock = opening[lot] - reserved[lot]
            if not stock:
                continue
            batch = batches[lot]
            for case, arrival in arrivals.items():
                if not batch_eligible(batch, arrival, snapshot.min_arrival_shelf_days):
                    remaining = (batch.expiry - arrival).days
                    detail = (f"{case} {arrival}: exclude {stock} units of {lot} ({batch.status}, "
                              f"{remaining} shelf days, minimum {snapshot.min_arrival_shelf_days})")
                    exclusions.append(detail)
                    limit = case, arrival, detail
                    break
            else:
                eligible[lot] = stock

    common = dict(**identity, baseline=baseline, eligible_units=eligible,
                  committed_by_batch=dict(reserved), eligibility_reasons=tuple(exclusions))
    deficient = _breach(baseline, baseline)
    if deficient:
        require(not reserved, "committed withdrawal from baseline-deficient donor")
        case, day, reason = deficient
        return Envelope(**common, candidate=baseline, status="no_transferable_stock", maximum_units=0,
                        limiting_case=case, limiting_date=day, reason="baseline deficient: " + reason)

    best = replay(reserved) if reserved else baseline
    violation = _breach(best, baseline)
    if violation:
        raise ValueError(f"combined commitments breach donor protection: {violation}")

    capacity = sum(eligible.values())
    low, high = 0, capacity
    while low < high:
        units = (low + high + 1) // 2
        candidate = replay(reserved + Counter(_prefix(eligible, units)))
        violation = _breach(candidate, baseline)
        if violation:
            high = units - 1
            case, day, reason = violation
            limit = case, day, f"{units} additional units: {reason}"
        else:
            low, best = units, candidate

    if low == capacity:
        if limit is None:
            limit = "base", origin, f"{capacity} eligible opening units after {sum(reserved.values())} committed"
        elif arrivals:
            case, day, reason = limit
            limit = case, day, f"{capacity} eligible opening units; {reason}"
    case, day, reason = limit
    return Envelope(**common, status="verified" if low else "no_transferable_stock",
                    maximum_units=low, withdrawal=_prefix(eligible, low), candidate=best,
                    limiting_case=case, limiting_date=day, reason=reason)
