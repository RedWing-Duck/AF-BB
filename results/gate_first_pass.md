# Phase C first-pass results (criteria ee3c50f, code 7f5b863, 300 trials per condition)

## Pre-registered criteria

| id | result | detail |
|---|---|---|
| P1-healthy-static | FAIL | RMSE decision-table/always-on 1.321 (95% CI 1.321-1.322) <= 1.05<br>CNN evaluations 0.08 / 48.00 per frame = 0.002 <= 0.6 |
| P2-matched-compute | FAIL | healthy_static: decision-table/change-triggered@m 1.000 (95% CI 0.999-1.000) <= 1.0<br>chair_moved: decision-table/change-triggered@m 1.000 (95% CI 1.000-1.000) <= 1.0<br>chair_moving: decision-table/change-triggered@m 1.006 (95% CI 1.006-1.007) <= 1.0<br>silent_A: decision-table/change-triggered@m 1.000 (95% CI 1.000-1.000) <= 1.0<br>silent_B: decision-table/change-triggered@m 0.978 (95% CI 0.978-0.978) <= 1.0<br>sun_A: decision-table/change-triggered@m 1.003 (95% CI 1.002-1.003) <= 1.0<br>silent_A_chair_moved: decision-table/change-triggered@m 1.000 (95% CI 1.000-1.000) <= 1.0 |
| P3-chair-learned | PASS | chair_moved: learned within 10 frames in 300 / 300 trials with the chair visible at frame 10 = 1.000 (95% CI 0.987-1.000) >= 0.95 (0 trials: chair not visible at appearance, excluded) |
| P4-no-map-corruption | PASS | silent_A: map RMSE decision-table 0.0975 / never-update 0.0975 = 1.000 <= 1.1 (naive-update 0.1738)<br>silent_B: map RMSE decision-table 0.0975 / never-update 0.0975 = 1.000 <= 1.1 (naive-update 0.1183)<br>sun_A: map RMSE decision-table 0.0975 / never-update 0.0975 = 1.000 <= 1.1 (naive-update 0.1442)<br>silent_A_chair_moved: map RMSE decision-table 0.6895 / never-update 0.7775 = 0.887 <= 1.1 (naive-update 0.4476) |
| P5-chair-misses | PASS | healthy_static: decision-table 0.000 <= always-on 0.000 + 0.02<br>chair_moved: decision-table 0.000 <= always-on 0.000 + 0.02<br>chair_moving: decision-table 0.000 <= always-on 0.000 + 0.02<br>silent_A: decision-table 0.000 <= always-on 0.000 + 0.02<br>silent_B: decision-table 0.000 <= always-on 0.000 + 0.02<br>sun_A: decision-table 0.000 <= always-on 0.000 + 0.02<br>silent_A_chair_moved: decision-table 0.000 <= always-on 0.000 + 0.02 |
| P6-arbiter | PASS | healthy_static: always-on (arbiter)/always-on-A 1.000 (95% CI 1.000-1.000) <= 1.02<br>silent_A: always-on (arbiter)/always-on-A 0.478 (95% CI 0.476-0.479) <= 0.6<br>sun_A: always-on (arbiter)/always-on-A 0.497 (95% CI 0.495-0.498) <= 0.6<br>silent_A_chair_moved: always-on (arbiter)/always-on-A 0.562 (95% CI 0.558-0.565) <= 0.6 |

## Depth RMSE, frames 10-39 (m)

| method | healthy_static | chair_moved | chair_moving | silent_A | silent_B | sun_A | silent_A_chair_moved |
|---|---|---|---|---|---|---|---|
| always-on | 0.0191 | 0.0201 | 0.0199 | 0.1449 | 0.0191 | 0.0966 | 0.1497 |
| always-on-A | 0.0191 | 0.0192 | 0.0199 | 0.3034 | 0.0191 | 0.1945 | 0.2665 |
| change-triggered | 0.0220 | 0.0218 | 0.0219 | 0.1451 | 0.0220 | 0.0971 | 0.1498 |
| model-gate | 0.0253 | 0.0235 | 0.0237 | 0.1607 | 0.0253 | 0.1058 | 0.1609 |
| decision-table | 0.0253 | 0.0238 | 0.0241 | 0.1451 | 0.0220 | 0.0976 | 0.1499 |
| dt-never | 0.0253 | 0.0241 | 0.0242 | 0.1451 | 0.0220 | 0.0976 | 0.1499 |
| dt-naive | 0.0252 | 0.0234 | 0.0238 | 0.1451 | 0.0220 | 0.0976 | 0.1499 |
| always-on@m | 0.0253 | 0.0232 | 0.0234 | 0.1454 | 0.0231 | 0.1018 | 0.1503 |
| change-triggered@m | 0.0253 | 0.0238 | 0.0240 | 0.1451 | 0.0225 | 0.0974 | 0.1499 |
| model-gate@m | 0.0253 | 0.0228 | 0.0237 | 0.1453 | 0.0224 | 0.0978 | 0.1503 |
| dt-never@m | 0.0253 | 0.0237 | 0.0241 | 0.1451 | 0.0220 | 0.0976 | 0.1499 |
| dt-naive@m | 0.0253 | 0.0229 | 0.0237 | 0.1451 | 0.0220 | 0.0976 | 0.1499 |

