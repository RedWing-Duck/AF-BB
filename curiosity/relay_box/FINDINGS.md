# Relay box: FINDINGS (exploratory, curiosity only)

**Exploratory, curiosity only.** No criteria file, no pass/fail. Everything existing is imported read-only:
- Study A / A2: sensor model, scenes, sloped reprojection.
- curiosity/box_edges: box layout, faults, added scenes, mean-difference rule and its frozen k.
- usecases/tof_followup: the original relay's equations and constants.

Seeds: trial base 20267000 and calibration base 20267900, both confirmed unused. How the original relay works, the
ablation, and every adaptation choice are in **NOTES.md**. Raw arrays: `results/static.npy` and `results/dynamic.npz`.
Every number below: `results/summary.json` and `results/tables.md`.

**Question.** How does the original precision-gated relay (fixed-gain Eq. 2) behave as the fusion rule for a 2 x 2 box of
four ToF sensors?

## Setup in one paragraph

**Box and scenes.** A 2 x 2 box at 2.5 cm (A top-left), dark, rho = 0, N = 2, 60 frames per scene, 18 scenes:
- Study A's 15 scenes;
- the rotated step at 50 and 100 cm;
- the table edge.

**Faults.** None, then offset +5%, noise x3, stuck or dropout, on each sensor in turn; 100 trials. All methods see the
same recordings.

**Methods.**
- **relay:** output = w x A + (1 - w) x median(B, C, D), with w from Eq. 2. The relay is calibrated the original way
  on healthy flat boards; see NOTES.md.
- **ablation:** the same structure, with the calibrated residual threshold tau instead of Eq. 2.
- **median4:** the median of all four sensors.
- **box_rule:** box_edges' rule over a causal 5-frame window; A is replaced by median(B, C, D) when A is named faulty.
- **A_alone.**

All comparisons are in A's grid with the sloped reprojection. This limitation is carried over from box_edges: a faulty A
also degrades the reprojection, and the reference median(B, C, D) carries parallax and footprint errors at edges.

**Dynamic case.** A board at 1 m; a 20 x 20 cm box face appears at 0.5 m at frame 30 (no fault).

## Plain summary

1. **Calibration.**
   - Eq. 2 has a real root, G = 57.6, at the healthy precision.
   - Frames are independent in the model, so the reference error has no autocorrelation (rho1 = 0.0014). lam is then
     large (98 per s), and Eq. 2's V is close to the sensor's own variance.
   - **At the healthy operating point the relay already gives A a weight of only 0.63.** That is because
     V (426 mm^2) > R2 (195 mm^2): the reference median(B, C, D) is about twice as precise as A on flat boards. So the
     relay is not a gate that stays shut when healthy: it is a permanent blend.
   - The ablation's tau (7852 mm^2, the 99.5% quantile of a one-sample-per-zone EWMA, which has a heavy tail) is about
     12x its healthy mean. It keeps A at weight 1 until A is far off.
2. **Healthy (no fault).**
   - Pooled RMSE ties between relay and ablation: -0.28 mm [-0.64, +0.06]. So the earlier tie holds in aggregate.
   - But the relay has more silent errors: +0.93 percentage points [+0.82, +1.05]; 2.18% against 1.24%.
   - Flat and angled boards: the relay's blend lowers the RMSE (flat 13.5 mm against 20.3 for the ablation and 20.6 for A
     alone). The median of four is better still (11.4 mm).
   - Edges, the desk and the step targets: the blend imports the reference's geometric errors. Desk RMSE is 204 mm
     (relay) against 117 mm (A alone), with 12.1% silent against 2.5%.
   - Lowest silent rates overall: A alone (0.69%) and box_rule (0.82%).
