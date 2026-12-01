# MedEquiFlow — progress

Date: 2026-11-30. Phase 1 approved by user, including ContinuityProof as signature innovation. Specification v1.0 frozen; changes require justification and user approval.

Completed: research, preliminary competitor analysis, problem definition, product naming (not trademark clearance), data strategy, safety boundaries, bounded algorithm specification, evaluation method, cost strategy and ContinuityProof refinement. Phase 1 Git gate not applicable (pre-repository).

## Phase 2 — closed

- [x] CP2.1 Local environment and allowance verified. Completion confirmed by the project owner.
- [x] CP2.2 Repository and foundation checkpoint confirmed complete by the project owner. The Python backend lockfile was created and exercised in CP2.4.
- [x] CP2.3 Monthly research audit completed. See [DATA_PROVENANCE.md](DATA_PROVENANCE.md) for provenance, structural and chronological checks, and usage limitations.
- [x] CP2.4 Strict data models, independent cross-record validator, seeded development fixture, eight scenario overlays, data dictionary and focused acceptance tests implemented. Approved and closed after 44 passing foundation tests.
- [x] CP2.5 Foundation regressions and local CP-SAT compatibility probes complete. Approved by the project owner.
- [x] CP2.6 Final review approved. The SKU exclusion blocker is resolved.

### CP2.4 verification, 2026-11-30

Python 3.12.16 and uv 0.13.10. A fresh virtual environment synchronized successfully with `uv sync --project backend --locked`. Installed Pydantic 2.14.4, pytest 9.2.0 and their required dependencies. No additional expenditure.

Development seed 1000 produced 12 fictional facilities, 20 exact synthetic SKUs, 480 lots and 480 opening balances. The 21,600 daily records span 2026-09-02 through 2026-11-30 (20,711 observed, 691 stockout-censored, 198 missing). The seven-day horizon begins 2026-12-01. There are 240 weekly demand vectors, 11 directed routes, one confirmed replenishment and eight scenarios. Snapshot SHA-256 is `21fe57fb0a1a7ec44b4bd0b5a05abdc83c9b964b3a65d5458b40cac46814b431`.

All 27 pytest cases passed, including complete fixture regeneration, split enforcement, scenario conditions, strict invalid-input rejection, freshness and batch eligibility at arrival. See [DATA_DICTIONARY.md](DATA_DICTIONARY.md) for reproduction commands and field definitions.

The fixture uses a small fictional hub network and assumed reserve and shelf-life policies. Opening counts and scenario demands are synthetic. Held-out seeds remain reserved. Transfer outcomes, independent plan replay, scientific performance and runtime benchmarks remain unmeasured. Monthly research records were not accessed in CP2.4. Phase 3–10 remain pending.

### CP2.4 targeted review fixes

The first run of 17 new regression cases produced 14 failures and three passes, reproducing all four findings. After the fixes, all 44 foundation cases passed. Inventory quantities are checked on assignment and independently after hashing. The unavailable-route fixture must close the sole available inbound edge to F01. SKU strength requires an explicit mass or mass concentration. Seed partitions are checked before generation and again during snapshot validation.

The published fixture already satisfies the stricter checks and matches in-memory regeneration byte for byte. Its snapshot hash and eight scenarios are preserved. The project owner approved and closed CP2.4.

### CP2.5 foundation and solver compatibility

CPython 3.12.16 with Google OR-Tools 9.15.6755 passed the small allocation (OPTIMAL), infeasible allocation (INFEASIBLE) and 1,680-variable synthetic workload (OPTIMAL). The workload took 0.34 seconds end to end with 102.75 MiB peak RSS. The first small-probe process took 26.25 seconds end to end. All solves used one worker, seed 25 and a five-second solver limit. Locked synchronization succeeded and all 44 foundation tests passed in 2.16 seconds. The development fixture retained its file SHA-256. No held-out dataset was generated or hosting provisioned. See [solver feasibility](SOLVER_FEASIBILITY.md) for timing boundaries, memory measurements and hosting limitations. CP2.5 approval recorded.

### CP2.6 final review