## CNN tile evaluations per frame (mean over frames 0-39; always-on = 48)

| method | healthy_static | chair_moved | chair_moving | silent_A | silent_B | sun_A | silent_A_chair_moved |
|---|---|---|---|---|---|---|---|
| always-on | 48.00 | 48.00 | 48.00 | 48.00 | 48.00 | 48.00 | 48.00 |
| always-on-A | 48.00 | 48.00 | 48.00 | 48.00 | 48.00 | 48.00 | 48.00 |
| change-triggered | 25.03 | 30.17 | 27.51 | 28.23 | 25.03 | 26.46 | 32.07 |
| model-gate | 1.21 | 1.34 | 1.37 | 1.28 | 1.21 | 1.23 | 1.40 |
| decision-table | 0.08 | 3.98 | 4.31 | 26.17 | 13.27 | 12.83 | 26.35 |
| dt-never | 0.08 | 6.63 | 4.34 | 26.17 | 13.27 | 12.83 | 27.18 |
| dt-naive | 0.41 | 1.19 | 1.64 | 26.35 | 13.49 | 13.12 | 24.21 |
| always-on@m | 0.08 | 3.98 | 4.31 | 26.17 | 13.27 | 12.83 | 26.35 |
| change-triggered@m | 0.08 | 3.98 | 4.31 | 26.17 | 13.27 | 12.83 | 26.35 |
| model-gate@m | 0.08 | 3.98 | 4.31 | 26.17 | 13.27 | 12.83 | 26.35 |
| dt-never@m | 0.08 | 3.98 | 4.31 | 26.17 | 13.27 | 12.83 | 26.35 |
| dt-naive@m | 0.08 | 3.98 | 4.31 | 26.17 | 13.27 | 12.83 | 26.35 |

## RMSE ratios (paired bootstrap 95% CI over trials)

| ratio | healthy_static | chair_moved | chair_moving | silent_A | silent_B | sun_A | silent_A_chair_moved |
|---|---|---|---|---|---|---|---|
| decision-table / always-on | 1.321 (1.321-1.322) | 1.182 (1.177-1.187) | 1.215 (1.212-1.217) | 1.002 (1.002-1.002) | 1.153 (1.152-1.153) | 1.010 (1.010-1.011) | 1.001 (1.001-1.002) |
| decision-table / change-triggered@m | 1.000 (0.999-1.000) | 1.000 (1.000-1.000) | 1.006 (1.006-1.007) | 1.000 (1.000-1.000) | 0.978 (0.978-0.978) | 1.003 (1.002-1.003) | 1.000 (1.000-1.000) |
| decision-table / model-gate@m | 1.000 (1.000-1.000) | 1.044 (1.043-1.045) | 1.020 (1.019-1.021) | 0.999 (0.999-0.999) | 0.985 (0.985-0.986) | 0.998 (0.998-0.998) | 0.997 (0.997-0.998) |
| decision-table / always-on@m | 1.000 (1.000-1.000) | 1.025 (1.024-1.025) | 1.033 (1.032-1.035) | 0.998 (0.998-0.998) | 0.955 (0.954-0.955) | 0.959 (0.958-0.960) | 0.997 (0.997-0.998) |
| decision-table / dt-never | 1.000 (1.000-1.000) | 0.986 (0.986-0.987) | 0.996 (0.996-0.996) | 1.000 (1.000-1.000) | 1.000 (1.000-1.000) | 1.000 (1.000-1.000) | 1.000 (1.000-1.000) |
| decision-table / dt-naive | 1.003 (1.003-1.004) | 1.016 (1.016-1.017) | 1.014 (1.014-1.015) | 1.000 (1.000-1.000) | 1.002 (1.001-1.002) | 1.000 (1.000-1.000) | 1.000 (1.000-1.000) |
| decision-table / dt-never@m | 1.000 (1.000-1.000) | 1.001 (1.001-1.001) | 1.002 (1.002-1.002) | 1.000 (1.000-1.000) | 1.000 (1.000-1.000) | 1.000 (1.000-1.000) | 1.000 (1.000-1.000) |
| decision-table / dt-naive@m | 1.000 (1.000-1.000) | 1.040 (1.039-1.041) | 1.019 (1.019-1.020) | 1.000 (1.000-1.000) | 1.000 (1.000-1.000) | 1.000 (1.000-1.000) | 1.000 (1.000-1.000) |
| decision-table / change-triggered | 1.149 (1.148-1.149) | 1.090 (1.087-1.092) | 1.104 (1.102-1.105) | 1.000 (1.000-1.000) | 1.002 (1.002-1.003) | 1.006 (1.006-1.006) | 1.001 (1.001-1.001) |
| decision-table / model-gate | 1.000 (1.000-1.000) | 1.013 (1.013-1.013) | 1.018 (1.017-1.019) | 0.903 (0.903-0.904) | 0.872 (0.872-0.872) | 0.923 (0.922-0.924) | 0.932 (0.931-0.933) |
| always-on / always-on-A | 1.000 (1.000-1.000) | 1.048 (1.039-1.057) | 1.000 (1.000-1.000) | 0.478 (0.476-0.479) | 1.000 (1.000-1.001) | 0.497 (0.495-0.498) | 0.562 (0.558-0.565) |

