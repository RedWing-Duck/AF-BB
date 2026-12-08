# Fault-management cycle vs arbiter (criteria 8e4f8a9, code 47c8bb2, calibration code 8e4f8a9, 900 trials per condition pooled over 3 seeds)

Regression check (arbiter arm identical to the arbiter confirmation, shared conditions): 18 / 18 files

## Criteria (pooled)

| id | result | detail |
|---|---|---|
| F1-rmse | FAIL | silent_A: fdi/arbiter 1.061 (95% CI 1.058-1.063) <= 1.0<br>sun_A: fdi/arbiter 1.056 (95% CI 1.054-1.059) <= 1.0<br>silent_B: fdi/arbiter 1.172 (95% CI 1.161-1.184) <= 1.0<br>silent_C: fdi/arbiter 1.288 (95% CI 1.270-1.307) <= 1.0<br>two_faults: fdi/arbiter 1.081 (95% CI 1.076-1.085) <= 1.0<br>double_same_region: fdi/arbiter 0.992 (95% CI 0.992-0.993) <= 1.0<br>intermittent_A: fdi/arbiter 1.131 (95% CI 1.125-1.136) <= 1.0<br>recovery: fdi/arbiter 1.097 (95% CI 1.092-1.102) <= 1.0<br>healthy: fdi/arbiter 1.031 (95% CI 1.025-1.039) <= 1.02 |
| F2-false-exclusions | FAIL | healthy: 52398 / 1728000 region-frames excluded = 0.03032 (95% CI 0.03007-0.03058) <= 0.01 |
| F3-flag | FAIL | double_same_region: flagged 207091 / 323999 affected region-frames = 0.6392 (95% CI 0.6375-0.6408) >= 0.9<br>healthy: flag false positives 102 / 1728000 = 0.00006 <= 0.01<br>silent_A: flag false positives 135452 / 1728000 = 0.07839 <= 0.01<br>sun_A: flag false positives 44929 / 1728000 = 0.02600 <= 0.01<br>silent_B: flag false positives 1234 / 1728000 = 0.00071 <= 0.01<br>silent_C: flag false positives 3589 / 1728000 = 0.00208 <= 0.01<br>two_faults: flag false positives 73888 / 1728000 = 0.04276 <= 0.01<br>intermittent_A: flag false positives 64136 / 1728000 = 0.03712 <= 0.01<br>recovery: flag false positives 68665 / 1728000 = 0.03974 <= 0.01 |
| F4-recovery | FAIL | recovery: A readmitted in every region within 15 frames of the fault ending in 840 / 900 trials = 0.9333 (95% CI 0.9151-0.9479) >= 0.95; not readmitted by frame 39 in 30 |
| F5-intermittent | FAIL | intermittent_A: fdi/arbiter 1.131 (95% CI 1.125-1.136) <= 1.0 |

## Per seed

| seed | F1-rmse | F2-false-exclusions | F3-flag | F4-recovery | F5-intermittent |
|---|---|---|---|---|---|
| 20263001 / 20263101 | FAIL | FAIL | FAIL | FAIL | FAIL |
| 20263002 / 20263102 | FAIL | FAIL | FAIL | FAIL | FAIL |
| 20263003 / 20263103 | FAIL | FAIL | FAIL | FAIL | FAIL |

## Per-seed detail

