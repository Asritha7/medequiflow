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

## Phase 6 closed · CP 7.1 specification submitted for approval

Local Git history verifies that PR #5 merged the Phase 6 backend tip 012b035 into main at 17c7af2 (first parent 002126b). Local main and origin/main both resolve to the merge. This supersedes the pending-merge status above and in the historical Phase 6 API specification. CP 6.6 recorded 399 passing backend tests in 104.34 s. CP 7.1 relies on that prior run.

CP 7.1 deliverables are docs/FRONTEND_SPEC.md, this progress entry and the checkpoint update in AGENTS.md. The specification maps all five screens to the six read and five computation/export routes, defines transport and decision identity boundaries, and proposes CP 7.2–7.10 acceptance gates. Review used the merged route and response contracts and local Git metadata. No frontend was scaffolded or tested. Dependency compatibility, browser accessibility and end-to-end behavior remain implementation checks. Full development JSON remains over the 4 MiB cap. Available verified summaries retain their explicit scope.

**Gate:** CP 7.1 awaits owner approval. CP 7.2 tooling and shell implementation requires authorization.

### CP 7.1 visual theme refinement · awaiting approval

FRONTEND_SPEC.md now requires complete Light, Dim and Dark palettes and a System preference. One semantic token system serves all five screens. The header selector stores only the appearance preference locally and resolves it before first paint. The existing checkpoints now include keyboard, persistence, contrast, chart readability and local visual regression checks. These are acceptance requirements for future implementation. CP 7.1 remains at the owner approval gate.

## CP 7.1 approved · CP 7.2 submitted for review

The owner approved the frontend specification, including Light, Dim, Dark and System. CP 7.2 adds the responsive hash-navigation shell, five labeled unfinished routes, synthetic-data and pending-review notices, shared native UI primitives, semantic Tailwind/shadcn-compatible tokens and a synchronous appearance initializer. Only the appearance preference is persisted. Local connectivity uses the Vite /api proxy. Profile selection, typed requests, decision orchestration and screen data remain behind their respective gates.

**Files.** frontend/package.json, package-lock.json, index.html, tsconfig.json, eslint.config.js, vite.config.ts, public/appearance.js, src/main.tsx, src/App.tsx, src/components.tsx, src/styles.css and src/shell.test.tsx. AGENTS.md records the current gate.

**Tooling.** Node 22.20.0 and npm 11.13.0 were checked before selection. React and React DOM 19.3.1 are the direct runtime dependencies. Development pins cover Vite 7.3.8, TypeScript 5.9.3, React/DOM/Node declarations, Tailwind and its Vite integration 4.3.5, ESLint 10.16.0 and its JS/TS configuration, and Vitest 3.2.7. Native HTML controls supply the current interactions without a primitives package. ESLint 10 replaces an unsupported 9.x trial. An engine-strict offline clean install from the generated lock succeeded. Declared dependency licenses in the final lock include MIT, Apache-2.0, BlueOak-1.0.0, 0BSD, BSD-2-Clause, BSD-3-Clause, ISC and MPL-2.0. Charting and browser test packages are deferred.

**Verification.** All 10 Vitest cases passed, including saved and System appearance, inaccessible storage, route resolution, component semantics and foreground/background contrast in each palette. ESLint, strict TypeScript and the production build passed. Installed headless Chrome exercised the five routes under all three themes, live System changes, persistence across reload, skip-link focus and keyboard mobile disclosure/navigation at 320 px. The reduced-motion check found no running animation and the narrow layout had no horizontal overflow. With the React entry deliberately paused during reload, the saved Dim canvas rendered at RGB(40,55,70). GET /api/health through Vite returned HTTP 200 with the expected synthetic v1 envelope. Port 8000 was already occupied by the repository's backend with the documented DeliveryProtocol command. The smoke check reused that process.

**Local startup.** In backend/ run `uv run --locked uvicorn medequiflow.api:app --host 127.0.0.1 --loop asyncio --http medequiflow.api:DeliveryProtocol`. In frontend/ run `npm ci` followed by `npm run dev` and open http://127.0.0.1:5173/. Tests used the local backend and system fonts with zero additional spending. Git comparison found no backend or published-fixture changes and the backend lock and fixture SHA-256 values matched the Phase 6 records before and after verification. The backend regression suite was not rerun. Browser coverage is limited to Chrome and shell states. Full workflow, cross-screen visual regression and assistive-technology evaluation remain future checks.

**Gate.** Await owner review of CP 7.2. CP 7.3 requires separate authorization.

## CP 7.2 approved · CP 7.3 submitted for review

The owner approved CP 7.2 after the 10-test run, tooling and browser checks, and visual inspection of Light, Dim and Dark. CP 7.3 adds strict wire readers and inferred TypeScript contracts for all six GET and five POST endpoints. The shell owns one in-memory workspace and client. The header discovers backend health and selectable synthetic profile revisions independently. Selection binds profile, revision, origin and demand source from the catalogue, then snapshot hash and seed from contextual responses. Only the appearance preference persists.

The client builds allowlisted requests, limits reads to three concurrent requests and admits one computational POST through full delivery. It enforces read/POST timeouts of 10/35 seconds, preserves typed server errors and Retry-After, and bounds delivered bytes to 4 MiB. Profile changes and navigation abort outstanding scoped requests. Re-solving clears dependent decisions. Continuations require the exact current completed reference. JSON exports retain their original bytes and check the content digest against original payload text. Human review remains pending and simulated.

**Checks.** All 28 frontend tests passed (10 shell, 14 client, four shared-state). ESLint, strict TypeScript and the Vite production build passed. The first Chrome integration check found a native fetch receiver error that the injected Node transport did not reproduce. The global receiver binding was corrected and covered by a regression. The final Chrome run verified live health, both profile/revision options, selection retention during navigation and four appearance preferences at 320 px.

Through the existing loopback Vite proxy, the client exercised all eleven endpoints across both synthetic profiles at discovered revision cp6.2-v1, including the development-only forecast and route envelope. Both completed candidates independently passed the required modeled checks and returned six full-suite exploratory cases. Complete signature JSON was 111,874 bytes. Signature and development summaries were 1,433 and 1,453 bytes respectively. Full development JSON returned typed output_limit. No computational request was automatically retried. These checks used the transport-aware backend startup documented in API_SPEC.md. The backend diff was empty and the published fixture and backend lock SHA-256 values matched Phase 6. Backend regressions were not rerun.

**Files.** frontend/src/api/{readers,types,client,client.test}.ts, frontend/src/state/{context,decision,decision.test}.ts, frontend/src/ConnectionControls.tsx, frontend/src/App.tsx, frontend/src/components.tsx, frontend/src/styles.css, AGENTS.md and this log. No dependency additions. Product screens remain labeled placeholders. CP 7.3 awaits owner review before CP 7.4.

## CP 7.3 approved · CP 7.4 Command Centre submitted for review

The owner approved CP 7.3 based on the 28-test run, frontend tooling checks and real connectivity across the eleven endpoints and both profiles. CP 7.4 delivers the Command Centre using the existing shell, semantic themes, workspace and typed facilities, medicines and inventory reads. Counts come from complete scoped catalogues and distinct batch identities in the dated inventory. The provenance disclosure includes the profile/revision, reference date, snapshot digest, assumptions, demand source and required cases. Each batch exposes its dated physical quantity, exact SKU, unit, expiry, status and eligibility limitations. Catalogue entries filter the ledger. A batch drill-down carries its facility and exact SKU into the unfinished Radar route. Switching profiles clears that pair.

Facility and SKU filtering and ledger pages use the server's inventory query. The API has no batch-status selector. A bounded scan follows next_offset across the immutable profile (up to 480 opening records) to compute the complete status index. The ledger requests 12-row server pages at offsets in facility/SKU order and skips pages with no matching status. Sparse status pages can contain fewer than 12 displayed rows. The UI does not calculate transferable stock.

**Actual verification.** All 33 frontend tests passed, including five new focused tests. ESLint, strict TypeScript and Vite production build passed. Headless Chrome through the existing Vite proxy checked both profiles at 1440 px and 320 px in Light, Dim and Dark. All 12 combinations fit the viewport with reduced motion enabled. Independently reading the API confirmed signature counts of 3 facilities, 1 SKU and 6 distinct batches, and development counts of 12, 20 and 480. Browser checks covered pagination, scoped facility/SKU rows, status filtering, catalogue focus, Radar handoff and an explicit retry after a browser-injected inventory transport failure. Successful reads came from the local backend.

**Changed files.** frontend/src/screens/CommandCentre.tsx, inventory.ts, command-centre.css and CommandCentre.test.tsx, plus frontend/src/App.tsx, frontend/src/ConnectionControls.tsx, frontend/src/state/decision.ts, AGENTS.md and this log. No dependencies added. Frontend and backend lockfile and published fixture SHA-256 values matched their pre-check values. The backend tree had no diff against HEAD. Backend regressions were not rerun. Browser verification used Chrome only. CP 7.4 awaits owner review before CP 7.5.

## CP 7.4 approved · CP 7.5 Shortage Radar submitted for review

The owner approved CP 7.4 after the 33-test run, tooling checks, twelve Chrome combinations and visual inspection. Shortage Radar now uses the development facility/SKU catalogues and explicit forecast POSTs. It accepts valid Command Centre handoffs, clears superseded results and carries the selected pair into the unfinished Planner. The authored Signature profile explains its demand source and provides a Planner link. It issues no forecast POST.

Radar displays historical coverage, exact rolling mean, dated window, model and snapshot provenance, matched base/stress outcomes, a dated closing-usable inventory chart with the reserve threshold, and two seven-row tables including physical closing, demand, unmet and reserve shortfall. The 30% stress uplift is an uncalibrated assumption. A separate observed-zero count and individual historical dates/quantities are unavailable in the API. Abstention preserves its recorded reason. Optional destination selection exposes the API's conditioned maximum, limiting case/date, numerical reason, eligible batches and modeled withdrawals. Route maxima share stock and cannot be summed.

**Compatibility.** Recharts 3.11.3 (MIT) declares Node >=18 and React/React DOM 19 peer support. Node 22.20.0, npm 11.13.0 and the locked React/DOM 19.3.1 meet those requirements. An engine-strict, strict-peer install succeeded and npm ls confirmed deduplicated React/DOM and react-is 19.3.1. Recharts is the sole new direct dependency. The Radar bundle loads on navigation. All charts disable animation and share the shell's theme tokens.

**Verification.** All 43 frontend tests passed, including 10 new Radar cases. ESLint, strict TypeScript and the production build passed. Chrome exercised both profiles through Vite at 1440 and 320 px in Light, Dim and Dark with reduced motion enabled. The 14 displayed daily rows matched the actual forecast response. Navigation from Command Centre retained F02/S01, the Planner handoff retained F03/S01, changing SKU cleared the prior projection, and only development triggered forecasts. F03/S01 had 28 usable observations, base demand of 8 tablets/day and stress demand of 10 tablets/day. Both seven-day no-transfer projections had zero unmet units. The conditional F03 → F01 maximum was 61 tablets. The API's 62-unit trial recorded a one-unit reserve shortfall and zero unmet. These are synthetic modeled outcomes. Browser coverage was Chrome only. Backend source and the published fixture had no diff against HEAD. The backend lockfile and fixture SHA-256 matched the recorded Phase 6 values before and after verification. Backend tests were not rerun.

**Changed files.** frontend/package.json and package-lock.json, src/App.tsx, src/screens/{ShortageRadar.tsx,ShortageRadar.test.tsx,projection.ts,radar.css,CommandCentre.tsx}, src/state/{useRead.ts,decision.ts} under frontend, plus AGENTS.md and this log. CP 7.5 awaits owner review before CP 7.6.

## CP 7.5 approved · CP 7.6 Continuity Planner submitted for review

The owner approved Shortage Radar following 43 reported passing frontend tests, fourteen API-matched projection rows, lint, strict TypeScript, production build, browser checks and owner inspection of Light, Dim and Dark.

The planner computes a candidate on explicit request, draws its batch movements and exposes the producer's stage locks, bounds, timings and unresolved claims. A second action posts the original reference for independent verification. Required-case and exact-SKU selectors drive matched service, expiry, donor reserve and daily comparisons. The development stock panel pairs opening lots with a separately requested conditional envelope. The Laboratory link carries an eligible assessed reference in shell memory. Laboratory implementation and exploratory simulation remain behind CP 7.7.

**Computed through the local Vite proxy at revision cp6.2-v1.** Signature dispatched a modeled 40 S01 tablets from F03 and 120 from F04 to F02. In both base and delayed cases, S01 unmet demand fell from 160 tablets to zero. Development proposed 33 S01 tablets from F03 to F01 and 24 S19 tablets from F03 to F12. S01/S19 unmet demand fell from 19/3 tablets in base and 33/24 in stress to zero for each SKU. Both independent verdicts were passed_modeled_checks. Peak incremental donor reserve shortfall was zero for each shipped SKU in each required case. The development F03/S01 to F01 conditional envelope returned 61 tablets with zero prior commitments.

**Verification.** All 52 frontend tests passed, including nine new cases. ESLint, strict TypeScript and the Vite production build passed. Chrome exercised both profiles at 1440 and 320 CSS pixels in Light, Dim and Dark with reduced motion. Checks matched displayed shipment batches, quantities, case arrivals, unmet totals, incremental donor shortfall and selected donor/recipient daily rows to real responses. Keyboard activation, focus on a browser-injected transport failure, explicit retry, profile isolation and exact-reference Laboratory handoff passed. No simulate request occurred. Backend source had no diff against HEAD. SHA-256 values for the backend lockfile and published development fixture matched the Phase 6 record. Browser coverage was Chrome only. Backend regressions and dedicated screen-reader testing were not run.

