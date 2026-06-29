#!/bin/bash
# ===========================================================================
# SLURM ARRAY JOB TEMPLATE  --  embarrassingly parallel experiments
# ===========================================================================
# Submit with:   sbatch run_experiment.sh
#
# `--array=0-99` tells SLURM to launch 100 INDEPENDENT copies of this script,
# each with a different value of the environment variable $SLURM_ARRAY_TASK_ID
# (0, 1, 2, ... 99).  We do almost nothing here except hand that integer to the
# Python script, which uses it to pick exactly one experiment configuration.
#
# IMPORTANT: the array upper bound must match the size of the grid built in
# experiment.py.  Here the grid is 4 sample-sizes x 25 trials = 100 configs,
# so the valid task ids are 0..99  ->  --array=0-99.
# ---------------------------------------------------------------------------

#SBATCH --job-name=montecarlo_pi
#SBATCH --array=0-99              # one task per config; MUST match len(grid)
#SBATCH --ntasks=1               # each task is a single process...
#SBATCH --cpus-per-task=1        # ...on a single CPU (this toy is serial)
#SBATCH --mem-per-cpu=1GB
#SBATCH --time=00:10:00
#SBATCH --output=outputs/slurmlogs/%x_%A_%a.out   # %x=job-name %A=array-job-id %a=task-id
#SBATCH --error=outputs/slurmlogs/%x_%A_%a.err

# Optional: throttle how many tasks run at once by appending %N to --array,
# e.g.  #SBATCH --array=0-99%20   runs at most 20 tasks simultaneously.
# Useful when each task needs a scarce resource (a license, lots of memory).

set -euo pipefail

# Make sure the log directory exists (SLURM will not create it for you).
mkdir -p outputs/slurmlogs

# --- Environment setup -----------------------------------------------------
# Replace these with whatever your cluster needs: `module load ...`,
# `conda activate ...`, `source venv/bin/activate`, etc.  The toy example has
# no dependencies, so plain `python3` is enough.
#
#   module purge
#   module load python/3.11
#   conda activate myenv

# --- The one line that matters ---------------------------------------------
# Pass this task's index to the script.  Everything else (which config to run,
# where to save) is decided inside experiment.py from this single integer.
python3 experiment.py "${SLURM_ARRAY_TASK_ID}"
