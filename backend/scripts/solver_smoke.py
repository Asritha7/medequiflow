"""CP 2.5 synthetic CP-SAT compatibility probe. Run one case per process."""

import argparse
import platform
from random import Random
import resource
import sys
from time import perf_counter

import ortools
from ortools.sat.python import cp_model


SEED = 25
LIMIT_SECONDS = 5


def build_workload(model):
    rng = Random(SEED)
    allocations = []
    for site in range(12):
        by_sku = [[] for _ in range(20)]
        for day in range(7):
            daily = []
            for sku, week in enumerate(by_sku):
                units = model.new_int_var(0, rng.randint(4, 9), f"x_{site}_{sku}_{day}")
                daily.append(units)
                week.append(units)
            model.add(sum(daily) <= 70)
            allocations.extend(daily)
        for week in by_sku:
            model.add(sum(week) <= 28)
    model.maximize(sum(allocations))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=("allocation", "infeasible", "workload"))
    case = parser.parse_args().case
    start = perf_counter()
    model = cp_model.CpModel()
    if case == "workload":
        build_workload(model)
    else:
        a = model.new_int_var(0, 3, "a")
        b = model.new_int_var(0, 4, "b")
        model.add(a + b == (5 if case == "allocation" else 8))
        model.maximize(2 * a + b)

    solver = cp_model.CpSolver()
    solver.parameters.num_search_workers = 1
    solver.parameters.random_seed = SEED
    solver.parameters.max_time_in_seconds = LIMIT_SECONDS
    status = solver.solve(model)
    elapsed = perf_counter() - start
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    # Darwin reports bytes and Linux reports KiB.
    peak_mib = peak / (1024**2 if sys.platform == "darwin" else 1024)
    print(f"{case}: Python {platform.python_version()}, OR-Tools {ortools.__version__}, "
          f"status={solver.status_name(status)}, build+solve={elapsed:.4f}s, "
          f"solve={solver.wall_time:.4f}s, peak_rss={peak_mib:.2f} MiB")
    expected = cp_model.INFEASIBLE if case == "infeasible" else cp_model.OPTIMAL
    if status != expected:
        raise SystemExit("unexpected solver status")
    if case == "allocation" and (solver.value(a), solver.value(b)) != (3, 2):
        raise SystemExit("unexpected integer allocation")
    if case == "workload" and solver.objective_value != 12 * 7 * 70:
        raise SystemExit("workload missed its attainable capacity bound")


if __name__ == "__main__":
    main()
