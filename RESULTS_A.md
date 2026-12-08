# RESULTS_A: agreed scene (Study A, Focus 1)

Pre-registration: `criteria/agreed_scene.yaml`, committed in daac9db before the run (approved with nine changes).
Code: 7dc5ccd; every cell records code and criteria commit daac9db, clean tree.
Run: 24 cells, 1000 trials per primary cell and 300 per sensitivity cell, trial seed base 20264100, on 4 processes.
Peak memory was 662-663 MB per worker; wall time 20.5 min per primary cell and 5-6 min per sensitivity cell.
Analysis: `agreed_scene/report.py` computes every number, and `agreed_scene/tables.py` only formats them. `report.py` was
written during the run and committed unchanged before any result was seen.
Outputs: `results/agreed_scene/summary.json`, `tables.md` and `posthoc.json`. The per-cell arrays are not tracked in git
from commit 7d82e7e on. Their sha256 checksums are in `results/agreed_scene/MANIFEST_npz.txt`; retrieve them from history at
commit 09922b4.

95% CIs are percentile intervals from a trial-block bootstrap (2000 resamples, seed 20264199). The grid rates are pooled
counts without CIs; the grid is descriptive. There is one seed base, so there are no per-seed rows; trials are the
resampling unit.

Healthy conditions only. Everything here is simulation with the stated model (datasheet noise by range, reflectance and
light; the zone and multitarget assumptions in the criteria file). Nothing has been checked on hardware.

## Verdicts

| item | rule | result | verdict |
|---|---|---|---|
| **A1** | at rho = 0, each pair agrees within 3 sigma on >= 90% of zone-frames valid on all three, pooled over the 15 scenes | AB 0.9677 [0.9671, 0.9683], AC 0.9723 [0.9717, 0.9729], BC 0.9452 [0.9439, 0.9465] | **PASS** |
| **A2** | at rho = 0, disagreement rate at edges and at close range each >= 2x 'elsewhere', with the CI lower bound > 1 | edge 12.99x [12.73, 13.26]; close **1.17x** [1.12, 1.22] | **FAIL** (close range) |
| A3 | operating point per rho (descriptive) | pooled over all scenes: agreement at 1 zone x 1 frame for every rho; **TC: none** at any grid point for any rho | see below |
| P1 | flat matte boards alone, rho = 0: every pair >= 0.90 | 0.9973 every pair | holds |
| P2 | size 1, window 1, rho = 0: TC (difference form) fails | share within tolerance 0.10; negatives 37% (A), 32% (B, C) | holds |
| P3 | size 1, rho = 0: some window <= 30 meets TC | pooled over all scenes: no window (window 30: within 0.44, A negatives 9.5%) | **does not hold** |
| P4 | rho = 0.9 makes TC look better (median v_est / v_true lower than at rho = 0 for every sensor; agreement not lower) | medians -0.05/+0.05/+0.05 at rho 0 against -0.89/-0.85/-0.85 at rho 0.9 (corrected; first reported as -0.72/-0.60/-0.60, see Post-hoc 1); agreement 0.9617 against 0.9697 | holds (unchanged by the correction) |

The A1 note from the criteria applies here. Pure noise with honest sigma gives about 99.7% agreement at 3 sigma. The flat
boards reach 0.9973, exactly that. The gap to 0.96 comes from geometry: the depth-varied scenes and the desk.

## What the numbers say

1. **Flat matte targets.** The three sensors agree on flat matte targets from one zone and one frame. On the flat boards
   pair agreement is 0.9973 at every rho. At the grid level the smallest decision unit meets agreement (0.997), and TC
   meets its tolerance at 1 zone x 30 frames at rho = 0 in every spacing, light and N cell. Grey boards at 1.5 and 2 m are
   never valid on all three sensors in the dark (typical max range 1.3 m), so they contribute nothing.
2. **Depth-varied scenes and the desk.** Agreement per zone-frame is 0.856 (angled, 50 cm) to 0.945 (step, 100 cm), and
   0.885 on the desk. Pooling larger units makes agreement worse, not better: 0.617 at 64 zones x 30 frames pooled over
   all scenes, 0.056 on the depth-varied group and 0.026 on the desk. A bigger unit averages the noise away, and what is
   left is the deterministic difference between what B, C and A see there. That difference is parallax, the footprint and
   the reprojection's assumption of a locally perpendicular surface.
3. **TC with the difference form.** It never meets the tolerance on the depth-varied group or the desk at any grid point
   or rho. On the depth-varied group at rho = 0, A (the middle sensor) has 27-28% negative estimates. B's and C's
   geometric errors in A's grid inflate d_BC, which pulls v_A down.
4. **TC with the covariance form (depth-varied scenes only, rho = 0).** It meets the tolerance at 4 zones x 15 frames and at
   16 zones x 15 frames (also x 30). Within one region the truth varies across zones, which is what this form needs. At
   1 zone the truth is constant over frames, and it fails at every window.
5. **Error correlation.** The within-zone correlation of the errors in A's grid recovers the shared correlation for rho up
   to 0.6 in the primary cell (0.275/0.549 at rho 0.3/0.6; 0.82 at 0.9), with 0.000 at rho = 0. It is lower at 4 cm
   spacing (BC 0.650 at rho 0.9) and at 5 klx (BC 0.512).
6. **Correlated error and TC.** With rho > 0, TC under-estimates the full variance as predicted. At rho 0.9, size 1 x 30
   frames, pooled over all scenes, the median v/full is 0.110 (A) and 0.149/0.150 (B, C), close to 1 - rho = 0.1. These
   are corrected values; see Post-hoc 1. Against the own-error truth (1 - rho) sigma^2 the estimates are too high: v/own is
   1.10 (A) and 1.49/1.50 (B, C) in the primary cell, and 5.7-7.5 for B and C at 4 cm and at 5 klx.

## Where disagreements fall (A2)

At rho = 0, the rates with 95% CIs are:

| category | rate | 95% CI |
|---|---|---|
| edge | 0.2977 | [0.2949, 0.3007] |
| close | 0.0267 | [0.0257, 0.0278] |
| near max | 0.0030 | [0.0029, 0.0030] |
| elsewhere | 0.0229 | [0.0224, 0.0235] |

The 'elsewhere' count is not zero, so the Wilson bound was not needed. Close range is barely above 'elsewhere' (1.17x).
'Elsewhere' is itself about 8x the pure-noise rate of 0.0027. Most of it is the BC pair at 0.0410; AB is 0.0146 and AC
0.0138.

Post hoc: the excess matches geometric disagreement on the angled boards and the desk that the edge flag does not cover.
A tilted surface inside a zone is not an edge in this definition, but it breaks the reprojection's assumption of a
perpendicular surface.

Close range reaches 2x only at rho = 0.9 (2.01x), and only because 'elsewhere' falls as rho rises. The close-range rate
itself stays at 0.0265-0.0267.

## Post-hoc follow-ups (requested after the results; exploratory; no change to criteria or verdicts)

**1. TC median consistency.** At rho 0.9 the own-error variance is 0.1x the full variance, so v/own must be 10x v/full.
The first version reported v/full medians of 0.28 (A) and 0.40 (B, C) next to v/own 1.10 and 1.49/1.50, which is not
consistent. Both numbers were for the primary cell, all scenes pooled, 1 zone x 30 frames, first targets, difference form.

The v/full numbers were wrong. The report interpolated each median inside one histogram bin, and against the full variance
that bin spans rel -1 to -0.5. The two histograms hold the same per-unit ratios, so `agreed_scene/posthoc.py` merges their
cut points before reading the median.

Corrected, v/full is 0.110/0.149/0.150 and v/own is 1.10/1.49/1.50: exactly 10x. The negative shares are identical in both
histograms (0.151/0.046/0.048), as they must be. The TC median table below and item 6 above are corrected. Rho = 0 values
and every verdict are unchanged: P4 needs only the rho 0.9 median to be below the rho 0 one, and it still is. The stored
`summary.json` keeps the pre-registered analysis's original numbers.

**Regenerated trials for items 2 and 3.** The run stored counts only. For items 2 and 3 the primary rho = 0 cell's 1000
trials were re-simulated from the pre-registered seeds with the committed code. Every trial was checked against the stored
run: agree3 per scene and grid_agree per scene group matched in all 1000 trials. So these are the run's own samples, not a
new experiment. Outputs are in `results/agreed_scene/posthoc.json`.

