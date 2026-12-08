# Phase C2 first pass: warped reuse fails because the warp is too coarse. The fault-aware gate beats plain reuse, but not always-on

**Status:** a single-seed first pass. I've stopped here for review; nothing has been run since.

**Pre-registered:** `criteria/agree_gate2.yaml`, commit `ef72b27`. It was first committed in `25332f4`; `ef72b27` adds only the
disclosure of a timing-only smoke test. Both commits came before the run. **Code:** `usecases/gate2.py`, code commit `558317f`,
the same in every condition's results. It reuses Phase C's `usecases/gate.py` and Phase B/B2's code unchanged. **Seed:** CNN 20262801
(trained on healthy data and committed before the run), trial seed 20262901, 300 trials per condition. **Raw results:**
`results/gate2_first_pass_<condition>.json`, combined in `results/gate2_first_pass.{json,md}`. As instructed, the naive and
never-update map results from Phase C were not re-run.

**Design:**
- **Kept from Phase C:** the three cameras with no confidence output, the arbiter, and the same frozen calibration (k_arb 0.868,
  tau_s 11.27, tau_m 0.116 m, tau_d 0.0425 m).
- **Decision table with reuse:**
  - a tile where the sensors disagree, or disagree with the static map, gets the CNN;
  - an agreeing tile outputs the previous frame's output, forward-warped by the estimated motion (the project's
    `warp_values`; holes take the current arbiter depth);
  - every tile gets a fresh CNN evaluation at least every N frames, N = 4, 8 and 16.
- **Keyframe baseline:** the CNN on every tile every N frames, warped reuse in between.

## Pre-registered criteria

| criterion | result | seed 0, 300 trials (paired bootstrap 95% CI) |
|---|---|---|
| G1: healthy: decision-table RMSE ≤ 1.05 × always-on with ≤ 40% of its CNN evaluations, for at least one N | **FAIL** | N=4: **5.53×** (12.0 CNN tiles/frame = 25%)<br>N=8: 6.60× (13%)<br>N=16: 7.41× (8%) |
| G2: every condition and every N: decision-table RMSE ≤ keyframe reuse at the same N | **FAIL** (only on healthy frames) | healthy: 1.001 / 1.002 / 1.001 (ties just over 1)<br>all other conditions: **0.46–0.90** at every N |
| G3: every fault condition and every N: decision-table RMSE ≤ 1.05 × always-on | **FAIL** | silent_A 1.06–1.10; sun_A 1.27–1.43; silent_A + moving chair 1.20–1.36; silent_B 4.35–5.60 |
| G4: arbiter vs A alone (both always-on): healthy ≤ 1.02×; A faulted ≤ 0.6× | **PASS** | healthy **1.000**; silent_A **0.464**; sun_A **0.486**; silent_A + moving chair **0.500** |

**One criterion passes (G4) and three fail (G1, G2, G3).**

## Accuracy and compute

| method | healthy RMSE (m) | CNN tiles/frame | MFLOP/frame | chair_moving RMSE | silent_A RMSE | silent_B RMSE | sun_A RMSE | silent_A + chair RMSE |
|---|---|---|---|---|---|---|---|---|
| always-on | **0.0189** | 48 | 67.8 | **0.0188** | **0.1417** | **0.0189** | **0.0949** | **0.1447** |
| always-on-A | 0.0189 | 48 | 67.7 | 0.0188 | 0.3054 | 0.0189 | 0.1954 | 0.2893 |
| change-triggered | 0.0217 | 25.0 | 35.4 | 0.0210 | 0.1418 | 0.0217 | 0.0954 | 0.1448 |
| dt-reuse-N4 | 0.1044 | 12.0 | 17.8 | 0.2176 | 0.1500 | 0.0823 | 0.1210 | 0.1742 |
| dt-reuse-N8 | 0.1247 | 6.0 | 9.4 | 0.3204 | 0.1539 | 0.0945 | 0.1312 | 0.1926 |
| dt-reuse-N16 | 0.1399 | 3.6 | 6.0 | 0.3616 | 0.1557 | 0.1058 | 0.1352 | 0.1962 |
| keyframe-N4 | 0.1043 | 12.0 | 17.2 | 0.2864 | 0.1681 | 0.1043 | 0.1343 | 0.3131 |
| keyframe-N8 | 0.1245 | 6.0 | 8.7 | 0.3819 | 0.1752 | 0.1245 | 0.1474 | 0.3985 |
| keyframe-N16 | 0.1397 | 3.6 | 5.3 | 0.4061 | 0.1926 | 0.1397 | 0.1613 | 0.4239 |

MFLOP per frame is an estimate: hand-counted checks plus CNN tiles × 1.41 MFLOP. It is shown for the healthy condition. The FLOPs,
CNN tiles for every condition, decision-table case shares and wall-clock timings are in `results/gate2_first_pass.md`.
- **Decision table's own checks:** 0.87 MFLOP per frame (map render 0.61, one warp 0.15, TC and arbiter 0.08, statistics 0.03).
- **Keyframe baseline's checks:** 0.24 MFLOP.
- **Decision table under faults:** it evaluates the faulted tiles every frame, 27–33 CNN tiles per frame under silent_A and 15–22
  under silent_B and sun_A.