- **20263001:** F1-rmse: silent_A: fdi/arbiter 1.054 (95% CI 1.049-1.060) <= 1.0 | sun_A: fdi/arbiter 1.041 (95% CI 1.036-1.045) <= 1.0 | silent_B: fdi/arbiter 1.206 (95% CI 1.190-1.221) <= 1.0 | silent_C: fdi/arbiter 1.348 (95% CI 1.317-1.381) <= 1.0 | two_faults: fdi/arbiter 1.086 (95% CI 1.078-1.093) <= 1.0 | double_same_region: fdi/arbiter 0.997 (95% CI 0.996-0.999) <= 1.0 | intermittent_A: fdi/arbiter 1.109 (95% CI 1.099-1.119) <= 1.0 | recovery: fdi/arbiter 1.088 (95% CI 1.079-1.098) <= 1.0 | healthy: fdi/arbiter 1.027 (95% CI 1.019-1.037) <= 1.02; F2-false-exclusions: healthy: 15995 / 576000 region-frames excluded = 0.02777 (95% CI 0.02735-0.02820) <= 0.01; F3-flag: double_same_region: flagged 69456 / 108000 affected region-frames = 0.6431 (95% CI 0.6402-0.6460) >= 0.9 | healthy: flag false positives 3 / 576000 = 0.00001 <= 0.01 | silent_A: flag false positives 44537 / 576000 = 0.07732 <= 0.01 | sun_A: flag false positives 14568 / 576000 = 0.02529 <= 0.01 | silent_B: flag false positives 331 / 576000 = 0.00057 <= 0.01 | silent_C: flag false positives 1045 / 576000 = 0.00181 <= 0.01 | two_faults: flag false positives 24521 / 576000 = 0.04257 <= 0.01 | intermittent_A: flag false positives 21467 / 576000 = 0.03727 <= 0.01 | recovery: flag false positives 22664 / 576000 = 0.03935 <= 0.01; F4-recovery: recovery: A readmitted in every region within 15 frames of the fault ending in 279 / 300 trials = 0.9300 (95% CI 0.8954-0.9538) >= 0.95; not readmitted by frame 39 in 10; F5-intermittent: intermittent_A: fdi/arbiter 1.109 (95% CI 1.099-1.119) <= 1.0
- **20263002:** F1-rmse: silent_A: fdi/arbiter 1.074 (95% CI 1.069-1.078) <= 1.0 | sun_A: fdi/arbiter 1.070 (95% CI 1.066-1.074) <= 1.0 | silent_B: fdi/arbiter 1.259 (95% CI 1.244-1.272) <= 1.0 | silent_C: fdi/arbiter 1.331 (95% CI 1.304-1.359) <= 1.0 | two_faults: fdi/arbiter 1.095 (95% CI 1.087-1.102) <= 1.0 | double_same_region: fdi/arbiter 0.994 (95% CI 0.993-0.995) <= 1.0 | intermittent_A: fdi/arbiter 1.152 (95% CI 1.143-1.160) <= 1.0 | recovery: fdi/arbiter 1.110 (95% CI 1.102-1.117) <= 1.0 | healthy: fdi/arbiter 1.025 (95% CI 1.016-1.034) <= 1.02; F2-false-exclusions: healthy: 18194 / 576000 region-frames excluded = 0.03159 (95% CI 0.03114-0.03204) <= 0.01; F3-flag: double_same_region: flagged 68651 / 108000 affected region-frames = 0.6357 (95% CI 0.6328-0.6385) >= 0.9 | healthy: flag false positives 47 / 576000 = 0.00008 <= 0.01 | silent_A: flag false positives 45718 / 576000 = 0.07937 <= 0.01 | sun_A: flag false positives 15166 / 576000 = 0.02633 <= 0.01 | silent_B: flag false positives 491 / 576000 = 0.00085 <= 0.01 | silent_C: flag false positives 1331 / 576000 = 0.00231 <= 0.01 | two_faults: flag false positives 24851 / 576000 = 0.04314 <= 0.01 | intermittent_A: flag false positives 21383 / 576000 = 0.03712 <= 0.01 | recovery: flag false positives 23196 / 576000 = 0.04027 <= 0.01; F4-recovery: recovery: A readmitted in every region within 15 frames of the fault ending in 279 / 300 trials = 0.9300 (95% CI 0.8954-0.9538) >= 0.95; not readmitted by frame 39 in 9; F5-intermittent: intermittent_A: fdi/arbiter 1.152 (95% CI 1.143-1.160) <= 1.0
- **20263003:** F1-rmse: silent_A: fdi/arbiter 1.054 (95% CI 1.049-1.059) <= 1.0 | sun_A: fdi/arbiter 1.057 (95% CI 1.052-1.062) <= 1.0 | silent_B: fdi/arbiter 1.086 (95% CI 1.066-1.111) <= 1.0 | silent_C: fdi/arbiter 1.213 (95% CI 1.180-1.249) <= 1.0 | two_faults: fdi/arbiter 1.063 (95% CI 1.056-1.071) <= 1.0 | double_same_region: fdi/arbiter 0.987 (95% CI 0.986-0.988) <= 1.0 | intermittent_A: fdi/arbiter 1.129 (95% CI 1.121-1.139) <= 1.0 | recovery: fdi/arbiter 1.092 (95% CI 1.084-1.101) <= 1.0 | healthy: fdi/arbiter 1.039 (95% CI 1.027-1.053) <= 1.02; F2-false-exclusions: healthy: 18209 / 576000 region-frames excluded = 0.03161 (95% CI 0.03116-0.03207) <= 0.01; F3-flag: double_same_region: flagged 68984 / 107999 affected region-frames = 0.6387 (95% CI 0.6359-0.6416) >= 0.9 | healthy: flag false positives 52 / 576000 = 0.00009 <= 0.01 | silent_A: flag false positives 45197 / 576000 = 0.07847 <= 0.01 | sun_A: flag false positives 15195 / 576000 = 0.02638 <= 0.01 | silent_B: flag false positives 412 / 576000 = 0.00072 <= 0.01 | silent_C: flag false positives 1213 / 576000 = 0.00211 <= 0.01 | two_faults: flag false positives 24516 / 576000 = 0.04256 <= 0.01 | intermittent_A: flag false positives 21286 / 576000 = 0.03695 <= 0.01 | recovery: flag false positives 22805 / 576000 = 0.03959 <= 0.01; F4-recovery: recovery: A readmitted in every region within 15 frames of the fault ending in 282 / 300 trials = 0.9400 (95% CI 0.9072-0.9617) >= 0.95; not readmitted by frame 39 in 11; F5-intermittent: intermittent_A: fdi/arbiter 1.129 (95% CI 1.121-1.139) <= 1.0

