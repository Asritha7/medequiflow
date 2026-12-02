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

## Phase 4 closed · CP 5.1 specification awaiting approval

2026-12-01. The owner approved Phase 4. PR #3 merged at `41d406d`, verified in local Git history. The final Phase 4 local regression run recorded above passed all 181 cases. The 40/120 signature and 33/24 development allocations remain candidates pending independent replay.

[VERIFICATION_SPEC.md](VERIFICATION_SPEC.md) defines the proposed independent seven-day network replay, matched donor checks, objective comparisons, disruption cases, evidence format and CP 5.2–5.6 acceptance gates. CP 5.1 is documentation only. The original-request wrapper, authored demonstration manifest, verifier limits, exploratory closure handling and evidence/review semantics await owner approval. No additional expenditure. Next gate is CP 5.1 approval before CP 5.2 implementation.

## CP 5.1 approved · CP 5.2 deterministic network replay awaiting review

The owner approved the original-request wrapper, explicit demand provenance manifest, separate bounded verifier execution, canonical evidence digest, simulated human review and exploratory blocked-route handling. The CP 5.2 authorization includes the independent network replay originally scheduled under CP 5.3.

Added the local replay module and its focused tests. It reconstructs both arms from the frozen development request, checks the submitted lines against opening stock and case-specific routes, and reconciles daily site, batch and transit quantities. The Phase 4 plan entry point checks provenance before replay. Forecast and demonstration modes use distinct demand contracts.

| Synthetic fixture | Returned allocation | Baseline → plan unmet units | Plan expiry units | Site/batch/day rows compared, both arms and cases |
| --- | --- | --- | --- | ---: |
| Signature, base / delayed | F03 40, F04 120 to F02, S01 | 160 / 160 → 0 / 0 | 0 / 0 | 196 |
| Development seed 1000, base / stress | F03 to F01 S01 33 and F12 S19 24, both lots ending in -1 | 22 / 57 → 0 / 0 | 128 / 124 | 13,468 |

All compared daily pair and batch fields matched the Phase 4 projections, including combined arrivals, consumption, closing stock, unmet demand and reserve shortfall. Per-line transit and daily network reconciliation were calculated independently. These Phase 4 outputs contain no network transit ledger for direct comparison.

The complete backend suite passed **209 tests in 21.48 seconds** (181 existing, 28 new). Focused cases covered hand arithmetic, FEFO ties, same-day external and internal arrivals, expiry and rejected receipts, invalid provenance and movements, immutable inputs and fail-closed deadlines. Before and after testing, SHA-256 matched the published fixture (`0925b6f5ce458945ff19d4950a3a94381bb182d05904d54dfb1d635c454e4a72`) and backend lockfile (`327fa445b73df1aff27f6e7155ecd3002eb3a9f5004399b3afb12dfd9eb1e2f6`). No dependencies added or additional expenditure incurred. Candidate status remains unvalidated. Stop at CP 5.2 owner review.

## CP 5.2 approved · CP 5.3 counterfactual assessment awaiting review

The owner approved CP 5.2 based on 209 passing tests, 13,664 reconciled batch-day rows and matched signature and development outcomes. CP 5.3 adds matched daily comparisons, a separate donor-only replay of joint withdrawals, exact and scaled scores, independent claim and lock comparisons, and typed assessment decisions in verification.py. Both arms and all checks share one five-second cooperative deadline.

Both computed candidates returned `passed_modeled_checks`. Baseline → candidate results below use equal weights for the two required cases. Costs are minor units per consolidated directed trip.

| Metric | Signature (base / delayed) | Published development (base / stress) |
| --- | --- | --- |
| Weekly unresolved units | 160 / 160 → 0 / 0 | 22 / 57 → 0 / 0 |
| Worst weekly site/SKU service by case | 3/7 / 3/7 → full in both | 23/42 / 23/56 → full in both |
| Expiry units | 0 / 0 in both arms | 128 / 124 in both arms |
| Exact normalized unmet sum | 32/93 → 0 | 1805195/16815304 → 0 |
| Exact normalized expiry sum | 0 → 0 | 63716/319539 → 63716/319539 |
| Scaled unmet, worst service, expiry | (3442, 4285, 0) → (0, 10000, 0) | (1076, 4107, 1996) → (0, 10000, 1996) |
| Dispatched units, positive lines, trip cost | (0, 0, 0) → (160, 2, 200) | (0, 0, 0) → (57, 2, 200) |
| Allocation and completed locks compared | 40/120; 8 matched | 33/24; 10 matched |

