# Arbiter parameter sweep: no knob improves the arbiter by the required margin; the frozen arbiter is final

**Status:** final for this pre-registration. I've stopped here.

**Pre-registered:** `criteria/arbiter_sweep.yaml`, commit `6874d3b`. It was first committed in `8c8b90b`; `6874d3b` adds only the dry-run
disclosure, which covered the frozen arm only. Both commits came before the calibration and the run. No amendments after the run started.

**Code:** `usecases/sweep.py`. Every Part 1 run records the same code commit, `ca15bff`; the calibration was made at `6874d3b`, with
identical `usecases/` and `harness/`, which the runner checks.

**Part 1 seeds:** the development seeds, reused by instruction: CNNs 20263001–3, trial seeds 20263101–3, 3 × 300 = 900 trials per
condition. **Raw results:** `results/sweep_part1_seed<i>_<condition>.json`, `results/sweep_part1_calibration.json`, combined in
`results/sweep_part1.{json,md}`.

**Regression check:** the frozen arm's per-trial SSE equals the arbiter confirmation's arbiter in the six shared conditions, and the
FDI study's arbiter arm in intermittent_A and recovery, **exactly, in 24 of 24 files**. Its recalibrated k equals the confirmed k_arb
(0.8678).

**Design:**
- **Baseline:** the frozen arbiter (REPORT_ARBITER.md).
- **Knobs:** each varied alone; everything else frozen.
- **Recalibration:** k is recalibrated with the frozen procedure wherever the statistic or its target changes (K1, K2, K4, K5).
- **Conditions:** the six arbiter-confirmation conditions plus intermittent_A and recovery; all have the moving chair.
- **CNN:** change-triggered scheduling, the same rule for every arm.

**Selection rule (fixed in the criteria file):** per knob, a value is eligible if its healthy RMSE is ≤ 1.02× frozen and its healthy
false switches are ≤ 1% of region-frames. The best eligible value is the one with the lowest RMSE pooled over the 7 faulted conditions.
If that is within 2% of frozen, the frozen value is kept.

## Part 1: one table per knob (pooled; ratios are to frozen, paired bootstrap 95% CI)

The per-condition columns give each value's RMSE ratio to frozen.

### K1: false-alarm target used to calibrate k

| value | k | healthy RMSE / frozen (95% CI) | healthy false switches (region-frames) | pooled faulted RMSE (m) | / frozen (95% CI) | silent_A | sun_A | silent_B | silent_C | two_faults | intermittent_A | recovery | eligible |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| frozen | 0.8678 | 1.000 (1.000-1.000) | 0.00050 | 0.1076 | 1.000 (1.000-1.000) | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | yes |
| target region | 0.5471 | 1.002 (1.000-1.003) | 0.00912 | 0.1070 | 0.995 (0.994-0.995) | 0.994 | 0.994 | 1.013 | 1.041 | 0.995 | 0.996 | 0.994 | yes |

**Selection:** best eligible value target region (pooled faulted RMSE 0.995 x frozen); winner: **frozen** (within 2% of frozen: frozen kept)

Per seed (best eligible value, ratio): 20263001 target region 0.995; 20263002 target region 0.995; 20263003 target region 0.995

### K2: EWMA averaging speed (half-life)

| value | k | healthy RMSE / frozen (95% CI) | healthy false switches (region-frames) | pooled faulted RMSE (m) | / frozen (95% CI) | silent_A | sun_A | silent_B | silent_C | two_faults | intermittent_A | recovery | eligible |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| frozen | 0.8678 | 1.000 (1.000-1.000) | 0.00050 | 0.1076 | 1.000 (1.000-1.000) | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | yes |
| half-life x0.5 | 1.088 | 0.996 (0.994-0.998) | 0.00028 | 0.1107 | 1.029 (1.028-1.030) | 1.034 | 1.025 | 0.992 | 0.977 | 1.028 | 1.024 | 1.032 | yes |
| half-life x2 | 0.6735 | 0.997 (0.994-0.998) | 0.00101 | 0.1086 | 1.010 (1.009-1.010) | 1.003 | 1.003 | 0.998 | 1.001 | 1.004 | 1.024 | 1.015 | yes |
| half-life x4 | 0.5288 | 1.006 (1.003-1.010) | 0.00286 | 0.1119 | 1.040 (1.039-1.041) | 1.025 | 1.014 | 1.002 | 1.003 | 1.040 | 1.061 | 1.061 | yes |