## Chair misses (trials)

| method | healthy_static | chair_moved | chair_moving | silent_A | silent_B | sun_A | silent_A_chair_moved |
|---|---|---|---|---|---|---|---|
| always-on | 0 / 300 | 0 / 300 | 0 / 300 | 0 / 300 | 0 / 300 | 0 / 300 | 0 / 300 |
| always-on-A | 0 / 300 | 0 / 300 | 0 / 300 | 0 / 300 | 0 / 300 | 0 / 300 | 0 / 300 |
| change-triggered | 0 / 300 | 0 / 300 | 0 / 300 | 0 / 300 | 0 / 300 | 0 / 300 | 0 / 300 |
| model-gate | 0 / 300 | 0 / 300 | 0 / 300 | 0 / 300 | 0 / 300 | 0 / 300 | 0 / 300 |
| decision-table | 0 / 300 | 0 / 300 | 0 / 300 | 0 / 300 | 0 / 300 | 0 / 300 | 0 / 300 |
| dt-never | 0 / 300 | 0 / 300 | 0 / 300 | 0 / 300 | 0 / 300 | 0 / 300 | 0 / 300 |
| dt-naive | 0 / 300 | 0 / 300 | 0 / 300 | 0 / 300 | 0 / 300 | 0 / 300 | 0 / 300 |
| always-on@m | 0 / 300 | 0 / 300 | 0 / 300 | 0 / 300 | 0 / 300 | 0 / 300 | 0 / 300 |
| change-triggered@m | 0 / 300 | 0 / 300 | 0 / 300 | 0 / 300 | 0 / 300 | 0 / 300 | 0 / 300 |
| model-gate@m | 0 / 300 | 0 / 300 | 0 / 300 | 0 / 300 | 0 / 300 | 0 / 300 | 0 / 300 |
| dt-never@m | 0 / 300 | 0 / 300 | 0 / 300 | 0 / 300 | 0 / 300 | 0 / 300 | 0 / 300 |
| dt-naive@m | 0 / 300 | 0 / 300 | 0 / 300 | 0 / 300 | 0 / 300 | 0 / 300 | 0 / 300 |

## Map: RMSE of the map prediction vs truth, frames 10-39 (m); tiles rewritten per frame

| map | healthy_static | chair_moved | chair_moving | silent_A | silent_B | sun_A | silent_A_chair_moved |
|---|---|---|---|---|---|---|---|
| decision-table RMSE | 0.0975 | 0.6275 | 0.5066 | 0.0975 | 0.0975 | 0.0975 | 0.6895 |
| dt-never RMSE | 0.0975 | 0.7775 | 0.4670 | 0.0975 | 0.0975 | 0.0975 | 0.7775 |
| dt-naive RMSE | 0.1183 | 0.4301 | 0.2984 | 0.1738 | 0.1183 | 0.1442 | 0.4476 |
| decision-table writes/frame | 0.00 | 0.85 | 1.18 | 0.00 | 0.00 | 0.00 | 0.65 |
| dt-never writes/frame | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| dt-naive writes/frame | 48.00 | 48.00 | 48.00 | 48.00 | 48.00 | 48.00 | 48.00 |