The four CP2.4 regression fixes passed review and all 44 foundation tests passed in 2.19 seconds. A separate safety check reproduced a blocker. Assigning either `controlled=True` or `temperature_sensitive=True` to a loaded SKU raises a Pydantic validation error but leaves the prohibited flag set. Recomputing the snapshot digest and calling independent validation then succeeds. The published fixture contains eligible SKU definitions. Closure requires a regression covering failed assignments and independent rejection of both prohibited flags.

Offline locked synchronization passed. Development seed 1000 reproduced the published file byte for byte (file SHA-256 `0925b6f5ce458945ff19d4950a3a94381bb182d05904d54dfb1d635c454e4a72`). The three CP-SAT probes returned OPTIMAL, INFEASIBLE and OPTIMAL in separate processes. The bounded workload took 0.0121 s solver time and 0.34 s whole-process time with 102.84 MiB peak RSS. Source inspection confirmed one worker, seed 25, a five-second solver limit and platform-specific RSS units.

Reviewed the tracked diff and untracked Phase 2 files. Documentation distinguishes aggregate monthly research, synthetic daily fixtures and local compatibility measurements. No later-phase implementation was present. Git exclusions cover raw data, local environments and generated caches. The intended files showed no credential-pattern matches. Nothing was staged. No raw contents or held-out fixtures were used.

### CP2.6 SKU exclusion blocker resolved

Before the fix, four of six new regression cases failed. Both failed assignments left prohibited state, and both bypassed flag mutations passed independent validation after rehashing. The two stale-hash cases were already rejected. Field validation now rejects a prohibited flag before assignment, preserving the valid SKU. Independent validation requires both flags to be explicitly false on every SKU.

All 50 foundation tests passed in 2.75 seconds, including the six regression cases and deterministic fixture regeneration. Before-and-after SHA-256 checks matched for the published fixture, dependency manifest and lockfile. CP2.6 is ready for approval.

## CP 2.6 — Final technical approval

- All 50 foundation tests passed.
- Healthcare safety regression blocker resolved.
- Independent validation rejects prohibited medicine flags.
- Published fixture and dependency hashes preserved.
- CP 2.1–2.5 approved.
- CP 2.6 technical review approved.
- Phase 2 closed. The project owner confirmed PR #1 merged at `aac256e`.
- Additional expenditure: INR 0 reported.
- Phase 3 implementation not started.

## Phase 3 — forecasting

CP 3.1 approved. [FORECASTING_SPEC.md](FORECASTING_SPEC.md) records the adopted fallback, rounding, stress, monthly baseline and donor exclusion policies. The signature fixture dates and daily reserve semantics are assigned to CP 3.3.

### CP 3.2 — implemented, awaiting review

The daily estimator accepts consumption history for one facility and SKU. It reports the selected window, usable, missing and censored counts, exact unrounded mean, and seven dated operational base and assumed-stress quantities. Insufficient evidence yields an explicit reason without demand estimates. Observed consumption on usable days may underrepresent latent demand.

From `backend/`, `.venv/bin/python -m pytest -q` passed all 65 cases in 2.79 seconds (50 foundation, 15 forecasting). The published fixture and dependency lockfile retained their SHA-256 hashes. Forecast accuracy remains unevaluated. The project owner approved CP 3.2 after the 65 passing tests.

### CP 3.3 — implemented, awaiting review

Added the batch-aware, seven-day local projection and focused tests. Daily rows report physical and usable balances, FEFO consumption, expiry, unmet units and closing reserve shortfall. The engine reconciles each lot each day. The published development snapshot runs through the forecast and projection interfaces.

The signature calendar now specifies December 1 dispatch, December 2 nearby arrival, December 4 or 5 distant arrival, and December 7 final close. Separate synthetic site ledgers reproduced the 60-unit donor reserve shortfall, the delayed recipient’s 40 unmet units on December 4, and the split that covers demand and maintains daily reserves.

From `backend/`, `.venv/bin/python -m pytest -q` passed all 83 cases in 2.86 seconds (50 foundation, 15 forecasting, 18 projection). Before-and-after SHA-256 checks matched for the published development fixture and backend lockfile. Withdrawals are local outflows. Network transfer replay and donor envelope calculations remain pending. The project owner approved CP 3.3 after the 83 passing tests.

### CP 3.4 — implemented, awaiting review

