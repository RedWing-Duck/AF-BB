# Arbiter region-size sensitivity: 8x8 is not beaten; smaller regions and both add-ons are worse

**Status:** final for this pre-registration. It is an exploratory sensitivity analysis of the frozen arbiter
(REPORT_ARBITER.md), not a new confirmation. I've stopped here.

**Pre-registered:** `criteria/arbiter_region.yaml`, commit `52c83bc`. It was first committed in `7f4a805`; `52c83bc` adds the dry-run
disclosure and a runner-only code change. Both commits came before the calibration and the run. No amendments after the run started.

**Code:** `usecases/region.py`. Every run records the same code commit, `629606b`; the calibration was made at `52c83bc`, with identical
`usecases/` and `harness/`, which the runner checks.

**Seeds:** the arbiter confirmation's committed CNNs and trial seeds were reused on purpose, so that every size is compared on identical
data: {20263001, 20263101}, {20263002, 20263102}, {20263003, 20263103}. 3 × 300 = 900 trials per condition.

**Raw results:** `results/region_seed<i>_<condition>.json`, `results/region_calibration.json`, combined in `results/region.{json,md}`.

**What changes between arms, and what doesn't:**
- **Only the arbiter's decision region changes.** Everything else is frozen (REPORT_ARBITER.md).
- **Estimator:** every size uses the frozen winsorized-EWMA triple-collocation estimator, with the same per-frame rate.
- **Window statistics:** computed exactly over each window rather than with a plain box filter, because the frozen estimator clips each
  sample against its own region's average (stated in the criteria file).
- **k:** recalibrated for every arm with the frozen 1%-per-frame procedure.
- **CNN scheduling:** change-triggered on 8×8 tiles for every arm, so CNN use is identical: 27.35 tiles per frame on healthy frames for
  every arm.

## Checks before and during the run

- **Regression check** (pre-registered, not a criterion): the 8×8 arm's per-trial SSE equals the arbiter confirmation's arbiter per-trial
  SSE **exactly in 18 of 18** condition × seed files. The recalibrated 8×8 k equals the confirmed k_arb (0.8678).
- **Dry checks before the run:**
  - The one in the criteria file: 50 trials, healthy, seed 0, all arms, timing and regression check only.
  - **Not in the criteria file:** after the calibration I ran three more tile8-only regression checks. Two were 2-trial runs; their
    result, False, is expected, because random draws are per 50-trial chunk. The third was 50-trial runs of silent_A (seed 1) and sun_A
    (seed 2): True. They printed only timing and the tile8 check. I did not add them to the criteria file, because that would have changed
    the criteria commit after the calibration.

## Pre-registered criteria and predictions (pooled; the same verdicts in every seed except P-mid)

| id | result | detail |
|---|---|---|
| R1: a size improves (≤ 0.95 × 8×8 in silent_A and sun_A; ≤ 1.02 × in healthy, silent_B, silent_C; false switches ≤ 1%) | **No size meets R1** | Every size passes the healthy, silent_B, silent_C and false-switch parts and fails the A-faulted part. The closest is 16×16 (silent_A 0.986, sun_A 0.998). |
| R2: 3×3 | **Does not meet R1** | **Isolation and onset fail; noise does not.** It switched on 69.8% of A's faulted pixel-frames against 98.9% for 8×8, because its calibrated k is 6.77 against 0.87. Its onset leak with A faulted is 1.37–1.50× 8×8's. False switches are lower, not higher (0.004% vs 0.050%). Healthy RMSE near edges is 0.991× 8×8 (0.986–0.996), so edges are not worse. |
| R3: best size | **None beats 8×8 by the R1 rule** | — |
| P-noise: 3×3 noisiest (more false switches or higher k) and worse healthy RMSE near edges | **Not confirmed** | Its k is higher (6.77), but its healthy edge RMSE is 0.991×, not worse. |
| P-mid: a size in 5×5–16×16 beats 8×8 in both silent_A and sun_A | **Confirmed pooled, by 16×16 only, by a small margin** | 16×16: silent_A 0.986 (0.985–0.988), sun_A 0.998 (0.996–0.999). It holds in seeds 20263001 and 20263003, not in 20263002. 5×5 and 9×9 are worse. |
| E1: edge-masked improves its base (≤ 0.95× in silent_A and sun_A; false switches ≤ +0.1 pp) | **No, for both bases** | 8×8 + edge: 1.539 and 1.485. 3×3 + edge: 1.034 and 1.027. |
| E2: edge masking closes the 3×3 vs 8×8 gap | **No** | healthy 0.996 → 0.998; silent_A 1.575 → 1.628; sun_A 1.505 → 1.546 |
| E3: startup baseline (reported) | **Negative, and refused in 48% of trials** | See below |

