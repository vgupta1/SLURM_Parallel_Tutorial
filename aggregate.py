#!/usr/bin/env python3
"""Combine the many per-task result files into one table.

Each parallel task wrote its own one-row CSV (so they never collided).  Once
the array job has finished, the "reduce" step is just: glob those files and
concatenate them.  This script also prints a small per-sample-size summary so
you can see the Monte Carlo error shrink as the sample count grows.

Usage:
    python aggregate.py <run_id>      # e.g. the SLURM_ARRAY_JOB_ID
    python aggregate.py local         # if you ran it off-cluster

Writes outputs/<run_id>/combined.csv and prints a summary to stdout.
Pure standard library -- no pandas required.
"""

import csv
import glob
import os
import sys
from collections import defaultdict


def main():
    if len(sys.argv) < 2:
        raise SystemExit("Usage: python aggregate.py <run_id>   (e.g. 'local')")
    run_id = sys.argv[1]

    run_dir = os.path.join("outputs", run_id)
    paths = sorted(glob.glob(os.path.join(run_dir, "task*.csv")))
    if not paths:
        raise SystemExit(f"No task*.csv files found in {run_dir}/")

    # --- gather every task's row ---
    rows = []
    for p in paths:
        with open(p, newline="") as f:
            rows.extend(csv.DictReader(f))

    # --- write the combined table ---
    combined_path = os.path.join(run_dir, "combined.csv")
    fieldnames = list(rows[0].keys())
    with open(combined_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    print(f"Combined {len(rows)} task files -> {combined_path}\n")

    # --- summarize: mean absolute error per sample size ---
    by_n = defaultdict(list)
    for r in rows:
        by_n[int(r["n_samples"])].append(float(r["abs_error"]))

    print(f"{'n_samples':>12} {'trials':>8} {'mean_abs_err':>14}")
    print("-" * 36)
    for n in sorted(by_n):
        errs = by_n[n]
        print(f"{n:>12} {len(errs):>8} {sum(errs) / len(errs):>14.6f}")


if __name__ == "__main__":
    main()
