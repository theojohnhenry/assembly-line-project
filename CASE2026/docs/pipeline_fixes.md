# Pipeline fixes and restart: what changed and why

*December 2026*

This note explains the problems found in the experiment code and data, what was changed, and what it means for our results. It assumes no prior knowledge of the code.

---

## 1. Background: what the code does

### The problem in plain words

An **assembly line** is a row of **stations**. A product moves from station to station, and at each one some **tasks** are done (e.g. "mount the bracket", "tighten the screws"). Each task has:

- an **execution time** (how long it takes),
- an **ergonomic value** (how physically demanding it is),
- an **area**: `external` or `internal`, i.e. which side of the product it's done on,
- **predecessors**: tasks that must be done before it, at the same station or an earlier one.

Every station has a **cycle time (CT)**: the time available before the product moves on. A station can have **one or two workers**. With two workers, one takes the external tasks and the other takes the internal tasks, since two people can't work on the same side without getting in each other's way.

**Balancing** means deciding which station each task goes to and how many workers each station gets, so that:

- every task fits within the cycle time,
- the order of tasks (precedence) is respected,
- workload and ergonomic strain are spread as evenly as possible between workers.

**Rebalancing** is what happens when the cycle time changes, for example because demand goes up. The line has to be reorganised for the new cycle time (`CT_reb`). Our paper's point is that this should be done **without needlessly breaking up task groupings** that already work. That's the "configuration preservation" part, measured by **MSF** (Mean Similarity Factor). MSF = 1 means the relevant tasks that used to share a station still share one.

### The three-step pipeline

```
1. instance_extention.py      Scholl benchmark files  ->  data/generated_extended_instances/
                              (adds ergonomics + area; done once by Martina, we don't rerun it)

2. run_balancing.py           extended instances + Scholl_parameters.xlsx
                              ->  results/<experiment>/balancing/
                              builds the "old line" that we later rebalance

3. run_rebalancing.py         balanced lines + CT_reb from the xlsx
                              ->  results/<experiment>/rebalancing_CV=..._alpha=.../
                              the actual experiment
```

`Scholl_parameters.xlsx` has one row per benchmark instance:
- `CT` is the old cycle time and `CT_reb` the new one.
- `st1`, `st2` and `st3` are three line lengths (numbers of stations) to test. They correspond to **run1, run2, run3**.

All run settings (which instances, which runs, time limits, variability, alpha) live in `CASE2026/scr/scripts/experiment.toml`.

### The stochastic part (chance constraints)

In reality, task times vary from one product to the next. The model treats each task time as uncertain, with standard deviation

  σ = CV × execution time

where **CV** (coefficient of variation) says how much times vary. Instead of only requiring "total time ≤ CT", we require that the station is overloaded **at most a fraction α of the time** (α = 0.15 means 85 % reliability). Mathematically this becomes:

  total time + z_α × √(sum of variances) ≤ CT

where z_α is a number from the normal distribution (1.04 for α = 0.15, 1.64 for α = 0.05). In practice: **every station needs a safety margin on top of its expected workload**, and the margin grows with CV and with stricter α.

---

## 2. What was changed

### Change 1: Internal-area variance used the wrong tasks (bug fix)

**File:** `run_rebalancing.py`

The variance of the internal side of a station (`Vint`) was calculated from the **external** tasks (`area == 0`) instead of the internal ones (`area == 1`). The line was a copy of the `Vext` line where the 0 hadn't been changed to 1.

**Effect:** the safety margin for internal-side workers was based on the wrong tasks. It could be too small or too large, depending on the station. All stochastic results produced before this fix are affected.

### Change 2: Missing package and broken requirements file

**File:** `requirements.txt`

- `run_rebalancing.py` uses `scipy` (to compute z_α), but it wasn't listed, so a fresh install couldn't run rebalancing. **Added.**
- The file was saved in UTF-16 encoding, which some tools can't read. **Converted to normal UTF-8.**

### Change 3: Rebalancing now reads balancing output directly

**File:** `experiment.toml`

Balancing wrote its output to `results/.../balancing/`, but rebalancing read from a different folder (`data/balanced_instances/`). Files had to be copied over by hand, which made it easy to run rebalancing on old or wrong files. The rebalancing input now points straight at the balancing output folder.

> If you change `output` under `[folders]`, also change `input` under `[rebalancing]` so they match.

### Change 4: Old data archived and experiment restarted from scratch

**Moved to:** `archive/old/`

The set of balanced lines we inherited (`data/balanced_instances/`, 32 files) had problems:

1. **LUTZ2 had two files labelled "run1"**: `LUTZ2_run1_S37_…` (correct, st1 = 37) and `LUTZ2_run1_S40_…`. 40 isn't one of LUTZ2's line lengths (37 / 41 / 45). That's why **LUTZ2 ran twice even with `runs = [1]`**.
2. **Five more files don't match the spreadsheet.** Their station count differs from what the xlsx says for that run:

   | File | Stations in file | xlsx says |
   |---|---|---|
   | ARC83_run3_S20_W21 | 20 | 21 |
   | MUKHERJE_run3_S23_W25 | 23 | 25 |
   | SAWYER30_run3_S13_W14 | 13 | 14 |
   | WARNECKE_run3_S19_W21 | 19 | 21 |
   | WEE-MAG_run3_S32_W32 | 32 | 30 |

   In most of these, the *worker* count equals the xlsx station count. That suggests they were made with a different version of the code or settings, which we don't have.
3. **The set was incomplete.** Most instances only had run1 and/or run3, so "run all runs" silently ran fewer cases than expected.

We couldn't trust that set, so everything built on it was moved to `archive/old/` (nothing was deleted):

