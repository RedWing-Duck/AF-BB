# Two eyes: EXPLORATORY findings

**Exploratory side curiosity.** It is not part of AF-BB or Focus 1. There is no criteria file and no pass/fail; everything
here is descriptive. Study A / A2 code is imported read-only, and nothing in `agreed_scene/` was changed.

- Code: `two_eyes.py` (simulation and measures) and `analyse.py` (tables).
- Raw sums: `results/*.npz`. Every number below: `results/summary.json` and `results/tables.md`.
- Seed base 20265000 (fresh); bootstrap seed 20265099.

## Setup

- **Eyes.** Two eyes, each a row of three VL53L5CX sensors: Study A's sensor model, 2.5 cm spacing, N = 2 targets per
  zone, dark lighting.
  - Eye centres are 3, 6 or 10 cm apart horizontally (left eye at +b/2, right at -b/2), facing forward.
  - The eyes are mounted parallel. Each sensor has its own U(-1, 1) deg yaw and pitch misalignment, as in Study A.
  - Each eye is calibrated separately with Study A's 300-frame flat-wall procedure.
- **Scenes.** Study A's 15 scenes: flat boards, vertical-axis angled boards, step targets and the static desk. 60 frames
  per scene, 100 trials per cell.
- **Shared error.** rho = 0, or rho = 0.6 shared within each eye only ('eye') or across all six sensors ('all').
  - The shared component is common to the same device zone, slot and frame.
  - Seeds are paired across cells: every cell sees the same misalignments and own-noise draws.
- **Per-eye pipeline.**
  - Study A2's sloped reprojection with the data-derived edge flag.
  - Each frame's triple is fused into one 8 x 8 map: the median of the valid values, needing at least 2 of 3.
  - The fused sigma is sqrt(c x mean sigma^2), with c = 0.449 for 3 values (the variance of the median of three) and 0.5
    for 2.
- **Common frame.** The right eye's fused map is reprojected into the left eye's A grid. It uses each eye's calibrated A
  orientation, the nominal eye offset, and the sloped reprojection with the left eye's normals.
- **Edge detection (1).** A zone is flagged if the two maps disagree by more than k x sqrt(sigma_L^2 + sigma_R^2) in more
  than half of the frames where both are valid (at least 10 such frames); k = 3 or 5.
  - '_occ' also flags zones the right eye covers in fewer than half of the left eye's valid frames.
  - Truth is Study A's edge_mask for the left eye, plus the right eye's mapped into the left grid.
  - The universe is zones the left eye's fused map covers in more than half the frames.
- **Shared error (2).** Each eye's fused error against its own ground truth (its A's noise-free first target), paired by
  device zone, so both eyes look in the same direction. Covariance is within-zone: each zone's mean error is removed.
- **Edge localisation (3).** For each sensor, frame and image row where the edge falls between a near and a far zone,
  the edge's column position is estimated from the straddling zone's near-area fraction, then converted to a lateral
  world position.
  - Two targets: the fraction comes from the near target's signal x range^2 relative to a clean near zone.
  - One blended target: the fraction comes from the reading's position between the near and far levels, corrected for
    the 1/r^2 signal weighting.
  - Truth positions: the step's edge at y = 0; the desk box's vertical edges at y = -0.05 and -0.15 m.
  - Truth is used only to choose the rows and zones; the estimate uses the readings and the calibrated poses.

## Plain summary

1. **Edge detection: two eyes beat one on precision, not on recall.** At 6 cm, rho 0, k = 3:
   - Two-eye disagreement: precision 0.75, recall 0.34 over all scenes.
   - Study A2's single-eye data flag: 0.59 / 0.30.
   - The union of the two-eye flag (with occlusion) and the single-eye flag: recall 0.57, precision 0.20.
   - Disagreement alone never flags a flat board.
   - Adding occlusion raises recall but costs precision. Much of that is the eyes' fields of view not overlapping at the
     image border, which the rule counts as occlusion: flat boards show false flags only in the '_occ' variants.
   - The far boundaries of the angled boards, where nothing returns, are invisible to the disagreement rule (recall 0).
   - k = 5 trades recall for precision. Wider baselines raise desk recall (single or two-eye: 0.75 at 3 cm, 0.83 at
     6 cm, 0.90 at 10 cm).
2. **Shared error: the eyes share exactly what the noise model shares.**
   - With rho shared only within each eye, the correlation between the eyes' fused errors is about 0 (|corr| <= 0.005).
   - With rho = 0.6 shared across all six sensors it is 0.758 on the flat boards, 0.70-0.74 on the angled boards and
     step targets, and 0.27-0.36 on the desk. The other eye carries 65-84% of each eye's error variance (cov / var)
     (flat, angled, step).
   - The flat-board value matches the model. The shared part (0.6 sigma^2) survives the median, and the own part shrinks
     to 0.4 x 0.449 sigma^2, giving 0.6 / 0.78 = 0.77.
   - On the desk, geometric errors that differ between the eyes dilute the correlation.
   - **So a second eye removes none of an error that is truly common to all sensors.** Averaging the eyes would remove
     only the unshared part.
3. **Sharpness: localisation is bias-limited.**
   - Errors are a few mm on the step targets and about 5-23 mm on the desk box's left edge.
   - Pooling both eyes' samples shrinks the trial-to-trial SD (e.g. step at 50 cm, 6 cm baseline: SD 2.4 mm for the
     left eye, 1.8 mm for both). The bias does not shrink: both eyes give about the average of the two eyes' biases, so
     they are not better than the better eye.
   - The box's right edge was localised only by the right eye's sensors. The left eye had no qualifying row: its view
     never put the edge between a box zone and a far zone.
   - The biases come from the estimator's approximations, not from noise: the 1/r^2 weighting inversion, near depth taken
     from the neighbouring zone, and the box's side faces.
