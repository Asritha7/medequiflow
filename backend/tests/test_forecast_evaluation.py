from datetime import date
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile

import pytest

from medequiflow.forecast_evaluation import MonthlyObservation, Scores, evaluate_daily, evaluate_monthly
from medequiflow.models import Consumption, Demand
from scripts import evaluate_historical as historical
from test_projection import D, day, snapshot


def month(m, qty, flag=0, sku="A", facility="internal", year=2026):
    return MonthlyObservation(facility, sku, date(year, m, 1), qty, flag)


def test_hand_metrics_and_empty_denominators():
    s = Scores()
    assert s.report()["coverage"] is None
    s.add(3, 0)
    assert s.report()["wape"] is None
    s.add(2, 3)
    s.add(None, 7)
    assert s.report() == dict(eligible_targets=3, scored=2, insufficient_evidence=1,
                              coverage=2/3, mae=2, rmse=pytest.approx(5**0.5),
                              wape=4/3, signed_bias=1)


def test_rolling_origins_year_boundary_and_future_mutation():
    history = [month(i, qty, year=2025) for i, qty in [(10, 0), (11, 3), (12, 6)]]
    start = date(2026, 1, 1)
    def scores(last):
        rows = history + [month(1, 9), month(2, last)]
        return evaluate_monthly(reversed(rows), start=start)["per_sku"]["A"]
    r = scores(12)
    assert r["previous_month"]["signed_bias"] == -3
    assert r["trailing_three_months"]["mae"] == 6
    assert r["previous_month"]["scored"] == r["trailing_three_months"]["scored"] == 2
    for model in ("previous_month", "trailing_three_months"):
        assert scores(32)[model]["signed_bias"] == r[model]["signed_bias"] - 10


def test_common_calendar_support_missing_months_and_flags():
    rows = [month(i, 0, int(i == 5)) for i in (1, 3, 4, 5, 6, 7, 8, 9)]
    rows += [month(i, 99, sku="B") for i in range(1, 5)]
    r = evaluate_monthly(rows)["per_sku"]
    assert r["A"]["flagged_targets_excluded"] == 1
    for model in ("previous_month", "trailing_three_months"):
        m = r["A"][model]
        assert (m["eligible_targets"], m["insufficient_evidence"], m["scored"]) == (7, 6, 1)
        assert m["coverage"] == 1/7 and m["mae"] == 0 and m["wape"] is None
        assert r["B"][model]["scored"] == 1
    with pytest.raises(ValueError, match="duplicate"):
        evaluate_monthly(rows + rows[:1])


def daily():
    s = snapshot(("A", 5, 30, "released"))
    s.history = [Consumption(facility="F", sku="S", day=day(-i), state="observed", quantity=i % 2)
                 for i in range(1, 91)]
    s.demand = [Demand(facility="F", sku="S", units=[2]*7)]
    return s


def test_daily_target_mutation_changes_error_only_and_future_history_is_ignored():
    s = daily()
    s.history += [Consumption(facility="F", sku="S", day=D, state="observed", quantity=9000)]
    before = evaluate_daily(s)
    assert before["per_sku"]["S"]["signed_bias"] == -1.5
    s.demand[0].units[6] = 9
    after = evaluate_daily(s)
    b = before["per_sku_by_horizon_day"]["S"]
    a = after["per_sku_by_horizon_day"]["S"]
    assert a[:6] == b[:6] and a[6]["signed_bias"] == -8.5
    assert after["per_sku"]["S"]["signed_bias"] == -2.5


def test_daily_abstention_and_split_guards():
    s = daily()
    s.history = [r.model_copy(update={"state": "missing", "quantity": None}) for r in s.history]
    r = evaluate_daily(s)
    assert r["insufficient_origins"] == 1
    m = r["per_sku"]["S"]
    assert m["insufficient_evidence"] == 7 and m["coverage"] == 0 and m["mae"] is None
    s.split = "held_out"
    with pytest.raises(ValueError, match="development"):
        evaluate_daily(s)
    s.split, s.seed = "development", 9000
    with pytest.raises(ValueError, match="seed"):
        evaluate_daily(s)


