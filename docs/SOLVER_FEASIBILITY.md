# CP 2.5 solver compatibility

Google OR-Tools 9.15.6755 passed the three CP-SAT probes locally on macOS arm64 with CPython 3.12.16. OR-Tools supplies the native CP-SAT solver and was the only direct dependency added. Each solve used one worker, seed 25 and a five-second solver time limit.

| Probe, in execution order | Verified result | Solver wall time (s) | Build + solve (s) | Whole process (s) | Peak process RSS (MiB) |
| --- | --- | ---: | ---: | ---: | ---: |
| Small allocation, first process after install | OPTIMAL, allocation (3, 2) | 0.0063 | 0.0097 | 26.25 | 112.47 |
| Infeasible allocation | INFEASIBLE | 0.0006 | 0.0012 | 0.37 | 94.56 |
| Bounded synthetic workload | OPTIMAL, objective 5,880 | 0.0141 | 0.0235 | 0.34 | 102.75 |
| Small allocation, repeat process | OPTIMAL, allocation (3, 2) | 0.0008 | 0.0014 | 0.32 | 96.92 |

The small probe assigns five synthetic units between two bins with capacities three and four, maximizing twice the first allocation plus the second. Requiring eight units makes the same capacities infeasible. The workload creates 1,680 integer variables across 12 sites, 20 SKU labels and seven days. A seeded generator sets variable upper bounds from four to nine. The 324 constraints cap each site-day at 70 and each site-SKU week at 28. The daily caps bound the objective at 5,880. Assigning four units to ten SKUs and three to the other ten each day attains it. The script checks solver status and the known solution or objective.

Each row used a separate Python process. Solver wall time comes from CP-SAT. Build + solve starts after imports. Whole-process elapsed time comes from the operating system. Peak RSS is the process high-water mark sampled immediately after the solve, including imports and native allocations. The first process spent most of its elapsed time outside model building and solving. The cause was not measured. The solver time limit applies only to the solve.

## Resource limits and hosting

The largest observed peak, 112.47 MiB, is below the product specification's provisional 512 MB memory budget. These local runs omit CPU throttling, API overhead, fixture loading, concurrency, batch constraints, multi-scenario optimization and replay. They establish local compatibility. Hosted memory use and the three-second demo target remain unverified. An idle free web service can also incur a platform wake-up delay before Python starts. [Render free-service lifecycle](https://render.com/docs/free#spinning-down-on-idle)

## Reproduce

From `backend/` on macOS or Linux, run each probe in a fresh process. Inputs are constructed in memory, independently of the published and held-out datasets.

```sh
uv sync --locked
/usr/bin/time -p .venv/bin/python scripts/solver_smoke.py allocation
/usr/bin/time -p .venv/bin/python scripts/solver_smoke.py infeasible
/usr/bin/time -p .venv/bin/python scripts/solver_smoke.py workload
.venv/bin/python -m pytest -q
```

Locked synchronization succeeded and all 44 foundation tests passed in 2.16 seconds.
