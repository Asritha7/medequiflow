# CP 3.1 — Forecasting and donor continuity

CP 3.1 approved, 2026-11-30. Forecasting estimates consumption per facility and exact SKU in integer base units (currently tablets). A projection answers when that facility could run short under specified demand and supply assumptions. All daily operational examples and policies are synthetic.

## Forecast origin and evidence

Let D be the snapshot reference date, the first projected day. Fit each facility–SKU independently using only validated history available before D. Start with the 28 calendar dates D−28 through D−1 inclusive. The default minimum is 14 usable observations. If the window falls short, extend its start backwards one date at a time until the minimum is met or D−90 is included. Use every usable observation in the selected window. Configure the minimum as an integer from 1 through 90 and record it with the model version.

| History state | Contribution to estimate |
| --- | --- |
| observed, including quantity 0 | Include quantity in sum and date in denominator. A recorded zero on a fully observed day is evidence. |
| missing, null quantity | Exclude date and count it as missing. |
| stockout, zero or positive quantity | Exclude date and count it as censored. Consumption may understate demand. |

Missing required rows, duplicates and inconsistent state/quantity pairs fail foundation validation. A valid history with too few usable dates returns **insufficient evidence** with counts and reason. Suppress numeric forecast, dependent projection and transfer authorization for that pair. A fully observed zero series yields a numeric zero forecast. Excluding censored days can bias the remaining average and does not recover latent demand.

Report origin, inclusive window bounds, fallback use, counts by state, observed sum, denominator and mean units/day. Issue one estimate for each date D through D+6. For planning, round the exact mean times the scenario multiplier upward to a whole unit once per day. Retain the unrounded rate so the effect of rounding is visible. Base multiplier is 1.00. Initial stress is 1.30, an assumed 30% demand increase. Configure and version finite multipliers (at least 1 for an upward stress). Apply to the mean before rounding. No probability, percentile or confidence level attaches to these assumptions.

### CP 3.2 estimator contract

`forecast(history_for_pair, reference_date, policy)` consumes foundation-validated consumption rows for one facility and exact SKU. Its inputs omit snapshot demand and scenario overlays. Rows dated on or after the origin and before D−90 are ignored. An absent required date in the selected window is an input error. Encode a known gap with the foundation’s explicit missing state.

`ForecastPolicy` accepts an integer minimum and a decimal assumed stress multiplier. Both result types identify the pair, origin, model version, policy, selected dates, evidence counts and censoring limitation. `DailyForecast` retains the exact rational mean for evaluation. Its seven dates index both integer vectors. `InsufficientEvidence` carries a reason and counts only as forecast evidence, with no demand vectors.

## Seven-day inventory replay

Use a foundation-validated snapshot and the same ordered events in every replay. An opening physical count may include unusable stock. Show, for each ISO date and facility–SKU, opening balance by batch, dispatch, expiry, receipts, demand, served, unmet, closing usable stock and reserve shortfall. Keep blocked and in-transit quantities identifiable. First shortage date is the first date with unmet units, or null after seven evaluated dates with none.

1. Dispatch only on D from opening released stock. Validate exact batch, aggregate availability, direct open route and remaining shelf life at modeled arrival. Exclude stock expired on dispatch day even though expiry is posted next. A receipt on D cannot fund dispatch on D.
2. Expire remaining stock at start of day. Expiry is the first unusable date. Never serve recalled, quarantined or expired units.
3. Receive confirmed replenishment on its modeled date after any specified delay. Receive eligible transfers after modeled lead time. Check batch identity, status and expiry on arrival and apply the configured arrival shelf-life screen. Account for unusable arrivals separately from usable receipts, and for expired units once only. Later arrivals contribute nothing to earlier days. Unconfirmed receipts contribute zero.
4. Serve that day's demand from eligible stock, earliest expiry first, then batch ID. Served units cannot exceed available stock. Unmet units equal demand minus served. Record them on that date without carrying them as a second demand.
5. Close each batch balance and reconcile physical movements, including transit. Compute daily reserve shortfall as max(0, facility reserve for this SKU minus closing usable units). A reserve breach can occur with zero unmet units.

### CP 3.3 local projection