**Selection:** best eligible value frozen (pooled faulted RMSE 1.000 x frozen); winner: **frozen**

Per seed (best eligible value, ratio): 20263001 frozen 1.000; 20263002 frozen 1.000; 20263003 frozen 1.000

### K3: switch-back rule

| value | k | healthy RMSE / frozen (95% CI) | healthy false switches (region-frames) | pooled faulted RMSE (m) | / frozen (95% CI) | silent_A | sun_A | silent_B | silent_C | two_faults | intermittent_A | recovery | eligible |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| frozen | 0.8678 | 1.000 (1.000-1.000) | 0.00050 | 0.1076 | 1.000 (1.000-1.000) | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | yes |
| clear 0.75k, hold 0 | 0.8678 | 1.002 (1.001-1.003) | 0.00057 | 0.1074 | 0.999 (0.998-0.999) | 0.997 | 0.998 | 1.005 | 1.021 | 0.998 | 1.001 | 0.998 | yes |
| clear 0.75k, hold 2 | 0.8678 | 1.002 (1.001-1.003) | 0.00078 | 0.1074 | 0.998 (0.998-0.999) | 0.997 | 0.998 | 1.007 | 1.022 | 0.998 | 1.001 | 0.998 | yes |
| clear 0.75k, hold 4 | 0.8678 | 1.002 (1.001-1.004) | 0.00131 | 0.1074 | 0.998 (0.998-0.999) | 0.997 | 0.998 | 1.012 | 1.046 | 0.998 | 1.000 | 0.998 | yes |
| clear 0.5k, hold 0 | 0.8678 | 1.002 (1.001-1.004) | 0.00076 | 0.1074 | 0.998 (0.998-0.999) | 0.996 | 0.997 | 1.010 | 1.044 | 0.998 | 1.002 | 0.998 | yes |
| clear 0.5k, hold 2 | 0.8678 | 1.002 (1.001-1.004) | 0.00088 | 0.1074 | 0.998 (0.998-0.998) | 0.996 | 0.997 | 1.010 | 1.044 | 0.997 | 1.002 | 0.998 | yes |
| clear 0.5k, hold 4 | 0.8678 | 1.002 (1.001-1.004) | 0.00134 | 0.1073 | 0.998 (0.998-0.998) | 0.996 | 0.997 | 1.012 | 1.051 | 0.997 | 1.001 | 0.998 | yes |

**Selection:** best eligible value clear 0.5k, hold 4 (pooled faulted RMSE 0.998 x frozen); winner: **frozen** (within 2% of frozen: frozen kept)

Per seed (best eligible value, ratio): 20263001 clear 0.5k, hold 4 0.998; 20263002 clear 0.5k, hold 4 0.998; 20263003 clear 0.5k, hold 4 0.998

### K4: clipping level for burst rejection

| value | k | healthy RMSE / frozen (95% CI) | healthy false switches (region-frames) | pooled faulted RMSE (m) | / frozen (95% CI) | silent_A | sun_A | silent_B | silent_C | two_faults | intermittent_A | recovery | eligible |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| frozen | 0.8678 | 1.000 (1.000-1.000) | 0.00050 | 0.1076 | 1.000 (1.000-1.000) | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | yes |
| clip x0.5 | 1.361 | 0.998 (0.996-1.000) | 0.00038 | 0.1140 | 1.060 (1.059-1.061) | 1.057 | 1.043 | 0.992 | 0.979 | 1.085 | 1.057 | 1.066 | yes |
| clip x2 | 0.9737 | 0.996 (0.994-0.998) | 0.00039 | 0.1169 | 1.087 (1.086-1.088) | 1.098 | 1.050 | 0.992 | 0.977 | 1.139 | 1.063 | 1.089 | yes |

