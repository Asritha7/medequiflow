from datetime import date, timedelta

import pytest

from medequiflow.forecasting import forecast
from medequiflow.models import (
    EVENTS, Batch, Consumption, Delay, Facility, Receipt, SKU, Snapshot, Stock,
)
from medequiflow.projection import project
from medequiflow.synthetic import OUTPUT
from medequiflow.validation import load_dataset


D = date(2026, 12, 1)


def day(offset):
    return D + timedelta(days=offset)


def prediction(units=4):
    history = [Consumption(facility="F", sku="S", day=day(-i), state="observed", quantity=units)
               for i in range(1, 29)]
    return forecast(history, D)


def snapshot(*lots, receipts=(), reserve=0):
    return Snapshot(
        provenance="synthetic", version="cp2.4-v1", policy_version="synthetic-v1",
        split="development", seed=1000, reference_date=D, max_age_days=1,
        min_arrival_shelf_days=2, events=list(EVENTS), routes=[], history=[], demand=[],
        facilities=[Facility(id="F", name="Test", type="hub", reserve_units_per_sku=reserve)],
        skus=[SKU(id="S", name="Test", strength="1mg", formulation="tablet", unit="tablet",
                  controlled=False, temperature_sensitive=False)],
        batches=[Batch(id=lot, sku="S", expiry=day(expiry), status=status)
                 for lot, _, expiry, status in lots],
        inventory=[Stock(facility="F", batch=lot, quantity=qty, as_of=D)
                   for lot, qty, _, _ in lots],
        receipts=list(receipts),
    )


def receipt(name, lot, qty, offset, status="confirmed"):
    return Receipt(id=name, facility="F", sku="S", batch=lot, quantity=qty,
                   arrival=day(offset), status=status)


def test_exact_depletion_and_daily_reserve():
    result = project(snapshot(("A", 28, 20, "released"), reserve=8), prediction())
    assert result.days[-1].closing_usable == result.total_unmet == 0
    assert result.first_unmet_date is None
    assert result.reserve_breach_dates == (day(5), day(6))
    assert [d.reserve_shortfall for d in result.days] == [0, 0, 0, 0, 0, 4, 8]


def test_expiry_blocked_stock_fefo_ties_and_conservation():
    s = snapshot(("Z", 4, 1, "released"), ("B", 5, 9, "released"),
                 ("A", 3, 9, "released"), ("X", 9, 0, "released"),
                 ("Q", 7, 2, "quarantined"), ("R", 6, 10, "recalled"))
    result = project(s, prediction(3))
    first, second = result.days[:2]
    assert [(r.batch, r.consumed) for r in first.batches if r.consumed] == [("Z", 3)]
    assert [(r.batch, r.consumed) for r in second.batches if r.consumed] == [("A", 3)]
    assert [sum(r.expired for r in d.batches) for d in result.days] == [9, 1, 7, 0, 0, 0, 0]
    assert result.first_unmet_date == day(3)
    assert result.total_unmet == 10
    for i, d in enumerate(result.days):
        assert d.day == day(i)
        assert d.demand == d.consumed + d.unmet
        for j, r in enumerate(d.batches):
            assert r.opening + r.arrivals == r.withdrawn + r.rejected_arrivals + r.expired + r.consumed + r.closing
            if i:
                assert r.opening == result.days[i - 1].batches[j].closing
            if r.batch in ("Q", "R"):
                assert r.consumed == r.usable_closing == 0


@pytest.mark.parametrize(("near", "delay_days", "expected_unmet"), [(0, 0, 0), (0, 1, 40), (40, 1, 0)])
def test_signature_recipient_timing(near, delay_days, expected_unmet):
    receipts = [receipt("far", "A", 160 - near, 3), receipt("tentative", "A", 300, 0, "unconfirmed")]
    if near:
        receipts.append(receipt("near", "A", near, 1))
    s = snapshot(("A", 120, 20, "released"), receipts=receipts)
    delays = [Delay(receipt_id="far", days=1)] if delay_days else []
    result = project(s, prediction(40), delays=delays)
    assert result.total_unmet == expected_unmet
    assert result.first_unmet_date == (date(2026, 12, 4) if expected_unmet else None)
    assert result.days[3 + delay_days].batches[0].arrivals == 160 - near