**2. Size of the systematic differences at 64 zones x 30 frames.** The unit is the whole image over 30 frames (two units per
scene and trial). The threshold is the agreement tolerance, 3 sqrt(mean(s1^2 + s2^2) / n).

| group | pair | units | agreeing | median abs mean diff (mm) | 95th pct (mm) | median (% of range) | 95th pct (% of range) | median threshold (mm) |
|---|---|---|---|---|---|---|---|---|
| flat | AB | 16000 | 0.976 | 0.33 | 1.77 | 0.048 | 0.153 | 1.51 |
| flat | AC | 16000 | 0.973 | 0.34 | 1.81 | 0.049 | 0.157 | 1.51 |
| flat | BC | 16000 | 0.959 | 0.38 | 1.89 | 0.054 | 0.183 | 1.58 |
| varied | AB | 8000 | 0.049 | 15.3 | 36.8 | 1.84 | 4.08 | 1.73 |
| varied | AC | 8000 | 0.087 | 11.0 | 39.6 | 1.34 | 4.02 | 1.71 |
| varied | BC | 8000 | 0.033 | 21.6 | 63.8 | 2.12 | 6.02 | 1.80 |
| desk | AB | 2000 | 0.054 | 30.4 | 42.4 | 4.27 | 5.93 | 1.70 |
| desk | AC | 2000 | 0.023 | 36.6 | 49.9 | 4.94 | 6.74 | 1.70 |
| desk | BC | 2000 | 0.000 | 44.9 | 56.2 | 5.92 | 7.34 | 1.87 |

On flat boards the whole-image mean differences are a fraction of a millimetre, at the noise level. On the depth-varied
scenes they are 11-22 mm (median), 1.3-2.1% of range. On the desk they are 30-45 mm, 4-6% of range. Both are about 10-25x
the 1.7-1.9 mm tolerance of a 64-zone x 30-frame unit, so large units fail on geometry, not noise.

**3. Pairwise mean squared differences and TC's v_A (first targets, triples, mm^2).** 'edge' means edge_mask zones, i.e.
A's, B's or C's footprint straddles a depth edge.

| group | zones | samples | d_AB | d_AC | d_BC | v_A | v_B | v_C |
|---|---|---|---|---|---|---|---|---|
| flat | all (no edges) | 27148806 | 934 | 934 | 933 | 467 | 467 | 467 |
| varied | all | 13798607 | 2254 | 1570 | 2998 | 413 | 1841 | 1157 |
| varied | without edges | 11923255 | 1083 | 1058 | 1838 | 151 | 932 | 907 |
| varied | edges only | 1875352 | 9701 | 4829 | 10368 | 2081 | 7620 | 2748 |
| desk | all | 2995862 | 9066 | 54688 | 47025 | 8364 | 702 | 46323 |
| desk | without edges | 2366448 | 871 | 815 | 897 | 394 | 477 | 420 |
| desk | edges only | 629414 | 39877 | 257237 | 220456 | 38329 | 1548 | 218908 |

On flat boards the three d's are equal and TC gives each sensor about 467 mm^2, the noise level.

On the depth-varied scenes without edge zones, d_BC (1838) is much larger than d_AB and d_AC (1083, 1058). B and C (2.5 cm
either side of A) disagree with each other more than either disagrees with A. On the angled board, the step and the table
a tilted or offset surface inside a zone shifts B's and C's readings in opposite directions after reprojection. A sits
between them, so d_BC gets both geometric errors while d_AB and d_AC get one each. That pulls v_A = (d_AB + d_AC - d_BC) / 2
down to 151 mm^2, about a third of the noise level, and at small samples below zero, which is where A's negatives come from.
The geometric error is charged to B and C (932, 907).

On the desk the non-edge zones behave like noise (d = 815-897). The edge zones dominate, and there C's differences are
largest: d_AC 257237 and d_BC 220456 against d_AB 39877, so v_C = 218908 mm^2 (about 470 mm RMS). C, on the right, sees the
table-edge / object boundaries differently from A and B in this layout.

This is exploratory and was not tested against any pre-registered prediction.

**3b. Angled boards vs step targets, edge zones excluded (post-hoc, requested 2026-09-30).** The user's hypothesis: the
excess in d_BC comes from the reprojection's locally-perpendicular assumption, so it should appear on the angled boards
and not on the step targets. The data are the same 1000 regenerated trials, again all matching the stored run. The group
figures in item 3 were reproduced identically. Values are in mm^2.

| scenes (no edge zones) | samples | d_AB | d_AC | d_BC | v_A | v_B | v_C |
|---|---|---|---|---|---|---|---|
| angled boards (50 + 100 cm) | 6366265 | 1391 | 1367 | 2806 | -24 | 1415 | 1391 |
| angled, 50 cm | 3077154 | 949 | 902 | 1804 | 24 | 925 | 878 |
| angled, 100 cm | 3289111 | 1805 | 1801 | 3744 | -69 | 1874 | 1870 |
| step targets (50 + 100 cm) | 5556990 | 729 | 704 | 730 | 352 | 378 | 352 |
| step, 50 cm | 2719875 | 400 | 349 | 400 | 175 | 226 | 174 |
| step, 100 cm | 2837115 | 1045 | 1044 | 1046 | 522 | 523 | 523 |

The pattern is as hypothesised. On the angled boards d_BC is about twice d_AB and d_AC (2806 against 1391 and 1367), so
d_BC is about d_AB + d_AC. v_A falls to about zero (-24 mm^2) and A's noise becomes invisible to TC. On the step targets,
away from the edge, the three d's are equal (729 / 704 / 730) and the three estimates agree (352-378 mm^2), as on the flat
boards.

The angled-board result is what B and C would give if their geometric errors in A's grid were equal and opposite, with A
between them. That is the signature of the locally-perpendicular assumption on a surface tilted 45 deg about the vertical
axis, with B and C displaced left and right. This pattern is consistent with the hypothesis but does not isolate it. Other
effects specific to a sloped surface (the footprint average over the slope, nearest-point-wins binning) would push the same
way; a reprojection with a sloped-surface model would be the direct test.

Notes:
- No zone of angled_50 is edge-flagged, so its 'all' and 'no edge' rows are the same.
- The step targets' excess in item 3 therefore comes only from their edge zones: all zones give d_AB 2971, d_AC 1607,
  d_BC 2972.

## Sensitivities (see the tables)

- **Spacing.** Pooled agreement is 0.9688 at 1.5 cm and 0.9634 at 4 cm. Valid overlap falls with spacing: 0.818, 0.763,
  0.704.
- **5 klx (stress condition).** Pooled agreement is higher (0.9803) because far and dark zones drop out: valid overlap
  0.445. At rho = 0, pooled TC meets at 64 zones x 5 frames, the only pooled TC operating point in the study.
  Misalignment error RMS doubles, 0.06 against 0.03 deg.
- **N = 1 and merge distance 0.3 m.** Neither changes any result by more than 0.002 in agreement. The operating points
  are the same as in the primary cells.
- **Calibration.** Radial distance was detected in 100% of trials in every cell. The misalignment error RMS is
  0.032-0.033 deg in the dark (max 0.12 deg in the primary rho = 0 cell).

## Operating point per rho (primary, 2.5 cm, dark, N = 2)

| rho | pooled: agreement | pooled: TC | flat: TC (= both) | varied: TC | desk: agreement / TC |
|---|---|---|---|---|---|
| 0 | 1 zone x 1 frame | none | 1 zone x 30 frames | none | none / none |
| 0.3 | 1 zone x 1 frame | none | 4 zones x 15 frames | none | none / none |
| 0.6 | 1 zone x 1 frame | none | none | none | none / none |
| 0.9 | 1 zone x 1 frame | none | none | none | none / none |

TC is judged against the full variance. Above rho 0.3 the shared error makes it under-estimate beyond the 30% tolerance,
so 'none' at high rho is the predicted blindness, not noise.

## Limitations

- **Independent frames.** Frames are modelled as independent. Real sensors likely have slowly varying (temporally
  correlated) errors, so the window gains here (P3 on flat boards, the covariance form at 15-30 frames) may be smaller on
  hardware.
