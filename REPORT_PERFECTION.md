# How far is the arbiter from perfect? (perfection test)

Pre-registered in `criteria/perfection.yaml`: first committed at `21afd45`, final at `b865fde` (a timing-only smoke test disclosed).
Code `21ec1f7` for every run file. Calibration code `83ad8a3` (`results/perfection_calibration.json`).

Seeds: CNNs 20263201–3 (trained and committed in `83ad8a3` before the run; final training L1 0.0038, 0.0051 and 0.0040 m, logs in
`logs/train_cnn_2026320*.log`) and trial seeds 20263301–3. 3 seeds × 300 trials = 900 trials per condition. All tables come from
`results/perfection.md` / `.json` (`python3 -m usecases.perfection --combine`). Results are final.

## What was run

Each rung of the ladder removes one source of error from the one above it. The arbiter only ever leaves camera A, so the oracle
switches respond only to A's faults. Where A is healthy (healthy, silent_B, silent_C) the oracle rungs never switch and equal A alone.

| arm | switch decision | weights on switched pixels |
|---|---|---|
| arbiter (frozen final design) | per 8×8 region, TC test v_A > k·v_B and v_A > k·v_C (k_arb 0.8678) | TC estimates |
| oracle-region | per 8×8 region, exactly the frames where one of A's pixels in it is truly faulted | TC estimates |
| oracle-pixel | exactly A's truly faulted pixels | TC estimates |
| oracle-pixel-truew | exactly A's truly faulted pixels | inverse true model noise variance (no misalignment) |
| error-oracle | none: every pixel fused | inverse actual squared error vs ground truth (includes misalignment); unrealizable floor |
| A-only, tc-always (context) | camera A alone; TC fusion on every pixel | |

Gaps: G1 fault-finding = arbiter / oracle-region; G2 region = oracle-region / oracle-pixel; G3 weighting = oracle-pixel /
oracle-pixel-truew; G4 floor = oracle-pixel-truew / error-oracle. Their product is arbiter / error-oracle.

## Replication check (pre-registered, pass/fail)

| check | result | value (95% CI) |
|---|---|---|
| healthy <= 1.02x A-only | PASS | 1.000 (1.000-1.000) |
| silent_A <= 0.6x A-only | PASS | 0.521 (0.519-0.523) |
| sun_A <= 0.6x A-only | PASS | 0.541 (0.539-0.544) |
| healthy false switches <= 1% of region-frames | PASS | 0.00036 |

Replication overall: **PASS**. Per seed: 20263201 healthy <= 1.02x A-only PASS 1.000 (1.000-1.000), silent_A <= 0.6x A-only PASS 0.516 (0.512-0.520), sun_A <= 0.6x A-only PASS 0.538 (0.535-0.542), healthy false switches <= 1% of region-frames PASS 0.00041; 20263202 healthy <= 1.02x A-only PASS 1.000 (1.000-1.000), silent_A <= 0.6x A-only PASS 0.514 (0.511-0.517), sun_A <= 0.6x A-only PASS 0.528 (0.525-0.531), healthy false switches <= 1% of region-frames PASS 0.00034; 20263203 healthy <= 1.02x A-only PASS 1.000 (1.000-1.000), silent_A <= 0.6x A-only PASS 0.534 (0.532-0.537), sun_A <= 0.6x A-only PASS 0.560 (0.557-0.564), healthy false switches <= 1% of region-frames PASS 0.00032

The arbiter replicates on fresh seeds: every check passes pooled and in every seed. The arbiter's silent_C ratio to A alone
(1.024) is the same value that failed K3 (≤ 1.02) in REPORT_ARBITER.md. It is not a criterion here.

## The ladder per condition

RMSE is over frames 10–39 in A's view, pooled over 900 trials. Edge pixels lie within 2 px (Chebyshev) of a true depth edge;
all other pixels are interior. The onset leak is the RMSE over the first 3 fault frames (10–12).

### Ladder: RMSE, frames 10-39 (m), pooled