- `archive/old/data/balanced_instances/`: Martina's balanced lines
- `archive/old/results/results_rebalancing_K20 … MSFpruned_K100/`: Martina's deterministic results
- `archive/old/results/stochastic_exp1/` and `archive/old/scripts/…`: the first stochastic runs and test folders, built from the same balanced lines and before Change 1

**The inputs were checked and are fine.** All 22 files in `data/generated_extended_instances/` were checked:

- the expected columns are present and nothing is missing,
- task counts match the xlsx,
- times and ergonomic values are positive and area labels are valid,
- all predecessors exist and there are no circular dependencies,
- every task fits within CT.

Martina's balanced lines were also confirmed to use exactly this task data. These files stay where they are and are the starting point for the new run.

**Balancing is rerun from these clean inputs.** Every new balanced file now matches the xlsx automatically.

### Change 5: Gurobi version and how the square root is written

**Files:** `requirements.txt` (gurobipy 13.0.2 → **14.0.0**) and `run_rebalancing.py` (capacity constraints)

The chance constraint contains a square root: `W + z·√V ≤ CT`. Gurobi treats square roots as "nonlinear", and how it handles them depends on the version:

| Gurobi version | Square root written directly in the constraint (old code) | Square root through a helper variable (new code) |
|---|---|---|
| 12.x, 13.x (we had 13.0.2 pinned) | **Error**: every rebalancing solve fails | Works |
| 14.0 | Accepted, **but not enforced correctly** | Works |

On Gurobi 13, every rebalancing run failed with *"Nonlinear constraints must take the form y = f(x)"*. Klara's code worked on her machine because she most likely had Gurobi 14.

We then upgraded to Gurobi 14 and tested further. It runs, but **it returns solutions that break the constraint**. Example: MERTENS, run1. Gurobi reported an "optimal" solution where one worker needs 7.27 time units with a cycle time of 7 (Gurobi's own violation measure: 0.27). Such a solution looks valid in the results file, but it doesn't meet the reliability requirement.

**The fix (same model, written differently):** for every station we add helper variables that hold the standard deviation, `SD = √V`, and use those in the capacity constraints:

```python
# before
m.addConstr(W[s] + z_alpha * nlfunc.sqrt(V[s]) <= cycle_time * (2 - u[s]))

# after
m.addConstr(SD[s] == nlfunc.sqrt(V[s]))              # helper: SD = sqrt(V)
m.addConstr(W[s] + z_alpha * SD[s] <= cycle_time * (2 - u[s]))
```

The same is done for the external and internal areas. The model is mathematically identical; Gurobi just handles it correctly in this form.

**Checked:** the same MERTENS case is now correctly reported as infeasible. In a test run (BOWMAN8, JAESCHKE, MERTENS, MITCHELL), every solution marked OK was rechecked independently from the output files: each station's load plus safety margin is within the cycle time.

**Everyone needs to reinstall:** `pip install -r requirements.txt`. Gurobi 14 works with our academic license.

---

## 3. Important finding: many instances can't be solved at current settings

With the stochastic model, **some instances are infeasible before any rebalancing happens**. The reason is that a single task, together with its own safety margin, is already longer than the new cycle time `CT_reb`. Such a task fits in no station, whatever we do.

Example: MERTENS has a task of 6 time units and `CT_reb = 7`. With CV = 0.205 and α = 0.15:

  6 + 1.04 × (0.205 × 6) = 7.28 > 7 → impossible

With the current settings (`variability_level = "low"` gives CV ≈ 0.205, and α = 0.15):

| | Instances |
|---|---|
| **Infeasible (one task too long)** (11 of 21) | ARC83, BUXEY, JACKSON, KILBRID, LUTZ1, LUTZ3, MANSOOR, MERTENS, MUKHERJE, ROSZIEG, SAWYER30 |
| **Can be feasible** (10 of 21) | BOWMAN8, GUNTHER, HAHN, HESKIA, JAESCHKE, LUTZ2, MITCHELL, TONGE70, WARNECKE, WEE-MAG |

With α = 0.05, HESKIA and LUTZ2 also become impossible. Higher CV (`"high"`) will make it worse.

The old results didn't show this, partly because of the Gurobi problem in Change 5.

**This needs a group decision.** Options include reporting these as infeasible (which is itself a result), or choosing CV/α ranges, or `CT_reb` values, where the instances stay solvable. We should agree before running the full experiment.

---

## 4. About the reported issues

| Issue | Status |
|---|---|
| "Empty `runs = []` doesn't run all runs" | The setting works: with the clean data, an empty list ran run1, run2 and run3 for every instance. It looked broken because the old balanced set was missing most run2/run3 files (Change 4). |
| "LUTZ2 ran twice with `runs = [1]`" | Caused by the duplicate LUTZ2 run1 file. Fixed by Change 4. |
| "Run all variability/alpha combinations automatically" | Not done yet. Next on the list. |

---

## 5. How to run from now on

```bash
pip install -r requirements.txt          # gets gurobipy 14 and scipy

# edit CASE2026/scr/scripts/experiment.toml (instances, runs, CV level, alpha, time limits)

python CASE2026/scr/scripts/run_balancing.py      # always first
python CASE2026/scr/scripts/run_rebalancing.py
```

- Always run balancing before rebalancing. Rebalancing stops with "Input folder not found" if there's no balancing output.
- Check `rebalancing_batch_summary.csv` after a run. The script finishes normally even if every case fails; failures appear as `FAIL` rows with an error message.
- "infeasible for all W" in the summary can mean two things: Gurobi **proved** no solution exists, or it **ran out of time** before finding one. The scripts report both the same way. On large instances with short time limits, increase `time_limit_try` before concluding that a case is infeasible.
- Gurobi allows 2 sessions at a time on our license, so keep `processes = 2`.
