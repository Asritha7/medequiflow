# CP 4.5 · Preliminary optimization benchmark

**December 1–7 signature result.** ContinuityProof computed 40 tablets from A and 120 from B. Both arrival cases met demand with the donors above or at reserve at every close. Nearest-first exhausted part of A's reserve. Largest-surplus-first left a one-day gap when B arrived late. On the published development fixture both heuristics matched the full optimizer's service, waste, cost and shipment quantity.

## Matched outcomes

Each row uses one day-zero allocation across both cases. Paired entries give **normal / delayed** for the signature and **base / assumed stress** for development. Unmet and expiry are tablets, service is the lowest weekly served/demand fraction among positive-demand facility–SKU pairs in that case, and cost is in minor units per consolidated directed trip.

| Fixture and strategy | Unmet | Worst service | Expiry | Trip cost | Units / lines |
|---|---:|---:|---:|---:|---:|
| Signature · no redistribution | 160 / 160 | 3/7 / 3/7 | 0 / 0 | 0 | 0 / 0 |
| Nearest donor | 0 / 0 | 1 / 1 | 0 / 0 | 100 | 160 / 1 |
| Largest surplus | 0 / 40 | 1 / 6/7 | 0 / 0 | 100 | 160 / 1 |
| Primary-only CP-SAT | 0 / 0 | 1 / 1 | 0 / 0 | 200 | 160 / 2 |
| Full ContinuityProof | 0 / 0 | 1 / 1 | 0 / 0 | 200 | 160 / 2 |
| Development · no redistribution | 22 / 57 | 23/42 / 23/56 | 128 / 124 | 0 | 0 / 0 |
| Nearest donor | 0 / 0 | 1 / 1 | 128 / 124 | 200 | 57 / 2 |
| Largest surplus | 0 / 0 | 1 / 1 | 128 / 124 | 200 | 57 / 2 |
| Primary-only CP-SAT | 0 / 0 | 1 / 1 | 128 / 124 | 200 | 96 / 4 |
| Full ContinuityProof | 0 / 0 | 1 / 1 | 128 / 124 | 200 | 57 / 2 |

**Daily donor check.** In both signature cases, nearest-first dispatched 160 from A. Its seven daily closing reserve shortfalls were **0, 0, 0, 0, 0, 18, 60**. A met its own demand but violated the 100-tablet reserve on December 6 and 7. Largest-surplus-first dispatched 160 from B. Its 40 unmet tablets were all at R on December 4 in the delayed case. Both solvers independently chose the same 40/120 allocation. All other dispatched donor–SKU pairs had zero daily reserve shortfall and zero donor unmet demand across these runs. No redistribution has no dispatching donor.

**Development lines.** F03 supplied F01 with S01 and F12 with S19. The heuristics used 33 and 24 units respectively, both from lots ending in -0. Primary-only used 27 + 6 units for F01 and 5 + 58 for F12, in lot order -0, -1. Full used 33 and 24 from lots ending in -1. Its final tie-break minimizes the earlier sorted line after service, waste, cost, quantities and line count are fixed. Both destinations have only F03 as an available inbound source in this fixture.

## Inputs, strategies and checks

- The signature uses a development snapshot copy scoped to F02 (R), F03 (A) and F04 (B), one exact SKU, opening stocks 120/500/700 and donor reserves of 100. The authored loads are R 40/day, A 43/day for six days then 42, and B 50/day. Dispatch is December 1. A arrives December 2, B December 4 or 5, before consumption. Each trip costs 100. The benchmark passes these authored vectors to the shared screen before baseline projection. They are demonstration inputs, separate from forecast estimates and evaluation targets.
- Development uses seed 1000, all 240 facility–SKU pairs, the current-history forecast policy and its base and 1.30 stress cases. Every strategy sees the same screened physical lines, dates, delays and opening quantities for a fixture. The no-transfer and heuristic rows use the same site-local FEFO projection as the solver's fixed-allocation check.
- The heuristics visit recipients in facility/SKU order and try to cover their largest weekly baseline deficit across cases. Nearest-first ranks by base arrival. Largest-surplus-first ranks by the smallest no-transfer final usable stock minus reserve across cases. Source ID, expiry and batch ID break ties. Both decrement shared physical opening stock. The surplus is a ranking statistic. Neither heuristic caps dispatch at a jointly protected quantity or reoptimizes for arrival timing. The nearest-first reserve breach is retained in the comparison.
- Both solver variants use one worker, seed 25, equal case weights and a shared five-second planning budget. Primary-only proved its single objective on both fixtures. Full proved all eight signature stages and all ten development stages, including canonical allocation variables, in each of three fresh processes. Completed full runs returned identical allocations. Every returned stage value matched its locked value, including tie-breaks. Primary-only also repeated its allocation here, but does not resolve ties. JSON records raw statuses, bounds, lock mismatches and unfinished stages for interrupted runs; only complete canonical results earn the lexicographic-optimal flag.
- At scale 10,000, unmet and expiry round up **per SKU and case** and service rounds down per positive-demand pair. For the signature, the no-transfer unmet score is 2 × ceil(10,000 × 160/930) = 3,442 and its worst-service score is floor(10,000 × 3/7) = 4,285. Largest-first's delayed deficit contributes 431 points. Both solvers returned (unmet, service, expiry) = (0, 10,000, 0). On development both returned (0, 10,000, 1,996) against (1,076, 4,107, 1,996) at baseline. Locks guarantee zero degradation in integer points; distinct exact fractions can share a bin. The raw fractions and exact improvement guards remain relevant.