- **Assumptions.** The merge distance (0.6 m, unverified), N = 2, the detection curve, the status codes and the signal
  units are assumptions. N = 1 and a 0.3 m merge distance did not change the results.
- **Reported sigma.** The reported sigma equals the model's true sigma, so A1 cannot test sigma honesty here. On real data
  it will.
- **Edge flag.** The edge flag uses simulation truth. Recorded data will need an edge detector from the data.
- **5 klx.** Labelled a stress condition throughout.

## Every loss or tie

- A2 fails, on close range: 1.17x against 2x.
- P3 fails when pooled over all scenes. It holds on flat boards only, post hoc by group.
- Pooled TC meets nowhere in the primary cells, and in only one sensitivity cell (5 klx, rho 0, 64 x 5).
- The desk never meets agreement at the grid level in the dark.
- The covariance form never meets at 1 zone.

---

# Full tables

## Pair agreement within 3 sigma, zone-frames valid on all three (primary cells)

| rho | AB | AC | BC | pooled | flat boards only (pooled) |
|---|---|---|---|---|---|
| 0.0 | 0.9677 [0.9671, 0.9683] | 0.9723 [0.9717, 0.9729] | 0.9452 [0.9439, 0.9465] | 0.9617 [0.9612, 0.9622] | 0.9973 |
| 0.3 | 0.9713 [0.9707, 0.9719] | 0.9762 [0.9756, 0.9768] | 0.9484 [0.9472, 0.9497] | 0.9653 [0.9648, 0.9658] | 0.9988 |
| 0.6 | 0.9736 [0.9730, 0.9742] | 0.9790 [0.9785, 0.9796] | 0.9511 [0.9499, 0.9524] | 0.9679 [0.9674, 0.9684] | 0.9991 |
| 0.9 | 0.9746 [0.9740, 0.9752] | 0.9811 [0.9805, 0.9816] | 0.9535 [0.9522, 0.9548] | 0.9697 [0.9692, 0.9702] | 0.9991 |

### Per scene (primary, rho = 0; pooled over pairs; valid overlap = share of A zone-frames valid on all three)

| scene | agreement | 95% CI | valid overlap |
|---|---|---|---|
| board_white_30 | 0.9974 | [0.9973, 0.9974] | 0.749 |
| board_white_50 | 0.9973 | [0.9973, 0.9973] | 0.859 |
| board_white_100 | 0.9973 | [0.9973, 0.9973] | 0.980 |
| board_white_150 | 0.9973 | [0.9973, 0.9973] | 0.997 |
| board_white_200 | 0.9973 | [0.9973, 0.9973] | 1.000 |
| board_gray_30 | 0.9974 | [0.9974, 0.9975] | 0.749 |
| board_gray_50 | 0.9974 | [0.9973, 0.9974] | 0.859 |
| board_gray_100 | 0.9973 | [0.9973, 0.9973] | 0.877 |
| board_gray_150 | no zone valid on all three | - | 0.000 |
| board_gray_200 | no zone valid on all three | - | 0.000 |
| angled_50 | 0.8559 | [0.8508, 0.8606] | 0.801 |
| angled_100 | 0.9282 | [0.9252, 0.9307] | 0.941 |
| step_50 | 0.8934 | [0.8916, 0.8952] | 0.867 |
| step_100 | 0.9449 | [0.9428, 0.9466] | 0.984 |
| desk | 0.8854 | [0.8828, 0.8889] | 0.780 |

## Where disagreements fall (all pair-valid first-target samples, pooled over pairs)


**rho = 0.0**

| category | samples | disagreements | rate | 95% CI | ratio to elsewhere | 95% CI |
|---|---|---|---|---|---|---|
| edge | 7991920 | 2379441 | 0.2977 | [0.2949, 0.3007] | 12.99 | [12.73, 13.26] |
| close | 23024493 | 615842 | 0.0267 | [0.0257, 0.0278] | 1.17 | [1.12, 1.22] |
| near_max | 7698580 | 22844 | 0.0030 | [0.0029, 0.0030] | 0.13 | [0.13, 0.13] |
| elsewhere | 98777669 | 2263514 | 0.0229 | [0.0224, 0.0235] | 1 | - |

**rho = 0.3**

| category | samples | disagreements | rate | 95% CI | ratio to elsewhere | 95% CI |
|---|---|---|---|---|---|---|
| edge | 7991644 | 2330164 | 0.2916 | [0.2886, 0.2946] | 15.62 | [15.25, 16.00] |
| close | 23022329 | 612680 | 0.0266 | [0.0256, 0.0277] | 1.43 | [1.36, 1.49] |
| near_max | 7699264 | 4813 | 0.0006 | [0.0006, 0.0007] | 0.03 | [0.03, 0.04] |
| elsewhere | 98782980 | 1844421 | 0.0187 | [0.0182, 0.0192] | 1 | - |

**rho = 0.6**

| category | samples | disagreements | rate | 95% CI | ratio to elsewhere | 95% CI |
|---|---|---|---|---|---|---|
| edge | 7992262 | 2285105 | 0.2859 | [0.2826, 0.2891] | 18.27 | [17.77, 18.79] |
| close | 23020659 | 610273 | 0.0265 | [0.0255, 0.0276] | 1.69 | [1.61, 1.78] |
| near_max | 7700135 | 1717 | 0.0002 | [0.0002, 0.0003] | 0.01 | [0.01, 0.02] |
| elsewhere | 98788180 | 1545883 | 0.0156 | [0.0152, 0.0161] | 1 | - |

**rho = 0.9**

| category | samples | disagreements | rate | 95% CI | ratio to elsewhere | 95% CI |
|---|---|---|---|---|---|---|
| edge | 7996435 | 2281917 | 0.2854 | [0.2821, 0.2886] | 21.60 | [20.99, 22.24] |
| close | 23018465 | 609907 | 0.0265 | [0.0255, 0.0275] | 2.01 | [1.91, 2.10] |
| near_max | 7701294 | 1211 | 0.0002 | [0.0001, 0.0002] | 0.01 | [0.01, 0.02] |
| elsewhere | 98794266 | 1305116 | 0.0132 | [0.0128, 0.0137] | 1 | - |

Per pair, rho = 0 (rate):

| pair | edge | close | near max | elsewhere |
|---|---|---|---|---|
| AB | 0.3209 | 0.0242 | 0.0029 | 0.0146 |
| AC | 0.2262 | 0.0275 | 0.0029 | 0.0138 |
| BC | 0.3530 | 0.0288 | 0.0031 | 0.0410 |

## Errors (primary, rho = 0)

| | A | B | C |
|---|---|---|---|
| own grid: bias (mm) | -0.000 | -0.002 | 0.002 |
| own grid: RMS (mm) | 19.57 | 19.53 | 19.54 |
| A's grid: bias (mm) | 0.49 | -0.31 | 0.45 |
| A's grid: RMS (mm) | 28.66 | 32.25 | 62.54 |

## Error correlation (A's grid, within-zone, pooled; 95% CIs)

