# Can medicine redistribution relieve a shortage without creating one elsewhere?

**MedEquiFlow · Scientific evidence and impact brief**

A district medicine planner sees stock on one shelf and a shortage on another. Sending a batch can help the recipient today and leave the donor short later in the week. The proposed societal benefit is better continuity of essential medicines across communities, including those with the weakest service. The study tests the underlying planning decision in synthetic networks.

**In 500 of 800 held-out cases**, the full policy reduced unmet demand at screened recipients without increasing donor shortages or reserve shortfalls. In 200 cases recipients gained while donors incurred harm. In the remaining 100 cases a blocked shipment triggered empty dispatch. These three outcomes answer different parts of the research question. A lower network total alone cannot tell a planner who bore the cost.

## What ContinuityProof measures

A donor's transferable-stock envelope estimates how many eligible units can leave under specified demand, arrival and reserve assumptions. Several individually feasible shipments can still overdraw one batch. The planner therefore evaluates the joint allocation. An independent verifier replays the proposed dispatch and empty dispatch from the same snapshot, with the same exact SKUs, dated lots, demand and disruptions. Daily comparison reveals whether an existing donor shortage worsens and whether the recipient gains before the shipment is too late. [Product specification](PRODUCT_SPEC.md) · [Verification specification](VERIFICATION_SPEC.md)

## Study design

The experimental unit was a synthetic network. Each of 100 held-out seeds (9000–9099) produced 12 facilities and 20 exact SKUs. For each seed, seven strategy configurations used origin-known inputs. Their day-zero decisions were sealed before realized demand and disruptions were opened. Independent replay followed each fixed allocation over December 1–7, 2026, using the same empty-dispatch baseline for each seed and case.

Eight scenarios had equal weight within each seed: ordinary shortage, demand surge, delayed replenishment, competing recipients, near expiry, donor displacement, no feasible transfer and unavailable route. This gave 800 scheduled cases per strategy and **5,600 primary records**. Combined disruption and stale inventory contributed **1,400 additional diagnostic records with zero primary weight**. Rejected or blocked primary proposals retained their matched empty-dispatch policy outcome in the denominator. Their candidate-arm metrics remained unavailable.

For each endpoint, the percentage reduction divides the aggregate improvement by the no-transfer total. Paired 95% percentile intervals use 10,000 draws with replacement of 100 whole seeds (PCG64 seed 801). Each draw keeps all scenarios and strategies for a selected network together. Intervals describe variation across networks under this generator and weighting. Secondary strategy comparisons are descriptive. [Registered protocol](EVALUATION_SPEC_CP8_1.md) · [Evaluation specification](EVALUATION_SPEC.md)

## Results against predefined targets

All three endpoints cover the same 800 matched full-policy and no-transfer cases. A stockout day counts one facility/SKU with unmet demand on one day.

| Endpoint | No-transfer total | Mean per case, no transfer → full | Reduction (paired 95% interval) | Predefined target |
| --- | ---: | ---: | --- | --- |
| Network unmet tablets | 79,043 | 98.80375 → 52.33 | **47.04%** (46.02–48.02%) | ≥30%, met |
| Facility/SKU stockout days | 7,956 | 9.945 → 4.64125 | **53.33%** (51.49–55.09%) | ≥30%, met |
| Expired tablets | 96,000 | 120 → 120 | **0%** (0–0%) | ≥20%, missed |

Both shortage reductions cleared their targets even at the lower interval bound. Every strategy had the same mean expiry waste.

### What changes when a planner chooses another strategy?

| Strategy and planning rule | Mean network unmet tablets/case | Mean transfer-induced donor unmet tablets/case |
| --- | ---: | ---: |
| No transfer · empty dispatch | 98.80375 | 0 |
| Nearest-first · earliest eligible base arrival | 54.5025 | 7.1125 |
| Largest-surplus-first · greatest worst-case closing surplus | 54.5025 | 7.1125 |
| Safety-constrained greedy · improving increments under joint donor limits | 52.33 | 7.4875 |
| Base-only optimization · full objective sequence on base demand | 71.84375 | 4.1025 |
| Primary-only optimization · minimize normalized unmet demand under base and stress | 48.675 | 10.5375 |
| Full ContinuityProof · add service equity, expiry, dispatch cost and tie-breaks | 52.33 | 7.4875 |

Safety-constrained greedy tied full on network unmet demand in every matched case. Primary-only left fewer tablets unmet across the network, while full induced fewer unmet tablets at donors. Base-only illustrates another choice: it induced less donor unmet demand than full but left substantially more demand unmet overall.

### Attribution and residual risk

A case counts as **donor harm** if, on any day, a dispatching facility/SKU has a positive increase in unmet tablets **or** reserve shortfall relative to its matched empty-dispatch baseline. A facility can meet every request and still dip further below reserve. Recipient benefit means a reduction in total unmet demand among recipients identified at the planning origin.

