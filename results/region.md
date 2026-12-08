# Arbiter region-size sensitivity (criteria 52c83bc, code 629606b, calibration code 52c83bc, 900 trials per condition pooled over 3 seeds)

## Criteria and predictions (pooled)

| id | result | detail |
|---|---|---|
| R1-improves | NO | tile4: does not meet R1 (silent_A FAIL, sun_A FAIL, healthy ok, silent_B ok, silent_C ok, false_switches ok)<br>tile16: does not meet R1 (silent_A FAIL, sun_A FAIL, healthy ok, silent_B ok, silent_C ok, false_switches ok)<br>win3: does not meet R1 (silent_A FAIL, sun_A FAIL, healthy ok, silent_B ok, silent_C ok, false_switches ok)<br>win5: does not meet R1 (silent_A FAIL, sun_A FAIL, healthy ok, silent_B ok, silent_C ok, false_switches ok)<br>win9: does not meet R1 (silent_A FAIL, sun_A FAIL, healthy ok, silent_B ok, silent_C ok, false_switches ok)<br>sizes meeting R1: none |
| R2-3x3 | NO | win3 meets R1: False<br>noise: healthy false switches win3 0.00004 vs tile8 0.00050; k win3 6.772 vs tile8 0.8678<br>edges: healthy RMSE near edges win3/tile8 0.991 (0.986-0.996)<br>interior: healthy interior RMSE win3/tile8 1.000 (1.000-1.000)<br>isolation: A-faulted pixel-frames switched win3 0.6977 vs tile8 0.9891<br>onset: silent_A frames 10-12 RMSE win3/tile8 1.447 (1.441-1.452)<br>onset: sun_A frames 10-12 RMSE win3/tile8 1.371 (1.359-1.384)<br>onset: silent_B frames 10-12 RMSE win3/tile8 0.959 (0.948-0.969)<br>onset: silent_C frames 10-12 RMSE win3/tile8 0.889 (0.872-0.904)<br>onset: two_faults frames 10-12 RMSE win3/tile8 1.504 (1.493-1.513) |
| R3-best | NO | no size beats 8x8 by the R1 rule |
| prediction-1 | NO | 3x3 noisiest: (false switches 0.00004 > 0.00050 OR k 6.772 > 0.8678) AND healthy edge RMSE ratio 0.991 > 1 |
| prediction-2 | YES | sizes among win5, win9, tile16 with RMSE < tile8 in both silent_A and sun_A: ['tile16'] |
| E1-tile8 | NO | tile8+edge vs tile8: silent_A 1.539, sun_A 1.485 (<= 0.95); healthy false switches 0.00095 vs 0.00050 (+ <= 0.001) |
| E1-win3 | NO | win3+edge vs win3: silent_A 1.034, sun_A 1.027 (<= 0.95); healthy false switches 0.00011 vs 0.00004 (+ <= 0.001) |
| E2-edge-closes-gap | NO | healthy: win3/tile8 0.996 -> win3+edge/tile8 0.998<br>silent_A: win3/tile8 1.575 -> win3+edge/tile8 1.628<br>sun_A: win3/tile8 1.505 -> win3+edge/tile8 1.546<br>closes = win3+edge <= tile8 in all three |
| E3-startup | - | tile8+startup / tile8: healthy 0.996, silent_A 1.611, sun_A 1.545, silent_B 0.992, silent_C 0.977, two_faults 1.724; refused 2604 / 5400 trials<br>win3+startup / win3: healthy 1.000, silent_A 1.190, sun_A 1.211, silent_B 1.000, silent_C 0.999, two_faults 1.164; refused 2604 / 5400 trials<br>tile8+edge+startup / tile8+edge: healthy 0.994, silent_A 1.042, sun_A 1.042, silent_B 0.989, silent_C 0.984, two_faults 1.060; refused 2604 / 5400 trials<br>win3+edge+startup / win3+edge: healthy 0.998, silent_A 1.151, sun_A 1.179, silent_B 0.996, silent_C 0.996, two_faults 1.103; refused 2604 / 5400 trials |

## Per seed (R1 / R2 / R3 / predictions / E1 / E2)

| seed | R1-improves | R2-3x3 | R3-best | prediction-1 | prediction-2 | E1-tile8 | E1-win3 | E2-edge-closes-gap | E3-startup |
|---|---|---|---|---|---|---|---|---|---|
| 20263001 / 20263101 | NO | NO | NO | NO | YES | NO | NO | NO | - |
| 20263002 / 20263102 | NO | NO | NO | NO | NO | NO | NO | NO | - |
| 20263003 / 20263103 | NO | NO | NO | NO | YES | NO | NO | NO | - |

## Per-seed R1 detail

