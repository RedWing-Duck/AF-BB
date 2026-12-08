# Phase C2 first-pass results (criteria ef72b27, code 558317f, 300 trials per condition)

## Pre-registered criteria

| id | result | detail |
|---|---|---|
| G1-healthy | FAIL | N=4: RMSE dt-reuse-N4/always-on 5.528 (95% CI 5.484-5.571) <= 1.05; CNN evaluations 12.03 / 48 = 0.251 <= 0.4 -> misses<br>N=8: RMSE dt-reuse-N8/always-on 6.601 (95% CI 6.550-6.652) <= 1.05; CNN evaluations 6.04 / 48 = 0.126 <= 0.4 -> misses<br>N=16: RMSE dt-reuse-N16/always-on 7.406 (95% CI 7.351-7.462) <= 1.05; CNN evaluations 3.63 / 48 = 0.076 <= 0.4 -> misses |
| G2-vs-keyframe-reuse | FAIL | healthy_static, N=4: dt-reuse-N4/keyframe-N4 1.001 (95% CI 1.000-1.002) <= 1.0<br>healthy_static, N=8: dt-reuse-N8/keyframe-N8 1.002 (95% CI 1.001-1.002) <= 1.0<br>healthy_static, N=16: dt-reuse-N16/keyframe-N16 1.001 (95% CI 1.000-1.002) <= 1.0<br>chair_moving, N=4: dt-reuse-N4/keyframe-N4 0.760 (95% CI 0.757-0.763) <= 1.0<br>chair_moving, N=8: dt-reuse-N8/keyframe-N8 0.839 (95% CI 0.832-0.845) <= 1.0<br>chair_moving, N=16: dt-reuse-N16/keyframe-N16 0.890 (95% CI 0.874-0.905) <= 1.0<br>silent_A, N=4: dt-reuse-N4/keyframe-N4 0.893 (95% CI 0.889-0.896) <= 1.0<br>silent_A, N=8: dt-reuse-N8/keyframe-N8 0.878 (95% CI 0.874-0.883) <= 1.0<br>silent_A, N=16: dt-reuse-N16/keyframe-N16 0.809 (95% CI 0.804-0.813) <= 1.0<br>silent_B, N=4: dt-reuse-N4/keyframe-N4 0.789 (95% CI 0.783-0.795) <= 1.0<br>silent_B, N=8: dt-reuse-N8/keyframe-N8 0.759 (95% CI 0.754-0.765) <= 1.0<br>silent_B, N=16: dt-reuse-N16/keyframe-N16 0.758 (95% CI 0.752-0.764) <= 1.0<br>sun_A, N=4: dt-reuse-N4/keyframe-N4 0.901 (95% CI 0.898-0.904) <= 1.0<br>sun_A, N=8: dt-reuse-N8/keyframe-N8 0.890 (95% CI 0.886-0.894) <= 1.0<br>sun_A, N=16: dt-reuse-N16/keyframe-N16 0.838 (95% CI 0.834-0.843) <= 1.0<br>silent_A_chair_moving, N=4: dt-reuse-N4/keyframe-N4 0.557 (95% CI 0.544-0.571) <= 1.0<br>silent_A_chair_moving, N=8: dt-reuse-N8/keyframe-N8 0.483 (95% CI 0.474-0.494) <= 1.0<br>silent_A_chair_moving, N=16: dt-reuse-N16/keyframe-N16 0.463 (95% CI 0.457-0.469) <= 1.0 |
| G3-faults | FAIL | silent_A, N=4: dt-reuse-N4/always-on 1.059 (95% CI 1.057-1.061) <= 1.05<br>silent_A, N=8: dt-reuse-N8/always-on 1.086 (95% CI 1.083-1.089) <= 1.05<br>silent_A, N=16: dt-reuse-N16/always-on 1.099 (95% CI 1.096-1.103) <= 1.05<br>silent_B, N=4: dt-reuse-N4/always-on 4.353 (95% CI 4.313-4.396) <= 1.05<br>silent_B, N=8: dt-reuse-N8/always-on 5.001 (95% CI 4.959-5.048) <= 1.05<br>silent_B, N=16: dt-reuse-N16/always-on 5.598 (95% CI 5.553-5.650) <= 1.05<br>sun_A, N=4: dt-reuse-N4/always-on 1.274 (95% CI 1.269-1.280) <= 1.05<br>sun_A, N=8: dt-reuse-N8/always-on 1.381 (95% CI 1.375-1.389) <= 1.05<br>sun_A, N=16: dt-reuse-N16/always-on 1.425 (95% CI 1.417-1.432) <= 1.05<br>silent_A_chair_moving, N=4: dt-reuse-N4/always-on 1.204 (95% CI 1.194-1.214) <= 1.05<br>silent_A_chair_moving, N=8: dt-reuse-N8/always-on 1.331 (95% CI 1.312-1.350) <= 1.05<br>silent_A_chair_moving, N=16: dt-reuse-N16/always-on 1.356 (95% CI 1.336-1.375) <= 1.05 |
| G4-arbiter | PASS | healthy_static: always-on (arbiter)/always-on-A 1.000 (95% CI 1.000-1.000) <= 1.02<br>silent_A: always-on (arbiter)/always-on-A 0.464 (95% CI 0.463-0.465) <= 0.6<br>sun_A: always-on (arbiter)/always-on-A 0.486 (95% CI 0.484-0.487) <= 0.6<br>silent_A_chair_moving: always-on (arbiter)/always-on-A 0.500 (95% CI 0.499-0.502) <= 0.6 |

