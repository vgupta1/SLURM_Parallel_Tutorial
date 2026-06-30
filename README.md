# Running Embarrassingly Parallel Jobs on SLURM (QuickStart Guide)

An embarrassingly parallel job is one where you rerun an experiment a few
hundred times, but the individual runs never need to "talk" to one another.
Examples include sweeping over sample sizes, random seeds, hyperparameters, or
datasets.

This repo shows you a cheap, easy way to run those jobs on a cluster instead of
babysitting your laptop overnight.

Note: this is **one** way to do it, not the only way or the fanciest way — but
it's simple. I'm writing it for my students using **USC CARC**, but nothing here
is USC-specific; if you've got access to any SLURM cluster, this works.

> 🙏 Big thanks to **[Michael Huang](https://mh3166.github.io/)**, who first
> showed me this trick. I've been using it ever since.

---

## TL;DR

A SLURM cluster lets you request **many machines at once** and put them all to
work simultaneously. That's perfect for an embarrassingly parallel job: because
the runs are independent, nothing stops them from happening at the same time on
different machines.

The payoff is speed. Say you need to run an experiment 1,000 times (one per
random seed). On your laptop you'd run them one after another. On the cluster,
if you request 100 machines, 100 runs happen at once — so the whole sweep
finishes roughly **100× faster**.

SLURM makes this easy with **array jobs**. You write your experiment once and
submit it once; SLURM launches as many copies as you ask for and hands each copy
a different index number (0, 1, 2, …). All you have to do is make each copy use
its index to run a different experiment. The rest of this guide is how.

---

## Quick Start

Five steps. The first three are writing code; the last two are running it.

**Step 1 — Write a function that runs one experiment.** It takes a single
*setting* — the specific combination of knobs for one run — and returns the
results. In our example a setting is the pair `(n_samples, seed)`. This function
is the only part that's specific to your research; everything else is reusable
boilerplate.

**Step 2 — In `__main__`, turn an index into a setting.** Make a list of every
setting you want to try, in a fixed order. Read an index from the command line,
grab `settings[index]`, run Step 1 on it, and save the result to its own file.
SLURM gives each copy a different index, so copy #7 always runs setting #7.

**Step 3 — Write the batch file.** This is the short script you hand to SLURM. It
says how many copies to run (`--array=0-99`), what resources each one needs, how
to set up Python, and then calls `python experiment.py $SLURM_ARRAY_TASK_ID` so
each copy receives its index.

**Step 4 — Submit it.** Run `sbatch run_experiment.sh`. SLURM queues every copy
and runs as many at once as the cluster can spare. Watch them with `squeue --me`.

**Step 5 — Collect the results (optional, but usually what you want).** Every
copy wrote its own file. Once the job finishes, glue them into one tidy table
with `python aggregate.py` — a single, smaller file that's easy to download and
analyze on your laptop. How you aggregate depends on how Step 2 wrote the results
out, so treat `aggregate.py` as a starting point to adapt to your own problem.

---

## Example

Here's each step using the toy experiment in this repo: estimating π by throwing
random darts at a square and counting how many land inside the quarter-circle.
(Why π? It needs zero dependencies and the answer is one you already know, so
it's easy to tell when it's working.)

### Step 1 — the experiment

A setting here is the pair `(n_samples, seed)` — how many darts to throw and
which random seed to use. We store it as a small dict so the two fields stay
named. `run_experiment` takes one such setting and returns its results:

```python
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
```

For your own project, this is the function you replace.

### Step 2 — index → setting

List every setting in a fixed order, then let the command-line index pick one:

```python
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
```

The list has 100 settings, so the valid indices are 0–99. Writing to
`result_<index>.csv` guarantees no two tasks touch the same file.

### Step 3 — the batch file

`run_experiment.sh` tells SLURM to run the script 100 times:

```bash
#SBATCH --job-name=montecarlo_pi
#SBATCH --array=0-99%20         # 100 tasks (0-99); at most 20 running at once
#SBATCH --cpus-per-task=1
#SBATCH --mem-per-cpu=1GB
#SBATCH --time=00:10:00

module purge
module load python/3.11.14     # CARC's module system; adjust for your cluster

python3 experiment.py "${SLURM_ARRAY_TASK_ID}"
```

The `0-99` part defines the 100 task ids; the last line passes each task its
index. **Always set the `%N` cap** (here `%20`): it limits how many tasks run
*at the same time*. The cluster is shared, so grabbing every free node is bad
etiquette — and a runaway job can hog resources from your whole lab. Twenty at a
time still finishes this sweep quickly. Raise or lower it to taste, but don't
drop it.

### Step 4 — submit and watch

Log in to CARC, copy the code over, and submit:

```bash
ssh your_username@discovery.usc.edu
scp -r SLURM_Parallel_Tutorial your_username@discovery.usc.edu:~/   # or git clone

sbatch run_experiment.sh     # prints a job ID like "Submitted batch job 1234567"
squeue --me                  # watch your tasks; when the list is empty, you're done
```

### Step 5 — collect the results

Each task left its own file in `outputs/`. This step is **optional** — those
per-task files already contain everything — but it's almost always what you want
to do *on the cluster* before downloading. Combining them gives you one tidy
file that's small and easy to analyze locally (make plots for your paper, run
stats, etc.):