All 42 signature and 3,360 development daily pair comparisons were retained. Each fixture had 28 dispatching pair/day/case checks with zero donor-only unmet demand and zero donor-only reserve shortfall. In the signature comparison, A-only 160 was rejected with reserve shortfalls of 18 and 60 on December 6 and 7. B-only 160 qualified against no transfer but left 40 unresolved at the recipient on December 4 in the delayed case. Passing fixed-plan checks establishes neither solver optimality nor real-world authorization.

The full backend suite passed **230 tests in 25.64 seconds**, including 21 new CP 5.3 cases. Before and after testing, SHA-256 matched the CP 5.2 values for the development fixture and backend lockfile. No additional expenditure or dependency changes. CP 5.3 stops at owner review.

## CP 5.3 approved · CP 5.4 exploratory simulation awaiting review

The owner approved CP 5.3 on 230 passing tests, independent signature and development assessments, 18 matched objective locks and rejection of nearest-first donor reserve violations. CP 5.4 adds typed exploratory manifests, fixed-plan orchestration, dated risk rows, blocked-line diagnostics and optional original-byte bindings in verification.py. Each computed plan retained its required-case `passed_modeled_checks` decision. Both exploratory suites flagged review.

The following assumptions were fixed before inspection of the results. Each case starts at December 1, 2026. Surge adds 10 units per day to recipient S01. The transport challenge adds two days on F04 → F02 for the signature and F03 → F01 for development. The receipt challenge delays the 80-unit R01 four days to December 7. The signature has no scoped external receipt. The combined development case applies all three changes. Closure disables the same directed edge. The expiry case shortens its allocated batch's expiry to December 2. The stale case dates that donor count November 29 against a one-day margin.

| Exploratory challenge | Signature unmet units, baseline → fixed plan | Development unmet units, baseline → fixed plan |
| --- | --- | --- |
| Demand surge alone | 230 → 70 | Not requested separately |
| Receipt delay alone | No scoped receipt | 43 → 21 |
| Transport delay alone | 160 → 40 | 22 → 0 |
| Combined disruptions | 230 → 90 | 113 → 77 |
| Route closed | 160 → unavailable | 22 → unavailable |
| Insufficient arrival shelf life | 460 → unavailable | 22 → unavailable |
| Stale opening inventory | Both unavailable | Both unavailable |

Closure and expiry each blocked the 120-unit signature line from F04 and the 33-unit development line from F03. No candidate shipment outcomes were reported in these cases. In executable challenges, expiry was zero in both signature arms and 128 units in both development arms. With the shortened expiry, the no-transfer baseline alone accounted for 650 expired signature units and 176 expired development units. These are synthetic challenge outcomes, with no inferred disruption probabilities.

One full backend test run passed **249 tests in 27.70 seconds**, including 19 new CP 5.4 cases. Tests covered combined disruptions, blocked and stale inputs, dated donor displacement, order isolation, tampered claims and recomputed hashes, caps and timeout handling. The published development fixture and backend lockfile SHA-256 values matched the CP 5.2 baselines before and after testing. Changes are limited to verification.py, test_verification.py, VERIFICATION_SPEC.md and PROGRESS.md. No dependencies or expenditure were added. CP 5.4 stops at owner review.

## CP 5.4 approved · CP 5.5 reproducible verification evidence awaiting review

The owner approved CP 5.4 on 249 passing tests, exploratory simulations and semantic tamper detection. CP 5.5 adds the typed evidence builder, canonical JSON encoder and independent integrity check to verification.py. The local fixture driver reuses the established Phase 4 planner and CP 5.4 challenge definitions. Verification checks a separately retained allocation and rebuilds the packet from the frozen original. Tests include altered numerical results and exclusions with recomputed hashes, modified summary/review fields, changed allocations, reordered keyed inputs, volatile timings, rejection, abstention, blocked/null metrics and a late export.

| Local packet | Canonical content SHA-256 | Export bytes | Required decision | Combined exploratory unmet, baseline → plan |
| --- | --- | ---: | --- | --- |
| artifacts/verification/signature.json | `3a0f257774bed3e8073e7efeac6f6b85cdd2d29d207261b4c64b949beca29c00` | 111,741 | passed_modeled_checks | 230 → 90 |
| artifacts/verification/development.json | `21f371115d0a8a1b151e832e8cfa824bf370bbea32d948abcea0c52518932a32` | 5,541,221 | passed_modeled_checks | 113 → 77 |