| cell | AB | AC | BC |
|---|---|---|---|
| s25_rho0_dark_n2 | 0.000 [-0.000, 0.000] | -0.000 [-0.001, 0.000] | -0.000 [-0.001, 0.000] |
| s25_rho3_dark_n2 | 0.275 [0.273, 0.276] | 0.272 [0.270, 0.273] | 0.264 [0.262, 0.266] |
| s25_rho6_dark_n2 | 0.549 [0.546, 0.553] | 0.544 [0.541, 0.547] | 0.529 [0.525, 0.532] |
| s25_rho9_dark_n2 | 0.824 [0.819, 0.829] | 0.817 [0.812, 0.822] | 0.793 [0.788, 0.799] |
| s15_rho0_dark_n2 | -0.000 [-0.001, 0.000] | 0.000 [-0.001, 0.001] | 0.000 [-0.000, 0.001] |
| s15_rho3_dark_n2 | 0.279 [0.275, 0.282] | 0.279 [0.275, 0.282] | 0.273 [0.269, 0.277] |
| s15_rho6_dark_n2 | 0.557 [0.550, 0.564] | 0.557 [0.550, 0.564] | 0.545 [0.537, 0.553] |
| s15_rho9_dark_n2 | 0.835 [0.825, 0.846] | 0.834 [0.823, 0.845] | 0.816 [0.804, 0.829] |
| s40_rho0_dark_n2 | -0.000 [-0.001, 0.001] | -0.000 [-0.001, 0.001] | -0.001 [-0.001, 0.000] |
| s40_rho3_dark_n2 | 0.241 [0.235, 0.246] | 0.241 [0.235, 0.246] | 0.215 [0.209, 0.222] |
| s40_rho6_dark_n2 | 0.482 [0.470, 0.493] | 0.482 [0.471, 0.493] | 0.432 [0.419, 0.445] |
| s40_rho9_dark_n2 | 0.724 [0.706, 0.740] | 0.725 [0.707, 0.742] | 0.650 [0.629, 0.669] |
| s25_rho0_5klx_n2 | 0.000 [-0.000, 0.001] | -0.000 [-0.001, 0.000] | -0.000 [-0.001, 0.001] |
| s25_rho3_5klx_n2 | 0.221 [0.214, 0.228] | 0.207 [0.198, 0.215] | 0.169 [0.161, 0.176] |
| s25_rho6_5klx_n2 | 0.442 [0.428, 0.455] | 0.415 [0.398, 0.431] | 0.340 [0.325, 0.354] |
| s25_rho9_5klx_n2 | 0.665 [0.643, 0.686] | 0.626 [0.602, 0.651] | 0.512 [0.490, 0.535] |
| s25_rho0_dark_n1 | 0.000 [-0.000, 0.001] | -0.000 [-0.001, 0.001] | -0.000 [-0.001, 0.001] |
| s25_rho3_dark_n1 | 0.281 [0.279, 0.284] | 0.282 [0.279, 0.284] | 0.269 [0.266, 0.272] |
| s25_rho6_dark_n1 | 0.562 [0.557, 0.567] | 0.563 [0.558, 0.568] | 0.538 [0.532, 0.544] |
| s25_rho9_dark_n1 | 0.843 [0.835, 0.850] | 0.845 [0.838, 0.853] | 0.808 [0.798, 0.816] |
| s25_rho0_dark_n2_m3 | 0.001 [-0.000, 0.001] | -0.000 [-0.001, 0.000] | 0.000 [-0.001, 0.001] |
| s25_rho3_dark_n2_m3 | 0.273 [0.269, 0.276] | 0.273 [0.271, 0.276] | 0.265 [0.262, 0.268] |
| s25_rho6_dark_n2_m3 | 0.545 [0.538, 0.551] | 0.547 [0.542, 0.553] | 0.530 [0.524, 0.536] |
| s25_rho9_dark_n2_m3 | 0.818 [0.808, 0.827] | 0.821 [0.812, 0.828] | 0.795 [0.786, 0.804] |

## Operating points (least size x window; pooled over all scenes and per scene group)

| cell | pooled: agree | pooled: TC | pooled: both | flat: agree | flat: TC | flat: both | varied: agree / TC | desk: agree / TC |
|---|---|---|---|---|---|---|---|---|
| s25_rho0_dark_n2 | first 1z x 1f | none | none | first 1z x 1f | first 1z x 30f | first 1z x 30f | first 1z x 1f / none | none / none |
| s25_rho3_dark_n2 | first 1z x 1f | none | none | first 1z x 1f | first 4z x 15f | first 4z x 15f | first 1z x 1f / none | none / none |
| s25_rho6_dark_n2 | first 1z x 1f | none | none | first 1z x 1f | none | none | first 1z x 1f / none | none / none |
| s25_rho9_dark_n2 | first 1z x 1f | none | none | first 1z x 1f | none | none | first 1z x 1f / none | none / none |
| s15_rho0_dark_n2 | first 1z x 1f | none | none | first 1z x 1f | first 1z x 30f | first 1z x 30f | first 1z x 1f / none | none / none |
| s15_rho3_dark_n2 | first 1z x 1f | none | none | first 1z x 1f | first 64z x 3f | first 64z x 3f | first 1z x 1f / none | none / none |
| s15_rho6_dark_n2 | first 1z x 1f | none | none | first 1z x 1f | none | none | first 1z x 1f / none | none / none |
| s15_rho9_dark_n2 | first 1z x 1f | none | none | first 1z x 1f | none | none | first 1z x 1f / none | none / none |
| s40_rho0_dark_n2 | first 1z x 1f | none | none | first 1z x 1f | first 1z x 30f | first 1z x 30f | first 1z x 1f / none | none / none |
| s40_rho3_dark_n2 | first 1z x 1f | none | none | first 1z x 1f | first 16z x 3f | first 16z x 3f | first 1z x 1f / none | none / none |
| s40_rho6_dark_n2 | first 1z x 1f | none | none | first 1z x 1f | none | none | first 1z x 1f / none | none / none |
| s40_rho9_dark_n2 | first 1z x 1f | none | none | first 1z x 1f | none | none | first 1z x 1f / none | none / none |
| s25_rho0_5klx_n2 | first 1z x 1f | first 64z x 5f | none | first 1z x 1f | first 1z x 30f | first 1z x 30f | first 1z x 1f / none | first 1z x 1f / none |
| s25_rho3_5klx_n2 | first 1z x 1f | none | none | first 1z x 1f | first 16z x 3f | first 16z x 3f | first 1z x 1f / none | first 1z x 1f / none |
| s25_rho6_5klx_n2 | first 1z x 1f | none | none | first 1z x 1f | none | none | first 1z x 1f / none | first 1z x 1f / none |
| s25_rho9_5klx_n2 | first 1z x 1f | none | none | first 1z x 1f | none | none | first 1z x 1f / none | first 1z x 1f / none |
| s25_rho0_dark_n1 | first 1z x 1f | none | none | first 1z x 1f | first 1z x 30f | first 1z x 30f | first 1z x 1f / none | none / none |
| s25_rho3_dark_n1 | first 1z x 1f | none | none | first 1z x 1f | first 4z x 15f | first 4z x 15f | first 1z x 1f / none | none / none |
| s25_rho6_dark_n1 | first 1z x 1f | none | none | first 1z x 1f | none | none | first 1z x 1f / none | none / none |
| s25_rho9_dark_n1 | first 1z x 1f | none | none | first 1z x 1f | none | none | first 1z x 1f / none | none / none |
| s25_rho0_dark_n2_m3 | first 1z x 1f | none | none | first 1z x 1f | first 1z x 30f | first 1z x 30f | first 1z x 1f / none | none / none |
| s25_rho3_dark_n2_m3 | first 1z x 1f | none | none | first 1z x 1f | first 4z x 15f | first 4z x 15f | first 1z x 1f / none | none / none |
| s25_rho6_dark_n2_m3 | first 1z x 1f | none | none | first 1z x 1f | none | none | first 1z x 1f / none | none / none |
| s25_rho9_dark_n2_m3 | first 1z x 1f | none | none | first 1z x 1f | none | none | first 1z x 1f / none | none / none |

## Sensitivity cells: agreement, overlap, calibration