| arm | healthy | silent_A | sun_A | silent_B | silent_C | two_faults | intermittent_A | recovery | pooled faulted |
|---|---|---|---|---|---|---|---|---|---|
| arbiter | 0.0210 | 0.1528 | 0.1012 | 0.0212 | 0.0215 | 0.0982 | 0.1250 | 0.1195 | 0.1028 |
| oracle-region | 0.0210 | 0.1505 | 0.0997 | 0.0210 | 0.0210 | 0.0964 | 0.1217 | 0.1174 | 0.1010 |
| oracle-pixel | 0.0210 | 0.1505 | 0.0997 | 0.0210 | 0.0210 | 0.0957 | 0.1217 | 0.1174 | 0.1009 |
| oracle-pixel-truew | 0.0210 | 0.1428 | 0.0951 | 0.0210 | 0.0210 | 0.0902 | 0.1131 | 0.1110 | 0.0953 |
| error-oracle | 0.0156 | 0.1317 | 0.0853 | 0.0169 | 0.0175 | 0.0856 | 0.1044 | 0.1009 | 0.0875 |
| A-only | 0.0210 | 0.2933 | 0.1870 | 0.0210 | 0.0210 | 0.1962 | 0.2269 | 0.2181 | 0.1925 |
| tc-always | 0.0220 | 0.1512 | 0.1004 | 0.0246 | 0.0257 | 0.0972 | 0.1240 | 0.1181 | 0.1021 |

### Ladder: RMSE within 2 px of a true depth edge (m), pooled

| arm | healthy | silent_A | sun_A | silent_B | silent_C | two_faults | intermittent_A | recovery | pooled faulted |
|---|---|---|---|---|---|---|---|---|---|
| arbiter | 0.0321 | 0.2754 | 0.1936 | 0.0328 | 0.0337 | 0.1561 | 0.2262 | 0.2175 | 0.1846 |
| oracle-region | 0.0321 | 0.2715 | 0.1904 | 0.0321 | 0.0321 | 0.1527 | 0.2195 | 0.2139 | 0.1810 |
| oracle-pixel | 0.0321 | 0.2715 | 0.1904 | 0.0321 | 0.0321 | 0.1504 | 0.2195 | 0.2139 | 0.1807 |
| oracle-pixel-truew | 0.0321 | 0.2682 | 0.1891 | 0.0321 | 0.0321 | 0.1479 | 0.2135 | 0.2104 | 0.1779 |
| error-oracle | 0.0238 | 0.2330 | 0.1629 | 0.0250 | 0.0253 | 0.1292 | 0.1865 | 0.1805 | 0.1541 |
| A-only | 0.0321 | 0.3849 | 0.2624 | 0.0321 | 0.0321 | 0.2198 | 0.3099 | 0.2996 | 0.2544 |
| tc-always | 0.0320 | 0.2731 | 0.1918 | 0.0352 | 0.0377 | 0.1542 | 0.2250 | 0.2155 | 0.1832 |

### Ladder: RMSE of interior pixels (m), pooled

| arm | healthy | silent_A | sun_A | silent_B | silent_C | two_faults | intermittent_A | recovery | pooled faulted |
|---|---|---|---|---|---|---|---|---|---|
| arbiter | 0.0170 | 0.1002 | 0.0578 | 0.0171 | 0.0171 | 0.0768 | 0.0813 | 0.0768 | 0.0680 |
| oracle-region | 0.0170 | 0.0986 | 0.0571 | 0.0170 | 0.0170 | 0.0758 | 0.0798 | 0.0754 | 0.0669 |
| oracle-pixel | 0.0170 | 0.0986 | 0.0571 | 0.0170 | 0.0170 | 0.0758 | 0.0798 | 0.0754 | 0.0669 |
| oracle-pixel-truew | 0.0170 | 0.0855 | 0.0475 | 0.0170 | 0.0170 | 0.0682 | 0.0670 | 0.0649 | 0.0580 |
| error-oracle | 0.0128 | 0.0893 | 0.0489 | 0.0142 | 0.0148 | 0.0704 | 0.0696 | 0.0672 | 0.0599 |
| A-only | 0.0170 | 0.2651 | 0.1624 | 0.0170 | 0.0170 | 0.1897 | 0.2004 | 0.1920 | 0.1733 |
| tc-always | 0.0186 | 0.0987 | 0.0575 | 0.0210 | 0.0216 | 0.0763 | 0.0802 | 0.0756 | 0.0675 |

### Ladder: onset leak: RMSE over the first 3 fault frames (m), pooled

