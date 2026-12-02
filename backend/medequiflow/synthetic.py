"""Generate the CP 2.4 development fixture from local, fictional inputs."""
from datetime import date, timedelta
from pathlib import Path
from random import Random

from .models import (
    Batch, Closure, Consumption, Dataset, Delay, Demand, EVENTS, Facility, KINDS,
    Receipt, Route, SKU, Scenario, Snapshot, Stock,
)
from .validation import digest, validate, validate_seed

REFERENCE = date(2026, 12, 1)
OUTPUT = Path(__file__).resolve().parents[2] / "datasets/synthetic/development.json"


def apply_signature_opening(data: Dataset, opening: int = 120) -> None:
    """Apply the benchmark opening to a caller-owned private snapshot."""
    s = data.snapshot
    amounts = {"F02": opening, "F03": 500, "F04": 700}
    for row in s.inventory:
        if row.facility in amounts and row.batch.startswith(row.facility + "-S01-"):
            row.quantity = amounts[row.facility] if row.batch.endswith("-0") else 0
    for f in s.facilities:
        if f.id in amounts:
            f.reserve_units_per_sku = 0 if f.id == "F02" else 100
    route = Route(source="F04", destination="F02", lead_days=3, cost_minor_units=100, available=True)
    if route not in s.routes:
        s.routes.append(route)
    data.snapshot_hash = digest(s)
    validate(data)


def weekly(facility: str, sku: str, daily: int) -> Demand:
    return Demand(facility=facility, sku=sku, units=[daily] * 7)


def scenarios() -> list[Scenario]:
    overrides = {
        "donor_displacement": [weekly("F03", "S01", 17)],
        "competing_recipients": [weekly("F02", "S01", 21)],
        "near_expiry": [weekly("F01", "S02", 24)],
        "demand_surge": [Demand(facility="F01", sku="S01", units=[10, 10, 30, 30, 30, 10, 10])],
        "no_feasible_transfer": [weekly("F03", "S01", 24)],
    }
    focus = {"near_expiry": "S02", "delayed_replenishment": "S03"}
    return [
        Scenario(id=kind, focus_sku=focus.get(kind, "S01"),
                 demand_overrides=overrides.get(kind, []),
                 delays=[Delay(receipt_id="R01", days=4)] if kind == "delayed_replenishment" else [],
                 closures=[Closure(source="F03", destination="F01")] if kind == "unavailable_route" else [])
        for kind in KINDS
    ]


def generate(seed: int = 1000, split: str = "development") -> Dataset:
    validate_seed(seed, split)
    rng = Random(seed)
    facilities = [
        Facility(id=f"F{i:02}", name=f"Fictional_Site_{i:02}", type="hub" if i == 3 else "clinic",
                 reserve_units_per_sku=15)
        for i in range(1, 13)
    ]
    skus = [
        SKU(id=f"S{i:02}", name=f"Demo_Medicine_{i:02}", strength="10mg", formulation="tablet",
            unit="tablet", controlled=False, temperature_sensitive=False)
        for i in range(1, 21)
    ]
    batches, inventory, history, demand = [], [], [], []
    for sku in skus:
        for f in facilities:
            # Two independent lots per site/SKU. Opening balances are physical counts.
            amounts = [50, 50]
            if f.id == "F01" and sku.id in ("S01", "S03"):
                amounts = [10, 10]
            if f.id == "F03":
                amounts = [90, 55]
            amounts[1] += rng.randint(0, 4)
            for n, quantity in enumerate(amounts):
                life = 60 + n * 30
                status = "released"
                if (f.id, sku.id, n) == ("F03", "S02", 0):
                    life = 2
                if (f.id, n) == ("F12", 0):
                    status = {"S18": "recalled", "S19": "quarantined"}.get(sku.id, status)
                    if sku.id == "S20":
                        life = 0
                batch = Batch(id=f"{f.id}-{sku.id}-{n}", sku=sku.id,
                              expiry=REFERENCE + timedelta(days=life), status=status)
                batches.append(batch)
                inventory.append(Stock(facility=f.id, batch=batch.id, quantity=quantity, as_of=REFERENCE))
            daily = [10] * 7 if sku.id in ("S01", "S02", "S03") else [rng.randint(5, 12) for _ in range(7)]
            demand.append(Demand(facility=f.id, sku=sku.id, units=daily))
            for offset in range(90, 0, -1):
                draw = rng.randrange(100)
                state = "missing" if draw == 0 else "stockout" if draw < 4 else "observed"
                quantity = None if state == "missing" else rng.randint(0, 4 if state == "stockout" else 14)
                history.append(Consumption(facility=f.id, sku=sku.id, day=REFERENCE - timedelta(days=offset),
                                           quantity=quantity, state=state))
    # The hub is the only inbound source for the two focal recipients.
    routes = [Route(source="F03", destination=f.id, lead_days=1 if f.id in ("F01", "F02") else rng.randint(1, 3),
                    cost_minor_units=100, available=True) for f in facilities if f.id != "F03"]
    receipts = [Receipt(id="R01", facility="F01", sku="S03", batch="F01-S03-1",
                        quantity=80, arrival=REFERENCE + timedelta(days=2), status="confirmed")]
    snapshot = Snapshot(provenance="synthetic", version="cp2.4-v1", policy_version="synthetic-v1",
                        reference_date=REFERENCE, seed=seed, split=split, events=list(EVENTS),
                        max_age_days=1, min_arrival_shelf_days=2, facilities=facilities, skus=skus,
                        batches=batches, inventory=inventory, history=history, demand=demand,
                        routes=routes, receipts=receipts)
    data = Dataset(snapshot=snapshot, snapshot_hash=digest(snapshot), scenarios=scenarios())
    validate(data)
    return data


if __name__ == "__main__":
    data = generate()
    OUTPUT.write_text(data.model_dump_json(indent=2) + "\n", encoding="utf-8")
    print(f"{OUTPUT.name}  snapshot SHA-256 {data.snapshot_hash}")