## RMSE by condition, frames 10-39 (m), pooled

| condition | arbiter | fdi | fdi / arbiter (95% CI) | arbiter edge | fdi edge | edge ratio | arbiter interior | fdi interior | interior ratio |
|---|---|---|---|---|---|---|---|---|---|
| healthy | 0.0210 | 0.0217 | 1.031 (1.025-1.039) | 0.0295 | 0.0316 | 1.071 (1.056-1.087) | 0.0182 | 0.0182 | 1.003 (1.003-1.004) |
| silent_A | 0.1605 | 0.1702 | 1.061 (1.058-1.063) | 0.2865 | 0.3180 | 1.110 (1.106-1.114) | 0.1053 | 0.1010 | 0.958 (0.957-0.960) |
| sun_A | 0.1057 | 0.1116 | 1.056 (1.054-1.059) | 0.2008 | 0.2189 | 1.090 (1.087-1.094) | 0.0598 | 0.0568 | 0.949 (0.947-0.951) |
| silent_B | 0.0211 | 0.0247 | 1.172 (1.161-1.184) | 0.0298 | 0.0358 | 1.201 (1.182-1.222) | 0.0182 | 0.0209 | 1.152 (1.142-1.163) |
| silent_C | 0.0214 | 0.0276 | 1.288 (1.270-1.307) | 0.0309 | 0.0413 | 1.338 (1.308-1.367) | 0.0182 | 0.0228 | 1.250 (1.235-1.265) |
| two_faults | 0.1036 | 0.1120 | 1.081 (1.076-1.085) | 0.1632 | 0.1916 | 1.174 (1.167-1.181) | 0.0812 | 0.0790 | 0.973 (0.971-0.975) |
| double_same_region | 0.1987 | 0.1972 | 0.992 (0.992-0.993) | 0.2208 | 0.2241 | 1.015 (1.013-1.016) | 0.1926 | 0.1896 | 0.985 (0.984-0.985) |
| intermittent_A | 0.1296 | 0.1465 | 1.131 (1.125-1.136) | 0.2335 | 0.2807 | 1.202 (1.195-1.209) | 0.0835 | 0.0809 | 0.968 (0.967-0.970) |
| recovery | 0.1251 | 0.1372 | 1.097 (1.092-1.102) | 0.2258 | 0.2605 | 1.153 (1.147-1.159) | 0.0803 | 0.0779 | 0.971 (0.969-0.973) |