Both generated packets passed independent recomputation. Both overall dispositions were review_required with simulated review pending. The signature and development plans respectively shipped 160 and 57 units, with zero required-case unmet demand and zero incremental donor unmet or reserve shortfall. Eight signature and ten development locks matched. The evidence records eight and 31 dated baseline donor deficiencies, respectively, separate from four and 32 producer-reported screen exclusions. Route closure and insufficient shelf life blocked the 120-unit signature line and 33-unit development line. Stale challenges returned no arm metrics. Reproduction commands and digest boundaries are in VERIFICATION_SPEC.md.

One full backend regression run passed **260 tests in 34.81 seconds**, including 11 new evidence cases. Before and after testing, SHA-256 matched the published fixture (`0925b6f5ce458945ff19d4950a3a94381bb182d05904d54dfb1d635c454e4a72`) and backend lockfile (`327fa445b73df1aff27f6e7155ecd3002eb3a9f5004399b3afb12dfd9eb1e2f6`). Changed source files are verification.py, scripts/verification_evidence.py, tests/test_verification.py, VERIFICATION_SPEC.md and PROGRESS.md. The two generated packets are local Git-ignored artifacts. No additional expenditure, dependencies or external services. CP 5.5 stops at owner review.

## CP 5.5 approved · CP 5.6 technical review blocked

The owner approved CP 5.5 on 260 reported passing tests and two verified packets. CP 5.6 found false passes in verification.py. Probes used the signature original and retained its 40/120 allocation.

- **High, exact objectives.** Replacing the returned exact unmet value with JSON number `1e-400` verified the unchanged packet. Numeric decoding lost the nonzero value.
- **High, screen and solver claims.** Empty candidate and recipient lists, or a top-level best bound of 99,999, verified the unchanged packet. Removing producer exclusions, supplying zero workers and a negative seed, or giving a FEASIBLE minimization stage a bound above its incumbent produced verified passing packets.
- **Medium, demonstration provenance.** A future forecast window, 999 observed days and negative unused stress loads passed together.
- **Low, reproducibility.** Equivalent policy multipliers `1.30` and `1.3000` produced different digests.

One regression run passed 260 tests in 32.07 s. Both archived packets reproduced byte-for-byte. Signature/development build times were 0.140/0.867 s and verification times 0.146/0.846 s. Process peak RSS reached 245.1 MiB. Rehashed omission of a blocked finding, changed review and altered retained allocation were rejected. Review remains simulated and pending. Fixture and lockfile hashes matched CP 5.5 before and after. Raw paths were Git-excluded and untracked. Only this log changed during review. The five intended files listed under CP 5.5 await correction authorization and re-review.

## CP 5.6 review corrections awaiting approval

All 21 new regression cases failed before correction. They now pass, including exact underflow and rounding, candidate/recipient coverage, candidate cost, exclusions, solver metadata, minimization and maximization bounds, UNKNOWN stage claims, authored forecast history and unused demand, and decimal canonicalization. The verifier now reconstructs the producer screen independently and checks reported bounds against stage observations and applicable witnesses. The full backend suite ran once after correction, with **281 passed in 42.46 seconds**.

| Regenerated packet | Canonical payload SHA-256 | Export bytes |
| --- | --- | ---: |
| Signature | `69928c5df9cb0ba032a527337a5350ccebbfe32a94a443e0d977f1d358f3c316` | 111,874 |
| Development | `7e14fb946059380ca8cb45f7fcd46231ad840debf809d0e5318b0fa9ea03fe5b` | 5,541,117 |

Both local packets passed independent byte-for-byte recomputation. Comparing each against a preserved CP 5.5 copy found differences only in canonical policy text, dependent digests, the checks performed and the added producer budget, best bound and completion flag. All required and exploratory ledgers, allocations, reasons, blocked lines, unavailable metrics, objectives, donor results, summaries and simulated review statuses matched. The signature retained 40/120 and development retained 33/24. Both old and corrected archived packets failed verification against a producer plan with its candidate list removed. Focused tests also rejected rebuilt passing claims with recomputed hashes.

Development fixture SHA-256 `0925b6f5ce458945ff19d4950a3a94381bb182d05904d54dfb1d635c454e4a72` and backend lockfile SHA-256 `327fa445b73df1aff27f6e7155ecd3002eb3a9f5004399b3afb12dfd9eb1e2f6` matched before and after. This correction changed backend/medequiflow/verification.py, backend/tests/test_verification.py, docs/VERIFICATION_SPEC.md and docs/PROGRESS.md, plus both ignored local evidence packets. The existing Phase 5 evidence driver remains in the intended commit set. Simulated review is pending. Replay establishes modeled outcomes and consistency of reported solver claims. Solver execution, plausible dual bounds and optimality remain independently unproven. The next gate is owner approval.