def test_cli_synthetic_zip_ignores_normalization_and_identifiers(tmp_path):
    archive = tmp_path / "example.zip"
    header = "facilityId,product,date,consumption,stockout,normAvg,normStd,latitude\n"
    rows = [f"private-site,A,{m}/1/2026,{m},0,99999,invalid,12.34\n" for m in range(1, 5)]
    with ZipFile(archive, "w") as z:
        z.writestr("S2.csv", header + "".join(rows))
    script = Path(__file__).resolve().parents[1] / "scripts" / "evaluate_historical.py"
    result = subprocess.run([sys.executable, script, archive], capture_output=True, text=True, check=True)
    assert "private-site" not in result.stdout and "12.34" not in result.stdout
    scores = json.loads(result.stdout)["per_sku"]["A"]
    assert scores["previous_month"]["mae"] == 1
    assert scores["trailing_three_months"]["mae"] == 2


HISTORICAL_CLI = Path(__file__).resolve().parents[1] / "scripts" / "evaluate_historical.py"


def test_cli_selects_dhis2_member_with_owner_column_mapping(tmp_path):
    archive = tmp_path / "synthetic.zip"
    with ZipFile(archive, "w") as z:
        z.writestr("bundle/__MACOSX/S2_Dhis2Data.csv", "metadata")
        z.writestr("bundle/S2_Dhis2Data.csv",
                   "hf_pk,productID,date,consumption,stockout\n" +
                   "".join(f"site,A,{m:02}/01/2026,{m},0\n" for m in range(1, 5)))
    args = ["--facility", "hf_pk", "--sku", "productID", "--month", "date",
            "--consumption", "consumption", "--stockout", "stockout"]
    run = subprocess.run([sys.executable, HISTORICAL_CLI, archive, *args],
                         capture_output=True, text=True, check=True)
    scores = json.loads(run.stdout)["per_sku"]["A"]
    assert scores["previous_month"]["scored"] == 1
    assert scores["trailing_three_months"]["mae"] == 2


@pytest.mark.parametrize("second", ["S2.csv", "nested/S2_Dhis2Data.csv"])
def test_cli_rejects_ambiguous_zip_before_reading_data(tmp_path, second):
    archive = tmp_path / "ambiguous.zip"
    with ZipFile(archive, "w") as z:
        z.writestr("S2_Dhis2Data.csv", "")
        z.writestr(second, "")
    run = subprocess.run([sys.executable, HISTORICAL_CLI, archive], capture_output=True, text=True)
    assert run.returncode == 2 and not run.stdout
    assert "expected exactly one data member" in run.stderr


@pytest.mark.parametrize(("source", "expected"), [
    ("10/1/19", date(2019, 10, 1)), ("11/1/23", date(2023, 11, 1)),
    ("10/1/2019", date(2019, 10, 1)), ("1/1/68", date(2068, 1, 1)),
    ("1/1/69", date(1969, 1, 1)),
])
def test_source_month_year_mapping(source, expected):
    assert historical.calendar_month(source) == expected


@pytest.mark.parametrize("invalid", [
    "1/7/2026", "1/7/26", "2026-07-01", "13/1/2026", "0/1/19", "2/30/23", "July",
])
def test_cli_rejects_invalid_month_without_reinterpretation(tmp_path, invalid):
    archive = tmp_path / "months.zip"
    dates = ["4/1/2026", "5/1/2026", "6/1/2026", invalid]
    with ZipFile(archive, "w") as z:
        z.writestr("S2.csv", "facility,sku,date,consumption,stockout\n" +
                   "".join(f"site,A,{day},1,0\n" for day in dates))
    run = subprocess.run([sys.executable, HISTORICAL_CLI, archive], capture_output=True, text=True)
    assert run.returncode == 2 and not run.stdout
    assert "invalid fields on CSV line 5" in run.stderr


def test_cli_fingerprints_evaluated_archive_after_path_replacement(tmp_path, monkeypatch, capsys):
    archive = tmp_path / "original.zip"
    with ZipFile(archive, "w") as z:
        z.writestr("S2.csv", "facility,sku,date,consumption,stockout\nsite,A,4/1/2026,1,0\n")
    expected = sha256(archive.read_bytes()).hexdigest()
    replacement = tmp_path / "replacement.zip"
    with ZipFile(replacement, "w") as z:
        z.writestr("S2.csv", "different contents")

    def score_then_replace(*args, **kwargs):
        result = evaluate_monthly(*args, **kwargs)
        replacement.replace(archive)
        return result

    monkeypatch.setattr(historical, "evaluate_monthly", score_then_replace)
    monkeypatch.setattr(sys, "argv", [str(HISTORICAL_CLI), str(archive)])
    historical.main()
    report = json.loads(capsys.readouterr().out)
    assert "A" in report["per_sku"]
    assert report["archive_sha256"] == expected