## RMSE by arm and condition, frames 10–39 (m)

| arm | healthy | silent_A | sun_A | silent_B | silent_C | two_faults |
|---|---|---|---|---|---|---|
| tile4 | 0.0209 | 0.2224 | 0.1378 | 0.0209 | 0.0210 | 0.1552 |
| tile8 | 0.0210 | 0.1605 | 0.1057 | 0.0211 | 0.0214 | 0.1036 |
| tile16 | 0.0209 | 0.1583 | 0.1054 | 0.0209 | 0.0210 | 0.1032 |
| win3 | 0.0209 | 0.2527 | 0.1590 | 0.0209 | 0.0210 | 0.1724 |
| win5 | 0.0210 | 0.2288 | 0.1431 | 0.0209 | 0.0210 | 0.1589 |
| win9 | 0.0209 | 0.1642 | 0.1079 | 0.0209 | 0.0209 | 0.1077 |
| tile8+edge | 0.0211 | 0.2469 | 0.1569 | 0.0213 | 0.0214 | 0.1701 |
| tile8+startup | 0.0209 | 0.2585 | 0.1632 | 0.0209 | 0.0209 | 0.1787 |
| tile8+edge+startup | 0.0210 | 0.2573 | 0.1635 | 0.0211 | 0.0210 | 0.1804 |
| win3+edge | 0.0210 | 0.2613 | 0.1634 | 0.0210 | 0.0210 | 0.1819 |
| win3+startup | 0.0209 | 0.3008 | 0.1925 | 0.0209 | 0.0209 | 0.2006 |
| win3+edge+startup | 0.0209 | 0.3008 | 0.1925 | 0.0209 | 0.0209 | 0.2007 |

## Ratio to 8×8 (paired bootstrap 95% CI)