## Isolation during faults (region-frames where exactly one camera is faulted; pooled)

| condition | camera | region-frames | fdi excluded that camera | arbiter switched (A only) |
|---|---|---|---|---|
| silent_A | A | 864000 | 0.9892 | 0.9892 |
| sun_A | A | 432000 | 0.9862 | 0.9864 |
| silent_B | B | 864000 | 0.8643 | - |
| silent_C | C | 864000 | 0.8833 | - |
| two_faults | A | 323231 | 0.9880 | 0.9921 |
| two_faults | B | 455913 | 0.7757 | - |
| double_same_region | A | 1 | 1.0000 | 0.0000 |
| intermittent_A | A | 491568 | 0.9813 | 0.9868 |
| recovery | A | 432000 | 0.9785 | 0.9867 |
| double_same_region | A and B | 323999 | excluded A or B 0.3335 | 0.2110 |

## Timing (frames; per trial, pooled)

| condition | frames to isolate: fdi median / 90th pct / never | arbiter (A faults) | frames to readmit after the fault ends: fdi median / 90th pct / not by frame 39 | arbiter (switch back) |
|---|---|---|---|---|
| silent_A | 0 / 0 / 0 | 0 / 0 / 0 | - / - / 900 (of 10 frames after) | 4 / 5 / 0 |
| sun_A | 0 / 0 / 0 | 0 / 0 / 0 | - / - / 900 (of 10 frames after) | 4 / 5 / 0 |
| silent_B | 2 / 3 / 0 | - | - / - / 900 (of 10 frames after) | - |
| silent_C | 2 / 2 / 0 | - | - / - / 900 (of 10 frames after) | - |
| intermittent_A | 0 / 0 / 0 | 0 / 0 / 0 | 9 / 9 / 775 (of 10 frames after) | 3 / 4 / 0 |
| recovery | 0 / 0 / 0 | 0 / 0 / 0 | 13 / 15 / 30 (of 20 frames after) | 4 / 5 / 0 |

## Exclusions, switches and flags (share of region-frames, all frames; pooled)

| condition | fdi excluded (A / B / C) | arbiter switched | fdi flagged |
|---|---|---|---|
| healthy | 0.0033 / 0.0190 / 0.0081 | 0.0005 | 0.00006 |
| silent_A | 0.7456 / 0.0171 / 0.0068 | 0.5642 | 0.07839 |
| sun_A | 0.3741 / 0.0174 / 0.0074 | 0.2850 | 0.02600 |
| silent_B | 0.0033 / 0.6889 / 0.0068 | 0.0005 | 0.00071 |
| silent_C | 0.0057 / 0.0171 / 0.6946 | 0.0010 | 0.00208 |
| two_faults | 0.2812 / 0.3342 / 0.0069 | 0.2083 | 0.04276 |
| double_same_region | 0.0955 / 0.0189 / 0.1271 | 0.0427 | 0.12426 |
| intermittent_A | 0.7220 / 0.0171 / 0.0069 | 0.4365 | 0.03712 |
| recovery | 0.5404 / 0.0172 / 0.0069 | 0.3159 | 0.03974 |

## Compute

Estimated FLOPs per frame of the checks: arbiter 84,480; fdi-cycle 85,632 (shared TC estimator 47,520; one CNN tile 1,410,048).

CNN tiles per frame (change-triggered, mean over frames 0-39): healthy arbiter 27.35 / fdi 27.36; silent_A arbiter 29.57 / fdi 29.68; sun_A arbiter 28.40 / fdi 28.42; silent_B arbiter 27.35 / fdi 27.24; silent_C arbiter 27.35 / fdi 27.33; two_faults arbiter 28.32 / fdi 28.37; double_same_region arbiter 31.48 / fdi 31.03; intermittent_A arbiter 28.74 / fdi 29.20; recovery arbiter 28.66 / fdi 28.98

Wall-clock (us per frame per trial, numpy, secondary): tc 98, arbiter 81, fdi 761

## Calibration (healthy static, seed 31, 200 trials)

k_arb 0.8678; k_bc 2.903; tau_pair ab 4.708, ac 4.999, bc 5.616; tau_d 0.0425 m
