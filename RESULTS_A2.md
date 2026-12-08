# RESULTS_A2: sloped-surface reprojection and triangle layout (Study A2, Focus 1)

Pre-registration: `criteria/agreed_scene_a2.yaml`, committed in 355b8ce before the run (approved 2026-09-30).
Code: 4ceaf86; every cell records code and criteria commit 355b8ce, clean tree.
Regression check before the run: the control arm reproduced Study A's stored per-trial arrays for trials 0-49 exactly.
Run: 4 cells (line / triangle x rho 0 / 0.9), 300 trials each, 17 scenes, three reprojection arms on the same recordings,
trial seed base 20264300. Wall time 1181-1191 s per cell on 4 processes; peak memory 847-848 MB per worker.
Analysis: `agreed_scene/report_a2.py` computes every number; it was written during the run and committed unchanged before
any result was seen. `agreed_scene/tables_a2.py` only formats them.
Outputs: `results/agreed_scene_a2/summary.json` and `tables.md`. The arrays are git-ignored; sha256 checksums are in
`results/agreed_scene_a2/MANIFEST_npz.txt`.

95% CIs are percentile intervals from a trial-block bootstrap (seed 20264399): 2000 resamples for B1 and B2, 500 for the
descriptive medians.

The arms are:
- **perp:** Study A's reprojection.
- **slope_data:** the primary slope arm. The normal comes from A's 3 x 3 neighbourhood with the data-derived edge flag.
- **slope_truth:** sensitivity. The same, with the truth-based edge flag.

## Verdicts (rho = 0)