| cell | trials | AB | AC | BC | pooled | flat | valid overlap | misalignment error RMS (deg) | radial detected |
|---|---|---|---|---|---|---|---|---|---|
| s25_rho0_dark_n2 | 1000 | 0.9677 | 0.9723 | 0.9452 | 0.9617 | 0.9973 | 0.763 | 0.032 | 1.000 |
| s25_rho3_dark_n2 | 1000 | 0.9713 | 0.9762 | 0.9484 | 0.9653 | 0.9988 | 0.763 | 0.032 | 1.000 |
| s25_rho6_dark_n2 | 1000 | 0.9736 | 0.9790 | 0.9511 | 0.9679 | 0.9991 | 0.763 | 0.032 | 1.000 |
| s25_rho9_dark_n2 | 1000 | 0.9746 | 0.9811 | 0.9535 | 0.9697 | 0.9991 | 0.763 | 0.032 | 1.000 |
| s15_rho0_dark_n2 | 300 | 0.9757 | 0.9773 | 0.9532 | 0.9688 | 0.9973 | 0.818 | 0.033 | 1.000 |
| s15_rho3_dark_n2 | 300 | 0.9796 | 0.9815 | 0.9582 | 0.9731 | 0.9993 | 0.818 | 0.033 | 1.000 |
| s15_rho6_dark_n2 | 300 | 0.9816 | 0.9839 | 0.9625 | 0.9760 | 0.9996 | 0.819 | 0.033 | 1.000 |
| s15_rho9_dark_n2 | 300 | 0.9820 | 0.9851 | 0.9668 | 0.9780 | 0.9996 | 0.819 | 0.032 | 1.000 |
| s40_rho0_dark_n2 | 300 | 0.9716 | 0.9728 | 0.9456 | 0.9634 | 0.9974 | 0.704 | 0.032 | 1.000 |
| s40_rho3_dark_n2 | 300 | 0.9740 | 0.9756 | 0.9467 | 0.9654 | 0.9985 | 0.704 | 0.032 | 1.000 |
| s40_rho6_dark_n2 | 300 | 0.9753 | 0.9778 | 0.9473 | 0.9668 | 0.9986 | 0.704 | 0.032 | 1.000 |
| s40_rho9_dark_n2 | 300 | 0.9759 | 0.9798 | 0.9481 | 0.9679 | 0.9986 | 0.704 | 0.032 | 1.000 |
| s25_rho0_5klx_n2 | 300 | 0.9787 | 0.9852 | 0.9769 | 0.9803 | 0.9974 | 0.445 | 0.061 | 1.000 |
| s25_rho3_5klx_n2 | 300 | 0.9806 | 0.9875 | 0.9797 | 0.9826 | 0.9982 | 0.445 | 0.060 | 1.000 |
| s25_rho6_5klx_n2 | 300 | 0.9811 | 0.9886 | 0.9820 | 0.9839 | 0.9983 | 0.446 | 0.059 | 1.000 |
| s25_rho9_5klx_n2 | 300 | 0.9808 | 0.9893 | 0.9838 | 0.9846 | 0.9983 | 0.446 | 0.057 | 1.000 |
| s25_rho0_dark_n1 | 300 | 0.9674 | 0.9723 | 0.9434 | 0.9610 | 0.9973 | 0.761 | 0.032 | 1.000 |
| s25_rho3_dark_n1 | 300 | 0.9710 | 0.9762 | 0.9467 | 0.9646 | 0.9988 | 0.761 | 0.032 | 1.000 |
| s25_rho6_dark_n1 | 300 | 0.9732 | 0.9790 | 0.9494 | 0.9672 | 0.9990 | 0.761 | 0.033 | 1.000 |
| s25_rho9_dark_n1 | 300 | 0.9742 | 0.9810 | 0.9522 | 0.9691 | 0.9991 | 0.761 | 0.033 | 1.000 |
| s25_rho0_dark_n2_m3 | 300 | 0.9676 | 0.9722 | 0.9442 | 0.9613 | 0.9973 | 0.762 | 0.033 | 1.000 |
| s25_rho3_dark_n2_m3 | 300 | 0.9712 | 0.9763 | 0.9474 | 0.9649 | 0.9988 | 0.762 | 0.032 | 1.000 |
| s25_rho6_dark_n2_m3 | 300 | 0.9734 | 0.9791 | 0.9500 | 0.9675 | 0.9991 | 0.762 | 0.032 | 1.000 |
| s25_rho9_dark_n2_m3 | 300 | 0.9745 | 0.9811 | 0.9525 | 0.9694 | 0.9991 | 0.763 | 0.032 | 1.000 |

## TC median relative error at size 1, window 30, first targets (difference form), both truths, pooled over all scenes

Corrected after the results (post-hoc, 2026-09-30): the medians are read from the merged cut points of the full- and own-variance histograms of the same per-unit ratios (agreed_scene/posthoc.py). The first version read each histogram separately and interpolated inside one bin; against the full variance at rho >= 0.3 that bin spans -1 to -0.5, which gave e.g. -0.72 / -0.60 at rho 0.9 instead of -0.89 / -0.85. Rho = 0 values are unchanged.

| cell | full variance: A, B, C | own-error variance: A, B, C |
|---|---|---|
| s25_rho0_dark_n2 | -0.048 +0.051 +0.049 | -0.048 +0.051 +0.049 |
| s25_rho3_dark_n2 | -0.292 -0.161 -0.161 | +0.011 +0.198 +0.198 |
| s25_rho6_dark_n2 | -0.574 -0.456 -0.455 | +0.065 +0.361 +0.363 |
| s25_rho9_dark_n2 | -0.890 -0.851 -0.850 | +0.099 +0.493 +0.496 |
| s15_rho0_dark_n2 | -0.061 +0.057 +0.061 | -0.061 +0.057 +0.061 |
| s15_rho3_dark_n2 | -0.340 -0.216 -0.209 | -0.057 +0.121 +0.130 |
| s15_rho6_dark_n2 | -0.622 -0.537 -0.533 | -0.054 +0.156 +0.167 |
| s15_rho9_dark_n2 | -0.906 -0.881 -0.880 | -0.056 +0.186 +0.196 |
| s40_rho0_dark_n2 | -0.036 +0.034 +0.035 | -0.036 +0.034 +0.035 |
| s40_rho3_dark_n2 | -0.229 -0.113 -0.107 | +0.102 +0.266 +0.276 |
| s40_rho6_dark_n2 | -0.481 -0.308 -0.295 | +0.298 +0.729 +0.763 |
| s40_rho9_dark_n2 | -0.841 -0.425 -0.392 | +0.594 +4.748 +5.077 |
| s25_rho0_5klx_n2 | -0.041 +0.054 +0.048 | -0.041 +0.054 +0.048 |
| s25_rho3_5klx_n2 | -0.249 -0.078 -0.052 | +0.074 +0.318 +0.354 |
| s25_rho6_5klx_n2 | -0.506 -0.249 -0.182 | +0.236 +0.877 +1.045 |
| s25_rho9_5klx_n2 | -0.853 -0.377 -0.247 | +0.470 +5.225 +6.532 |
| s25_rho0_dark_n1 | -0.049 +0.052 +0.050 | -0.049 +0.052 +0.050 |
| s25_rho3_dark_n1 | -0.292 -0.156 -0.161 | +0.011 +0.206 +0.198 |
| s25_rho6_dark_n1 | -0.574 -0.448 -0.455 | +0.066 +0.381 +0.361 |
| s25_rho9_dark_n1 | -0.890 -0.845 -0.850 | +0.101 +0.549 +0.496 |
| s25_rho0_dark_n2_m3 | -0.050 +0.051 +0.049 | -0.050 +0.051 +0.049 |
| s25_rho3_dark_n2_m3 | -0.293 -0.154 -0.167 | +0.010 +0.208 +0.191 |
| s25_rho6_dark_n2_m3 | -0.574 -0.446 -0.462 | +0.066 +0.386 +0.345 |
| s25_rho9_dark_n2_m3 | -0.890 -0.845 -0.852 | +0.100 +0.555 +0.476 |

## Covariance-form TC (depth-varied scenes: angled and step boards; primary rho = 0; full variance)

| size | window | within A, B, C | neg A, B, C | met |
|---|---|---|---|---|
| 64 | 1 | 0.39 0.23 0.32 | 0.081 0.046 0.041 | False |
| 64 | 3 | 0.54 0.29 0.42 | 0.061 0.043 0.026 | False |
| 64 | 5 | 0.60 0.31 0.45 | 0.055 0.043 0.022 | False |
| 64 | 15 | 0.67 0.33 0.49 | 0.052 0.042 0.019 | False |
| 64 | 30 | 0.69 0.33 0.50 | 0.052 0.042 0.019 | False |
| 16 | 1 | 0.31 0.25 0.30 | 0.109 0.070 0.078 | False |
| 16 | 3 | 0.49 0.38 0.45 | 0.043 0.021 0.027 | False |
| 16 | 5 | 0.58 0.45 0.53 | 0.033 0.014 0.022 | False |
| 16 | 15 | 0.77 0.57 0.68 | 0.026 0.008 0.019 | True |
| 16 | 30 | 0.83 0.61 0.72 | 0.024 0.006 0.019 | True |
| 4 | 1 | 0.16 0.14 0.15 | 0.238 0.239 0.241 | False |
| 4 | 3 | 0.31 0.28 0.30 | 0.107 0.108 0.105 | False |
| 4 | 5 | 0.40 0.35 0.38 | 0.070 0.072 0.066 | False |
| 4 | 15 | 0.62 0.55 0.59 | 0.030 0.033 0.022 | True |
| 4 | 30 | 0.77 0.67 0.73 | 0.020 0.023 0.013 | True |
| 1 | 1 | nan nan nan | nan nan nan | None |
| 1 | 3 | 0.10 0.10 0.10 | 0.250 0.250 0.250 | False |
| 1 | 5 | 0.19 0.19 0.19 | 0.151 0.150 0.151 | False |
| 1 | 15 | 0.40 0.39 0.39 | 0.073 0.073 0.073 | False |
| 1 | 30 | 0.55 0.53 0.54 | 0.050 0.050 0.051 | False |