| arm | healthy | silent_A | sun_A | silent_B | silent_C | two_faults |
|---|---|---|---|---|---|---|
| tile4 | 0.997 (0.994-0.998) | 1.386 (1.382-1.391) | 1.304 (1.299-1.309) | 0.992 (0.990-0.994) | 0.978 (0.974-0.982) | 1.498 (1.493-1.503) |
| tile16 | 0.996 (0.994-0.998) | 0.986 (0.985-0.988) | 0.998 (0.996-0.999) | 0.992 (0.990-0.994) | 0.979 (0.974-0.983) | 0.995 (0.993-0.998) |
| win3 | 0.996 (0.994-0.998) | 1.575 (1.569-1.580) | 1.505 (1.498-1.512) | 0.992 (0.990-0.994) | 0.978 (0.973-0.982) | 1.664 (1.657-1.670) |
| win5 | 0.997 (0.995-0.999) | 1.426 (1.421-1.430) | 1.354 (1.349-1.360) | 0.992 (0.990-0.994) | 0.977 (0.973-0.981) | 1.533 (1.528-1.539) |
| win9 | 0.996 (0.994-0.998) | 1.023 (1.022-1.024) | 1.021 (1.020-1.022) | 0.992 (0.990-0.994) | 0.977 (0.972-0.981) | 1.039 (1.037-1.041) |
| tile8+edge | 1.005 (1.000-1.010) | 1.539 (1.533-1.544) | 1.485 (1.476-1.494) | 1.010 (1.002-1.019) | 0.998 (0.987-1.010) | 1.642 (1.633-1.650) |
| tile8+startup | 0.996 (0.994-0.998) | 1.611 (1.606-1.616) | 1.545 (1.538-1.551) | 0.992 (0.990-0.994) | 0.977 (0.972-0.981) | 1.724 (1.718-1.730) |
| tile8+edge+startup | 0.999 (0.996-1.003) | 1.603 (1.598-1.608) | 1.547 (1.540-1.555) | 0.999 (0.993-1.005) | 0.981 (0.975-0.988) | 1.741 (1.733-1.748) |
| win3+edge | 0.998 (0.996-1.000) | 1.628 (1.624-1.633) | 1.546 (1.538-1.554) | 0.996 (0.994-0.999) | 0.981 (0.976-0.985) | 1.755 (1.748-1.763) |
| win3+startup | 0.996 (0.994-0.998) | 1.874 (1.867-1.882) | 1.822 (1.813-1.830) | 0.992 (0.990-0.994) | 0.977 (0.972-0.981) | 1.936 (1.929-1.943) |
| win3+edge+startup | 0.996 (0.994-0.998) | 1.875 (1.867-1.882) | 1.822 (1.813-1.831) | 0.992 (0.990-0.994) | 0.977 (0.972-0.981) | 1.937 (1.929-1.944) |

## Pixels within 2 px of a true depth edge (m)

| arm | healthy | silent_A | sun_A | silent_B | silent_C | two_faults |
|---|---|---|---|---|---|---|
| tile4 | 0.0293 | 0.3305 | 0.2231 | 0.0293 | 0.0294 | 0.1973 |
| tile8 | 0.0295 | 0.2865 | 0.2008 | 0.0298 | 0.0309 | 0.1632 |
| tile16 | 0.0293 | 0.2895 | 0.2030 | 0.0293 | 0.0293 | 0.1712 |
| win3 | 0.0293 | 0.3633 | 0.2459 | 0.0293 | 0.0294 | 0.2117 |
| win5 | 0.0293 | 0.3340 | 0.2272 | 0.0293 | 0.0293 | 0.1956 |
| win9 | 0.0293 | 0.2903 | 0.2038 | 0.0293 | 0.0293 | 0.1652 |
| tile8+edge | 0.0299 | 0.3613 | 0.2411 | 0.0301 | 0.0302 | 0.2167 |
| tile8+startup | 0.0293 | 0.3605 | 0.2453 | 0.0293 | 0.0293 | 0.2104 |
| tile8+edge+startup | 0.0295 | 0.3669 | 0.2455 | 0.0296 | 0.0295 | 0.2215 |
| win3+edge | 0.0294 | 0.3706 | 0.2473 | 0.0295 | 0.0295 | 0.2225 |
| win3+startup | 0.0293 | 0.3862 | 0.2627 | 0.0293 | 0.0293 | 0.2213 |
| win3+edge+startup | 0.0293 | 0.3863 | 0.2628 | 0.0293 | 0.0293 | 0.2215 |

## Interior pixels (m)