Of the 700 full-policy dispatches, 200 induced donor harm (28.57%). These occurred in all 100 donor-displacement cases and all 100 cases labeled no feasible transfer. The 100 unavailable-route cases account for all full-policy fallbacks. Required verification checked joint feasibility and donor protection under specified planning conditions. Among 692 distinct executed decisions, independent integrity checks found zero required-assessment or candidate-conservation violations. All six invalid controls were rejected. Passing those checks still left exposure to realized disruptions.

Across all strategies, 592 primary cases had physically blocked shipments and 64 used empty dispatch after a required rejection. Exploratory diagnostics recorded 692 risk flags and eight fallbacks under combined disruption. Stale inventory caused 700 rejections with unavailable arms. A risk flag can reflect unresolved demand or expiry as well as donor effects. [Phase 8 execution and integrity record](PROGRESS.md)

## One batch, two daily ledgers

The protocol selected the first sorted full-policy dispatch pair for seed 9000 in the ordinary-shortage scenario. On **December 1, 2026**, F03 dispatched **48 tablets of SKU S01, batch F03-S01-1**, to F01. The tablets arrived December 2. Each facility faced demand of ten S01 tablets per day.

| What the planner would see | Empty dispatch | Full policy |
| --- | --- | --- |
| F01 after serving demand on December 2 | 2 tablets left | 50 tablets left |
| F01 on December 3 | Served 2 of 10 | Served all 10 |
| F01 over December 1–7 | 48 unmet tablets | 0 unmet tablets |
| F03 at close on December 7 | 77 tablets left | 29 tablets left |
| F03 over December 1–7 | 0 unmet tablets and 0 reserve shortfall | 0 unmet tablets and 0 reserve shortfall |

The extra supply covered F01's week, while F03 finished with 48 fewer tablets and remained above its modeled reserve. F01 still ended December 7 with zero usable stock and a 15-tablet reserve shortfall. Serving the week's demand and maintaining a closing buffer are distinct outcomes.

## Evidence to use in the presentation

Paths below are relative to the owner-held, Git-ignored directory `artifacts/phase8/evidence-v2/`. The files already exist locally. The slide sequence can move from the single shipment to the population and then to the trade-off.

| Judge’s question | Existing approved exhibits | Value to point out |
| --- | --- | --- |
| Did this batch reach the recipient in time? | `trace.csv`, `REPORT.md` | F01 had 50 versus 2 tablets left on December 2. The daily rows bind each arm to its ledger digest. |
| How much shortage and waste changed? | `targets.csv`, `stockouts.svg`, `operations.svg` | Show the 53.33% stockout-day reduction and its interval alongside unchanged expiry of 120 tablets/case. |
| Could a simpler strategy do as well? | `network.svg`, `contrasts.csv` | Full and safety-constrained greedy each averaged 52.33 unmet tablets/case. |
| Who carried the risk? | `donors.svg`, `benefit_rates.csv`, `scenario_disposition.csv` | Use all 800 scheduled cases for the 500/200/100 split. Use the 700 dispatches only for the conditional harm rate. |

## Reproduction and scope

The pre-execution freeze bound input partitions, metric definitions, the protocol and independent replay implementation. The CP 8.4 digest binds the statistical aggregation code **after execution**. That later binding limits what can be verified prospectively. The run manifest identifies the retained execution, and the revised evidence manifest binds the report, tables, charts and integrity record. Prior approved reproduction checked 200 frozen partitions and 13,625 execution files. [Provenance and approved hashes](PROGRESS.md)

With the locked backend environment and owner-held frozen artifacts present, these commands reproduce the **report from retained records** and display its manifest digest. Run from the repository root.

```sh
backend/.venv/bin/python backend/scripts/report_phase8.py
shasum -a 256 artifacts/phase8/evidence-v2/manifest.json
```

Expected evidence-v2 manifest SHA-256: `3c636c7796c03f6c392dc258e1d2d4dca0b1bd52dcd482830a237c1b9c4946e2`. The archived original evidence bundle remains a separate reference. [Report generator](../backend/scripts/report_phase8.py)

| Evidence track | What it establishes |
| --- | --- |
| Historical forecasting | Eligible historical facility/product months describe forecast accuracy for recorded consumption. Missingness and stockout censoring limit interpretation. [Forecast evaluation](FORECAST_EVALUATION.md) |
| Preliminary development | The authored Signature fixture illustrates timing and reserves. The Development fixture exercises forecasting and planning. [Development benchmarks](OPTIMIZATION_BENCHMARK.md) |
| Held-out synthetic evaluation | Fixed decisions, paired seven-day realizations and independent ledgers support the modeled redistribution estimates above. Daily synthetic forecast comparisons are separately recorded in `forecast_daily.csv`. |
| Engineering verification | Recorded local checks include 423 backend tests, 74 frontend tests, six container browser tests and 30 macOS visual comparisons. Their scope is implementation and local release behavior. [Release record](PROGRESS.md) |

The intervention study used one synthetic generator with shared structural assumptions. Scenario frequencies were assigned by design. Clinical effectiveness and patient outcomes remain unvalidated. Human review is simulated and pending, with no authority to dispatch. Future research could test other network structures and disruption frequencies, examine why expiry remained unchanged, and assess planner interpretation of donor reserve risk before considering any authorized real-world evaluation.