```bash
python3 aggregate.py
```

You'll get `outputs/combined.csv` plus a summary showing the π estimate getting
more accurate as the dart count grows:

```
   n_samples   trials   mean_abs_err
------------------------------------
        1000       25       0.047779
       10000       25       0.017266
      100000       25       0.004506
     1000000       25       0.001040
```

Note that `aggregate.py` is tied to how Step 2 saved its results — here, one-row
CSVs with these particular columns. If your experiment writes out something
different (more columns, nested JSON, saved model files, multiple rows per task),
your aggregation will look different too. Treat this script as a template to
adapt, not a fixed tool; what "combining" means is specific to your research
problem.

Why aggregate *before* downloading? A real sweep can leave thousands of result
files (and they're often large), so copying the whole `outputs/` folder back to
your laptop takes a bit more finesse — see
[Downloading your experimental results](#downloading-your-experimental-results-from-the-slurm-cluster)
below. A single combined file sidesteps all that when you only need the summary.

That's the whole loop. Swap your experiment into Step 1, update the settings in
Step 2, match the `--array` count in Step 3, and you're running your own sweep.

---

## One habit worth keeping

**Seed your randomness from the setting, not the clock.** Notice Step 1 does
`random.Random(setting["seed"])`. That makes every task reproducible: if task 7
looks weird, you can rerun exactly task 7 and get the same numbers. Seeding from
the current time makes that impossible.

---

## A few SLURM commands you'll actually use

You can drive everything from the terminal once you're logged in. These four
cover almost all of day-to-day use:

- **`sbatch run_experiment.sh`** — submit your batch file. Prints a job ID
  (e.g. `Submitted batch job 1234567`) that names the whole array.
- **`squeue --me`** — show your queued and running jobs. When your jobs
  disappear from this list, they're done. (`squeue -j 1234567` shows just one.)
- **`scancel 1234567`** — cancel a job. Use `scancel 1234567_3` to kill just
  task 3 of the array, or `scancel -u your_username` to cancel everything of
  yours.
- **`sacct -j 1234567`** — after the fact, see whether each task finished
  cleanly (`COMPLETED`) or died (`FAILED`, `TIMEOUT`, `OUT_OF_MEMORY`).

### Learn more (USC CARC)

CARC's own docs go deeper and are worth a bookmark:

- [Running Jobs](https://www.carc.usc.edu/user-guides/hpc-systems/using-our-hpc-systems/running-jobs) — start here if SLURM is new to you.
- [Slurm Cheatsheet](https://www.carc.usc.edu/user-guides/hpc-systems/using-our-hpc-systems/slurm-cheatsheet) — a compact command reference.
- [Slurm Job Script Templates](https://www.carc.usc.edu/user-guides/hpc-systems/using-our-hpc-systems/slurm-templates) — example batch files for common setups.
- [Getting Started with Discovery](https://www.carc.usc.edu/user-guides/hpc-systems/discovery/getting-started-discovery) — logging in and finding your way around.

---

## Downloading your experimental results from the SLURM cluster

🚧 **Under construction. Check back soon.**
