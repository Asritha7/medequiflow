"""Typed records for synthetic operational inputs."""
from datetime import date
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

Id = Annotated[str, Field(min_length=1, pattern=r"^[A-Za-z0-9_-]+$")]
# A positive decimal in plain notation, including fractional values below one.
_AMOUNT = r"(?:[1-9][0-9]*(?:\.[0-9]+)?|0\.0*[1-9][0-9]*)"
Strength = Annotated[str, Field(pattern=rf"^{_AMOUNT}(?:mcg|mg|g)(?:/(?:{_AMOUNT})?mL)?$")]
Units = Annotated[int, Field(ge=0)]
Positive = Annotated[int, Field(gt=0)]
Week = Annotated[list[Units], Field(min_length=7, max_length=7)]
EVENTS = ("dispatch_day_zero", "expire", "receive", "consume_fefo", "close")
KINDS = ("ordinary_shortage", "donor_displacement", "competing_recipients",
         "near_expiry", "demand_surge", "delayed_replenishment",
         "unavailable_route", "no_feasible_transfer")


class Record(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", allow_inf_nan=False)


class Facility(Record):
    id: Id
    name: Id
    type: Literal["clinic", "hub"]
    reserve_units_per_sku: Units


class SKU(Record):
    model_config = ConfigDict(validate_assignment=True)

    id: Id
    name: Id
    strength: Strength
    formulation: Literal["tablet"]
    unit: Literal["tablet"]
    controlled: bool
    temperature_sensitive: bool

    @field_validator("controlled", "temperature_sensitive")
    @classmethod
    def allowed_product(cls, value: bool) -> bool:
        if value:
            raise ValueError("unsupported product")
        return value


class Batch(Record):
    id: Id
    sku: Id
    expiry: date
    status: Literal["released", "quarantined", "recalled"]


class Stock(Record):
    model_config = ConfigDict(validate_assignment=True)

    facility: Id
    batch: Id
    quantity: Units
    as_of: date


class Pair(Record):
    facility: Id
    sku: Id


class Consumption(Pair):
    day: date
    quantity: Units | None
    state: Literal["observed", "stockout", "missing"]

    @model_validator(mode="after")
    def check_missing(self) -> Self:
        if (self.state == "missing") != (self.quantity is None):
            raise ValueError("only missing observations have null quantity")
        return self


class Demand(Pair):
    units: Week


class Receipt(Pair):
    id: Id
    batch: Id
    quantity: Positive
    arrival: date
    status: Literal["confirmed", "unconfirmed"]


class Route(Record):
    source: Id
    destination: Id
    lead_days: Positive
    cost_minor_units: Units
    available: bool


class Snapshot(Record):
    provenance: Literal["synthetic"]
    version: Literal["cp2.4-v1"]
    policy_version: Literal["synthetic-v1"]
    split: Literal["development", "held_out"]
    seed: Units
    reference_date: date
    max_age_days: Units
    min_arrival_shelf_days: Positive
    events: list[str]
    facilities: list[Facility]
    skus: list[SKU]
    batches: list[Batch]
    inventory: list[Stock]
    history: list[Consumption]
    routes: list[Route]
    receipts: list[Receipt]
    demand: list[Demand]


class Delay(Record):
    receipt_id: Id
    days: Positive


class Closure(Record):
    source: Id
    destination: Id


class Scenario(Record):
    id: Id
    focus_sku: Id
    demand_overrides: list[Demand]
    delays: list[Delay]
    closures: list[Closure]


class Dataset(Record):
    snapshot: Snapshot
    snapshot_hash: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    scenarios: list[Scenario]