| arm | healthy | silent_A | sun_A | silent_B | silent_C | two_faults | intermittent_A | recovery | pooled faulted |
|---|---|---|---|---|---|---|---|---|---|
| arbiter | 0.0235 | 0.2363 | 0.1451 | 0.0254 | 0.0276 | 0.1595 | 0.2363 | 0.2363 | 0.1754 |
| oracle-region | 0.0235 | 0.2311 | 0.1404 | 0.0235 | 0.0235 | 0.1546 | 0.2311 | 0.2311 | 0.1711 |
| oracle-pixel | 0.0235 | 0.2311 | 0.1404 | 0.0235 | 0.0235 | 0.1540 | 0.2311 | 0.2311 | 0.1710 |
| oracle-pixel-truew | 0.0235 | 0.2128 | 0.1332 | 0.0235 | 0.0235 | 0.1403 | 0.2128 | 0.2128 | 0.1578 |
| error-oracle | 0.0181 | 0.1961 | 0.1148 | 0.0199 | 0.0203 | 0.1343 | 0.1961 | 0.1961 | 0.1451 |
| A-only | 0.0235 | 0.3963 | 0.2251 | 0.0235 | 0.0235 | 0.2784 | 0.3963 | 0.3963 | 0.2929 |
| tc-always | 0.0254 | 0.2311 | 0.1407 | 0.0323 | 0.0364 | 0.1554 | 0.2311 | 0.2311 | 0.1718 |

### Context: ratios to A-only and to always-on TC (pooled)

| arm | healthy / A-only | silent_A / A-only | sun_A / A-only | silent_B / A-only | silent_C / A-only | two_faults / A-only | intermittent_A / A-only | recovery / A-only |
|---|---|---|---|---|---|---|---|---|
| arbiter | 1.000 | 0.521 | 0.541 | 1.010 | 1.024 | 0.500 | 0.551 | 0.548 |
| oracle-region | 1.000 | 0.513 | 0.533 | 1.000 | 1.000 | 0.492 | 0.537 | 0.538 |
| oracle-pixel | 1.000 | 0.513 | 0.533 | 1.000 | 1.000 | 0.488 | 0.537 | 0.538 |
| oracle-pixel-truew | 1.000 | 0.487 | 0.508 | 1.000 | 1.000 | 0.460 | 0.499 | 0.509 |
| error-oracle | 0.745 | 0.449 | 0.456 | 0.807 | 0.833 | 0.436 | 0.460 | 0.463 |
| A-only | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| tc-always | 1.047 | 0.515 | 0.537 | 1.171 | 1.225 | 0.495 | 0.546 | 0.542 |

## The four gaps

### Gaps (all pixels; paired bootstrap 95% CI)

| gap | healthy | silent_A | sun_A | silent_B | silent_C | two_faults | intermittent_A | recovery | pooled faulted |
|---|---|---|---|---|---|---|---|---|---|
| G1-fault-finding (arbiter / oracle-region) | 1.000 (1.000-1.000) | 1.015 (1.014-1.016) | 1.016 (1.015-1.017) | 1.010 (1.008-1.013) | 1.024 (1.020-1.027) | 1.018 (1.017-1.019) | 1.027 (1.026-1.028) | 1.018 (1.017-1.019) | 1.018 (1.018-1.019) |
| G2-region (oracle-region / oracle-pixel) | 1.000 (1.000-1.000) | 1.000 (1.000-1.000) | 1.000 (1.000-1.000) | 1.000 (1.000-1.000) | 1.000 (1.000-1.000) | 1.008 (1.008-1.008) | 1.000 (1.000-1.000) | 1.000 (1.000-1.000) | 1.001 (1.001-1.001) |
| G3-weighting (oracle-pixel / oracle-pixel-truew) | 1.000 (1.000-1.000) | 1.054 (1.052-1.058) | 1.048 (1.046-1.052) | 1.000 (1.000-1.000) | 1.000 (1.000-1.000) | 1.061 (1.058-1.064) | 1.076 (1.073-1.080) | 1.058 (1.055-1.061) | 1.059 (1.057-1.060) |
| G4-floor (oracle-pixel-truew / error-oracle) | 1.342 (1.339-1.345) | 1.084 (1.079-1.089) | 1.114 (1.109-1.120) | 1.239 (1.237-1.242) | 1.201 (1.198-1.204) | 1.054 (1.049-1.058) | 1.083 (1.078-1.088) | 1.100 (1.094-1.105) | 1.089 (1.086-1.091) |

### Gaps (edge pixels; paired bootstrap 95% CI)

