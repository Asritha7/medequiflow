# CP 2.4 synthetic operational data

`datasets/synthetic/development.json` contains fictional planning inputs. The generator uses Python's seeded random number generator and fixed scenario assumptions. It reads no external files. The monthly research series described in [DATA_PROVENANCE.md](DATA_PROVENANCE.md) remains a separate research dataset. These daily histories, quantities, products, policies, routes and disruptions have no clinical or real dispatch meaning.

## Reproduce locally

From `backend/`, use Python 3.12.

```sh
uv sync --locked
uv run --locked python -m medequiflow.synthetic
uv run --locked pytest -q
```

The generator writes the development fixture at the path above. Readers should call `medequiflow.validation.load_dataset(path)`, which performs strict JSON parsing, verifies the snapshot hash and checks relationships. Parsing the Pydantic records alone only checks the schema.

## Fields and units

| Record | Fields and interpretation |
| --- | --- |
| Dataset | One shared `snapshot`, its `snapshot_hash`, and eight named `scenarios`. The SHA-256 covers the complete snapshot serialized as UTF-8 compact JSON with sorted object keys and original array order. Scenario overlays are outside this hash. The reproducibility test compares the entire file, including overlays. |
| Snapshot | `provenance=synthetic`, generator/schema `version`, `policy_version`, `split`, `seed`, ISO `reference_date` (day zero), freshness and shelf-life margins in days, ordered `events`, and the tables below. |
| Facilities | Unique `id`, fictional `name`, facility `type`, and `reserve_units_per_sku`. Each exact SKU at that facility has its own reserve measured in its base units. |
| SKUs | Unique `id` and exact combination of fictional `name`, `strength`, `formulation` and `unit`. Strength uses a positive decimal mass in `mcg`, `mg` or `g`, optionally per `mL` or a positive decimal volume in `mL` (e.g. `0.25mg`, `10mg/mL`, `125mg/5mL`). Use compact, case-sensitive strings. The unit is one tablet. Both `controlled` and `temperature_sensitive` must be explicitly false. |
| Batches | Unique lot `id`, exact `sku`, ISO `expiry` (first unusable day), and required `status` of released, recalled or quarantined. |
| Inventory | One opening physical `quantity` per (`facility`, `batch`) within the enclosing snapshot. SKU follows from batch. `as_of` must fall between reference date minus `max_age_days` and the reference date, inclusive. Assignment and independent snapshot validation both require nonnegative integer quantities. Multiple sites can hold the same lot. |
| History | Unique (`facility`, `sku`, `day`) for each of 90 preceding dates. `quantity` is integer observed consumption. `state=observed` permits a true zero. `stockout` records a potentially censored observation, including zero. `missing` requires null. |
| Demand | One (`facility`, `sku`) with seven nonnegative integer `units` in date order, starting on day zero. These are synthetic scenario assumptions. |
| Routes | Unique directed (`source`, `destination`), positive integer `lead_days`, integer `cost_minor_units` per modeled trip and Boolean `available`. Only listed, available direct edges exist. |
| Receipts | Unique `id`, receiving `facility`, exact `sku`, matching `batch`, positive integer `quantity`, ISO `arrival` date and `status`. Only confirmed receipts may support subsequent donor protection checks. |
| Scenarios | Unique `id` and `focus_sku`. Each `demand_overrides` row replaces one full weekly demand vector. Each `delays` row adds `days` to the base arrival of its `receipt_id`. Each `closures` row disables a base route for the horizon. Apply each scenario separately to the common snapshot. |

## Reproducibility and interpretation

Development seeds are 1000–1099. Seeds 9000–9099 are reserved for held-out evaluation. The generator checks the split before initializing its random number generator. Only development seed 1000 is published. Seeds vary lot quantities, history, background demand and selected route times. Named stress conditions are authored fixtures. Future transfer and no-transfer replays must use identical realized inputs. For reproducible comparisons retain the scenario overlays alongside the snapshot hash.

The horizon runs December 1–7, 2026. The event order is eligible dispatch on day zero only, start-of-day expiry, eligible receipts, consumption in first-expiry-first-out order, then closing balances. Use batch ID to break equal-expiry ties. An expired, recalled or quarantined lot can have a valid physical count. The batch screen requires released status and at least `min_arrival_shelf_days` between modeled arrival and expiry. Full transfer eligibility additionally depends on route, stock and donor continuity. Missing eligibility, stale/future counts, unknown references and duplicate keys fail validation.

| Scenario | Defining input condition |
| --- | --- |
| Ordinary shortage | F01 has insufficient S01 for the week. F03 has stock above its own weekly demand and reserve. |
| Donor displacement | F03 demand rises. Sending enough S01 to fill F01's gap would leave F03 short of its own demand. |
| Competing recipients | F02 also needs S01. The two deficits together exceed F03's surplus. |
| Near expiry | F01 demand for S02 rises. One released F03 lot passes the shelf-life margin on day zero but fails it at arrival. |
| Demand surge | F01's S01 demand increases on horizon days 2–4. |
| Delayed replenishment | F01's confirmed S03 receipt moves from day 2 to day 6. Opening stock cannot bridge the delay. |
| Unavailable route | Validation requires F03 → F01 to be the sole available inbound edge to F01 and the scenario to close it. |
| No feasible transfer | The sole inbound donor has insufficient S01 for its own week. |

Opening counts are assumed measurements. This checkpoint has no movement ledger, forecasting, allocation, replay or measured health outcomes. Future independent replay must quantify transfer-induced unmet demand and reserve shortfall against no transfer, including within-horizon shortages.
