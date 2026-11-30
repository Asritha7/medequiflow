"""Seven-day local inventory replay in exact SKU base units."""
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from datetime import date, timedelta
from typing import Literal

from pydantic import computed_field

from .forecasting import DailyForecast, InsufficientEvidence
from .models import EVENTS, Delay, Pair, Record, Snapshot, Units
from .validation import batch_eligible, require, unique


class BatchDay(Record):
    batch: str
    opening: Units
    withdrawn: Units
    arrivals: Units
    rejected_arrivals: Units
    expired: Units
    consumed: Units
    closing: Units
    usable_closing: Units


class ProjectionDay(Record):
    day: date
    batches: tuple[BatchDay, ...]
    demand: Units
    consumed: Units
    unmet: Units
    closing_usable: Units
    reserve_shortfall: Units

    @computed_field
    @property
    def opening(self) -> int:
        return sum(row.opening for row in self.batches)

    @computed_field
    @property
    def arrivals(self) -> int:
        return sum(row.arrivals for row in self.batches)

    @computed_field
    @property
    def expiry_waste(self) -> int:
        return sum(row.expired for row in self.batches)

    @computed_field
    @property
    def closing(self) -> int:
        return sum(row.closing for row in self.batches)


class Projection(Pair):
    model_version: Literal["daily-fefo-v1"] = "daily-fefo-v1"
    demand_case: Literal["base", "assumed_stress"]
    reserve_units: Units
    days: tuple[ProjectionDay, ...]
    first_unmet_date: date | None
    total_unmet: Units
    reserve_breach_dates: tuple[date, ...]


def project(
    snapshot: Snapshot,
    forecast: DailyForecast | InsufficientEvidence,
    *,
    demand_case: Literal["base", "assumed_stress"] = "base",
    delays: Sequence[Delay] = (),
    withdrawals: Mapping[str, int] | None = None,
) -> Projection:
    """Replay one pair from a foundation-validated snapshot. Withdrawals leave the site."""
    require(isinstance(forecast, DailyForecast), "a sufficient demand forecast is required")
    require(demand_case in ("base", "assumed_stress"), "unknown demand case")
    origin = snapshot.reference_date
    dates = tuple(origin + timedelta(days=i) for i in range(7))
    require(forecast.status == "forecast" and forecast.observed_days >= forecast.policy.minimum_observations,
            "insufficient forecast evidence")
    require(forecast.reference_date == origin and forecast.dates == dates, "invalid forecast dates")
    for vector in (forecast.base_units, forecast.assumed_stress_units):
        require(len(vector) == 7 and all(type(x) is int and x >= 0 for x in vector),
                "invalid daily demand")
    require(tuple(snapshot.events) == EVENTS, "unexpected event order")
    require(type(snapshot.min_arrival_shelf_days) is int and snapshot.min_arrival_shelf_days >= 1,
            "invalid shelf life margin")
    facilities = unique(snapshot.facilities, "id")
    skus = unique(snapshot.skus, "id")
    require(forecast.facility in facilities and forecast.sku in skus, "unknown forecast pair")
    sku = skus[forecast.sku]
    require(sku.controlled is False and sku.temperature_sensitive is False, "unsupported product")
    reserve = facilities[forecast.facility].reserve_units_per_sku
    require(type(reserve) is int and reserve >= 0, "invalid reserve")
    batches = unique(snapshot.batches, "id")
    balances = {}
    for stock in snapshot.inventory:
        if stock.facility != forecast.facility:
            continue
        require(stock.batch in batches, "unknown inventory batch")
        if batches[stock.batch].sku != forecast.sku:
            continue
        require(stock.batch not in balances, "duplicate opening balance")
        require(type(stock.quantity) is int and stock.quantity >= 0, "invalid opening quantity")
        require(0 <= (origin - stock.as_of).days <= snapshot.max_age_days, "stale or future inventory")
        balances[stock.batch] = stock.quantity
    require(bool(balances), "missing opening inventory")

    outgoing = dict(withdrawals) if withdrawals is not None else {}
    for lot, quantity in outgoing.items():
        require(lot in balances and type(quantity) is int and 0 <= quantity <= balances[lot],
                "invalid opening withdrawal")
        require(batch_eligible(batches[lot], origin, 1), "ineligible withdrawal batch")

    receipts = unique(snapshot.receipts, "id")
    delay_by_id = unique(delays, "receipt_id")
    require(delay_by_id.keys() <= receipts.keys(), "unknown delayed receipt")
    require(all(type(d.days) is int and d.days > 0 for d in delays), "invalid receipt delay")
    arrivals = defaultdict(Counter)
    for receipt in receipts.values():
        if receipt.facility != forecast.facility:
            continue
        require(receipt.batch in batches and batches[receipt.batch].sku == receipt.sku,
                "invalid receipt reference")
        if receipt.sku != forecast.sku:
            continue
        require(receipt.status in ("confirmed", "unconfirmed") and receipt.arrival >= origin
                and type(receipt.quantity) is int and receipt.quantity > 0, "invalid receipt")
        if receipt.status == "confirmed":
            delay = delay_by_id.get(receipt.id)
            offset = (receipt.arrival - origin).days + (delay.days if delay else 0)
            if offset < len(dates):
                arrivals[dates[offset]][receipt.batch] += receipt.quantity
                balances.setdefault(receipt.batch, 0)

    order = sorted(balances, key=lambda lot: (batches[lot].expiry, lot))
    require(all(batches[lot].status in ("released", "recalled", "quarantined") for lot in order),
            "unknown batch status")
    vector = forecast.base_units if demand_case == "base" else forecast.assumed_stress_units
    days = []
    for day, demand in zip(dates, vector, strict=True):
        remaining = demand
        ledger = []
        for lot in order:
            batch = batches[lot]
            opening = balances[lot]
            withdrawn = outgoing.get(lot, 0) if day == origin else 0
            received = arrivals[day][lot]
            available = opening - withdrawn
            expired = rejected = 0
            if batch.expiry <= day:
                expired = available + received
                available = 0
            elif batch_eligible(batch, day, snapshot.min_arrival_shelf_days):
                available += received
            else:
                rejected = received

            released = batch.status == "released"
            consumed = min(available, remaining) if released else 0
            closing = available - consumed
            require(opening + received == withdrawn + expired + rejected + consumed + closing,
                    "batch balance mismatch")
            remaining -= consumed
            balances[lot] = closing
            ledger.append(BatchDay(
                batch=lot, opening=opening, withdrawn=withdrawn, arrivals=received,
                rejected_arrivals=rejected, expired=expired, consumed=consumed,
                closing=closing, usable_closing=closing if released else 0,
            ))
        closing_usable = sum(row.usable_closing for row in ledger)
        days.append(ProjectionDay(
            day=day, batches=tuple(ledger), demand=demand, consumed=demand - remaining,
            unmet=remaining, closing_usable=closing_usable,
            reserve_shortfall=max(0, reserve - closing_usable),
        ))

    return Projection(
        facility=forecast.facility, sku=forecast.sku, demand_case=demand_case,
        reserve_units=reserve, days=tuple(days),
        first_unmet_date=next((row.day for row in days if row.unmet), None),
        total_unmet=sum(row.unmet for row in days),
        reserve_breach_dates=tuple(row.day for row in days if row.reserve_shortfall),
    )