## Depth RMSE, frames 10-39 (m)

| method | healthy_static | chair_moving | silent_A | silent_B | sun_A | silent_A_chair_moving |
|---|---|---|---|---|---|---|
| always-on | 0.0189 | 0.0188 | 0.1417 | 0.0189 | 0.0949 | 0.1447 |
| always-on-A | 0.0189 | 0.0188 | 0.3054 | 0.0189 | 0.1954 | 0.2893 |
| change-triggered | 0.0217 | 0.0210 | 0.1418 | 0.0217 | 0.0954 | 0.1448 |
| dt-reuse-N4 | 0.1044 | 0.2176 | 0.1500 | 0.0823 | 0.1210 | 0.1742 |
| dt-reuse-N8 | 0.1247 | 0.3204 | 0.1539 | 0.0945 | 0.1312 | 0.1926 |
| dt-reuse-N16 | 0.1399 | 0.3616 | 0.1557 | 0.1058 | 0.1352 | 0.1962 |
| keyframe-N4 | 0.1043 | 0.2864 | 0.1681 | 0.1043 | 0.1343 | 0.3131 |
| keyframe-N8 | 0.1245 | 0.3819 | 0.1752 | 0.1245 | 0.1474 | 0.3985 |
| keyframe-N16 | 0.1397 | 0.4061 | 0.1926 | 0.1397 | 0.1613 | 0.4239 |

## CNN tile evaluations per frame (mean over frames 0-39; always-on = 48)

| method | healthy_static | chair_moving | silent_A | silent_B | sun_A | silent_A_chair_moving |
|---|---|---|---|---|---|---|
| always-on | 48.00 | 48.00 | 48.00 | 48.00 | 48.00 | 48.00 |
| always-on-A | 48.00 | 48.00 | 48.00 | 48.00 | 48.00 | 48.00 |
| change-triggered | 25.04 | 27.19 | 28.23 | 25.04 | 26.46 | 29.47 |
| dt-reuse-N4 | 12.03 | 14.39 | 31.91 | 21.70 | 21.79 | 32.83 |
| dt-reuse-N8 | 6.04 | 8.79 | 29.46 | 17.54 | 17.54 | 30.50 |
| dt-reuse-N16 | 3.63 | 6.36 | 27.39 | 15.10 | 15.24 | 28.62 |
| keyframe-N4 | 12.00 | 12.00 | 12.00 | 12.00 | 12.00 | 12.00 |
| keyframe-N8 | 6.00 | 6.00 | 6.00 | 6.00 | 6.00 | 6.00 |
| keyframe-N16 | 3.60 | 3.60 | 3.60 | 3.60 | 3.60 | 3.60 |

## Estimated FLOPs per frame (MFLOP; hand-count checks + CNN tiles x 1.41 MFLOP)

| method | overhead | healthy_static | chair_moving | silent_A | silent_B | sun_A | silent_A_chair_moving |
|---|---|---|---|---|---|---|---|
| always-on | 0.084 | 67.8 | 67.8 | 67.8 | 67.8 | 67.8 | 67.8 |
| always-on-A | 0.000 | 67.7 | 67.7 | 67.7 | 67.7 | 67.7 | 67.7 |
| change-triggered | 0.094 | 35.4 | 38.4 | 39.9 | 35.4 | 37.4 | 41.6 |
| dt-reuse-N4 | 0.871 | 17.8 | 21.2 | 45.9 | 31.5 | 31.6 | 47.2 |
| dt-reuse-N8 | 0.871 | 9.4 | 13.3 | 42.4 | 25.6 | 25.6 | 43.9 |
| dt-reuse-N16 | 0.871 | 6.0 | 9.8 | 39.5 | 22.2 | 22.4 | 41.2 |
| keyframe-N4 | 0.238 | 17.2 | 17.2 | 17.2 | 17.2 | 17.2 | 17.2 |
| keyframe-N8 | 0.238 | 8.7 | 8.7 | 8.7 | 8.7 | 8.7 | 8.7 |
| keyframe-N16 | 0.238 | 5.3 | 5.3 | 5.3 | 5.3 | 5.3 | 5.3 |

## RMSE ratios (paired bootstrap 95% CI over trials)

