#!/bin/bash
# SLURM array job: run experiment.py once per setting, all in parallel.
# Submit with:  sbatch run_experiment.sh

#SBATCH --job-name=montecarlo_pi
# --array sets the task ids (0-99 = one per setting, must match the list length).
# REQUIRED: the %20 caps how many run AT ONCE. Always set a cap -- the cluster is
# shared, so don't grab every free node. 20 simultaneous tasks is plenty here.
#SBATCH --array=0-99%20
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem-per-cpu=1GB
#SBATCH --time=00:10:00
#SBATCH --output=outputs/slurmlogs/%x_%A_%a.out
#SBATCH --error=outputs/slurmlogs/%x_%A_%a.err

mkdir -p outputs/slurmlogs

# Set up Python. On CARC, load it with the module system:
module purge
module load python/3.11.14

# Run THIS task's experiment. SLURM fills in $SLURM_ARRAY_TASK_ID (0..99).
python3 experiment.py "${SLURM_ARRAY_TASK_ID}"
