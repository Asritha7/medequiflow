# MedEquiFlow — progress

Date: 2026-11-30. Phase 1 approved by user, including ContinuityProof as signature innovation. Specification v1.0 frozen; changes require justification and user approval.

Completed: research, preliminary competitor analysis, problem definition, product naming (not trademark clearance), data strategy, safety boundaries, bounded algorithm specification, evaluation method, cost strategy and ContinuityProof refinement. Phase 1 Git gate not applicable (pre-repository).

## Phase 2 — active

- [x] CP2.1 Local environment and allowance verified. Completion confirmed by the project owner.
- [x] CP2.2 Repository and foundation checkpoint confirmed complete by the project owner. The Python backend lockfile was created and exercised in CP2.4.
- [x] CP2.3 Monthly research audit completed. See [DATA_PROVENANCE.md](DATA_PROVENANCE.md) for provenance, structural and chronological checks, and usage limitations.
- [x] CP2.4 Strict data models, independent cross-record validator, seeded development fixture, eight scenario overlays, data dictionary and focused acceptance tests implemented. Approved and closed after 44 passing foundation tests.
- [x] CP2.5 Foundation regressions and local CP-SAT compatibility probes complete. Approved by the project owner.
- [ ] CP2.6 Final review complete. The SKU exclusion blocker is resolved. CP2.6 is ready for project owner approval.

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
- Phase 2 closure pending pull request verification and merge.
- Additional expenditure: INR 0 reported.
- Phase 3 implementation not started.