- 20263001: tile4: does not meet R1 (silent_A FAIL, sun_A FAIL, healthy ok, silent_B ok, silent_C ok, false_switches ok) | tile16: does not meet R1 (silent_A FAIL, sun_A FAIL, healthy ok, silent_B ok, silent_C ok, false_switches ok) | win3: does not meet R1 (silent_A FAIL, sun_A FAIL, healthy ok, silent_B ok, silent_C ok, false_switches ok) | win5: does not meet R1 (silent_A FAIL, sun_A FAIL, healthy ok, silent_B ok, silent_C ok, false_switches ok) | win9: does not meet R1 (silent_A FAIL, sun_A FAIL, healthy ok, silent_B ok, silent_C ok, false_switches ok) | sizes meeting R1: none
- 20263002: tile4: does not meet R1 (silent_A FAIL, sun_A FAIL, healthy ok, silent_B ok, silent_C ok, false_switches ok) | tile16: does not meet R1 (silent_A FAIL, sun_A FAIL, healthy ok, silent_B ok, silent_C ok, false_switches ok) | win3: does not meet R1 (silent_A FAIL, sun_A FAIL, healthy ok, silent_B ok, silent_C ok, false_switches ok) | win5: does not meet R1 (silent_A FAIL, sun_A FAIL, healthy ok, silent_B ok, silent_C ok, false_switches ok) | win9: does not meet R1 (silent_A FAIL, sun_A FAIL, healthy ok, silent_B ok, silent_C ok, false_switches ok) | sizes meeting R1: none
- 20263003: tile4: does not meet R1 (silent_A FAIL, sun_A FAIL, healthy ok, silent_B ok, silent_C ok, false_switches ok) | tile16: does not meet R1 (silent_A FAIL, sun_A FAIL, healthy ok, silent_B ok, silent_C ok, false_switches ok) | win3: does not meet R1 (silent_A FAIL, sun_A FAIL, healthy ok, silent_B ok, silent_C ok, false_switches ok) | win5: does not meet R1 (silent_A FAIL, sun_A FAIL, healthy ok, silent_B ok, silent_C ok, false_switches ok) | win9: does not meet R1 (silent_A FAIL, sun_A FAIL, healthy ok, silent_B ok, silent_C ok, false_switches ok) | sizes meeting R1: none

## RMSE, frames 10-39 (m), pooled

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

## RMSE within 2 px of a true depth edge, frames 10-39 (m), pooled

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

## RMSE of interior pixels, frames 10-39 (m), pooled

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

## onset leak: RMSE over frames 10-12 (m), pooled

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

## Ratio to 8x8 (tile8), pooled (paired bootstrap 95% CI)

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

## Add-ons vs their own base, pooled (paired bootstrap 95% CI)

| arm / base | healthy | silent_A | sun_A | silent_B | silent_C | two_faults |
|---|---|---|---|---|---|---|
| tile8+edge / tile8 | 1.005 (1.000-1.010) | 1.539 (1.533-1.544) | 1.485 (1.476-1.494) | 1.010 (1.002-1.019) | 0.998 (0.987-1.010) | 1.642 (1.633-1.650) |
| tile8+startup / tile8 | 0.996 (0.994-0.998) | 1.611 (1.606-1.616) | 1.545 (1.538-1.551) | 0.992 (0.990-0.994) | 0.977 (0.972-0.981) | 1.724 (1.718-1.730) |
| tile8+edge+startup / tile8 | 0.999 (0.996-1.003) | 1.603 (1.598-1.608) | 1.547 (1.540-1.555) | 0.999 (0.993-1.005) | 0.981 (0.975-0.988) | 1.741 (1.733-1.748) |
| win3+edge / win3 | 1.002 (1.001-1.003) | 1.034 (1.033-1.035) | 1.027 (1.026-1.029) | 1.004 (1.003-1.006) | 1.003 (1.002-1.005) | 1.055 (1.054-1.057) |
| win3+startup / win3 | 1.000 (1.000-1.000) | 1.190 (1.188-1.193) | 1.211 (1.208-1.213) | 1.000 (1.000-1.000) | 0.999 (0.998-0.999) | 1.164 (1.162-1.166) |
| win3+edge+startup / win3 | 1.000 (1.000-1.000) | 1.191 (1.188-1.193) | 1.211 (1.208-1.213) | 1.000 (1.000-1.000) | 0.999 (0.998-0.999) | 1.164 (1.162-1.166) |

## Switching, k, compute (pooled)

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

## Calibration (healthy static, seed 31, 200 trials)

tau_d 0.0425 m (frozen, gate.calibrate); k_arb (gate.calibrate) 0.8678; tau_e 0.3101 m; k_ref 1.773; startup refusals in calibration 2 / 200