| gap | healthy | silent_A | sun_A | silent_B | silent_C | two_faults | intermittent_A | recovery | pooled faulted |
|---|---|---|---|---|---|---|---|---|---|
| G1-fault-finding (arbiter / oracle-region) | 1.000 (1.000-1.000) | 1.014 (1.014-1.015) | 1.017 (1.016-1.018) | 1.021 (1.016-1.027) | 1.049 (1.041-1.057) | 1.023 (1.021-1.024) | 1.031 (1.030-1.032) | 1.017 (1.016-1.018) | 1.020 (1.019-1.020) |
| G2-region (oracle-region / oracle-pixel) | 1.000 (1.000-1.000) | 1.000 (1.000-1.000) | 1.000 (1.000-1.000) | 1.000 (1.000-1.000) | 1.000 (1.000-1.000) | 1.015 (1.015-1.016) | 1.000 (1.000-1.000) | 1.000 (1.000-1.000) | 1.002 (1.001-1.002) |
| G3-weighting (oracle-pixel / oracle-pixel-truew) | 1.000 (1.000-1.000) | 1.012 (1.009-1.016) | 1.007 (1.004-1.010) | 1.000 (1.000-1.000) | 1.000 (1.000-1.000) | 1.017 (1.013-1.021) | 1.028 (1.025-1.032) | 1.017 (1.013-1.021) | 1.016 (1.014-1.018) |
| G4-floor (oracle-pixel-truew / error-oracle) | 1.349 (1.346-1.352) | 1.151 (1.143-1.158) | 1.161 (1.154-1.167) | 1.287 (1.284-1.290) | 1.270 (1.266-1.272) | 1.145 (1.136-1.153) | 1.145 (1.137-1.151) | 1.166 (1.157-1.174) | 1.155 (1.151-1.158) |

### Gaps (interior pixels; paired bootstrap 95% CI)

| gap | healthy | silent_A | sun_A | silent_B | silent_C | two_faults | intermittent_A | recovery | pooled faulted |
|---|---|---|---|---|---|---|---|---|---|
| G1-fault-finding (arbiter / oracle-region) | 1.000 (1.000-1.000) | 1.016 (1.015-1.017) | 1.013 (1.011-1.014) | 1.000 (1.000-1.001) | 1.000 (1.000-1.001) | 1.013 (1.011-1.015) | 1.019 (1.018-1.021) | 1.019 (1.017-1.021) | 1.016 (1.015-1.017) |
| G2-region (oracle-region / oracle-pixel) | 1.000 (1.000-1.000) | 1.000 (1.000-1.000) | 1.000 (1.000-1.000) | 1.000 (1.000-1.000) | 1.000 (1.000-1.000) | 1.001 (1.001-1.001) | 1.000 (1.000-1.000) | 1.000 (1.000-1.000) | 1.000 (1.000-1.000) |
| G3-weighting (oracle-pixel / oracle-pixel-truew) | 1.000 (1.000-1.000) | 1.153 (1.149-1.156) | 1.201 (1.197-1.206) | 1.000 (1.000-1.000) | 1.000 (1.000-1.000) | 1.111 (1.108-1.114) | 1.192 (1.187-1.197) | 1.161 (1.156-1.165) | 1.155 (1.153-1.157) |
| G4-floor (oracle-pixel-truew / error-oracle) | 1.336 (1.333-1.339) | 0.958 (0.956-0.960) | 0.972 (0.970-0.974) | 1.201 (1.198-1.204) | 1.148 (1.145-1.151) | 0.969 (0.968-0.971) | 0.962 (0.960-0.963) | 0.967 (0.965-0.968) | 0.968 (0.967-0.969) |

### Gaps per seed (pooled faulted, all pixels)

| seed | G1-fault-finding | G2-region | G3-weighting | G4-floor |
|---|---|---|---|---|
| 20263201 | 1.023 | 1.001 | 1.097 | 1.092 |
| 20263202 | 1.017 | 1.001 | 1.048 | 1.098 |
| 20263203 | 1.015 | 1.001 | 1.035 | 1.077 |

G1 reading: fault-finding essentially solved (G1 <= 1.05 in every faulted condition): **yes** (max 1.027, in intermittent_A)

## Edge vs interior

The split shows where G3 and G4 come from (pooled faulted; per-condition values above):

| gap | all pixels | edge (≤ 2 px) | interior |
|---|---|---|---|
| G1 fault-finding | 1.018 (1.018–1.019) | 1.020 (1.019–1.020) | 1.016 (1.015–1.017) |
| G2 region | 1.001 (1.001–1.001) | 1.002 (1.001–1.002) | 1.000 (1.000–1.000) |
| G3 weighting | 1.059 (1.057–1.060) | 1.016 (1.014–1.018) | 1.155 (1.153–1.157) |
| G4 floor | 1.089 (1.086–1.091) | 1.155 (1.151–1.158) | 0.968 (0.967–0.969) |

- **G3 (weighting) is an interior effect.** On interior pixels, TC-estimated weights cost 11–20% under A faults compared with true
  weights. At edges they cost 1–3%, because misalignment dominates there and true noise weights do not model it.