3. **Fault on A.** The relay is far better than the ablation:
   - RMSE -11 to -16 mm, silent -23 to -29 percentage points; every CI excludes zero.
   - It is also better than box_rule and A alone. It still has 5.6-6.2% silent errors.
   - median4 is best for offset and noise on A (silent 2.1-2.4%). The relay beats median4 only for stuck A (6.1% silent
     against 6.9%).
   - The ablation barely reacts: tau is too high for a single-zone EWMA.
   - box_rule catches offsets only partly (12% silent).
   - **Dropout of A:** relay, ablation and median4 fall back to the reference (58.4 mm, 4.7% silent, same coverage).
     box_rule and A alone output nothing (coverage 0).
4. **Fault on B, C or D.**
   - A alone and box_rule are untouched: their output is A.
   - The relay is slightly worse than the ablation: offset +0.9 mm, stuck +2.7 mm, silent +1.2 to +3.2 percentage points.
     The 37% of the output that comes from the reference picks up the fault through the median of three.
   - median4 stays at about 1.5-2.5% silent.
5. **Dynamic case.**
   - A alone and box_rule reach the new truth at once (box_rule: mean 0.02 frames).
   - The ablation takes 2.7 frames on average, and never gets there in 7.7% of the changed zones.
   - median4: 4.6 frames, never in 13%.
   - The relay: 7.0 frames, never in 21.7%.
   - The slow and never-reached zones are at the box's edges, where the reprojected B, C and D disagree with A (parallax).
     The relay's blend and the median keep importing that disagreement. In the box's interior every method responds
     immediately: the reference changes at the same moment as A.
6. **Runtime per frame** (8 x 8 zones, four sensors, one process, NumPy):
   - Shared reprojection: about 101 us.
   - Relay 28 us, ablation 23 us, median4 22 us, box_rule 21 us.
   - Eq. 2 adds about 5 us over the threshold.

**Overall (exploratory).**
- As a four-sensor fusion rule, the original relay mostly behaves like a fixed 63 / 37 blend of A and the median of the
  others, plus a strong reaction when A goes bad.
- Compared with its ablation it ties on healthy RMSE but has more silent errors when healthy and when B, C or D fail. It
  is much better when A fails.
- The plain median of four is as good or better in most cells, at the same cost. A alone is best at edges and in the
  dynamic case.

## Adaptation choices