## Full pass / fail grid per rho (primary cells, pooled over all scenes)


**rho = 0.0**: agreement rate / TC (difference form, full variance): within share A, B, C; negative share A, B, C. Marks: a = agreement met, t = TC met, both = a and t.

| size | window | first: agree | first: TC within | first: TC neg | first: met | all: agree | all: met |
|---|---|---|---|---|---|---|---|
| 64 | 1 | 0.711 | 0.48 0.45 0.46 | 0.100 0.045 0.017 | - | 0.716 | - |
| 64 | 3 | 0.669 | 0.64 0.60 0.61 | 0.092 0.042 0.013 | - | 0.672 | - |
| 64 | 5 | 0.655 | 0.69 0.63 0.65 | 0.090 0.041 0.012 | - | 0.658 | - |
| 64 | 15 | 0.632 | 0.71 0.65 0.67 | 0.088 0.040 0.011 | - | 0.634 | - |
| 64 | 30 | 0.616 | 0.72 0.65 0.67 | 0.087 0.040 0.011 | - | 0.617 | - |
| 16 | 1 | 0.804 | 0.30 0.29 0.29 | 0.127 0.063 0.050 | - | 0.802 | - |
| 16 | 3 | 0.754 | 0.46 0.44 0.44 | 0.100 0.040 0.024 | - | 0.751 | - |
| 16 | 5 | 0.736 | 0.55 0.53 0.53 | 0.098 0.039 0.021 | - | 0.733 | - |
| 16 | 15 | 0.708 | 0.70 0.67 0.67 | 0.095 0.038 0.018 | - | 0.705 | - |
| 16 | 30 | 0.695 | 0.74 0.70 0.71 | 0.095 0.037 0.018 | - | 0.692 | - |
| 4 | 1 | 0.902 | 0.17 0.17 0.17 | 0.240 0.178 0.175 | a | 0.901 | a |
| 4 | 3 | 0.836 | 0.27 0.27 0.27 | 0.138 0.072 0.068 | - | 0.836 | - |
| 4 | 5 | 0.814 | 0.34 0.34 0.34 | 0.111 0.045 0.040 | - | 0.813 | - |
| 4 | 15 | 0.783 | 0.53 0.52 0.52 | 0.094 0.028 0.022 | - | 0.782 | - |
| 4 | 30 | 0.770 | 0.65 0.63 0.64 | 0.093 0.027 0.020 | - | 0.769 | - |
| 1 | 1 | 0.962 | 0.10 0.10 0.10 | 0.366 0.317 0.317 | a | 0.961 | a |
| 1 | 3 | 0.917 | 0.16 0.16 0.16 | 0.253 0.194 0.194 | a | 0.917 | a |
| 1 | 5 | 0.889 | 0.20 0.20 0.20 | 0.198 0.134 0.135 | - | 0.889 | - |
| 1 | 15 | 0.838 | 0.33 0.32 0.32 | 0.112 0.044 0.044 | - | 0.837 | - |
| 1 | 30 | 0.818 | 0.44 0.43 0.43 | 0.095 0.026 0.026 | - | 0.817 | - |

**rho = 0.3**: agreement rate / TC (difference form, full variance): within share A, B, C; negative share A, B, C. Marks: a = agreement met, t = TC met, both = a and t.

| size | window | first: agree | first: TC within | first: TC neg | first: met | all: agree | all: met |
|---|---|---|---|---|---|---|---|
| 64 | 1 | 0.713 | 0.38 0.36 0.37 | 0.117 0.052 0.022 | - | 0.717 | - |
| 64 | 3 | 0.670 | 0.43 0.41 0.43 | 0.109 0.051 0.019 | - | 0.674 | - |
| 64 | 5 | 0.656 | 0.45 0.42 0.44 | 0.108 0.050 0.018 | - | 0.659 | - |
| 64 | 15 | 0.630 | 0.46 0.43 0.46 | 0.106 0.049 0.018 | - | 0.632 | - |
| 64 | 30 | 0.614 | 0.46 0.43 0.46 | 0.107 0.048 0.018 | - | 0.616 | - |
| 16 | 1 | 0.806 | 0.28 0.28 0.28 | 0.143 0.065 0.052 | - | 0.803 | - |
| 16 | 3 | 0.756 | 0.37 0.37 0.37 | 0.113 0.042 0.028 | - | 0.753 | - |
| 16 | 5 | 0.738 | 0.41 0.40 0.41 | 0.110 0.041 0.025 | - | 0.734 | - |
| 16 | 15 | 0.709 | 0.46 0.45 0.46 | 0.107 0.040 0.022 | - | 0.706 | - |
| 16 | 30 | 0.696 | 0.47 0.46 0.47 | 0.106 0.040 0.021 | - | 0.692 | - |
| 4 | 1 | 0.904 | 0.17 0.17 0.17 | 0.254 0.176 0.172 | a | 0.904 | a |
| 4 | 3 | 0.837 | 0.27 0.27 0.27 | 0.152 0.073 0.068 | - | 0.837 | - |
| 4 | 5 | 0.814 | 0.32 0.32 0.32 | 0.124 0.047 0.042 | - | 0.814 | - |
| 4 | 15 | 0.784 | 0.40 0.40 0.41 | 0.104 0.030 0.025 | - | 0.783 | - |
| 4 | 30 | 0.771 | 0.44 0.44 0.45 | 0.102 0.028 0.022 | - | 0.770 | - |
| 1 | 1 | 0.965 | 0.10 0.10 0.10 | 0.375 0.313 0.312 | a | 0.964 | a |
| 1 | 3 | 0.920 | 0.17 0.17 0.17 | 0.266 0.191 0.191 | a | 0.920 | a |
| 1 | 5 | 0.891 | 0.21 0.21 0.21 | 0.212 0.133 0.133 | - | 0.891 | - |
| 1 | 15 | 0.838 | 0.31 0.31 0.31 | 0.124 0.045 0.046 | - | 0.838 | - |
| 1 | 30 | 0.819 | 0.37 0.38 0.38 | 0.105 0.027 0.028 | - | 0.819 | - |

**rho = 0.6**: agreement rate / TC (difference form, full variance): within share A, B, C; negative share A, B, C. Marks: a = agreement met, t = TC met, both = a and t.

| size | window | first: agree | first: TC within | first: TC neg | first: met | all: agree | all: met |
|---|---|---|---|---|---|---|---|
| 64 | 1 | 0.714 | 0.15 0.17 0.18 | 0.137 0.061 0.030 | - | 0.718 | - |
| 64 | 3 | 0.670 | 0.18 0.20 0.21 | 0.128 0.061 0.026 | - | 0.673 | - |
| 64 | 5 | 0.654 | 0.19 0.21 0.21 | 0.125 0.060 0.025 | - | 0.658 | - |
| 64 | 15 | 0.627 | 0.20 0.21 0.22 | 0.122 0.059 0.024 | - | 0.629 | - |
| 64 | 30 | 0.613 | 0.20 0.21 0.22 | 0.121 0.059 0.023 | - | 0.614 | - |
| 16 | 1 | 0.807 | 0.15 0.16 0.17 | 0.165 0.071 0.058 | - | 0.804 | - |
| 16 | 3 | 0.757 | 0.14 0.17 0.17 | 0.129 0.047 0.033 | - | 0.753 | - |
| 16 | 5 | 0.737 | 0.15 0.18 0.18 | 0.124 0.045 0.030 | - | 0.734 | - |
| 16 | 15 | 0.707 | 0.18 0.20 0.21 | 0.120 0.044 0.026 | - | 0.704 | - |
| 16 | 30 | 0.693 | 0.19 0.21 0.21 | 0.119 0.043 0.025 | - | 0.690 | - |
| 4 | 1 | 0.906 | 0.14 0.15 0.15 | 0.271 0.175 0.171 | a | 0.906 | a |
| 4 | 3 | 0.837 | 0.15 0.16 0.17 | 0.171 0.078 0.074 | - | 0.837 | - |
| 4 | 5 | 0.814 | 0.15 0.16 0.16 | 0.142 0.052 0.049 | - | 0.814 | - |
| 4 | 15 | 0.784 | 0.14 0.16 0.17 | 0.115 0.033 0.029 | - | 0.783 | - |
| 4 | 30 | 0.771 | 0.16 0.18 0.18 | 0.111 0.030 0.026 | - | 0.770 | - |
| 1 | 1 | 0.968 | 0.10 0.10 0.10 | 0.386 0.307 0.307 | a | 0.967 | a |
| 1 | 3 | 0.922 | 0.14 0.15 0.15 | 0.283 0.190 0.190 | a | 0.921 | a |
| 1 | 5 | 0.891 | 0.16 0.16 0.16 | 0.230 0.135 0.135 | - | 0.891 | - |
| 1 | 15 | 0.838 | 0.15 0.16 0.16 | 0.142 0.051 0.052 | - | 0.838 | - |
| 1 | 30 | 0.819 | 0.13 0.15 0.15 | 0.119 0.031 0.033 | - | 0.819 | - |