| item | rule | result | verdict |
|---|---|---|---|
| **B1** | line layout, vertical-axis angled boards, edges excluded (data flag), slope_data: d_BC/(d_AB+d_AC) <= 0.6 and abs(v_A/noise_A - 1) <= 0.30 | ratio 0.512 [0.509, 0.514] (perp: 1.036 [1.003, 1.067]); v_A/noise_A - 1 = 0.002 [-0.003, 0.007] (perp: -1.178 [-1.331, -1.016]) | **PASS** |
| **B2** | line layout: abs(change in pooled pair agreement, slope_data - perp) <= 0.005 on flat boards and on step targets | flat -0.000003 [-0.000008, +0.000003]; step -0.0019 [-0.0051, +0.0010] | **PASS** (the step CI's lower end, -0.0051, just crosses -0.005) |
| B3 | descriptive | see below | - |
| P1 | B1 passes | | holds |
| P2 | truth-flagged (edge) zones, all scenes, line: each d and the edge disagreement rate under slope_data within 10% of perp | d_AB -0.069, d_AC +0.147, d_BC +0.296, edge rate +0.012 | **does not hold** (slope_data makes d_AC and d_BC at edges worse, not unchanged) |
| P3 | (a) reprojection effect >= 3x layout effect; (b) with slope_data every sensor's median within [0.7, 1.3], both layouts, both tilt axes | (a) 1.184 against 0.457, ratio **2.59**; (b) all twelve medians 0.942-1.022 | **does not hold** (part a fails; part b holds) |

B1 with the truth-based edge flag gives ratio 0.502 [0.500, 0.503] and v_A/noise_A - 1 = -0.003 [-0.007, 0.001].

## What the numbers say

1. **The locally-perpendicular assumption was the cause of the angled-board excess, and the slope fixes it.**
   - On the vertical-axis angled boards (line layout, rho 0, edges excluded) d_BC/(d_AB+d_AC) falls from 1.036 to 0.512,
     against 0.5 for independent equal noise.
   - A's estimate goes from -54 mm^2 to 302 mm^2, against a noise variance of 302 mm^2.
   - The per-unit medians at 1 zone x 30 frames go from -0.16 / 4.09 / 4.36 to 0.97 / 1.02 / 0.94 (v / noise, A, B, C).
2. **Pooled over all 17 scenes the slope raises A1's agreement** (line, rho 0): 0.9653 -> 0.9794 (slope_data) and 0.9828
   (slope_truth).
   - The 'elsewhere' disagreement rate falls from 0.0216 to 0.0065, and close range from 0.026 to 0.0074.
   - For the first time in Study A or A2, pooled difference-form TC meets its tolerance: at 1 zone x 30 frames, for both
     slope arms, both layouts, at rho = 0. At rho 0.9 it meets nowhere, as in Study A: the shared error hides 90% of the
     variance (v/full about 0.11-0.13).
3. **On the desk the data-derived flag makes things worse.**
   - With slope_data, the desk's non-flagged zones have d_AB 43846 and d_BC 93803 mm^2, against 3430 and 1679 with perp.
     With slope_truth they are 3137 and 1639.
   - Desk agreement: perp 0.887, slope_data 0.877, slope_truth 0.915.
   - That is what fails P2. The pooled edge-zone d's (+15% d_AC, +30% d_BC) are dominated by the desk. On the angled boards
     and step targets the slope reduces the edge-zone d's.
   - Post hoc, not tested: the data flag misses desk boundaries the truth flag catches (1751 truth-only against 1912
     data-only zone-scenes; see the flag table). Normals fitted across them, or on the tabletop seen at a grazing angle
     where d . n is small, make t = (p . n)/(d . n) amplify differences.
4. **Layout.** The triangle changes which sensor gets the geometric error but does not remove it with perp.
   - With perp, the triangle's medians on the vertical-axis boards are 0.46 / 2.49 / 2.75 (line: -0.16 / 4.09 / 4.36).
   - On the horizontal-axis boards they are 2.51 / 1.23 / 1.31. A, alone at the apex, is now the odd one out.
   - With slope_data, both layouts give 0.94-1.02 on both tilt axes.
   - The reprojection effect (1.18) is 2.6x the layout effect (0.46), short of the pre-registered 3x.
5. **Line layout, horizontal-axis boards, perp.** The medians are 1.15-1.20 and agreement is 0.989, not the zero error
   the unit test showed. The unit test had no misalignment.
   - Post hoc: with up to 1 deg of pitch misalignment, B's and C's points land a fraction of a zone above or below A's
     zone centre on a 45 deg slope. The perpendicular assumption then errs.
6. **The two edge flags disagree on 4.1% (line) and 4.9% (triangle) of valid A zone-scenes.**
   - Most disagreements are truth-only: angled_100 and angledh_100 (the far board boundary, 1932 and 1702 zone-scenes over
     300 trials, line), step_50 and the desk.
   - Data-only flags are mostly on the desk and step_100.
   - Fitted normals were used in 86% of zone-scenes (slope_data) and 83-84% (slope_truth).

## B3: median v / noise at 1 zone x 30 frames, angled boards, edges excluded (data flag), rho = 0

| layout | arm | vertical tilt: A, B, C | horizontal tilt: A, B, C |
|---|---|---|---|
| line | perp | -0.164 / 4.088 / 4.362 | 1.153 / 1.196 / 1.169 |
| line | slope_data | 0.967 / 1.022 / 0.942 | 0.971 / 0.973 / 0.974 |
| line | slope_truth | 0.960 / 1.025 / 0.956 | 0.975 / 0.977 / 0.976 |
| triangle | perp | 0.456 / 2.490 / 2.751 | 2.511 / 1.228 / 1.312 |
| triangle | slope_data | 0.971 / 0.981 / 0.971 | 0.971 / 0.948 / 0.947 |
| triangle | slope_truth | 0.970 / 0.982 / 0.979 | 0.978 / 0.949 / 0.948 |

The CIs, the truth-flag version and rho = 0.9 are in the tables below.

## Limitations

- **Static scenes only.** The slope normal and the data edge flag use A's points averaged over the scene's 60 frames. A
  moving platform cannot do this: its normals would come from single frames or short windows, with A's per-frame noise
  tilting the plane and correlating B's and C's values with A's noise.
- **Fixed flag thresholds.** The data flag's 5 cm and its one-half two-target share are fixed choices. On the desk this
  flag is clearly worse than the truth flag.
- **Frames are independent**, as in Study A. Healthy conditions only; simulation only.

## Every loss or tie

- P2 does not hold: the slope worsens edge-zone d_AC and d_BC, driven by the desk.
- P3 part (a) fails, at a ratio of 2.6 against 3.
- B2's step difference (-0.0019) passes on its point estimate, but its CI reaches -0.0051.
- slope_data lowers desk agreement (0.887 -> 0.877).
- At rho = 0.9 TC meets nowhere in any arm.
- The triangle with perp still produces a negative median for A on the vertical-axis boards at rho 0.9 (-0.26).

---

# Full tables

## Pair agreement within 3 sigma (A1's measure), zone-frames valid on all three, pooled over the 17 scenes

| cell | arm | pooled | 95% CI | AB | AC | BC | flat | angled_v | angled_h | step | desk |
|---|---|---|---|---|---|---|---|---|---|---|---|
| line_rho0 | perp | 0.9653 | [0.9644, 0.9662] | 0.9714 | 0.9753 | 0.9491 | 0.9973 | 0.8915 | 0.9892 | 0.9217 | 0.8873 |
| line_rho0 | slope_data | 0.9794 | [0.9789, 0.9799] | 0.9775 | 0.9827 | 0.9779 | 0.9973 | 0.9971 | 0.9972 | 0.9198 | 0.8770 |
| line_rho0 | slope_truth | 0.9828 | [0.9824, 0.9831] | 0.9827 | 0.9859 | 0.9797 | 0.9973 | 0.9947 | 0.9967 | 0.9306 | 0.9151 |
| triangle_rho0 | perp | 0.9684 | [0.9675, 0.9694] | 0.9723 | 0.9745 | 0.9585 | 0.9973 | 0.9519 | 0.9439 | 0.9390 | 0.8584 |
| triangle_rho0 | slope_data | 0.9829 | [0.9823, 0.9835] | 0.9821 | 0.9871 | 0.9795 | 0.9973 | 0.9972 | 0.9974 | 0.9448 | 0.8661 |
| triangle_rho0 | slope_truth | 0.9832 | [0.9828, 0.9837] | 0.9837 | 0.9860 | 0.9800 | 0.9973 | 0.9965 | 0.9961 | 0.9403 | 0.8898 |
| line_rho9 | perp | 0.9736 | [0.9728, 0.9744] | 0.9785 | 0.9841 | 0.9581 | 0.9991 | 0.9335 | 0.9979 | 0.9255 | 0.8893 |
| line_rho9 | slope_data | 0.9816 | [0.9811, 0.9822] | 0.9794 | 0.9855 | 0.9800 | 0.9991 | 0.9993 | 0.9993 | 0.9243 | 0.8785 |
| line_rho9 | slope_truth | 0.9853 | [0.9850, 0.9856] | 0.9847 | 0.9890 | 0.9821 | 0.9991 | 0.9990 | 0.9993 | 0.9342 | 0.9177 |
| triangle_rho9 | perp | 0.9782 | [0.9774, 0.9790] | 0.9811 | 0.9844 | 0.9692 | 0.9993 | 0.9833 | 0.9730 | 0.9418 | 0.8614 |
| triangle_rho9 | slope_data | 0.9857 | [0.9851, 0.9863] | 0.9846 | 0.9903 | 0.9822 | 0.9993 | 0.9996 | 0.9997 | 0.9511 | 0.8690 |
| triangle_rho9 | slope_truth | 0.9858 | [0.9854, 0.9862] | 0.9859 | 0.9889 | 0.9826 | 0.9993 | 0.9996 | 0.9997 | 0.9430 | 0.8933 |

## B3: median per-unit estimate v / noise variance at 1 zone x 30 frames, angled boards, edges excluded

Data-derived edge flag (primary); truth-based flag in the second table. 95% CIs from 500 trial-block resamples.


**data flag**

| cell | arm | tilt axis | A | B | C | units |
|---|---|---|---|---|---|---|
| line_rho0 | perp | vertical | -0.164 [-0.347, 0.038] | 4.088 [3.772, 4.389] | 4.362 [4.003, 4.697] | 70801 |
| line_rho0 | perp | horizontal | 1.153 [1.102, 1.203] | 1.196 [1.145, 1.251] | 1.169 [1.120, 1.222] | 72204 |
| line_rho0 | slope_data | vertical | 0.967 [0.964, 0.971] | 1.022 [1.017, 1.027] | 0.942 [0.938, 0.946] | 70801 |
| line_rho0 | slope_data | horizontal | 0.971 [0.967, 0.975] | 0.973 [0.968, 0.979] | 0.974 [0.969, 0.979] | 72204 |
| line_rho0 | slope_truth | vertical | 0.960 [0.956, 0.964] | 1.025 [1.020, 1.030] | 0.956 [0.950, 0.961] | 70801 |
| line_rho0 | slope_truth | horizontal | 0.975 [0.970, 0.979] | 0.977 [0.971, 0.983] | 0.976 [0.971, 0.981] | 72204 |
| triangle_rho0 | perp | vertical | 0.456 [0.363, 0.558] | 2.490 [2.273, 2.725] | 2.751 [2.499, 2.989] | 73476 |
| triangle_rho0 | perp | horizontal | 2.511 [2.333, 2.665] | 1.228 [1.145, 1.336] | 1.312 [1.215, 1.433] | 73822 |
| triangle_rho0 | slope_data | vertical | 0.971 [0.967, 0.975] | 0.981 [0.976, 0.985] | 0.971 [0.966, 0.976] | 73476 |
| triangle_rho0 | slope_data | horizontal | 0.971 [0.968, 0.976] | 0.948 [0.943, 0.952] | 0.947 [0.943, 0.951] | 73822 |
| triangle_rho0 | slope_truth | vertical | 0.970 [0.966, 0.975] | 0.982 [0.977, 0.986] | 0.979 [0.973, 0.986] | 73476 |
| triangle_rho0 | slope_truth | horizontal | 0.978 [0.973, 0.982] | 0.949 [0.945, 0.954] | 0.948 [0.943, 0.952] | 73822 |
| line_rho9 | perp | vertical | -0.983 [-1.171, -0.772] | 3.594 [3.187, 3.918] | 3.896 [3.514, 4.258] | 70912 |
| line_rho9 | perp | horizontal | 0.271 [0.218, 0.330] | 0.442 [0.359, 0.540] | 0.408 [0.334, 0.518] | 72221 |
| line_rho9 | slope_data | vertical | 0.103 [0.102, 0.104] | 0.128 [0.125, 0.132] | 0.116 [0.113, 0.120] | 70912 |
| line_rho9 | slope_data | horizontal | 0.105 [0.104, 0.106] | 0.118 [0.116, 0.121] | 0.119 [0.116, 0.121] | 72221 |
| line_rho9 | slope_truth | vertical | 0.102 [0.100, 0.103] | 0.128 [0.125, 0.132] | 0.119 [0.115, 0.123] | 70912 |
| line_rho9 | slope_truth | horizontal | 0.105 [0.104, 0.106] | 0.119 [0.117, 0.122] | 0.119 [0.117, 0.122] | 72221 |
| triangle_rho9 | perp | vertical | -0.263 [-0.364, -0.151] | 1.702 [1.497, 1.900] | 2.042 [1.789, 2.288] | 73517 |
| triangle_rho9 | perp | horizontal | 1.852 [1.621, 2.095] | 0.270 [0.187, 0.401] | 0.352 [0.256, 0.484] | 73814 |
| triangle_rho9 | slope_data | vertical | 0.105 [0.103, 0.106] | 0.108 [0.107, 0.110] | 0.104 [0.102, 0.106] | 73517 |
| triangle_rho9 | slope_data | horizontal | 0.109 [0.107, 0.110] | 0.101 [0.100, 0.103] | 0.101 [0.099, 0.102] | 73814 |
| triangle_rho9 | slope_truth | vertical | 0.104 [0.103, 0.106] | 0.108 [0.107, 0.110] | 0.105 [0.103, 0.107] | 73517 |
| triangle_rho9 | slope_truth | horizontal | 0.109 [0.107, 0.110] | 0.102 [0.100, 0.103] | 0.101 [0.099, 0.102] | 73814 |

**truth flag**

| cell | arm | tilt axis | A | B | C | units |
|---|---|---|---|---|---|---|
| line_rho0 | perp | vertical | -0.222 [-0.404, -0.015] | 4.232 [3.902, 4.534] | 4.401 [4.052, 4.737] | 67286 |
| line_rho0 | perp | horizontal | 1.150 [1.101, 1.199] | 1.192 [1.143, 1.246] | 1.166 [1.119, 1.218] | 68870 |
| line_rho0 | slope_data | vertical | 0.966 [0.963, 0.970] | 1.010 [1.006, 1.014] | 0.939 [0.934, 0.944] | 67286 |
| line_rho0 | slope_data | horizontal | 0.969 [0.965, 0.973] | 0.970 [0.964, 0.975] | 0.970 [0.965, 0.976] | 68870 |
| line_rho0 | slope_truth | vertical | 0.966 [0.963, 0.970] | 1.010 [1.006, 1.015] | 0.938 [0.934, 0.943] | 67286 |
| line_rho0 | slope_truth | horizontal | 0.969 [0.965, 0.972] | 0.970 [0.964, 0.975] | 0.970 [0.965, 0.976] | 68870 |
| triangle_rho0 | perp | vertical | 0.421 [0.324, 0.523] | 2.573 [2.345, 2.809] | 2.815 [2.568, 3.060] | 70097 |
| triangle_rho0 | perp | horizontal | 2.526 [2.350, 2.686] | 1.224 [1.142, 1.331] | 1.312 [1.214, 1.435] | 71319 |
| triangle_rho0 | slope_data | vertical | 0.968 [0.964, 0.972] | 0.973 [0.968, 0.978] | 0.969 [0.964, 0.974] | 70097 |
| triangle_rho0 | slope_data | horizontal | 0.968 [0.964, 0.972] | 0.945 [0.941, 0.950] | 0.946 [0.941, 0.949] | 71319 |
| triangle_rho0 | slope_truth | vertical | 0.968 [0.964, 0.972] | 0.973 [0.968, 0.978] | 0.969 [0.964, 0.974] | 70097 |
| triangle_rho0 | slope_truth | horizontal | 0.968 [0.964, 0.972] | 0.945 [0.941, 0.950] | 0.946 [0.941, 0.949] | 71319 |
| line_rho9 | perp | vertical | -1.030 [-1.228, -0.819] | 3.763 [3.360, 4.088] | 3.953 [3.581, 4.306] | 67394 |
| line_rho9 | perp | horizontal | 0.273 [0.221, 0.333] | 0.450 [0.367, 0.549] | 0.416 [0.342, 0.526] | 68887 |
| line_rho9 | slope_data | vertical | 0.103 [0.101, 0.104] | 0.125 [0.122, 0.128] | 0.116 [0.113, 0.120] | 67394 |
| line_rho9 | slope_data | horizontal | 0.104 [0.104, 0.105] | 0.117 [0.115, 0.120] | 0.118 [0.116, 0.121] | 68887 |
| line_rho9 | slope_truth | vertical | 0.103 [0.101, 0.104] | 0.125 [0.122, 0.128] | 0.116 [0.113, 0.120] | 67394 |
| line_rho9 | slope_truth | horizontal | 0.104 [0.104, 0.105] | 0.118 [0.115, 0.120] | 0.118 [0.116, 0.121] | 68887 |
| triangle_rho9 | perp | vertical | -0.295 [-0.395, -0.183] | 1.786 [1.577, 1.996] | 2.111 [1.867, 2.357] | 70140 |
| triangle_rho9 | perp | horizontal | 1.884 [1.645, 2.130] | 0.268 [0.183, 0.400] | 0.351 [0.258, 0.486] | 71307 |
| triangle_rho9 | slope_data | vertical | 0.104 [0.103, 0.106] | 0.107 [0.105, 0.108] | 0.104 [0.102, 0.105] | 70140 |
| triangle_rho9 | slope_data | horizontal | 0.107 [0.106, 0.109] | 0.101 [0.100, 0.103] | 0.101 [0.099, 0.102] | 71307 |
| triangle_rho9 | slope_truth | vertical | 0.104 [0.103, 0.106] | 0.107 [0.105, 0.108] | 0.103 [0.102, 0.105] | 70140 |
| triangle_rho9 | slope_truth | horizontal | 0.107 [0.106, 0.109] | 0.101 [0.100, 0.103] | 0.101 [0.099, 0.102] | 71307 |

## Mean squared differences (mm^2) and difference-form estimates, by group and zone set (rho = 0)

| cell | arm | group | zone set | samples | d_AB | d_AC | d_BC | d_BC/(d_AB+d_AC) | v_A | v_B | v_C | noise A, B, C |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| line_rho0 | perp | flat | all | 8158898 | 932 | 933 | 933 | 0.500 | 466 | 466 | 467 | 467 467 467 |
| line_rho0 | perp | flat | no_data_edge | 8158898 | 932 | 933 | 933 | 0.500 | 466 | 466 | 467 | 467 467 467 |
| line_rho0 | perp | flat | no_truth_edge | 8158898 | 932 | 933 | 933 | 0.500 | 466 | 466 | 467 | 467 467 467 |
| line_rho0 | perp | angled_v | all | 2014850 | 1445 | 1520 | 3072 | 1.036 | -54 | 1498 | 1573 | 302 313 289 |
| line_rho0 | perp | angled_v | no_data_edge | 2014850 | 1445 | 1520 | 3072 | 1.036 | -54 | 1498 | 1573 | 302 313 289 |
| line_rho0 | perp | angled_v | no_truth_edge | 1919296 | 1350 | 1370 | 2881 | 1.059 | -81 | 1431 | 1450 | 268 279 256 |
| line_rho0 | perp | angled_v | truth_edge_only | 95554 | 3345 | 4537 | 6902 | 0.876 | 490 | 2855 | 4047 | 977 1006 936 |
| line_rho0 | perp | angled_h | all | 2113265 | 853 | 834 | 864 | 0.512 | 412 | 441 | 422 | 296 296 295 |
| line_rho0 | perp | angled_h | no_data_edge | 2113265 | 853 | 834 | 864 | 0.512 | 412 | 441 | 422 | 296 296 295 |
| line_rho0 | perp | angled_h | no_truth_edge | 2023933 | 753 | 739 | 762 | 0.511 | 365 | 388 | 374 | 265 265 265 |
| line_rho0 | perp | angled_h | truth_edge_only | 89332 | 3117 | 2996 | 3174 | 0.519 | 1470 | 1647 | 1526 | 985 982 982 |
| line_rho0 | perp | step | all | 2142504 | 2989 | 1640 | 2970 | 0.642 | 830 | 2160 | 810 | 354 344 355 |
| line_rho0 | perp | step | no_data_edge | 1892820 | 2196 | 1470 | 2035 | 0.555 | 816 | 1380 | 655 | 337 333 337 |
| line_rho0 | perp | step | no_truth_edge | 1667745 | 733 | 706 | 731 | 0.508 | 354 | 379 | 353 | 353 353 354 |
| line_rho0 | perp | step | truth_edge_only | 474759 | 10916 | 4920 | 10833 | 0.684 | 2502 | 8415 | 2419 | 355 314 362 |
| line_rho0 | perp | desk | all | 898527 | 7899 | 53484 | 47404 | 0.772 | 6989 | 909 | 46494 | 282 277 302 |
| line_rho0 | perp | desk | no_data_edge | 679969 | 3430 | 3673 | 1679 | 0.236 | 2712 | 718 | 961 | 273 272 272 |
| line_rho0 | perp | desk | no_truth_edge | 709093 | 889 | 838 | 931 | 0.539 | 398 | 491 | 440 | 335 335 335 |
| line_rho0 | perp | desk | truth_edge_only | 189434 | 34136 | 250550 | 221362 | 0.778 | 31662 | 2473 | 218888 | 83 61 180 |
| line_rho0 | slope_data | flat | all | 8158898 | 933 | 933 | 933 | 0.500 | 466 | 466 | 467 | 467 467 467 |
| line_rho0 | slope_data | flat | no_data_edge | 8158898 | 933 | 933 | 933 | 0.500 | 466 | 466 | 467 | 467 467 467 |
| line_rho0 | slope_data | flat | no_truth_edge | 8158898 | 933 | 933 | 933 | 0.500 | 466 | 466 | 467 | 467 467 467 |
| line_rho0 | slope_data | angled_v | all | 2014850 | 649 | 589 | 634 | 0.512 | 302 | 347 | 287 | 302 314 289 |
| line_rho0 | slope_data | angled_v | no_data_edge | 2014850 | 649 | 589 | 634 | 0.512 | 302 | 347 | 287 | 302 314 289 |
| line_rho0 | slope_data | angled_v | no_truth_edge | 1919296 | 553 | 519 | 538 | 0.502 | 267 | 286 | 252 | 268 279 256 |
| line_rho0 | slope_data | angled_v | truth_edge_only | 95554 | 2576 | 1992 | 2558 | 0.560 | 1005 | 1571 | 987 | 977 1006 936 |
| line_rho0 | slope_data | angled_h | all | 2113265 | 601 | 599 | 602 | 0.502 | 299 | 302 | 300 | 296 296 295 |
| line_rho0 | slope_data | angled_h | no_data_edge | 2113265 | 601 | 599 | 602 | 0.502 | 299 | 302 | 300 | 296 296 295 |
| line_rho0 | slope_data | angled_h | no_truth_edge | 2023933 | 531 | 530 | 531 | 0.500 | 265 | 266 | 265 | 265 265 265 |
| line_rho0 | slope_data | angled_h | truth_edge_only | 89332 | 2168 | 2162 | 2207 | 0.510 | 1061 | 1106 | 1100 | 985 982 982 |
| line_rho0 | slope_data | step | all | 2142504 | 2122 | 1305 | 1856 | 0.542 | 785 | 1336 | 520 | 354 344 356 |
| line_rho0 | slope_data | step | no_data_edge | 1892820 | 1501 | 1136 | 1167 | 0.442 | 735 | 766 | 401 | 337 333 338 |
| line_rho0 | slope_data | step | no_truth_edge | 1667745 | 840 | 784 | 774 | 0.477 | 425 | 415 | 359 | 353 353 354 |
| line_rho0 | slope_data | step | truth_edge_only | 474759 | 6625 | 3135 | 5655 | 0.579 | 2052 | 4573 | 1083 | 355 314 363 |
| line_rho0 | slope_data | desk | all | 898527 | 38583 | 79810 | 117507 | 0.993 | 443 | 38140 | 79367 | 282 277 302 |
| line_rho0 | slope_data | desk | no_data_edge | 679969 | 43846 | 38522 | 93803 | 1.139 | -5717 | 49563 | 44239 | 273 272 272 |
| line_rho0 | slope_data | desk | no_truth_edge | 709093 | 37858 | 22083 | 65572 | 1.094 | -2816 | 40674 | 24898 | 335 335 335 |
| line_rho0 | slope_data | desk | truth_edge_only | 189434 | 41294 | 295896 | 311909 | 0.925 | 12641 | 28654 | 283255 | 83 61 180 |
| line_rho0 | slope_truth | flat | all | 8158898 | 933 | 933 | 933 | 0.500 | 466 | 466 | 467 | 467 467 467 |
| line_rho0 | slope_truth | flat | no_data_edge | 8158898 | 933 | 933 | 933 | 0.500 | 466 | 466 | 467 | 467 467 467 |
| line_rho0 | slope_truth | flat | no_truth_edge | 8158898 | 933 | 933 | 933 | 0.500 | 466 | 466 | 467 | 467 467 467 |
| line_rho0 | slope_truth | angled_v | all | 2014850 | 684 | 709 | 837 | 0.601 | 278 | 406 | 431 | 302 314 289 |
| line_rho0 | slope_truth | angled_v | no_data_edge | 2014850 | 684 | 709 | 837 | 0.601 | 278 | 406 | 431 | 302 314 289 |
| line_rho0 | slope_truth | angled_v | no_truth_edge | 1919296 | 553 | 519 | 538 | 0.502 | 267 | 286 | 252 | 268 279 256 |
| line_rho0 | slope_truth | angled_v | truth_edge_only | 95554 | 3314 | 4509 | 6838 | 0.874 | 492 | 2822 | 4017 | 977 1006 936 |
| line_rho0 | slope_truth | angled_h | all | 2113265 | 640 | 634 | 642 | 0.504 | 316 | 324 | 318 | 296 296 295 |
| line_rho0 | slope_truth | angled_h | no_data_edge | 2113265 | 640 | 634 | 642 | 0.504 | 316 | 324 | 318 | 296 296 295 |
| line_rho0 | slope_truth | angled_h | no_truth_edge | 2023933 | 531 | 530 | 531 | 0.500 | 265 | 266 | 265 | 265 265 265 |
| line_rho0 | slope_truth | angled_h | truth_edge_only | 89332 | 3109 | 2992 | 3168 | 0.519 | 1466 | 1643 | 1526 | 985 982 982 |
| line_rho0 | slope_truth | step | all | 2142504 | 2688 | 1276 | 2901 | 0.732 | 532 | 2157 | 744 | 354 344 356 |
| line_rho0 | slope_truth | step | no_data_edge | 1892820 | 1894 | 1110 | 1970 | 0.656 | 517 | 1377 | 593 | 337 333 338 |
| line_rho0 | slope_truth | step | no_truth_edge | 1667745 | 733 | 707 | 732 | 0.509 | 354 | 379 | 353 | 353 353 354 |
| line_rho0 | slope_truth | step | truth_edge_only | 474759 | 9556 | 3276 | 10519 | 0.820 | 1156 | 8400 | 2119 | 355 314 362 |
| line_rho0 | slope_truth | desk | all | 898527 | 7058 | 52426 | 47372 | 0.796 | 6056 | 1002 | 46370 | 282 277 302 |
| line_rho0 | slope_truth | desk | no_data_edge | 679969 | 3137 | 3300 | 1639 | 0.255 | 2399 | 738 | 901 | 273 272 272 |
| line_rho0 | slope_truth | desk | no_truth_edge | 709093 | 797 | 752 | 843 | 0.544 | 353 | 444 | 399 | 335 335 335 |
| line_rho0 | slope_truth | desk | truth_edge_only | 189434 | 30494 | 245854 | 221540 | 0.802 | 27404 | 3090 | 218450 | 83 61 180 |
| triangle_rho0 | perp | flat | all | 8371118 | 913 | 913 | 913 | 0.500 | 457 | 456 | 457 | 457 457 457 |
| triangle_rho0 | perp | flat | no_data_edge | 8371118 | 913 | 913 | 913 | 0.500 | 457 | 456 | 457 | 457 457 457 |
| triangle_rho0 | perp | flat | no_truth_edge | 8371118 | 913 | 913 | 913 | 0.500 | 457 | 456 | 457 | 457 457 457 |
| triangle_rho0 | perp | angled_v | all | 2146169 | 991 | 1017 | 1564 | 0.779 | 222 | 769 | 795 | 292 299 284 |
| triangle_rho0 | perp | angled_v | no_data_edge | 2146169 | 991 | 1017 | 1564 | 0.779 | 222 | 769 | 795 | 292 299 284 |
| triangle_rho0 | perp | angled_v | no_truth_edge | 2054078 | 901 | 908 | 1461 | 0.808 | 174 | 728 | 734 | 261 268 253 |
| triangle_rho0 | perp | angled_v | truth_edge_only | 92091 | 2984 | 3465 | 3850 | 0.597 | 1300 | 1684 | 2166 | 982 996 961 |
| triangle_rho0 | perp | angled_h | all | 2056811 | 1392 | 1402 | 1127 | 0.404 | 833 | 559 | 569 | 302 290 289 |
| triangle_rho0 | perp | angled_h | no_data_edge | 2056811 | 1392 | 1402 | 1127 | 0.404 | 833 | 559 | 569 | 302 290 289 |
| triangle_rho0 | perp | angled_h | no_truth_edge | 1988759 | 1271 | 1286 | 1030 | 0.403 | 764 | 508 | 523 | 278 267 266 |
| triangle_rho0 | perp | angled_h | truth_edge_only | 68052 | 4912 | 4775 | 3953 | 0.408 | 2867 | 2045 | 1908 | 1002 958 958 |
| triangle_rho0 | perp | step | all | 2224085 | 1869 | 986 | 2253 | 0.789 | 301 | 1568 | 685 | 346 341 349 |
| triangle_rho0 | perp | step | no_data_edge | 1971699 | 1482 | 909 | 1850 | 0.774 | 271 | 1212 | 638 | 330 327 332 |
| triangle_rho0 | perp | step | no_truth_edge | 1724931 | 722 | 717 | 721 | 0.501 | 359 | 363 | 359 | 359 359 359 |
| triangle_rho0 | perp | step | truth_edge_only | 499154 | 5833 | 1915 | 7546 | 0.974 | 101 | 5732 | 1814 | 304 279 317 |
| triangle_rho0 | perp | desk | all | 822746 | 17914 | 48675 | 36739 | 0.552 | 14925 | 2989 | 33750 | 293 283 274 |
| triangle_rho0 | perp | desk | no_data_edge | 654444 | 7829 | 18955 | 13551 | 0.506 | 6617 | 1212 | 12339 | 285 282 275 |
| triangle_rho0 | perp | desk | no_truth_edge | 558195 | 953 | 1267 | 1336 | 0.602 | 442 | 511 | 825 | 350 351 351 |
| triangle_rho0 | perp | desk | truth_edge_only | 264551 | 53701 | 148703 | 111437 | 0.551 | 45483 | 8217 | 103220 | 173 141 112 |
| triangle_rho0 | slope_data | flat | all | 8371118 | 913 | 914 | 914 | 0.500 | 457 | 457 | 457 | 457 457 457 |
| triangle_rho0 | slope_data | flat | no_data_edge | 8371118 | 913 | 914 | 914 | 0.500 | 457 | 457 | 457 | 457 457 457 |
| triangle_rho0 | slope_data | flat | no_truth_edge | 8371118 | 913 | 914 | 914 | 0.500 | 457 | 457 | 457 | 457 457 457 |
| triangle_rho0 | slope_data | angled_v | all | 2146169 | 608 | 581 | 599 | 0.504 | 295 | 313 | 286 | 292 299 284 |
| triangle_rho0 | slope_data | angled_v | no_data_edge | 2146169 | 608 | 581 | 599 | 0.504 | 295 | 313 | 286 | 292 299 284 |
| triangle_rho0 | slope_data | angled_v | no_truth_edge | 2054078 | 530 | 514 | 523 | 0.501 | 260 | 269 | 253 | 261 268 253 |
| triangle_rho0 | slope_data | angled_v | truth_edge_only | 92091 | 2349 | 2072 | 2299 | 0.520 | 1061 | 1288 | 1011 | 982 996 961 |
| triangle_rho0 | slope_data | angled_h | all | 2056811 | 595 | 593 | 576 | 0.485 | 306 | 289 | 287 | 302 290 289 |
| triangle_rho0 | slope_data | angled_h | no_data_edge | 2056811 | 595 | 593 | 576 | 0.485 | 306 | 289 | 287 | 302 290 289 |
| triangle_rho0 | slope_data | angled_h | no_truth_edge | 1988759 | 543 | 542 | 528 | 0.487 | 278 | 264 | 263 | 278 267 266 |
| triangle_rho0 | slope_data | angled_h | truth_edge_only | 68052 | 2128 | 2100 | 1990 | 0.471 | 1119 | 1009 | 981 | 1002 958 958 |
| triangle_rho0 | slope_data | step | all | 2224085 | 1433 | 937 | 1481 | 0.625 | 444 | 988 | 493 | 346 341 349 |
| triangle_rho0 | slope_data | step | no_data_edge | 1971699 | 1125 | 832 | 1162 | 0.594 | 398 | 728 | 434 | 330 327 332 |
| triangle_rho0 | slope_data | step | no_truth_edge | 1724931 | 725 | 728 | 734 | 0.505 | 359 | 365 | 369 | 359 359 359 |
| triangle_rho0 | slope_data | step | truth_edge_only | 499154 | 3879 | 1658 | 4062 | 0.734 | 737 | 3142 | 920 | 304 279 317 |
| triangle_rho0 | slope_data | desk | all | 822746 | 20062 | 96770 | 75594 | 0.647 | 20619 | -557 | 76151 | 293 283 274 |
| triangle_rho0 | slope_data | desk | no_data_edge | 654444 | 10787 | 80696 | 59676 | 0.652 | 15904 | -5117 | 64793 | 285 282 275 |
| triangle_rho0 | slope_data | desk | no_truth_edge | 558195 | 1207 | 1315 | 1577 | 0.625 | 473 | 734 | 843 | 350 351 351 |
| triangle_rho0 | slope_data | desk | truth_edge_only | 264551 | 59846 | 298178 | 231769 | 0.647 | 63128 | -3281 | 235050 | 173 141 112 |
| triangle_rho0 | slope_truth | flat | all | 8371118 | 913 | 914 | 914 | 0.500 | 457 | 457 | 457 | 457 457 457 |
| triangle_rho0 | slope_truth | flat | no_data_edge | 8371118 | 913 | 914 | 914 | 0.500 | 457 | 457 | 457 | 457 457 457 |
| triangle_rho0 | slope_truth | flat | no_truth_edge | 8371118 | 913 | 914 | 914 | 0.500 | 457 | 457 | 457 | 457 457 457 |
| triangle_rho0 | slope_truth | angled_v | all | 2146169 | 635 | 639 | 664 | 0.521 | 305 | 330 | 334 | 292 299 284 |
| triangle_rho0 | slope_truth | angled_v | no_data_edge | 2146169 | 635 | 639 | 664 | 0.521 | 305 | 330 | 334 | 292 299 284 |
| triangle_rho0 | slope_truth | angled_v | no_truth_edge | 2054078 | 530 | 514 | 523 | 0.501 | 260 | 270 | 253 | 261 268 253 |
| triangle_rho0 | slope_truth | angled_v | truth_edge_only | 92091 | 2967 | 3439 | 3821 | 0.596 | 1293 | 1674 | 2146 | 982 996 961 |
| triangle_rho0 | slope_truth | angled_h | all | 2056811 | 684 | 677 | 633 | 0.465 | 364 | 320 | 314 | 302 290 289 |
| triangle_rho0 | slope_truth | angled_h | no_data_edge | 2056811 | 684 | 677 | 633 | 0.465 | 364 | 320 | 314 | 302 290 289 |
| triangle_rho0 | slope_truth | angled_h | no_truth_edge | 1988759 | 543 | 541 | 528 | 0.487 | 278 | 264 | 263 | 278 267 266 |
| triangle_rho0 | slope_truth | angled_h | truth_edge_only | 68052 | 4804 | 4653 | 3725 | 0.394 | 2866 | 1939 | 1787 | 1002 958 958 |
| triangle_rho0 | slope_truth | step | all | 2224085 | 1842 | 960 | 2195 | 0.783 | 303 | 1539 | 656 | 346 341 349 |
| triangle_rho0 | slope_truth | step | no_data_edge | 1971699 | 1467 | 887 | 1804 | 0.766 | 275 | 1192 | 612 | 330 327 332 |
| triangle_rho0 | slope_truth | step | no_truth_edge | 1724931 | 722 | 719 | 722 | 0.501 | 359 | 363 | 359 | 359 359 359 |
| triangle_rho0 | slope_truth | step | truth_edge_only | 499154 | 5711 | 1792 | 7283 | 0.971 | 110 | 5601 | 1682 | 304 279 317 |
| triangle_rho0 | slope_truth | desk | all | 822746 | 16860 | 47879 | 36461 | 0.563 | 14139 | 2721 | 33739 | 293 283 274 |
| triangle_rho0 | slope_truth | desk | no_data_edge | 654444 | 7239 | 18519 | 13635 | 0.529 | 6061 | 1178 | 12458 | 285 282 275 |
| triangle_rho0 | slope_truth | desk | no_truth_edge | 558195 | 889 | 1220 | 1390 | 0.659 | 359 | 529 | 860 | 350 351 351 |
| triangle_rho0 | slope_truth | desk | truth_edge_only | 264551 | 50560 | 146327 | 110460 | 0.561 | 43214 | 7346 | 103113 | 173 141 112 |

## Disagreement location (pooled over pairs and scenes): rate per category

| cell | arm | edge | close | near max | elsewhere |
|---|---|---|---|---|---|
| line_rho0 | perp | 0.2623 | 0.0260 | 0.0031 | 0.0216 |
| line_rho0 | slope_data | 0.2654 | 0.0074 | 0.0028 | 0.0065 |
| line_rho0 | slope_truth | 0.2584 | 0.0063 | 0.0028 | 0.0028 |
| triangle_rho0 | perp | 0.2503 | 0.0245 | 0.0031 | 0.0197 |
| triangle_rho0 | slope_data | 0.2439 | 0.0039 | 0.0028 | 0.0034 |
| triangle_rho0 | slope_truth | 0.2507 | 0.0036 | 0.0028 | 0.0030 |
| line_rho9 | perp | 0.2503 | 0.0257 | 0.0001 | 0.0118 |
| line_rho9 | slope_data | 0.2568 | 0.0073 | 0.0001 | 0.0044 |
| line_rho9 | slope_truth | 0.2462 | 0.0061 | 0.0001 | 0.0007 |
| triangle_rho9 | perp | 0.2420 | 0.0238 | 0.0001 | 0.0077 |
| triangle_rho9 | slope_data | 0.2321 | 0.0033 | 0.0001 | 0.0010 |
| triangle_rho9 | slope_truth | 0.2424 | 0.0030 | 0.0001 | 0.0006 |

## TC medians at 1 zone x 30 frames, first targets, difference form (merged histograms): v / full variance, pooled

| cell | arm | all scenes A, B, C | flat | angled_v | angled_h | step | desk |
|---|---|---|---|---|---|---|---|
| line_rho0 | perp | 0.967 1.071 1.066 | 0.971 0.966 0.966 | nan nan nan | 1.154 1.199 1.171 | 0.976 1.048 1.026 | 1.113 1.079 1.136 |
| line_rho0 | slope_data | 0.975 0.990 0.976 | 0.971 0.966 0.967 | 0.966 1.022 0.942 | 0.971 0.974 0.974 | 0.989 1.075 1.028 | 1.023 1.044 1.072 |
| line_rho0 | slope_truth | 0.973 0.987 0.978 | 0.971 0.966 0.967 | 0.959 1.026 0.956 | 0.974 0.978 0.977 | 0.969 1.043 1.034 | 1.042 1.010 1.029 |
| triangle_rho0 | perp | 0.996 1.061 1.068 | 0.971 0.968 0.967 | 0.451 2.528 2.771 | 2.530 1.231 1.313 | 0.966 1.042 1.034 | 1.192 1.087 1.141 |
| triangle_rho0 | slope_data | 0.971 0.978 0.972 | 0.971 0.969 0.967 | 0.971 0.981 0.971 | 0.971 0.948 0.948 | 0.952 1.081 1.040 | 1.037 0.892 0.908 |
| triangle_rho0 | slope_truth | 0.974 0.974 0.972 | 0.971 0.969 0.967 | 0.970 0.982 0.979 | 0.977 0.950 0.949 | 0.967 1.040 1.034 | 1.039 0.879 0.904 |
| line_rho9 | perp | 0.114 0.164 0.168 | 0.118 0.127 0.129 | nan nan nan | 0.274 0.451 0.420 | 0.099 0.118 0.116 | 0.164 0.176 0.262 |
| line_rho9 | slope_data | 0.112 0.128 0.126 | 0.117 0.128 0.130 | 0.103 0.128 0.116 | 0.105 0.119 0.119 | 0.100 0.127 0.117 | 0.255 0.458 0.629 |
| line_rho9 | slope_truth | 0.112 0.127 0.127 | 0.117 0.128 0.130 | 0.102 0.128 0.119 | 0.105 0.120 0.120 | 0.098 0.119 0.118 | 0.279 0.317 0.487 |
| triangle_rho9 | perp | 0.120 0.124 0.126 | 0.117 0.109 0.109 | nan 1.713 2.045 | 1.852 0.274 0.361 | 0.099 0.110 0.108 | 0.184 0.146 0.175 |
| triangle_rho9 | slope_data | 0.112 0.110 0.109 | 0.117 0.109 0.110 | 0.105 0.108 0.104 | 0.109 0.101 0.101 | 0.098 0.117 0.111 | 0.278 0.190 0.223 |
| triangle_rho9 | slope_truth | 0.112 0.109 0.109 | 0.117 0.109 0.110 | 0.105 0.108 0.105 | 0.109 0.102 0.101 | 0.100 0.110 0.109 | 0.219 0.183 0.200 |

## Operating points (least size x window), pooled and per group

| cell | arm | group | agreement | TC | both |
|---|---|---|---|---|---|
| line_rho0 | perp | all | first 1z x 1f | none | none |
| line_rho0 | perp | flat | first 1z x 1f | first 1z x 30f | first 1z x 30f |
| line_rho0 | perp | angled_v | none | none | none |
| line_rho0 | perp | angled_h | first 1z x 1f | first 16z x 30f | none |
| line_rho0 | perp | step | first 1z x 1f | none | none |
| line_rho0 | perp | desk | none | none | none |
| line_rho0 | slope_data | all | first 1z x 1f | first 1z x 30f | first 1z x 30f |
| line_rho0 | slope_data | flat | first 1z x 1f | first 1z x 30f | first 1z x 30f |
| line_rho0 | slope_data | angled_v | first 1z x 1f | first 16z x 3f | first 16z x 3f |
| line_rho0 | slope_data | angled_h | first 1z x 1f | first 1z x 30f | first 1z x 30f |
| line_rho0 | slope_data | step | first 1z x 1f | none | none |
| line_rho0 | slope_data | desk | none | none | none |
| line_rho0 | slope_truth | all | first 1z x 1f | first 1z x 30f | first 1z x 30f |
| line_rho0 | slope_truth | flat | first 1z x 1f | first 1z x 30f | first 1z x 30f |
| line_rho0 | slope_truth | angled_v | first 1z x 1f | first 16z x 3f | first 16z x 3f |
| line_rho0 | slope_truth | angled_h | first 1z x 1f | first 1z x 30f | first 1z x 30f |
| line_rho0 | slope_truth | step | first 1z x 1f | none | none |
| line_rho0 | slope_truth | desk | first 1z x 1f | none | none |
| triangle_rho0 | perp | all | first 1z x 1f | none | none |
| triangle_rho0 | perp | flat | first 1z x 1f | first 1z x 30f | first 1z x 30f |
| triangle_rho0 | perp | angled_v | first 1z x 1f | none | none |
| triangle_rho0 | perp | angled_h | first 1z x 1f | none | none |
| triangle_rho0 | perp | step | first 1z x 1f | none | none |
| triangle_rho0 | perp | desk | none | none | none |
| triangle_rho0 | slope_data | all | first 1z x 1f | first 1z x 30f | first 1z x 30f |
| triangle_rho0 | slope_data | flat | first 1z x 1f | first 1z x 30f | first 1z x 30f |
| triangle_rho0 | slope_data | angled_v | first 1z x 1f | first 1z x 30f | first 1z x 30f |
| triangle_rho0 | slope_data | angled_h | first 1z x 1f | first 1z x 30f | first 1z x 30f |
| triangle_rho0 | slope_data | step | first 1z x 1f | none | none |
| triangle_rho0 | slope_data | desk | none | none | none |
| triangle_rho0 | slope_truth | all | first 1z x 1f | first 1z x 30f | first 1z x 30f |
| triangle_rho0 | slope_truth | flat | first 1z x 1f | first 1z x 30f | first 1z x 30f |
| triangle_rho0 | slope_truth | angled_v | first 1z x 1f | first 1z x 30f | first 1z x 30f |
| triangle_rho0 | slope_truth | angled_h | first 1z x 1f | first 16z x 3f | first 16z x 3f |
| triangle_rho0 | slope_truth | step | first 1z x 1f | none | none |
| triangle_rho0 | slope_truth | desk | none | none | none |
| line_rho9 | perp | all | first 1z x 1f | none | none |
| line_rho9 | perp | flat | first 1z x 1f | none | none |
| line_rho9 | perp | angled_v | first 1z x 1f | none | none |
| line_rho9 | perp | angled_h | first 1z x 1f | none | none |
| line_rho9 | perp | step | first 1z x 1f | none | none |
| line_rho9 | perp | desk | none | none | none |
| line_rho9 | slope_data | all | first 1z x 1f | none | none |
| line_rho9 | slope_data | flat | first 1z x 1f | none | none |
| line_rho9 | slope_data | angled_v | first 1z x 1f | none | none |
| line_rho9 | slope_data | angled_h | first 1z x 1f | none | none |
| line_rho9 | slope_data | step | first 1z x 1f | none | none |
| line_rho9 | slope_data | desk | none | none | none |
| line_rho9 | slope_truth | all | first 1z x 1f | none | none |
| line_rho9 | slope_truth | flat | first 1z x 1f | none | none |
| line_rho9 | slope_truth | angled_v | first 1z x 1f | none | none |
| line_rho9 | slope_truth | angled_h | first 1z x 1f | none | none |
| line_rho9 | slope_truth | step | first 1z x 1f | none | none |
| line_rho9 | slope_truth | desk | first 1z x 1f | none | none |
| triangle_rho9 | perp | all | first 1z x 1f | none | none |
| triangle_rho9 | perp | flat | first 1z x 1f | none | none |
| triangle_rho9 | perp | angled_v | first 1z x 1f | none | none |
| triangle_rho9 | perp | angled_h | first 1z x 1f | none | none |
| triangle_rho9 | perp | step | first 1z x 1f | none | none |
| triangle_rho9 | perp | desk | none | none | none |
| triangle_rho9 | slope_data | all | first 1z x 1f | none | none |
| triangle_rho9 | slope_data | flat | first 1z x 1f | none | none |
| triangle_rho9 | slope_data | angled_v | first 1z x 1f | none | none |
| triangle_rho9 | slope_data | angled_h | first 1z x 1f | none | none |
| triangle_rho9 | slope_data | step | first 1z x 1f | none | none |
| triangle_rho9 | slope_data | desk | none | none | none |
| triangle_rho9 | slope_truth | all | first 1z x 1f | none | none |
| triangle_rho9 | slope_truth | flat | first 1z x 1f | none | none |
| triangle_rho9 | slope_truth | angled_v | first 1z x 1f | none | none |
| triangle_rho9 | slope_truth | angled_h | first 1z x 1f | none | none |
| triangle_rho9 | slope_truth | step | first 1z x 1f | none | none |
| triangle_rho9 | slope_truth | desk | none | none | none |

## Edge flags: data-derived vs truth-based (A zones valid in the scene, summed over trials)

| cell | both | data only | truth only | neither | disagree share |
|---|---|---|---|---|---|
| line_rho0 | 7211 | 2090 | 9582 | 268901 | 0.0406 |
| triangle_rho0 | 6921 | 2380 | 11666 | 266817 | 0.0488 |
| line_rho9 | 7219 | 2079 | 9583 | 268903 | 0.0405 |
| triangle_rho9 | 6918 | 2380 | 11674 | 266812 | 0.0488 |

Per scene (cells at rho = 0; scenes with any flag):

| cell | scene | both | data only | truth only |
|---|---|---|---|---|
| line_rho0 | angled_100 | 0 | 0 | 1932 |
| line_rho0 | step_50 | 288 | 139 | 3259 |
| line_rho0 | step_100 | 3822 | 39 | 938 |
| line_rho0 | desk | 3101 | 1912 | 1751 |
| line_rho0 | angledh_100 | 0 | 0 | 1702 |
| triangle_rho0 | angled_100 | 0 | 0 | 1782 |
| triangle_rho0 | step_50 | 390 | 37 | 4279 |
| triangle_rho0 | step_100 | 2916 | 945 | 931 |
| triangle_rho0 | desk | 3615 | 1398 | 3419 |
| triangle_rho0 | angledh_100 | 0 | 0 | 1255 |

Share of zone-scenes with a fitted normal: line_rho0: slope_data 0.861, slope_truth 0.843; triangle_rho0: slope_data 0.861, slope_truth 0.831; line_rho9: slope_data 0.861, slope_truth 0.843; triangle_rho9: slope_data 0.861, slope_truth 0.831.


## Full pass / fail grids, pooled over all scenes, for every arm, layout and rho

Per-group grids are in results/agreed_scene_a2/summary.json (cells.<cell>.grid.<arm>.<group>).


**line_rho0, perp**: agreement rate / TC within share A, B, C / TC negative share A, B, C; met: a = agreement, t = TC.

| size | window | first: agree | first: TC within | first: TC neg | first: met | all: agree | all: met |
|---|---|---|---|---|---|---|---|
| 64 | 1 | 0.676 | 0.47 0.44 0.45 | 0.098 0.041 0.016 | - | 0.680 | - |
| 64 | 3 | 0.617 | 0.62 0.57 0.58 | 0.090 0.038 0.010 | - | 0.620 | - |
| 64 | 5 | 0.597 | 0.66 0.61 0.62 | 0.088 0.037 0.009 | - | 0.600 | - |
| 64 | 15 | 0.564 | 0.68 0.63 0.64 | 0.086 0.036 0.008 | - | 0.567 | - |
| 64 | 30 | 0.546 | 0.69 0.63 0.64 | 0.085 0.035 0.008 | - | 0.549 | - |
| 16 | 1 | 0.797 | 0.29 0.28 0.28 | 0.124 0.058 0.049 | - | 0.795 | - |
| 16 | 3 | 0.724 | 0.45 0.43 0.43 | 0.097 0.034 0.021 | - | 0.721 | - |
| 16 | 5 | 0.694 | 0.53 0.51 0.51 | 0.093 0.032 0.018 | - | 0.692 | - |
| 16 | 15 | 0.647 | 0.68 0.65 0.65 | 0.091 0.031 0.015 | - | 0.645 | - |
| 16 | 30 | 0.626 | 0.71 0.68 0.69 | 0.090 0.030 0.015 | - | 0.623 | - |
| 4 | 1 | 0.907 | 0.17 0.17 0.17 | 0.238 0.175 0.174 | a | 0.906 | a |
| 4 | 3 | 0.832 | 0.27 0.27 0.27 | 0.135 0.069 0.066 | - | 0.832 | - |
| 4 | 5 | 0.799 | 0.34 0.33 0.33 | 0.108 0.041 0.038 | - | 0.799 | - |
| 4 | 15 | 0.743 | 0.51 0.50 0.50 | 0.090 0.024 0.020 | - | 0.742 | - |
| 4 | 30 | 0.716 | 0.62 0.61 0.61 | 0.088 0.022 0.017 | - | 0.715 | - |
| 1 | 1 | 0.965 | 0.10 0.10 0.10 | 0.366 0.317 0.317 | a | 0.964 | a |
| 1 | 3 | 0.923 | 0.16 0.16 0.16 | 0.252 0.193 0.194 | a | 0.922 | a |
| 1 | 5 | 0.893 | 0.20 0.20 0.20 | 0.196 0.133 0.135 | - | 0.893 | - |
| 1 | 15 | 0.826 | 0.32 0.32 0.32 | 0.110 0.042 0.044 | - | 0.826 | - |
| 1 | 30 | 0.790 | 0.42 0.42 0.42 | 0.092 0.023 0.024 | - | 0.790 | - |

**line_rho0, slope_data**: agreement rate / TC within share A, B, C / TC negative share A, B, C; met: a = agreement, t = TC.

| size | window | first: agree | first: TC within | first: TC neg | first: met | all: agree | all: met |
|---|---|---|---|---|---|---|---|
| 64 | 1 | 0.883 | 0.58 0.55 0.56 | 0.028 0.019 0.027 | t | 0.890 | t |
| 64 | 3 | 0.846 | 0.78 0.73 0.75 | 0.026 0.018 0.027 | t | 0.851 | t |
| 64 | 5 | 0.829 | 0.83 0.78 0.80 | 0.026 0.017 0.027 | t | 0.833 | t |
| 64 | 15 | 0.786 | 0.86 0.81 0.83 | 0.025 0.016 0.027 | t | 0.789 | t |
| 64 | 30 | 0.748 | 0.86 0.81 0.84 | 0.024 0.016 0.027 | t | 0.751 | t |
| 16 | 1 | 0.928 | 0.34 0.34 0.34 | 0.058 0.047 0.052 | a | 0.923 | a |
| 16 | 3 | 0.895 | 0.54 0.53 0.52 | 0.031 0.025 0.026 | t | 0.893 | t |
| 16 | 5 | 0.881 | 0.64 0.62 0.62 | 0.029 0.024 0.024 | t | 0.880 | t |
| 16 | 15 | 0.848 | 0.82 0.79 0.80 | 0.028 0.023 0.024 | t | 0.849 | t |
| 16 | 30 | 0.822 | 0.86 0.83 0.84 | 0.027 0.023 0.024 | t | 0.824 | t |
| 4 | 1 | 0.964 | 0.19 0.19 0.19 | 0.190 0.177 0.187 | a | 0.964 | a |
| 4 | 3 | 0.948 | 0.32 0.32 0.31 | 0.070 0.058 0.066 | a | 0.948 | a |
| 4 | 5 | 0.941 | 0.40 0.39 0.39 | 0.039 0.029 0.035 | a | 0.941 | a |
| 4 | 15 | 0.925 | 0.62 0.61 0.61 | 0.021 0.013 0.017 | a,t | 0.926 | a,t |
| 4 | 30 | 0.913 | 0.76 0.75 0.75 | 0.020 0.012 0.016 | a,t | 0.914 | a,t |
| 1 | 1 | 0.979 | 0.11 0.11 0.10 | 0.337 0.328 0.335 | a | 0.979 | a |
| 1 | 3 | 0.970 | 0.18 0.18 0.18 | 0.207 0.197 0.205 | a | 0.970 | a |
| 1 | 5 | 0.966 | 0.23 0.23 0.23 | 0.141 0.132 0.139 | a | 0.966 | a |
| 1 | 15 | 0.956 | 0.38 0.38 0.38 | 0.039 0.031 0.035 | a | 0.956 | a |
| 1 | 30 | 0.948 | 0.51 0.51 0.50 | 0.019 0.012 0.015 | a,t | 0.948 | a,t |

**line_rho0, slope_truth**: agreement rate / TC within share A, B, C / TC negative share A, B, C; met: a = agreement, t = TC.

| size | window | first: agree | first: TC within | first: TC neg | first: met | all: agree | all: met |
|---|---|---|---|---|---|---|---|
| 64 | 1 | 0.858 | 0.57 0.54 0.54 | 0.024 0.026 0.008 | t | 0.868 | t |
| 64 | 3 | 0.816 | 0.76 0.72 0.72 | 0.015 0.022 0.006 | t | 0.823 | t |
| 64 | 5 | 0.795 | 0.82 0.76 0.77 | 0.013 0.020 0.005 | t | 0.800 | t |
| 64 | 15 | 0.750 | 0.86 0.79 0.80 | 0.011 0.018 0.004 | t | 0.753 | t |
| 64 | 30 | 0.716 | 0.86 0.79 0.80 | 0.010 0.018 0.004 | t | 0.718 | t |
| 16 | 1 | 0.936 | 0.35 0.34 0.34 | 0.056 0.046 0.042 | a | 0.922 | a |
| 16 | 3 | 0.902 | 0.54 0.53 0.52 | 0.025 0.022 0.013 | a,t | 0.891 | t |
| 16 | 5 | 0.883 | 0.65 0.63 0.62 | 0.021 0.021 0.011 | t | 0.874 | t |
| 16 | 15 | 0.846 | 0.83 0.80 0.79 | 0.018 0.020 0.009 | t | 0.841 | t |
| 16 | 30 | 0.823 | 0.88 0.84 0.84 | 0.017 0.020 0.008 | t | 0.820 | t |
| 4 | 1 | 0.970 | 0.19 0.19 0.19 | 0.192 0.179 0.182 | a | 0.965 | a |
| 4 | 3 | 0.953 | 0.32 0.32 0.31 | 0.070 0.059 0.061 | a | 0.950 | a |
| 4 | 5 | 0.944 | 0.40 0.40 0.39 | 0.038 0.029 0.029 | a | 0.941 | a |
| 4 | 15 | 0.925 | 0.62 0.61 0.61 | 0.018 0.012 0.010 | a,t | 0.925 | a,t |
| 4 | 30 | 0.915 | 0.77 0.75 0.75 | 0.016 0.011 0.008 | a,t | 0.914 | a,t |
| 1 | 1 | 0.982 | 0.11 0.11 0.11 | 0.338 0.330 0.332 | a | 0.980 | a |
| 1 | 3 | 0.974 | 0.18 0.18 0.18 | 0.208 0.198 0.202 | a | 0.972 | a |
| 1 | 5 | 0.969 | 0.23 0.23 0.23 | 0.142 0.133 0.136 | a | 0.967 | a |
| 1 | 15 | 0.959 | 0.38 0.38 0.38 | 0.039 0.031 0.032 | a | 0.958 | a |
| 1 | 30 | 0.953 | 0.51 0.51 0.50 | 0.019 0.012 0.011 | a,t | 0.952 | a,t |

**triangle_rho0, perp**: agreement rate / TC within share A, B, C / TC negative share A, B, C; met: a = agreement, t = TC.

| size | window | first: agree | first: TC within | first: TC neg | first: met | all: agree | all: met |
|---|---|---|---|---|---|---|---|
| 64 | 1 | 0.695 | 0.47 0.46 0.47 | 0.085 0.027 0.018 | - | 0.686 | - |
| 64 | 3 | 0.640 | 0.62 0.60 0.61 | 0.076 0.019 0.011 | - | 0.633 | - |
| 64 | 5 | 0.618 | 0.66 0.63 0.64 | 0.074 0.016 0.010 | - | 0.612 | - |
| 64 | 15 | 0.575 | 0.69 0.65 0.67 | 0.071 0.012 0.008 | - | 0.572 | - |
| 64 | 30 | 0.550 | 0.69 0.66 0.67 | 0.070 0.010 0.009 | - | 0.548 | - |
| 16 | 1 | 0.790 | 0.29 0.29 0.29 | 0.111 0.056 0.054 | - | 0.788 | - |
| 16 | 3 | 0.716 | 0.44 0.44 0.43 | 0.086 0.030 0.026 | - | 0.713 | - |
| 16 | 5 | 0.689 | 0.52 0.51 0.51 | 0.083 0.027 0.023 | - | 0.686 | - |
| 16 | 15 | 0.643 | 0.66 0.65 0.64 | 0.080 0.023 0.019 | - | 0.639 | - |
| 16 | 30 | 0.622 | 0.69 0.68 0.67 | 0.080 0.022 0.018 | - | 0.617 | - |
| 4 | 1 | 0.900 | 0.17 0.17 0.17 | 0.222 0.179 0.177 | - | 0.898 | - |
| 4 | 3 | 0.812 | 0.26 0.27 0.26 | 0.124 0.073 0.072 | - | 0.809 | - |
| 4 | 5 | 0.776 | 0.33 0.33 0.33 | 0.099 0.047 0.046 | - | 0.773 | - |
| 4 | 15 | 0.721 | 0.49 0.50 0.49 | 0.082 0.028 0.026 | - | 0.718 | - |
| 4 | 30 | 0.698 | 0.60 0.60 0.60 | 0.079 0.025 0.023 | - | 0.695 | - |
| 1 | 1 | 0.966 | 0.10 0.10 0.10 | 0.353 0.324 0.322 | a | 0.966 | a |
| 1 | 3 | 0.920 | 0.16 0.16 0.16 | 0.239 0.202 0.200 | a | 0.919 | a |
| 1 | 5 | 0.885 | 0.19 0.20 0.20 | 0.185 0.144 0.142 | - | 0.884 | - |
| 1 | 15 | 0.804 | 0.31 0.31 0.31 | 0.102 0.053 0.052 | - | 0.804 | - |
| 1 | 30 | 0.767 | 0.40 0.41 0.41 | 0.084 0.033 0.032 | - | 0.767 | - |

**triangle_rho0, slope_data**: agreement rate / TC within share A, B, C / TC negative share A, B, C; met: a = agreement, t = TC.

| size | window | first: agree | first: TC within | first: TC neg | first: met | all: agree | all: met |
|---|---|---|---|---|---|---|---|
| 64 | 1 | 0.926 | 0.59 0.57 0.58 | 0.042 0.007 0.017 | a,t | 0.916 | a,t |
| 64 | 3 | 0.889 | 0.78 0.76 0.77 | 0.041 0.006 0.015 | t | 0.879 | t |
| 64 | 5 | 0.870 | 0.83 0.80 0.82 | 0.041 0.006 0.015 | t | 0.861 | t |
| 64 | 15 | 0.818 | 0.86 0.83 0.85 | 0.040 0.005 0.015 | t | 0.812 | t |
| 64 | 30 | 0.778 | 0.87 0.83 0.85 | 0.041 0.005 0.015 | t | 0.773 | t |
| 16 | 1 | 0.945 | 0.35 0.35 0.35 | 0.062 0.033 0.043 | a | 0.944 | a |
| 16 | 3 | 0.914 | 0.55 0.54 0.54 | 0.038 0.009 0.018 | a,t | 0.912 | a,t |
| 16 | 5 | 0.898 | 0.65 0.64 0.64 | 0.037 0.008 0.017 | t | 0.896 | t |
| 16 | 15 | 0.863 | 0.83 0.81 0.81 | 0.036 0.007 0.017 | t | 0.862 | t |
| 16 | 30 | 0.838 | 0.87 0.85 0.86 | 0.035 0.007 0.016 | t | 0.837 | t |
| 4 | 1 | 0.970 | 0.20 0.19 0.19 | 0.188 0.171 0.181 | a | 0.969 | a |
| 4 | 3 | 0.954 | 0.33 0.32 0.32 | 0.070 0.052 0.061 | a | 0.952 | a |
| 4 | 5 | 0.946 | 0.41 0.40 0.40 | 0.041 0.023 0.031 | a | 0.944 | a |
| 4 | 15 | 0.929 | 0.63 0.62 0.62 | 0.026 0.007 0.014 | a,t | 0.927 | a,t |
| 4 | 30 | 0.916 | 0.77 0.76 0.75 | 0.025 0.007 0.013 | a,t | 0.914 | a,t |
| 1 | 1 | 0.982 | 0.11 0.11 0.11 | 0.338 0.328 0.334 | a | 0.981 | a |
| 1 | 3 | 0.973 | 0.18 0.18 0.18 | 0.208 0.198 0.204 | a | 0.972 | a |
| 1 | 5 | 0.968 | 0.23 0.23 0.23 | 0.143 0.132 0.139 | a | 0.967 | a |
| 1 | 15 | 0.958 | 0.38 0.38 0.37 | 0.042 0.029 0.034 | a | 0.957 | a |
| 1 | 30 | 0.950 | 0.51 0.50 0.50 | 0.024 0.009 0.014 | a,t | 0.949 | a,t |

**triangle_rho0, slope_truth**: agreement rate / TC within share A, B, C / TC negative share A, B, C; met: a = agreement, t = TC.

| size | window | first: agree | first: TC within | first: TC neg | first: met | all: agree | all: met |
|---|---|---|---|---|---|---|---|
| 64 | 1 | 0.890 | 0.58 0.56 0.57 | 0.029 0.016 0.007 | t | 0.880 | t |
| 64 | 3 | 0.852 | 0.78 0.74 0.75 | 0.021 0.011 0.004 | t | 0.842 | t |
| 64 | 5 | 0.832 | 0.83 0.79 0.80 | 0.019 0.010 0.003 | t | 0.822 | t |
| 64 | 15 | 0.781 | 0.87 0.82 0.84 | 0.018 0.007 0.002 | t | 0.773 | t |
| 64 | 30 | 0.743 | 0.88 0.83 0.84 | 0.017 0.006 0.002 | t | 0.736 | t |
| 16 | 1 | 0.937 | 0.35 0.35 0.34 | 0.056 0.040 0.038 | a | 0.935 | a |
| 16 | 3 | 0.906 | 0.55 0.54 0.54 | 0.028 0.014 0.010 | a,t | 0.904 | a,t |
| 16 | 5 | 0.889 | 0.66 0.64 0.64 | 0.025 0.013 0.007 | t | 0.888 | t |
| 16 | 15 | 0.854 | 0.84 0.82 0.81 | 0.023 0.011 0.005 | t | 0.852 | t |
| 16 | 30 | 0.834 | 0.89 0.86 0.86 | 0.022 0.011 0.005 | t | 0.832 | t |
| 4 | 1 | 0.968 | 0.20 0.19 0.19 | 0.185 0.176 0.179 | a | 0.966 | a |
| 4 | 3 | 0.953 | 0.33 0.32 0.32 | 0.065 0.056 0.058 | a | 0.951 | a |
| 4 | 5 | 0.945 | 0.41 0.40 0.40 | 0.035 0.026 0.027 | a | 0.943 | a |
| 4 | 15 | 0.927 | 0.63 0.62 0.61 | 0.017 0.009 0.009 | a,t | 0.925 | a,t |
| 4 | 30 | 0.917 | 0.78 0.76 0.75 | 0.015 0.008 0.007 | a,t | 0.915 | a,t |
| 1 | 1 | 0.982 | 0.11 0.11 0.11 | 0.336 0.331 0.333 | a | 0.981 | a |
| 1 | 3 | 0.974 | 0.18 0.18 0.18 | 0.206 0.201 0.203 | a | 0.973 | a |
| 1 | 5 | 0.970 | 0.23 0.23 0.23 | 0.140 0.135 0.137 | a | 0.969 | a |
| 1 | 15 | 0.960 | 0.38 0.38 0.37 | 0.038 0.031 0.033 | a | 0.959 | a |
| 1 | 30 | 0.954 | 0.51 0.51 0.50 | 0.019 0.011 0.012 | a,t | 0.953 | a,t |

**line_rho9, perp**: agreement rate / TC within share A, B, C / TC negative share A, B, C; met: a = agreement, t = TC.

| size | window | first: agree | first: TC within | first: TC neg | first: met | all: agree | all: met |
|---|---|---|---|---|---|---|---|
| 64 | 1 | 0.678 | 0.13 0.17 0.17 | 0.187 0.086 0.056 | - | 0.682 | - |
| 64 | 3 | 0.616 | 0.17 0.20 0.20 | 0.169 0.082 0.048 | - | 0.620 | - |
| 64 | 5 | 0.593 | 0.18 0.20 0.20 | 0.165 0.081 0.047 | - | 0.597 | - |
| 64 | 15 | 0.560 | 0.19 0.20 0.21 | 0.160 0.080 0.045 | - | 0.562 | - |
| 64 | 30 | 0.543 | 0.19 0.20 0.21 | 0.159 0.079 0.045 | - | 0.545 | - |
| 16 | 1 | 0.803 | 0.09 0.12 0.12 | 0.209 0.092 0.081 | - | 0.800 | - |
| 16 | 3 | 0.728 | 0.12 0.15 0.15 | 0.174 0.070 0.060 | - | 0.724 | - |
| 16 | 5 | 0.695 | 0.14 0.16 0.16 | 0.163 0.065 0.055 | - | 0.692 | - |
| 16 | 15 | 0.644 | 0.17 0.19 0.18 | 0.148 0.057 0.047 | - | 0.641 | - |
| 16 | 30 | 0.623 | 0.19 0.19 0.19 | 0.144 0.056 0.045 | - | 0.620 | - |
| 4 | 1 | 0.916 | 0.06 0.08 0.08 | 0.296 0.183 0.177 | a | 0.916 | a |
| 4 | 3 | 0.836 | 0.08 0.10 0.11 | 0.210 0.100 0.095 | - | 0.835 | - |
| 4 | 5 | 0.802 | 0.09 0.11 0.12 | 0.184 0.077 0.074 | - | 0.802 | - |
| 4 | 15 | 0.743 | 0.13 0.15 0.15 | 0.154 0.056 0.054 | - | 0.742 | - |
| 4 | 30 | 0.716 | 0.15 0.17 0.17 | 0.143 0.050 0.049 | - | 0.715 | - |
| 1 | 1 | 0.973 | 0.06 0.06 0.06 | 0.400 0.301 0.299 | a | 0.973 | a |
| 1 | 3 | 0.931 | 0.06 0.07 0.07 | 0.307 0.199 0.196 | a | 0.931 | a |
| 1 | 5 | 0.899 | 0.06 0.08 0.08 | 0.260 0.152 0.150 | - | 0.899 | - |
| 1 | 15 | 0.828 | 0.08 0.10 0.10 | 0.184 0.078 0.077 | - | 0.828 | - |
| 1 | 30 | 0.792 | 0.10 0.11 0.12 | 0.162 0.059 0.060 | - | 0.792 | - |

**line_rho9, slope_data**: agreement rate / TC within share A, B, C / TC negative share A, B, C; met: a = agreement, t = TC.

| size | window | first: agree | first: TC within | first: TC neg | first: met | all: agree | all: met |
|---|---|---|---|---|---|---|---|
| 64 | 1 | 0.889 | 0.10 0.16 0.17 | 0.066 0.034 0.044 | - | 0.895 | - |
| 64 | 3 | 0.850 | 0.14 0.19 0.19 | 0.048 0.028 0.036 | - | 0.855 | - |
| 64 | 5 | 0.831 | 0.15 0.19 0.20 | 0.044 0.027 0.034 | - | 0.835 | - |
| 64 | 15 | 0.798 | 0.16 0.20 0.20 | 0.041 0.025 0.033 | - | 0.801 | - |
| 64 | 30 | 0.771 | 0.16 0.20 0.20 | 0.041 0.026 0.033 | - | 0.774 | - |
| 16 | 1 | 0.932 | 0.07 0.11 0.12 | 0.122 0.067 0.074 | a | 0.928 | a |
| 16 | 3 | 0.900 | 0.11 0.15 0.15 | 0.077 0.042 0.046 | - | 0.898 | - |
| 16 | 5 | 0.886 | 0.13 0.16 0.17 | 0.064 0.037 0.040 | - | 0.885 | - |
| 16 | 15 | 0.854 | 0.17 0.19 0.19 | 0.049 0.031 0.031 | - | 0.855 | - |
| 16 | 30 | 0.829 | 0.18 0.20 0.20 | 0.046 0.031 0.029 | - | 0.832 | - |
| 4 | 1 | 0.967 | 0.05 0.07 0.07 | 0.235 0.176 0.186 | a | 0.967 | a |
| 4 | 3 | 0.951 | 0.07 0.10 0.10 | 0.126 0.076 0.086 | a | 0.952 | a |
| 4 | 5 | 0.944 | 0.08 0.11 0.11 | 0.092 0.049 0.059 | a | 0.945 | a |
| 4 | 15 | 0.929 | 0.13 0.15 0.15 | 0.054 0.025 0.035 | a | 0.930 | a |
| 4 | 30 | 0.918 | 0.16 0.17 0.18 | 0.040 0.019 0.027 | a | 0.919 | a |
| 1 | 1 | 0.981 | 0.05 0.05 0.05 | 0.360 0.318 0.322 | a | 0.981 | a |
| 1 | 3 | 0.972 | 0.05 0.06 0.06 | 0.248 0.198 0.204 | a | 0.972 | a |
| 1 | 5 | 0.968 | 0.05 0.07 0.07 | 0.190 0.142 0.148 | a | 0.968 | a |
| 1 | 15 | 0.958 | 0.07 0.09 0.09 | 0.091 0.051 0.058 | a | 0.958 | a |
| 1 | 30 | 0.952 | 0.10 0.11 0.11 | 0.061 0.029 0.036 | a | 0.952 | a |

**line_rho9, slope_truth**: agreement rate / TC within share A, B, C / TC negative share A, B, C; met: a = agreement, t = TC.

| size | window | first: agree | first: TC within | first: TC neg | first: met | all: agree | all: met |
|---|---|---|---|---|---|---|---|
| 64 | 1 | 0.866 | 0.11 0.18 0.18 | 0.106 0.058 0.028 | - | 0.876 | - |
| 64 | 3 | 0.820 | 0.14 0.21 0.21 | 0.085 0.051 0.018 | - | 0.827 | - |
| 64 | 5 | 0.795 | 0.16 0.21 0.22 | 0.080 0.050 0.016 | - | 0.801 | - |
| 64 | 15 | 0.755 | 0.17 0.21 0.22 | 0.074 0.048 0.014 | - | 0.758 | - |
| 64 | 30 | 0.732 | 0.17 0.21 0.22 | 0.073 0.047 0.014 | - | 0.734 | - |
| 16 | 1 | 0.942 | 0.08 0.12 0.13 | 0.136 0.075 0.069 | a | 0.928 | a |
| 16 | 3 | 0.909 | 0.11 0.16 0.16 | 0.088 0.047 0.042 | a | 0.897 | - |
| 16 | 5 | 0.887 | 0.13 0.17 0.17 | 0.075 0.041 0.035 | - | 0.877 | - |
| 16 | 15 | 0.846 | 0.17 0.20 0.20 | 0.056 0.033 0.025 | - | 0.842 | - |
| 16 | 30 | 0.827 | 0.19 0.21 0.20 | 0.051 0.032 0.022 | - | 0.824 | - |
| 4 | 1 | 0.973 | 0.05 0.07 0.08 | 0.240 0.180 0.180 | a | 0.969 | a |
| 4 | 3 | 0.957 | 0.07 0.10 0.10 | 0.132 0.080 0.081 | a | 0.954 | a |
| 4 | 5 | 0.947 | 0.09 0.11 0.12 | 0.098 0.053 0.054 | a | 0.944 | a |
| 4 | 15 | 0.927 | 0.13 0.15 0.15 | 0.059 0.027 0.030 | a | 0.927 | a |
| 4 | 30 | 0.917 | 0.16 0.18 0.18 | 0.044 0.020 0.022 | a | 0.917 | a |
| 1 | 1 | 0.985 | 0.05 0.05 0.05 | 0.361 0.320 0.319 | a | 0.983 | a |
| 1 | 3 | 0.976 | 0.05 0.06 0.06 | 0.249 0.201 0.201 | a | 0.974 | a |
| 1 | 5 | 0.971 | 0.05 0.07 0.07 | 0.191 0.144 0.144 | a | 0.969 | a |
| 1 | 15 | 0.961 | 0.07 0.09 0.10 | 0.092 0.053 0.054 | a | 0.960 | a |
| 1 | 30 | 0.956 | 0.10 0.11 0.11 | 0.062 0.030 0.032 | a | 0.955 | a |

**triangle_rho9, perp**: agreement rate / TC within share A, B, C / TC negative share A, B, C; met: a = agreement, t = TC.

| size | window | first: agree | first: TC within | first: TC neg | first: met | all: agree | all: met |
|---|---|---|---|---|---|---|---|
| 64 | 1 | 0.700 | 0.10 0.10 0.10 | 0.155 0.085 0.071 | - | 0.691 | - |
| 64 | 3 | 0.641 | 0.11 0.11 0.11 | 0.143 0.070 0.057 | - | 0.633 | - |
| 64 | 5 | 0.616 | 0.11 0.12 0.12 | 0.139 0.066 0.054 | - | 0.610 | - |
| 64 | 15 | 0.572 | 0.12 0.12 0.12 | 0.135 0.064 0.052 | - | 0.569 | - |
| 64 | 30 | 0.547 | 0.12 0.12 0.12 | 0.133 0.064 0.051 | - | 0.545 | - |
| 16 | 1 | 0.792 | 0.08 0.07 0.08 | 0.178 0.122 0.117 | - | 0.790 | - |
| 16 | 3 | 0.721 | 0.08 0.08 0.09 | 0.152 0.092 0.086 | - | 0.718 | - |
| 16 | 5 | 0.691 | 0.09 0.09 0.09 | 0.145 0.082 0.077 | - | 0.687 | - |
| 16 | 15 | 0.639 | 0.09 0.10 0.10 | 0.135 0.070 0.065 | - | 0.635 | - |
| 16 | 30 | 0.620 | 0.10 0.10 0.11 | 0.132 0.068 0.061 | - | 0.614 | - |
| 4 | 1 | 0.912 | 0.06 0.06 0.06 | 0.251 0.217 0.211 | a | 0.910 | a |
| 4 | 3 | 0.816 | 0.07 0.06 0.07 | 0.178 0.138 0.132 | - | 0.813 | - |
| 4 | 5 | 0.777 | 0.07 0.07 0.07 | 0.158 0.115 0.110 | - | 0.775 | - |
| 4 | 15 | 0.721 | 0.08 0.08 0.08 | 0.138 0.089 0.084 | - | 0.719 | - |
| 4 | 30 | 0.698 | 0.08 0.09 0.09 | 0.131 0.078 0.074 | - | 0.696 | - |
| 1 | 1 | 0.976 | 0.06 0.06 0.06 | 0.351 0.328 0.321 | a | 0.975 | a |
| 1 | 3 | 0.933 | 0.06 0.06 0.06 | 0.262 0.235 0.229 | a | 0.932 | a |
| 1 | 5 | 0.893 | 0.06 0.06 0.06 | 0.220 0.192 0.186 | - | 0.893 | - |
| 1 | 15 | 0.805 | 0.07 0.06 0.06 | 0.156 0.120 0.114 | - | 0.805 | - |
| 1 | 30 | 0.768 | 0.07 0.07 0.07 | 0.139 0.099 0.093 | - | 0.768 | - |

**triangle_rho9, slope_data**: agreement rate / TC within share A, B, C / TC negative share A, B, C; met: a = agreement, t = TC.

| size | window | first: agree | first: TC within | first: TC neg | first: met | all: agree | all: met |
|---|---|---|---|---|---|---|---|
| 64 | 1 | 0.932 | 0.08 0.08 0.08 | 0.076 0.023 0.049 | a | 0.923 | a |
| 64 | 3 | 0.893 | 0.08 0.09 0.09 | 0.067 0.010 0.035 | - | 0.884 | - |
| 64 | 5 | 0.871 | 0.09 0.10 0.09 | 0.066 0.008 0.033 | - | 0.863 | - |
| 64 | 15 | 0.831 | 0.09 0.10 0.10 | 0.066 0.007 0.031 | - | 0.826 | - |
| 64 | 30 | 0.804 | 0.09 0.10 0.10 | 0.065 0.007 0.031 | - | 0.799 | - |
| 16 | 1 | 0.951 | 0.07 0.06 0.06 | 0.107 0.071 0.089 | a | 0.950 | a |
| 16 | 3 | 0.920 | 0.07 0.07 0.07 | 0.077 0.035 0.053 | a | 0.918 | a |
| 16 | 5 | 0.902 | 0.08 0.08 0.08 | 0.070 0.026 0.042 | a | 0.901 | a |
| 16 | 15 | 0.868 | 0.09 0.09 0.09 | 0.063 0.014 0.029 | - | 0.867 | - |
| 16 | 30 | 0.845 | 0.09 0.09 0.10 | 0.061 0.012 0.027 | - | 0.844 | - |
| 4 | 1 | 0.974 | 0.05 0.04 0.04 | 0.198 0.194 0.205 | a | 0.972 | a |
| 4 | 3 | 0.958 | 0.06 0.05 0.05 | 0.100 0.092 0.103 | a | 0.956 | a |
| 4 | 5 | 0.950 | 0.06 0.05 0.06 | 0.074 0.063 0.074 | a | 0.947 | a |
| 4 | 15 | 0.933 | 0.07 0.07 0.07 | 0.049 0.031 0.042 | a | 0.931 | a |
| 4 | 30 | 0.921 | 0.08 0.07 0.07 | 0.041 0.019 0.030 | a | 0.919 | a |
| 1 | 1 | 0.985 | 0.05 0.05 0.05 | 0.329 0.333 0.338 | a | 0.984 | a |
| 1 | 3 | 0.976 | 0.05 0.04 0.04 | 0.212 0.219 0.225 | a | 0.974 | a |
| 1 | 5 | 0.971 | 0.05 0.04 0.04 | 0.157 0.163 0.170 | a | 0.969 | a |
| 1 | 15 | 0.961 | 0.06 0.04 0.04 | 0.070 0.069 0.076 | a | 0.960 | a |
| 1 | 30 | 0.954 | 0.06 0.05 0.05 | 0.047 0.042 0.049 | a | 0.953 | a |

**triangle_rho9, slope_truth**: agreement rate / TC within share A, B, C / TC negative share A, B, C; met: a = agreement, t = TC.

| size | window | first: agree | first: TC within | first: TC neg | first: met | all: agree | all: met |
|---|---|---|---|---|---|---|---|
| 64 | 1 | 0.898 | 0.09 0.09 0.10 | 0.075 0.047 0.042 | - | 0.887 | - |
| 64 | 3 | 0.857 | 0.10 0.11 0.11 | 0.063 0.030 0.026 | - | 0.846 | - |
| 64 | 5 | 0.835 | 0.10 0.11 0.11 | 0.059 0.026 0.022 | - | 0.824 | - |
| 64 | 15 | 0.788 | 0.10 0.11 0.12 | 0.055 0.024 0.019 | - | 0.778 | - |
| 64 | 30 | 0.760 | 0.10 0.11 0.12 | 0.054 0.022 0.019 | - | 0.752 | - |
| 16 | 1 | 0.942 | 0.07 0.06 0.07 | 0.101 0.088 0.089 | a | 0.940 | a |
| 16 | 3 | 0.914 | 0.08 0.07 0.08 | 0.068 0.050 0.051 | a | 0.912 | a |
| 16 | 5 | 0.893 | 0.08 0.08 0.08 | 0.059 0.039 0.040 | - | 0.891 | - |
| 16 | 15 | 0.855 | 0.09 0.09 0.09 | 0.047 0.025 0.024 | - | 0.853 | - |
| 16 | 30 | 0.837 | 0.09 0.09 0.10 | 0.044 0.022 0.020 | - | 0.835 | - |
| 4 | 1 | 0.971 | 0.06 0.04 0.05 | 0.195 0.202 0.203 | a | 0.969 | a |
| 4 | 3 | 0.958 | 0.07 0.05 0.06 | 0.097 0.099 0.103 | a | 0.955 | a |
| 4 | 5 | 0.948 | 0.07 0.06 0.06 | 0.071 0.070 0.074 | a | 0.946 | a |
| 4 | 15 | 0.930 | 0.08 0.07 0.07 | 0.045 0.038 0.042 | a | 0.928 | a |
| 4 | 30 | 0.920 | 0.08 0.07 0.08 | 0.035 0.025 0.029 | a | 0.918 | a |
| 1 | 1 | 0.984 | 0.05 0.05 0.05 | 0.326 0.337 0.337 | a | 0.984 | a |
| 1 | 3 | 0.977 | 0.05 0.04 0.04 | 0.209 0.223 0.225 | a | 0.976 | a |
| 1 | 5 | 0.972 | 0.05 0.04 0.04 | 0.154 0.167 0.169 | a | 0.971 | a |
| 1 | 15 | 0.962 | 0.06 0.04 0.05 | 0.066 0.072 0.075 | a | 0.961 | a |
| 1 | 30 | 0.958 | 0.06 0.05 0.05 | 0.044 0.045 0.048 | a | 0.957 | a |