4. **Runtime and overlap.**
   - About 0.5 s per trial for both eyes and 15 scenes, in one process; about 52 s per 100-trial cell; peak memory about
     530 MB.
   - Zone-frames valid in both eyes, as a share of the left eye's: 0.94 at 3 cm, 0.87 at 6 cm, 0.78 at 10 cm.
   - The desk loses the most: 0.88 / 0.79 / 0.66.

## Limitations

- **Simulation.** It uses Study A's assumptions: datasheet noise model, N = 2, an unverified 0.6 m merge distance, the
  detection curve, independent frames, no crosstalk between sensors, healthy conditions, dark lighting.
- **Static scenes only.** The slope normals and edge flags use 60-frame averages, which a moving platform cannot use.
- **Mounting.** The eyes are assumed exactly parallel with a known offset. Real mounting error between eyes would add a
  geometric disagreement that is not modelled here.
- **Fixed choices, not tuned.** The occlusion rule, k, the half-of-frames rule, the median-of-three fusion and the
  localisation estimator are fixed choices. Other choices could change the numbers.
- **Truth edges** come from simulation truth; the localisation uses truth to choose rows.

---

# Tables (exploratory)

All numbers EXPLORATORY.

## 1. Edge detection: precision / recall against Study A's truth edge flag (zones valid in the left eye)

Truth: Study A's edge_mask of the left eye, plus the right eye's mapped into the left eye's grid. two_eye_kK: the eyes' fused maps disagree by more than K x combined sigma in more than half the frames both are valid (>= 10 frames); _occ: or the right eye is valid in fewer than half of the left eye's valid frames there (occlusion). single_eye: Study A2's data-derived flag on the left eye.