Added the local donor–SKU–route envelope and its regression tests. The engine projects no transfer and aggregate candidate withdrawals with matched demand, receipt delays and daily reserve checks. It screens route availability and shelf life at modeled arrival. Shared commitments consume the same opening-stock and donor-continuity allowance across routes.

From `backend/`, `.venv/bin/python -m pytest -q` passed all 99 tests in 2.87 seconds (83 prior cases and 16 envelope cases). Four small exhaustive references checked the fixed-order search. A synthetic test verified 27 base-only units, 13 under the additional stress case, and 3 additional units after a 10-unit commitment. The published development fixture and backend lockfile retained their SHA-256 hashes.

Capacity is conditional on the selected scenarios, supplied commitments and fixed expiry/ID withdrawal order. The checkpoint assesses donor continuity only. The owner approved CP 3.4 after the 99 passing tests.

### CP 3.5 — implemented, awaiting review

Added paired monthly rolling-origin scoring, a local aggregate-only historical CLI, and development-only seven-day scoring. The complete suite passed all 105 cases in 2.96 seconds, including six evaluation regressions. CLI verification used a synthetic ZIP. Historical metrics were pending at this initial check. The monthly flag and reporting lag assumptions require source confirmation.

Published development seed 1000, forecast origin 2026-12-01, rolling-mean-v1 default policy. Forecast availability was 100% for each SKU with zero insufficient origins and zero unscored days. All 240 facility–SKU origins contributed seven days each. MAE, RMSE and signed bias are synthetic tablet units/day within SKU. WAPE is a fraction. Figures are rounded to three decimals.

| SKU | Scored days | MAE | RMSE | WAPE | Signed bias |
| --- | ---: | ---: | ---: | ---: | ---: |
| S01 | 84 | 3.185 | 3.266 | 0.319 | -3.185 |
| S02 | 84 | 3.295 | 3.358 | 0.330 | -3.295 |
| S03 | 84 | 2.735 | 2.887 | 0.273 | -2.735 |
| S04 | 84 | 2.504 | 2.950 | 0.286 | -1.563 |
| S05 | 84 | 2.132 | 2.591 | 0.245 | -1.360 |
| S06 | 84 | 2.571 | 3.071 | 0.305 | -1.694 |
| S07 | 84 | 2.555 | 3.031 | 0.303 | -1.459 |
| S08 | 84 | 2.262 | 2.790 | 0.269 | -1.490 |
| S09 | 84 | 2.823 | 3.340 | 0.323 | -2.056 |
| S10 | 84 | 2.475 | 2.996 | 0.287 | -1.844 |
| S11 | 84 | 2.357 | 2.807 | 0.277 | -1.576 |
| S12 | 84 | 2.465 | 2.944 | 0.281 | -1.631 |
| S13 | 84 | 2.536 | 3.099 | 0.300 | -1.700 |
| S14 | 84 | 1.981 | 2.344 | 0.254 | -0.723 |
| S15 | 84 | 2.635 | 3.160 | 0.307 | -1.899 |
| S16 | 84 | 2.556 | 3.069 | 0.288 | -2.026 |
| S17 | 84 | 2.463 | 2.870 | 0.288 | -1.304 |
| S18 | 84 | 2.153 | 2.606 | 0.260 | -1.487 |
| S19 | 84 | 2.430 | 2.995 | 0.293 | -1.325 |
| S20 | 84 | 2.711 | 3.381 | 0.312 | -2.119 |

The published fixture and backend lockfile matched their pre-checkpoint SHA-256 hashes. CP 3.5 awaits owner review.

### CP 3.5 — remaining verification, awaiting owner approval

The [forecast evaluation](FORECAST_EVALUATION.md) records the owner's manual Dryad run, explicit column mappings and limitations. Paired historical coverage was 32.86%. Mean per-product WAPE fell from 75.28% to 72.66% with the three-month mean. This verification used synthetic archives to test member selection and ambiguity rejection.

On the published development fixture, operational base and stress forecasts covered 605 and 1,090 of 1,680 daily targets, respectively. They covered 42 and 171 of 240 facility–SKU weekly totals. The evaluation reports exceedance counts and magnitudes by SKU. The stress multiplier remained 1.30. Held-out performance remains unmeasured.

All 108 tests passed in 3.15 seconds with `.venv/bin/python -m pytest -q` from `backend/`. SHA-256 values matched before and after testing and matched the repository baselines:

