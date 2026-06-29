#!/bin/bash
# ===========================================================================
# LOCAL DRY-RUN  --  the same paradigm without a cluster
# ===========================================================================
# Run the whole grid sequentially on your laptop to test before submitting to
# SLURM.  This just loops the task ids that the array job would have spread
# across nodes.  (`&` + `wait` would parallelize across local cores; we keep it
# serial here for clear, ordered output.)
#
# Usage:  bash run_local.sh
# ---------------------------------------------------------------------------
set -euo pipefail

N_TASKS=100   # must match len(grid) in experiment.py and --array in run_experiment.sh

for task_id in $(seq 0 $((N_TASKS - 1))); do
    python3 experiment.py "${task_id}"
done

# Reduce step: combine the per-task files written under outputs/local/.
python3 aggregate.py local