| arm | healthy | silent_A | sun_A | silent_B | silent_C | two_faults |
|---|---|---|---|---|---|---|
| tile4 | 0.0182 | 0.1842 | 0.1048 | 0.0182 | 0.0182 | 0.1422 |
| tile8 | 0.0182 | 0.1053 | 0.0598 | 0.0182 | 0.0182 | 0.0812 |
| tile16 | 0.0182 | 0.0988 | 0.0574 | 0.0182 | 0.0182 | 0.0760 |
| win3 | 0.0182 | 0.2147 | 0.1270 | 0.0182 | 0.0182 | 0.1606 |
| win5 | 0.0182 | 0.1923 | 0.1112 | 0.0182 | 0.0182 | 0.1478 |
| win9 | 0.0182 | 0.1098 | 0.0622 | 0.0182 | 0.0182 | 0.0867 |
| tile8+edge | 0.0182 | 0.2070 | 0.1261 | 0.0184 | 0.0184 | 0.1558 |
| tile8+startup | 0.0182 | 0.2244 | 0.1338 | 0.0182 | 0.0182 | 0.1695 |
| tile8+edge+startup | 0.0182 | 0.2200 | 0.1342 | 0.0182 | 0.0182 | 0.1680 |
| win3+edge | 0.0182 | 0.2243 | 0.1331 | 0.0182 | 0.0182 | 0.1697 |
| win3+startup | 0.0182 | 0.2742 | 0.1695 | 0.0182 | 0.0182 | 0.1949 |
| win3+edge+startup | 0.0182 | 0.2743 | 0.1695 | 0.0182 | 0.0182 | 0.1949 |

## Onset leak: RMSE over frames 10–12 (m)

| arm | healthy | silent_A | sun_A | silent_B | silent_C | two_faults |
|---|---|---|---|---|---|---|
| tile4 | 0.0233 | 0.3191 | 0.1898 | 0.0233 | 0.0233 | 0.2182 |
| tile8 | 0.0233 | 0.2436 | 0.1493 | 0.0243 | 0.0262 | 0.1633 |
| tile16 | 0.0233 | 0.2354 | 0.1438 | 0.0234 | 0.0237 | 0.1581 |
| win3 | 0.0233 | 0.3524 | 0.2048 | 0.0233 | 0.0233 | 0.2456 |
| win5 | 0.0233 | 0.3197 | 0.1926 | 0.0233 | 0.0233 | 0.2168 |
| win9 | 0.0233 | 0.2564 | 0.1620 | 0.0233 | 0.0233 | 0.1707 |
| tile8+edge | 0.0245 | 0.3709 | 0.2135 | 0.0252 | 0.0249 | 0.2593 |
| tile8+startup | 0.0233 | 0.3531 | 0.2088 | 0.0233 | 0.0233 | 0.2453 |
| tile8+edge+startup | 0.0238 | 0.3745 | 0.2154 | 0.0242 | 0.0238 | 0.2652 |
| win3+edge | 0.0236 | 0.3812 | 0.2180 | 0.0239 | 0.0239 | 0.2681 |
| win3+startup | 0.0233 | 0.4051 | 0.2303 | 0.0233 | 0.0233 | 0.2837 |
| win3+edge+startup | 0.0233 | 0.4051 | 0.2304 | 0.0233 | 0.0233 | 0.2837 |

## Add-ons against their own base (paired bootstrap 95% CI)

| arm / base | healthy | silent_A | sun_A | silent_B | silent_C | two_faults |
|---|---|---|---|---|---|---|
| tile8+edge / tile8 | 1.005 (1.000-1.010) | 1.539 (1.533-1.544) | 1.485 (1.476-1.494) | 1.010 (1.002-1.019) | 0.998 (0.987-1.010) | 1.642 (1.633-1.650) |
| tile8+startup / tile8 | 0.996 (0.994-0.998) | 1.611 (1.606-1.616) | 1.545 (1.538-1.551) | 0.992 (0.990-0.994) | 0.977 (0.972-0.981) | 1.724 (1.718-1.730) |
| tile8+edge+startup / tile8 | 0.999 (0.996-1.003) | 1.603 (1.598-1.608) | 1.547 (1.540-1.555) | 0.999 (0.993-1.005) | 0.981 (0.975-0.988) | 1.741 (1.733-1.748) |
| win3+edge / win3 | 1.002 (1.001-1.003) | 1.034 (1.033-1.035) | 1.027 (1.026-1.029) | 1.004 (1.003-1.006) | 1.003 (1.002-1.005) | 1.055 (1.054-1.057) |
| win3+startup / win3 | 1.000 (1.000-1.000) | 1.190 (1.188-1.193) | 1.211 (1.208-1.213) | 1.000 (1.000-1.000) | 0.999 (0.998-0.999) | 1.164 (1.162-1.166) |
| win3+edge+startup / win3 | 1.000 (1.000-1.000) | 1.191 (1.188-1.193) | 1.211 (1.208-1.213) | 1.000 (1.000-1.000) | 0.999 (0.998-0.999) | 1.164 (1.162-1.166) |

