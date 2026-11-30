"""Rolling monthly consumption and development-only daily forecast diagnostics."""
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from math import isfinite, sqrt
from typing import Iterable

from .forecasting import ForecastPolicy, InsufficientEvidence, forecast
from .models import Snapshot
from .validation import require, unique, validate_seed


@dataclass
class Scores:
    scored: int = 0
    insufficient: int = 0
    actual_sum: float = 0
    absolute_sum: float = 0
    squared_sum: float = 0
    signed_sum: float = 0

    def add(self, estimate: float | None, actual: float) -> None:
        require(isfinite(actual) and actual >= 0, "invalid evaluation target")
        if estimate is None:
            self.insufficient += 1
            return
        error = estimate - actual
        self.scored += 1
        self.actual_sum += actual
        self.absolute_sum += abs(error)
        self.squared_sum += error * error
        self.signed_sum += error

    def report(self):
        eligible = self.scored + self.insufficient
        return {
            "eligible_targets": eligible, "scored": self.scored,
            "insufficient_evidence": self.insufficient,
            "coverage": self.scored / eligible if eligible else None,
            "mae": self.absolute_sum / self.scored if self.scored else None,
            "rmse": sqrt(self.squared_sum / self.scored) if self.scored else None,
            "wape": self.absolute_sum / self.actual_sum if self.actual_sum else None,
            "signed_bias": self.signed_sum / self.scored if self.scored else None,
        }


@dataclass(frozen=True)
class MonthlyObservation:
    facility: str
    sku: str
    month: date
    consumption: float
    stockout: int


def evaluate_monthly(rows: Iterable[MonthlyObservation], *, start: date | None = None):
    """Score common eligible target months at their own origins, optionally from start."""
    series = defaultdict(dict)
    for row in rows:
        require(row.month.day == 1 and row.facility and row.sku, "invalid monthly key")
        require(isfinite(row.consumption) and row.consumption >= 0 and row.stockout in (0, 1),
                "invalid monthly observation")
        months = series[row.sku, row.facility]
        index = 12 * row.month.year + row.month.month - 1
        require(index not in months, "duplicate facility-product-month")
        months[index] = None if row.stockout else row.consumption

    comparisons = defaultdict(lambda: (Scores(), Scores()))
    excluded = defaultdict(int)
    require(start is None or start.day == 1, "start must be a month boundary")
    cutoff = 12 * start.year + start.month - 1 if start else 0
    for (sku, _), months in sorted(series.items()):
        previous, trailing = comparisons[sku]
        for month, actual in sorted(months.items()):
            if month < cutoff:
                continue
            if actual is None:
                excluded[sku] += 1
                continue
            history = [months.get(month - lag) for lag in (1, 2, 3)]
            paired = None not in history
            previous.add(history[0] if paired else None, actual)
            trailing.add(sum(history) / 3 if paired else None, actual)
    return {
        "version": "monthly-paired-v1", "start": start.isoformat() if start else None,
        "units": "source product units per calendar month", "per_sku": {
            sku: {"flagged_targets_excluded": excluded[sku], "previous_month": prev.report(),
                  "trailing_three_months": mean.report()}
            for sku, (prev, mean) in comparisons.items()
        },
    }


def evaluate_daily(snapshot: Snapshot, policy: ForecastPolicy = ForecastPolicy()):
    """Evaluate the unrounded mean on seven synthetic days of a validated snapshot."""
    require(snapshot.split == "development", "daily evaluation requires development split")
    validate_seed(snapshot.seed, snapshot.split)
    histories = defaultdict(list)
    for row in snapshot.history:
        if row.day < snapshot.reference_date:
            histories[row.facility, row.sku].append(row)
    estimates = {pair: forecast(rows, snapshot.reference_date, policy)
                 for pair, rows in sorted(histories.items())}
    targets = unique(snapshot.demand, "facility", "sku")
    expected = {(f.id, s.id) for f in snapshot.facilities for s in snapshot.skus}
    require(targets.keys() == estimates.keys() == expected, "incomplete daily evaluation pairs")
    by_sku = defaultdict(Scores)
    by_day = defaultdict(lambda: [Scores() for _ in range(7)])
    insufficient_origins = 0
    for (facility, sku), result in estimates.items():
        vector = targets[facility, sku].units
        require(len(vector) == 7 and all(type(x) is int and x >= 0 for x in vector),
                "invalid daily target vector")
        insufficient = isinstance(result, InsufficientEvidence)
        insufficient_origins += insufficient
        estimate = None if insufficient else float(result.mean_units_per_day)
        for day, actual in enumerate(vector):
            by_sku[sku].add(estimate, actual)
            by_day[sku][day].add(estimate, actual)
    return {
        "version": "daily-evaluation-v1", "forecast_version": "rolling-mean-v1",
        "policy": policy.model_dump(mode="json"), "origin": snapshot.reference_date.isoformat(),
        "split": snapshot.split, "seed": snapshot.seed, "units": "SKU base units per day",
        "origins": len(estimates), "insufficient_origins": insufficient_origins,
        "per_sku": {sku: score.report() for sku, score in by_sku.items()},
        "per_sku_by_horizon_day": {
            sku: [score.report() for score in days] for sku, days in by_day.items()
        },
    }