## Map RMSE over time (m), selected frames

| condition / map | 0 | 5 | 9 | 10 | 12 | 15 | 20 | 25 | 29 | 30 | 32 | 35 | 39 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| healthy_static / decision-table | 0.0853 | 0.0969 | 0.1191 | 0.1148 | 0.1160 | 0.0970 | 0.0698 | 0.0839 | 0.0816 | 0.0962 | 0.1145 | 0.1024 | 0.1013 |
| healthy_static / dt-never | 0.0853 | 0.0969 | 0.1191 | 0.1148 | 0.1160 | 0.0970 | 0.0698 | 0.0839 | 0.0816 | 0.0962 | 0.1145 | 0.1024 | 0.1013 |
| healthy_static / dt-naive | 0.0853 | 0.1294 | 0.1498 | 0.1477 | 0.1486 | 0.1284 | 0.1047 | 0.1105 | 0.1073 | 0.1134 | 0.1187 | 0.1026 | 0.1062 |
| chair_moved / decision-table | 0.0853 | 0.0969 | 0.1191 | 0.5582 | 0.6078 | 0.4623 | 0.6151 | 0.7363 | 0.8083 | 0.8231 | 0.8033 | 0.5813 | 0.1023 |
| chair_moved / dt-never | 0.0853 | 0.0969 | 0.1191 | 0.5582 | 0.6089 | 0.6816 | 0.8033 | 0.9657 | 1.0062 | 0.9897 | 0.9241 | 0.6430 | 0.1013 |
| chair_moved / dt-naive | 0.0853 | 0.1294 | 0.1498 | 0.5652 | 0.2886 | 0.3073 | 0.3896 | 0.4925 | 0.5550 | 0.5796 | 0.5859 | 0.4589 | 0.1064 |
| chair_moving / decision-table | 0.3346 | 0.4106 | 0.4733 | 0.4852 | 0.4907 | 0.5442 | 0.5108 | 0.5167 | 0.5177 | 0.5204 | 0.5057 | 0.5312 | 0.5039 |
| chair_moving / dt-never | 0.3346 | 0.4826 | 0.5157 | 0.5081 | 0.5055 | 0.5122 | 0.4080 | 0.4501 | 0.4894 | 0.4859 | 0.4429 | 0.4647 | 0.3857 |
| chair_moving / dt-naive | 0.3346 | 0.2730 | 0.3620 | 0.3560 | 0.3590 | 0.3273 | 0.2889 | 0.3011 | 0.2812 | 0.2764 | 0.2717 | 0.2600 | 0.2877 |
| silent_A / decision-table | 0.0853 | 0.0969 | 0.1191 | 0.1148 | 0.1160 | 0.0970 | 0.0698 | 0.0839 | 0.0816 | 0.0962 | 0.1145 | 0.1024 | 0.1013 |
| silent_A / dt-never | 0.0853 | 0.0969 | 0.1191 | 0.1148 | 0.1160 | 0.0970 | 0.0698 | 0.0839 | 0.0816 | 0.0962 | 0.1145 | 0.1024 | 0.1013 |
| silent_A / dt-naive | 0.0853 | 0.1294 | 0.1498 | 0.1477 | 0.2317 | 0.2097 | 0.1828 | 0.1831 | 0.1657 | 0.1694 | 0.1199 | 0.1026 | 0.1062 |
| silent_B / decision-table | 0.0853 | 0.0969 | 0.1191 | 0.1148 | 0.1160 | 0.0970 | 0.0698 | 0.0839 | 0.0816 | 0.0962 | 0.1145 | 0.1024 | 0.1013 |
| silent_B / dt-never | 0.0853 | 0.0969 | 0.1191 | 0.1148 | 0.1160 | 0.0970 | 0.0698 | 0.0839 | 0.0816 | 0.0962 | 0.1145 | 0.1024 | 0.1013 |
| silent_B / dt-naive | 0.0853 | 0.1294 | 0.1498 | 0.1477 | 0.1486 | 0.1284 | 0.1047 | 0.1105 | 0.1073 | 0.1134 | 0.1187 | 0.1026 | 0.1062 |
| sun_A / decision-table | 0.0853 | 0.0969 | 0.1191 | 0.1148 | 0.1160 | 0.0970 | 0.0698 | 0.0839 | 0.0816 | 0.0962 | 0.1145 | 0.1024 | 0.1013 |
| sun_A / dt-never | 0.0853 | 0.0969 | 0.1191 | 0.1148 | 0.1160 | 0.0970 | 0.0698 | 0.0839 | 0.0816 | 0.0962 | 0.1145 | 0.1024 | 0.1013 |
| sun_A / dt-naive | 0.0853 | 0.1294 | 0.1498 | 0.1477 | 0.1815 | 0.1613 | 0.1447 | 0.1486 | 0.1274 | 0.1324 | 0.1194 | 0.1026 | 0.1062 |
| silent_A_chair_moved / decision-table | 0.0853 | 0.0969 | 0.1191 | 0.5582 | 0.6080 | 0.6382 | 0.7469 | 0.8232 | 0.8275 | 0.8414 | 0.8161 | 0.5841 | 0.1044 |
| silent_A_chair_moved / dt-never | 0.0853 | 0.0969 | 0.1191 | 0.5582 | 0.6089 | 0.6816 | 0.8033 | 0.9657 | 1.0062 | 0.9897 | 0.9241 | 0.6430 | 0.1013 |
| silent_A_chair_moved / dt-naive | 0.0853 | 0.1294 | 0.1498 | 0.5652 | 0.3432 | 0.3440 | 0.4117 | 0.5109 | 0.5696 | 0.5948 | 0.5872 | 0.4593 | 0.1064 |