## CP 5.6 final targeted re-review · corrections provisionally approved

The owner provisionally approved the corrections based on 281 passing tests and 21 reproduced regressions. The targeted re-review ran 22 focused regressions, all passing in 10.54 seconds. Two independent signature probes still produced verified passing required decisions.

- High. After the zero-unmet lock, the submitted allocation witnesses service 10,000. An interrupted, unlocked service stage claiming OPTIMAL at 9,999 with a null bound passed rebuilt evidence verification. That optimum contradicts a known feasible witness under the same preceding lock. The unchanged archived packet correctly failed this comparison.
- Medium. A runtime_seconds JSON token of -1e-400 rounded to negative zero and bypassed nonnegative timing validation. Both the unchanged and rebuilt packets verified. Timing remains outside the semantic digest.

Twelve other mutations failed to obtain passing required evidence, including edits to exact expiry, eligibility, exclusions, required metadata, directional bounds and authored forecasts. Equivalent multiplier encodings reproduced identical bytes and a distinct high-precision multiplier changed the digest. Both fixtures' required and exploratory case records matched the preserved CP 5.5 copies and simulated review remained pending. Fixture and lockfile hashes matched the published baselines. Git excludes raw data and local packets, with no indexed entries for either. The intended five Phase 5 files remain unchanged. Only this log was edited during re-review. Awaiting owner decision on the two findings.

## CP 5.6 final two corrections · awaiting owner approval

Before correction, five of eight new focused cases failed and three controls passed. After correction, all eight passed in 5.31 s. One full backend regression run passed **289 tests in 47.22 s**.

Independent signature probes rejected an interrupted maximum of 9,999 service points against a feasible 10,000 and an interrupted minimum of 161 units against a feasible 160. Both rebuilt packets verified as rejected. Changing an earlier units lock to 159 excluded the retained witness from a later allocation comparison and produced abstention. The checks establish consistency with feasible witnesses only. Runtime, construction and stage durations now reject negative values before conversion. All three rejected -4.9e-923 against the archived packet and accepted positive 4.9e-923 and signed zero. Regression cases also exercised -1e-400 and nonfinite tokens.

The evidence driver regenerated and verified both packets. Each matched its pre-correction archive byte for byte, including every required and exploratory outcome and the pending simulated review. Fixture and lockfile SHA-256 remained at the published values. This correction changed backend/medequiflow/verification.py, backend/tests/test_verification.py, docs/VERIFICATION_SPEC.md and docs/PROGRESS.md. The existing backend/scripts/verification_evidence.py completes the intended five-file commit scope. Both generated packets remain ignored. CP 5.6 has no remaining known technical blockers. Stop for owner approval.

## CP 5.6 — Final technical approval

- All 289 regression tests passed.
- All six confirmed Phase 5 review defects resolved.
- Producer claims and evidence integrity independently checked.
- Authored forecast provenance and exact numerical validation corrected.
- Contradictory optimality claims rejected using feasible witnesses.
- Numerical underflow rejected before lossy conversion.
- Both evidence packets reproduced byte for byte.
- Required and exploratory modeled outcomes preserved.
- Published fixture and dependency lockfile unchanged.
- Raw research data and generated evidence excluded from Git.
- CP 5.1–5.5 approved.
- CP 5.6 technical verification approved.
- No remaining known technical blockers identified.
- Phase 5 closure pending pull request verification and merge.
- Solver optimality remains independently unproven.
- Simulated human review remains required.
- Real-world healthcare effectiveness remains unvalidated.
- Additional expenditure: INR 0 reported.
- Phase 6 implementation not started.

## Phase 5 closed · CP 6.1 API specification awaiting approval

The owner approved Phase 5. Local Git history confirms PR #4 merged at `002126b`. CP 5.6 recorded 289 passing regressions in 47.22 s. That suite was not rerun for this documentation checkpoint. Modeled assessments and pending simulated review retain their Phase 5 meaning.

[API_SPEC.md](API_SPEC.md) proposes the eleven /api contracts, five screen workflows, server-owned provenance and allocation binding, resource limits and CP 6.2–6.6 acceptance gates. AGENTS.md now records the active checkpoint. Fixture scope, reproducible continuation, runtime limits and checkpoint boundaries await owner approval. Documentation checks only, zero additional expenditure. Stop at CP 6.1 before dependency resolution or implementation.

## CP 6.1 approved · CP 6.2 validated reads awaiting owner review