**Changed files.** AGENTS.md, docs/PROGRESS.md, frontend/src/App.tsx, frontend/src/state/{decision.ts,decision.test.ts} and frontend/src/screens/{ContinuityPlanner.tsx,PlannerEvidence.tsx,ContinuityPlanner.test.tsx,planner.css}. No dependencies added. Outcomes are synthetic, with simulated review pending and no dispatch authority. CP 7.6 awaits owner review before CP 7.7 or Git changes.

## CP 7.6 approved · CP 7.7 Scenario Laboratory submitted for review

The owner approved CP 7.6 following 52 reported passing frontend tests, lint, strict TypeScript, production build, reproduced allocations, independent modeled verification and owner inspection in Light, Dim and Dark.

Scenario Laboratory carries the exact completed Planner reference, batch lines and independent required verdict. Explicit simulation selects one registered challenge or omits challenge_id for the full suite. Scope changes discard superseded evidence. The UI shows network totals, exact-SKU breakdowns, matched dated facility rows, donor shortfalls, blocked batches and recorded findings. The combined challenge is initially selected where registered. Opening the Laboratory sends no computational request. Assumptions are uncalibrated, human review is pending and simulated, and the workflow has no real dispatch authority.

**Computed results.** Through the local Vite proxy at revision cp6.2-v1, Signature combined unmet demand fell from 230 to 90 S01 tablets. Development combined unmet demand fell from 113 to 77 tablets across the scoped SKUs. S01 contributed 89 to 56, S03 contributed 21 to 21 and S19 contributed 3 to zero. Both combined challenges returned risk alongside passed required modeled checks. The six-case suites retained baseline unmet demand on route closure (160 tablets for Signature and 22 across Development) with unavailable candidate arms. Stale inventory yielded rejection with two unavailable arms.

**Checks.** All 65 frontend tests passed, including 13 new Laboratory and decision-state cases. ESLint, strict TypeScript and the Vite production build passed. Focused local Chrome verification covered both profiles at 1440 and 320 CSS pixels in Light, Dim and Dark with reduced motion. Checks compared exact POST references, suite omission, SKU totals and dated donor table cells against actual responses. The browser exercised keyboard submission, explicit recovery after an injected transport failure, profile isolation and closure/stale inspection without an additional optimize call from the Laboratory. Backend source and published fixture had no diff against HEAD. The backend lockfile and fixture SHA-256 values matched the Phase 6 record. Browser coverage was Chrome only. Dedicated screen-reader testing and backend regressions were not run.

**Changed files.** frontend/src/App.tsx, frontend/src/screens/{ScenarioLaboratory.tsx,ScenarioLaboratory.test.tsx,planner.css}, frontend/src/state/{decision.ts,decision.test.ts}, AGENTS.md and docs/PROGRESS.md. No dependency additions. Stop at CP 7.7 for owner review.

## CP 7.7 approved · CP 7.8 Impact & Evidence submitted for review

The owner approved Scenario Laboratory following 65 reported passing frontend tests, ESLint, strict TypeScript, production build, automated browser checks and visual confirmation of both profiles, the full suite, blocked shipments, stale inventory rejection and Light/Dark appearance. Manual Dim acceptance remains at CP 7.9.

Impact & Evidence presents the fixed decision's matched required outcomes by case and SKU, exact signed differences, donor reserve effects, service, expiry, cost and shipment counts. A separate preliminary comparison displays the published benchmark source, strategy, case, granularity and donor caveats. Exploratory findings retain their original scope. Exports use the exact Planner reference and selected registered scope. Download links use original delivered bytes and are revoked on invalidation. Packet disclosures distinguish the reference, embedded packet decision digest and canonical payload SHA-256. Review remains pending and simulated.

**Live verification.** At revision cp6.2-v1 Chrome compared all 20 displayed benchmark rows to GET /api/benchmarks across the two profiles. In Signature's delayed benchmark the five strategies in order (no transfer, nearest-first, largest-surplus-first, primary-only and full) left 160, 0, 40, 0 and 0 S01 tablets unmet. Nearest-first carried the published F03 reserve-breach caveat. Development stress left 57, 0, 0, 0 and 0 tablets unmet across the scoped SKUs. Its benchmark provides aggregate unmet only. Selected independent required totals matched the validate responses in both cases of each profile.

The 111,874-byte full Signature JSON downloaded from Chrome matched the delivered bytes by SHA-256 (whole file 630da3a939591fdee4b30c1684df1f1424f799e5506da84705eded0b624d85de). Independent hashing of its canonical payload matched the displayed content_digest 69928c5df9cb0ba032a527337a5350ccebbfe32a94a443e0d977f1d358f3c316. Full-suite text downloads matched delivered bytes at 1,433 bytes for Signature and 1,453 bytes for Development. The real HTTP 500 output_limit for full Development JSON retained the verified summary and produced no JSON download. Closed-route summaries matched at 786 and 794 bytes respectively.

**Checks.** All 73 frontend tests passed. ESLint, strict TypeScript and production build passed. Chrome exercised Light, Dim and Dark at 1440 and 320 CSS pixels for both profiles, with reduced motion enabled. Checks included exact request bodies, Laboratory scope handoff, keyboard export, retained summary, revoked old URLs, profile switching, explicit retry after injected transport failure and invalidation after an injected stale-reference conflict. Backend source had no diff against HEAD. The published development fixture and backend lockfile hashes matched their Phase 6 records. No dependencies added. Coverage was Chrome only. Backend regressions and dedicated screen-reader checks were not run. Held-out evaluation and real-world effectiveness remain unassessed.

**Changed files.** AGENTS.md, docs/PROGRESS.md, frontend/src/App.tsx, frontend/src/api/packet.ts, frontend/src/screens/{ImpactEvidence.tsx,ImpactEvidence.test.tsx,impact.css,ScenarioLaboratory.tsx} and frontend/src/state/{decision.ts,decision.test.ts}. Stop at CP 7.8 for owner review.

## CP 7.8 approved · CP 7.9 integrated acceptance submitted for owner review

The owner approved Impact & Evidence after 73 reported frontend passes, lint, strict TypeScript, build and browser checks, visual inspection, independently checked Signature exports and three byte-identical 1,453-byte Development summaries with the oversized JSON rejection.

**Integrated journeys.** Both profiles traversed Command Centre → Shortage Radar → Continuity Planner → Scenario Laboratory → Impact & Evidence against the real local backend through Vite. At cp6.2-v1 the Signature journey used authored loads, the delayed required case, both donors, a closed-route replay and the full exploratory suite. Development carried F03/S01 from a physical lot into the fourteen dated forecast rows, requested the F01 envelope, then inspected the required stress case and registered receipt disruption. Each journey issued one optimize POST and checked the exact returned reference in validate, simulate and reports bodies. The decision digests reproduced the previous gates: Signature f3f6f960b4681e8485fa96f605e231e009740d994a5f0f97dc480179152f5823 and Development 027a6da05d7e70841ade0fb5607db0dfa5f5dab4c49dc26a66e65b2de8912f8a. Scope-specific results, blocked shipments, benchmark limitations and pending simulated human review remained distinct.

Downloads matched their same-scope response bytes. Full Signature JSON reproduced payload SHA-256 69928c5df9cb0ba032a527337a5350ccebbfe32a94a443e0d977f1d358f3c316 and its text summary was 1,433 bytes. Full Development JSON returned HTTP 500 output_limit while its 1,453-byte verified summary remained available. The CP 7.8 benchmark and repeated-export evidence was reused.

**Three confirmed corrections.** A fast profile switch during initial catalogue reads could show a false busy error because aborted reads occupied admission slots until their promises settled. Cancelled reads now release their own slots synchronously and late headers cannot apply stale retry delays. A focused client regression checks admission and cancellation independently of transport timing. A failed keyboard forecast left focus outside the error summary. Radar now focuses the error before manual retry. An unfocused skip link appeared over content in full-page captures. It now stays clipped until focus, preserving its keyboard action.

**Browser acceptance.** All five Playwright tests passed in 41.7 s with baseline updates disabled. Thirty full-page comparisons covered all five screens in Light, Dim and Dark at 1440×900 and 320×900, macOS system fonts, device scale 1 and reduced motion. Screenshots used Signature's fixed decision and Development's dated Radar. System followed light/dark changes while verification or forecast work was pending. Additional checks covered keyboard skip/menu, error focus and retry, accessible table names/headers, keyboard scrolling, status symbols, zero running animation, profile replacement during a held real response, cancellation, history, direct reloads and saved appearance. Native Chrome zoom doubled measured scale and halved the CSS viewport. All five deep links fit at 200%. Minimum sampled rendered contrast across the screenshot matrix was 5.39:1 for text and 4.16:1 for essential graphics, controls and focus. Shell unit tests also cover status palettes. Screenshot sheets and chart crops were inspected; manual owner Dim acceptance remains outstanding.

The refusal and delayed-delivery cases were controlled in-browser; successful results came from the real backend. An additional production-build Vite preview used an isolated loopback upstream disconnect: health and catalogue returned HTTP 500, then explicit retries recovered six real Signature inventory rows. The shared backend continued running.

**Tooling and integrity.** 74 Vitest tests passed. ESLint, strict TypeScript (including the acceptance suite), Vite production build, npm dependency-tree validation and a clean, engine-strict, strict-peer locked install passed. Node 22.20.0 / npm 11.13.0; Playwright 1.62.1 (Apache-2.0, Node ≥20) is the sole added direct dependency, dev-only for the specified browser runner and screenshot comparisons. Chrome 158.0.8127.89 was already installed. Backend source had no diff against HEAD. The backend lockfile and published fixture SHA-256 values matched Phase 6. No backend regression suite or held-out evaluation ran.