## Switching, calibrated k, compute

| arm | k | healthy false switches (pixel-frames) | A-faulted pixel-frames switched | startup refusals (trials) | est. FLOPs/frame (checks) | estimator wall-clock us/frame | CNN tiles/frame healthy |
|---|---|---|---|---|---|---|---|
| tile4 | 2.415 | 0.00013 | 0.8439 | 0 / - | 87,168 | 225 | 27.35 |
| tile8 | 0.8678 | 0.00050 | 0.9891 | 0 / - | 84,000 | 203 | 27.35 |
| tile16 | 0.4255 | 0.00136 | 0.9999 | 0 / - | 83,208 | 186 | 27.35 |
| win3 | 6.772 | 0.00004 | 0.6977 | 0 / - | 371,712 | 2446 | 27.35 |
| win5 | 3.044 | 0.00007 | 0.8253 | 0 / - | 814,080 | 5826 | 27.35 |
| win9 | 1.118 | 0.00018 | 0.9794 | 0 / - | 2,362,368 | 33404 | 27.35 |
| tile8+edge | 1.331 | 0.00095 | 0.7683 | 0 / - | 194,592 | 1040 | 27.35 |
| tile8+startup | 11.02 | 0.00013 | 0.5516 | 2604 / 5400 | 111,648 | 228 | 27.35 |
| tile8+edge+startup | 10.94 | 0.00025 | 0.6272 | 2604 / 5400 | 222,240 | 1066 | 27.35 |
| win3+edge | 7.593 | 0.00011 | 0.6537 | 0 / - | 556,032 | 3550 | 27.35 |
| win3+startup | 313.4 | 0.00000 | 0.0045 | 2604 / 5400 | 399,360 | 2422 | 27.35 |
| win3+edge+startup | 257 | 0.00000 | 0.0063 | 2604 / 5400 | 583,680 | 3590 | 27.35 |

**How to read this table:**
- **False switches** are the share of healthy pixel-frames on TC fusion.
- **"A-faulted pixel-frames switched"** is pooled over silent_A, sun_A and two_faults.
- **FLOPs** are hand-count estimates for the arbiter's checks only. One CNN tile is about 1.41 MFLOP.
- **Wall-clock** is numpy code, batched over 50 trials. It is secondary, and it is mostly the cost of materialising window samples.

## Why it came out this way (from the run's own numbers)

1. **The frozen calibration is not equally fair across region counts.** k is set so that at most 1% of healthy frames switch *any*
   region.
   - **Many small regions force a high k.** A frame has 48 decisions with 8×8 tiles, 192 with 4×4 and 3,072 with any sliding window.
     The per-frame maximum over many small, noisy regions pushes k up: 3×3 6.77, 5×5 3.04, 4×4 2.42, 9×9 1.12, 8×8 0.87, 16×16 0.43.
   - **A higher k means fewer correct switches.** The share of A's faulted pixel-frames switched falls in the same order: 3×3 69.8%,
     5×5 82.5%, 4×4 84.4%, 9×9 97.9%, 8×8 98.9%, 16×16 99.99%. A-faulted RMSE follows it.
   - **So small regions are held back by the threshold rule, not by noisier decisions as such.** At the same 1%-per-frame target, their
     per-pixel false-switch rate is 3–13× lower than 8×8's (4×4 0.013%, 3×3 0.004%, 5×5 0.007%, 9×9 0.018%, against 0.050%). A per-decision false-switch
     target would treat sizes differently. That is a design question the run doesn't answer.