Implemented the six synthetic GET endpoints, scoped catalogue revision `cp6.2-v1`, strict selectors, stable inventory pagination, typed errors and fixture integrity checks. The API and existing benchmark driver share signature opening preparation. The published fixture SHA-256 matched before and after testing: `0925b6f5ce458945ff19d4950a3a94381bb182d05904d54dfb1d635c454e4a72`. Signature and development retain distinct snapshot digests and demand provenance.

An isolated Python 3.12.16 uv trial, offline locked sync and package compatibility check passed. The runtime adds base FastAPI 0.165.0 and Uvicorn 0.55.0. Their seven new transitive pins are annotated-doc 0.0.7, anyio 4.16.0, click 8.5.1, h11 0.16.0, idna 3.20, opentelemetry-api 1.45.3 and Starlette 1.10.0. Package metadata permits Python 3.12 and declares MIT, BSD-3-Clause or Apache-2.0 licenses. All prior locked package versions were preserved. Tests use existing pytest and the standard library. The lockfile SHA-256 changed from `327fa445b73df1aff27f6e7155ecd3002eb3a9f5004399b3afb12dfd9eb1e2f6` to `2c0ee7d5b7164547bd7df0f894989fd66063c09a073011e64200f05606996e09`.

One full backend run passed **316 tests in 50.68 seconds**, including 27 API cases. Tests checked the published benchmark table, unavailable held-out status, signature donor breach, scoped data, immutable source bytes, invalid fixtures, streamed bodies and error schemas. A loopback Uvicorn process started, served all six GET routes including scoped reads for both profiles and the OpenAPI schema, and completed application shutdown.

Changed files in backend are pyproject.toml, uv.lock, medequiflow/api.py, medequiflow/api_service.py, medequiflow/synthetic.py, scripts/benchmark_optimization.py and tests/test_api.py. Documentation changes are API_SPEC.md and PROGRESS.md. Benchmark outcomes cover seven simulated days and two planning fixtures. Held-out outcomes and clinical effectiveness remain unassessed. CP 6.2 stops for owner review before CP 6.3.

## CP 6.1 and CP 6.2 approved · CP 6.3 awaiting owner review

The owner approved both checkpoints after specification review, 316 reported passing tests, targeted source-diff inspection and eight successful manual HTTP checks across the two profiles.

CP 6.3 adds POST /api/forecast and POST /api/optimize. Development F01/S01 first had modeled unmet demand on December 4 in base (19 units over the week) and December 3 under assumed stress (33). The F03/S01 envelope to F01 was 61 tablets. The signature profile returned 422 for historical forecasting. An insufficient-history test fixture returned the observation counts and reason, empty projections and a null envelope.

Both synthetic optimizer responses matched the domain allocations and objective records. The signature candidate sent 40 and 120 S01 tablets from F03 and F04 to F02. Development sent 33 S01 tablets to F01 and 24 S19 tablets to F12, both from F03. The one-worker solves completed eight and ten objective stages respectively. Both returned zero modeled unmet objective points and candidate_unvalidated. Independent verification remains mandatory.

The complete backend suite ran once with **342 passed in 57.48 seconds**, including 26 additional API cases. Checks covered separate-process decision regeneration, changed original and allocation identities, interrupted solver fallback, byte and concurrency limits, worker deadline cleanup, private snapshots and repeated signature preparation. API integration checks used ASGI transport and local worker processes. Deployment capacity and held-out outcomes remain unmeasured.

Changed for CP 6.3 in backend: medequiflow/api.py, api_service.py, planning_fixtures.py, optimization.py and synthetic.py, scripts/benchmark_optimization.py and verification_evidence.py, and tests/test_api.py. Documentation: API_SPEC.md and PROGRESS.md. Before and after verification the published fixture SHA-256 was `0925b6f5ce458945ff19d4950a3a94381bb182d05904d54dfb1d635c454e4a72` and the approved CP 6.2 lockfile SHA-256 was `2c0ee7d5b7164547bd7df0f894989fd66063c09a073011e64200f05606996e09`. No additional expenditure. CP 6.4 requires separate owner approval.

## CP 6.3 approved · CP 6.4 awaiting owner review

The owner approved CP 6.3 based on 342 reported passing tests, reproduced allocations, decision regeneration, resource limits and fixture isolation. CP 6.4 adds POST /api/validate and POST /api/simulate. The independent engine assesses the regenerated original and bound producer plan, then replays the fixed allocations for the selected registered challenges. Both responses retain pending simulated human review and explicitly deny dispatch authority.