**Selection:** best eligible value frozen (pooled faulted RMSE 1.000 x frozen); winner: **frozen**

Per seed (best eligible value, ratio): 20263001 frozen 1.000; 20263002 frozen 1.000; 20263003 frozen 1.000

### K5: variance-estimate fill rule

| value | k | healthy RMSE / frozen (95% CI) | healthy false switches (region-frames) | pooled faulted RMSE (m) | / frozen (95% CI) | silent_A | sun_A | silent_B | silent_C | two_faults | intermittent_A | recovery | eligible |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| frozen | 0.8678 | 1.000 (1.000-1.000) | 0.00050 | 0.1076 | 1.000 (1.000-1.000) | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | yes |
| fill drop | 3.128 | 1.018 (1.014-1.021) | 0.00073 | 0.1120 | 1.041 (1.040-1.042) | 1.034 | 1.032 | 0.993 | 0.984 | 1.050 | 1.054 | 1.043 | yes |

**Selection:** best eligible value frozen (pooled faulted RMSE 1.000 x frozen); winner: **frozen**

Per seed (best eligible value, ratio): 20263001 frozen 1.000; 20263002 frozen 1.000; 20263003 frozen 1.000

### RMSE by condition, every arm (m)

| arm | healthy | silent_A | sun_A | silent_B | silent_C | two_faults | intermittent_A | recovery |
|---|---|---|---|---|---|---|---|---|
| frozen (frozen) | 0.0210 | 0.1605 | 0.1057 | 0.0211 | 0.0214 | 0.1036 | 0.1296 | 0.1251 |
| K1-0 (target region) | 0.0211 | 0.1594 | 0.1050 | 0.0214 | 0.0223 | 0.1031 | 0.1290 | 0.1243 |
| K2-0 (half-life x0.5) | 0.0209 | 0.1659 | 0.1083 | 0.0209 | 0.0210 | 0.1065 | 0.1327 | 0.1291 |
| K2-1 (half-life x2) | 0.0210 | 0.1609 | 0.1060 | 0.0211 | 0.0215 | 0.1041 | 0.1327 | 0.1270 |
| K2-2 (half-life x4) | 0.0212 | 0.1646 | 0.1071 | 0.0211 | 0.0215 | 0.1077 | 0.1375 | 0.1327 |
| K3-0 (clear 0.75k, hold 0) | 0.0211 | 0.1600 | 0.1054 | 0.0212 | 0.0219 | 0.1034 | 0.1297 | 0.1249 |
| K3-1 (clear 0.75k, hold 2) | 0.0211 | 0.1600 | 0.1054 | 0.0212 | 0.0219 | 0.1034 | 0.1297 | 0.1249 |
| K3-2 (clear 0.75k, hold 4) | 0.0211 | 0.1600 | 0.1054 | 0.0214 | 0.0224 | 0.1034 | 0.1297 | 0.1248 |
| K3-3 (clear 0.5k, hold 0) | 0.0211 | 0.1598 | 0.1053 | 0.0213 | 0.0224 | 0.1034 | 0.1298 | 0.1248 |
| K3-4 (clear 0.5k, hold 2) | 0.0211 | 0.1598 | 0.1053 | 0.0213 | 0.0224 | 0.1034 | 0.1298 | 0.1248 |
| K3-5 (clear 0.5k, hold 4) | 0.0211 | 0.1598 | 0.1053 | 0.0214 | 0.0225 | 0.1033 | 0.1298 | 0.1248 |
| K4-0 (clip x0.5) | 0.0210 | 0.1696 | 0.1102 | 0.0209 | 0.0210 | 0.1124 | 0.1369 | 0.1334 |
| K4-1 (clip x2) | 0.0209 | 0.1762 | 0.1109 | 0.0209 | 0.0209 | 0.1181 | 0.1378 | 0.1361 |
| K5-0 (fill drop) | 0.0214 | 0.1660 | 0.1090 | 0.0210 | 0.0211 | 0.1088 | 0.1365 | 0.1304 |