## Why reuse fails: the warp (post-hoc diagnostic, not pre-registered)

The reuse was pre-registered with the project's existing forward warp (`tof_twosensor.warp_values`: nearest-pixel forward splat,
nearest point wins, on the 64 × 48 image). After the run I measured that warp alone. `diagnostics/gate2_warp_posthoc.py` and `.log`
warp noise-free truth from frame k − j to frame k, one frame at a time, and compare it with the truth at k, over frames 10–39 and 50
trials:

| chain length (frames) | true poses: RMSE (m) | true poses: RMSE off depth edges | estimated poses (as in the run): RMSE | estimated: off edges |
|---|---|---|---|---|
| 1 | 0.065 | 0.026 | 0.108 | 0.049 |
| 4 | 0.115 | 0.068 | 0.130 | 0.068 |
| 8 | 0.146 | 0.104 | 0.145 | 0.084 |
| 15 | 0.163 | 0.127 | 0.156 | 0.099 |

- **Even one warp step with perfect poses and noise-free input** has 3.4× always-on's whole error (0.065 vs 0.019 m). It also exceeds
  the raw arbiter depth's error: change-triggered, which is raw on half its tiles, gets 0.0217 m.
- **Rounding error.** On a 64 × 48 image each pixel spans about 1.1°. Rounding reprojected points to the nearest pixel shifts
  surfaces that are steep in the image, such as the floor at a grazing angle, by centimetres, and depth edges by metres.
- **Pose error.** The per-frame pose error (1 cm, 0.3°) roughly doubles the one-step error.
- **Chaining.** Chaining the warp over the refresh period adds error each frame.

Reuse therefore loses to raw depth, never mind the CNN, whatever the gate decides. That is why dt-reuse and keyframe reuse are 5.5–7.4×
always-on's error on healthy frames, and why the error grows with N.

These are post-hoc measurements of the warp. Nothing was changed or re-run in response.

## What the first pass shows

1. **The arbiter is unchanged and works (G4).** It is 1.000× A alone on healthy frames and 0.46–0.50× with A faulted. This is the
   same verdict as Phase C, on a new seed.
2. **The fault-aware gate beats plain keyframe reuse wherever something is wrong (G2 except healthy).**
   - It is 0.76–0.89× keyframe reuse's error with the moving chair.
   - It is 0.46–0.56× with silent_A and the moving chair, and 0.76–0.90× under the sensor faults.
   - The reason: it sends the tiles the checks flag to the CNN every frame instead of reusing them. Sensor faults are 27–54% of
     tile-frames; the moving chair, via the map check, 7%.
   - On healthy frames there is nothing to flag, so it behaves like keyframe reuse. It is 1.001–1.002× keyframe, a hair worse,
     because its refreshes are spread over frames instead of synchronised.
3. **Neither reuse method comes close to always-on, or to change-triggered with raw depth,** because of the warp (above). Under
   silent_B (4.4–5.6×) the decision table reuses A's healthy tiles, and the warp error dominates. Under silent_A it is closest to
   always-on (1.06–1.10×), because most tiles are then CNN-evaluated anyway.
4. **Compute is not the problem.** The decision table uses 8–25% of always-on's CNN evaluations on healthy frames (6–18 MFLOP against
   67.8). Its checks cost 0.87 MFLOP per frame, less than one CNN tile.
5. **Change-triggered with raw depth** (unchanged from Phase C) is again the most accurate method below full compute: 1.15× always-on
   on healthy frames at 52% of the CNN evaluations, 1.00–1.005× under the A faults.

## Every loss or tie (decision table with reuse)

- **vs always-on:** loses in every condition at every N (1.06–19.2×). The largest losses are with the moving chair (11.5–19.2×),
  on healthy frames (5.5–7.4×) and under silent_B (4.4–5.6×).
- **vs keyframe reuse:** a near-tie loss on healthy frames at every N (1.001–1.002, CIs at or above 1). Wins everywhere else.
- **vs change-triggered with raw depth:** loses in every condition.
- **CPU (wall-clock, secondary):** map render 4.0 ms per frame and reuse warp 1.3 ms per frame (numpy, per trial) dominate its
  own cost; TC and the arbiter take about 0.2 ms.

## For review (not done; each would need new pre-registration)

- **A better reuse warp.** For example, a backward (inverse) warp with bilinear sampling, or warping the CNN's correction (output
  minus input) instead of absolute depth, so resampling error doesn't enter the depth directly. This needs its own accuracy test
  against raw depth before any gate is built on it.
- **Alternatively, drop reuse and keep raw depth on agreeing tiles.** Then the choice is between change-triggered (1.15× always-on
  at 52% of its CNN evaluations here) and Phase C's raw-depth decision table (1.32× at 0.2%).
- **The arbiter is ready to confirm on its own,** with more seeds: it has passed on two single seeds (Phase C and C2).