**rho = 0.9**: agreement rate / TC (difference form, full variance): within share A, B, C; negative share A, B, C. Marks: a = agreement met, t = TC met, both = a and t.

| size | window | first: agree | first: TC within | first: TC neg | first: met | all: agree | all: met |
|---|---|---|---|---|---|---|---|
| 64 | 1 | 0.714 | 0.13 0.17 0.17 | 0.177 0.078 0.045 | - | 0.718 | - |
| 64 | 3 | 0.668 | 0.17 0.20 0.20 | 0.157 0.073 0.037 | - | 0.672 | - |
| 64 | 5 | 0.651 | 0.18 0.21 0.20 | 0.153 0.072 0.034 | - | 0.654 | - |
| 64 | 15 | 0.624 | 0.19 0.21 0.20 | 0.148 0.070 0.033 | - | 0.626 | - |
| 64 | 30 | 0.610 | 0.19 0.21 0.20 | 0.147 0.069 0.032 | - | 0.611 | - |
| 16 | 1 | 0.807 | 0.07 0.11 0.11 | 0.205 0.086 0.073 | - | 0.804 | - |
| 16 | 3 | 0.757 | 0.11 0.14 0.14 | 0.165 0.063 0.050 | - | 0.753 | - |
| 16 | 5 | 0.737 | 0.13 0.16 0.16 | 0.153 0.057 0.044 | - | 0.733 | - |
| 16 | 15 | 0.704 | 0.17 0.19 0.19 | 0.135 0.049 0.035 | - | 0.700 | - |
| 16 | 30 | 0.690 | 0.18 0.20 0.19 | 0.131 0.048 0.032 | - | 0.686 | - |
| 4 | 1 | 0.907 | 0.05 0.07 0.07 | 0.295 0.179 0.174 | a | 0.907 | a |
| 4 | 3 | 0.836 | 0.07 0.10 0.10 | 0.204 0.092 0.087 | - | 0.836 | - |
| 4 | 5 | 0.814 | 0.08 0.11 0.11 | 0.177 0.068 0.064 | - | 0.813 | - |
| 4 | 15 | 0.783 | 0.12 0.14 0.15 | 0.144 0.046 0.043 | - | 0.782 | - |
| 4 | 30 | 0.770 | 0.15 0.17 0.17 | 0.131 0.039 0.037 | - | 0.769 | - |
| 1 | 1 | 0.969 | 0.05 0.06 0.06 | 0.403 0.299 0.298 | a | 0.969 | a |
| 1 | 3 | 0.923 | 0.05 0.06 0.06 | 0.306 0.193 0.193 | a | 0.923 | a |
| 1 | 5 | 0.891 | 0.05 0.07 0.07 | 0.257 0.144 0.144 | - | 0.891 | - |
| 1 | 15 | 0.837 | 0.07 0.09 0.09 | 0.175 0.066 0.067 | - | 0.837 | - |
| 1 | 30 | 0.819 | 0.09 0.11 0.11 | 0.151 0.046 0.048 | - | 0.818 | - |

## Full pass / fail grid per rho, flat boards only (primary cells)


**flat, rho = 0.0**: agreement rate / TC (difference form, full variance): within share A, B, C; negative share A, B, C. Marks: a = agreement met, t = TC met, both = a and t.

| size | window | first: agree | first: TC within | first: TC neg | first: met | all: agree | all: met |
|---|---|---|---|---|---|---|---|
| 64 | 1 | 0.997 | 0.69 0.69 0.69 | 0.000 0.000 0.000 | a,t | 0.997 | a,t |
| 64 | 3 | 0.996 | 0.92 0.92 0.92 | 0.000 0.000 0.000 | a,t | 0.996 | a,t |
| 64 | 5 | 0.994 | 0.97 0.97 0.97 | 0.000 0.000 0.000 | a,t | 0.994 | a,t |
| 64 | 15 | 0.984 | 1.00 1.00 1.00 | 0.000 0.000 0.000 | a,t | 0.984 | a,t |
| 64 | 30 | 0.970 | 1.00 1.00 1.00 | 0.000 0.000 0.000 | a,t | 0.970 | a,t |
| 16 | 1 | 0.997 | 0.39 0.39 0.39 | 0.025 0.026 0.025 | a | 0.997 | a |
| 16 | 3 | 0.997 | 0.62 0.62 0.62 | 0.000 0.000 0.000 | a,t | 0.997 | a,t |
| 16 | 5 | 0.996 | 0.74 0.74 0.74 | 0.000 0.000 0.000 | a,t | 0.996 | a,t |
| 16 | 15 | 0.994 | 0.95 0.94 0.94 | 0.000 0.000 0.000 | a,t | 0.994 | a,t |
| 16 | 30 | 0.988 | 0.99 0.99 0.99 | 0.000 0.000 0.000 | a,t | 0.988 | a,t |
| 4 | 1 | 0.997 | 0.20 0.20 0.20 | 0.178 0.178 0.178 | a | 0.997 | a |
| 4 | 3 | 0.997 | 0.34 0.34 0.34 | 0.050 0.050 0.050 | a | 0.997 | a |
| 4 | 5 | 0.997 | 0.43 0.43 0.43 | 0.018 0.018 0.018 | a | 0.997 | a |
| 4 | 15 | 0.996 | 0.67 0.67 0.67 | 0.000 0.000 0.000 | a,t | 0.996 | a,t |
| 4 | 30 | 0.995 | 0.82 0.82 0.82 | 0.000 0.000 0.000 | a,t | 0.995 | a,t |
| 1 | 1 | 0.997 | 0.11 0.11 0.11 | 0.333 0.333 0.333 | a | 0.997 | a |
| 1 | 3 | 0.997 | 0.19 0.19 0.19 | 0.198 0.199 0.198 | a | 0.997 | a |
| 1 | 5 | 0.997 | 0.24 0.24 0.24 | 0.130 0.130 0.130 | a | 0.997 | a |
| 1 | 15 | 0.997 | 0.40 0.40 0.40 | 0.023 0.023 0.023 | a | 0.997 | a |
| 1 | 30 | 0.996 | 0.54 0.53 0.53 | 0.004 0.003 0.003 | a,t | 0.996 | a,t |

**flat, rho = 0.3**: agreement rate / TC (difference form, full variance): within share A, B, C; negative share A, B, C. Marks: a = agreement met, t = TC met, both = a and t.

