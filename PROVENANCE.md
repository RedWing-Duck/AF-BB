# Provenance

## Source

| | |
|---|---|
| repository | `RedWing-Duck/Code-Block-Reference` (https://github.com/RedWing-Duck/Code-Block-Reference), directory `precision-relay/` |
| branch | `claude/precision-gated-relay-bvk2jr` |
| commit | `ebf3119d76a456419a03a72a4c5ba5e8b57bb6d4` ("Realism study: code (...), tests, amendment RA1 (leak filter)") |

`ebf3119` is the code commit the realism study ran: it is the `code_commit` stored in the study's
`results/tof_realism_seed*.json`, and REPORT_REALISM.md names it. The report and results themselves were added
later, in `bae6483`, and are **not** copied.

## Copied files

Copied byte for byte from `ebf3119:precision-relay/<path>` to `<path>` in this repo (only the leading
`precision-relay/` is dropped). The git blob hashes below match `git rev-parse ebf3119:precision-relay/<path>`,
and `git hash-object <path>` reproduces them here.

| path | blob | why |
|---|---|---|
| `usecases/tof_twosensor.py` | `57f9ba8ab01c2232e5af5804d4a60d2c30196d4c` | two-camera harness: confidence fusion, agreement fusion (`Agreement`), gates, realism model, `--realism` runner |
| `usecases/tof_followup.py` | `4d5e8e26a55a3b4ec0a32e926129f50fdd416560` | imported by tof_twosensor; sensor model, tiling, `Relay` EWMA estimator, **CNN training (`train_cnn`, `load_cnn`)** |
| `usecases/tof_oscillation.py` | `e3526450699cd50ee4932e411577c5486f4dffe8` | imported by tof_twosensor |
| `usecases/tof.py` | `65af759e1c3517bd880b4f7a8237cedcbc117250` | imported by all of the above; scene, `Denoiser` CNN model |
| `usecases/__init__.py` | `e69de29bb2d1d6434b8b29ae775ad8c2e48c5391` | package marker (empty) |
| `harness/__init__.py` | `755f3c0952716ff9bbf9defec6b25b0a97ba4144` | package marker |
| `harness/report.py` | `3f8ccc29428b9f56744b60b7dfbbcca71d5e322d` | criteria loading, commit hashes, result saving (used by the runners) |
| `harness/metrics.py` | `5b622c8966c3873ec176b05bc9dc5a8994711568` | Wilson CI (used by the summaries) |
| `harness/tests/__init__.py` | `e69de29bb2d1d6434b8b29ae775ad8c2e48c5391` | package marker (empty) |
| `harness/tests/test_tof_twosensor.py` | `392be656a34dedec022e84badb7e4a72f7672202` | unit tests for tof_twosensor (incl. realism code) |
| `harness/tests/test_tof_oscillation.py` | `e7d84db122a027058c6f3b9253a082bc4228dfa4` | unit tests for tof_oscillation (dependency) |
| `harness/tests/test_tof_relay.py` | `1fe8fd8e1df7a95911454645ca18e35f667ea823` | unit tests for tof_followup's relay (dependency) |
| `criteria/tof_realism.yaml` | `b31aedf6eae06e8bf63e1d265330b2a661b8d56f` | the realism study's pre-registration; `--realism` reads its seeds and trial count. Kept as the reference for the setup check, not as a criteria file for this project |

Not copied: all other precision-relay code (`harness/core.py`, `supervisors.py`, `faults.py`, the other use
cases, their tests; none is imported by the files above), all other criteria files, all results, reports,
figures, and all model weights. `ebf3119` contains no weights for the realism CNNs (20261009-11); they were
trained during the run and committed with the results in `bae6483`. `load_cnn` trains a missing CNN from its
seed, so the training code is what is copied.

**Modifications to copied files** (each in its own commit):

| commit | file | change | why | check |
|---|---|---|---|---|
| `c5ab27f` | `usecases/tof_twosensor.py` | new class `GrubbsFusion`; method `ct-grubbs-fusion` (FUSION `"grubbsf"`) wired into `run_condition` (one fusion step per frame, its own change-triggered mask and CNN pass). Nothing else changed. | Phase A comparator (criteria/agree_confirm.yaml): weights from var(dX) - cov(dA, dB), reusing amendment 4's gated-grubbs estimator (`Gated._plain`) | The new code draws no random numbers. Regression check **passed**: the exact 50-trial check (below, all 7 realism conditions, study CNN weights) re-run on the changed file gives per-trial SSE identical to the reference for all 5 realism methods (35 / 35 cells; output identical to the pre-change log apart from timings): `provenance/repro_check_50trials_after_grubbs.log`. |

New test file (not a copied file): `harness/tests/test_grubbs_fusion.py`.

New files in this repo (not copied): `CLAUDE.md`, `PROVENANCE.md`, `.gitignore`, `provenance/repro_check.py` (the
check driver below) and its logs.

## Environment

Python 3.11.15, torch 2.14.0 (CPU), numpy 2.4.6, scipy 1.17.1, pyyaml, matplotlib 3.11.2, pytest 9.1.1. The
precision-relay repo has no requirements file; its original versions are unknown.

Unit tests: `python3 -m pytest -q harness/tests` -> **15 passed**.

## Reproduction check (before Phase A)

Driver: `provenance/repro_check.py`. It makes the same calls as `tof_twosensor.realism_seed` for seed index 0
(CNN 20261009, trial seed 20261801; `calibrate_realism()`, then `run_condition` with `REALISM_METHODS`),
on fewer trials, and compares with the reference seed-0 run (`results/tof_realism_seed0.json` at `bae6483`, 300
trials; read from a scratch copy, not added here). The copied code is not modified.

**Thresholds** (healthy calibration, seed 31, 200 trials): tau_c 2.71468, tau_ch 0.0489603 m, tau_inst 281.126:
**identical** to the reference (REPORT_REALISM.md: 2.715, 0.04896 m, 281.1).

**1. The slice asked for: silent_uniform_B, 20 trials, trial seed 20261801** (with the study's CNN weights from
`bae6483`), plus healthy. Log: `provenance/repro_check_20trials.log`.

| silent_uniform_B | this check, 20 trials | reference seed 0, 300 trials | REPORT_REALISM.md pooled, 900 trials |
|---|---|---|---|
| ct-vote-r / ct-conf RMSE | 1.033 | 1.040 | 1.033 |
| ct-vote-regional / ct-conf | 1.033 | 1.034 | (1.031 = 0.0585 / 0.0567) |
| ct-agree / ct-conf | 0.646 | 0.682 | (0.739 = 0.0419 / 0.0567) |
| ct-conf RMSE (m) | 0.0618 | 0.0590 | 0.0567 |
| ct-agree RMSE (m) | 0.0399 | 0.0402 | 0.0419 |
| ct-vote-r distrust A / B | 113 / 52 | 1721 / 594 | 4176 / 1694 |
| ct-vote-r isolation during fault | 46 / 149 = 0.31 | 516 / 2110 = 0.245 | 1481 / 5348 = 0.277 |

Healthy (20 trials): ct-vote-r / ct-conf 1.000, no distrust decisions, ct-agree / ct-conf 0.755 (reference seed
0: 1.000, none, 0.741). The same qualitative picture as the report: the gate barely acts and blames A more
than B; agreement fusion is best under the silent fault.

The 20 trials do not match the reference's first 20 trial for trial. The runner draws random numbers per chunk
of 50 trials, with array shapes set by the chunk size, so a 20-trial chunk draws different numbers.

**2. Exact check: all 7 conditions, 50 trials (= one full chunk), trial seed 20261801, study's CNN weights.**
Log: `provenance/repro_check_50trials.log`. For **every method in every condition** the per-trial SSE equals the
reference's first 50 trials **exactly** (maximum relative difference 0.0), and so do the distrust and isolation
counts. The copied code reproduces the realism run bit for bit on this slice.

**3. CNN retraining.** Retraining CNN 20261009 with the copied `tof_followup.train_cnn` (4 threads, torch
2.14.0, 616 s) does **not** give bit-identical weights (max abs weight difference 0.77). Possible causes are the
torch version, thread count or BLAS nondeterminism. I have not checked which. The same 50-trial check with
the retrained weights (log: `provenance/repro_check_50trials_retrained_cnn.log`, healthy and silent_uniform_B)
agrees closely but not exactly:

| 50 trials | study weights | retrained |
|---|---|---|
| healthy ct-agree / ct-conf | 0.744 | 0.748 |
| silent_uniform_B ct-vote-r / ct-conf | 1.039 | 1.041 |
| silent_uniform_B ct-agree / ct-conf | 0.690 | 0.690 |
| silent_uniform_B ct-conf RMSE (m) | 0.0590 | 0.0593 |
| silent_uniform_B distrust A / B, isolation | 256 / 103, 92 / 333 | 256 / 103, 92 / 333 |

Consequence for later phases: trained CNN weights must be committed with (or before) the results that use
them, as precision-relay did; a CNN seed alone does not pin the weights across environments.

**Verdict: reproduces.** The copied code reproduces REPORT_REALISM.md's numbers closely on the requested slice and
exactly on a 50-trial slice of all conditions.

## Map renderer (Phase C)

Phase C needs the map renderer of the precision-relay ToF follow-up: the known map (`tof.BOXES`, `tof.ROOM`, no
chair) ray-cast at the estimated camera pose, `tof.render(pos, yaw, pitch)` (the follow-up's "predicted image",
used through `tof_followup`). It is already in AF-BB: `usecases/tof.py` was copied byte for byte from
`ebf3119` (blob `65af759e1c3517bd880b4f7a8237cedcbc117250`, table above) and is unmodified. Nothing new was copied.