2. **16×16 is marginally better with A faulted and at silent_C's onset.** It switches on essentially all of A's faulted pixel-frames and
   leaks less at onset (silent_A 0.2354 vs 0.2436 m over frames 10–12). It pays 0.14% healthy false switches (8×8: 0.05%), still far under
   1%. The gains (1.4% on silent_A, 0.2% on sun_A) are much smaller than R1's 5%.
3. **Every other size is slightly better than 8×8 when B or C fails** (0.977–0.992 in silent_B and silent_C). They switch less at the
   fault's onset. The arbiter confirmation traced its K3 failure (silent_C, 1.024× A alone) to switches clustered at that onset.
4. **Edge masking hurt 8×8 by 49–54% with A faulted.** Its recalibrated k rose to 1.33, and it switched on only 76.8% of A's faulted
   pixel-frames against 98.9%.
   - The run doesn't show which part of the masking rule causes this. Candidates: regions held at their previous decision when too
     few pixels remain, or false edges in the three-camera median where one camera is invalid. It would need a diagnostic.
   - On 3×3 the effect is small (1.03), because 3×3 already switched rarely.
5. **The startup baseline didn't work in this simulation, as the criteria file anticipated (E3).**
   - **Refused in 48% of trials.** 2,604 of 5,400 trials were refused, although the refusal factor was calibrated for 1% false refusals:
     2 of the 200 healthy calibration trials were refused. The calibration scene has no chair, while every study trial has the moving
     chair in its startup frames. That is the only difference between the two, so it is the likely cause, but untested.
   - **It suppresses switching.** Subtracting each pixel's startup disagreement leaves healthy statistics near zero, which made the
     recalibrated k 11.0 on 8×8 and 313 on 3×3. The 8×8 + startup arm switched on 55% of A's faulted pixel-frames and was 1.55–1.72× the
     8×8 error with A faulted.
   - **It helps slightly when B or C fails** (0.977–0.992 on 8×8), because switching less avoids the onset switches. As the criteria
     file says, a camera with fixed-pattern error on real hardware is a different situation, and this result does not rule the idea
     out there.
6. **Compute.** Sliding windows cost far more than tiles: estimated 0.37 MFLOP per frame for 3×3 and 2.36 MFLOP for 9×9, against 0.08
   MFLOP for 8×8. 9×9's checks alone exceed one CNN tile. Tile sizes all cost about the same.

## Every loss or tie against 8×8

- **4×4, 3×3, 5×5, 9×9:** worse with A faulted (1.02–1.66×). Tie or slightly better on healthy frames (0.996–0.997) and with B or C
  faulted (0.977–0.992).
- **16×16:** no losses; small gains (0.979–0.998 across all six conditions).
- **Edge-masked and startup add-ons:** worse with A faulted (1.03–1.74× their own base).
  - 8×8 + edge is also slightly worse on healthy frames (1.005) and silent_B (1.010).
  - The startup arms are slightly better with B or C faulted.
- **CNN compute:** identical for all arms, by design.

## Answer

In this simulation the confirmed 8×8 region is close to the best choice for the arbiter.
- **Smaller regions, down to a 3×3 window per pixel, decide worse.** They are not noisier in false switches. Under the frozen
  1%-per-frame calibration, many small regions force a much higher threshold, so they miss A's faults.
- **16×16 is marginally better** (at most 2.1%, in silent_C), far short of the pre-registered 5% improvement.
- **Neither add-on helps.** Edge masking and the startup baseline both reduce correct switching when the reference camera fails. The
  startup baseline was also refused in half the trials, because the moving chair is present during startup.
- **Open design question:** whether a per-decision rather than per-frame false-switch target changes the ranking of region sizes. It
  would need its own pre-registration.