`project(snapshot, forecast, *, demand_case="base", delays=(), withdrawals=None)` takes one facility–SKU forecast from CP 3.2 and a foundation-validated snapshot. Select `assumed_stress` to use the dated stress vector. Explicit opening withdrawals are keyed by batch. They leave this site's ledger on day zero. Destination, route eligibility, in-transit accounting and joint network replay belong to later gates.

Opening and closing physical units include blocked on-site lots. Closing usable units exclude them. For each lot and date, opening plus confirmed arrivals equals withdrawn plus expired plus rejected arrivals plus consumed plus closing. A confirmed arrival already expired is counted once as expiry waste. Other ineligible arrivals are rejected at receipt. An opening released lot with short remaining shelf life may still serve local demand until expiry. Daily unmet units are demand minus consumption. Reserve shortfall is measured after consumption every day, including days with exact depletion.

### Signature fixture calendar

The synthetic horizon runs **December 1–7, 2026**, inclusive. Dispatch precedes consumption on December 1. The nearby arrival occurs December 2 (one day in transit). The distant arrival occurs December 4 (three days), or December 5 with the one-day delay. Eligible arrivals can serve demand that same day.

- With 120 opening units, the recipient serves 40 units on each of December 1–3. A distant-only shipment of 160 arriving December 4 covers the week. Arrival on December 5 instead leaves 40 unmet on December 4.
- Donors A and B each require 100 usable units at **every daily close**. For the local signature tests, A's assumed 300-unit stress demand is 43 on each of the first six days and 42 on December 7. B's 350 units are 50 per day. A starts with 500. Withdrawing 160 leaves 40 at the final close, a reserve shortfall of 60. Neither donor breaches reserve in its no-withdrawal replay.
- With withdrawals of 40 from A and 120 from B, their final balances are 160 and 230. Both meet reserve throughout. The nearby 40 covers December 4 even when the distant 120 arrives December 5. These checks use separate site ledgers and explicit confirmed receipt dates.

## Dynamic transferable-stock envelope

For a donor, exact SKU, dispatch date D, candidate destination/route and required planning scenarios, report the maximum integer units dispatchable from eligible opening batches, with a feasible batch breakdown. The envelope is conditional on that route, mix, snapshot and policy. Recompute when these inputs or competing allocations change.

First replay no transfer for every required scenario. The MVP excludes a donor–SKU with any positive daily unmet demand or closing reserve shortfall in any such replay. Exclude that donor–SKU and report zero with the limiting date and reason. Missing evidence is a distinct, unassessed result.

### CP 3.4 verified search scope

`envelope(snapshot, forecast, destination, *, policy, stresses, committed)` uses the CP 3.2 forecast's facility and exact SKU. The input snapshot must have passed foundation validation. The envelope recomputes the forecast from its current donor–SKU history using the active policy (default unless explicitly supplied). Insufficient current history returns an unassessed result. With sufficient history, the supplied forecast must match the recomputed evidence and vectors before replay. The base case always runs. The default second case uses assumed stress demand. Callers may select named combinations of forecast vector, confirmed-receipt delays, directed route closures and additional transit days by destination from this donor. The dated CP 3.3 baseline and candidate use identical demand and supply within each case. The search reads opening lot quantities from the local projection, including only stock physically at the donor at dispatch. A route must be listed and available, and each released lot must satisfy the remaining shelf-life margin at arrival in every required case.

The result gives **additional** units on one route. To assess concurrent proposed withdrawals, supply all prior commitments as destination → batch → units. Each commitment must pass its own route and batch screens. The engine sums commitments across destinations per lot, rejects aggregate overdraw, and projects the combined withdrawal in every case before searching the remaining capacity. Every candidate projection includes those commitments. A deficient no-transfer baseline disqualifies the donor even if it recovers later. A deficient candidate fails on its first daily unmet demand or reserve shortfall within the first failing case. Cases are examined base first, then in the supplied order.