| cell | flag | flat P / R | angled P / R | step P / R | desk P / R | all P / R |
|---|---|---|---|---|---|---|
| b3_rho0 | two_eye_k3 | - | nan / 0.00 | 0.77 / 0.19 | 0.80 / 0.36 | 0.79 / 0.23 |
| b3_rho0 | two_eye_k3_occ | 0.00 / nan | 0.01 / 0.01 | 0.43 / 0.19 | 0.67 / 0.54 | 0.25 / 0.29 |
| b3_rho0 | two_eye_k5 | - | nan / 0.00 | 0.92 / 0.08 | 0.91 / 0.30 | 0.91 / 0.15 |
| b3_rho0 | two_eye_k5_occ | 0.00 / nan | 0.01 / 0.01 | 0.28 / 0.08 | 0.70 / 0.48 | 0.20 / 0.21 |
| b3_rho0 | single_eye | - | nan / 0.00 | 0.85 / 0.35 | 0.64 / 0.48 | 0.74 / 0.35 |
| b3_rho0 | single_or_two_k3_occ | 0.00 / nan | 0.01 / 0.01 | 0.64 / 0.53 | 0.60 / 0.75 | 0.36 / 0.54 |
| b3_rho0.6_eye | two_eye_k3 | - | nan / 0.00 | 0.77 / 0.19 | 0.80 / 0.37 | 0.79 / 0.23 |
| b3_rho0.6_eye | two_eye_k3_occ | 0.00 / nan | 0.01 / 0.01 | 0.43 / 0.19 | 0.67 / 0.55 | 0.25 / 0.29 |
| b3_rho0.6_eye | two_eye_k5 | - | nan / 0.00 | 0.96 / 0.08 | 0.91 / 0.30 | 0.92 / 0.15 |
| b3_rho0.6_eye | two_eye_k5_occ | 0.00 / nan | 0.01 / 0.01 | 0.27 / 0.08 | 0.70 / 0.49 | 0.20 / 0.21 |
| b3_rho0.6_eye | single_eye | - | nan / 0.00 | 0.86 / 0.35 | 0.64 / 0.48 | 0.74 / 0.35 |
| b3_rho0.6_eye | single_or_two_k3_occ | 0.00 / nan | 0.01 / 0.01 | 0.64 / 0.54 | 0.61 / 0.75 | 0.36 / 0.54 |
| b3_rho0.6_all | two_eye_k3 | - | nan / 0.00 | 0.78 / 0.19 | 0.80 / 0.37 | 0.79 / 0.23 |
| b3_rho0.6_all | two_eye_k3_occ | 0.00 / nan | 0.01 / 0.01 | 0.44 / 0.19 | 0.67 / 0.54 | 0.25 / 0.29 |
| b3_rho0.6_all | two_eye_k5 | - | nan / 0.00 | 0.94 / 0.08 | 0.92 / 0.31 | 0.92 / 0.15 |
| b3_rho0.6_all | two_eye_k5_occ | 0.00 / nan | 0.01 / 0.01 | 0.27 / 0.08 | 0.70 / 0.48 | 0.20 / 0.21 |
| b3_rho0.6_all | single_eye | - | nan / 0.00 | 0.86 / 0.35 | 0.64 / 0.48 | 0.74 / 0.35 |
| b3_rho0.6_all | single_or_two_k3_occ | 0.00 / nan | 0.01 / 0.01 | 0.64 / 0.54 | 0.61 / 0.75 | 0.36 / 0.54 |
| b6_rho0 | two_eye_k3 | - | nan / 0.00 | 0.79 / 0.41 | 0.70 / 0.39 | 0.75 / 0.34 |
| b6_rho0 | two_eye_k3_occ | 0.00 / nan | 0.07 / 0.17 | 0.40 / 0.41 | 0.42 / 0.56 | 0.16 / 0.42 |
| b6_rho0 | two_eye_k5 | - | nan / 0.00 | 0.89 / 0.20 | 0.76 / 0.31 | 0.82 / 0.20 |
| b6_rho0 | two_eye_k5_occ | 0.00 / nan | 0.07 / 0.17 | 0.27 / 0.20 | 0.40 / 0.48 | 0.12 / 0.29 |
| b6_rho0 | single_eye | - | nan / 0.00 | 0.50 / 0.17 | 0.63 / 0.65 | 0.59 / 0.30 |
| b6_rho0 | single_or_two_k3_occ | 0.00 / nan | 0.07 / 0.17 | 0.41 / 0.53 | 0.44 / 0.83 | 0.20 / 0.57 |
| b6_rho0.6_eye | two_eye_k3 | - | nan / 0.00 | 0.79 / 0.41 | 0.71 / 0.40 | 0.76 / 0.34 |
| b6_rho0.6_eye | two_eye_k3_occ | 0.00 / nan | 0.06 / 0.17 | 0.40 / 0.41 | 0.42 / 0.56 | 0.16 / 0.42 |
| b6_rho0.6_eye | two_eye_k5 | - | nan / 0.00 | 0.89 / 0.19 | 0.76 / 0.31 | 0.82 / 0.20 |
| b6_rho0.6_eye | two_eye_k5_occ | 0.00 / nan | 0.06 / 0.17 | 0.27 / 0.19 | 0.40 / 0.48 | 0.12 / 0.28 |
| b6_rho0.6_eye | single_eye | - | nan / 0.00 | 0.50 / 0.16 | 0.64 / 0.65 | 0.59 / 0.29 |
| b6_rho0.6_eye | single_or_two_k3_occ | 0.00 / nan | 0.06 / 0.17 | 0.41 / 0.52 | 0.44 / 0.83 | 0.20 / 0.57 |
| b6_rho0.6_all | two_eye_k3 | - | nan / 0.00 | 0.79 / 0.40 | 0.70 / 0.39 | 0.75 / 0.34 |
| b6_rho0.6_all | two_eye_k3_occ | 0.00 / nan | 0.07 / 0.17 | 0.40 / 0.41 | 0.42 / 0.56 | 0.16 / 0.42 |
| b6_rho0.6_all | two_eye_k5 | - | nan / 0.00 | 0.88 / 0.19 | 0.77 / 0.32 | 0.82 / 0.20 |
| b6_rho0.6_all | two_eye_k5_occ | 0.00 / nan | 0.07 / 0.17 | 0.27 / 0.19 | 0.41 / 0.49 | 0.12 / 0.29 |
| b6_rho0.6_all | single_eye | - | nan / 0.00 | 0.50 / 0.16 | 0.63 / 0.64 | 0.58 / 0.29 |
| b6_rho0.6_all | single_or_two_k3_occ | 0.00 / nan | 0.07 / 0.17 | 0.41 / 0.53 | 0.44 / 0.83 | 0.20 / 0.57 |
| b10_rho0 | two_eye_k3 | - | nan / 0.00 | 0.93 / 0.33 | 0.75 / 0.47 | 0.82 / 0.34 |
| b10_rho0 | two_eye_k3_occ | 0.00 / nan | 0.17 / 0.67 | 0.23 / 0.33 | 0.41 / 0.74 | 0.13 / 0.54 |
| b10_rho0 | two_eye_k5 | - | nan / 0.00 | 0.89 / 0.16 | 0.78 / 0.41 | 0.81 / 0.23 |
| b10_rho0 | two_eye_k5_occ | 0.00 / nan | 0.17 / 0.67 | 0.12 / 0.16 | 0.40 / 0.69 | 0.11 / 0.43 |
| b10_rho0 | single_eye | - | 1.00 / 0.00 | 0.14 / 0.05 | 0.68 / 0.55 | 0.48 / 0.24 |
| b10_rho0 | single_or_two_k3_occ | 0.00 / nan | 0.17 / 0.67 | 0.20 / 0.36 | 0.43 / 0.90 | 0.14 / 0.61 |
| b10_rho0.6_eye | two_eye_k3 | - | nan / 0.00 | 0.92 / 0.33 | 0.75 / 0.47 | 0.82 / 0.34 |
| b10_rho0.6_eye | two_eye_k3_occ | 0.00 / nan | 0.17 / 0.66 | 0.23 / 0.33 | 0.41 / 0.74 | 0.13 / 0.54 |
| b10_rho0.6_eye | two_eye_k5 | - | nan / 0.00 | 0.88 / 0.16 | 0.78 / 0.42 | 0.81 / 0.23 |
| b10_rho0.6_eye | two_eye_k5_occ | 0.00 / nan | 0.17 / 0.66 | 0.12 / 0.16 | 0.41 / 0.69 | 0.11 / 0.43 |
| b10_rho0.6_eye | single_eye | - | 1.00 / 0.00 | 0.13 / 0.05 | 0.69 / 0.56 | 0.49 / 0.24 |
| b10_rho0.6_eye | single_or_two_k3_occ | 0.00 / nan | 0.17 / 0.66 | 0.20 / 0.36 | 0.43 / 0.90 | 0.14 / 0.61 |
| b10_rho0.6_all | two_eye_k3 | - | nan / 0.00 | 0.92 / 0.33 | 0.76 / 0.47 | 0.82 / 0.34 |
| b10_rho0.6_all | two_eye_k3_occ | 0.00 / nan | 0.17 / 0.67 | 0.23 / 0.33 | 0.42 / 0.74 | 0.13 / 0.54 |
| b10_rho0.6_all | two_eye_k5 | - | nan / 0.00 | 0.88 / 0.15 | 0.79 / 0.42 | 0.81 / 0.23 |
| b10_rho0.6_all | two_eye_k5_occ | 0.00 / nan | 0.17 / 0.67 | 0.12 / 0.15 | 0.41 / 0.69 | 0.11 / 0.43 |
| b10_rho0.6_all | single_eye | - | 1.00 / 0.00 | 0.13 / 0.05 | 0.69 / 0.55 | 0.48 / 0.24 |
| b10_rho0.6_all | single_or_two_k3_occ | 0.00 / nan | 0.17 / 0.67 | 0.20 / 0.37 | 0.43 / 0.90 | 0.14 / 0.62 |