def test_withdrawal_precedes_receipt_and_inputs_are_immutable():
    s = snapshot(("A", 4, 10, "released"), receipts=[receipt("first", "A", 5, 0)])
    f = prediction()
    original = s.model_dump_json(), f.model_dump_json()
    result = project(s, f, withdrawals={"A": 4}, demand_case="assumed_stress")
    first = result.days[0]
    assert (first.demand, first.consumed, first.unmet) == (6, 5, 1)
    assert (first.batches[0].withdrawn, first.batches[0].arrivals) == (4, 5)
    with pytest.raises(ValueError, match="withdrawal"):
        project(s, f, withdrawals={"A": 5})
    assert (s.model_dump_json(), f.model_dump_json()) == original


def test_arrival_screen_at_modeled_date_and_expiry_waste():
    s = snapshot(("A", 0, 3, "released"), ("B", 0, 8, "quarantined"), receipts=[
        receipt("ok", "A", 2, 1), receipt("short", "A", 9, 1), receipt("expired", "A", 4, 3),
        receipt("blocked", "B", 7, 1), receipt("outside", "A", 99, 7)])
    result = project(s, prediction(1), delays=[Delay(receipt_id="short", days=1)])
    rows = [d.batches[0] for d in result.days]
    assert [r.arrivals for r in rows] == [0, 2, 9, 4, 0, 0, 0]
    assert [r.rejected_arrivals for r in rows] == [0, 0, 9, 0, 0, 0, 0]
    assert rows[3].expired == 4
    assert result.days[1].batches[1].rejected_arrivals == 7
    assert result.total_unmet == 5


@pytest.mark.parametrize("change", [
    {"base_units": (1,) * 6}, {"base_units": (-1,) * 7}, {"assumed_stress_units": (True,) * 7},
    {"dates": tuple(day(1) for _ in range(7))}, {"reference_date": day(-1)}, {"sku": "unknown"},
])
def test_invalid_forecast(change):
    with pytest.raises(ValueError):
        project(snapshot(("A", 4, 10, "released")), prediction().model_copy(update=change))


def test_invalid_evidence_supply_and_withdrawals():
    missing = [Consumption(facility="F", sku="S", day=day(-i), state="missing", quantity=None)
               for i in range(1, 91)]
    s = snapshot(("A", 4, 0, "released"), ("Q", 2, 10, "quarantined"))
    with pytest.raises(ValueError, match="sufficient"):
        project(s, forecast(missing, D))
    for kwargs in ({"withdrawals": {"A": 1}}, {"withdrawals": {"Q": 1}},
                   {"withdrawals": {"unknown": 1}}, {"delays": [Delay(receipt_id="unknown", days=1)]}):
        with pytest.raises(ValueError):
            project(s, prediction(), **kwargs)
    s.inventory[0].as_of = day(-2)
    with pytest.raises(ValueError, match="stale"):
        project(s, prediction())


def test_published_snapshot_projection():
    s = load_dataset(OUTPUT).snapshot
    history = [r for r in s.history if (r.facility, r.sku) == ("F01", "S01")]
    f = forecast(history, s.reference_date)
    result = project(s, f)
    assert tuple(d.day for d in result.days) == f.dates
    assert tuple(d.demand for d in result.days) == f.base_units


@pytest.mark.parametrize(("opening", "withdrawal", "stress", "final_shortfall"), [
    (500, 160, (43,) * 6 + (42,), 60),
    (500, 40, (43,) * 6 + (42,), 0),
    (700, 120, (50,) * 7, 0),
])
def test_signature_local_donor_withdrawals(opening, withdrawal, stress, final_shortfall):
    # Authored daily scenario distributes the product example's weekly donor demand.
    f = prediction().model_copy(update={"assumed_stress_units": stress})
    s = snapshot(("A", opening, 20, "released"), reserve=100)
    baseline = project(s, f, demand_case="assumed_stress")
    result = project(s, f, demand_case="assumed_stress", withdrawals={"A": withdrawal})
    assert not baseline.reserve_breach_dates
    assert result.total_unmet == 0
    assert result.days[-1].reserve_shortfall == final_shortfall
    assert max(d.reserve_shortfall for d in result.days) == final_shortfall
    assert result.days[0].opening == opening
    assert result.days[-1].closing == opening - withdrawal - sum(stress)