- Published development fixture — `0925b6f5ce458945ff19d4950a3a94381bb182d05904d54dfb1d635c454e4a72`
- Backend lockfile — `327fa445b73df1aff27f6e7155ecd3002eb3a9f5004399b3afb12dfd9eb1e2f6`

The owner approved CP 3.5 after 108 passing tests and completion of the historical and synthetic evaluations.

### CP 3.6 — final Phase 3 review, closure blocked

All 108 tests passed in 3.13 s. Offline lock and environment checks passed. The fixture and lockfile matched the hashes above. Git ignore checks covered raw data, environment files, keys, caches and artifacts. No ignored files were tracked. Recalculation reproduced stress coverage of 1,090/1,680 days (64.9%) and 171/240 facility–SKU weeks (71.3%) under the assumed 30% increase.

- **High.** In a validated in-memory development snapshot, all 90 F03/S01 observations were changed to missing. A fresh forecast abstained. Supplying the original forecast for the same origin still returned 61 verified units for F03 → F01. The envelope does not bind the forecast to the snapshot history.
- **Medium.** The historical CLI retries slash-date formats per row. In a synthetic US-format series for April through June, it accepted January 7 (`1/7/2026`) as July 1 and scored it against April–June.
- **Low.** Replacing a synthetic ZIP at its path after scoring produced metrics from the first archive and the SHA-256 of its replacement.

The historical totals remain owner-reported. Held-out performance remains unmeasured. CP 3.6 awaits owner direction on the findings.

### CP 3.6 — three review defects corrected, awaiting approval

Seven regression cases ran before implementation. Five failed and two malformed-date controls passed. After correction all 115 tests passed in 3.51 s. The published development fixture and dependency lockfile retained their CP 3.5 SHA-256 values.