Counts (TP, FP, FN, TN) are in results/summary.json. 'nan' precision: no zone flagged.


## 2. Shared error between the eyes' fused maps (error against ground truth, paired by device zone)

Within-zone (temporal) covariance, i.e. each zone's mean error removed; 'raw' keeps it. corr with a 95% trial bootstrap interval; share = cov / var of each eye (the fraction of that eye's error variance the other eye carries too, as a regression slope).

| cell | group | n | var L (mm^2) | var R (mm^2) | cov (mm^2) | corr | 95% CI | share of L | share of R | raw corr |
|---|---|---|---|---|---|---|---|---|---|---|
| b3_rho0 | flat | 3043545 | 192 | 192 | 0 | 0.001 | [-0.001, 0.003] | 0.001 | 0.001 | 0.001 |
| b3_rho0 | angled | 759693 | 135 | 125 | 0 | 0.000 | [-0.004, 0.004] | 0.000 | 0.000 | 0.004 |
| b3_rho0 | step | 767383 | 176 | 171 | -0 | -0.002 | [-0.004, 0.001] | -0.002 | -0.002 | -0.018 |
| b3_rho0 | desk | 380023 | 353 | 483 | 1 | 0.002 | [-0.003, 0.009] | 0.003 | 0.002 | -0.058 |
| b3_rho0 | all | 4950644 | 193 | 201 | 0 | 0.001 | [-0.001, 0.003] | 0.001 | 0.001 | -0.048 |
| b3_rho0.6_eye | flat | 3043187 | 326 | 326 | 0 | 0.000 | [-0.001, 0.002] | 0.000 | 0.000 | 0.000 |
| b3_rho0.6_eye | angled | 759783 | 224 | 207 | 0 | 0.001 | [-0.002, 0.004] | 0.001 | 0.001 | 0.002 |
| b3_rho0.6_eye | step | 767313 | 270 | 271 | 0 | 0.001 | [-0.001, 0.004] | 0.001 | 0.001 | -0.019 |
| b3_rho0.6_eye | desk | 379932 | 412 | 686 | -1 | -0.002 | [-0.005, 0.001] | -0.003 | -0.002 | -0.003 |
| b3_rho0.6_eye | all | 4950215 | 308 | 327 | 0 | 0.000 | [-0.001, 0.001] | 0.000 | 0.000 | -0.003 |
| b3_rho0.6_all | flat | 3043159 | 327 | 326 | 247 | 0.758 | [0.757, 0.759] | 0.758 | 0.758 | 0.758 |
| b3_rho0.6_all | angled | 759719 | 224 | 208 | 160 | 0.741 | [0.738, 0.744] | 0.714 | 0.769 | 0.732 |
| b3_rho0.6_all | step | 767313 | 269 | 269 | 191 | 0.711 | [0.706, 0.716] | 0.712 | 0.710 | 0.459 |
| b3_rho0.6_all | desk | 379909 | 428 | 565 | 133 | 0.270 | [0.238, 0.315] | 0.311 | 0.235 | -0.047 |
| b3_rho0.6_all | all | 4950100 | 310 | 318 | 217 | 0.690 | [0.678, 0.702] | 0.699 | 0.682 | 0.138 |
| b6_rho0 | flat | 3043545 | 192 | 192 | 0 | 0.001 | [-0.000, 0.003] | 0.001 | 0.001 | 0.001 |
| b6_rho0 | angled | 757627 | 138 | 119 | 0 | 0.000 | [-0.003, 0.003] | 0.000 | 0.000 | -0.001 |
| b6_rho0 | step | 767378 | 173 | 180 | -0 | -0.001 | [-0.003, 0.001] | -0.001 | -0.001 | -0.021 |
| b6_rho0 | desk | 380442 | 217 | 386 | 0 | 0.001 | [-0.002, 0.003] | 0.001 | 0.000 | 0.006 |
| b6_rho0 | all | 4948992 | 183 | 194 | 0 | 0.001 | [-0.001, 0.002] | 0.001 | 0.001 | 0.002 |
| b6_rho0.6_eye | flat | 3043187 | 326 | 326 | 0 | 0.000 | [-0.001, 0.002] | 0.000 | 0.000 | 0.000 |
| b6_rho0.6_eye | angled | 757745 | 230 | 197 | 0 | 0.001 | [-0.002, 0.004] | 0.001 | 0.001 | 0.000 |
| b6_rho0.6_eye | step | 767313 | 267 | 280 | 0 | 0.001 | [-0.002, 0.004] | 0.001 | 0.001 | -0.018 |
| b6_rho0.6_eye | desk | 380338 | 279 | 448 | 0 | 0.001 | [-0.004, 0.004] | 0.001 | 0.000 | 0.006 |
| b6_rho0.6_eye | all | 4948583 | 299 | 309 | 0 | 0.001 | [-0.001, 0.002] | 0.001 | 0.001 | 0.001 |
| b6_rho0.6_all | flat | 3043159 | 327 | 326 | 247 | 0.758 | [0.756, 0.759] | 0.758 | 0.758 | 0.758 |
| b6_rho0.6_all | angled | 757816 | 229 | 197 | 158 | 0.741 | [0.738, 0.744] | 0.688 | 0.799 | 0.729 |
| b6_rho0.6_all | step | 767311 | 266 | 278 | 190 | 0.700 | [0.692, 0.708] | 0.716 | 0.685 | 0.476 |
| b6_rho0.6_all | desk | 380328 | 288 | 451 | 129 | 0.359 | [0.320, 0.407] | 0.449 | 0.287 | 0.040 |
| b6_rho0.6_all | all | 4948614 | 299 | 309 | 216 | 0.710 | [0.701, 0.718] | 0.721 | 0.699 | 0.353 |
| b10_rho0 | flat | 3043545 | 192 | 192 | 0 | 0.001 | [-0.000, 0.003] | 0.001 | 0.001 | 0.001 |
| b10_rho0 | angled | 749532 | 140 | 110 | 0 | 0.000 | [-0.003, 0.003] | 0.000 | 0.000 | -0.000 |
| b10_rho0 | step | 767215 | 167 | 191 | -0 | -0.002 | [-0.004, 0.001] | -0.002 | -0.001 | 0.005 |
| b10_rho0 | desk | 382516 | 336 | 389 | 0 | 0.001 | [-0.001, 0.004] | 0.001 | 0.001 | 0.002 |
| b10_rho0 | all | 4942808 | 191 | 195 | 0 | 0.001 | [-0.001, 0.002] | 0.001 | 0.001 | 0.002 |
| b10_rho0.6_eye | flat | 3043187 | 326 | 326 | 0 | 0.000 | [-0.001, 0.002] | 0.000 | 0.000 | 0.000 |
| b10_rho0.6_eye | angled | 749339 | 233 | 181 | 0 | 0.001 | [-0.002, 0.004] | 0.001 | 0.001 | 0.001 |
| b10_rho0.6_eye | step | 767157 | 261 | 288 | 0 | 0.001 | [-0.002, 0.004] | 0.001 | 0.001 | 0.005 |
| b10_rho0.6_eye | desk | 382506 | 462 | 468 | -2 | -0.005 | [-0.009, -0.001] | -0.005 | -0.005 | -0.000 |
| b10_rho0.6_eye | all | 4942189 | 313 | 309 | -0 | -0.000 | [-0.001, 0.001] | -0.000 | -0.000 | 0.000 |
| b10_rho0.6_all | flat | 3043159 | 327 | 326 | 247 | 0.758 | [0.757, 0.759] | 0.758 | 0.758 | 0.758 |
| b10_rho0.6_all | angled | 749326 | 233 | 182 | 152 | 0.739 | [0.736, 0.743] | 0.653 | 0.837 | 0.731 |
| b10_rho0.6_all | step | 767135 | 260 | 286 | 189 | 0.694 | [0.684, 0.703] | 0.729 | 0.662 | 0.311 |
| b10_rho0.6_all | desk | 382491 | 386 | 480 | 114 | 0.265 | [0.225, 0.318] | 0.295 | 0.237 | 0.011 |
| b10_rho0.6_all | all | 4942111 | 307 | 310 | 214 | 0.693 | [0.681, 0.705] | 0.697 | 0.689 | 0.183 |