## Selection outcome

| knob | best eligible value | pooled faulted RMSE vs frozen | winner |
|---|---|---|---|
| K1 target | per region-frame | 0.995 | **frozen** (within 2%) |
| K2 half-life | frozen | 1.000 | **frozen** |
| K3 switch-back | clear at 0.5k, hold 4 | 0.998 | **frozen** (within 2%) |
| K4 clip | frozen | 1.000 | **frozen** |
| K5 fill | frozen | 1.000 | **frozen** |

Every value was eligible (healthy RMSE ≤ 1.02×, false switches ≤ 1%). The best value is the same in every seed.

## Combined design and Part 2

No knob's winner differs from frozen, so **the tuned arbiter equals the frozen arbiter.** As the criteria file pre-registered, Part 2
(fresh seeds 20263201–3 / 20263301–3; criteria T1–T4) is **skipped**. Its CNNs were not trained, and T1–T4 were not evaluated.

**The frozen arbiter (REPORT_ARBITER.md) is the final design for the perfection test.**

## What the sweep shows

1. **The frozen settings are at or near the best for every knob tested.** No value improves pooled faulted RMSE by more than 0.5%, and
   most values make it worse.
2. **K1, the per-region-frame target, is the only knob with a consistent (small) gain,** 0.5% in every seed. It lowers k from 0.868 to
   0.547, which helps under A faults (0.994), but it switches more on healthy frames (0.91% of region-frames, close to the 1% limit)
   and costs 4.1% under silent_C.
3. **K3, hysteresis and hold, barely matter for A faults** (0.996–0.998). Holding longer hurts when B or C is faulted: up to 1.051
   under silent_C with clear-at 0.5k and a 4-frame hold. This fits the arbiter confirmation's finding that switches cluster at
   fault onsets: holding them makes them last longer.
4. **K2, faster or slower averaging, is worse.**
   - Faster (0.5× half-life) raises k (1.09) and loses 3% under A faults.
   - Slower (4×) lags fault onsets and ends: 6% worse on intermittent_A and recovery.
5. **K4, clipping at half or double the frozen level, is worse by 6–9%.**
   - Halving it raises k to 1.36.
   - Doubling it is worse under A faults and in two_faults (up to 1.14×) despite a similar k (0.97). A plausible reading, not tested:
     less clipping lets reprojection outliers at depth edges into the estimates.
6. **K5, dropping invalid pixels from the statistics, is worse** (1.041 pooled, 1.018 on healthy frames).
   - Its recalibrated k rose to 3.13, so it switches less under A faults.
   - REPORT_FDI.md suggested the A-value fill might explain that study's false flags. This sweep shows that removing the fill does
     not help the arbiter.

## Every loss or tie against frozen (Part 1, pooled)

- **Gains too small to be selected:** K1 per-region target 0.995; K3 variants 0.998–0.999.
- **Losses:**
  - K2 0.5× (1.029), 2× (1.010) and 4× (1.040);
  - K4 0.5× (1.060) and 2× (1.087);
  - K5 drop-invalid (1.041).
- **By condition:**
  - no value is better than frozen by more than 0.6% in any A-faulted condition (silent_A, sun_A, two_faults, intermittent_A,
    recovery);
  - several values are better under silent_B and silent_C (0.977–0.993) — those that switch less or later: faster averaging, both
    clip levels, drop-invalid;
  - the same values are worse under A faults.
- **Healthy RMSE:** within 0.996–1.006 for every value except K5 (1.018).

## Conclusion

No single setting of the five untested knobs improves the frozen arbiter by the pre-registered 2%. The best candidates gain 0.5% (K1)
and 0.2% (K3), and each costs something under a B or C fault. Every other value is worse. By the fixed rule the tuned design equals the
frozen one, so Part 2 was not run. **The frozen arbiter from REPORT_ARBITER.md stands as the final design.**
