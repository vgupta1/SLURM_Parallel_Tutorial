#!/usr/bin/env python3
"""Run a single experiment from an embarrassingly parallel sweep.

SLURM launches one copy of this script per array task and passes that task's
index as the first command-line argument. The index decides which experimental
setting this copy runs.
"""

import csv
import math
import os
import random
import sys


# Step 1: run one experiment ------------------------------------------------
# this is the code that you'd write/depends on your research
def run_experiment(setting):
    """Estimate pi by Monte Carlo for a single setting. Returns a results dict."""
    rng = random.Random(setting["seed"])
    inside = 0
    for _ in range(setting["n_samples"]):
        x, y = rng.random(), rng.random()
        if x * x + y * y <= 1.0:
            inside += 1
    pi_estimate = 4.0 * inside / setting["n_samples"]
    return {"pi_estimate": pi_estimate, "abs_error": abs(pi_estimate - math.pi)}


# Step 2: list every setting, in a fixed order ------------------------------
# this depends on what parameters you want to sweep over
def all_settings():
    """All experimental settings. Position i is what array task i will run."""
    settings = []
    for n_samples in [1_000, 10_000, 100_000, 1_000_000]:
        for seed in range(25):
            settings.append({"n_samples": n_samples, "seed": seed})
    return settings  # 4 x 25 = 100 settings


if __name__ == "__main__":
    index = int(sys.argv[1])           # SLURM passes $SLURM_ARRAY_TASK_ID here
    setting = all_settings()[index]    # this task's experiment

    results = run_experiment(setting)

    # Save to a uniquely named file so tasks never overwrite each other.
    os.makedirs("outputs", exist_ok=True)
    row = {"index": index, **setting, **results}
    with open(f"outputs/result_{index:04d}.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(row))
        writer.writeheader()
        writer.writerow(row)

    print(f"[task {index}] {setting} -> pi ~ {results['pi_estimate']:.5f}")
