"""Independent checks shared by the fixture producer and reader."""
import hashlib
import json
from datetime import date
from operator import attrgetter
from pathlib import Path

from .models import Batch, Dataset, EVENTS, KINDS, Snapshot


def digest(snapshot: Snapshot) -> str:
    payload = json.dumps(snapshot.model_dump(mode="json"), sort_keys=True,
                         separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(payload.encode()).hexdigest()


def unique(rows, *fields):
    key = attrgetter(*fields)
    result = {}
    for row in rows:
        value = key(row)
        if value in result:
            raise ValueError(f"duplicate {fields}: {value}")
        result[value] = row
    return result


def require(condition, message):
    if not condition:
        raise ValueError(message)


def validate_seed(seed: int, split: str) -> None:
    ranges = {"development": range(1000, 1100), "held_out": range(9000, 9100)}
    require(type(seed) is int and seed in ranges.get(split, ()), "seed outside assigned split")


def batch_eligible(batch: Batch, arrival: date, min_shelf_days: int) -> bool:
    """Batch screen only; expiry is the first unusable day."""
    require(min_shelf_days >= 1, "invalid shelf life margin")
    return batch.status == "released" and (batch.expiry - arrival).days >= min_shelf_days


def validate(data: Dataset, *, offline_origin: bool = False) -> None:
    s = data.snapshot
    day = s.reference_date
    require(data.snapshot_hash == digest(s), "snapshot hash mismatch")
    require(tuple(s.events) == EVENTS, "unexpected event order")
    validate_seed(s.seed, s.split)
    facilities = unique(s.facilities, "id")
    skus = unique(s.skus, "id")
    for sku in s.skus:
        require(sku.controlled is False and sku.temperature_sensitive is False, "unsupported product")
    unique(s.skus, "name", "strength", "formulation", "unit")
    require(len(facilities) == 12 and len(skus) == 20, "invalid network dimensions")
    pairs = {(f, k) for f in facilities for k in skus}
    batches = unique(s.batches, "id")
    require(all(b.sku in skus for b in s.batches), "unknown batch SKU")
    unique(s.inventory, "facility", "batch")
    stocked = set()
    for row in s.inventory:
        require(type(row.quantity) is int and row.quantity >= 0, "invalid inventory quantity")
        require(row.facility in facilities and row.batch in batches, "unknown inventory reference")
        require(0 <= (day - row.as_of).days <= s.max_age_days, "stale or future inventory")
        stocked.add((row.facility, batches[row.batch].sku))
    require(stocked == pairs, "incomplete snapshot")
    history = unique(s.history, "facility", "sku", "day")
    require(len(history) == 90 * len(pairs), "incomplete daily history")
    for f, sku, observed in history:
        require((f, sku) in pairs and 1 <= (day - observed).days <= 90, "invalid history key")
    if offline_origin:
        require(not s.demand and not data.scenarios, "offline origin contains realized inputs")
    else:
        require(unique(s.demand, "facility", "sku").keys() == pairs, "incomplete base demand")
    routes = unique(s.routes, "source", "destination")
    for src, dst in routes:
        require(src in facilities and dst in facilities and src != dst, "invalid route")
    receipts = unique(s.receipts, "id")
    for r in s.receipts:
        require((r.facility, r.sku) in pairs and r.batch in batches
                and batches[r.batch].sku == r.sku, "invalid receipt reference")
        require(r.arrival >= day, "receipt predates snapshot")
    if offline_origin:
        return
    require(unique(data.scenarios, "id").keys() == set(KINDS), "incomplete scenario set")
    for scenario in data.scenarios:
        require(scenario.focus_sku in skus, "unknown scenario SKU")
        require(unique(scenario.demand_overrides, "facility", "sku").keys() <= pairs,
                "unknown demand override")
        closures = unique(scenario.closures, "source", "destination")
        require(closures.keys() <= routes.keys(), "unknown route closure")
        if scenario.id == "unavailable_route":
            inbound = {key for key, r in routes.items() if r.destination == "F01" and r.available}
            require(inbound == {("F03", "F01")} and inbound <= closures.keys(),
                    "unavailable_route must close the sole available F03 to F01 route")
        require(unique(scenario.delays, "receipt_id").keys() <= receipts.keys(),
                "unknown delayed receipt")


def load_dataset(path: Path) -> Dataset:
    data = Dataset.model_validate_json(path.read_bytes())
    validate(data)
    return data