- The envelope recomputes donor demand from current history under the selected forecast policy. F03/S01 still supports 61 units under the original development inputs. After all 90 observations become missing in a revalidated in-memory snapshot, the old forecast yields an unassessed maximum and no withdrawal. With sufficient evidence, inconsistent forecasts and policy mismatches are rejected.
- The historical CLI requires first-of-month US dates. January 7 stops evaluation at the offending row. Historical metrics still come from the owner's earlier run.
- Replacing the archive path during scoring leaves the reported hash bound to the original compressed bytes. The compressed ZIP must fit in memory. The [owner rerun command](FORECAST_EVALUATION.md#historical-monthly-consumption) uses the original column mappings.

Held-out performance, historical reporting lag and flag semantics remain unverified. CP 3.6 awaits owner approval.

The CP 3.6 compatibility correction restored US two-digit source years alongside four-digit years, using the CP 2.3 century mapping. All 123 tests passed in 3.84 s, including the 68/69 cutoff, invalid calendar dates and rejection of January 7 in either year format. The published fixture and backend lockfile retained their CP 3.5 hashes. Verification used synthetic dates without accessing the raw archive.

## CP 3.6 — Final technical approval

- All 123 tests passed in 3.85 seconds.
- Stale forecast authorization defect resolved.
- Historical date parsing and archive provenance corrected.
- Original and corrected historical reports are byte-for-byte identical.
- Published synthetic fixture and dependency lockfile unchanged.
- Raw research data remains excluded from Git.
- CP 3.1–3.5 approved.
- CP 3.6 technical verification approved.
- Phase 3 closure pending pull request verification and merge.
- Forecast uncertainty and evaluation limitations remain documented.
- Additional expenditure: INR 0 reported.
- Phase 4 implementation not started.

## Phase 3 closure and CP 4.1 approval gate

Phase 3 is closed. The owner confirmed PR #2 merged at `816b688` with all 123 local tests passing. Local Git history identifies that commit as the PR #2 merge.

[CP 4.1 mathematical optimization specification](OPTIMIZATION_SPEC.md) is drafted for approval. It defines shared batch allocations, joint donor protection, lexicographic scoring and the unvalidated candidate handoff to Phase 5. Its numerical policy defaults, execution limits and authored fixture assumptions await approval. CP 4.2 implementation awaits this gate.

## CP 4.1 approved · CP 4.2 implemented, awaiting review

The owner approved equal scenario weights, 10,000-point integer scaling, zero objective-stage degradation, per-route trip cost and consolidation, deterministic final tie-breaking, whole-scope abstention for insufficient evidence, one worker, seed 25, the five-second total solve budget, explicit size caps and authored signature fixture assumptions.

Added typed candidate screening and 20 focused regression cases. The default screen of the published synthetic development snapshot assessed 240 facility–SKU pairs across two cases (480 local baselines), identified two recipient shortage pairs and returned four physical candidate lines. These are screening counts. Joint donor capacity and independent plan validation remain pending.

From backend/, `.venv/bin/python -m pytest -q` passed all 143 tests in 7.08 seconds. Fixture and lockfile SHA-256 matched the CP 3.5 values before and after verification. CP 4.2 awaits owner review.

## CP 4.2 approved · CP 4.3 implemented, awaiting review

The owner approved CP 4.2 based on the 143 passing tests. CP 4.3 implements the primary integer CP-SAT model, shared batch allocations, joint daily donor constraints, exact FEFO and typed unvalidated plan evidence. It checks improving incumbents against matched local projections under one five-second request budget.

From backend/, `.venv/bin/python -m pytest -q` passed all 161 tests in 13.04 seconds, including 18 new cases. These include exhaustive small allocation comparisons, infeasible forced withdrawals, delayed receipts and transfers, FEFO ties, expiry, solver status handling and the separately authored December 1–7 allocation example with a changed recipient opening count.

One local run on the published development snapshot returned OPTIMAL for the primary objective in 0.252 seconds of optimizer runtime. The integer score went from 1,076 to 0. Modeled unmet tablets went from 22 to 0 in base and 57 to 0 in assumed stress. The returned candidate is unvalidated. The primary objective permits unnecessary shipments among tied optima. These development results do not measure held-out performance.

Before and after verification the development fixture and backend lockfile matched their CP 3.5 SHA-256 values. CP 4.3 awaits owner review.

## CP 4.3 approved · CP 4.4 implemented, awaiting review

The owner approved CP 4.3 after 161 passing tests and the computed primary objective. CP 4.4 adds sequential objective locks, equal-weight normalized expiry, shared route trips, canonical ties and checked-incumbent retention across a single five-second budget. Expiry normalization uses external physical supply per exact SKU and case. The full suite passed all 173 tests in 16.29 seconds from backend/ with `.venv/bin/python -m pytest -q`. Twelve added cases cover exhaustive equity and tie comparisons, multiple SKU denominators, an expiry-only improvement, shared trips, zero demand, overflow and interrupted stages.

Matched local runs used the published development fixture, base plus assumed stress, with one worker and seed 25. Objective points below sum equal-weight groups. Worst service is the minimum across positive-demand pairs and cases. Costs are minor units per activated trip.

| Returned plan | Unmet points | Worst service points | Expiry points | Trip cost | Units / lines | Solver result | Runtime |
| --- | ---: | ---: | ---: | ---: | ---: | --- | ---: |
| No-transfer baseline | 1,076 | 4,107 | 1,996 | 0 | 0 / 0 | Reference | — |
| CP 4.3 primary only | 0 | 10,000 | 1,996 | 200 | 96 / 4 | Primary OPTIMAL | 0.271 s |
| CP 4.4 lexicographic | 0 | 10,000 | 1,996 | 200 | 57 / 2 | All 10 stages OPTIMAL | 0.360 s |

The primary comparator shipped 27 and 6 units from F03-S01-0 and F03-S01-1 to F01, then 5 and 58 units from F03-S19-0 and F03-S19-1 to F12. CP 4.4 shipped 33 from F03-S01-1 to F01 and 24 from F03-S19-1 to F12. Both activated two directed trips, met all modeled demand and recorded 128 expired tablets in base and 124 in stress. CP 4.4 eliminated 39 dispatched units and two batch lines. Both candidates are unvalidated. These are synthetic development results.

The fixture and lockfile SHA-256 values matched their CP 3.5 baselines before and after verification. CP 4.4 awaits owner review.

## CP 4.4 approved · CP 4.5 implemented, awaiting review

The owner approved CP 4.4 after 173 passing tests and the reduction from 96 to 57 dispatched units at the same higher-priority objective values.

The [preliminary optimization benchmark](OPTIMIZATION_BENCHMARK.md) compares five strategies on two synthetic inputs, with three sequential fresh-process runs per combination. On the December 1–7 signature, the full solver computed A 40 / B 120 in all three runs, meeting demand and protecting both donors in the normal and delayed cases. Nearest-first produced reserve shortfalls of 18 and 60 at A on December 6 and 7. Largest-surplus-first left 40 units unmet at R on December 4 in the delayed case. On development, full and both heuristics shipped 57 units on two lines; primary-only shipped 96 on four. All four met modeled demand at trip cost 200.

All eight full signature stages and all ten full development stages returned OPTIMAL in each repeat. The checked allocations preserved every completed objective lock. Full planning elapsed time ranged from 25.62–26.68 ms on the signature and 235.10–236.29 ms on development. The report records stage timing, whole-process time, peak RSS, per-case outcomes, rounding and reproduction commands.

The benchmark reuses candidate screening and fixed-movement local projections. The solver now reports model construction time. Two comparator regressions cover the nearest donor's daily reserve breaches and the distant donor's delayed arrival. All 175 tests passed in 16.70 seconds with `.venv/bin/python -m pytest -q` from backend/. The development fixture and backend lockfile matched their CP 3.5 SHA-256 values before and after verification. Independent network replay and held-out evaluation remain pending. CP 4.5 awaits owner review.

## CP 4.5 approved · CP 4.6 final review awaiting owner decision

The owner approved CP 4.5 on 175 passing tests and preliminary benchmarks. CP 4.6 reproduced three evidence defects.

- **Medium.** With six units for two recipients and the shared clock near expiry after the primary lock, a real UNKNOWN service solve reported an upper bound of 0. The uninterrupted optimum was 4,285 points.
- **Low.** A floating-point cost lower bound exceeded the exact locked optimum of 36,028,797,018,963,973 by three minor units.
- **Low.** Insufficient history at F02 masked a stale F01 forecast (2,000 supplied versus 2,002 recomputed). The request abstained safely but skipped mismatch rejection.

All 175 tests passed in 16.67 s. Thirty fresh processes reproduced benchmark outcomes and locks. Full signature and development planning took 25.3–25.6 and 233.1–236.7 ms, with peak RSS of 143.05–143.13 and 166.17–166.20 MiB respectively. The development model had four allocation variables, 663 total variables and 723 pre-lock constraints. Dated movements and 6,860 lot-days reconciled. First-stage UNKNOWN returned empty. Final-stage UNKNOWN and late OPTIMAL preserved seven locks and the checked incumbent with one tie unresolved. Offline dependency checks, fixture and lockfile hashes and Git exclusions passed. Candidates await independent Phase 5 replay.

## CP 4.6 review corrections awaiting approval

All six new regression cases failed before correction and passed afterward. UNKNOWN now leaves the service bound unavailable in the six-unit case with a verified optimum of 4,285. A solve that finishes after the shared deadline also leaves the bound unavailable. Completed stages use the checked integer objective as their bound. At a transport cost of 36,028,797,018,963,973 minor units the completed lock and bound are exact, while an interrupted FEASIBLE stage suppresses the imprecise dual. Supplied forecast records with mismatched identity, history or policy now raise ValueError before whole-scope abstention. Matching records still allow abstention.

The complete backend suite passed all 181 cases in 18.02 s. The two targeted full-solver runs reproduced the 40/120 signature and 33/24 development allocations with eight and ten exact locks respectively. Both candidates await independent Phase 5 replay. Before and after verification, the development fixture and backend lockfile matched the CP 3.5 SHA-256 baselines. CP 4.6 awaits owner approval.

## CP 4.6 — Final technical approval

- All 181 regression tests passed.
- Six new regression cases resolved all three review defects.
- Invalid timeout bounds are no longer reported.
- Exact integer objective precision preserved.
- Forecast consistency checked before whole-scope abstention.
- Signature 40/120 and development 33/24 allocations reproduced.
- All completed objective locks preserved.
- Published fixture and dependency lockfile unchanged.
- CP 4.1–4.5 approved.
- CP 4.6 technical verification approved.
- Phase 4 closure pending pull request verification and merge.
- Candidate plans remain unvalidated pending Phase 5 replay.
- Additional expenditure: INR 0 reported.
- Phase 5 implementation not started.