| ratio | healthy_static | chair_moving | silent_A | silent_B | sun_A | silent_A_chair_moving |
|---|---|---|---|---|---|---|
| dt-reuse-N4 / always-on | 5.528 (5.484-5.571) | 11.547 (11.052-11.999) | 1.059 (1.057-1.061) | 4.353 (4.313-4.396) | 1.274 (1.269-1.280) | 1.204 (1.194-1.214) |
| dt-reuse-N8 / always-on | 6.601 (6.550-6.652) | 17.001 (16.119-17.791) | 1.086 (1.083-1.089) | 5.001 (4.959-5.048) | 1.381 (1.375-1.389) | 1.331 (1.312-1.350) |
| dt-reuse-N16 / always-on | 7.406 (7.351-7.462) | 19.189 (18.182-20.103) | 1.099 (1.096-1.103) | 5.598 (5.553-5.650) | 1.425 (1.417-1.432) | 1.356 (1.336-1.375) |
| dt-reuse-N4 / keyframe-N4 | 1.001 (1.000-1.002) | 0.760 (0.757-0.763) | 0.893 (0.889-0.896) | 0.789 (0.783-0.795) | 0.901 (0.898-0.904) | 0.557 (0.544-0.571) |
| dt-reuse-N8 / keyframe-N8 | 1.002 (1.001-1.002) | 0.839 (0.832-0.845) | 0.878 (0.874-0.883) | 0.759 (0.754-0.765) | 0.890 (0.886-0.894) | 0.483 (0.474-0.494) |
| dt-reuse-N16 / keyframe-N16 | 1.001 (1.000-1.002) | 0.890 (0.874-0.905) | 0.809 (0.804-0.813) | 0.758 (0.752-0.764) | 0.838 (0.834-0.843) | 0.463 (0.457-0.469) |
| keyframe-N4 / always-on | 5.523 (5.479-5.566) | 15.199 (14.505-15.826) | 1.187 (1.182-1.191) | 5.519 (5.476-5.562) | 1.414 (1.406-1.422) | 2.163 (2.093-2.231) |
| keyframe-N8 / always-on | 6.591 (6.541-6.641) | 20.264 (19.374-21.088) | 1.237 (1.230-1.243) | 6.586 (6.536-6.638) | 1.552 (1.543-1.563) | 2.753 (2.653-2.848) |
| keyframe-N16 / always-on | 7.395 (7.339-7.450) | 21.549 (20.807-22.235) | 1.360 (1.352-1.367) | 7.390 (7.335-7.445) | 1.699 (1.688-1.711) | 2.929 (2.848-3.008) |
| change-triggered / always-on | 1.150 (1.150-1.150) | 1.117 (1.116-1.117) | 1.001 (1.001-1.001) | 1.150 (1.149-1.150) | 1.005 (1.005-1.005) | 1.001 (1.001-1.001) |
| always-on / always-on-A | 1.000 (1.000-1.000) | 1.000 (1.000-1.000) | 0.464 (0.463-0.465) | 1.001 (1.000-1.001) | 0.486 (0.484-0.487) | 0.500 (0.499-0.502) |

## Decision-table cases (share of tile-frames, all frames): reuse / refresh / map disagrees / sensors disagree

| method | healthy_static | chair_moving | silent_A | silent_B | sun_A | silent_A_chair_moving |
|---|---|---|---|---|---|---|
| dt-reuse-N4 | 0.749 / 0.249 / 0.000 / 0.001 | 0.700 / 0.233 / 0.066 / 0.001 | 0.335 / 0.120 / 0.000 / 0.545 | 0.548 / 0.176 / 0.000 / 0.276 | 0.546 / 0.187 / 0.001 / 0.267 | 0.316 / 0.112 / 0.030 / 0.542 |
| dt-reuse-N8 | 0.874 / 0.124 / 0.000 / 0.001 | 0.817 / 0.116 / 0.066 / 0.001 | 0.386 / 0.069 / 0.000 / 0.545 | 0.635 / 0.089 / 0.000 / 0.276 | 0.635 / 0.098 / 0.001 / 0.267 | 0.365 / 0.063 / 0.030 / 0.542 |
| dt-reuse-N16 | 0.924 / 0.074 / 0.000 / 0.001 | 0.867 / 0.066 / 0.066 / 0.001 | 0.429 / 0.025 / 0.000 / 0.545 | 0.685 / 0.038 / 0.000 / 0.276 | 0.683 / 0.050 / 0.001 / 0.267 | 0.404 / 0.024 / 0.030 / 0.542 |
| arbiter-switched tiles/frame | 0.01 | 0.02 | 27.29 | 0.01 | 13.78 | 27.31 |

## Robot-side wall-clock (us per frame per trial; numpy, batched; secondary)

| timer | healthy_static | chair_moving | silent_A | silent_B | sun_A | silent_A_chair_moving |
|---|---|---|---|---|---|---|
| tc | 118 | 115 | 116 | 118 | 121 | 116 |
| arbiter | 94 | 92 | 92 | 97 | 97 | 92 |
| map_render | 4077 | 4039 | 3924 | 3908 | 3960 | 3926 |
| checks_dt | 77 | 75 | 77 | 75 | 76 | 75 |
| warp_reuse | 1264 | 1265 | 1257 | 1252 | 1280 | 1248 |
| change_stat | 23 | 23 | 23 | 22 | 24 | 23 |

## Calibration (healthy static, seed 31, 200 trials; Phase C's frozen procedure)

k_arb 0.8678; tau_s 11.27; tau_m 0.1161 m; tau_d 0.0425 m