**Search bound and monotonicity.** Order eligible residual lots by ascending expiry, then batch ID. For a trial quantity, take a prefix of units in that fixed order. Search the inclusive interval from zero to the sum of eligible residual units, U. Increasing a prefix withdrawal leaves componentwise less or equal opening stock. Expiry and fixed receipts preserve that ordering. During FEFO service, the smaller inventory reaches each lot with at least as much demand still to serve, so its closing quantity for that lot cannot be larger. By induction over the seven days, increasing a prefix cannot improve daily unmet demand or reserve shortfall. Feasibility is therefore monotone for each fixed case, and for their intersection. Upper-midpoint binary search needs at most ceil(log2(U+1)) trial quantities beyond baseline and commitment checks.

The returned witness is maximal **within this prefix order**. The result includes eligible residual stock, batch withdrawals, baseline and combined witness projections, and the limiting case, date and numerical reason. A donor-protection limit reports the failed next unit. A physical limit reports eligible stock and applicable batch exclusions. A confirmed zero is distinct from insufficient history, which returns an unassessed maximum. Route capacities calculated independently must never be summed. This local operation neither reserves stock persistently nor evaluates recipient outcomes. The caller must supply the complete set of shared commitments for each assessment. Network allocation and independent plan validation remain later gates.

## Evaluation and information boundaries

| Track | Forecast origin, target and scoring |
| --- | --- |
| Monthly historical research | Per available facility–SKU series, use rolling month origins and only earlier completed months. Compare the previous calendar month with the mean of the three immediately preceding calendar months. Score both on the same eligible observed targets with complete eligible history. Report absolute error (units/month), signed forecast-minus-observed bias, scored/eligible counts and exclusions by series. Report aggregate results per source product using its recorded consumption units. Monthly totals cannot validate seven-day timing, stockouts, batch expiry or donor protection. |
| Synthetic daily operations | At a dated origin freeze history, opening snapshot, confirmed supply and declared planning assumptions. Issue seven predictions before exposing realized demand vectors or evaluation overlays. Score the unrounded base mean against realized synthetic demand by horizon day and SKU (mean absolute error and signed bias in units/day, coverage and abstentions). Separately replay matched baseline and candidate under each realization and report daily unmet, reserve shortfall, first shortage, expiry and transfer-induced deltas. Label assumed stress and authored disruptions separately from observed errors. |

Use chronological train/development/evaluation cutoffs. During rolling evaluation refit only on information available at that origin. Keep all outcomes used for tuning strictly before the first evaluation origin, including the last date of any seven-day tuning target. Fit preprocessing, choose thresholds, rounding and stress settings on development inputs only. Freeze versions, origins and parameters before evaluation. For monthly data with unknown reporting lag, disclose the assumed availability cutoff and limit claims accordingly. Never disaggregate monthly totals into daily labels. Never derive features from future consumption, evaluation demand, realized delay/closure, or future receipt confirmation. Development seeds 1000–1099 and held-out seeds 9000–9099 remain disjoint. Held-out scenarios are reserved for later authorized evaluation.

### CP 3.5 scoring and reproduction

For each SKU, let error equal forecast minus target. MAE averages absolute errors, RMSE is the square root of the mean squared error, and signed bias averages signed errors. WAPE divides total absolute error by the sum of the scored actuals and is reported as a fraction. Zero total actuals give a null WAPE. Empty scored sets give null errors. Coverage divides scored by eligible target observations and is null when the denominator is zero. Aggregate counts across sites within a product. Keep errors and denominators separate across products.

Monthly evaluation uses first-of-month origins and assumes completed prior months were available by each origin. Flag 1 is provisionally treated as potentially censored and excluded from history and targets. Flag 0 permits observed zero. The flag interpretation and reporting lag are unverified. A series gap remains absent. A missing or flagged lag disqualifies **both** forecasts for that eligible target. The insufficient-evidence count measures abstentions under this common-history rule, including warm-up months. Excluded flagged targets are counted separately. An optional `--start YYYY-MM-01` restricts scoring while retaining earlier eligible history. No model tuning is performed.

Run locally from the repository root:

```sh
backend/.venv/bin/python backend/scripts/evaluate_historical.py datasets/raw/sierra-leone/S2.csv.zip \
  --facility hf_pk --sku productID --month date --consumption consumption --stockout stockout
```