- **Under A faults, G4 (floor) is an edge effect.** At edges the error oracle is 1.145–1.166× better than true-noise weights. In the
  interior, true-noise weights *beat* the error oracle in every A-faulted condition (G4 0.958–0.972): with no misalignment, weights
  from the true model beat weights estimated from a noisy EWMA of squared error.
- **Where A is healthy, G4 is large on all pixels:** healthy 1.342, silent_B 1.239 and silent_C 1.201, edge and interior alike.
  There the ladder rungs use A alone, while the error oracle fuses all three cameras. This part of G4 is the value of fusing
  healthy cameras, which no switch rule that only leaves A can capture. Estimated TC weights do not capture it either:
  tc-always is 1.047× A alone on healthy frames, 1.171× on silent_B and 1.225× on silent_C.

## Other measurements

**Switched fraction of A's truly faulted pixels:** arbiter 0.990–0.994; both switch oracles 1.000 by construction. Arbiter false
switches on healthy frames: 0.00036 of region-frames.

**Onset leak (pooled faulted, first 3 fault frames):**

| arbiter | oracle-region | oracle-pixel | oracle-pixel-truew | error-oracle | A-only | tc-always |
|---|---|---|---|---|---|---|
| 0.1754 m | 0.1711 m | 0.1710 m | 0.1578 m | 0.1451 m | 0.2929 m | 0.1718 m |

The arbiter and the region oracle differ only in the switch decision. So the arbiter's extra onset error (0.1754 against 0.1711 m)
is the cost of detecting the fault from the data rather than knowing it.

**CNN use:** tiles per frame are 26.4–29.5 for every fused arm and 25.6–27.7 for the error oracle. A alone under A faults uses up to
38.4.

## Every loss and tie

- **Arbiter vs always-on TC.** Pooled faulted RMSE is 0.1028 m for the arbiter against 0.1021 m for tc-always (point estimates;
  this comparison is not a pre-registered reading). Always-on TC is lower in every A-faulted condition: silent_A 0.1512 vs
  0.1528, sun_A 0.1004 vs 0.1012, two_faults 0.0972 vs 0.0982, intermittent_A 0.1240 vs 0.1250, recovery 0.1181 vs 0.1195.
  The arbiter is lower on healthy (0.0210 vs 0.0220), silent_B (0.0212 vs 0.0246) and silent_C (0.0215 vs 0.0257).
- **Arbiter vs A alone when A is healthy:** 1.010 in silent_B and 1.024 in silent_C (false switches). At edges, G1 in silent_C
  is 1.049, the largest G1 in any cell.
- **Ties:**
  - G2 is 1.000 in 7 of 8 conditions. It is above 1 only in two_faults: 1.008 overall, 1.015 at edges.
  - G1, G2 and G3 are 1.000 on healthy frames, and G2 and G3 are 1.000 in silent_B and silent_C, where the oracle rungs never
    switch.
  - The four lower rungs all equal A alone on healthy frames (0.0210 m).
- **Per seed:** in seeds 20263202 and 20263203 the order is G4 > G3 > G1 > G2, as pooled. In seed 20263201, G3 (1.097) is
  *larger* than G4 (1.092), so the pooled ranking of the two largest gaps does not hold in every seed.

## Conclusion

The arbiter is 1.175× the unrealizable error-oracle floor on pooled faulted RMSE (0.1028 against 0.0875 m; 1.018 × 1.001 ×
1.059 × 1.089).

- **Fault-finding is essentially solved** under the pre-registered reading. G1 is ≤ 1.05 in every faulted condition, at most
  1.027 (intermittent_A), and 1.018 pooled. The arbiter switches 99% of A's faulted pixels. What remains is the onset delay and
  false switches when B or C is faulted.
- **Deciding per 8×8 region instead of per pixel costs almost nothing:** G2 is 1.001, and 1.008 in two_faults.
- **The largest remaining gap is G4, the floor gap (1.089 pooled faulted, CI 1.086–1.091).** It has two parts:
  - When A is faulted, it is error at depth edges (edge G4 1.145–1.166; interior below 1), i.e. reprojection misalignment of B and
    C into A's view.
  - When A is healthy, it is the unused value of fusing the healthy cameras (1.20–1.34). Estimated TC weights cannot capture that
    value (always-on TC is worse than A alone there).
- **The next gap is G3, weighting (1.059; interior 1.155).** With the switch fixed at the truth, TC's estimated weights cost 5–8%
  against true noise weights under A faults, mostly on interior pixels. In one seed of three, G3 is the larger gap.

Stopped here, as instructed.