| size | window | first: agree | first: TC within | first: TC neg | first: met | all: agree | all: met |
|---|---|---|---|---|---|---|---|
| 64 | 1 | 0.999 | 0.52 0.53 0.54 | 0.000 0.000 0.000 | a,t | 0.999 | a,t |
| 64 | 3 | 0.998 | 0.61 0.62 0.62 | 0.000 0.000 0.000 | a,t | 0.998 | a,t |
| 64 | 5 | 0.995 | 0.63 0.64 0.64 | 0.000 0.000 0.000 | a,t | 0.995 | a,t |
| 64 | 15 | 0.982 | 0.64 0.65 0.66 | 0.000 0.000 0.000 | a,t | 0.982 | a,t |
| 64 | 30 | 0.967 | 0.64 0.66 0.66 | 0.000 0.000 0.000 | a,t | 0.967 | a,t |
| 16 | 1 | 0.999 | 0.37 0.37 0.37 | 0.031 0.025 0.025 | a | 0.999 | a |
| 16 | 3 | 0.999 | 0.50 0.50 0.51 | 0.001 0.001 0.001 | a | 0.999 | a |
| 16 | 5 | 0.999 | 0.54 0.55 0.55 | 0.000 0.000 0.000 | a,t | 0.999 | a,t |
| 16 | 15 | 0.995 | 0.62 0.63 0.63 | 0.000 0.000 0.000 | a,t | 0.995 | a,t |
| 16 | 30 | 0.988 | 0.64 0.65 0.65 | 0.000 0.000 0.000 | a,t | 0.988 | a,t |
| 4 | 1 | 0.999 | 0.21 0.21 0.21 | 0.186 0.175 0.174 | a | 0.999 | a |
| 4 | 3 | 0.999 | 0.33 0.34 0.34 | 0.057 0.050 0.049 | a | 0.999 | a |
| 4 | 5 | 0.999 | 0.40 0.40 0.40 | 0.022 0.018 0.018 | a | 0.999 | a |
| 4 | 15 | 0.998 | 0.52 0.52 0.52 | 0.001 0.001 0.001 | a,t | 0.998 | a,t |
| 4 | 30 | 0.996 | 0.57 0.58 0.58 | 0.000 0.000 0.000 | a,t | 0.996 | a,t |
| 1 | 1 | 0.999 | 0.11 0.11 0.11 | 0.338 0.331 0.331 | a | 0.999 | a |
| 1 | 3 | 0.999 | 0.20 0.20 0.20 | 0.207 0.196 0.196 | a | 0.999 | a |
| 1 | 5 | 0.999 | 0.25 0.25 0.25 | 0.139 0.128 0.128 | a | 0.999 | a |
| 1 | 15 | 0.999 | 0.38 0.38 0.38 | 0.029 0.024 0.023 | a | 0.999 | a |
| 1 | 30 | 0.998 | 0.46 0.46 0.46 | 0.005 0.004 0.004 | a | 0.998 | a |

**flat, rho = 0.6**: agreement rate / TC (difference form, full variance): within share A, B, C; negative share A, B, C. Marks: a = agreement met, t = TC met, both = a and t.

| size | window | first: agree | first: TC within | first: TC neg | first: met | all: agree | all: met |
|---|---|---|---|---|---|---|---|
| 64 | 1 | 1.000 | 0.19 0.23 0.23 | 0.002 0.001 0.001 | a | 1.000 | a |
| 64 | 3 | 0.997 | 0.25 0.28 0.28 | 0.000 0.000 0.000 | a | 0.997 | a |
| 64 | 5 | 0.993 | 0.27 0.29 0.29 | 0.000 0.000 0.000 | a | 0.993 | a |
| 64 | 15 | 0.977 | 0.28 0.29 0.29 | 0.000 0.000 0.000 | a | 0.977 | a |
| 64 | 30 | 0.964 | 0.28 0.29 0.29 | 0.000 0.000 0.000 | a | 0.964 | a |
| 16 | 1 | 1.000 | 0.19 0.21 0.21 | 0.042 0.028 0.028 | a | 1.000 | a |
| 16 | 3 | 1.000 | 0.19 0.22 0.22 | 0.004 0.002 0.002 | a | 1.000 | a |
| 16 | 5 | 0.999 | 0.20 0.24 0.24 | 0.001 0.000 0.000 | a | 0.999 | a |
| 16 | 15 | 0.993 | 0.26 0.28 0.28 | 0.000 0.000 0.000 | a | 0.993 | a |
| 16 | 30 | 0.985 | 0.28 0.29 0.29 | 0.000 0.000 0.000 | a | 0.985 | a |
| 4 | 1 | 0.999 | 0.17 0.18 0.18 | 0.197 0.173 0.172 | a | 0.999 | a |
| 4 | 3 | 0.999 | 0.19 0.20 0.20 | 0.069 0.054 0.053 | a | 0.999 | a |
| 4 | 5 | 0.999 | 0.18 0.20 0.20 | 0.032 0.022 0.022 | a | 0.999 | a |
| 4 | 15 | 0.998 | 0.19 0.22 0.22 | 0.003 0.002 0.002 | a | 0.998 | a |
| 4 | 30 | 0.996 | 0.22 0.25 0.25 | 0.000 0.000 0.000 | a | 0.996 | a |
| 1 | 1 | 0.999 | 0.11 0.11 0.11 | 0.345 0.328 0.327 | a | 0.999 | a |
| 1 | 3 | 0.999 | 0.17 0.17 0.17 | 0.217 0.195 0.195 | a | 0.999 | a |
| 1 | 5 | 0.999 | 0.19 0.19 0.19 | 0.151 0.130 0.130 | a | 0.999 | a |
| 1 | 15 | 0.999 | 0.19 0.20 0.20 | 0.040 0.029 0.028 | a | 0.999 | a |
| 1 | 30 | 0.998 | 0.17 0.19 0.19 | 0.011 0.006 0.006 | a | 0.998 | a |

**flat, rho = 0.9**: agreement rate / TC (difference form, full variance): within share A, B, C; negative share A, B, C. Marks: a = agreement met, t = TC met, both = a and t.

| size | window | first: agree | first: TC within | first: TC neg | first: met | all: agree | all: met |
|---|---|---|---|---|---|---|---|
| 64 | 1 | 1.000 | 0.17 0.22 0.22 | 0.021 0.010 0.010 | a | 1.000 | a |
| 64 | 3 | 0.995 | 0.24 0.27 0.27 | 0.003 0.002 0.002 | a | 0.995 | a |
| 64 | 5 | 0.988 | 0.26 0.28 0.28 | 0.001 0.000 0.000 | a | 0.988 | a |
| 64 | 15 | 0.971 | 0.28 0.28 0.28 | 0.000 0.000 0.000 | a | 0.971 | a |
| 64 | 30 | 0.960 | 0.28 0.28 0.28 | 0.000 0.000 0.000 | a | 0.960 | a |
| 16 | 1 | 1.000 | 0.09 0.14 0.14 | 0.071 0.040 0.039 | a | 1.000 | a |
| 16 | 3 | 1.000 | 0.15 0.19 0.20 | 0.028 0.014 0.013 | a | 1.000 | a |
| 16 | 5 | 0.999 | 0.18 0.22 0.22 | 0.017 0.008 0.008 | a | 0.999 | a |
| 16 | 15 | 0.990 | 0.25 0.27 0.27 | 0.002 0.001 0.001 | a | 0.990 | a |
| 16 | 30 | 0.980 | 0.27 0.28 0.28 | 0.000 0.000 0.000 | a | 0.980 | a |
| 4 | 1 | 1.000 | 0.06 0.08 0.08 | 0.216 0.175 0.174 | a | 1.000 | a |
| 4 | 3 | 0.999 | 0.09 0.12 0.12 | 0.097 0.067 0.065 | a | 0.999 | a |
| 4 | 5 | 0.999 | 0.11 0.14 0.14 | 0.063 0.037 0.036 | a | 0.999 | a |
| 4 | 15 | 0.998 | 0.17 0.19 0.19 | 0.024 0.012 0.012 | a | 0.998 | a |
| 4 | 30 | 0.994 | 0.21 0.23 0.23 | 0.010 0.005 0.005 | a | 0.994 | a |
| 1 | 1 | 0.999 | 0.05 0.06 0.06 | 0.354 0.323 0.322 | a | 0.999 | a |
| 1 | 3 | 0.999 | 0.06 0.07 0.07 | 0.235 0.200 0.198 | a | 0.999 | a |
| 1 | 5 | 0.999 | 0.06 0.08 0.08 | 0.173 0.139 0.139 | a | 0.999 | a |
| 1 | 15 | 0.999 | 0.09 0.12 0.12 | 0.070 0.044 0.042 | a | 0.999 | a |
| 1 | 30 | 0.998 | 0.13 0.14 0.14 | 0.039 0.020 0.019 | a | 0.998 | a |
