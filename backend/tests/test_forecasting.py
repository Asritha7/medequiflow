from datetime import date, timedelta
from decimal import Decimal
from fractions import Fraction

import pytest
from pydantic import ValidationError

from medequiflow.forecasting import DailyForecast, ForecastPolicy, InsufficientEvidence, forecast
from medequiflow.models import Consumption


ORIGIN = date(2026, 12, 1)


def row(age, quantity=None, state="missing", facility="F01"):
    return Consumption(
        facility=facility, sku="S01", day=ORIGIN - timedelta(days=age),
        quantity=quantity, state=state,
    )


def test_constant_demand_and_dates():
    rows = [row(age, 10 if age <= 28 else 500, "observed") for age in range(1, 91)]
    result = forecast(reversed(rows), ORIGIN)
    assert isinstance(result, DailyForecast)
    assert result.mean_units_per_day == 10
    assert result.base_units == (10,) * 7
    assert result.assumed_stress_units == (13,) * 7
    assert result.policy.assumed_stress_multiplier == Decimal("1.30")
    assert result.dates == tuple(date(2026, 12, day) for day in range(1, 8))
    assert (result.window_start, result.window_end) == (row(28).day, row(1).day)
    assert result.observed_days == 28
    assert not result.fallback_used


def test_variable_demand_and_configured_stress_round_only_once():
    rows = [row(age, age % 2, "observed") for age in range(1, 29)]
    policy = ForecastPolicy(assumed_stress_multiplier=Decimal("2.01"))
    result = forecast(rows, ORIGIN, policy)
    assert result.mean_units_per_day == Fraction(1, 2)
    assert result.observed_units == 14
    assert result.base_units == (1,) * 7
    assert result.assumed_stress_units == (2,) * 7


def test_true_zero_and_both_kinds_of_censoring():
    rows = [row(age, 0, "observed") for age in range(1, 15)]
    rows += [row(15, 0, "stockout"), row(16, 50, "stockout")]
    rows += [row(age) for age in range(17, 29)]
    result = forecast(rows, ORIGIN)
    assert (result.observed_days, result.missing_days, result.censored_days) == (14, 12, 2)
    assert result.mean_units_per_day == 0
    assert result.base_units == result.assumed_stress_units == (0,) * 7
    assert not result.fallback_used


@pytest.mark.parametrize("last_usable", [29, 40, 90])
def test_shortest_sufficient_fallback(last_usable):
    rows = [row(age) for age in range(1, 91)]
    for age in [*range(1, 14), last_usable]:
        rows[age - 1] = row(age, age, "observed")
    if last_usable < 90:
        rows[last_usable] = row(last_usable + 1, 999, "observed")
    result = forecast(rows, ORIGIN)
    assert result.fallback_used
    assert result.window_start == row(last_usable).day
    assert result.mean_units_per_day == Fraction(91 + last_usable, 14)
    assert result.missing_days == last_usable - 14


@pytest.mark.parametrize("usable", [0, 13])
def test_insufficient_evidence_even_with_older_observation(usable):
    rows = [row(age, 1, "observed") for age in range(1, usable + 1)]
    rows += [row(age) for age in range(usable + 1, 90)]
    rows += [row(90, 3, "stockout"), row(91, 100, "observed")]
    result = forecast(rows, ORIGIN)
    assert isinstance(result, InsufficientEvidence)
    assert result.status == "insufficient_evidence"
    assert result.window_start == row(90).day
    assert (result.observed_days, result.censored_days, result.missing_days) == (usable, 1, 89 - usable)
    assert {"mean_units_per_day", "base_units", "assumed_stress_units"}.isdisjoint(result.model_dump())


def test_future_rows_cannot_change_result_or_supply_evidence():
    rows = [row(age, 4, "observed") for age in range(1, 91)]
    policy = ForecastPolicy(minimum_observations=30)
    expected = forecast(rows, ORIGIN, policy)
    assert expected.window_start == row(30).day
    future = [row(age, 999, "observed") for age in range(-6, 1)]
    assert forecast(future + rows, ORIGIN, policy) == expected
    missing = [row(age) for age in range(1, 91)]
    assert forecast(future + missing, ORIGIN) == forecast(missing, ORIGIN)


@pytest.mark.parametrize("options", [
    {"minimum_observations": 0}, {"minimum_observations": 91},
    {"assumed_stress_multiplier": Decimal("0.99")}, {"assumed_stress_multiplier": Decimal("NaN")},
    {"assumed_stress_multiplier": Decimal("Infinity")},
])
def test_invalid_policy(options):
    with pytest.raises(ValidationError):
        ForecastPolicy(**options)


def test_reject_duplicate_absent_or_mixed_pair_records():
    rows = [row(age, 3, "observed") for age in range(1, 91)]
    for invalid in (rows + rows[:1], rows[1:], rows + [row(1, 5, "observed", "F02")]):
        with pytest.raises(ValueError):
            forecast(invalid, ORIGIN)
