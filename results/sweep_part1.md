# Arbiter sweep part 1 (criteria 6874d3b, code ca15bff, calibration code 6874d3b, 900 trials per condition pooled over 3 seeds)

Regression check (frozen arm identical to the arbiter confirmation / the FDI study's arbiter arm): 24 / 24 files; frozen k equals k_arb: True


## K1

| value | k | healthy RMSE / frozen (95% CI) | healthy false switches (region-frames) | pooled faulted RMSE (m) | / frozen (95% CI) | silent_A | sun_A | silent_B | silent_C | two_faults | intermittent_A | recovery | eligible |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| frozen | 0.8678 | 1.000 (1.000-1.000) | 0.00050 | 0.1076 | 1.000 (1.000-1.000) | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | yes |
| target region | 0.5471 | 1.002 (1.000-1.003) | 0.00912 | 0.1070 | 0.995 (0.994-0.995) | 0.994 | 0.994 | 1.013 | 1.041 | 0.995 | 0.996 | 0.994 | yes |

Selection: best eligible value target region (pooled faulted RMSE 0.995 x frozen); winner: **frozen** (within 2% of frozen: frozen kept)

Per seed (best eligible value, ratio): 20263001 target region 0.995; 20263002 target region 0.995; 20263003 target region 0.995

## K2

| value | k | healthy RMSE / frozen (95% CI) | healthy false switches (region-frames) | pooled faulted RMSE (m) | / frozen (95% CI) | silent_A | sun_A | silent_B | silent_C | two_faults | intermittent_A | recovery | eligible |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| frozen | 0.8678 | 1.000 (1.000-1.000) | 0.00050 | 0.1076 | 1.000 (1.000-1.000) | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | yes |
| half-life x0.5 | 1.088 | 0.996 (0.994-0.998) | 0.00028 | 0.1107 | 1.029 (1.028-1.030) | 1.034 | 1.025 | 0.992 | 0.977 | 1.028 | 1.024 | 1.032 | yes |
| half-life x2 | 0.6735 | 0.997 (0.994-0.998) | 0.00101 | 0.1086 | 1.010 (1.009-1.010) | 1.003 | 1.003 | 0.998 | 1.001 | 1.004 | 1.024 | 1.015 | yes |
| half-life x4 | 0.5288 | 1.006 (1.003-1.010) | 0.00286 | 0.1119 | 1.040 (1.039-1.041) | 1.025 | 1.014 | 1.002 | 1.003 | 1.040 | 1.061 | 1.061 | yes |

Selection: best eligible value frozen (pooled faulted RMSE 1.000 x frozen); winner: **frozen**

Per seed (best eligible value, ratio): 20263001 frozen 1.000; 20263002 frozen 1.000; 20263003 frozen 1.000

## K3

| value | k | healthy RMSE / frozen (95% CI) | healthy false switches (region-frames) | pooled faulted RMSE (m) | / frozen (95% CI) | silent_A | sun_A | silent_B | silent_C | two_faults | intermittent_A | recovery | eligible |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| frozen | 0.8678 | 1.000 (1.000-1.000) | 0.00050 | 0.1076 | 1.000 (1.000-1.000) | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | yes |
| clear 0.75k, hold 0 | 0.8678 | 1.002 (1.001-1.003) | 0.00057 | 0.1074 | 0.999 (0.998-0.999) | 0.997 | 0.998 | 1.005 | 1.021 | 0.998 | 1.001 | 0.998 | yes |
| clear 0.75k, hold 2 | 0.8678 | 1.002 (1.001-1.003) | 0.00078 | 0.1074 | 0.998 (0.998-0.999) | 0.997 | 0.998 | 1.007 | 1.022 | 0.998 | 1.001 | 0.998 | yes |
| clear 0.75k, hold 4 | 0.8678 | 1.002 (1.001-1.004) | 0.00131 | 0.1074 | 0.998 (0.998-0.999) | 0.997 | 0.998 | 1.012 | 1.046 | 0.998 | 1.000 | 0.998 | yes |
| clear 0.5k, hold 0 | 0.8678 | 1.002 (1.001-1.004) | 0.00076 | 0.1074 | 0.998 (0.998-0.999) | 0.996 | 0.997 | 1.010 | 1.044 | 0.998 | 1.002 | 0.998 | yes |
| clear 0.5k, hold 2 | 0.8678 | 1.002 (1.001-1.004) | 0.00088 | 0.1074 | 0.998 (0.998-0.998) | 0.996 | 0.997 | 1.010 | 1.044 | 0.997 | 1.002 | 0.998 | yes |
| clear 0.5k, hold 4 | 0.8678 | 1.002 (1.001-1.004) | 0.00134 | 0.1073 | 0.998 (0.998-0.998) | 0.996 | 0.997 | 1.012 | 1.051 | 0.997 | 1.001 | 0.998 | yes |

Selection: best eligible value clear 0.5k, hold 4 (pooled faulted RMSE 0.998 x frozen); winner: **frozen** (within 2% of frozen: frozen kept)

Per seed (best eligible value, ratio): 20263001 clear 0.5k, hold 4 0.998; 20263002 clear 0.5k, hold 4 0.998; 20263003 clear 0.5k, hold 4 0.998

## K4

| value | k | healthy RMSE / frozen (95% CI) | healthy false switches (region-frames) | pooled faulted RMSE (m) | / frozen (95% CI) | silent_A | sun_A | silent_B | silent_C | two_faults | intermittent_A | recovery | eligible |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| frozen | 0.8678 | 1.000 (1.000-1.000) | 0.00050 | 0.1076 | 1.000 (1.000-1.000) | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | yes |
| clip x0.5 | 1.361 | 0.998 (0.996-1.000) | 0.00038 | 0.1140 | 1.060 (1.059-1.061) | 1.057 | 1.043 | 0.992 | 0.979 | 1.085 | 1.057 | 1.066 | yes |
| clip x2 | 0.9737 | 0.996 (0.994-0.998) | 0.00039 | 0.1169 | 1.087 (1.086-1.088) | 1.098 | 1.050 | 0.992 | 0.977 | 1.139 | 1.063 | 1.089 | yes |

Selection: best eligible value frozen (pooled faulted RMSE 1.000 x frozen); winner: **frozen**

Per seed (best eligible value, ratio): 20263001 frozen 1.000; 20263002 frozen 1.000; 20263003 frozen 1.000

## K5

| value | k | healthy RMSE / frozen (95% CI) | healthy false switches (region-frames) | pooled faulted RMSE (m) | / frozen (95% CI) | silent_A | sun_A | silent_B | silent_C | two_faults | intermittent_A | recovery | eligible |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| frozen | 0.8678 | 1.000 (1.000-1.000) | 0.00050 | 0.1076 | 1.000 (1.000-1.000) | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | yes |
| fill drop | 3.128 | 1.018 (1.014-1.021) | 0.00073 | 0.1120 | 1.041 (1.040-1.042) | 1.034 | 1.032 | 0.993 | 0.984 | 1.050 | 1.054 | 1.043 | yes |

Selection: best eligible value frozen (pooled faulted RMSE 1.000 x frozen); winner: **frozen**

Per seed (best eligible value, ratio): 20263001 frozen 1.000; 20263002 frozen 1.000; 20263003 frozen 1.000

## RMSE by condition, every arm (m)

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

## Outcome

Knobs changed: none