| Modeled outcome | Signature | Development |
| --- | --- | --- |
| Required independent assessment | passed_modeled_checks | passed_modeled_checks |
| Weekly unmet units, baseline → candidate by required case | base 160 → 0, delayed 160 → 0 | base 22 → 0, stress 57 → 0 |
| Daily matched pair rows / donor-only rows | 42 / 28 | 3,360 / 28 |
| Combined disruption unmet units, baseline → candidate | 230 → 90 | 113 → 77 |
| Closure and expiry | 120-unit F04 line blocked, candidate metrics null | 33-unit F03 line blocked, candidate metrics null |
| Stale inventory | rejected, both arms null | rejected, both arms null |

Both required donor-only replays had zero daily unmet demand and reserve shortfall. A test-only 160-unit single-donor signature proposal was rejected with F03 reserve shortfalls of 18 and 60 on December 6 and 7. Both complete exploratory suites flagged review. Their serialized JSON bodies measured 48,443 bytes for signature and 3,291,634 bytes for development under the 4 MiB cap.

The full backend suite ran once with **366 passed in 69.73 seconds**, including 24 additional API cases. Tests covered full and selected suites, exact binding and substitution, incomplete regeneration, false producer claims, abstention, donor breaches, blocked and stale cases, deadline exhaustion, response limits and fixture isolation. API checks used local ASGI requests and fresh worker processes. Held-out outcomes and deployment capacity remain unmeasured.

Changed files for CP 6.4 are backend/medequiflow/api.py, api_service.py, verification.py, backend/tests/test_api.py, docs/API_SPEC.md and docs/PROGRESS.md. The published fixture and dependency lockfile SHA-256 values matched their CP 6.3 values before and after testing. No added dependencies or expenditure. CP 6.5 requires owner approval.

## CP 6.4 approved · CP 6.5 evidence API awaiting owner review

The owner approved CP 6.4 on 366 reported passing tests, reproduced independent assessments, combined-disruption outcomes and fail-closed continuation checks. POST /api/reports regenerates the selected decision and verifies the canonical packet against the frozen original, independently retained allocation and registered suite. Full and single-challenge requests support JSON or the exact numerical summary. Both full suites reproduced the published CP 5.6 content digests.

| Full suite | Canonical payload SHA-256 | JSON export bytes | Summary UTF-8 bytes |
| --- | --- | ---: | ---: |
| Signature | `69928c5df9cb0ba032a527337a5350ccebbfe32a94a443e0d977f1d358f3c316` | 111,874 | 1,433 |
| Development | `7e14fb946059380ca8cb45f7fcd46231ad840debf809d0e5318b0fa9ea03fe5b` | 5,541,117 | 1,453 |

Local spot measurements on Darwin arm64 used one fresh ASGI parent per row and one fresh worker per POST. Latency spans ASGI admission through body delivery, including process launch, regeneration, export and recomputation. Peak RSS uses the operating system's per-process high-water marks. The parent and worker measurements are separate and their peaks may occur at different times.

| Request | HTTP status | Response bytes | Latency (s) | Parent peak MiB | Worker peak MiB |
| --- | ---: | ---: | ---: | ---: | ---: |
| Signature JSON | 200 | 111,874 | 0.818 | 107.83 | 164.02 |
| Signature summary | 200 | 1,433 | 0.816 | 107.92 | 163.98 |
| Development JSON | 500 output_limit | 146 | 2.611 | 107.91 | 228.06 |
| Development summary | 200 | 1,453 | 2.695 | 107.92 | 228.53 |
| Development summary plus seven simultaneous development inventory reads | 200 for all eight | 1,453 for summary | 2.725 for summary | 362.17 | 228.11 |

The 4 MiB cap applies to the requested representation. Oversized JSON returns only a typed error. The bounded summary remains independently verified and available. These local observations do not establish deployment capacity. Evidence remains synthetic, unsigned and pending simulated human review.

One complete backend regression run passed **389 tests in 99.02 seconds**, including 23 additional API cases. Focused checks covered fresh-process reproduction, exact summary agreement, rehashed numerical tampering, changed review text, unsupported selectors, incomplete regeneration, oversized JSON, safe read errors, shared deadlines, concurrent admission, cancellation, disconnect and fixture isolation. Two fresh processes also independently verified both complete exports before the transport size check. Their whole-envelope SHA-256 values matched on both runs: signature `630da3a939591fdee4b30c1684df1f1424f799e5506da84705eded0b624d85de`, development `e2ccb7a7e24308d34abf6c599e670d1c994bedd53ed8af94c2202ef0dcb0b508`.

