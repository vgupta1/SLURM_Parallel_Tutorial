#!/usr/bin/env python3
"""Run ONE experiment from an embarrassingly-parallel grid.

This script is launched once per array task by SLURM (see run_experiment.sh).
SLURM sets the environment variable SLURM_ARRAY_TASK_ID to a different integer
for every task in the array, and the batch file passes that integer to this
script as argv[1].

The whole paradigm lives in three deterministic steps:

  1. BUILD THE GRID.  Every task rebuilds the *exact same* list of experiment
     configurations, in the *exact same order*.  Nothing here depends on the
     task id, so every process agrees on what "config #k" means.

  2. SELECT MY CONFIG.  The task id is just an index into that list:
         config = GRID[task_id]
     That single line is what turns "the same script, run N times" into
     "N different experiments".

  3. RUN AND SAVE.  Do the actual work for that one config and write the result
     to a UNIQUELY NAMED file.  Because no two tasks share a config or a
     filename, the tasks never touch each other -- that is what makes the job
     "embarrassingly parallel": no locks, no shared state, no communication.

The toy "experiment" below estimates pi by Monte Carlo so the script has zero
dependencies and runs anywhere.  Replace `run_experiment()` with your real
numerical code; the scaffolding around it stays the same.
"""

import csv
import math
import os
import random
import sys
import time
from itertools import product


# ----------------------------------------------------------------------------
# 1. BUILD THE GRID
# ----------------------------------------------------------------------------
def build_grid():
    """Return the full list of experiment configs, identical for every task.

    We sweep two axes -- the number of Monte Carlo samples and a trial/seed
    index -- and flatten them into a single ordered list.  `itertools.product`
    makes the nesting explicit; you could equally write nested for-loops, as
    the repo's real experiments do.

    The KEY INVARIANT: this function is pure.  Given the same source code it
    always returns the same list in the same order, so `GRID[k]` means the same
    thing in every one of the parallel processes.
    """
    n_samples_axis = [1_000, 10_000, 100_000, 1_000_000]
    trial_axis = list(range(25))  # 25 independent repeats per sample size

    grid = []
    for n_samples, trial in product(n_samples_axis, trial_axis):
        grid.append({"n_samples": n_samples, "trial": trial})
    return grid


# ----------------------------------------------------------------------------
# 3. THE ACTUAL WORK (swap this out for your real code)
# ----------------------------------------------------------------------------
def run_experiment(config):
    """Estimate pi via Monte Carlo for one configuration.

    Note how the random seed is DERIVED FROM THE CONFIG, not from the clock.
    This makes each task reproducible and ties a seed to a config rather than
    to whenever the task happened to be scheduled.
    """
    n_samples = config["n_samples"]
    trial = config["trial"]

    # Seed deterministically from the config so reruns reproduce exactly.
    rng = random.Random((n_samples, trial))

    inside = 0
    for _ in range(n_samples):
        x, y = rng.random(), rng.random()
        if x * x + y * y <= 1.0:
            inside += 1

    pi_estimate = 4.0 * inside / n_samples
    abs_error = abs(pi_estimate - math.pi)
    return {"pi_estimate": pi_estimate, "abs_error": abs_error}


def main():
    if len(sys.argv) < 2:
        raise SystemExit(
            "Usage: python experiment.py <task_id>\n"
            "       (SLURM passes $SLURM_ARRAY_TASK_ID here automatically.)"
        )
    task_id = int(sys.argv[1])

    grid = build_grid()
    if not (0 <= task_id < len(grid)):
        raise SystemExit(
            f"task_id {task_id} is out of range; grid has {len(grid)} configs "
            f"(valid ids 0..{len(grid) - 1}). Check your --array range."
        )

    # ----- 2. SELECT MY CONFIG -----
    config = grid[task_id]

    # Group all tasks from one submission under a single run directory.
    # SLURM_ARRAY_JOB_ID is shared by every task in the array; locally we fall
    # back to "local" so the script also runs off-cluster.
    run_id = os.environ.get("SLURM_ARRAY_JOB_ID", "local")
    out_dir = os.path.join("outputs", run_id)
    os.makedirs(out_dir, exist_ok=True)

    print(
        f"[task {task_id}] run_id={run_id} "
        f"n_samples={config['n_samples']} trial={config['trial']}",
        flush=True,
    )

    t0 = time.time()
    result = run_experiment(config)
    elapsed = time.time() - t0

    # ----- 3. SAVE TO A UNIQUELY NAMED FILE -----
    # The filename encodes the task id and the config so tasks never collide
    # and so the aggregation step can recover the metadata from the rows.
    row = {
        "task_id": task_id,
        "n_samples": config["n_samples"],
        "trial": config["trial"],
        "pi_estimate": result["pi_estimate"],
        "abs_error": result["abs_error"],
        "elapsed_sec": round(elapsed, 4),
    }
    out_path = os.path.join(
        out_dir,
        f"task{task_id:05d}_n{config['n_samples']}_trial{config['trial']}.csv",
    )
    with open(out_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(row.keys()))
        writer.writeheader()
        writer.writerow(row)

    print(f"[task {task_id}] wrote {out_path}", flush=True)


if __name__ == "__main__":
    main()