All listed in NOTES.md section 2:
- primary-plus-reference structure (A against median(B, C, D));
- tile = one zone, with the original update weight kept, so winsorizing never acts;
- no CNN (A's raw reading is the stream);
- dt = 1/15 s;
- calibration the original way on healthy flat boards (R2, lam, Sigma from an OU fit of the reference error; var_h from
  the datasheet sigma; V_probe from A's own error variance; G from solve_gain; ewma0 and tau from the healthy EWMA);
- missing-data fallbacks;
- no validity output;
- the ablation adapted identically;
- box_rule with a causal 5-frame window and box_edges' frozen k = 3.092.

## Limitations

- **Simulation.** Study A's assumptions: datasheet noise model, N = 2, an unverified 0.6 m merge distance, detection
  curve, **independent frames** (so lam is large and Eq. 2's temporal model has nothing to exploit), no crosstalk, dark.
- **Static scenes** except the one dynamic case. The slope normals and the data edge flag use 60-frame averages; in the
  dynamic case they average across the change.
- **Faults** are applied to a whole sensor for the whole recording, one sensor at a time, after a healthy calibration.
- **Common frame.** Everything is compared in A's grid. The reference median(B, C, D) carries reprojection errors at
  edges and on the desk, which drive most of the relay's and median4's silent errors there.
- **The tie** in the earlier ToF follow-up is quoted from the request. Its results are not in this repository.
- **Truth and silent threshold.** Ground truth and the 3-sigma silent threshold use the simulator's true target and its
  datasheet sigma.

---

# Tables (exploratory, curiosity only)

All numbers EXPLORATORY, CURIOSITY ONLY.

## Relay calibration (healthy flat boards, 30 trials, 300 recordings)

| R2 (mm^2) | rho1 | lam (1/s) | Sigma | var_h (mm^2) | Pi_h | V_probe (mm^2) | G (root of Eq. 2) | Eq. 2 V at Pi_h (mm^2) | ewma0 (mm^2) | tau (mm^2) | a_n | dt (s) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 195.2 | 0.0014 | 98.2 | 0.0192 | 426.4 | 35175 | 426.0 | 57.64 | 426.0 | 623.2 | 7851.7 | 0.726 | 0.0667 |

At the healthy operating point the relay's weight on A is w = min(1, 2 R2 / (V + R2)) = 0.628 (V = Eq. 2 at Pi_h). The ablation's weight is 1 while the EWMA <= tau.


## 1-2. Error against ground truth, silent errors and coverage, by fault and scene group

RMSE and mean |error| in mm over output zone-frames; silent = output more than 3 sigma (datasheet sigma of the true target) from truth, % of output zone-frames; coverage = output zone-frames / zone-frames with a true target. Faults pooled over the faulty sensor: on A (the reference grid's sensor and the relay's stream) or on B, C or D.

| fault | on | group | relay RMSE / silent / cov | ablation RMSE / silent / cov | median4 RMSE / silent / cov | box_rule RMSE / silent / cov | A_alone RMSE / silent / cov |
|---|---|---|---|---|---|---|---|
| none | - | all | 63.6 / 2.18 / 88.7 | 63.9 / 1.24 / 88.7 | 53.7 / 1.42 / 88.7 | 56.9 / 0.82 / 88.4 | 56.8 / 0.69 / 88.4 |
| none | - | flat | 13.5 / 0.05 / 79.6 | 20.3 / 0.24 / 79.6 | 11.4 / 0.00 / 79.6 | 20.6 / 0.27 / 79.3 | 20.6 / 0.27 / 79.3 |
| none | - | step_v | 20.4 / 3.47 / 100.0 | 18.3 / 0.40 / 100.0 | 16.7 / 1.94 / 100.0 | 19.5 / 0.81 / 100.0 | 18.3 / 0.27 / 100.0 |
| none | - | step_h | 19.5 / 2.82 / 100.0 | 18.3 / 0.32 / 100.0 | 15.5 / 1.50 / 100.0 | 18.8 / 0.49 / 100.0 | 18.3 / 0.27 / 100.0 |
| none | - | angled | 12.5 / 0.02 / 100.0 | 17.3 / 0.27 / 100.0 | 10.2 / 0.01 / 100.0 | 17.1 / 0.27 / 99.5 | 17.1 / 0.27 / 99.5 |
| none | - | desk | 203.9 / 12.05 / 100.0 | 199.8 / 8.13 / 100.0 | 142.5 / 9.69 / 100.0 | 119.9 / 3.01 / 100.0 | 117.3 / 2.51 / 100.0 |
| none | - | table_edge | 139.9 / 9.62 / 100.0 | 141.1 / 7.82 / 100.0 | 152.9 / 6.11 / 100.0 | 178.0 / 4.80 / 100.0 | 179.6 / 4.75 / 100.0 |
| offset | A | all | 58.0 / 6.17 / 88.7 | 73.6 / 34.87 / 88.7 | 52.1 / 2.08 / 88.7 | 66.1 / 12.26 / 88.5 | 80.4 / 39.01 / 88.4 |
| offset | A | flat | 17.7 / 5.04 / 79.6 | 49.8 / 32.22 / 79.6 | 15.5 / 0.30 / 79.6 | 31.1 / 9.85 / 79.4 | 59.8 / 38.75 / 79.3 |
| offset | A | step_v | 24.4 / 5.49 / 100.0 | 50.9 / 36.60 / 100.0 | 21.8 / 4.18 / 100.0 | 34.0 / 15.56 / 100.0 | 52.9 / 38.75 / 100.0 |
| offset | A | step_h | 23.9 / 4.88 / 100.0 | 51.0 / 36.74 / 100.0 | 21.2 / 3.54 / 100.0 | 34.3 / 15.84 / 100.0 | 53.0 / 38.76 / 100.0 |
| offset | A | angled | 16.3 / 0.72 / 100.0 | 46.9 / 36.63 / 100.0 | 13.7 / 0.14 / 100.0 | 26.6 / 8.40 / 99.5 | 49.4 / 38.76 / 99.5 |
| offset | A | desk | 169.1 / 18.30 / 100.0 | 170.6 / 39.83 / 100.0 | 119.4 / 7.65 / 100.0 | 134.7 / 18.98 / 100.0 | 134.5 / 40.02 / 100.0 |
| offset | A | table_edge | 140.5 / 17.90 / 100.0 | 151.3 / 40.29 / 100.0 | 157.7 / 7.41 / 100.0 | 194.0 / 18.53 / 100.0 | 200.6 / 41.53 / 100.0 |
| offset | BCD | all | 64.8 / 2.55 / 88.7 | 63.9 / 1.31 / 88.7 | 54.5 / 1.61 / 88.7 | 56.6 / 0.84 / 88.4 | 56.8 / 0.69 / 88.4 |
| offset | BCD | flat | 17.4 / 0.15 / 79.6 | 20.1 / 0.26 / 79.6 | 15.3 / 0.06 / 79.6 | 20.6 / 0.27 / 79.3 | 20.6 / 0.27 / 79.3 |
| offset | BCD | step_v | 23.7 / 4.49 / 100.0 | 18.5 / 0.50 / 100.0 | 19.7 / 2.59 / 100.0 | 19.3 / 0.77 / 100.0 | 18.3 / 0.27 / 100.0 |
| offset | BCD | step_h | 23.2 / 3.99 / 100.0 | 18.3 / 0.40 / 100.0 | 18.7 / 2.14 / 100.0 | 19.1 / 0.70 / 100.0 | 18.3 / 0.27 / 100.0 |
| offset | BCD | angled | 14.8 / 0.13 / 100.0 | 17.2 / 0.26 / 100.0 | 13.2 / 0.03 / 100.0 | 17.1 / 0.27 / 99.5 | 17.1 / 0.27 / 99.5 |
| offset | BCD | desk | 204.9 / 12.22 / 100.0 | 200.4 / 8.26 / 100.0 | 142.4 / 9.50 / 100.0 | 117.9 / 2.98 / 100.0 | 117.3 / 2.51 / 100.0 |
| offset | BCD | table_edge | 141.4 / 10.09 / 100.0 | 140.8 / 8.30 / 100.0 | 153.0 / 6.16 / 100.0 | 178.0 / 4.80 / 100.0 | 179.6 / 4.75 / 100.0 |
| noise | A | all | 67.1 / 5.57 / 88.7 | 78.2 / 28.38 / 88.7 | 56.6 / 2.39 / 88.7 | 76.0 / 28.44 / 88.4 | 78.8 / 32.01 / 88.4 |
| noise | A | flat | 16.4 / 3.82 / 79.6 | 44.9 / 26.14 / 79.6 | 14.5 / 0.59 / 79.6 | 57.4 / 27.88 / 79.3 | 61.9 / 31.72 / 79.3 |
| noise | A | step_v | 22.9 / 4.89 / 100.0 | 47.4 / 29.28 / 100.0 | 19.8 / 3.34 / 100.0 | 51.5 / 28.57 / 100.0 | 54.8 / 31.66 / 100.0 |
| noise | A | step_h | 22.1 / 4.13 / 100.0 | 47.5 / 29.36 / 100.0 | 18.8 / 2.79 / 100.0 | 51.5 / 28.54 / 100.0 | 54.8 / 31.71 / 100.0 |
| noise | A | angled | 15.0 / 0.65 / 100.0 | 44.2 / 29.70 / 100.0 | 12.9 / 0.27 / 100.0 | 47.4 / 27.56 / 99.5 | 51.1 / 31.71 / 99.5 |
| noise | A | desk | 218.2 / 20.91 / 100.0 | 217.0 / 34.65 / 100.0 | 156.0 / 11.61 / 100.0 | 127.8 / 30.80 / 100.0 | 126.4 / 33.34 / 100.0 |
| noise | A | table_edge | 140.1 / 18.13 / 100.0 | 146.5 / 33.48 / 100.0 | 152.6 / 9.08 / 100.0 | 185.3 / 31.75 / 100.0 | 187.9 / 34.85 / 100.0 |
| noise | BCD | all | 64.3 / 2.58 / 88.7 | 63.9 / 1.27 / 88.7 | 54.3 / 1.67 / 88.7 | 56.9 / 0.84 / 88.4 | 56.8 / 0.69 / 88.4 |
| noise | BCD | flat | 16.4 / 0.32 / 79.6 | 20.2 / 0.26 / 79.6 | 14.2 / 0.16 / 79.6 | 20.6 / 0.27 / 79.3 | 20.6 / 0.27 / 79.3 |
| noise | BCD | step_v | 22.1 / 4.04 / 100.0 | 18.3 / 0.39 / 100.0 | 18.2 / 2.21 / 100.0 | 19.4 / 0.79 / 100.0 | 18.3 / 0.27 / 100.0 |
| noise | BCD | step_h | 21.3 / 3.50 / 100.0 | 18.3 / 0.31 / 100.0 | 17.3 / 1.80 / 100.0 | 18.8 / 0.54 / 100.0 | 18.3 / 0.27 / 100.0 |
| noise | BCD | angled | 14.5 / 0.31 / 100.0 | 17.4 / 0.29 / 100.0 | 12.5 / 0.09 / 100.0 | 17.1 / 0.27 / 99.5 | 17.1 / 0.27 / 99.5 |
| noise | BCD | desk | 204.0 / 12.77 / 100.0 | 199.6 / 8.19 / 100.0 | 142.5 / 10.16 / 100.0 | 119.8 / 3.10 / 100.0 | 117.3 / 2.51 / 100.0 |
| noise | BCD | table_edge | 141.0 / 10.18 / 100.0 | 141.6 / 7.99 / 100.0 | 153.4 / 6.92 / 100.0 | 178.1 / 4.91 / 100.0 | 179.6 / 4.75 / 100.0 |
| stuck | A | all | 60.9 / 6.12 / 88.9 | 75.4 / 33.91 / 88.9 | 70.5 / 6.90 / 88.9 | 176.5 / 18.46 / 88.9 | 247.6 / 46.46 / 88.9 |
| stuck | A | flat | 17.1 / 1.58 / 80.0 | 32.2 / 4.79 / 80.0 | 15.4 / 0.99 / 80.0 | 27.1 / 2.64 / 80.0 | 35.0 / 5.94 / 80.0 |
| stuck | A | step_v | 31.2 / 8.16 / 100.0 | 70.6 / 70.55 / 100.0 | 26.1 / 6.76 / 100.0 | 62.0 / 21.72 / 100.0 | 161.4 / 95.86 / 100.0 |
| stuck | A | step_h | 30.1 / 7.83 / 100.0 | 70.6 / 70.80 / 100.0 | 24.7 / 6.46 / 100.0 | 62.8 / 21.96 / 100.0 | 161.4 / 95.98 / 100.0 |
| stuck | A | angled | 29.1 / 8.20 / 100.0 | 72.9 / 70.08 / 100.0 | 37.6 / 11.92 / 100.0 | 180.0 / 49.04 / 100.0 | 245.8 / 86.34 / 100.0 |
| stuck | A | desk | 163.6 / 19.44 / 100.0 | 163.9 / 45.44 / 100.0 | 163.6 / 29.50 / 100.0 | 257.8 / 47.13 / 100.0 | 580.2 / 81.80 / 100.0 |
| stuck | A | table_edge | 157.4 / 17.40 / 100.0 | 158.7 / 35.99 / 100.0 | 213.2 / 22.71 / 100.0 | 587.8 / 41.73 / 100.0 | 639.6 / 57.78 / 100.0 |
| stuck | BCD | all | 79.2 / 6.11 / 88.9 | 76.5 / 2.92 / 88.9 | 54.3 / 2.52 / 88.9 | 57.3 / 0.77 / 88.4 | 56.8 / 0.69 / 88.4 |
| stuck | BCD | flat | 16.1 / 0.58 / 80.0 | 20.9 / 0.72 / 80.0 | 14.2 / 0.49 / 80.0 | 20.6 / 0.27 / 79.3 | 20.6 / 0.27 / 79.3 |
| stuck | BCD | step_v | 28.7 / 9.29 / 100.0 | 18.9 / 0.70 / 100.0 | 19.3 / 2.99 / 100.0 | 18.5 / 0.51 / 100.0 | 18.3 / 0.27 / 100.0 |
| stuck | BCD | step_h | 28.3 / 8.74 / 100.0 | 18.9 / 0.71 / 100.0 | 19.1 / 2.79 / 100.0 | 18.5 / 0.47 / 100.0 | 18.3 / 0.27 / 100.0 |
| stuck | BCD | angled | 40.8 / 6.14 / 100.0 | 34.5 / 1.92 / 100.0 | 22.7 / 0.95 / 100.0 | 17.1 / 0.27 / 99.5 | 17.1 / 0.27 / 99.5 |
| stuck | BCD | desk | 220.2 / 23.75 / 100.0 | 211.8 / 15.28 / 100.0 | 127.6 / 13.92 / 100.0 | 121.5 / 2.91 / 100.0 | 117.3 / 2.51 / 100.0 |
| stuck | BCD | table_edge | 207.6 / 21.04 / 100.0 | 203.4 / 19.03 / 100.0 | 163.3 / 8.93 / 100.0 | 179.5 / 4.76 / 100.0 | 179.6 / 4.75 / 100.0 |
| dropout | A | all | 58.4 / 4.68 / 88.3 | 58.4 / 4.68 / 88.3 | 58.4 / 4.68 / 88.3 | nan / nan / 0.0 | nan / nan / 0.0 |
| dropout | A | flat | 14.0 / 0.02 / 79.2 | 14.0 / 0.02 / 79.2 | 14.0 / 0.02 / 79.2 | nan / nan / 0.0 | nan / nan / 0.0 |
| dropout | A | step_v | 31.2 / 7.88 / 99.8 | 31.2 / 7.88 / 99.8 | 31.2 / 7.88 / 99.8 | nan / nan / 0.0 | nan / nan / 0.0 |
| dropout | A | step_h | 30.1 / 7.55 / 99.8 | 30.1 / 7.55 / 99.8 | 30.1 / 7.55 / 99.8 | nan / nan / 0.0 | nan / nan / 0.0 |
| dropout | A | angled | 24.8 / 3.20 / 99.8 | 24.8 / 3.20 / 99.8 | 24.8 / 3.20 / 99.8 | nan / nan / 0.0 | nan / nan / 0.0 |
| dropout | A | desk | 164.4 / 18.34 / 99.3 | 164.4 / 18.34 / 99.3 | 164.4 / 18.34 / 99.3 | nan / nan / 0.0 | nan / nan / 0.0 |
| dropout | A | table_edge | 144.7 / 18.84 / 99.5 | 144.7 / 18.84 / 99.5 | 144.7 / 18.84 / 99.5 | nan / nan / 0.0 | nan / nan / 0.0 |
| dropout | BCD | all | 66.3 / 2.04 / 88.6 | 66.6 / 1.17 / 88.6 | 56.0 / 1.54 / 88.6 | 57.1 / 1.30 / 88.4 | 56.8 / 0.69 / 88.4 |
| dropout | BCD | flat | 13.9 / 0.06 / 79.6 | 20.3 / 0.24 / 79.6 | 13.9 / 0.01 / 79.6 | 20.6 / 0.27 / 79.3 | 20.6 / 0.27 / 79.3 |
| dropout | BCD | step_v | 20.0 / 3.08 / 100.0 | 18.3 / 0.34 / 100.0 | 18.2 / 2.23 / 100.0 | 21.6 / 2.24 / 100.0 | 18.3 / 0.27 / 100.0 |
| dropout | BCD | step_h | 19.3 / 2.75 / 100.0 | 18.3 / 0.30 / 100.0 | 17.3 / 1.74 / 100.0 | 20.8 / 1.81 / 100.0 | 18.3 / 0.27 / 100.0 |
| dropout | BCD | angled | 12.7 / 0.03 / 100.0 | 17.3 / 0.27 / 100.0 | 12.1 / 0.02 / 100.0 | 17.1 / 0.27 / 99.5 | 17.1 / 0.27 / 99.5 |
| dropout | BCD | desk | 203.8 / 11.56 / 100.0 | 199.9 / 7.93 / 100.0 | 147.9 / 8.81 / 100.0 | 125.2 / 3.76 / 100.0 | 117.3 / 2.51 / 100.0 |
| dropout | BCD | table_edge | 158.8 / 8.87 / 100.0 | 160.2 / 7.07 / 100.0 | 158.4 / 7.69 / 100.0 | 174.5 / 6.17 / 100.0 | 179.6 / 4.75 / 100.0 |

## Relay vs ablation: paired differences (relay - ablation), all scene groups pooled, 95% bootstrap CIs

| fault | on | RMSE diff (mm) | 95% CI | silent diff (pp) | 95% CI | relay RMSE | ablation RMSE |
|---|---|---|---|---|---|---|---|
| none | - | -0.28 | [-0.64, +0.06] | +0.933 | [+0.822, +1.049] | 63.57 | 63.86 |
| offset | A | -15.61 | [-16.19, -15.05] | -28.700 | [-28.852, -28.553] | 58.00 | 73.61 |
| offset | BCD | +0.91 | [+0.57, +1.25] | +1.237 | [+1.144, +1.345] | 64.81 | 63.90 |
| noise | A | -11.07 | [-11.85, -10.31] | -22.813 | [-22.950, -22.670] | 67.10 | 78.17 |
| noise | BCD | +0.40 | [+0.08, +0.73] | +1.316 | [+1.216, +1.417] | 64.27 | 63.87 |
| stuck | A | -14.48 | [-15.27, -13.75] | -27.795 | [-28.150, -27.430] | 60.90 | 75.38 |
| stuck | BCD | +2.70 | [+2.29, +3.13] | +3.190 | [+3.005, +3.370] | 79.16 | 76.46 |
| dropout | A | +0.00 | [+0.00, +0.00] | +0.000 | [+0.000, +0.000] | 58.39 | 58.39 |
| dropout | BCD | -0.33 | [-0.60, -0.07] | +0.869 | [+0.795, +0.953] | 66.30 | 66.63 |

## 3. Dynamic case: frames to reach within 3 sigma of the new truth

Board at 1 m; at frame 30 a 20 x 20 cm box face appears at 0.5 m. Zones whose true distance changed by more than 3 sigma (per trial 22 on average). 0 = already within 3 sigma on the first frame after the change; a zone that never gets there counts as 30 (censored).

| method | zones | mean | median | 90th pct | share at 0 frames | never (censored) |
|---|---|---|---|---|---|---|
| relay | 2277 | 6.96 | 0 | 30 | 70.7% | 21.7% |
| ablation | 2277 | 2.71 | 0 | 6 | 87.7% | 7.7% |
| median4 | 2277 | 4.62 | 0 | 30 | 75.6% | 13.1% |
| box_rule | 2277 | 0.02 | 0 | 0 | 99.0% | 0.0% |
| A_alone | 2277 | 0.00 | 0 | 0 | 99.6% | 0.0% |

## 4. Runtime per frame (8 x 8 zones, four sensors), one process, 5 trials x 17 cases x 18 scenes

| step | microseconds per frame |
|---|---|
| reprojection | 101.1 |
| relay | 28.3 |
| ablation | 23.2 |
| median4 | 22.1 |
| box_rule | 20.9 |
| A_alone | 0.0 |

Reprojection (all four sensors into A's grid, sloped) is shared by every method except A alone. Wall time: main static run 117 s and dynamic run 3 s on 4 processes; relay calibration 3.6 s.