The published development fixture and backend lockfile SHA-256 values before and after verification matched the CP 6.3 values recorded above. CP 6.5 changed backend/medequiflow/api.py, api_service.py and verification.py, backend/tests/test_api.py, docs/API_SPEC.md and docs/PROGRESS.md. No added dependencies or expenditure. CP 6.6 awaits owner approval.

## CP 6.5 approved · CP 6.6 technical integration review

The owner approved CP 6.5 on 389 reported passes, canonical reproduction, oversized-export rejection and worker-cleanup checks. CP 6.6 reviewed all nine modified and five untracked files relative to the merged Phase 5 baseline at `002126b`. Only this log changed during review. Phase 6 closure awaits an owner decision.

- **High — response delivery and admission.** The worker cleanup path kills and reaps abandoned children before readmission. Delivery has a separate gap. In api.py, ReadAdmission releases the heavy slot when the response task finishes. Starlette sends the whole body in one message. Locked Uvicorn 0.55.0 h11 checks flow control before writing that message and returns without waiting for the final write to drain. A controlled buffered-transport check through the actual Uvicorn send method and admission middleware finished with 131,115 bytes retained, writing paused and the heavy slot free. The five-second write deadline therefore does not cover that retained output. This check establishes the transport behavior, not peak deployment memory.
- **Medium — generated client contracts.** OpenAPI permits explicit null for forecast destination and simulation/report challenge_id. POST admission requires a string when present and returns 422 for null. Clients can omit these selectors successfully.
- **Medium — selector errors.** A syntactically valid unknown profile returns 404 on optimize and 422 inside a validate plan reference. PlanRef validates its enum before catalogue lookup. The general unknown-ID rule specifies 404. A retired revision correctly returned 409.
- **Low — checkpoint documentation.** AGENTS.md still directs work to stop before CP 6.2, and the API specification introduction describes CP 6.5 as awaiting review.

One full backend run on Darwin arm64 with Python 3.12.16 passed **389 tests in 98.72 s**. One real loopback Uvicorn process served all eleven routes and OpenAPI, exercised the API calls for all five planned screens, and shut down cleanly. Both profiles completed optimize → validate → simulate → reports. Signature allocated 40/120 units and development 33/24. Both required assessments passed modeled checks with zero incremental donor unmet and reserve shortfall. Simulation preserved required results, flagged exploratory risk, retained blocked lines and null candidate metrics, and left both arms unavailable for stale inventory. Simulated human review remains pending.

The source comparison found the original objective ordering, constraints, replay logic, scenario values and benchmark comparators intact. The shared fixture adapters prepare the same openings, authored loads and operational forecasts on private data. The planner and verifier clamp existing processing budgets to the outer deadline. Regressions exercised exact regeneration, frozen originals, independent receipts, incomplete decisions, safe errors, duplicate keys/parameters, caps, contention, cancellation, disconnect and worker reaping. Published benchmark measurements were reused.

Both independently verified packets matched their Phase 5 archives byte for byte. The loopback signature JSON matched the published envelope hash and its 1,433-byte summary exactly. Full development JSON (5,541,117 bytes) returned only the 146-byte HTTP 500 output_limit error under the 4 MiB cap. Its full verified summary was 1,453 bytes. HTTP summary unmet totals and unavailable arms agreed with the simulation for every challenge on both profiles. Streamed oversized input returned 413 and a duplicate query key returned 400.

For Phases 8–9, carry forward the CP 6.5 RSS measurements as a deployment risk. Under eight concurrent requests the API process reached 362.17 MiB and the report worker 228.11 MiB. The largest isolated worker observation was 228.53 MiB. These separate per-process high-water marks do not establish a simultaneous peak. Deployment capacity, held-out outcomes and clinical effectiveness remain unmeasured.

Fixture SHA-256 `0925b6f5ce458945ff19d4950a3a94381bb182d05904d54dfb1d635c454e4a72` and lockfile SHA-256 `2c0ee7d5b7164547bd7df0f894989fd66063c09a073011e64200f05606996e09` matched the approved values before and after testing. The offline lock and installed-package compatibility checks passed. All previous pins survived and installed package versions matched the lock. Git excludes raw data and generated evidence, with no indexed paths in either directory. Inspection of the intended files and a credential-pattern scan found no credentials, raw records or generated outputs. No files were staged.

Intended Phase 6 commit files (14), relative to the repository root:

```text
AGENTS.md
backend/medequiflow/api.py
backend/medequiflow/api_service.py
backend/medequiflow/optimization.py
backend/medequiflow/planning_fixtures.py
backend/medequiflow/synthetic.py
backend/medequiflow/verification.py
backend/pyproject.toml
backend/scripts/benchmark_optimization.py
backend/scripts/verification_evidence.py
backend/tests/test_api.py
backend/uv.lock
docs/API_SPEC.md
docs/PROGRESS.md
```