**Files and reproduction.** Frontend package manifest, lockfile, ESLint/TypeScript settings, playwright.config.ts, e2e/{workflows.spec.ts,appearance.ts,visual/darwin/*.png}, src/api/{client.ts,client.test.ts}, src/screens/ShortageRadar.tsx and src/styles.css; AGENTS.md and this log. With the documented backend and Vite running, execute `npm run test:e2e -- --update-snapshots=none` in frontend/. Visual references are local to the recorded Chrome version, platform and system fonts. [Dim desktop Planner](../frontend/e2e/visual/darwin/continuity-planner-1440-dim.png) and [Dim mobile Planner](../frontend/e2e/visual/darwin/continuity-planner-320-dim.png) are available for owner inspection. Cross-browser, physical mobile-device and dedicated assistive-technology acceptance remain unverified. Stop at CP 7.9 owner review before CP 7.10.

## CP 7.10 · Final Phase 7 technical review for owner approval

The owner approved CP 7.9 and completed manual visual verification across Light, **Dim** and Dark. This supersedes the outstanding Dim item above. The review covers the two tracked modifications and 73 untracked files against merged Phase 6 at `17c7af2`. Final owner technical approval, Git authorization and Phase 8 are separate gates.

### Contract review

| Screen | Verified boundary |
| --- | --- |
| Command Centre and shared shell | GET health and scenarios establish reachability and registered revisions. GET facilities, medicines and paged inventory bind the dated physical stock to the selected profile. |
| Shortage Radar | POST forecast carries the selected Development facility/SKU and optional destination. Signature uses authored demand. Missing evidence, reserve shortfall and projected unmet demand have distinct presentations. |
| Continuity Planner | POST optimize uses the profile/revision. POST validate uses the complete returned plan_ref. Batch lines, producer stages and independent required-case results retain their separate provenance. |
| Scenario Laboratory | POST simulate uses that same reference and one registered challenge or omits the challenge selector for the suite. A blocked arm or absent daily comparison is displayed as unavailable. |
| Impact & Evidence | GET benchmarks returns the published preliminary comparison. Matched assessed outcomes and exploratory findings occupy separate sections. POST reports carries the same reference, scope and requested format. |

The local backend OpenAPI lists these six GETs and five POSTs. Review covered the runtime wire readers, snapshot binding, profile invalidation, suppression of superseded requests, a single heavy request through body delivery, three concurrent reads, deadlines, typed conflicts, explicit retry and download disposal. Local browser journeys exercise both published synthetic profiles. Single-challenge export evidence remains recorded at CP 7.8.

### Findings

- **Low, corrected — benchmark chart readability.** Four chart labels abbreviated the strategy names. The category axis now uses the same five names as the published table with a wider, wrapping label area. The change is confined to the chart presentation and six affected Impact & Evidence visual references.
- **Low, corrected — checkpoint history.** The Phase 7 edit to AGENTS.md had dropped the Phase 6 approval entries required by the existing regression. Restored the history and recorded the current owner gate.
- **Low, corrected — Shortage Radar forecast recovery.** A focused browser regression reproduced the duplicate forecast POST after a 404. Recovery now refreshes the relevant catalogue and provides transport startup guidance, as verified below.

### Installation, build and regressions

- Node 22.20.0, npm 11.13.0. A clean offline `npm ci --engine-strict --strict-peer-deps --no-audit --no-fund` installed 211 packages from the local project cache. The default cache lacked a tarball. Both clean and working dependency trees passed `npm ls --all` and matched apart from their install roots. The chart change added no dependencies.
- Vitest 3.2.7 passed 74/74 tests in eight files (0.977 s). ESLint passed. The production build ran strict `tsc --noEmit` once and Vite 7.3.8 built 665 modules in 0.971 s.
- Python 3.12.16, uv 0.13.10. One full pytest invocation from the repository root yielded 353 passes, 9 failures and 37 setup errors in 59.34 s. API subprocesses launch via `python -m medequiflow.api_service` and need the documented backend working directory. From backend/, a failed-only retry passed 45/46 in 44.49 s. The remaining failure was the checkpoint-history regression above. Its isolated recheck passed in 0.43 s after restoring the text. All 399 distinct tests therefore have passing results across these invocations. There was no second full-suite run.

### Browser and integrity results

Playwright 1.62.1 ran all five tests once in Chrome 158.0.8127.89 on macOS. All passed in 42.3 s with snapshot updates disabled. All 30 screenshot comparisons passed at 1440 and 320 CSS px across Light, Dim and Dark. The full chart names matched the table, fit within the plot and occupied separate rows at both widths in all three palettes. The six reference edits preserve every pixel outside the benchmark plot. Checks exercised keyboard navigation, focus and recovery, table scrolling, reduced motion, live System theme changes during pending requests, profile replacement, back/forward, deep links and native 200% zoom. Minimum sampled contrast was 5.39:1 for text and 4.16:1 for essential graphics, controls and focus.

Both profiles used revision cp6.2-v1. Each browser journey called optimize once and compared the complete reference in subsequent validate, simulate and report request bodies. Signature reproduced decision digest `f3f6f960b4681e8485fa96f605e231e009740d994a5f0f97dc480179152f5823`, the 1,433-byte summary and canonical payload SHA-256 `69928c5df9cb0ba032a527337a5350ccebbfe32a94a443e0d977f1d358f3c316`. Development reproduced decision digest `027a6da05d7e70841ade0fb5607db0dfa5f5dab4c49dc26a66e65b2de8912f8a`. Its full JSON returned HTTP 500 output_limit while its 1,453-byte full-suite summary remained downloadable. Downloaded bytes matched their delivered response bodies.

Backend source, tests, published fixture and backend lockfile match Phase 6. Before and after verification the published Development fixture SHA-256 was `0925b6f5ce458945ff19d4950a3a94381bb182d05904d54dfb1d635c454e4a72` and backend/uv.lock was `2c0ee7d5b7164547bd7df0f894989fd66063c09a073011e64200f05606996e09`. Ignore rules cover local environments, raw data, build, dependency and test outputs. The index contains no ignored files. Review of all 45 intended text files found no credential-pattern matches. The 30 intentional PNGs are acceptance references. No raw dataset was accessed, no held-out fixture was generated and no separate benchmark was run.

Browser evidence is limited to local Chrome, macOS fonts and emulated narrow viewports. Physical mobile devices, other browsers, dedicated assistive technology, held-out performance and real-world effectiveness remain unverified. Data and outcomes are synthetic. Human review remains pending and simulated, with zero additional expenditure and no real dispatch authority. Stop at final CP 7.10 owner review. Nothing was staged, committed or pushed.

### CP 7.10 recovery correction and final gate

Radar reloads Development facilities and medicines on an identifier 404. It preserves valid selections, replaces a missing facility or SKU with an available option and clears an absent or same-facility destination. An empty catalogue offers no forecast action. A profile 404 rediscovers the registered profiles through the existing workspace. Both recovery paths require a new explicit forecast action. A typed delivery_unavailable error now displays the exact transport-aware command to run from backend/ and retains manual retry.

The new Chrome regression initially failed against the original code when Retry issued another POST /api/forecast. After the correction it confirmed a retired destination was removed, F03/S01 remained selected and no forecast was submitted during catalogue refresh. It also checked the startup command, a successful real forecast on explicit retry and profile rediscovery. Previous metrics disappeared throughout the injected failures. The test passed in 2.5 s after correcting the test interception to calculate the shortened catalogue body’s own content length. The existing targeted Chrome regression for late delivery, cancellation, System appearance, error focus and offline retry also passed (3.5 s).

The full frontend suite passed 74/74 in 1.02 s. ESLint passed. The production build ran strict TypeScript once and Vite built 665 modules in 0.975 s. The application code was final for these runs. Prior verification of 399 backend cases and 30 visual comparisons applies to this recovery-only correction. Backend source, the published fixture and both lockfiles were preserved. All tests used local synthetic data with zero additional expenditure and pending simulated human review. CP 7.10 has no remaining known technical blockers. Phase 7 Git merge awaits owner approval.

### Final owner approval · CP 7.10 and Phase 7

The owner granted final technical approval based on 74 passing frontend tests, both targeted Chrome recovery regressions, lint, strict TypeScript, the production build, the previously verified 399 distinct backend cases and 30 visual comparisons. The earlier manual Light, Dim and Dark acceptance stands. Phase 7 technical work is complete. The Git merge is pending and Phase 8 requires separate authorization. Product decisions remain synthetic, with simulated human review pending and no real dispatch authority. Real-world effectiveness remains unverified.

### Approved Phase 7 commit manifest

The following groups expand to exactly 75 paths. Braces denote every listed alternative.

```text
AGENTS.md
docs/{FRONTEND_SPEC.md,PROGRESS.md}
frontend/{eslint.config.js,index.html,package-lock.json,package.json,playwright.config.ts,tsconfig.json,vite.config.ts}
frontend/public/appearance.js
frontend/src/{App.tsx,ConnectionControls.tsx,components.tsx,main.tsx,shell.test.tsx,styles.css}
frontend/src/api/{client.test.ts,client.ts,packet.ts,readers.ts,types.ts}
frontend/src/state/{context.ts,decision.test.ts,decision.ts,useRead.ts}
frontend/src/screens/{CommandCentre,ContinuityPlanner,ImpactEvidence,ScenarioLaboratory,ShortageRadar}{.tsx,.test.tsx}
frontend/src/screens/{PlannerEvidence.tsx,command-centre.css,impact.css,inventory.ts,planner.css,projection.ts,radar.css}
frontend/e2e/{appearance.ts,workflows.spec.ts}
frontend/e2e/visual/darwin/{command-centre,shortage-radar,continuity-planner,scenario-laboratory,impact-evidence}-{1440,320}-{light,dim,dark}.png
```

The recovery correction touched three existing manifest entries: docs/PROGRESS.md, frontend/src/screens/ShortageRadar.tsx and frontend/e2e/workflows.spec.ts. Earlier CP 7.10 changes also touched AGENTS.md, frontend/src/screens/ImpactEvidence.tsx and the six impact-evidence PNG references. The combined Phase 7 manifest still totals 75 paths.

## Phase 7 closed · Phase 8 CP 8.1 submitted for owner review

Phase 7 merged through PR #6 at `f9e4c23` after final technical approval. The recorded evidence includes 399 distinct backend passes, 74 frontend passes, five integrated Chrome tests, 30 visual comparisons and both targeted recovery regressions. These results were reused for the closure record.

CP 8.1 proposes separate historical, published development and held-out intervention tracks. The protocol reserves seeds 9000–9099, predeclares paired scenarios, strategy variants, leakage controls, independent replay, treatment of failures, uncertainty estimates, numerical targets and artifact contracts. It identifies the current development-only admission guards and the need for a separately approved offline binding before held-out execution.

Changed files: AGENTS.md, docs/PROGRESS.md and docs/EVALUATION_SPEC.md. Documentation review only. No fixtures, experiments or new numerical outcomes were produced. The owner approval gate covers the base-only comparator, scenario weighting, fallback estimand, timing population and offline admission. Stop before CP 8.2.

## CP 8.1 approved · CP 8.2 offline harness and input freeze

The owner approved the base-only control, 100 independent seeds (9000–9099), eight equally weighted primary scenarios per seed, explicit empty-dispatch fallback, separate signature/development runtime targets and offline-only admission. Phase 7 remains closed at PR #6, `f9e4c23`.

**Decision boundary.** Each frozen seed has an origin file with validated synthetic pre-origin history, physical opening stock, policy, routes and receipts, and a separate evaluator-only demand/overlay file. Both retain provenance through the manifest. The planner consumes only the former. An offline origin has empty realized-demand and overlay arrays. Full fixture validation precedes partitioning; offline validation checks the origin relationships and rejects embedded realizations. The existing HTTP catalogue, selectors and production adapter do not expose this mode. Held-out data retain their split identity.

**Harness.** The seven configurations use the same origin and scenario policy. The published heuristics retain their ordering. Safety-constrained greedy uses conditional route envelopes, previous commitments, FEFO witnesses and joint donor and normalized-unmet checks. Both solver objective modes and the base-only control use the existing CP-SAT implementation. Independent verification checks native producer claims and separately assesses the common base/stress allocation. Base-only retains its original receipt. Its common assessment explicitly binds the stress arrival, which has the same route time under this policy.

**Records and recovery.** A seed seal binds all seven decision records, separate original allocation receipts, producer-byte digests and both input partitions before realized replay. Per-strategy records include the producer disposition, native and common verdicts, reasons and semantic decision hash. Scenario records include the seed/strategy/case key, matched ledgers, donor-day increments, blocked lines, an explicit policy-arm reference and fallback reason. A rejected proposal remains rejected. A blocked candidate has null candidate evidence and can use a separately replayed baseline for the fallback. Missing accounting or stale admission leaves the policy arm unavailable. The held-out execution, resource observations and statistical aggregation belong to later gates.

**Scope of changes.** New files: backend/medequiflow/evaluation.py, backend/medequiflow/evaluation_fixtures.py, backend/scripts/evaluate_phase8.py and backend/tests/test_evaluation.py. Modified for CP 8.2: backend/medequiflow/{optimization,validation,verification}.py, backend/tests/test_api.py, AGENTS.md and docs/PROGRESS.md. The approved docs/EVALUATION_SPEC.md is carried forward from CP 8.1.

**Freeze configuration and artifacts.** The input-only CLI generated all seeds 9000–9099 with generator cp2.4-v1 and policy synthetic-v1. Each seed binds eight ordered primary overlay digests (1/8 each), with a seed weight of 1/100. The 12-facility, 20-SKU horizon is December 1–7, 2026. The required planning assumptions are base and 1.30 stress, except for the base-only control's native solve. The manifest records the solver seed 25, one worker, five-second planning and independent verification budgets, installed versions, caps, source hashes and two separately defined zero-weight diagnostics. The 5,600 primary row keys are prospective.

From backend/, the executed command was `.venv/bin/python -m scripts.evaluate_phase8 freeze --protocol ../docs/EVALUATION_SPEC.md --out ../artifacts/phase8`. Publication used a new directory and atomic rename. Existing freeze directories are refused. The ignored local artifact root is `artifacts/phase8/`, with `freeze.json` and one `<seed>/{origin.json,realization.json}` pair per seed. Retain the manifest digest independently when admitting this freeze.

| SHA-256 binding | Digest |
| --- | --- |
| Frozen manifest | `4accd8fc7a3673ef33d2268231297fdaa828d6d9493dda146ea57584e7be2b41` |
| Approved protocol | `9392b7ac665fe311a600510c23290bedbb7539d007fa6057cc851bdfe97fcb13` |
| Generator source | `022c409ae61dd2bd775a4cdb9c8e0bc6f8adeaa305b5d7c9889ee9c12d5ded75` |
| Published development fixture | `0925b6f5ce458945ff19d4950a3a94381bb182d05904d54dfb1d635c454e4a72` |
| Backend lockfile | `2c0ee7d5b7164547bd7df0f894989fd66063c09a073011e64200f05606996e09` |
| Frontend lockfile | `1b0d2b076001b9f61d328ef0e1e8cc075abf5a749f41a9667709f02734efc17e` |

**Verification.** Eight focused harness tests passed on development inputs. The ordinary-realization smoke test initially exposed the exploratory verifier's requirement for a nonempty disruption; the offline replay path now explicitly accepts a complete realized demand week without an extra perturbation. The public exploration guard remains in force. The full backend suite ran once from backend/ and passed **409/409 in 109.64 seconds**, including public rejection of a held-out forecast selector and a request attempting to enable offline admission. The frontend tree, published development fixture and both dependency locks matched Phase 7. No dependencies or costs were added.

A separate readback verified the pinned manifest, exact file inventory (201 files), all 100 origin/realization pairs, all 800 scenario digests, the reconstructed original dataset and snapshot hashes, and every source binding. This audit inspected fixture integrity only. No held-out strategy was executed and no held-out outcome was produced or inspected. No known CP 8.2 technical blocker remains. Stop for CP 8.2 owner approval before CP 8.3.

## CP 8.2 approved · CP 8.3 held-out execution

The owner approved CP 8.2 following the 409 backend passes, eight focused development checks, all seven strategy configurations, public API isolation and the verified 100-seed freeze. CP 8.3 authorizes local execution only. The source-bound freeze CLI remains intact. The separate execution wrapper is backend/scripts/run_phase8.py; the independent readback and development control driver is backend/scripts/verify_phase8_run.py.

Preflight authenticated freeze.json against the retained CP 8.2 SHA-256, matched the pinned protocol, code, backend lock and installed package versions, verified all 200 partition files and 800 scenario digests, and reconstructed all original snapshot and dataset digests. A separate read-only input audit preceded the runner's own checks. All 100 seeds and seven strategy IDs matched the frozen roster.

Each origin-only worker uses the frozen decision function in a fresh process. The coordinator retains original producer bytes and allocation receipts, saves the rolling-mean and last-observation forecasts, and seals all seven decisions for the seed before workers open its realized cases. Workers call the frozen independent replay once per scheduled key and store both arms, including daily batch conservation and transit. SHA-addressed compressed objects preserve exact arm bytes while sharing identical records. The registered combined and stale-input diagnostics have zero primary weight. A directory lock, write-once per-decision/per-case checkpoints, result checksums and matching runtime/source bindings support resumption.

Execution command from backend/ on the observed Apple M4 host:
```sh
EVAL_CPU_MODEL='Apple M4' EVAL_RAM_BYTES=17179869184 PYTHONHASHSEED=0 .venv/bin/python -m scripts.run_phase8
.venv/bin/python -m scripts.verify_phase8_run
```

**Coverage and disposition.** Execution ran from 07:47:22 to 08:07:25 UTC on 2026-12-04 (1,203.650 s, including the ten demo processes; input preflight and final readback excluded). The complete population contains 100 seed seals, 700 decisions, 5,600 primary and 1,400 zero-weight diagnostic records. All 300 solver observations reported OPTIMAL. Common required assessments returned 592 modeled passes, 100 assessed empty decisions and eight rejections (four nearest-first and four largest-surplus-first). No timeout, unassessed solver or missing primary policy arm was observed.

Of the primary records, 4,944 completed with a modeled risk flag, 592 had a blocked candidate and 64 had an unavailable candidate following a required rejection. The latter two groups retained their explicitly labeled empty-dispatch policy outcome (656 primary fallbacks). Diagnostics returned 692 risk flags, eight fallbacks and 700 expected stale-input rejections with unavailable arms. A risk flag can reflect residual unmet demand, expiry or donor reserve effects. It does not by itself establish transfer-induced harm. All results concern synthetic scenarios with simulated review pending and no real dispatch authority.

**Resource observations.** Five fresh full-optimizer processes on the signature demo recorded median planning time 0.025694 s (range 0.025122–0.057166) and peak RSS 144.06–144.25 MiB. Five on development recorded median 0.233198 s (0.232137–0.235153) and 167.06–167.25 MiB. Per-attempt raw measurements remain in execution/demos. Held-out decision records retain screening, planning, required verification, model-build/stage times where applicable and process peak RSS. Replay records retain call elapsed time and the process RSS high-water mark. Independent replay process time covers the ten-case batch for one strategy/seed. These local observations include wrapper overhead where indicated. No effectiveness estimate, target verdict or statistical interval was calculated.

**Readback.** The separate audit revalidated the source and fixture bindings, unique keys, actual day-zero quantities in the transit ledgers against the original receipts, exact matched baseline arm digests across strategies and daily network batch conservation. Six deterministic invalid synthetic development controls were rejected. A valid split passed modeled checks and an empty control returned assessed no transfer. The first audit completed the coverage/index checks but stopped while publishing the final manifest because of a missing pathlib import. The corrected readback reused the stored decisions, replays, controls and timing samples.

**Local artifact bindings.** The root `artifacts/phase8/run.json` lists 13,625 execution files with SHA-256 digests. An independent readback of all listed file bytes matched after publication. Ledger and producer objects are addressable under `artifacts/phase8/execution/objects/`. The following hashes identify the exact local results submitted for owner review.

| Artifact relative to artifacts/phase8/ | SHA-256 |
| --- | --- |
| run.json | `5bcf3141851e03b791a913dd5ed23520d93405a73729c8275cdaf82357f976cc` |
| execution/seeds.jsonl | `ee8c5755efc61843769baae4e3217ccf7807cc4e9341badf24cb1491aab8f27d` |
| execution/decisions.jsonl | `1489bd5778498a18b89a98538dae7da8449571b9e4042e1e7dbc83e213002fd7` |
| execution/scenarios.jsonl | `c7611b99eb36cea47480243a224986635dd2d5e126b0e877280a25726cf56173` |
| execution/coverage.json | `0070dae6b4c9538eb29f860a890e24c2070a50075d45a6e8df0522b1581ba705` |

This checkpoint added the two execution/readback scripts and updated this log. Results remain local and Git-ignored. No additional expenditure, public API or frontend changes. CP 8.3 has no known execution blocker. Stop for owner review before CP 8.4.

## CP 8.3 approved · CP 8.4 frozen held-out statistical analysis

The owner approved execution on 100 synthetic seeds with 700 sealed decisions, 5,600 primary outcomes and 1,400 zero-weight diagnostic records. CP 8.4 authenticated the retained run and freeze digests, all 13,625 listed execution files, both input partitions per seed, and the complete decision, seal and case grids. The analysis read the stored independent ledgers. It used the explicit policy arm for all 800 scheduled cases per strategy, including 656 empty-dispatch fallbacks (11.71% overall). There were eight rejected decisions out of 700, 592 physically blocked primary cases, zero solver failures and zero missing primary policy pairs. Candidate metrics remain unavailable for fallback rows.

Equal weights were 1/8 per registered case and 1/100 per seed. Every full-minus-comparator contrast used identical keys and the same 10,000 paired whole-seed bootstrap draws (NumPy PCG64, seed 801, linear 95% percentile intervals). Relative reductions are ratios of aggregate sums. Individual zero-baseline rows remain paired. A zero aggregate denominator leaves the relative change undefined, with absolute change and undefined bootstrap counts retained.

| Full policy versus no transfer | Comparator → full, mean per case | Relative reduction (95% interval) | Target |
| --- | ---: | ---: | --- |
| Network unmet tablets | 98.80375 → 52.33 | 47.04% (46.02–48.02%) | ≥30% met, including lower bound |
| Facility/SKU stockout days | 9.945 → 4.64125 | 53.33% (51.49–55.09%) | ≥30% met, including lower bound |
| Expired tablets | 120 → 120 | 0% (0–0%) | ≥20% not met |

The corresponding no-transfer population totals were 79,043 unmet tablets, 7,956 stockout days and 96,000 expired tablets. Full reduced network unmet demand in 699 of 800 comparisons and tied in 101. Worst facility/SKU service averaged 61.65% under full and 29.78% under no transfer. Full averaged 76.825 dispatched tablets, 3.4825 positive lines and 175 minor cost units per case. Relative movement and cost changes against zero dispatch are undefined.

| Secondary comparator | Mean network unmet tablets under comparator | Full minus comparator, tablets per case (95% interval) | Full wins / ties / losses |
| --- | ---: | ---: | ---: |
| Nearest-first | 54.5025 | −2.1725 (−4.53 to −0.45) | 28 / 772 / 0 |
| Largest-surplus-first | 54.5025 | −2.1725 (−4.53 to −0.45) | 28 / 772 / 0 |
| Safety-constrained greedy | 52.33 | 0 (0 to 0) | 0 / 800 / 0 |
| Base-only optimization | 71.84375 | −19.51375 (−20.70 to −18.33) | 688 / 106 / 6 |
| Primary-only optimization | 48.675 | +3.655 (+2.70 to +4.66) | 113 / 294 / 393 |

Full and base-only used the same objective sequence. Stress-aware planning lowered average network unmet but increased donor-induced unmet by 3.385 tablets per case. Primary-only used both planning cases. Full's additional objectives increased average network unmet versus primary-only while reducing incremental donor unmet from 10.5375 to 7.4875 tablets and incremental donor reserve shortfall from 12.78625 to 6.74 unit-days per case. Each heuristic rejection rate was 4/100 for nearest and largest. The other five configurations had zero required rejections.

Of 800 full-policy cases, 500 benefited the screened recipients without donor harm, 200 benefited them with donor harm, and 100 blocked cases reverted to empty dispatch. Among the 700 actual dispatches, 28.57% induced a donor shortage or reserve deficiency. These realized risks are distinct from required planning checks. The integrity target was met on the frozen controls and accepted required cases: 0/6 known invalid controls accepted, both valid controls correctly classified, no required safety or ledger conservation violation among accepted plans. Both five-attempt Apple M4 local timing targets were met: signature median 25.69 ms (25.12–57.17), development median 233.20 ms (232.14–235.15), each below three seconds. Held-out timing and resource distributions are separate.

Frozen daily forecast observations cover 24,000 synthetic series-origins and 168,000 common target days for each method. Their SKU/horizon accuracy summaries are separate from intervention contrasts. Historical monthly accuracy remains the published CP 3.5 evidence with its original coverage and censoring limitations. Intervals describe this generator and balanced scenario design only. Secondary contrasts are descriptive. Simulated human review remains pending. No real dispatch authority or real-world effectiveness claim follows.

CP 8.4 changed backend/scripts/analyze_phase8.py, backend/tests/test_phase8_analysis.py and docs/PROGRESS.md. Reproduce locally from backend/ with `.venv/bin/python -m scripts.analyze_phase8 --manifest ../artifacts/phase8/run.json`. The Git-ignored output is artifacts/phase8/analysis/statistics.json. It includes scenario-specific contrasts, conditional denominators, signed seed differences, SKU totals, donor attribution, utilization, forecast scores, resource observations, acceptance checks and reproducibility bindings. No additional expenditure. Stop for CP 8.4 owner approval.

Verification: four focused analytical regressions passed. A separate readback matched all 1,200 seed-level network unmet and expiry contrasts to the execution records' own replay deltas, confirmed the three target denominators and reconciled every contrast's wins, ties, losses and unknowns. Final statistics SHA-256: `ec6718a513dd1526c132ce6681d60f019daa493974c38150472f67574edba66a`. No known technical blocker remains for this checkpoint.

## CP 8.4 technically approved · CP 8.5 scientific evidence

The owner approved the complete frozen analysis, paired seed-level inference, four analytical regression tests and 1,200 independently matched seed contrasts. The shortage targets passed. The expiry target missed. Approval covers the scientific analysis and preserves all three outcomes.

CP 8.5 added `backend/scripts/report_phase8.py` and updated this log. The generator authenticates the approved statistics SHA-256 `ec6718a513dd1526c132ce6681d60f019daa493974c38150472f67574edba66a` and the linked run and freeze manifests. For the protocol-selected example it reads the bound decision, scenario and two matched ledger objects. All strategy comparisons, intervals, tables and chart statistics come from the approved analysis.

Run `backend/.venv/bin/python backend/scripts/report_phase8.py` from the repository root. The ignored local directory `artifacts/phase8/evidence/` contains REPORT.md, twelve CSV tables (including the paired contrasts, seed differences, disposition rates, resource measurements and daily trace), six accessible SVG charts and manifest.json. The output manifest SHA-256 is `746a574b838a32c3b59b08742859d25d4bde1347c6a31a3806af8899da13bc9a`. A second rendering reproduced every byte. Separate readback matched all 19 deliverable digests and report links, 918 overall/scenario contrast rows across 17 endpoints and six comparisons, 91,800 individual seed differences, and 133 chart labels and their plotted positions, including confidence limits.

Full reduced network unmet by 47.04% (95% interval 46.02–48.02%) and stockout days by 53.33% (51.49–55.09%) against no transfer. Expiry reduction was 0% (0–0%). Full averaged 52.33 network unmet tablets versus 48.675 for primary-only, with lower induced donor unmet (7.4875 versus 10.5375). Full produced 500 recipient-benefit cases without donor harm, 200 with donor harm and 100 empty-dispatch fallbacks. In the prescribed seed 9000 ordinary-shortage trace, F03 sent 48 S01 tablets to F01. Weekly recipient unmet fell from 48 to zero and the donor had zero unmet and reserve shortfall in both arms. This one trace illustrates the ledger, while the full population quantifies harm.

The report separates authored demonstration, preliminary development, historical monthly forecast accuracy, synthetic daily forecast accuracy, held-out policy outcomes and local timing. Results describe the frozen generator and balanced scenarios. Clinical effectiveness and external timing generalizability remain unverified. All evidence is local with zero additional expenditure, simulated human review pending and no real dispatch authority. No known CP 8.5 technical blocker remains. Stop for CP 8.5 owner approval.

## CP 8.5 approved · CP 8.6 final technical review

The owner approved CP 8.5 based on deterministic reproduction of 19 deliverables, six charts, twelve CSV tables, 918 contrasts, 91,800 seed differences and 133 independently checked plotted values and positions. The CP 8.6 review used the merged Phase 7 commit `f9e4c2314cd581df676a9ac11ca7bf1d1a1e939d`. This review changed only docs/PROGRESS.md. The following findings await owner disposition.

### Confirmed findings

| Severity | Evidence and impact | Required correction or disposition |
| --- | --- | --- |
| Medium · integrity target | backend/scripts/analyze_phase8.py assigns `required_violations_among_accepted=0` literally. The target decision uses development-control statuses and incomplete-reason counts. The report also embeds the zero-violation conclusion. For this frozen run a separate readback found that all 692 distinct decisions with candidate-arm execution had passing common verdicts and passing or inapplicable native verdicts. The prior independent conservation audit passed. The published verdict agrees with the records, but its calculation cannot itself detect an inconsistent accepted-plan record. | Derive the violation numerator, assessed denominator and completeness from the immutable accepted records, bind the conservation result, and drive the report from that check. Test a failing and an incomplete case with artificial records. |
| Medium · incomplete attribution tables | The protocol requires unresolved facility/SKU counts, worst-service ties and affected identities, and exact-SKU recipient benefit. contrasts.csv retains the worst-service fraction and aggregate recipient unmet. sku_totals.csv pools the entire network. Its columns do not identify the recipient population or the tied facility/SKUs. For seed 9000 ordinary shortage, the matched ledger has four unresolved pairs under no transfer and one under full, whose worst pair is F12/S19 at 56/57. This information is recoverable from the ledgers but absent from the general evidence tables. | Produce a versioned supplement from the stored weekly ledgers and origin-screen recipient lists, preserving exact service numerators/denominators and all ties. Reconcile to existing estimates. |
| Medium · provenance qualification | EVALUATION_SPEC.md calls for freezing metric code before opening the split. The pre-execution manifest binds the protocol, verifier, replay and harness. It does not bind the later analysis code that computes normalized service, endpoint aggregation, intervals and target decisions. That code has a verified CP 8.4 digest. This is a limit on what can be attested prospectively. No evidence of outcome-driven tuning or planning leakage was found. | Document and obtain owner disposition of the narrower pre-execution code freeze. Preserve both dated bindings and all original results. A later checksum cannot establish a prior freeze. |
| Low · crash recovery | In run_phase8.py the child saves a decision before its parent saves plan-time. The resume branch tests only the decision's existence, while verify_phase8_run.py unconditionally reads plan-time. Interruption between these writes would strand an otherwise valid decision. All timing files exist in this run. | For future execution, atomically checkpoint the pair or explicitly retain the completed decision with an unavailable timing and interrupted-attempt record. Never invent an elapsed time. |
| Low · checkpoint instructions | AGENTS.md still directs contributors to stop at CP 8.2. Later approvals are recorded in this log. | Synchronize the standing instructions with the owner's eventual Phase 8 disposition. |

No critical or high-severity defect was identified. The first two findings prevent an unqualified technical closure; the provenance qualification requires an owner decision. Remediation can use the existing frozen artifacts. No fixes, fixture changes or held-out reruns were made.

### Verification and scientific interpretation

All 19 pre-execution source bindings, 200 frozen input partition files and 13,625 execution-file SHA-256 digests matched. The execution, audit, analysis and report scripts matched their respective post-freeze bindings. The registration is seeds 9000–9099, seven strategies and eight equally weighted cases, with two zero-weight diagnostics. Admission checks both partitions for integrity; decision workers load only origin data with empty demand and scenario arrays. The coordinator seals seven receipts before any realized replay for that seed. No path from public API inputs to offline admission was found. The API catalogue still admits only signature and development. Physical stock, routes and policy are shared; base-only deliberately omits stress in its native solve and receives the common required assessment.

A fresh read-only index check matched 700 decisions, 5,600 unique primary records and 1,400 diagnostics to seed seals and receipts. All strategies shared the same baseline object for each seed/case. The 592 blocked and 64 rejection-related fallback records retain null candidate evidence and a scored empty-dispatch policy arm. All primary policy outcomes are available. The existing independent raw-conservation, shipment and diagnostic checks stand.

From stored full-policy and baseline arms, an independent calculation summed the eight cases within each seed and resampled 100 whole seeds with replacement 10,000 times using PCG64 seed 801. The resulting no-transfer reductions and paired 95% percentile intervals were 47.04% (46.02–48.02%) for network unmet tablets, 53.33% (51.49–55.09%) for stockout days, and 0% (0–0%) for expiry. Both shortage targets passed. The 20% expiry target missed. Comparator-zero relative effects remain undefined, with absolute effects retained. The report reproduction command completed against the retained bundle and reproduced its bytes, including the seed 9000 F03→F01 S01 trace. The evidence manifest SHA-256 remains `746a574b838a32c3b59b08742859d25d4bde1347c6a31a3806af8899da13bc9a`.

Full left more network unmet than primary-only (52.33 versus 48.675 tablets/case) and induced less donor unmet (7.4875 versus 10.5375). Its 800 cases include 500 with recipient benefit without donor harm, 200 with benefit and harm, and 100 fallbacks. These results describe seven-day synthetic interventions under one generator. The local demo latencies and monthly historical forecast aggregates address different questions. All healthcare restrictions remain in force, including pending simulated human review and no real dispatch authority. Zero additional expenditure.

The full backend suite ran once: 410 passed and three CP 6.6 loopback cases failed at localhost socket bind with sandbox EPERM in 102.50 s. Only those three were retried with local socket permission; all passed in 5.47 s. All 413 distinct cases passed across the two invocations. The frontend, published development fixture, dependency locks, public API implementation and Git exclusions matched Phase 7. Only the standing instructions, backend evaluation-related files and two documents appear in the proposed diff. No credential-pattern match or temporary file was found in that manifest. Raw inputs, Phase 8 generated partitions, execution objects, logs, caches, environment files and private-key extensions are excluded at their registered paths. Generic scratch files outside ignored locations are not universally excluded; none appeared in the manifest.

### Exact intended Phase 8 Git manifest at review (16 paths)

```text
AGENTS.md
backend/medequiflow/evaluation.py
backend/medequiflow/evaluation_fixtures.py
backend/medequiflow/optimization.py
backend/medequiflow/validation.py
backend/medequiflow/verification.py
backend/scripts/analyze_phase8.py
backend/scripts/evaluate_phase8.py
backend/scripts/report_phase8.py
backend/scripts/run_phase8.py
backend/scripts/verify_phase8_run.py
backend/tests/test_api.py
backend/tests/test_evaluation.py
backend/tests/test_phase8_analysis.py
docs/EVALUATION_SPEC.md
docs/PROGRESS.md
```

Publication candidates are the synthetic scientific report, six SVGs, twelve CSV tables and digest manifest in artifacts/phase8/evidence/, subject to the findings above. Under the approved local-artifact layout these derived files are ignored. The source manifest includes the evidence generator and durable documentation. Frozen partitions, run objects, timings and local statistical intermediates remain excluded. The report command requires retained artifacts as inputs. No staging, commit, push, deployment or Phase 9 work occurred. Stop at the CP 8.6 final owner approval gate.

### CP 8.6 closure corrections · final owner approval pending

The owner acknowledged the provenance qualification. The CP 8.2 freeze bound the approved metric definitions and replay implementation before execution. CP 8.4 bound the implementation of statistical aggregation afterward. The scientific report and evaluation specification now disclose that sequence. docs/EVALUATION_SPEC_CP8_1.md preserves the exact approved protocol bytes (SHA-256 `9392b7ac665fe311a600510c23290bedbb7539d007fa6057cc851bdfe97fcb13`). The input preflight checks this archival copy against the original manifest entry. AGENTS.md now records approvals through CP 8.5 and the pending final CP 8.6 gate.

**Integrity verdict.** The corrected analysis and report join frozen scenario dispositions and receipt hashes to common and native decision assessments, check stored batch conservation balances, and count distinct executed decisions. Outcomes from the six invalid and two valid development controls are read separately. Contradictory records yield a failed verdict and incomplete assessments cannot produce a pass. Readback found zero violations among 692 executed decisions, zero failed baseline balances, zero incomplete records, zero invalid controls accepted and zero valid controls wrongly rejected. Realized donor harm is retained independently. The approved CP 8.4 statistical artifact remains immutable; the revised report derives its integrity result anew. A subsequent explicit analysis invocation writes a separate statistics-v2.json.

**Scientific supplement.** The three new tables contain 11,200 baseline/policy counts of unresolved facility/SKUs and eligible service denominators, 46,823 worst-service identities with exact served/demand counts including every tie, and 112,000 recipient-benefit rows covering every strategy, seed, scenario and SKU. Benefit is baseline minus policy unmet tablets over the common origin-screen recipient population; a zero recipient count is explicit. Both arms remain present on fallbacks. Independent readback summed daily pair ledgers, recomputed the positive-demand minima using exact fractions, matched every tied identity, and reconciled each signed SKU change and denominator across all 170,023 supplement rows. All 656 primary fallbacks remained in scope.

**Checkpoint recovery.** A previously published, checksum-verified decision with missing parent timing receives an atomic interrupted-attempt record with null elapsed and finish times. Repeated recovery reuses the original bytes; downstream resource summaries count unavailable observations separately. Seven focused regression cases passed, including contradictory native and common verdicts, mismatched producer status and receipts, missing checks, failed conservation, exact service ties and idempotent interrupted-timing recovery. Recovery tests used temporary synthetic records and prohibited solver invocation.

**Reproduction and numerical checks.** Two runs of `backend/.venv/bin/python backend/scripts/report_phase8.py` produced byte-identical bundles under artifacts/phase8/evidence-v2/. The revised manifest binds 23 deliverables: report, 15 CSVs, six SVGs and integrity.json. All original twelve CSV tables and six figures still match their CP 8.5 bytes, covering 918 contrasts, 91,800 seed differences and 133 plotted values/positions. Each report invocation verified all 200 input partitions and 13,625 execution files against the retained digests. The original execution, statistical and evidence manifests retain their prior hashes. No held-out solver or replay ran.

| Revised artifact | SHA-256 |
| --- | --- |
| evidence-v2/manifest.json | `3c636c7796c03f6c392dc258e1d2d4dca0b1bd52dcd482830a237c1b9c4946e2` |
| evidence-v2/integrity.json | `ed43f8a4e1f3463056d9902bb6e4866520a3b3b9b9c56c8beab209bd2201a15e` |
| evidence-v2/unresolved_pairs.csv | `13ebbaacc080ec8c74d2e0b4dcb8184338950ec2a8a13cb06a0a8d3173d07803` |
| evidence-v2/worst_service_ties.csv | `ebadddb8b1e884d65e789d139bb08e9461618826981351fd6247b5dbed899a86` |
| evidence-v2/recipient_benefit_by_sku.csv | `5e1f63b4db2e712d47c27e45f9ed478d4df614a7446e4e4cdf2a842878ef981d` |

Full reduced network unmet by 47.04% and stockout days by 53.33% versus no transfer. Expiry improvement was zero and the 20% target missed. Full had higher network unmet (52.33 versus 48.675 tablets per case) and lower induced donor unmet (7.4875 versus 10.5375) than primary-only. Of 800 full cases, 500 benefited recipients without donor harm, 200 benefited them with donor harm and 100 fell back. These are synthetic seven-day outcomes with pending simulated human review and no real dispatch authority. Additional expenditure was zero.

**Exact intended Phase 8 commit manifest (19 paths).** The working tree was compared with the Phase 7 merge at f9e4c23. The frontend, published development fixture, both dependency lockfiles and Git exclusions match that baseline. Frozen inputs, bulky execution artifacts and both derived bundles remain Git-ignored. The revised scientific report, tables, charts and evidence manifest are the publication candidates. No Git mutation or deployment occurred.

```text
AGENTS.md
backend/medequiflow/evaluation.py
backend/medequiflow/evaluation_fixtures.py
backend/medequiflow/optimization.py
backend/medequiflow/validation.py
backend/medequiflow/verification.py
backend/scripts/analyze_phase8.py
backend/scripts/evaluate_phase8.py
backend/scripts/phase8_attribution.py
backend/scripts/report_phase8.py
backend/scripts/run_phase8.py
backend/scripts/verify_phase8_run.py
backend/tests/test_api.py
backend/tests/test_evaluation.py
backend/tests/test_phase8_analysis.py
backend/tests/test_phase8_closure.py
docs/EVALUATION_SPEC.md
docs/EVALUATION_SPEC_CP8_1.md
docs/PROGRESS.md
```

**Final regression.** The complete backend suite passed 420/420 in 110.80 seconds in one invocation with authorized localhost socket access. All three loopback tests passed in that run. The exact 19-file manifest matched Git's modified and non-ignored untracked paths; the whitespace check passed. All five confirmed findings have been addressed. No known CP 8.6 technical blocker remains. Phase 8 awaits final owner approval.

### Final owner technical approval · CP 8.6 and Phase 8

The owner granted final technical approval after all five review findings were addressed. The closure evidence includes 420 passing backend tests in one run, zero required violations among 692 executed decisions, independent verification of 170,023 supplemental rows, two byte-identical revised evidence bundles and preserved frozen experiment records. Metric definitions and replay code were frozen before execution. The statistical aggregation implementation was bound afterward.

The two modeled shortage targets passed and the expiry target missed. Recipient benefit coincided with donor harm in 200 of 800 full-policy cases. Real-world healthcare effectiveness remains unestablished. Human review remains simulated and pending, with no real dispatch authority and zero additional expenditure.

Phase 8 is technically complete. The approved 19-path manifest above is the scope of the pending Git closure from feat/evaluation-benchmarking to main. Git merge is pending. Phase 9 requires separate authorization.

## Phase 8 merged · CP 9.1 deployment specification awaiting owner approval

Phase 8 closed through PR #7 at `b74e7ea`. The recorded baseline is 420 backend passes and 74 frontend passes. Phase 7 also completed integrated browser verification and 30 Darwin visual comparisons. These are historical results.

CP 9.1 adds [the deployment and release specification](DEPLOYMENT_SPEC.md) and updates AGENTS.md and this log. The proposal uses one same-origin, transport-aware container, first on loopback. Owner host selection depends on concurrent whole-container measurements, ingress and cold-start behavior, compatible visual verification and confirmed zero marginal cost. The CP 6.5 mixed workload recorded separate parent/worker peaks of 362.17/228.11 MiB. Hosted capacity remains unmeasured.

Review covered the six requested project documents, Git merge metadata, locks/manifests, API startup/admission and child lifecycle, Vite proxy/build and Playwright configuration. This checkpoint changes documentation only. No new test or deployment result is claimed. CP 9.1 awaits owner approval. CP 9.2 containerization requires separate authorization.

## CP 9.1 approved · CP 9.2 blocked at Docker preflight

The owner approved the single-container architecture, 20% memory headroom and preservation of all 30 macOS visual baselines. Authorization extends through CP 9.2 only.

Docker Desktop is installed at `/Applications/Docker.app`. The Docker 29.9.2 CLI (darwin/arm64) selected `desktop-linux`. Two `docker version` checks, including one outside the sandbox, returned client details only and exited 1 because `~/.docker/run/docker.sock` was missing. Resume when `docker desktop start` has completed and `docker --context desktop-linux version` reports a Server section.

The requested stop condition applied before packaging. Only AGENTS.md and this entry changed at CP 9.2. Base-image compatibility, build, image size, startup, shutdown and loopback workflow verification remain pending. CP 9.2 is incomplete and CP 9.3 remains gated.

## CP 9.2 · container built and verified · owner approval pending

Docker Desktop 4.96.3, Engine 29.9.2 and Buildx 0.38.1 connected on desktop-linux. The build used the Phase 8 source baseline at `b74e7ea` plus the uncommitted packaging changes listed below. Before selection, registry manifests and lock entries were checked for native Linux ARM64. The Dockerfile pins image index digests for Debian Bookworm slim CPython 3.12.16, Node 22.20.0 and uv 0.13.10. The frontend builder selects npm 11.13.0, performs strict npm ci, typechecks the release sources and builds Vite assets. The Python builder installed 22 locked runtime packages using binary wheels. Native solver imports and execution succeeded on this platform.

The build context transferred 3.88 MB. Docker reported 491,817,690 bytes for the finished image (469.03 MiB rounded). Local tag `medequiflow:cp9.2` resolved to index digest `sha256:fd4efed39c343aea69a42b7d1eb130b1f7006c2c407b43276796ae2e2d657b0c`, Linux ARM64 manifest `sha256:614a9c94b8629e1c7db715b6ad6c97dea4024783ae07059af870c9711cb28a2d`. Inspection of all nine image layers found the locked virtual environment plus 28 app, dist and data files under /app. The catalogue uses one approved development fixture for both profiles. The existing preliminary benchmark table is embedded in api_service.py. No additional benchmark data file is required.

**Runtime.** A read-only container with UID/GID 10001, dropped capabilities, bounded tmpfs, 1 GiB, one CPU and 128 PIDs served on loopback port 5173. Uvicorn ran as PID 1 with the required adapter. The Docker health check passed. One restart took 1.658 s from invoking docker start through the first successful host HTTP health response, including polling. Tests observed a live optimize child, HTTP 503 busy with Retry-After on overlap, child exit after disconnect and successful readmission. SIGTERM during a live optimize drained the request, returned its plan and exited 0. Restart, a subsequent optimize and an idle stop passed. The test container was removed. The image remains local.

**Integration.** The OpenAPI schema exposed eleven paths. Missing assets, private paths and unknown API routes returned 404, including a typed API error. The five-screen journeys exercised actual catalogue, inventory, facilities, medicines, benchmarks, development forecast, optimization, independent validation, simulation and reports from one origin. Both required verdicts passed modeled checks and both full exploratory suites contained six cases. Independent requests produced byte-identical Signature JSON with approved whole-envelope SHA-256 `630da3a939591fdee4b30c1684df1f1424f799e5506da84705eded0b624d85de` and canonical payload SHA-256 `69928c5df9cb0ba032a527337a5350ccebbfe32a94a443e0d977f1d358f3c316`. Signature summary was 1,433 bytes. Development full JSON returned HTTP 500 output_limit and a second verified summary matched the first 1,453 bytes.

Installed Chrome 158.0.8127.108 passed four portable browser tests. Two journeys stopped at the existing exact-version visual guard. A temporary macOS ARM64 Chrome for Testing 158.0.8127.89 executable was selected through a temporary Playwright launchOptions override. The suite passed 6/6 in 1.1 minutes with snapshot updates disabled. All 30 visual comparisons passed on the matching browser, including the development Radar. The native zoom test separately launches the installed Chrome. Both-profile downloads, Light/Dim/Dark/System, deep links, keyboard recovery and cancellation passed. No baseline edits. The 420 backend and 74 frontend unit passes remain historical. No held-out evaluation ran.

**Integrity and scope.** Backend lock SHA-256 `2c0ee7d5b7164547bd7df0f894989fd66063c09a073011e64200f05606996e09`, frontend lock `1b0d2b076001b9f61d328ef0e1e8cc075abf5a749f41a9667709f02734efc17e` and fixture `0925b6f5ce458945ff19d4950a3a94381bb182d05904d54dfb1d635c454e4a72` remain at the approved revision. The in-container fixture matched. Changed files are Dockerfile, .dockerignore, backend/medequiflow/release.py, docs/DEPLOYMENT_SPEC.md (local commands), AGENTS.md and this log. Host selection, full capacity/headroom assessment and public-edge behavior remain open for CP 9.5 and subsequent gates. CP 9.2 awaits owner approval. CP 9.3 requires separate authorization.

## CP 9.2 approved · CP 9.3 continuous integration awaiting owner approval

The owner approved the ARM64 packaging and its integration evidence. CP 9.3 adds one read-only, SHA-pinned Actions workflow for PRs and main changes. One bounded Linux job performs locked regressions, build-input checks, native AMD64 packaging and serial same-origin browser journeys. There are no cross-run caches or artifact uploads. The repository visibility query returned PRIVATE. Included usage and an enforceable zero-overage stop still need owner confirmation before hosted execution. The job is gated by the nonsecret variable documented in the deployment specification. No remote configuration was changed.

**Local verification, 2026-12-05.** The locked backend environment passed uv dependency validation and all 420 pytest cases in 113.13 seconds with loopback networking. An initial frontend install rejected the shell's npm 10.9.3 at the engine check. Using the recorded Node 22.20.0 and npm 11.13.0, a clean, strict, offline install from cache, npm dependency tree check, ESLint, 74 Vitest tests, strict TypeScript and Vite production build passed. Action references matched their upstream tags. actionlint 1.7.7 with ShellCheck passed on the final workflow. The BuildKit exclusion probe passed using empty stand-ins for credentials, research data, local environments and build outputs. Git tracked only the published development fixture under datasets/ and artifacts/. Fixture and lock digests matched the approved values.

The release Dockerfile built linux/amd64 with locked native wheels on Docker Desktop ARM64 under emulation. Image index digest was `sha256:3f77c538ca45ef9dcd199ad303cb39b242357d3cca07098c7476db2a56edc59b`. At loopback port 5174 the constrained image reported healthy and UID 10001. All four missing/private URL probes returned 404. On macOS with Chrome for Testing 158.0.8127.89, all six existing browser cases passed in 1.6 minutes against this image, including both profiles, exact evidence hashes, the bounded Development export, zoom, and all 30 original zero-difference visual comparisons. Snapshot updates were disabled. The container exited 0 on stop with OOMKilled false and was removed. Runtime modules, fixture, dependency locks and visual PNGs remain unchanged in this checkpoint.

The candidate was reviewed as an uncommitted working tree based on `b74e7ea`. The SHA-256 over the sorted file checksum manifest for the code, workflow, tests, baselines, locks and approved synthetic input is `7e4199f8cf1adfeb74cc67df3ef76c280d1f74d8d0a4c596d911b8f1fcdc1268`. Recompute from the root:

```sh
git ls-files --cached --others --exclude-standard -- Dockerfile .dockerignore frontend backend datasets/synthetic .github/workflows scripts | LC_ALL=C sort | xargs shasum -a 256 | shasum -a 256
```

**Changed at CP 9.3.** .github/workflows/ci.yml, scripts/check-release-context.sh, frontend/playwright.config.ts, frontend/e2e/appearance.ts, frontend/e2e/workflows.spec.ts, AGENTS.md, docs/DEPLOYMENT_SPEC.md and this log. The local smoke used macOS Chrome and emulated AMD64. Actions event dispatch, clean hosted dependency installation, native Ubuntu AMD64 execution and Linux Chrome assertions await an authorized remote run. Local verification incurred zero additional expenditure. CP 9.3 stops at owner review. CP 9.4 remains gated.

## CP 9.3 locally approved · CP 9.4 operational safeguards awaiting owner approval

The owner approved the CP 9.3 local evidence. Remote Actions, native Ubuntu AMD64 and Linux Chrome remain pending. The private-repository CI gate remains disabled pending confirmed included capacity and an enforceable zero-overage restriction. No remote setting was changed.

CP 9.4 adds same-origin response headers and cache policy, server-generated request correlation, bounded JSON operational records and worker lifecycle events around the existing start/reap path. Docker access logging stays off, forwarded headers are ignored, and the documented local and CI invocations use size-limited rotating logs. Eight static responses have independent admission and five-second handling limits. The existing API caps, DeliveryProtocol and 20-second processing and five-second write deadlines remain. The [local operations guide](DEPLOYMENT_SPEC.md#cp-94-local-operations) covers health, Docker/cgroup diagnostics, startup, graceful stop, failure recovery and rollback.

**Focused checks.** Thirteen backend checks passed in 10.28 s. Three new regressions cover privacy and error correlation, static admission/recovery and cache headers, and per-request worker lifecycle identity. Ten existing checks exercised concurrency, transport drain, interruption, timeouts, size limits and worker cleanup. actionlint with ShellCheck passed. Both locks, the published fixture and the visual baselines matched the approved revision. The previous 420 backend and 74 frontend results remain historical.

**Final local image.** Linux ARM64 index `sha256:004a97b6c03546b74b7352182d5e74a1fcfb72fa8faaf8c4839ec186759e969f`. Six macOS Chrome tests passed against the constrained container with snapshots read-only, including all 30 visual comparisons, both synthetic profiles, the approved Signature JSON digest and the 1,453-byte Development summary after the expected output limit. HTTP probes checked headers across HTML, versioned assets, bootstrap, API, errors and missing resources. Synthetic private markers supplied in headers, URL and body appeared in neither error bodies nor logs. Oversized input returned typed 413 and an incomplete request timed out with typed 504. Overlap produced 503 busy. Disconnect killed and reaped the child, and a new optimization succeeded. Every one of 22 observed worker starts matched a reap and a terminal request with the same ID. SIGTERM drained an active request and exited 0 without OOM, restart reached health in 1.595 s, and a new optimization and idle shutdown passed. Review of runtime configuration confirmed UID/GID 10001, read-only root, dropped capabilities, 1 GiB memory, one CPU, 128 PIDs and bounded Docker logs.

**Rollback.** A loopback rehearsal restored the prior approved ARM64 image by its recorded ID on the candidate port after a clean stop. Both profiles completed optimization, independent verification, simulation and evidence checks on the restored image. The final CP 9.4 candidate was then independently verified as above. Temporary containers were removed. No public edge, hosted capacity or remote CI was tested. No additional expenditure.

Changed at this checkpoint: Dockerfile, .github/workflows/ci.yml (log rotation), backend/medequiflow/api.py, backend/medequiflow/release.py, backend/tests/test_release_operations.py, AGENTS.md, docs/DEPLOYMENT_SPEC.md and this log. CP 9.4 awaits owner approval. CP 9.5 requires separate authorization.

## CP 9.4 locally approved · CP 9.5 capacity assessment awaiting owner approval

The owner approved the CP 9.4 local safeguards. The [CP 9.5 assessment](DEPLOYMENT_SPEC.md#cp-95-hosting-feasibility-assessment--2026-12-05) records measurements on the same release image and the official provider terms reviewed. At 1 GiB and one vCPU, all 20 cold/warm journeys completed. Whole-container peak reached 399,413,248 bytes (380.9 MiB), leaving 62.8% headroom. The 220 workload responses included ten expected Development full JSON size-limit errors. All 70 concurrent inventory reads and ten accompanying verified summaries succeeded. All 113 main-trial workers were reaped. No unexpected timeout, OOM or restart occurred. A separate eight-batch retention probe succeeded on all 64 responses. Long-running retention remains unverified.

At 512 MiB and 0.1 CPU, one initial startup missed its readiness window. Two subsequent cold journeys produced eight HTTP 504s and eight client timeouts combined. Both experienced CPU throttling in over 99% of quota periods and recorded zero OOM events. One Development worker remained in flight at the pre-stop sample. The assessment retains the failed attempts, including the first attempt's missing resource snapshot.

Retain the verified local release. Render's advertised CPU allocation failed the local analogue. A new Hugging Face Docker Space requires a paid-plan entitlement, and no existing qualifying public host was established. Public edge behavior and provider-specific cost controls remain unverified. No public service or account was provisioned. ZERO_COST_CI_CONFIRMED remains disabled.

Project documents changed at CP 9.5 are AGENTS.md, docs/DEPLOYMENT_SPEC.md and this log. Ignored local measurement scripts, observations and checksums reside under artifacts/phase9/cp95/. The observation manifest SHA-256 is `7f7a7c4fb11685a1d1f073079723b68a4c4bdbb55b8907893a4bf45b98f81e73`. Source, fixture, limits and scientific results were preserved. Stop at CP 9.5 owner review. CP 9.6 requires separate authorization.

## CP 9.5 approved · CP 9.6 local release awaiting owner approval

The owner approved the measured 1 GiB / one vCPU local configuration. CP 9.6 promoted the CP 9.4 Linux ARM64 image by its original index digest, with local tag `medequiflow:cp9.6-local`. The [local release commands and immutable identities](DEPLOYMENT_SPEC.md#cp-96-authorized-local-release) cover build, start, health, graceful stop and rollback. No source commit identifies the entire working tree. The release is identified by its image and platform digests.

**Actual checks.** A cached build from the pinned Dockerfile reproduced ARM64 platform manifest `sha256:04076a35acff1a12be57f49ff2106c5e79f2cf0a2d6848e9189097cd463f3eaa`, identical runtime configuration and identical root filesystem layers. The rebuild had a different attestation and index. The promoted index remained `sha256:004a97b6c03546b74b7352182d5e74a1fcfb72fa8faaf8c4839ec186759e969f`. Both dependency locks and the published development fixture matched the CP 9.2 SHA-256 values. The actual Docker context exclusion probe passed. The sole in-image dataset matched the host fixture hash. Missing Git, raw-data, fixture and generated-artifact HTTP paths returned 404. Earlier layer inventory was reused against the unchanged image.

Docker reported healthy, UID/GID 10001, one published IPv4 loopback port, zero swap, the approved CPU/memory/PID restrictions, read-only root, dropped capabilities, bounded local logging and the transport-aware Uvicorn entry point. The root served compiled HTML. All eleven OpenAPI paths remained present. Both profiles optimized, passed independent required validation, simulated six exploratory cases and returned their verified summaries (1,433 and 1,453 bytes). The Signature full JSON digest matched the approved bytes. Development full JSON returned typed HTTP 500 output_limit. Rollback returned to the cp9.4 label on the same verified artifact and port. Graceful stop, restart and health passed. The cp9.6 local release was left running.

Only scripts/local-release.sh, AGENTS.md, docs/DEPLOYMENT_SPEC.md and this log changed at CP 9.6. Public deployment and native hosted verification remain pending. The lower-resource failure and unconfirmed host eligibility stand. ZERO_COST_CI_CONFIRMED stays disabled. No new scientific or browser regression run was needed. Stop at CP 9.6 owner approval.

## CP 9.6 approved · CP 9.7 integrated local release browser verification awaiting owner approval

The owner approved CP 9.6, including manual acceptance. Docker inspection confirmed that the running container labeled cp9.6 owned 127.0.0.1:5173 and published container port 8000 only on IPv4 loopback. Its image ID matched medequiflow:cp9.6-local at `sha256:004a97b6c03546b74b7352182d5e74a1fcfb72fa8faaf8c4839ec186759e969f`. The release health check passed before and after testing.

**Browser results, 2026-12-10.** The first launch found the previous temporary Chrome executable missing before any page loaded. Restoring the pinned macOS ARM64 Chrome for Testing 158.0.8127.89 in temporary storage allowed the unchanged Playwright suite to run with the explicit release origin and snapshot updates disabled. All six tests passed in 1.2 minutes. All 30 approved macOS pixel comparisons passed at zero difference, and the baseline files matched HEAD. Discovery failure, keyboard recovery, 404 selector refresh, cancellation/retry, System appearance changes, deep links and native 200% zoom passed.

Each profile optimized once per acceptance journey. Validate, simulate and report POSTs carried the exact returned plan_ref including profile, revision cp6.2-v1 and decision digest. Signature reproduced decision digest `f3f6f960b4681e8485fa96f605e231e009740d994a5f0f97dc480179152f5823`; Development reproduced `027a6da05d7e70841ade0fb5607db0dfa5f5dab4c49dc26a66e65b2de8912f8a`. Signature canonical payload SHA-256 was `69928c5df9cb0ba032a527337a5350ccebbfe32a94a443e0d977f1d358f3c316` and its whole-download SHA-256 was `630da3a939591fdee4b30c1684df1f1424f799e5506da84705eded0b624d85de`. Summary sizes were 1,433 and 1,453 bytes respectively.

A supplementary browser check covered all 60 combinations of two profiles, five populated screens, Light/Dim/Dark and 1440/320 CSS-pixel widths. It verified profile identity, theme, visible heading and horizontal fit. Both profiles loaded 12 compiled JS/CSS assets from the release origin. Development exercised all eleven API routes. A preliminary fallback probe left a single scenario selected, correctly receiving HTTP 200. Selecting full-suite explicitly reproduced the expected HTTP 500 output_limit and the retained text download matched the previously verified summary response byte-for-byte.

No application defect was confirmed. Results apply to the local macOS Chrome/ARM64 release path. Public deployment, remote CI and native Linux browser acceptance remain pending. ZERO_COST_CI_CONFIRMED stays disabled. No backend regression rerun, release change or new project dependency. Only AGENTS.md and this log changed at CP 9.7. Stop at owner review. CP 9.8 requires separate authorization.

## CP 9.7 approved · CP 9.8 final technical review awaiting owner disposition

The owner approved the CP 9.7 browser evidence and completed manual acceptance. This review compared the working tree, including all eight untracked files, with merged Phase 8 revision b74e7ea. Only this progress record was edited during CP 9.8.

| Severity | Finding and disposition |
| --- | --- |
| High · release recovery | A Linux ARM64 build with `--no-cache --pull=false` succeeded under the isolated tag `medequiflow:cp98-review-rebuild`. Its runnable manifest was `sha256:61f58543ee9a920c7da15ec56e361e65862ec9d48c66d114161c7df32a171cfe`. The approved runnable manifest is `sha256:04076a35acff1a12be57f49ff2106c5e79f2cf0a2d6848e9189097cd463f3eaa`. Layers 6–9 differed. All 14 compiled frontend files matched by path and SHA-256. Without the approved image in the local store, the launcher's digest check would reject this rebuild. CP 9.6 demonstrated cached reproduction. Retain the original image and keep the identity check. Unconditional source-to-release recovery needs an owner-authorized remedy and a clean recovery test. |
| Medium · CI parity | The CI launch sets 1 GiB RAM but omits the local launcher's `--memory-swap 1g`. A swap-capable runner can therefore exercise a different memory envelope. Align and inspect both limits before using remote smoke results as evidence for the approved configuration. |
| Low · documentation | The deployment specification opens with CP 9.1 approval pending, and AGENTS.md still describes CP 9.7 as awaiting approval. The later checkpoint records and the owner's CP 9.7 acceptance supersede these status lines. Reconcile them at owner disposition. |

**Fresh local verification.** The full locked backend regression ran once (423 passed in 115.95 seconds). All 74 frontend tests, ESLint, strict TypeScript and the production build passed. The Docker context exclusion probe, launcher syntax, actionlint and Git whitespace check passed. The workflow pins all three actions to full SHAs, grants contents-read permission, disables checkout credential persistence, bounds runtime to 25 minutes and cancels superseded runs. A read-only GitHub check confirmed private visibility and a disabled ZERO_COST_CI_CONFIRMED gate.

The original container remained healthy on IPv4 loopback. Live checks confirmed compiled HTML, request ID and nosniff headers, all eleven OpenAPI paths, the published fixture hash, UID/GID 10001, read-only root, dropped capabilities, no-new-privileges, 128 PIDs, one CPU and 1 GiB RAM with zero swap. Inspection and regressions covered the single-process DeliveryProtocol entry point, admission, deadlines, 4 MiB output cap, safe errors and bounded structured events. Docker's local log rotation bounds retention. The final build excludes build tools, offline evaluation inputs and generated evidence from the application payload. Git exclusions covered raw inputs, environment files, keys and generated artifacts. The 14 intended paths contained no recognized private-key, GitHub-token or AWS access-key patterns.

**Evidence retained.** All 14 CP 9.5 observation files matched the approved manifest. Twenty cold/warm journeys at 1 GiB and one CPU reached 380.9 MiB whole-container peak, leaving 62.8% headroom against the 20% requirement. All 113 workers were reaped. The 512 MiB / 0.1 CPU trial had eight HTTP 504s and eight client timeouts. Prior graceful shutdown, restart and same-image rollback evidence applies to the original artifact. The approved CP 9.7 results cover six macOS Chrome tests, 30 unchanged pixel baselines, 60 profile/screen/theme/viewport combinations, error recovery and exact plan-reference continuity. Signature reproduced its canonical payload and download digests. Development retained its verified 1,453-byte summary after full-suite JSON exceeded the delivery limit. The browser suite was not repeated.

Both locks, published development fixture and 30 baseline PNGs matched Phase 8. Read-only checks authenticated the freeze, run, original statistics and both evidence manifests against the Phase 8 record, then checked 200 frozen partition files, 13,625 execution files and 19 original plus 23 revised report deliverables. No experiment was regenerated. Modeled unmet tablets fell 47.04% and stockout days fell 53.33% against no transfer. Expiry improvement was zero against a 20% target. Reported donor-harm trade-offs stand. Clinical effectiveness, global optimality and real dispatch authority are outside these results.

**Recommendation.** Retain the approved local artifact. Hold unconditional technical closure pending owner disposition of clean-build recovery and CI parity. Public hosting, enforceable hosting cost controls, hosted native AMD64/Linux Chrome, other browser engines and physical mobile devices remain unverified. No change to the implementation, remote CI configuration or approved service. Stop at the final owner gate.

**Exact intended Phase 9 commit manifest** (paths relative to repository root; M = modified, A = new, all unstaged):

```text
A .dockerignore
A .github/workflows/ci.yml
M AGENTS.md
A Dockerfile
M backend/medequiflow/api.py
A backend/medequiflow/release.py
A backend/tests/test_release_operations.py
A docs/DEPLOYMENT_SPEC.md
M docs/PROGRESS.md
M frontend/e2e/appearance.ts
M frontend/e2e/workflows.spec.ts
M frontend/playwright.config.ts
A scripts/check-release-context.sh
A scripts/local-release.sh
```

## CP 9.8 findings resolved · final Phase 9 owner approval pending

**High — exact recovery.** The cache-independent ARM64 build resolved the same three pinned base/tool images, had the same five initial layers and runtime configuration, and produced different OCI creation/history and provenance timestamps. In layers 6–9, paths, file contents, types, links, ownership and permissions matched. Modification times changed for 4,575 virtual-environment entries, one backend layer entry, three fixture layer entries and 18 frontend layer entries. The runnable manifest changed independently of the attestation. The original image remains approved. The rebuilt manifest remains outside the launcher's allowlist.

The launcher now restores a checksum-pinned, untagged ARM64 archive. Its private copy is authenticated before Docker import. A readback verified the runnable manifest, config and all nine layer blobs by size and digest. The 104,704,512-byte archive is retained outside Git at `artifacts/phase9/cp98/platform.tar` with SHA-256 `3b18a36bb58a9128a01e41b6a614b4b6fd015d98cd5b7d7c9cdd296fe7d2d586`. The imported standalone image reproduced the exact approved runnable digest `sha256:04076a35acff1a12be57f49ff2106c5e79f2cf0a2d6848e9189097cd463f3eaa`. The deployment specification records the 46-file input fingerprint and the separate owner review required for any new runnable digest.

**Recovery drill.** A corrupt archive failed checksum verification. The launcher rejected the actual cache-independent rebuild. On loopback port 5198 the restored image passed both five-screen browser journeys in 47.6 seconds with the approved macOS Chrome and snapshot updates disabled. Exact plan references carried through validation, simulation and evidence export. Signature reproduced both approved hashes. Development returned output_limit and retained the verified summary download. The drill checked non-root execution, read-only root, dropped capabilities, no-new-privileges, PID and CPU limits, zero swap and the loopback binding. Rollback replaced the isolated drill container, applied the cp9.4 label and passed health. The original port-5173 container retained its ID, approved image, healthy state and zero restarts.

A separate port-5199 assessment exercised the independently built candidate by immutable ID. Both expected decision digests matched, both independent validations passed and both simulations returned six exploratory cases. Signature reproduced its canonical envelope SHA-256. Development reproduced its 1,453-byte summary byte-for-byte after the expected full-suite output_limit. These checks support behavioral equivalence of this candidate. They confer no replacement approval.

**Medium — CI parity.** CI now sets RAM and combined RAM/swap to 1 GiB and asserts the effective Docker memory, swap and CPU settings. Actionlint, shell syntax and the local parity regression passed. Read-only GitHub inspection confirmed ZERO_COST_CI_CONFIRMED remains disabled. No hosted job ran.

**Low — approval records.** AGENTS.md and the deployment specification now record CP 9.7 owner acceptance and the pending final owner gate. Historical results remain in place. This correction touched those two documents, this progress log, the CI workflow, the local launcher and the new recovery regression script.

**Disposition.** No technical blocker remains for the authorized local release. Exact recovery depends on retention of the verified archive. The rehearsal used the existing Docker engine with a separate image identity and container. Independent media and a fresh-host restore were not verified. Public hosting and native remote CI remain unverified. The previous full-suite record is 423 backend and 74 frontend passes. CP 9.7 evidence covers the unchanged UI and 30 visual baselines. Scientific records, locks and fixtures were preserved. No scientific evaluation was repeated. Final Phase 9 owner approval is pending.

**Exact revised Phase 9 commit manifest relative to b74e7ea.** All 15 paths are unstaged.

```text
A .dockerignore
A .github/workflows/ci.yml
M AGENTS.md
A Dockerfile
M backend/medequiflow/api.py
A backend/medequiflow/release.py
A backend/tests/test_release_operations.py
A docs/DEPLOYMENT_SPEC.md
M docs/PROGRESS.md
M frontend/e2e/appearance.ts
M frontend/e2e/workflows.spec.ts
M frontend/playwright.config.ts
A scripts/check-release-context.sh
A scripts/check-release-recovery.sh
A scripts/local-release.sh
```

## Final owner approval · Phase 9 technically complete · Git merge pending

The owner approved CP 9.8 and Phase 9 for the verified local Linux ARM64 release at 1 GiB RAM and one vCPU. All three review findings are resolved. Recorded evidence includes 423 backend and 74 frontend test passes, both five-screen browser journeys, canonical Signature evidence, Development summary fallback, corrupt archive and unauthorized image rejection, isolated rollback and CI resource parity. This approval covers the local release. The independently rebuilt candidate demonstrated behavioral equivalence and produced a different runnable digest. Fresh-host recovery, public deployment and GitHub-hosted CI remain unverified.

| Approved recovery item | Identity |
| --- | --- |
| Local release tag | `medequiflow:cp9.6-local` |
| Original image index | `sha256:004a97b6c03546b74b7352182d5e74a1fcfb72fa8faaf8c4839ec186759e969f` |
| Exact restored ARM64 runnable manifest | `sha256:04076a35acff1a12be57f49ff2106c5e79f2cf0a2d6848e9189097cd463f3eaa` |
| Archive relative to repository root | `artifacts/phase9/cp98/platform.tar` |
| Archive SHA-256 | `3b18a36bb58a9128a01e41b6a614b4b6fd015d98cd5b7d7c9cdd296fe7d2d586` |

Retain the verified archive bytes on separate owner-controlled offline media. Verify the backup against the SHA-256 above. A separate-media copy has not been verified. Git excludes the generated archives. From the repository root, restore the recorded archive with `bash scripts/local-release.sh restore artifacts/phase9/cp98/platform.tar`. The launcher verifies the checksum before import and the approved runnable identity afterward.

At approval recording, the tracked and untracked changes matched the preceding 15-path manifest against b74e7ea. Read-only checks confirmed the archive checksum, both dependency locks, published fixture, frozen partitions, execution files, statistics and scientific evidence bundles. Git exclusions remained effective and the private repository's ZERO_COST_CI_CONFIRMED gate was disabled. No tests, builds or evaluations were rerun. The feature branch awaits commit, PR and merge.

## Phase 9 merged · CP 10.1 submission specification awaiting owner approval

PR #8 merged Phase 9 at `8a89ff8`. Approved local verification comprised 423 backend tests, 74 frontend tests, six container browser tests and 30 macOS visual comparisons. The local ARM64 release, frozen scientific results and recovery limitations retain their Phase 9 disposition. ZERO_COST_CI_CONFIRMED remains disabled.

[The CP 10.1 proposal](SUBMISSION_SPEC.md) specifies the submission narrative, scientific claims, two-profile demonstration, media, judge access and sequential CP 10.2–10.8 gates. Organizer identity, rules, deadline, rubric and permitted access remain open. Changes cover only AGENTS.md, this log and the new specification. Review used existing records. No experiments or tests were rerun and additional expenditure was zero. Stop for owner approval of CP 10.1.

## CP 10.1 approved · CP 10.2 contest verification awaiting owner review

The owner approved the submission specification and selected the GeeksforGeeks × OpenAI Build with Codex month-long contest. The [requirements matrix](COMPETITION_REQUIREMENTS.md) records the official program and prize-contest statements, applicant conditions and questions about participant eligibility, prior work, judging, deadline, portal, evidence and judge access. The published information does not establish MedEquiFlow's contest eligibility. Workshop certificate instructions apply to a separate step.

Documentation changes cover the matrix, submission specification, AGENTS.md and this log. Review used organizer material and existing project records. No form submission, organizer contact, publication, expense or application change occurred. ZERO_COST_CI_CONFIRMED remains disabled. Stop for CP 10.2 owner approval.

## CP 10.2 technically approved · CP 10.3 repository presentation awaiting owner review

The owner approved the competition investigation with eligibility, official deadline, format, rubric and judge access still unresolved. The [root README](../README.md) introduces both synthetic profiles, the five screens, paired outcomes and donor trade-offs, local verification limits, Codex assistance and the approved release commands. The [architecture guide](ARCHITECTURE.md) traces components, stateless decision continuation, independent replay, evidence export and container recovery.

CP 10.3 changes are limited to those two documents, AGENTS.md and this log. Documentation review compared claims with approved results, commands with the release launcher and report generator, and component relationships with implementation. The README embeds an existing approved macOS baseline. Application and browser counts are historical. No tests, builds, experiments or publication were needed. Additional expenditure was zero. ZERO_COST_CI_CONFIRMED remains disabled. Stop for CP 10.3 owner approval.

## CP 10.3 technically approved · CP 10.4 scientific brief awaiting owner approval

The owner approved the README and architecture guide. The [scientific brief](SCIENTIFIC_BRIEF.md) documents all seven strategies, paired targets, donor-harm attribution, the dated seed 9000 shipment, required verification and residual disruption risk. Its presentation index points to existing local evidence-v2 exhibits. Scientific limitations include the synthetic intervention population and post-execution binding of aggregation code.

Changes cover the brief, AGENTS.md and this log. Read-only checks covered the revised manifest identity and its 23 deliverable digests, numerical tables, daily ledgers, exhibit paths and documentation links. No experimental run, evidence regeneration or publication occurred. Additional expenditure was zero. ZERO_COST_CI_CONFIRMED remains disabled. Stop for CP 10.4 owner approval.

## CP 10.4 technically approved · CP 10.5 demonstration awaiting owner approval

The owner approved the scientific brief. The [demo guide and screenshot inventory](DEMO_GUIDE.md) cover five screens on both synthetic profiles. A fresh pinned macOS Chrome session used the existing healthy cp9.6 container on loopback. Image index and ARM64 manifest matched approval. Both decision digests, downstream request references, Signature JSON identities and the retained Development text download matched release evidence. Health passed after capture.

Twelve unedited viewport PNGs reside in the ignored local directory `artifacts/phase10/cp105/`, across Light, Dim and Dark with two mobile views. Visual review covered content, chart and table framing, stale and blocked states, and both export outcomes. Both mobile captures use responsive desktop Chrome emulation. Changes cover AGENTS.md, this log and the demo guide plus ignored images. No build, regression baseline update, scientific rerun, deck, video or publication. Competition conditions remain open. Zero additional expenditure. ZERO_COST_CI_CONFIRMED remains disabled. Stop for CP 10.5 owner approval.

## CP 10.5 approved · CP 10.6 local presentation awaiting owner approval

The owner approved the demo guide and all twelve screenshots technically and visually. The [presentation guide](PRESENTATION_GUIDE.md) maps the twelve-slide judge narrative to eight approved captures, technical documents and frozen evidence. The editable PowerPoint and fixed-layout PDF preview reside under the ignored local directory `artifacts/phase10/cp106/`. Speaker notes include evidence references. The slide count and suggested timing are internal.

Review covered slide renders, screenshot identity, notes, scientific values and release scope. Changes cover the guide, AGENTS.md, this log and the two ignored deliverables. No application, experiment, baseline, publication, dependency or visibility changes. Additional expenditure was zero. ZERO_COST_CI_CONFIRMED remains disabled. Stop before CP 10.7 for owner approval.

## CP 10.6 preliminary technical review accepted · refined deck awaiting final visual approval

The owner accepted the scientific content and requested a focused visual pass. The revised PowerPoint and PDF are under `artifacts/phase10/cp106/refined/`. Original CP 10.6 artifact checksums were preserved. The [presentation guide](PRESENTATION_GUIDE.md) records the two versions and the revised evidence framing. Changes include the cover descriptor, distinct F03 donor and F02 recipient evidence, matched-replay and architecture diagrams, enlarged screenshot excerpts, the proportional 500/200/100 case breakdown and the requested closing message.

Inspection covered all twelve slide renders, notes and source references, the embedded evidence images and the scientific values. The engineering notes describe Codex assistance and checkpoint-based regression verification and review. This pass changed the two documentation records and two ignored presentation artifacts. Additional expenditure was zero. ZERO_COST_CI_CONFIRMED remains disabled. Stop at the CP 10.6 final owner approval gate.

## CP 10.6 finally approved · CP 10.7 draft package awaiting owner review

The owner approved the refined presentation technically and visually. The [video guide](VIDEO_GUIDE.md) supplies two timed scripts, navigation, evidence cues and local recording instructions. The [submission checklist](SUBMISSION_CHECKLIST.md) distinguishes prepared materials, owner recording, organizer requirements and final authorization. Docker checks identified the approved cp9.6 image index, ARM64 manifest and healthy synthetic API on IPv4 loopback. QuickTime Player and macOS Screenshot are available. Actual owner narration, footage, captions, transcript reconciliation and final playback review remain pending.

The ignored CP 10.7 archive contains 26 allowlisted payload files and MANIFEST.sha256, including the approved deck pair, twelve authentic PNGs and four digest-checked scientific tables. Archive readback matched every payload. A companion checksum identifies the ZIP. Changes cover the two new guides, AGENTS.md, this log and local package artifacts. The repository stays private. No submission, experiment regeneration, installation or additional expenditure. ZERO_COST_CI_CONFIRMED stays disabled. Stop at CP 10.7 for owner approval.

## December 16 · CP 10.7 requirements reconciliation awaiting owner review

The organizer now identifies the mandatory public repository, Codex Evidence Pack and live URL or runnable release, plus five criteria totaling 100 points. The owner reports November 29 attendance, giving an expected December 29 deadline under the published one-month rule. December 20 remains the internal target. The organizer link resolved to the supplied form; Google required sign-in (HTTP 401). Exact fields, cutoff and timezone remain unverified. The [audit](COMPETITION_REQUIREMENTS.md) distinguishes organizer-page confirmation from owner-supplied form details and maps all eight lifecycle stages.

Read-only checks covered Git dates and merge history, local session model/effort metadata, CI triggers, archive presence, release and engineering records. The public-repository CI condition can bypass the disabled variable on push/PR; a pre-publication control requires separate approval. The current private ZIP predates this reconciliation. Public clearance, evidence-pack assembly, private eligibility attestation and clean-machine release verification remain pending. The video is supplementary under the published list. Documentation changes cover AGENTS.md, README.md, the requirements, submission spec/checklist, video, demo and presentation guides and this log. No application, lock, experiment, artifact, hosted CI or external publication changes. Zero additional expenditure. Stop for owner review before CP 10.8.

## Competition reconciliation approved · dedicated Codex Evidence Pack awaiting owner review

The [local judge pack](CODEX_EVIDENCE_PACK.md) maps all eight lifecycle stages to the official five-criterion rubric. Its twelve-entry index identifies commits, merged PRs, checkpoint findings, files and project-scoped owner interactions. Specific Phase 9 prompts could be paired with model and effort records. Relevant Phase 10 prompts had a model label and no recorded effort. Earlier settings and contemporaneous model-selection rationales remain unknown. The pack distinguishes local automation and CI implementation from unverified hosted execution.

The seven-page self-contained PDF and separate evidence index are under `artifacts/phase10/codex-evidence-pack/`. Readback checked rubrics, source identifiers, authentic excerpts, scientific evidence and PDF contents. All seven pages were rendered and visually inspected. Changes cover the pack, AGENTS.md, SUBMISSION_CHECKLIST.md and this log, plus the two ignored local deliverables. The prior ZIP retains its original bytes. Public clearance and owner attestations remain pending. Zero additional expenditure. ZERO_COST_CI_CONFIRMED remains disabled. Stop at the dedicated Evidence Pack owner approval gate before CP 10.8.

## December 16, 2026 · Final Evidence Pack supplement

The owner supplied six retrospective declarations covering individual contribution, project start, motivation, model preference, prior work and bounded inclusion permission. See [Owner attestation](OWNER_ATTESTATION.md) and [Evidence Pack](CODEX_EVIDENCE_PACK.md). The private historical inventory binds 22 original frames to SHA-256 digests. Twenty show GPT-6.2-Astra with Medium effort and two show GPT-6-Luna with Medium effort. CP 3.6 has observations of both configurations. Phase 1 and per-turn selection reasoning remain undocumented.

The nine-page PDF, source, index and four sanitized crops are under `artifacts/phase10/codex-evidence-pack/final-owner-review/`; the previous seven-page version remains in `refined/`. All nine pages were rendered and inspected. Third-party rights, eligibility and external distribution remain open. Hosted CI remains unverified and ZERO_COST_CI_CONFIRMED disabled. Await final Evidence Pack owner approval before further checkpoint work.

## December 16, 2026 · Evidence Pack approval and publication audit

After independent PDF inspection, the owner gave the nine-page Evidence Pack final technical, scientific, content and visual approval. Acceptance covers eight lifecycle stages, five judging criteria, the historical model matrix, four sanitized excerpts, six dated attestations, scientific results, presentation and traceability.

The [publication audit](PUBLICATION_AUDIT.md) records local history and metadata exposure, license and notice gaps, public CI conditions, a proposed evidence manifest and an ARM64 release rehearsal. Archive SHA-256 matched the approved value. Direct email exposure in nine commits, external surfaces, binary rights, repository Actions controls and anonymous/fresh-host access remain publication gates. No settings or release artifacts changed. Await publication-clearance owner review before CP 10.8.

## December 16, 2026 · Publication remediation owner gate

The owner approved the publication audit investigation only. Dryad and DataCite confirm version 9 and CC0-1.0. Three local hashes matched Dryad. The archive and package inspection produced a component inventory, private frontend notice collation, unapplied MIT proposal and candidate file manifest. GitHub readback found Actions enabled, no repository opt-in and two skipped jobs. No remote settings changed. Direct-email consent, binary notices and source obligations, public derivatives and access rehearsal remain open. See the [remediation findings](PUBLICATION_AUDIT.md). Await owner approval. CP 10.8 remains unopened.

## December 16, 2026 · Source-build release preparation

The owner approved remediation, accepted direct-email exposure in existing history, authorized MIT for original source, and withheld the prebuilt archive from distribution. Actions permissions returned disabled and the repository opt-in variable was absent. No remote change was made.

New verification used git archive of 8a89ff8 in an empty temporary context with the existing Docker builder. Thirteen steps reused cache. The native Linux ARM64 build exported runnable manifest 61f58543ee9a920c7da15ec56e361e65862ec9d48c66d114161c7df32a171cfe. Loopback 5178 returned synthetic API v1 health. The Docker limits were 1073741824 bytes memory and memory-plus-swap, 1000000000 NanoCPUs, and cgroup memory.swap.max was zero. The standard macOS visual guard encountered Chrome 159 instead of its pinned 158. In a temporary test copy only visualMatrix calls were omitted. Both full functional browser journeys passed in 40.4 seconds, including forecast for Development, optimize, independent validation, scenario replay, Signature canonical export and the 1,453-byte Development summary recovered after the JSON limit. Both approved decision digests matched. The isolated container stopped gracefully and the approved local container remained healthy. No baseline, experiment or application source changed.

Native AMD64, clean-engine download, fresh-host installation, Windows operation and anonymous cloning remain unverified. Earlier AMD64 tests used emulation. The original scientific and engineering results are historical. Final source-clearance review remains separate from any publication authority.

## December 16, 2026 · Final source-license readback

The root MIT license now carries the exact owner-confirmed attribution. Source notices and the file manifest were reconciled. Read-only GitHub checks reconfirmed repository-wide Actions disabled and no ZERO_COST_CI_CONFIRMED repository variable. Clearance reuses the successful clean-context ARM64 source build and two functional journeys above, including Signature canonical JSON and Development summary recovery. Fresh-host operation, native AMD64 and anonymous access remain unverified. The approved recovery image stays private. Final owner approval is pending.

## CP 10.8 · Submission preparation

Final publication clearance received owner technical approval. The owner verified eight mandatory form fields including one Evidence Pack file up to 10 MB. Video, slides and standalone scientific report are supplementary. A nine-page submission edition preserves the original scientific results and distinguishes two timestamped token observations from total project usage. The proposed first source release is v1.0.0. The 11-path source commit excludes generated evidence and the prebuilt archive. Source build verification is historical; no new experiments or container builds were performed. Local and remote tag checks found no tags, Actions disabled and the opt-in absent. Release, public visibility, anonymous checks, organizer eligibility and submission remain pending. Stop at CP 10.8 owner approval.

## CP 10.8 · Final owner approval

Following independent content, scientific, privacy and visual inspection, the owner approved CP 10.8 technically and for content subject to three status corrections. The submission edition now identifies the intended v1.0.0 documentation, verified repository-wide Actions disablement and absent CI opt-in, and the successful isolated ARM64 source build and both functional journeys. The exact-image recovery record and access limitations remain explicit. The nine-page PDF, editable source, companion index, ZIP and checksums were reconciled. Stop at the Git publication gate. No external delivery is authorized.