## Frames to learn the moved chair into the map (trials with the chair visible at frame 10)

| condition / map | n visible | learned <= 10 frames | median frames | never learned |
|---|---|---|---|---|
| chair_moved / decision-table | 300 | 300 | 3 | 0 |
| chair_moved / dt-never | 300 | 0 | - | 300 |
| chair_moved / dt-naive | 300 | 300 | 1 | 0 |
| silent_A_chair_moved / decision-table | 300 | 0 | 16 | 255 |
| silent_A_chair_moved / dt-never | 300 | 0 | - | 300 |
| silent_A_chair_moved / dt-naive | 300 | 300 | 1 | 0 |

## Decision-table cases (share of tile-frames, all frames) and arbiter switches

| condition | a: skip | b: pending | b: write | c: sensor fault | arbiter-switched tiles/frame |
|---|---|---|---|---|---|
| healthy_static | 0.9984 | 0.0005 | 0.0000 | 0.0011 | 0.02 |
| chair_moved | 0.9170 | 0.0571 | 0.0178 | 0.0082 | 0.19 |
| chair_moving | 0.9102 | 0.0626 | 0.0245 | 0.0027 | 0.03 |
| silent_A | 0.4548 | 0.0004 | 0.0000 | 0.5448 | 27.30 |
| silent_B | 0.7235 | 0.0003 | 0.0000 | 0.2762 | 0.01 |
| sun_A | 0.7327 | 0.0006 | 0.0000 | 0.2668 | 13.79 |
| silent_A_chair_moved | 0.4511 | 0.0439 | 0.0135 | 0.4915 | 26.71 |

## Robot-side estimator wall-clock (us per frame per trial; numpy, batched over 50 trials; secondary)

| timer | healthy_static | chair_moved | chair_moving | silent_A | silent_B | sun_A | silent_A_chair_moved |
|---|---|---|---|---|---|---|---|
| tc | 123 | 124 | 122 | 125 | 122 | 123 | 122 |
| arbiter | 98 | 100 | 98 | 99 | 102 | 99 | 99 |
| map_render | 4092 | 4133 | 4020 | 4011 | 4055 | 4015 | 4033 |
| map_update_dt | 2597 | 2624 | 2642 | 2624 | 2634 | 2615 | 2604 |
| stats_dt | 81 | 82 | 82 | 82 | 81 | 82 | 80 |
| change_stat | 22 | 19 | 19 | 23 | 23 | 22 | 19 |
| mg_stat | 1349 | 1362 | 1362 | 1357 | 1381 | 1378 | 1354 |

## Estimated FLOPs per frame (hand counts; see gate.flops_estimate)

| item | FLOPs |
|---|---|
| cnn_per_tile_interior | 1,410,048 |
| cnn_per_tile_with_halo | 5,640,192 |
| triple_collocation | 47,520 |
| arbiter | 36,960 |
| map_render | 608,256 |
| map_warp_x2 | 307,200 |
| map_stat | 24,576 |
| sensor_stat | 288 |
| change_stat | 9,216 |
| model_gate_warp_and_stat | 178,176 |

## Calibration (healthy static, seed 31, 200 trials)

k_arb 0.8678; tau_s 11.27; tau_m 0.1161 m; tau_mg 0.1951 m; tau_d 0.0425 m; static variances A 0.00066, B 0.00364, C 0.00341
