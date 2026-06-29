# Embarrassingly Parallel Experiments with SLURM

A tiny, dependency-free template for running a grid of independent experiments
on a SLURM cluster — one job, one array, hundreds of tasks, zero coordination.

The example "experiment" estimates π by Monte Carlo so you can run the whole
thing on a laptop with nothing but Python 3. Swap in your own numerical code
and the scaffolding stays exactly the same.

---

## The idea in one paragraph

An *embarrassingly parallel* job is one where the pieces never need to talk to
each other. If you're running the same code over many configurations — a sweep
over sample sizes, random seeds, hyperparameters, datasets — each run is fully
independent. SLURM's **array jobs** are built for exactly this: you submit
*once*, and SLURM launches *N* copies of your script, handing each copy a
different integer (`$SLURM_ARRAY_TASK_ID`). The only trick you need is a
deterministic way to turn that integer into "which experiment am I?". That's
the whole paradigm.

---

## The three-step pattern

Every script in this repo follows the same shape:

1. **Build the grid (identically in every task).**
   Each task rebuilds the *same* ordered list of configurations. This function
   is pure — given the source code it always produces the same list in the same
   order — so `grid[k]` means the same thing in every parallel process.

   ```python
   for n_samples, trial in product([1_000, 10_000, 100_000, 1_000_000], range(25)):
       grid.append({"n_samples": n_samples, "trial": trial})
   # 4 x 25 = 100 configurations
   ```

2. **Select my config by index.**
   The task id is just an index into that list. This single line is what turns
   "the same script run 100 times" into "100 different experiments".

   ```python
   config = grid[task_id]      # task_id == $SLURM_ARRAY_TASK_ID
   ```

3. **Run and save to a uniquely named file.**
   Do the work for that one config and write the result to a filename that
   encodes the task id and config. No two tasks share a config or a filename,
   so they never touch each other — no locks, no shared state, no
   communication. After the array finishes, a separate "reduce" step globs the
   files back together.

---

## Files

| File | Role |
|------|------|
| `experiment.py` | The worker. Steps 1–3 above for one task. **Edit `run_experiment()` to plug in your own code.** |
| `run_experiment.sh` | The SLURM array batch file. Declares `--array=0-99` and passes `$SLURM_ARRAY_TASK_ID` to `experiment.py`. |
| `aggregate.py` | The reduce step. Globs every per-task CSV into `combined.csv` and prints a summary. |
| `run_local.sh` | Runs the whole grid sequentially on your machine to test before submitting. |

---

## Quickstart (no cluster needed)

```bash
bash run_local.sh
```

This loops task ids 0–99 through `experiment.py`, then aggregates. You should
see the mean absolute error shrink as the sample count grows:

```
   n_samples   trials   mean_abs_err
------------------------------------
        1000       25       0.047779
       10000       25       0.017266
      100000       25       0.004506
     1000000       25       0.001040
```

You can also run a single task by hand to see what one array task does:

```bash
python3 experiment.py 0      # runs config #0, writes outputs/local/task00000_*.csv
```

---

## Running it on SLURM

```bash
sbatch run_experiment.sh           # submit the whole array at once
squeue --me                        # watch the tasks run
python3 aggregate.py <ARRAY_JOB_ID># after it finishes, combine results
```

`<ARRAY_JOB_ID>` is the number SLURM prints on submission (the shared
`SLURM_ARRAY_JOB_ID`). All tasks from one submission write into
`outputs/<ARRAY_JOB_ID>/`, which keeps separate submissions from mixing.

### Throttling concurrency

Append `%N` to the array range to cap how many tasks run at once — handy when
each task needs a scarce resource (a solver license, lots of memory):

```bash
#SBATCH --array=0-99%20            # at most 20 tasks running simultaneously
```

---

## Adapting it to your own experiment

1. **Change the grid.** Edit `build_grid()` in `experiment.py` to sweep your
   axes (datasets, seeds, hyperparameters, ...).
2. **Update the array size.** Set `--array=0-<len(grid)-1>` in
   `run_experiment.sh` (and `N_TASKS` in `run_local.sh`) to match. The script
   bounds-checks the id and exits loudly if they disagree.
3. **Replace `run_experiment()`** with your real numerical code. Keep returning
   a small dict of results.
4. **Set up the environment** in `run_experiment.sh` (`module load ...`,
   `conda activate ...`, etc.).
5. **Adjust the save format** if you need more than a one-row CSV (e.g. save a
   model checkpoint alongside the metrics, as larger projects do).

---

## Two conventions worth keeping

- **Seed from the config, not the clock.** Deriving the RNG seed from the
  configuration (`random.Random((n_samples, trial))`) makes every task exactly
  reproducible and ties a given seed to a given experiment, no matter when it
  was scheduled.
- **Group outputs by run id.** Writing into `outputs/<run_id>/` (using
  `SLURM_ARRAY_JOB_ID`, falling back to `local` off-cluster) means one
  submission's results live together and a re-run never clobbers an old one.

---

## Beyond one array: chained jobs

A common extension is a two-stage pipeline where stage B depends on stage A's
output (e.g. train baselines, then warm-start from those checkpoints). The
pattern is the same — each stage is its own array job — with two additions:
submit B with a dependency so it waits for A, and pass A's job id into B so it
can find the right files.

```bash
A=$(sbatch --parsable submit_baselines.sh)        # capture stage-A array job id
sbatch --dependency=afterok:$A \
       --export=BASELINE_RUN_ID=$A submit_warmstart.sh
```