Stop at CP 6.6 for owner approval of finding disposition before corrections or Phase 7.

## CP 6.6 review corrections · awaiting final owner approval

Eight new focused cases failed against the pre-correction implementation. In three real loopback Uvicorn h11 runs, a client withheld reads from a 1 MiB response. A second heavy request received HTTP 200 while the server's asyncio transport still held 917,548 to 950,316 bytes. The other cases reproduced nullable POST schemas, divergent unknown-profile errors and stale checkpoint text.

The documented single-process Uvicorn command selects the pinned h11 delivery adapter. It holds the HTTP cycle open during the final body write, uses zero asyncio write watermarks, waits for flow control and checks the transport buffer before completing the response. Write cancellation or timeout aborts the transport and waits for connection loss. Bare ASGI serving without this adapter refuses heavy work with typed 503. This guarantee ends at the server's user-space transport buffer. Kernel queues, network transit and client receipt are unverified. The separate five-second write and 20-second processing deadlines, worker termination/reaping and 4 MiB response ceiling remain in force.

The corrected loopback regressions observed backpressure and HTTP 503 on a second heavy request. Each exercised subsequent admission after one of three endings: resumed reads drained the buffer, a non-reading client exhausted the five-second deadline, or the peer disconnected. Each asserted zero remaining transport bytes and HTTP 200 on the next heavy request. Two additional controls cover the inventory selector schema and missing-adapter rejection. The eight original regressions passed after correction, and the expanded focused selection passed **30 tests in 13.57 s**. One complete backend run passed **399 tests in 104.34 s**.

Optional selectors now advertise a string when present. Omission retains the documented defaults and explicit null or malformed POST selectors return 422. Direct and nested unknown profiles return matching typed 404 errors. Obsolete revisions and mismatched decisions retain their distinct 409 codes. AGENTS.md and API_SPEC.md now identify CP 6.6 as awaiting final approval.

A separate loopback Uvicorn process exercised both profiles through the documented adapter and shut down cleanly. Signature retained the 40/120 split and development retained 33/24. Required assessments passed modeled checks and the exploratory results remained subject to simulated review. Both independently recomputed packets matched the archived Phase 5 bytes and the previously recorded whole-envelope SHA-256 values. Full development JSON returned only a 146-byte output_limit error and its complete 1,453-byte summary remained available. Fixture and lockfile SHA-256 matched the approved values recorded above before and after verification.

Correction files are AGENTS.md, backend/medequiflow/api.py, backend/medequiflow/api_service.py, backend/tests/test_api.py, backend/tests/test_api_delivery.py, docs/API_SPEC.md and docs/PROGRESS.md. The new loopback test file brings the intended Phase 6 set to 15 files. The per-process RSS observations remain a Phase 8–9 deployment risk. No remaining technical blocker identified for these findings. Phase 6 closure requires final owner approval.

## CP 6.6 final technical approval · Phase 6 Git merge pending

The owner approved the three corrections. Final closure checks found no remaining material issue. Acceptance reuses the completed 399-test run, 30 focused passes, real loopback verification and byte-identical canonical evidence.

The documented startup command resolved the application and DeliveryProtocol from the locked environment. Frontend integration and deployment must use that command. OpenAPI contains six GET and five POST operations. All five POST paths share the pre-admission guard and return typed 503 delivery_unavailable without the adapter. Delivery ends at server-side asyncio buffer drainage or connection cleanup. Kernel delivery and client receipt remain unverified.

The development fixture SHA-256 matched `0925b6f5ce458945ff19d4950a3a94381bb182d05904d54dfb1d635c454e4a72` and the backend lockfile matched `2c0ee7d5b7164547bd7df0f894989fd66063c09a073011e64200f05606996e09`. The intended scope is the 14 files enumerated in the integration review plus backend/tests/test_api_delivery.py. Nine tracked modifications and six new files are unstaged on feat/backend-api at 002126b. Tracked and untracked whitespace checks passed. Ignore-rule and index checks covered raw data, secret files, environments and generated artifacts. A credential-pattern scan of the intended files found no matches.

Full development JSON exceeds the 4 MiB response cap. Its verified summary remains available. The separate process RSS high-water marks remain a Phase 8–9 deployment risk. Evidence remains synthetic and review simulated. Phase 6 is technically approved. Git merge and subsequent work await owner confirmation.
