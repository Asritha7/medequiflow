"""Print aggregate paired monthly evaluation for the local S2 CSV archive."""
import argparse
import csv
from datetime import date
from functools import lru_cache
from hashlib import sha256
from io import BytesIO, TextIOWrapper
import json
from pathlib import Path
import re
import sys
from zipfile import BadZipFile, ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from medequiflow.forecast_evaluation import MonthlyObservation, evaluate_monthly


COLUMNS = {
    "facility": ("facility", "facilityid", "facilitycode", "hf", "hfid", "facid", "siteid", "site", "facilityname", "healthfacilityid", "faccode"),
    "sku": ("sku", "product", "productid", "productcode", "medicine", "drug", "drugid", "itemcode", "productname", "medicineid"),
    "month": ("date", "month", "reportingmonth", "period", "yearmonth", "reportdate"),
    "consumption": ("consumption", "consumed", "quantityconsumed", "monthlyconsumption", "dispensed", "quantitydispensed"),
    "stockout": ("stockout", "stockoutflag", "stockoutindicator", "isstockout"),
}


@lru_cache(maxsize=256)
def calendar_month(value):
    fields = re.fullmatch(r"(?P<month>[0-9]{1,2})/0?1/(?P<year>[0-9]{2}|[0-9]{4})", value.strip())
    if fields is None:
        raise ValueError("expected a US first-of-month date (M/1/YY or M/1/YYYY)")
    year = int(fields["year"])
    if len(fields["year"]) == 2:
        year += 2000 if year <= 68 else 1900
    return date(year, int(fields["month"]), 1)


def observations(stream, options):
    reader = csv.DictReader(stream)
    headers = reader.fieldnames or []
    keys = {}
    for field, aliases in COLUMNS.items():
        override = getattr(options, field)
        matches = [h for h in headers if (h == override if override else
                   "".join(c for c in h.lower() if c.isalnum()) in aliases)]
        if len(matches) != 1:
            raise ValueError(f"specify the exact {field} header using --{field}")
        keys[field] = matches[0]
    normalized = {"".join(c for c in h.lower() if c.isalnum()) for h in keys.values()}
    if len(set(keys.values())) != len(keys) or normalized & {"normavg", "normstd"}:
        raise ValueError("invalid evaluation column mapping")
    for number, row in enumerate(reader, start=2):
        try:
            yield MonthlyObservation(row[keys["facility"]].strip(), row[keys["sku"]].strip(),
                                     calendar_month(row[keys["month"]]), float(row[keys["consumption"]]),
                                     int(row[keys["stockout"]]))
        except (AttributeError, TypeError, ValueError):
            raise ValueError(f"invalid fields on CSV line {number}") from None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--start", type=date.fromisoformat, help="first target month (YYYY-MM-01)")
    for key in COLUMNS:
        parser.add_argument(f"--{key}", help=f"exact CSV header for {key}")
    options = parser.parse_args()
    try:
        archive_bytes = options.archive.read_bytes()
        with ZipFile(BytesIO(archive_bytes)) as archive:
            names = [
                member for member in archive.infolist()
                if not member.is_dir()
                and Path(member.filename).name.lower() in {"s2.csv", "s2_dhis2data.csv"}
                and "__MACOSX" not in Path(member.filename).parts
            ]
            if len(names) != 1:
                raise ValueError("expected exactly one data member named S2.csv or S2_Dhis2Data.csv")
            with archive.open(names[0]) as member, TextIOWrapper(member, encoding="utf-8-sig", newline="") as stream:
                report = evaluate_monthly(observations(stream, options), start=options.start)
        report["archive_sha256"] = sha256(archive_bytes).hexdigest()
        print(json.dumps(report, sort_keys=True, indent=2, allow_nan=False))
    except (ValueError, OSError, BadZipFile, csv.Error) as error:
        parser.exit(2, f"Evaluation failed: {error}\n")


if __name__ == "__main__":
    main()
