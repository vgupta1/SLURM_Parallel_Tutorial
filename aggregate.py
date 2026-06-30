#!/usr/bin/env python3
"""Combine the per-task result files into one table.

Each array task wrote outputs/result_<index>.csv. After the job finishes, run
this to glue them into outputs/combined.csv and print a quick summary.

This step is optional and intentionally problem-specific: it assumes the format
experiment.py wrote (one-row CSVs with these columns). If your experiment saves
something else, adapt this script to match -- it's a template, not a fixed tool.
"""

import csv
import glob
from collections import defaultdict

paths = sorted(glob.glob("outputs/result_*.csv"))
if not paths:
    raise SystemExit("No result files found in outputs/. Did the job run?")

rows = []
for p in paths:
    with open(p, newline="") as f:
        rows.extend(csv.DictReader(f))

with open("outputs/combined.csv", "w", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
print(f"Combined {len(rows)} files -> outputs/combined.csv\n")

# Quick summary: mean absolute error per sample size.
by_n = defaultdict(list)
for r in rows:
    by_n[int(r["n_samples"])].append(float(r["abs_error"]))

print(f"{'n_samples':>12} {'trials':>8} {'mean_abs_err':>14}")
for n in sorted(by_n):
    errs = by_n[n]
    print(f"{n:>12} {len(errs):>8} {sum(errs) / len(errs):>14.6f}")