## 3. Edge localisation (step targets, desk box): error of the edge's lateral position, mm

Per trial, each estimator averages all its per-frame, per-row samples; error = estimate - true position. Over the 100 trials: mean (bias), SD, RMS and median |error|. one sensor = the left eye's middle sensor; left eye / right eye = that eye's three sensors' samples pooled; both eyes = all six sensors' samples pooled.

| cell | edge | estimator | trials with samples | mean | SD | RMS | median abs | samples per trial |
|---|---|---|---|---|---|---|---|---|
| b3_rho0 | step_50 | one sensor (left A) | 100 | -0.2 | 2.0 | 2.0 | 1.6 | 480 |
| b3_rho0 | step_50 | left eye | 100 | -6.3 | 3.2 | 7.1 | 6.4 | 1440 |
| b3_rho0 | step_50 | right eye | 100 | -6.2 | 2.4 | 6.6 | 6.3 | 1440 |
| b3_rho0 | step_50 | both eyes | 100 | -6.2 | 2.0 | 6.6 | 6.2 | 2880 |
| b3_rho0 | step_100 | one sensor (left A) | 100 | -1.0 | 4.1 | 4.2 | 3.3 | 480 |
| b3_rho0 | step_100 | left eye | 100 | -3.0 | 2.9 | 4.2 | 3.0 | 1440 |
| b3_rho0 | step_100 | right eye | 100 | -7.6 | 3.5 | 8.4 | 6.9 | 1440 |
| b3_rho0 | step_100 | both eyes | 100 | -5.3 | 2.3 | 5.8 | 5.3 | 2880 |
| b3_rho0 | box_left | one sensor (left A) | 100 | +22.8 | 4.0 | 23.2 | 22.2 | 120 |
| b3_rho0 | box_left | left eye | 100 | +10.9 | 1.9 | 11.1 | 10.9 | 360 |
| b3_rho0 | box_left | right eye | 100 | +10.8 | 4.0 | 11.5 | 9.5 | 360 |
| b3_rho0 | box_left | both eyes | 100 | +10.9 | 2.1 | 11.1 | 10.6 | 720 |
| b3_rho0 | box_right | one sensor (left A) | 0 | - | - | - | - | - |
| b3_rho0 | box_right | left eye | 0 | - | - | - | - | - |
| b3_rho0 | box_right | right eye | 100 | -13.6 | 4.0 | 14.2 | 13.6 | 120 |
| b3_rho0 | box_right | both eyes | 100 | -13.6 | 4.0 | 14.2 | 13.6 | 120 |
| b3_rho0.6_eye | step_50 | one sensor (left A) | 100 | -0.3 | 2.0 | 2.0 | 1.6 | 480 |
| b3_rho0.6_eye | step_50 | left eye | 100 | -6.3 | 3.2 | 7.1 | 6.3 | 1440 |
| b3_rho0.6_eye | step_50 | right eye | 100 | -6.2 | 2.4 | 6.7 | 6.5 | 1440 |
| b3_rho0.6_eye | step_50 | both eyes | 100 | -6.3 | 2.0 | 6.6 | 6.2 | 2880 |
| b3_rho0.6_eye | step_100 | one sensor (left A) | 100 | -1.1 | 4.1 | 4.2 | 3.5 | 480 |
| b3_rho0.6_eye | step_100 | left eye | 100 | -3.0 | 3.0 | 4.2 | 3.2 | 1440 |
| b3_rho0.6_eye | step_100 | right eye | 100 | -7.7 | 3.4 | 8.4 | 7.0 | 1440 |
| b3_rho0.6_eye | step_100 | both eyes | 100 | -5.3 | 2.2 | 5.8 | 5.4 | 2880 |
| b3_rho0.6_eye | box_left | one sensor (left A) | 100 | +22.8 | 4.0 | 23.2 | 22.4 | 120 |
| b3_rho0.6_eye | box_left | left eye | 100 | +10.9 | 1.9 | 11.1 | 10.8 | 360 |
| b3_rho0.6_eye | box_left | right eye | 100 | +10.8 | 4.0 | 11.5 | 9.5 | 360 |
| b3_rho0.6_eye | box_left | both eyes | 100 | +10.9 | 2.2 | 11.1 | 10.6 | 720 |
| b3_rho0.6_eye | box_right | one sensor (left A) | 0 | - | - | - | - | - |
| b3_rho0.6_eye | box_right | left eye | 0 | - | - | - | - | - |
| b3_rho0.6_eye | box_right | right eye | 100 | -13.6 | 4.0 | 14.2 | 13.7 | 120 |
| b3_rho0.6_eye | box_right | both eyes | 100 | -13.6 | 4.0 | 14.2 | 13.7 | 120 |
| b3_rho0.6_all | step_50 | one sensor (left A) | 100 | -0.2 | 1.9 | 1.9 | 1.5 | 480 |
| b3_rho0.6_all | step_50 | left eye | 100 | -6.3 | 3.2 | 7.0 | 6.4 | 1440 |
| b3_rho0.6_all | step_50 | right eye | 100 | -6.2 | 2.4 | 6.6 | 6.5 | 1440 |
| b3_rho0.6_all | step_50 | both eyes | 100 | -6.2 | 2.0 | 6.5 | 6.2 | 2880 |
| b3_rho0.6_all | step_100 | one sensor (left A) | 100 | -1.0 | 3.9 | 4.1 | 3.2 | 480 |
| b3_rho0.6_all | step_100 | left eye | 100 | -2.9 | 3.0 | 4.2 | 3.0 | 1440 |
| b3_rho0.6_all | step_100 | right eye | 100 | -7.7 | 3.5 | 8.4 | 7.1 | 1440 |
| b3_rho0.6_all | step_100 | both eyes | 100 | -5.3 | 2.3 | 5.8 | 5.1 | 2880 |
| b3_rho0.6_all | box_left | one sensor (left A) | 100 | +22.9 | 4.1 | 23.2 | 22.3 | 120 |
| b3_rho0.6_all | box_left | left eye | 100 | +11.0 | 1.9 | 11.1 | 11.0 | 360 |
| b3_rho0.6_all | box_left | right eye | 100 | +10.8 | 4.0 | 11.5 | 9.6 | 360 |
| b3_rho0.6_all | box_left | both eyes | 100 | +10.9 | 2.2 | 11.1 | 10.7 | 720 |
| b3_rho0.6_all | box_right | one sensor (left A) | 0 | - | - | - | - | - |
| b3_rho0.6_all | box_right | left eye | 0 | - | - | - | - | - |
| b3_rho0.6_all | box_right | right eye | 100 | -13.6 | 4.0 | 14.2 | 13.7 | 120 |
| b3_rho0.6_all | box_right | both eyes | 100 | -13.6 | 4.0 | 14.2 | 13.7 | 120 |
| b6_rho0 | step_50 | one sensor (left A) | 100 | -3.1 | 6.4 | 7.1 | 2.0 | 480 |
| b6_rho0 | step_50 | left eye | 100 | -1.7 | 2.4 | 3.0 | 1.3 | 1440 |
| b6_rho0 | step_50 | right eye | 100 | -6.3 | 2.7 | 6.8 | 6.1 | 1440 |
| b6_rho0 | step_50 | both eyes | 100 | -4.0 | 1.8 | 4.4 | 3.6 | 2880 |
| b6_rho0 | step_100 | one sensor (left A) | 100 | -1.7 | 3.9 | 4.3 | 3.3 | 480 |
| b6_rho0 | step_100 | left eye | 100 | -2.3 | 3.3 | 4.0 | 2.5 | 1440 |
| b6_rho0 | step_100 | right eye | 100 | -10.3 | 3.6 | 10.9 | 10.7 | 1440 |
| b6_rho0 | step_100 | both eyes | 100 | -6.3 | 2.5 | 6.8 | 6.3 | 2880 |
| b6_rho0 | box_left | one sensor (left A) | 100 | +4.6 | 4.7 | 6.5 | 3.3 | 120 |
| b6_rho0 | box_left | left eye | 100 | +13.0 | 2.4 | 13.2 | 12.7 | 360 |
| b6_rho0 | box_left | right eye | 100 | +9.0 | 3.6 | 9.7 | 8.4 | 360 |
| b6_rho0 | box_left | both eyes | 100 | +11.0 | 2.3 | 11.2 | 10.5 | 720 |
| b6_rho0 | box_right | one sensor (left A) | 0 | - | - | - | - | - |
| b6_rho0 | box_right | left eye | 0 | - | - | - | - | - |
| b6_rho0 | box_right | right eye | 100 | -10.9 | 7.0 | 13.0 | 13.3 | 224 |
| b6_rho0 | box_right | both eyes | 100 | -10.9 | 7.0 | 13.0 | 13.3 | 224 |
| b6_rho0.6_eye | step_50 | one sensor (left A) | 100 | -3.1 | 6.4 | 7.1 | 2.1 | 480 |
| b6_rho0.6_eye | step_50 | left eye | 100 | -1.7 | 2.4 | 3.0 | 1.3 | 1440 |
| b6_rho0.6_eye | step_50 | right eye | 100 | -6.3 | 2.7 | 6.8 | 6.2 | 1440 |
| b6_rho0.6_eye | step_50 | both eyes | 100 | -4.0 | 1.8 | 4.4 | 3.7 | 2880 |
| b6_rho0.6_eye | step_100 | one sensor (left A) | 100 | -1.7 | 3.9 | 4.3 | 3.3 | 480 |
| b6_rho0.6_eye | step_100 | left eye | 100 | -2.4 | 3.3 | 4.1 | 2.6 | 1440 |
| b6_rho0.6_eye | step_100 | right eye | 100 | -10.4 | 3.6 | 11.0 | 10.5 | 1440 |
| b6_rho0.6_eye | step_100 | both eyes | 100 | -6.4 | 2.5 | 6.8 | 6.2 | 2880 |
| b6_rho0.6_eye | box_left | one sensor (left A) | 100 | +4.5 | 4.7 | 6.5 | 3.4 | 120 |
| b6_rho0.6_eye | box_left | left eye | 100 | +13.0 | 2.5 | 13.2 | 12.8 | 360 |
| b6_rho0.6_eye | box_left | right eye | 100 | +9.0 | 3.6 | 9.7 | 8.6 | 360 |
| b6_rho0.6_eye | box_left | both eyes | 100 | +11.0 | 2.3 | 11.2 | 10.5 | 720 |
| b6_rho0.6_eye | box_right | one sensor (left A) | 0 | - | - | - | - | - |
| b6_rho0.6_eye | box_right | left eye | 0 | - | - | - | - | - |
| b6_rho0.6_eye | box_right | right eye | 100 | -10.9 | 7.0 | 13.0 | 13.3 | 224 |
| b6_rho0.6_eye | box_right | both eyes | 100 | -10.9 | 7.0 | 13.0 | 13.3 | 224 |
| b6_rho0.6_all | step_50 | one sensor (left A) | 100 | -3.1 | 6.4 | 7.1 | 2.0 | 480 |
| b6_rho0.6_all | step_50 | left eye | 100 | -1.7 | 2.4 | 2.9 | 1.3 | 1440 |
| b6_rho0.6_all | step_50 | right eye | 100 | -6.2 | 2.7 | 6.8 | 6.0 | 1440 |
| b6_rho0.6_all | step_50 | both eyes | 100 | -4.0 | 1.8 | 4.4 | 3.9 | 2880 |
| b6_rho0.6_all | step_100 | one sensor (left A) | 100 | -1.7 | 3.7 | 4.1 | 3.0 | 480 |
| b6_rho0.6_all | step_100 | left eye | 100 | -2.3 | 3.2 | 3.9 | 2.2 | 1440 |
| b6_rho0.6_all | step_100 | right eye | 100 | -10.3 | 3.6 | 10.9 | 10.7 | 1440 |
| b6_rho0.6_all | step_100 | both eyes | 100 | -6.3 | 2.5 | 6.8 | 6.1 | 2880 |
| b6_rho0.6_all | box_left | one sensor (left A) | 100 | +4.6 | 4.7 | 6.5 | 3.3 | 120 |
| b6_rho0.6_all | box_left | left eye | 100 | +13.0 | 2.4 | 13.2 | 12.8 | 360 |
| b6_rho0.6_all | box_left | right eye | 100 | +9.0 | 3.6 | 9.7 | 8.4 | 360 |
| b6_rho0.6_all | box_left | both eyes | 100 | +11.0 | 2.3 | 11.3 | 10.6 | 720 |
| b6_rho0.6_all | box_right | one sensor (left A) | 0 | - | - | - | - | - |
| b6_rho0.6_all | box_right | left eye | 0 | - | - | - | - | - |
| b6_rho0.6_all | box_right | right eye | 100 | -10.9 | 7.1 | 13.0 | 13.4 | 224 |
| b6_rho0.6_all | box_right | both eyes | 100 | -10.9 | 7.1 | 13.0 | 13.4 | 224 |
| b10_rho0 | step_50 | one sensor (left A) | 100 | -4.7 | 4.6 | 6.6 | 3.7 | 480 |
| b10_rho0 | step_50 | left eye | 100 | -1.9 | 1.7 | 2.6 | 1.7 | 1440 |
| b10_rho0 | step_50 | right eye | 100 | -12.2 | 3.1 | 12.6 | 11.8 | 1440 |
| b10_rho0 | step_50 | both eyes | 100 | -7.0 | 1.9 | 7.3 | 6.9 | 2880 |
| b10_rho0 | step_100 | one sensor (left A) | 100 | -2.1 | 3.5 | 4.1 | 3.1 | 480 |
| b10_rho0 | step_100 | left eye | 100 | -7.4 | 4.5 | 8.6 | 7.4 | 1440 |
| b10_rho0 | step_100 | right eye | 100 | -9.8 | 2.6 | 10.2 | 9.4 | 1440 |
| b10_rho0 | step_100 | both eyes | 100 | -8.6 | 2.6 | 9.0 | 8.5 | 2880 |
| b10_rho0 | box_left | one sensor (left A) | 100 | +16.3 | 3.5 | 16.7 | 15.5 | 120 |
| b10_rho0 | box_left | left eye | 100 | +15.4 | 5.0 | 16.2 | 15.0 | 360 |
| b10_rho0 | box_left | right eye | 100 | +13.3 | 2.8 | 13.6 | 13.9 | 360 |
| b10_rho0 | box_left | both eyes | 100 | +14.4 | 3.0 | 14.7 | 14.2 | 720 |
| b10_rho0 | box_right | one sensor (left A) | 0 | - | - | - | - | - |
| b10_rho0 | box_right | left eye | 0 | - | - | - | - | - |
| b10_rho0 | box_right | right eye | 100 | -12.6 | 3.2 | 13.0 | 12.3 | 308 |
| b10_rho0 | box_right | both eyes | 100 | -12.6 | 3.2 | 13.0 | 12.3 | 308 |
| b10_rho0.6_eye | step_50 | one sensor (left A) | 100 | -4.7 | 4.6 | 6.6 | 3.8 | 480 |
| b10_rho0.6_eye | step_50 | left eye | 100 | -1.9 | 1.7 | 2.6 | 1.8 | 1440 |
| b10_rho0.6_eye | step_50 | right eye | 100 | -12.2 | 3.2 | 12.6 | 11.8 | 1440 |
| b10_rho0.6_eye | step_50 | both eyes | 100 | -7.1 | 1.9 | 7.3 | 6.9 | 2880 |
| b10_rho0.6_eye | step_100 | one sensor (left A) | 100 | -2.2 | 3.4 | 4.1 | 2.8 | 480 |
| b10_rho0.6_eye | step_100 | left eye | 100 | -7.4 | 4.5 | 8.7 | 7.6 | 1440 |
| b10_rho0.6_eye | step_100 | right eye | 100 | -9.9 | 2.7 | 10.2 | 9.6 | 1440 |
| b10_rho0.6_eye | step_100 | both eyes | 100 | -8.7 | 2.6 | 9.0 | 8.3 | 2880 |
| b10_rho0.6_eye | box_left | one sensor (left A) | 100 | +16.3 | 3.5 | 16.7 | 15.6 | 120 |
| b10_rho0.6_eye | box_left | left eye | 100 | +15.4 | 5.0 | 16.1 | 15.2 | 360 |
| b10_rho0.6_eye | box_left | right eye | 100 | +13.3 | 2.8 | 13.6 | 14.0 | 360 |
| b10_rho0.6_eye | box_left | both eyes | 100 | +14.3 | 3.0 | 14.7 | 14.3 | 720 |
| b10_rho0.6_eye | box_right | one sensor (left A) | 0 | - | - | - | - | - |
| b10_rho0.6_eye | box_right | left eye | 0 | - | - | - | - | - |
| b10_rho0.6_eye | box_right | right eye | 100 | -12.7 | 3.2 | 13.1 | 12.1 | 308 |
| b10_rho0.6_eye | box_right | both eyes | 100 | -12.7 | 3.2 | 13.1 | 12.1 | 308 |
| b10_rho0.6_all | step_50 | one sensor (left A) | 100 | -4.7 | 4.7 | 6.6 | 3.7 | 480 |
| b10_rho0.6_all | step_50 | left eye | 100 | -1.9 | 1.7 | 2.5 | 1.7 | 1440 |
| b10_rho0.6_all | step_50 | right eye | 100 | -12.2 | 3.2 | 12.6 | 11.9 | 1440 |
| b10_rho0.6_all | step_50 | both eyes | 100 | -7.0 | 2.0 | 7.3 | 7.0 | 2880 |
| b10_rho0.6_all | step_100 | one sensor (left A) | 100 | -2.1 | 3.5 | 4.1 | 3.3 | 480 |
| b10_rho0.6_all | step_100 | left eye | 100 | -7.3 | 4.5 | 8.6 | 7.1 | 1440 |
| b10_rho0.6_all | step_100 | right eye | 100 | -9.9 | 2.7 | 10.2 | 9.4 | 1440 |
| b10_rho0.6_all | step_100 | both eyes | 100 | -8.6 | 2.6 | 9.0 | 8.5 | 2880 |
| b10_rho0.6_all | box_left | one sensor (left A) | 100 | +16.3 | 3.5 | 16.7 | 15.5 | 120 |
| b10_rho0.6_all | box_left | left eye | 100 | +15.4 | 5.0 | 16.2 | 14.9 | 360 |
| b10_rho0.6_all | box_left | right eye | 100 | +13.3 | 2.8 | 13.6 | 14.1 | 360 |
| b10_rho0.6_all | box_left | both eyes | 100 | +14.4 | 3.0 | 14.7 | 14.4 | 720 |
| b10_rho0.6_all | box_right | one sensor (left A) | 0 | - | - | - | - | - |
| b10_rho0.6_all | box_right | left eye | 0 | - | - | - | - | - |
| b10_rho0.6_all | box_right | right eye | 100 | -12.6 | 3.2 | 13.0 | 12.3 | 308 |
| b10_rho0.6_all | box_right | both eyes | 100 | -12.6 | 3.2 | 13.0 | 12.3 | 308 |