The script selects the five required fields and aggregates before printing JSON. It records the archive fingerprint and cutoff. If column names differ, pass the exact headers using `--facility`, `--sku`, `--month`, `--consumption`, and `--stockout`. Use the source product identifier for SKU and observed consumption for quantity. Normalization columns and coordinates have no role in scoring. The source product's physical unit and flag semantics require local verification.

Daily evaluation accepts a foundation-validated development snapshot and frozen forecast policy. It issues each pair's forecast from pre-origin consumption before reading the seven base synthetic target values. Scenario overrides are outside this interface. A pair with insufficient evidence contributes seven unscored target days and one insufficient origin. Results are available per SKU for the week and for each horizon day, ordered D through D+6. Daily target vectors are authored synthetic assumptions. Monthly scoring measures recorded consumption. Neither track identifies latent historical demand.

## Foundation compatibility and approval decisions

- Snapshot schema and policy versions are literal and the hash covers snapshot demand. Preserve the original snapshot and overlays. Store derived forecasts, scenario assumptions and evidence in separate versioned result records within the modular monolith. Record input hash, split/seed, origin, policy/model version and exact scenario inputs or digest. Keep the full snapshot hash as provenance only.
- Demand.units and scenario demand overrides are full, undated weekly vectors anchored at D. They represent synthetic scenario assumptions or evaluation targets. Pass only pre-origin Consumption records to the estimator. Planning uses its derived vectors and explicitly declared stresses. Evaluation applies authored replacements to the synthetic realization once, without multiplying them again. Receipt status has no confirmation timestamp. For an operational origin use the snapshot as known on D. Earlier origins need their own as-of supply and stock records for inventory replay.
- The CP 3.3 signature calendar above resolves the product example’s ordinal day labels while preserving the foundation event order.
- The approved CP 3.1 decisions apply at their respective gates. CP 3.2 implements the daily estimator and CP 3.3 implements the single-site projection.

## Implementation gates and acceptance

Proposed internal Python interfaces below use validated foundation records and separate derived results. Paths are relative to backend/. Each checkpoint requires approval before proceeding. No API or new dependency is required here.

| Gate and planned files | Interface and focused acceptance checks |
| --- | --- |
| CP 3.2 · medequiflow/forecasting.py and tests/test_forecasting.py | forecast(history_for_pair, origin, policy) returns evidence and dated base/stress vectors or insufficient evidence. Check 14 versus 13 usable days, day −28/−90 boundaries, configurable minimum, true zero, positive censored and null missing quantities, exact mean, fractional stress rounding and seven dates. Changing post-origin values must leave fitted values unchanged. |
| CP 3.3 · medequiflow/projection.py and tests/test_projection.py | project(snapshot, dated_demand, supply_assumptions, withdrawals) returns dated batch ledger and daily outcomes. Check expiry on D, same-day receipt before consumption but after dispatch, delayed/unconfirmed receipts, FEFO ties, blocked lots, conservation and first unmet date. Include a reserve breach without unmet demand. |
| CP 3.4 · medequiflow/envelope.py and tests/test_envelope.py | envelope(snapshot, donor, sku, route, planning_scenarios) returns conditional maximum, witness lots and limiting evidence or unassessed status. Check a stress-limited maximum and failure one unit above it, baseline-deficient exclusion, transient daily shortfall despite later replenishment, arrival shelf life, closed route and joint over-allocation. Compare to small exhaustive reference cases. |
| CP 3.5 · medequiflow/forecast_evaluation.py and tests/test_forecast_evaluation.py | Separate monthly and daily evaluators take dated series/origins or development scenarios and frozen policy, returning metrics with units, coverage and provenance. Check hand-calculated metrics, skipped missing months, target-window separation and unchanged predictions when future targets or evaluation overlays change. Use development-only cases, check split guards and reproducibility, and report actual checks and limitations for Phase 3 review. |

CP 3.3 verification on 2026-11-30 passed all 83 tests, including 18 projection cases. These checks cover the local ledger and modeled signature outcomes. Forecast accuracy and network-wide conservation await later evaluation.

CP 3.4 verification passed all 99 tests, including 16 envelope cases. Four small two-lot cases enumerated every integer batch combination and checked the prefix maximum against replay.
