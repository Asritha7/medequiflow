"""Daily demand estimates from validated consumption history for one exact SKU."""
from collections.abc import Iterable
from datetime import date, timedelta
from decimal import Decimal
from fractions import Fraction
from math import ceil
from typing import Literal

from pydantic import ConfigDict, Field

from .models import Consumption, Pair, Record, Units


class ForecastPolicy(Record):
    model_config = ConfigDict(frozen=True)

    minimum_observations: int = Field(default=14, ge=1, le=90)
    assumed_stress_multiplier: Decimal = Field(default=Decimal("1.30"), ge=1)


class ForecastEvidence(Pair):
    model_version: Literal["rolling-mean-v1"] = "rolling-mean-v1"
    policy: ForecastPolicy
    reference_date: date
    window_start: date
    window_end: date
    fallback_used: bool
    observed_days: Units
    missing_days: Units
    censored_days: Units
    observed_units: Units
    limitation: str = (
        "Missing and stockout-censored days are excluded. The remaining days "
        "may be unrepresentative and cannot establish unmet historical demand."
    )


class DailyForecast(ForecastEvidence):
    status: Literal["forecast"] = "forecast"
    mean_units_per_day: Fraction
    dates: tuple[date, ...]
    base_units: tuple[int, ...]
    assumed_stress_units: tuple[int, ...]


class InsufficientEvidence(ForecastEvidence):
    status: Literal["insufficient_evidence"] = "insufficient_evidence"
    reason: str = "Too few observed dates within the 90-day lookback."


def forecast(
    history_for_pair: Iterable[Consumption],
    reference_date: date,
    policy: ForecastPolicy = ForecastPolicy(),
) -> DailyForecast | InsufficientEvidence:
    """Use a single pair from validated history, with explicit rows for missing days."""
    earliest = reference_date - timedelta(days=90)
    by_day = {}
    pair = None
    for row in history_for_pair:
        if not earliest <= row.day < reference_date:
            continue
        if pair is None:
            pair = Pair(facility=row.facility, sku=row.sku)
        if (row.facility, row.sku) != (pair.facility, pair.sku):
            raise ValueError("forecast requires one facility and SKU")
        if row.day in by_day:
            raise ValueError(f"duplicate consumption date {row.day}")
        by_day[row.day] = row

    if pair is None:
        raise ValueError("missing required historical records")
    observed = missing = censored = total = 0
    for lookback in range(1, 91):
        day = reference_date - timedelta(days=lookback)
        if day not in by_day:
            raise ValueError(f"missing required consumption record for {day}")
        row = by_day[day]
        if row.state == "observed":
            observed += 1
            total += row.quantity
        elif row.state == "stockout":
            censored += 1
        else:
            missing += 1
        if lookback >= 28 and observed >= policy.minimum_observations:
            break

    evidence = dict(
        facility=pair.facility, sku=pair.sku, policy=policy, reference_date=reference_date,
        window_start=day, window_end=reference_date - timedelta(days=1),
        fallback_used=lookback > 28, observed_days=observed, missing_days=missing,
        censored_days=censored, observed_units=total,
    )
    if observed < policy.minimum_observations:
        return InsufficientEvidence(**evidence)

    mean = Fraction(total, observed)
    return DailyForecast(
        **evidence, mean_units_per_day=mean,
        dates=tuple(reference_date + timedelta(days=i) for i in range(7)),
        base_units=(ceil(mean),) * 7,
        assumed_stress_units=(ceil(mean * Fraction(policy.assumed_stress_multiplier)),) * 7,
    )