## 4. Runtime and zones valid in both eyes

| cell | seconds (100 trials) | peak memory (MB) | L-valid zone-frames | both valid | share | per group: flat, angled, step, desk |
|---|---|---|---|---|---|---|
| b3_rho0 | 53 | 529 | 4959273 | 4644024 | 0.936 | 0.942, 0.925, 0.953, 0.883 |
| b3_rho0.6_eye | 52 | 528 | 4959038 | 4643495 | 0.936 | 0.942, 0.926, 0.952, 0.883 |
| b3_rho0.6_all | 51 | 528 | 4958865 | 4644622 | 0.937 | 0.942, 0.925, 0.952, 0.884 |
| b6_rho0 | 52 | 528 | 4956785 | 4304132 | 0.868 | 0.878, 0.844, 0.894, 0.790 |
| b6_rho0.6_eye | 53 | 529 | 4956485 | 4303036 | 0.868 | 0.878, 0.844, 0.893, 0.789 |
| b6_rho0.6_all | 53 | 529 | 4956356 | 4303255 | 0.868 | 0.878, 0.844, 0.893, 0.790 |
| b10_rho0 | 54 | 528 | 4948350 | 3872141 | 0.783 | 0.788, 0.794, 0.811, 0.659 |
| b10_rho0.6_eye | 53 | 529 | 4947879 | 3871806 | 0.783 | 0.788, 0.793, 0.811, 0.659 |
| b10_rho0.6_all | 50 | 529 | 4947756 | 3871357 | 0.782 | 0.788, 0.794, 0.811, 0.660 |