## Three-run resource ranges

Ranges are minimum–maximum across three sequential runs per row on macOS 27.2.1 arm64, Python 3.12.16 and OR-Tools 9.15.6755. All times are milliseconds. RSS is peak process MiB sampled after scoring.

| Fixture · strategy | Screen | Model build | Solver | Planning total | Whole process | Peak RSS |
|---|---:|---:|---:|---:|---:|---:|
| signature · none | 0.65–0.68 | — | — | 0.65–0.68 | 389.06–563.24 | 143.09–143.22 |
| signature · nearest | 0.65–0.66 | — | — | 1.07–1.10 | 394.16–395.99 | 143.14–143.19 |
| signature · largest | 0.66–0.67 | — | — | 1.09–1.11 | 391.42–398.33 | 143.16–143.25 |
| signature · primary | 0.66–0.66 | 1.86–3.36 | 5.02–18.28 | 8.82–23.84 | 407.48–418.31 | 147.52–147.61 |
| signature · full | 0.67–0.70 | 1.95–2.06 | 14.79–15.88 | 25.62–26.68 | 421.07–425.40 | 147.80–147.86 |
| development · none | 101.60–104.02 | — | — | 101.78–104.16 | 462.99–470.63 | 172.03–172.17 |
| development · nearest | 103.94–104.34 | — | — | 105.10–105.60 | 466.99–474.57 | 172.06–172.08 |
| development · largest | 99.74–101.93 | — | — | 100.82–103.15 | 467.70–469.14 | 172.12–172.36 |
| development · primary | 102.58–108.55 | 3.08–3.29 | 20.57–20.78 | 131.74–138.04 | 497.12–503.50 | 172.08–172.20 |
| development · full | 101.84–102.72 | 4.35–4.46 | 97.62–99.22 | 235.10–236.29 | 597.95–602.66 | 172.02–172.08 |

Planning total starts at candidate generation and ends when the strategy returns its local outcomes. Signature screening uses the prepared authored vectors. Development screening includes field/cross-record validation and forecast recomputation. Model build covers the constraint and objective expressions. Solver time sums the stage solve calls. Planning total also includes settings, locks, incumbent checking and result construction. Whole-process time includes interpreter startup, imports, fixture load/preparation and JSON output. RSS includes those costs and is process-wide. Three runs give an observed range only.

## Reproduce

Run from the repository root with the existing locked environment. Each JSON line identifies the snapshot hash, case outcomes, objectives, transfers, solver stages and resource observations.

```sh
cd backend
.venv/bin/python - <<'PYTHON'
import itertools
import json
import subprocess
import sys
import time

for fixture, strategy in itertools.product(("signature", "development"),
                                          ("none", "nearest", "largest", "primary", "full")):
    canonical = None
    for repeat in range(1, 4):
        start = time.perf_counter()
        raw = subprocess.check_output([sys.executable, "-m", "scripts.benchmark_optimization",
                                      fixture, strategy], timeout=60)
        seconds = time.perf_counter() - start
        row = json.loads(raw)
        if row["complete"]:
            assert not row["incomplete"] and not row["locks_mismatched"]
            assert canonical is None or canonical == row["allocations"]
            canonical = row["allocations"]
        print(json.dumps(dict(row, repeat=repeat, process_s=seconds)), flush=True)
PYTHON
```

These synthetic results cover two planning inputs. The benchmark reuses local FEFO projections and the solver’s own checking path. Independent network replay, held-out performance and clinical effectiveness remain unassessed.

## CP 4.6 targeted verification

One fresh full-solver process per fixture reproduced the signature split (40/120) and development allocation (33/24). All eight signature locks and ten development locks matched the returned plan, and every completed stage serialized its bound as an integer equal to its exact objective. Signature planning took 27.34 ms with 143.14 MiB peak RSS. Development planning took 238.69 ms with 166.20 MiB peak RSS. These single observations are separate from the CP 4.5 ranges. Interrupted stages can report a JSON null bound as specified in the optimization contract.
