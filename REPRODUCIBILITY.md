# Reproducibility

This file records what is needed to reproduce every study in this repository. Everything below is taken from the repository:
- the criteria files and their git history;
- the `criteria_commit` and `code_commit` fields stored in every results file;
- the run logs in `logs/`;
- PROVENANCE.md and the reports.

Anything the repository does not record is marked **unknown**.

Repository: `RedWing-Duck/AF-BB`, branch `claude/af-bb-setup-provenance-2lc5bz`.

## 1. Studies

Each criteria file was first committed, and then amended once, both before any real run, only to disclose a timing-only smoke test.
The **results record the second (final) criteria commit**, which is the version in force for the run.

| study | report | criteria file | criteria commits (first → final, as recorded in results) | code module | code commit(s) recorded in results | CNN seed(s) | trial seed(s) | trials per condition |
|---|---|---|---|---|---|---|---|---|
| Phase A: confirm agreement fusion | `REPORT_AGREE_CONFIRM.md` | `criteria/agree_confirm.yaml` | `e4286e6` → **`6dbd4fa`** | `usecases/agree.py` (calls `usecases/tof_twosensor.py`) | `24bfed8` (all 3 seeds) | 20262001, 20262002, 20262003 | 20262101, 20262102, 20262103 | 3 × 300 = 900 |
| Phase B: black box, first pass | `FIRST_PASS_BLACKBOX.md` | `criteria/agree_blackbox.yaml` | `1ea98a9` → **`1e4480e`** | `usecases/blackbox.py` | `74c0d22` (all 7 conditions) | 20262201 | 20262301 | 300 |
| Phase B2: corrected black box | `REPORT_BLACKBOX.md` | `criteria/agree_blackbox2.yaml` | `e28dd23` → **`e7719d2`** | `usecases/blackbox2.py` (calls `blackbox.py`) | `066a549` (19 of 21 files); `2758ca4` (seeds 1 and 2, `two_faults`); see §6 | 20262401, 20262402, 20262403 | 20262501, 20262502, 20262503 | 3 × 300 = 900 |
| Phase C: arbiter and compute gate, first pass | `FIRST_PASS_GATE.md` | `criteria/agree_gate.yaml` | `90132c7` → **`ee3c50f`** | `usecases/gate.py` | `7f5b863` (all 7 conditions) | 20262601 | 20262701 | 300 |
| Phase C2: gate with warped reuse, first pass | `FIRST_PASS_GATE2.md` | `criteria/agree_gate2.yaml` | `25332f4` → **`ef72b27`** | `usecases/gate2.py` (calls `gate.py`) | `558317f` (all 6 conditions) | 20262801 | 20262901 | 300 |
| Arbiter confirmation | `REPORT_ARBITER.md` | `criteria/arbiter_confirm.yaml` | `33113a8` → **`8ca9128`** | `usecases/arbiter.py` (calls `gate.py`, `blackbox2.py`) | `edd6bbf` (16 of 18 files); `8eebd86` (seeds 1 and 2, `two_faults`); see §6 | 20263001, 20263002, 20263003 | 20263101, 20263102, 20263103 | 3 × 300 = 900 |
| Arbiter region-size sensitivity | `REPORT_REGION.md` | `criteria/arbiter_region.yaml` | `7f4a805` → **`52c83bc`** | `usecases/region.py` | `629606b` (all 18 files); calibration `52c83bc` (`results/region_calibration.json`) | 20263001–3 (reused from the arbiter confirmation, by instruction) | 20263101–3 (reused) | 3 × 300 = 900 |
| Fault-management cycle | `REPORT_FDI.md` | `criteria/fdi_cycle.yaml` | `8d2276a` → **`8e4f8a9`** | `usecases/fdi.py` | `47c8bb2` (all 27 files); calibration `8e4f8a9` (`results/fdi_calibration.json`) | 20263001–3 (reused, by instruction) | 20263101–3 (reused) | 3 × 300 = 900 |
| Arbiter parameter sweep | `REPORT_SWEEP.md` | `criteria/arbiter_sweep.yaml` | `8c8b90b` → **`6874d3b`** | `usecases/sweep.py` | Part 1: `ca15bff` (all 24 files); calibration `6874d3b` (`results/sweep_part1_calibration.json`). Part 2 not run (no knob changed) | Part 1: 20263001–3 (reused, by instruction); Part 2 (pre-registered, not run): 20263201–3 | Part 1: 20263101–3 (reused); Part 2: 20263301–3 (not run) | 3 × 300 = 900 |
| Perfection test | `REPORT_PERFECTION.md` | `criteria/perfection.yaml` | `21afd45` → **`b865fde`** | `usecases/perfection.py` (calls `gate.py`, `fdi.py`, `blackbox2.py`, `blackbox.py`, `region.py`) | `21ec1f7` (all 24 files); calibration `83ad8a3` (`results/perfection_calibration.json`) | 20263201, 20263202, 20263203 (the fresh seeds pre-registered for sweep Part 2) | 20263301, 20263302, 20263303 | 3 × 300 = 900 |
| Premium-sensor comparison | `REPORT_PREMIUM.md` | `criteria/premium.yaml` | `06e3245` → **`eeb3c5f`** | `usecases/premium.py` (calls `gate.py`, `blackbox.py`, `region.py`) | `c77ba35` (all 39 files); calibration `a96d35a` (`results/premium_calibration.json`); characterisation `7d2e913` (`results/premium_characterisation.json`) | 20263401, 20263402, 20263403 | 20263501, 20263502, 20263503 | 3 × 300 = 900 |
| Premium + arbiter hybrid | `REPORT_HYBRID.md` | `criteria/premium_arbiter.yaml` | `3920260` → **`bbab965`** | `usecases/hybrid.py` (calls `premium.py` and what it uses) | `eae6410` (all 39 files); calibration `bbab965` (`results/hybrid_calibration.json`) | none used (the premium study's 20263401–3 listed, no CNN arm) | 20263501–3 (reused from the premium study, by instruction) | 3 × 300 = 900 |
| Hybrid follow-up, arms 6–9 | `REPORT_HYBRID_B.md` | `criteria/premium_arbiter_b.yaml` | `30cb729` → **`5f8f2a0`** | `usecases/hybrid_b.py` (calls `hybrid.py`, `premium.py` and what they use) | `f311432` (all 39 files); calibration `5f8f2a0` (`results/hybrid_b_calibration.json`) | none used | 20263501–3 (reused, by instruction); P3 from [trial seed, chunk start, 7] | 3 × 300 = 900 |
| Validity output vs voting | `REPORT_VALIDITY.md` | `criteria/validity.yaml` | `76a662c` → **`48f15b8`** | `usecases/validity.py` (calls `hybrid_b.py`, `hybrid.py`, `premium.py` and what they use) | `565169a` (all 39 files); calibration `48f15b8`; plot-layout-only commit `91891d8` after the run | none used | 20263501–3 (reused, by instruction) | 3 × 300 = 900 |
| Mixed sensor types | `REPORT_MIXED.md` | `criteria/mixed.yaml` | `f9e2979` → **`2789b65`** (amendment 1: 0.15 px sensitivity, before the run) | `usecases/mixed.py` (calls `validity.py`, `premium.py` and what they use) | `5e19d57` (all 45 files); calibration `2789b65`; plot-layout-only commit `deeeebf` after the run | none used | 20263501–3 (reused, by instruction); stereo from [trial seed, chunk start, 11] | 3 × 300 = 900 |

**Phase C and C2 runs:** there was one process per condition group, and each process recalibrated independently. The calibration
is deterministic (seed 31), so every process gets the same thresholds.

**Region, FDI, sweep, perfection and premium studies:**
- **Calibration:** a separate `--calibrate` step, run once and committed as `results/*_calibration.json` before the runs. The runners
  check that it was made under the same criteria commit and identical `usecases/` and `harness/` content.
- **Code commits:** each run process takes a job list (`--jobs seed:condition,...`) and reads the code commit once, at its start, so all
  runs of each of these studies record a single code commit.
- **Arbiter reproduction:** in each of these studies the frozen arbiter arm reproduced the arbiter confirmation's per-trial results
  exactly: 18/18 files (region), 18/18 (FDI), 24/24 (sweep; intermittent_A and recovery checked against the FDI study's arbiter arm).
  The perfection test uses fresh seeds, so there is nothing to compare per trial. Its arbiter arm is an independent replication
  with its own pass/fail check (REPORT_PERFECTION.md). The premium study runs on a 30 Hz clock with thresholds from the frozen
  procedure re-run on that clock, so it has no per-trial comparison either.

**Calibration:** every study derives its thresholds with a frozen procedure on healthy data (seed 31, 200 trials), stated in its
criteria file. The Phase C, C2 and arbiter-confirmation thresholds come from the same function (`gate.calibrate`). The values are
stored in the results (`thresholds`).

**Other seeds used in the studies:**
- the CNN training seeds above, each passed to `tof_followup.train_cnn`;
- the bootstrap seed 1 (`tof_twosensor.boot_ratio`, 1000 resamples);
- the calibration seed 31;
- the moving-obstacle variants, drawn from `trial seed + 11`.

**Weights files:** the trained weights for every CNN above are committed as `models/tof_fu_cnn_s<seed>.pt`.

| weights | commit |
|---|---|
| 20262001–3 | `24bfed8` |
| 20262201 | `74c0d22` |
| 20262401–3 | `066a549` |
| 20262601 | `7f5b863` |
| 20262801 | `558317f` |
| 20263001–3 | `edd6bbf` |
| 20263201–3 | `83ad8a3` (training logs `logs/train_cnn_2026320*.log`) |
| 20263401–3 | `a96d35a` (training logs `logs/train_cnn_2026340*.log`) |

## 2. Environment

| item | value | source |
|---|---|---|
| Python | 3.11.15 | PROVENANCE.md |
| torch | 2.14.0 (the PyPI wheel, reported as `2.14.0+cu130`); run on CPU, no GPU was available | PROVENANCE.md; `torch.cuda.is_available()` is False in the environment where this file was written |
| numpy | 2.4.6 | PROVENANCE.md |
| scipy | 1.17.1 | PROVENANCE.md |
| matplotlib | 3.11.2 | PROVENANCE.md |
| pytest | 9.1.1 | PROVENANCE.md |
| pyyaml | **not recorded in the repository** (6.0.1 in the environment where this file was written) | — |
| torch threads | the runners set `torch.set_num_threads(1)` | `usecases/agree.py`, `blackbox.py`, `blackbox2.py`, `gate.py`, `gate2.py`, `arbiter.py` |
| threads used for CNN training | **unknown** (not recorded in the repository) | — |
| hardware | **not recorded in the repository or in the results.** The environment where this file was written: a cloud container with 4 vCPUs (Intel Xeon, 2.10 GHz), 15 GB RAM, Linux 6.18, no GPU. The runs were made in the same session, but the repository does not record the hardware they ran on. | — |

The precision-relay source repository has no requirements file, so the package versions its original runs used are unknown
(PROVENANCE.md).

Install:

```
pip install torch==2.14.0 numpy==2.4.6 scipy==1.17.1 matplotlib==3.11.2 pytest==9.1.1 pyyaml
python3 -m pytest -q harness/tests          # 32 tests; all passed at the last commit
```

### 2.1 Machine checks

| date | machine | package versions | check | result |
|---|---|---|---|---|
| 2026-09-29 | cloud container, 4 vCPUs Intel Xeon @ 2.80 GHz (Cascade Lake, AVX-512), 15 GB RAM, Linux 6.18, KVM, no GPU; all compute on CPU | Python 3.11.15, numpy 2.4.6, scipy 1.17.1, torch 2.14.0+cu130 (CPU), matplotlib 3.11.2, pyyaml 6.0.1: the pinned versions above | perfection test (criteria `b865fde`, committed CNNs and calibration), first 50 trials (one chunk) of silent_A seed 0 and healthy seed 1, via `perfection.run_condition`, compared per trial with `results/perfection_seed0_silent_A.json` and `perfection_seed1_healthy.json` (the files `results/RESULTS.md` section 10 summarises) | **bit-exact**: 30 of 30 per-trial arrays in each condition (every arm's SSE, edge, interior and onset rows, and the pixel counts) equal; 57-58 s per 50-trial condition |

This is a different CPU from the one noted above (2.10 GHz), with the same package versions; the check shows the results do
not depend on it.

### 2.2 Peak memory per process (Studies S, F, E; before any full run)

Measured on the machine in 2.1 (children's peak resident memory, `resource.getrusage(RUSAGE_CHILDREN).ru_maxrss`, one
Python process per row; code 8bd4a4e unless stated). An earlier exit 137 (a killed process) coincided with 8 parallel
processes plus the test suite; it was most likely an out-of-memory kill, so every run of these studies is limited to 4
parallel processes (4 x at most about 1.1 GB, of 15.7 GB).

| process | peak resident memory | wall time |
|---|---|---|
| `sonar_witness --calibrate` (all 5 settings) | 751 MB | 9.4 min |
| `four_tof --calibrate` (4 settings x 2 layouts; code fa33edc) | 835 MB | 25.6 min |
| `equal_count --calibrate` (all 5 settings) | 1104 MB | 15.1 min |
| pilot, Study S cells (50 trials per cell, one process per job list) | 706-711 MB | 12-14 min per 25-26 cells |
| pilot, Study F cells | 702-751 MB | 20-22 min per 45-46 cells |
| pilot, Study E cells | 726 MB | 41 min for 76 cells |

Pilot runtime per 50-trial cell (4 processes in parallel): Study S legacy 72 s, desk 19-20 s, room-zone8 30 s; Study F
legacy 37 s, desk 21-22 s, room-zone8 31 s; Study E legacy 56 s, desk 23-24 s, room-zone8 37 s. Full runs as drafted
(900 trials per primary cell, 300 per sensitivity cell): about 34 CPU-hours, about 8.5 hours on 4 processes.

### 2.3 Peak memory per process (Study A, agreed scene; pilot, before any real run)

Machine as in 2.1; code fec1879 (pilot). `python3 -m agreed_scene.run --pilot --jobs 4 --trials 50`: 20 cells x 50 trials
on throwaway seeds (99990000), 4 worker processes with 5 cells each; timing and consistency checks only, no metric computed
or printed. Log: logs/agreed_scene_pilot.log.

| process | peak resident memory | wall time |
|---|---|---|
| each of the 4 workers (`ru_maxrss` of the worker itself) | 535-539 MB | 7.2-7.6 min for 5 cells |
| the parent (children's peak) | 655 MB | about 7.7 min in all |

Per 50-trial cell, 4 in parallel: 87-94 s dark, 75-76 s at 5 klx (1.5-1.9 s per trial: a 300-frame calibration and 15
scenes x 60 frames). Every consistency check passed in every cell (counts consistent, finite sums, covariance form only on
depth-varied scenes, a re-run trial identical, analysis identical after a CSV round trip, calibration finite). At 5 klx
some zones of the 1 m calibration wall never report (a numpy 'mean of empty slice' warning; those zones are dropped from
the plane fit, as intended); the warning was removed afterwards without changing results.

### 2.4 Study A2 (before the real run)

Regression check (`python3 -m agreed_scene.a2 --regression 50`, code 4ceaf86): the A2 control arm reproduces Study A's
stored per-trial arrays for trials 0-49 of s25_rho0_dark_n2 exactly (98 s, one process). Timing pilot
(`python3 -m agreed_scene.a2 --pilot --trials 20`, throwaway seeds 99980000, 4 cells in 4 processes): 83-84 s per
20-trial cell (4.1-4.2 s per trial, three reprojection arms, 17 scenes); peak memory 552-553 MB per worker, 669 MB
children's peak; all consistency checks passed; no metric computed or printed. Log: logs/agreed_scene_a2_pilot.log.

Real run (`python3 -m agreed_scene.a2`, criteria and code commit 355b8ce): 4 cells x 300 trials in 4 processes,
1181-1191 s per cell; peak memory 847-848 MB per worker, 848 MB children's peak. Log: logs/agreed_scene_a2_run.log.

## 3. Commands

### 3.1 Clean checkout and preconditions

```
git clone https://github.com/RedWing-Duck/AF-BB && cd AF-BB
git checkout claude/af-bb-setup-provenance-2lc5bz
```

The runners check three things before a real (non-`--dry`) run:
- **The criteria file is committed and unmodified.** The runner records the last commit that touched it, and refuses otherwise.
- **`usecases/` and `harness/` have no uncommitted changes.** The runner records `git rev-parse HEAD` as the code commit, and refuses
  otherwise.
- **The study's CNN weights file exists.** The runner refuses otherwise.

**Running at the branch head reproduces the recorded code.** Each study module (`agree.py`, `blackbox.py`, `blackbox2.py`,
`gate.py`, `gate2.py`, `arbiter.py`, `fdi.py`, `sweep.py`, `perfection.py`, `premium.py`, `hybrid.py`, `hybrid_b.py`) has exactly one commit, `validity.py` two (`710690f`, and `91891d8`, a plot-layout-only change after its run), and `mixed.py` three (`9d15f1d`, `01962cb` before its calibration, and `deeeebf`, plot layout only after its run) in its history. The exception is `region.py`, which has
two: `1830e54`, and `5855bd7`, a runner-only change (the `--jobs` option and a content-based calibration check) made before its
calibration and run and disclosed in its criteria file. The only copied file ever modified,
`tof_twosensor.py`, was changed once, in `c5ab27f`, before Phase A's code commit. So every study's code at the branch head equals the
code at its recorded commit. For exactness, check out the recorded commit (table above), or run the check below.

**Running writes into `results/`** and overwrites the committed results. Run in a separate clone, or compare against `git show`.

```
git log --format=%h -- usecases/<module>.py     # one commit per study module
COMMON="usecases/tof.py usecases/tof_followup.py usecases/tof_oscillation.py usecases/tof_twosensor.py harness/report.py harness/metrics.py"
git diff <code commit> HEAD -- usecases/<module>.py <modules it imports> $COMMON   # empty
```

This check was run when this file was written, for every recorded code commit in §1, each with its study module and the modules it
imports: all seventeen give an empty diff (for `565169a` and `5e19d57`, `validity.py` and `mixed.py` differ only by the plot-layout commits `91891d8` and `deeeebf`). The seventeen are `24bfed8`, `74c0d22`, `066a549`, `2758ca4`, `7f5b863`, `558317f`, `edd6bbf`,
`8eebd86`, `629606b`, `47c8bb2`, `ca15bff`, `21ec1f7`, `c77ba35`, `eae6410`, `f311432`, `565169a` and `5e19d57`.

### 3.2 CNN weights

**For exact reproduction, use the committed weights.** Retraining is not bit-exact: PROVENANCE.md, "Reproduction check (before Phase A)" measured a max absolute weight
difference of 0.77 against the realism study's saved weights for the same seed.

To retrain a CNN, delete its weights file and call `load_cnn`, which trains a missing CNN with the follow-up recipe (1500 steps,
batch 32, Adam lr 2e-3, cosine schedule, healthy single-camera data):

```
rm models/tof_fu_cnn_s<seed>.pt
python3 -c "import sys; sys.path.insert(0, '.'); from usecases import tof_followup as F; F.load_cnn(<seed>)"
```

### 3.3 Each study

The runs used one process per seed or condition group, in parallel. Any split gives the same results, because every trial's random
numbers are drawn per chunk of 50 trials from `[trial seed, chunk start]`.

```
# Phase A (criteria/agree_confirm.yaml)
for i in 0 1 2; do python3 -m usecases.agree --confirm --seed-index $i & done; wait
python3 -m usecases.agree --confirm-combine

# Phase B (criteria/agree_blackbox.yaml)
python3 -m usecases.blackbox --first-pass --conds healthy,silent_A &
python3 -m usecases.blackbox --first-pass --conds silent_B,silent_C &
python3 -m usecases.blackbox --first-pass --conds sun_A,intermittent_B &
python3 -m usecases.blackbox --first-pass --conds two_faults & wait
python3 -m usecases.blackbox --combine

# Phase B2 (criteria/agree_blackbox2.yaml)
for i in 0 1 2; do python3 -m usecases.blackbox2 --run --seed-index $i \
    --conds healthy,silent_A,silent_B,silent_C,sun_A,intermittent_B & done
(for i in 0 1 2; do python3 -m usecases.blackbox2 --run --seed-index $i --conds two_faults; done) & wait
python3 -m usecases.blackbox2 --combine

# Phase C (criteria/agree_gate.yaml)
python3 -m usecases.gate --first-pass --conds healthy_static,chair_moved &
python3 -m usecases.gate --first-pass --conds chair_moving,silent_A &
python3 -m usecases.gate --first-pass --conds silent_B,sun_A &
python3 -m usecases.gate --first-pass --conds silent_A_chair_moved & wait
python3 -m usecases.gate --combine

# Phase C2 (criteria/agree_gate2.yaml)
python3 -m usecases.gate2 --first-pass --conds healthy_static,chair_moving &
python3 -m usecases.gate2 --first-pass --conds silent_A,silent_B &
python3 -m usecases.gate2 --first-pass --conds sun_A &
python3 -m usecases.gate2 --first-pass --conds silent_A_chair_moving & wait
python3 -m usecases.gate2 --combine

# Arbiter confirmation (criteria/arbiter_confirm.yaml)
for i in 0 1 2; do python3 -m usecases.arbiter --run --seed-index $i \
    --conds healthy,silent_A,sun_A,silent_B,silent_C & done
(for i in 0 1 2; do python3 -m usecases.arbiter --run --seed-index $i --conds two_faults; done) & wait
python3 -m usecases.arbiter --combine

# Region-size sensitivity (criteria/arbiter_region.yaml); calibration first (~13 min), then 4 job lists
python3 -m usecases.region --calibrate
python3 -m usecases.region --run --jobs 0:healthy,0:silent_A,0:sun_A,0:silent_B,0:silent_C &
python3 -m usecases.region --run --jobs 1:healthy,1:silent_A,1:sun_A,1:silent_B,1:silent_C &
python3 -m usecases.region --run --jobs 2:healthy,2:silent_A,2:sun_A,2:silent_B,2:silent_C &
python3 -m usecases.region --run --jobs 0:two_faults,1:two_faults,2:two_faults & wait
python3 -m usecases.region --combine

# Fault-management cycle (criteria/fdi_cycle.yaml)
python3 -m usecases.fdi --calibrate
C7="healthy silent_A sun_A silent_B silent_C two_faults double_same_region"
for i in 0 1 2; do python3 -m usecases.fdi --run --jobs $(for c in $C7; do printf "$i:$c,"; done | sed 's/,$//') & done
python3 -m usecases.fdi --run --jobs 0:intermittent_A,0:recovery,1:intermittent_A,1:recovery,2:intermittent_A,2:recovery & wait
python3 -m usecases.fdi --combine

# Arbiter parameter sweep, Part 1 (criteria/arbiter_sweep.yaml); 24 jobs dealt round-robin over 4 processes
python3 -m usecases.sweep --calibrate --part 1
python3 -m usecases.sweep --run --part 1 --jobs <job list>      # x4, jobs seed:condition over 3 seeds x 8 conditions
python3 -m usecases.sweep --combine --part 1                    # applies the fixed selection rule
# Part 2 (--calibrate/--run/--combine --part 2) runs only if a knob changed; it did not.

# Perfection test (criteria/perfection.yaml); calibration first, then 24 jobs dealt round-robin over 4 processes
python3 -m usecases.perfection --calibrate
python3 -m usecases.perfection --run --jobs 0:healthy,0:silent_C,1:healthy,1:silent_C,2:healthy,2:silent_C &
python3 -m usecases.perfection --run --jobs 0:silent_A,0:two_faults,1:silent_A,1:two_faults,2:silent_A,2:two_faults &
python3 -m usecases.perfection --run --jobs 0:sun_A,0:intermittent_A,1:sun_A,1:intermittent_A,2:sun_A,2:intermittent_A &
python3 -m usecases.perfection --run --jobs 0:silent_B,0:recovery,1:silent_B,1:recovery,2:silent_B,2:recovery & wait
python3 -m usecases.perfection --combine

# Premium-sensor comparison (criteria/premium.yaml); characterisation and calibration first, then 39 jobs round-robin over 4 processes
python3 -m usecases.premium --characterise                  # noise in mm and fault sizes (model properties; before the criteria)
python3 -m usecases.premium --calibrate
python3 -m usecases.premium --run --jobs 0:healthy,0:specular_ind,0:sun_ind,0:interference,1:noise_cm,1:scatter_cm,1:internal,2:noise_ind_rel,2:scatter_ind,2:contamination &
python3 -m usecases.premium --run --jobs 0:noise_ind,0:specular_cm,0:sun_cm,1:healthy,1:specular_ind,1:sun_ind,1:interference,2:noise_cm,2:scatter_cm,2:internal &
python3 -m usecases.premium --run --jobs 0:noise_ind_rel,0:scatter_ind,0:contamination,1:noise_ind,1:specular_cm,1:sun_cm,2:healthy,2:specular_ind,2:sun_ind,2:interference &
python3 -m usecases.premium --run --jobs 0:noise_cm,0:scatter_cm,0:internal,1:noise_ind_rel,1:scatter_ind,1:contamination,2:noise_ind,2:specular_cm,2:sun_cm & wait
python3 -m usecases.premium --combine

# Premium + arbiter hybrid (criteria/premium_arbiter.yaml); same 4 job lists as the premium study (usecases.premium -> usecases.hybrid)
python3 -m usecases.hybrid --calibrate
python3 -m usecases.hybrid --run --jobs <job list>      # x4; each job also prints the per-trial regression check against results/premium_seed*.json
python3 -m usecases.hybrid --combine

# Hybrid follow-up, arms 6-9 (criteria/premium_arbiter_b.yaml); same 4 job lists
python3 -m usecases.hybrid_b --calibrate
python3 -m usecases.hybrid_b --run --jobs <job list>    # x4; each job prints both regression checks
python3 -m usecases.hybrid_b --combine

# Validity output vs voting (criteria/validity.yaml); same 4 job lists
python3 -m usecases.validity --calibrate
python3 -m usecases.validity --run --jobs <job list>    # x4; each job prints the regression check
python3 -m usecases.validity --combine                  # tables and results/validity_tradeoff*.png

# Mixed sensor types (criteria/mixed.yaml); 45 jobs (3 seeds x 15 conditions) dealt round-robin over 4 processes
python3 -m usecases.mixed --calibrate
python3 -m usecases.mixed --run --jobs <job list>       # x4; each job prints the regression check
python3 -m usecases.mixed --combine                     # tables and results/mixed_tradeoff.png
```

**Outputs:** each `--combine` writes `results/<study>.json` and `.md` from the per-seed or per-condition files. The report tables
come from those files.

**Smoke tests:** each runner has a `--dry` mode (with `--trials N --cnn-override <seed>`) that prints timing only and saves nothing.
The pre-run smoke tests are recorded in each criteria file's `smoke_test` entry.

**Post-hoc diagnostics** (not pre-registered; described in the reports):

```
python3 diagnostics/blackbox_posthoc.py healthy,silent_A,silent_B,sun_A    # FIRST_PASS_BLACKBOX.md
python3 diagnostics/gate2_warp_posthoc.py                                  # FIRST_PASS_GATE2.md
python3 diagnostics/premium_rules_posthoc.py                               # REPORT_PREMIUM.md (seed 12345, 50 trials)
```

## 4. Approximate runtime

Elapsed time is roughly the longest process of each run: the sum of the per-condition times (and calibration) in `logs/`. The commit
timestamps of the "run logs" and "results" commits are consistent with these times.

| study | processes | longest process (logs) | ≈ elapsed | sum over processes (CPU-time proxy) |
|---|---|---|---|---|
| Phase A | 3 | 1258 s | 21 min | 3758 s |
| Phase B | 4 | 665 s (includes 25 s calibration) | 11 min | 2209 s |
| Phase B2 | 4 | 2639 s | 44 min | 8714 s |
| Phase C | 4 | 798 s (includes ≈150 s calibration) | 13 min | 2688 s |
| Phase C2 | 4 | 746 s (includes ≈150 s calibration) | 12 min | 2232 s |
| Arbiter confirmation | 4 | 1425 s (includes ≈140 s calibration) | 24 min | 5459 s |
| Region-size sensitivity | 4 (+ 1 calibration step) | 5186 s; calibration 757 s before it | ≈ 99 min | 18 617 s + 757 s |
| Fault-management cycle | 4 (+ 1 calibration step) | 965 s; calibration 116 s before it | ≈ 18 min | 3686 s + 116 s |
| Arbiter sweep, Part 1 | 4 (+ 1 calibration step) | 3549 s; calibration 128 s before it | ≈ 61 min | 14 153 s + 128 s |
| Perfection test | 4 (+ 1 calibration step) | 1465 s; calibration 78 s before it | ≈ 26 min | 5825 s + 78 s |
| Premium-sensor comparison | 4 (+ 1 calibration step) | 2600 s; calibration 142 s before it | ≈ 46 min | 10 101 s + 142 s |
| Premium + arbiter hybrid | 4 (+ 1 calibration step) | 1769 s; calibration 125 s before it | ≈ 32 min | 6836 s + 125 s |
| Hybrid follow-up, arms 6–9 | 4 (+ 1 calibration step) | 2838 s; calibration 162 s before it | ≈ 50 min | 11 014 s + 162 s |
| Validity output vs voting | 4 (+ 1 calibration step) | 2798 s; calibration 171 s before it | ≈ 49 min | 10766 s + 171 s |
| Mixed sensor types | 4 (+ 1 calibration step) | 3071 s; calibration 205 s before it | ≈ 55 min | 11 770 s + 205 s |

**CNN training time** is known for one run only: 616 s for one CNN with 4 torch threads (PROVENANCE.md, "Reproduction check (before Phase A)"). Other training times
are **unknown** (not recorded; the perfection-test and premium-study training logs record losses but not times).

The times are for the hardware described in §2, if the runs used it, which the repository does not record.

## 5. Provenance

- **Source:** repository `RedWing-Duck/Code-Block-Reference`, directory `precision-relay/`, branch
  `claude/precision-gated-relay-bvk2jr`, commit `ebf3119d76a456419a03a72a4c5ba5e8b57bb6d4`. This is the code commit of the
  precision-relay realism study.
- **What was copied:** 13 files, byte for byte, with blob hashes listed in PROVENANCE.md:
  - `usecases/{__init__, tof, tof_followup, tof_oscillation, tof_twosensor}.py`;
  - `harness/{__init__, report, metrics}.py`;
  - `harness/tests/{__init__, test_tof_twosensor, test_tof_oscillation, test_tof_relay}.py`;
  - `criteria/tof_realism.yaml`.
- **Not copied:** no results, reports or model weights.
- **Map renderer (Phase C):** `tof.render` was already present in the copied `usecases/tof.py`, so nothing more was copied.
- **Modified copied files:** one. `usecases/tof_twosensor.py`, commit `c5ab27f`, added `GrubbsFusion` and the `ct-grubbs-fusion`
  method for Phase A. All other copied files are unmodified. New files are listed in PROVENANCE.md.
- **Regression check against the realism study** (PROVENANCE.md, "Reproduction check (before Phase A)"; logs in `provenance/`). The reference was the realism study's
  seed-0 run with its saved CNN 20261009, read from `bae6483` in the source repository and not stored here.
  - **Calibration:** thresholds identical (tau_c 2.71468, tau_ch 0.0489603 m, tau_inst 281.126).
  - **20 trials, silent_uniform_B:** close agreement, for example ct-vote-r / ct-conf 1.033 against 1.040.
  - **50 trials, all 7 conditions:** per-trial SSE identical to the reference for every method in every condition (maximum relative
    difference 0.0).
  - **After the `c5ab27f` change:** the same 50-trial check gives 35 of 35 cells identical
    (`provenance/repro_check_50trials_after_grubbs.log`).
- **To repeat the setup check:** it needs the source repository's `bae6483` for the reference weights and seed-0 results.

  ```
  python3 provenance/repro_check.py <weights.pt> <tof_realism_seed0.json> 50 \
      healthy,sun_moderate_A,silent_uniform_B,silent_structured_B,silent_intermittent_B,two_silent,both out.json
  ```

## 6. Known discrepancies and caveats

1. **Two studies record a later code commit for some runs.** In both, the later commit differs from the earlier one only in log
   files (`git diff --stat` shows four empty `logs/*.log` files). I committed the in-progress logs after starting the main
   processes, and the sequential `two_faults` runs for seeds 1 and 2 started later, recording the newer HEAD.
   - Phase B2: `066a549` vs `2758ca4`.
   - Arbiter confirmation: `edd6bbf` vs `8eebd86`.
2. **Two studies each have one weaker CNN.** Both were trained with the same recipe and kept, because no pre-registration had an
   exclusion rule. Their training logs are not stored in the repository; the loss values are those given in the two reports. (From the
   perfection test on, training logs are stored: `logs/train_cnn_2026320*.log`, final L1 0.0038, 0.0051, 0.0040 m;
   `logs/train_cnn_2026340*.log`, final L1 0.0041, 0.0048, 0.0035 m.)
   - **Phase B2, CNN 20262402:** training loss stayed at 0.007–0.010 m (others about 0.004 m). It lowers seed 1's A-only accuracy.
     All criterion verdicts are the same in all three seeds (REPORT_BLACKBOX.md).
   - **Arbiter confirmation, CNN 20263003:** final training loss 0.0092 m against 0.0046 and 0.0038 m. Its seed passes the same
     criteria as seed 20263001 (REPORT_ARBITER.md).
3. **CNN retraining is not bit-exact.** Use the committed weights for exact reproduction (§3.2). Whether the runs themselves are
   bit-exact across machines or library versions was **not tested**. The runners use one torch thread and seeded numpy generators,
   and the setup check found bit-exact agreement with the realism study's run in this environment.
4. **The Phase B CNN is called "seed 0" in its prompt;** in the repository it is CNN 20262201 with trial seed 20262301.
5. **The criteria of Phases B2, C and C2 depend on earlier studies' results.** Their designs were changed from the previous study's
   results, and each criteria file discloses what was seen beforehand (`prior_knowledge`).
   - **Phase B → B2:** the post-hoc Phase B diagnostic traced 92–94% of triple collocation's squared error, when A was faulted, to
     the fill rule "invalid B/C pixel takes A's value". It also found the true-noise oracle was not an upper bound. Hence B2's
     drop-invalid rule and error-based oracle.
   - **Phase C → C2:** Phase C's decision table output raw depth on agreeing tiles and was 1.32× always-on's RMSE on healthy frames.
     Hence C2's warped reuse and refresh.
   - **Phase C2 → arbiter confirmation:** the arbiter passed its criterion in Phases C and C2 (1.000× A alone healthy, 0.46–0.56×
     with A faulted), so it was confirmed on its own with a frozen design.
   - The post-hoc diagnostics that motivated these changes are in `diagnostics/` and are not pre-registered results.
6. **The runners write to `results/`.** Re-running in the committed checkout overwrites the committed results (§3.1).
7. **Three later studies reuse seeds, by the user's instruction.** The region-size study, the fault-management study and Part 1 of the
   sweep all reuse the arbiter confirmation's CNNs and trial seeds (20263001–3 / 20263101–3), against the project rule of new seeds for
   each test. This lets every arm be compared on identical data; each criteria file states it.
8. **The region-size study had extra post-calibration dry checks.** After its calibration, I ran three tile8-only regression checks that
   are not in its criteria file: 2-trial runs (False, expected, because random draws are per 50-trial chunk) and 50-trial runs (True).
   Adding them would have changed the criteria commit after calibration. They are disclosed in REPORT_REGION.md.
9. **Sweep Part 2 was pre-registered but not run.** No knob changed under the fixed selection rule, so the sweep did not use its
   fresh seeds 20263201–3 / 20263301–3. The perfection test then used them (its criteria file says so); they were not used before it.
10. **Perfection test: the calibration records an earlier code commit than the runs.** The calibration file records `83ad8a3` and
   the runs `21ec1f7`. `21ec1f7` only adds the calibration result and its log (`git diff --stat 83ad8a3 21ec1f7`: two files,
   `logs/perfection_calibrate.log` and `results/perfection_calibration.json`), so the code is identical. The in-progress run-log
   commit `e37aab8` came after all four processes had started and read the code commit.
11. **The premium study's baseline values are not verified against their source.** They are the values the prompt quotes from the
   SICK safeVisionary2 technical information (document 8027550); that document could not be read from this environment. Every
   modelling assumption is listed with its source in `criteria/premium.yaml` and REPORT_PREMIUM.md §2.
12. **The premium study changes the clock.** It runs at 30 Hz with the path slowed to the earlier platform speed, and re-derives
   k_arb (0.8602) and tau_d (0.0299 m) with the frozen calibration procedure on that clock. Its arbiter numbers are therefore not
   directly comparable with the 10 Hz studies.
13. **Premium study: the calibration and characterisation record earlier code commits than the runs.** The characterisation
   records `7d2e913` and the calibration `a96d35a`; the runs record `c77ba35`. `git diff --stat 7d2e913 c77ba35` lists only the
   criteria, the characterisation, the CNN weights, the logs and the calibration result, so the code is identical.
14. **The hybrid study reuses the premium study's trial seeds, by the user's instruction,** so its premium arms can be checked per
   trial against results/premium_seed*.json (all 39 files identical). Its calibration records the criteria commit `bbab965` as
   code commit; the runs record `eae6410`, which adds only the calibration result and its log.
15. **The hybrid follow-up reuses the same trial seeds, by instruction.** Its premium arms equal REPORT_HYBRID.md's rows and its
   cheap-arbiter equals the premium study's cheap-arbiter-raw, per trial, in all 39 files. The third premium camera draws from
   its own generator [trial seed, chunk start, 7]. The user states the premium parameters were checked against SICK document
   8027550 in a planning conversation; that check is not recorded in this repository.
16. **The validity study changed its plotting code after the run** (`91891d8`: panel titles, tick labels, label offsets). The
   metrics and tables are unchanged; the runs record `565169a`.
17. **The mixed study was amended once before its run** (by the user's instruction: the 0.15 px stereo sensitivity sets), and
   changed its plotting code after the run (`deeeebf`, layout only). Every stereo parameter is an assumption, listed in
   `criteria/mixed.yaml`.
