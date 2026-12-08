# Arbiter confirmation results (criteria 8ca9128, code 8eebd86, edd6bbf, 900 trials per condition pooled over 3 seeds)

## Pre-registered criteria (pooled)

| id | result | detail |
|---|---|---|
| K1-healthy | PASS | healthy: arbiter/A-only 1.004 (95% CI 1.002-1.006) <= 1.02 |
| K2-A-faulted | PASS | silent_A: arbiter/A-only 0.534 (95% CI 0.532-0.536) <= 0.6<br>sun_A: arbiter/A-only 0.549 (95% CI 0.547-0.552) <= 0.6 |
| K3-fault-elsewhere | FAIL | silent_B: arbiter/A-only 1.008 (95% CI 1.006-1.010) <= 1.02<br>silent_C: arbiter/A-only 1.024 (95% CI 1.020-1.029) <= 1.02 |
| K4-A-and-B | FAIL | two_faults: arbiter/A-only 0.517 (95% CI 0.515-0.519) <= 0.8<br>two_faults: arbiter/tc-always 1.006 (95% CI 1.005-1.007) <= 1.0 |
| K5-false-switches | PASS | healthy: 856 / 1728000 tile-frames switched = 0.00050 (95% CI 0.00046-0.00053) <= 0.01 |
| K6-switch-when-A-faulted | PASS | pooled over silent_A, sun_A, two_faults: 1602239 / 1620000 = 0.9890 (95% CI 0.9889-0.9892) >= 0.9<br>(reported) silent_A: 854702 / 864000 = 0.9892<br>(reported) sun_A: 426120 / 432000 = 0.9864<br>(reported) two_faults: 321417 / 324000 = 0.9920 |

## Per seed

| seed (CNN / trials) | K1-healthy | K2-A-faulted | K3-fault-elsewhere | K4-A-and-B | K5-false-switches | K6-switch-when-A-faulted |
|---|---|---|---|---|---|---|
| 20263001 / 20263101 | PASS | PASS | PASS | FAIL | PASS | PASS |
| 20263002 / 20263102 | PASS | PASS | FAIL | FAIL | PASS | PASS |
| 20263003 / 20263103 | PASS | PASS | PASS | FAIL | PASS | PASS |

## Per-seed criterion details

- **20263001 / 20263101:** K1-healthy PASS (healthy: arbiter/A-only 1.003 (95% CI 1.000-1.006) <= 1.02); K2-A-faulted PASS (silent_A: arbiter/A-only 0.535 (95% CI 0.531-0.538) <= 0.6 | sun_A: arbiter/A-only 0.562 (95% CI 0.557-0.567) <= 0.6); K3-fault-elsewhere PASS (silent_B: arbiter/A-only 1.003 (95% CI 1.002-1.006) <= 1.02 | silent_C: arbiter/A-only 1.019 (95% CI 1.012-1.029) <= 1.02); K4-A-and-B FAIL (two_faults: arbiter/A-only 0.509 (95% CI 0.506-0.512) <= 0.8 | two_faults: arbiter/tc-always 1.004 (95% CI 1.003-1.006) <= 1.0); K5-false-switches PASS (healthy: 307 / 576000 tile-frames switched = 0.00053 (95% CI 0.00048-0.00060) <= 0.01); K6-switch-when-A-faulted PASS (pooled over silent_A, sun_A, two_faults: 534885 / 540000 = 0.9905 (95% CI 0.9903-0.9908) >= 0.9 | (reported) silent_A: 285309 / 288000 = 0.9907 | (reported) sun_A: 142301 / 144000 = 0.9882 | (reported) two_faults: 107275 / 108000 = 0.9933)
- **20263002 / 20263102:** K1-healthy PASS (healthy: arbiter/A-only 1.008 (95% CI 1.003-1.015) <= 1.02); K2-A-faulted PASS (silent_A: arbiter/A-only 0.544 (95% CI 0.541-0.548) <= 0.6 | sun_A: arbiter/A-only 0.558 (95% CI 0.554-0.562) <= 0.6); K3-fault-elsewhere FAIL (silent_B: arbiter/A-only 1.018 (95% CI 1.013-1.024) <= 1.02 | silent_C: arbiter/A-only 1.047 (95% CI 1.038-1.060) <= 1.02); K4-A-and-B FAIL (two_faults: arbiter/A-only 0.523 (95% CI 0.520-0.527) <= 0.8 | two_faults: arbiter/tc-always 1.004 (95% CI 1.003-1.006) <= 1.0); K5-false-switches PASS (healthy: 202 / 576000 tile-frames switched = 0.00035 (95% CI 0.00031-0.00040) <= 0.01); K6-switch-when-A-faulted PASS (pooled over silent_A, sun_A, two_faults: 533252 / 540000 = 0.9875 (95% CI 0.9872-0.9878) >= 0.9 | (reported) silent_A: 284491 / 288000 = 0.9878 | (reported) sun_A: 141743 / 144000 = 0.9843 | (reported) two_faults: 107018 / 108000 = 0.9909)
- **20263003 / 20263103:** K1-healthy PASS (healthy: arbiter/A-only 1.002 (95% CI 1.000-1.004) <= 1.02); K2-A-faulted PASS (silent_A: arbiter/A-only 0.524 (95% CI 0.520-0.528) <= 0.6 | sun_A: arbiter/A-only 0.532 (95% CI 0.527-0.536) <= 0.6); K3-fault-elsewhere PASS (silent_B: arbiter/A-only 1.004 (95% CI 1.002-1.007) <= 1.02 | silent_C: arbiter/A-only 1.011 (95% CI 1.009-1.015) <= 1.02); K4-A-and-B FAIL (two_faults: arbiter/A-only 0.517 (95% CI 0.513-0.520) <= 0.8 | two_faults: arbiter/tc-always 1.008 (95% CI 1.007-1.010) <= 1.0); K5-false-switches PASS (healthy: 347 / 576000 tile-frames switched = 0.00060 (95% CI 0.00054-0.00067) <= 0.01); K6-switch-when-A-faulted PASS (pooled over silent_A, sun_A, two_faults: 534102 / 540000 = 0.9891 (95% CI 0.9888-0.9894) >= 0.9 | (reported) silent_A: 284902 / 288000 = 0.9892 | (reported) sun_A: 142076 / 144000 = 0.9866 | (reported) two_faults: 107124 / 108000 = 0.9919)

### Depth RMSE, frames 10-39 (m) - pooled

| method | healthy | silent_A | sun_A | silent_B | silent_C | two_faults |
|---|---|---|---|---|---|---|
| arbiter | 0.0210 | 0.1605 | 0.1057 | 0.0211 | 0.0214 | 0.1036 |
| A-only | 0.0209 | 0.3006 | 0.1923 | 0.0209 | 0.0209 | 0.2006 |
| equal | 0.0509 | 0.1766 | 0.1177 | 0.0833 | 0.0841 | 0.1308 |
| static | 0.0241 | 0.2469 | 0.1576 | 0.0330 | 0.0342 | 0.1664 |
| tc-always | 0.0220 | 0.1589 | 0.1048 | 0.0247 | 0.0260 | 0.1030 |
| oracle | 0.0155 | 0.1396 | 0.0893 | 0.0169 | 0.0176 | 0.0917 |

### RMSE ratios (paired bootstrap 95% CI) - pooled

| ratio | healthy | silent_A | sun_A | silent_B | silent_C | two_faults |
|---|---|---|---|---|---|---|
| arbiter / A-only | 1.004 (1.002-1.006) | 0.534 (0.532-0.536) | 0.549 (0.547-0.552) | 1.008 (1.006-1.010) | 1.024 (1.020-1.029) | 0.517 (0.515-0.519) |
| arbiter / equal | 0.413 (0.405-0.421) | 0.909 (0.907-0.911) | 0.898 (0.896-0.900) | 0.253 (0.252-0.255) | 0.255 (0.253-0.257) | 0.792 (0.790-0.794) |
| arbiter / static | 0.873 (0.865-0.881) | 0.650 (0.647-0.652) | 0.671 (0.668-0.674) | 0.639 (0.636-0.642) | 0.627 (0.623-0.630) | 0.623 (0.621-0.625) |
| arbiter / tc-always | 0.956 (0.950-0.962) | 1.010 (1.009-1.010) | 1.008 (1.007-1.009) | 0.853 (0.846-0.860) | 0.826 (0.820-0.832) | 1.006 (1.005-1.007) |
| arbiter / oracle | 1.353 (1.347-1.359) | 1.150 (1.146-1.154) | 1.183 (1.179-1.188) | 1.247 (1.242-1.252) | 1.220 (1.213-1.226) | 1.130 (1.127-1.134) |

### CNN tile evaluations per frame (change-triggered; mean over frames 0-39) - pooled

| method | healthy | silent_A | sun_A | silent_B | silent_C | two_faults |
|---|---|---|---|---|---|---|
| arbiter | 27.35 | 29.57 | 28.40 | 27.35 | 27.35 | 28.32 |
| A-only | 27.35 | 38.40 | 32.26 | 27.35 | 27.35 | 32.08 |
| equal | 26.63 | 36.47 | 30.77 | 33.26 | 33.42 | 33.61 |
| static | 26.47 | 37.94 | 31.41 | 28.70 | 28.89 | 32.42 |
| tc-always | 26.54 | 29.36 | 27.80 | 27.11 | 27.20 | 28.10 |
| oracle | 25.89 | 27.90 | 26.69 | 26.01 | 26.10 | 26.98 |

### Arbiter switching - pooled

| | healthy | silent_A | sun_A | silent_B | silent_C | two_faults |
|---|---|---|---|---|---|---|
| switched / all tile-frames | 0.0005 | 0.5642 | 0.2850 | 0.0005 | 0.0010 | 0.2083 |
| switched / A-faulted tile-frames | - | 0.9892 | 0.9864 | - | - | 0.9920 |

### Depth RMSE, frames 10-39 (m) - seed 20263001 / 20263101

| method | healthy | silent_A | sun_A | silent_B | silent_C | two_faults |
|---|---|---|---|---|---|---|
| arbiter | 0.0198 | 0.1536 | 0.1025 | 0.0198 | 0.0202 | 0.0981 |
| A-only | 0.0198 | 0.2874 | 0.1825 | 0.0198 | 0.0198 | 0.1929 |
| equal | 0.0469 | 0.1656 | 0.1096 | 0.0747 | 0.0758 | 0.1218 |
| static | 0.0231 | 0.2359 | 0.1494 | 0.0299 | 0.0309 | 0.1597 |
| tc-always | 0.0217 | 0.1522 | 0.1018 | 0.0243 | 0.0257 | 0.0977 |
| oracle | 0.0151 | 0.1356 | 0.0873 | 0.0165 | 0.0171 | 0.0891 |

### RMSE ratios (paired bootstrap 95% CI) - seed 20263001 / 20263101

| ratio | healthy | silent_A | sun_A | silent_B | silent_C | two_faults |
|---|---|---|---|---|---|---|
| arbiter / A-only | 1.003 (1.000-1.006) | 0.535 (0.531-0.538) | 0.562 (0.557-0.567) | 1.003 (1.002-1.006) | 1.019 (1.012-1.029) | 0.509 (0.506-0.512) |
| arbiter / equal | 0.423 (0.408-0.438) | 0.928 (0.925-0.931) | 0.935 (0.933-0.938) | 0.266 (0.262-0.269) | 0.266 (0.262-0.270) | 0.806 (0.803-0.808) |
| arbiter / static | 0.859 (0.845-0.872) | 0.651 (0.647-0.656) | 0.686 (0.680-0.692) | 0.665 (0.658-0.671) | 0.652 (0.646-0.659) | 0.615 (0.612-0.618) |
| arbiter / tc-always | 0.915 (0.912-0.917) | 1.009 (1.008-1.010) | 1.006 (1.005-1.008) | 0.817 (0.811-0.824) | 0.785 (0.778-0.792) | 1.004 (1.003-1.006) |
| arbiter / oracle | 1.310 (1.307-1.315) | 1.133 (1.126-1.140) | 1.174 (1.166-1.183) | 1.203 (1.200-1.205) | 1.179 (1.171-1.190) | 1.102 (1.097-1.108) |

### CNN tile evaluations per frame (change-triggered; mean over frames 0-39) - seed 20263001 / 20263101

| method | healthy | silent_A | sun_A | silent_B | silent_C | two_faults |
|---|---|---|---|---|---|---|
| arbiter | 27.30 | 29.54 | 28.35 | 27.30 | 27.30 | 28.29 |
| A-only | 27.30 | 38.44 | 32.23 | 27.30 | 27.30 | 32.08 |
| equal | 26.58 | 36.56 | 30.79 | 33.26 | 33.43 | 33.63 |
| static | 26.41 | 37.98 | 31.38 | 28.67 | 28.87 | 32.41 |
| tc-always | 26.47 | 29.32 | 27.73 | 27.05 | 27.13 | 28.05 |
| oracle | 25.82 | 27.85 | 26.62 | 25.94 | 26.02 | 26.92 |

### Arbiter switching - seed 20263001 / 20263101

| | healthy | silent_A | sun_A | silent_B | silent_C | two_faults |
|---|---|---|---|---|---|---|
| switched / all tile-frames | 0.0005 | 0.5654 | 0.2860 | 0.0005 | 0.0010 | 0.2085 |
| switched / A-faulted tile-frames | - | 0.9907 | 0.9882 | - | - | 0.9933 |

### Depth RMSE, frames 10-39 (m) - seed 20263002 / 20263102

| method | healthy | silent_A | sun_A | silent_B | silent_C | two_faults |
|---|---|---|---|---|---|---|
| arbiter | 0.0192 | 0.1618 | 0.1061 | 0.0194 | 0.0199 | 0.1038 |
| A-only | 0.0190 | 0.2973 | 0.1900 | 0.0190 | 0.0190 | 0.1984 |
| equal | 0.0532 | 0.1753 | 0.1172 | 0.0835 | 0.0842 | 0.1302 |
| static | 0.0236 | 0.2442 | 0.1556 | 0.0314 | 0.0325 | 0.1645 |
| tc-always | 0.0218 | 0.1603 | 0.1054 | 0.0252 | 0.0264 | 0.1034 |
| oracle | 0.0150 | 0.1376 | 0.0877 | 0.0162 | 0.0167 | 0.0900 |

### RMSE ratios (paired bootstrap 95% CI) - seed 20263002 / 20263102

| ratio | healthy | silent_A | sun_A | silent_B | silent_C | two_faults |
|---|---|---|---|---|---|---|
| arbiter / A-only | 1.008 (1.003-1.015) | 0.544 (0.541-0.548) | 0.558 (0.554-0.562) | 1.018 (1.013-1.024) | 1.047 (1.038-1.060) | 0.523 (0.520-0.527) |
| arbiter / equal | 0.361 (0.351-0.371) | 0.923 (0.920-0.926) | 0.905 (0.903-0.907) | 0.232 (0.229-0.235) | 0.237 (0.234-0.240) | 0.798 (0.795-0.801) |
| arbiter / static | 0.814 (0.804-0.825) | 0.663 (0.659-0.666) | 0.682 (0.677-0.686) | 0.616 (0.611-0.622) | 0.613 (0.608-0.620) | 0.631 (0.628-0.635) |
| arbiter / tc-always | 0.879 (0.876-0.881) | 1.010 (1.009-1.011) | 1.006 (1.005-1.007) | 0.770 (0.763-0.777) | 0.755 (0.749-0.761) | 1.004 (1.003-1.006) |
| arbiter / oracle | 1.282 (1.275-1.291) | 1.177 (1.171-1.183) | 1.210 (1.201-1.218) | 1.198 (1.191-1.205) | 1.193 (1.181-1.206) | 1.154 (1.148-1.159) |

### CNN tile evaluations per frame (change-triggered; mean over frames 0-39) - seed 20263002 / 20263102

| method | healthy | silent_A | sun_A | silent_B | silent_C | two_faults |
|---|---|---|---|---|---|---|
| arbiter | 27.37 | 29.58 | 28.42 | 27.37 | 27.37 | 28.31 |
| A-only | 27.37 | 38.37 | 32.27 | 27.37 | 27.37 | 32.06 |
| equal | 26.64 | 36.41 | 30.74 | 33.30 | 33.45 | 33.59 |
| static | 26.51 | 37.92 | 31.43 | 28.71 | 28.89 | 32.41 |
| tc-always | 26.58 | 29.36 | 27.83 | 27.15 | 27.24 | 28.11 |
| oracle | 25.93 | 27.91 | 26.72 | 26.06 | 26.14 | 27.01 |

### Arbiter switching - seed 20263002 / 20263102

| | healthy | silent_A | sun_A | silent_B | silent_C | two_faults |
|---|---|---|---|---|---|---|
| switched / all tile-frames | 0.0004 | 0.5628 | 0.2839 | 0.0004 | 0.0010 | 0.2079 |
| switched / A-faulted tile-frames | - | 0.9878 | 0.9843 | - | - | 0.9909 |

### Depth RMSE, frames 10-39 (m) - seed 20263003 / 20263103

| method | healthy | silent_A | sun_A | silent_B | silent_C | two_faults |
|---|---|---|---|---|---|---|
| arbiter | 0.0238 | 0.1657 | 0.1084 | 0.0238 | 0.0240 | 0.1086 |
| A-only | 0.0237 | 0.3164 | 0.2039 | 0.0237 | 0.0237 | 0.2101 |
| equal | 0.0525 | 0.1881 | 0.1257 | 0.0908 | 0.0917 | 0.1397 |
| static | 0.0255 | 0.2601 | 0.1671 | 0.0373 | 0.0387 | 0.1747 |
| tc-always | 0.0224 | 0.1641 | 0.1071 | 0.0247 | 0.0258 | 0.1077 |
| oracle | 0.0165 | 0.1454 | 0.0928 | 0.0180 | 0.0189 | 0.0959 |

### RMSE ratios (paired bootstrap 95% CI) - seed 20263003 / 20263103

| ratio | healthy | silent_A | sun_A | silent_B | silent_C | two_faults |
|---|---|---|---|---|---|---|
| arbiter / A-only | 1.002 (1.000-1.004) | 0.524 (0.520-0.528) | 0.532 (0.527-0.536) | 1.004 (1.002-1.007) | 1.011 (1.009-1.015) | 0.517 (0.513-0.520) |
| arbiter / equal | 0.453 (0.438-0.468) | 0.881 (0.877-0.885) | 0.862 (0.860-0.864) | 0.262 (0.259-0.265) | 0.262 (0.259-0.264) | 0.777 (0.775-0.781) |
| arbiter / static | 0.931 (0.918-0.944) | 0.637 (0.633-0.642) | 0.648 (0.644-0.654) | 0.638 (0.633-0.642) | 0.619 (0.615-0.623) | 0.622 (0.618-0.626) |
| arbiter / tc-always | 1.058 (1.053-1.063) | 1.010 (1.009-1.011) | 1.011 (1.011-1.012) | 0.963 (0.954-0.971) | 0.928 (0.921-0.935) | 1.008 (1.007-1.010) |
| arbiter / oracle | 1.442 (1.440-1.446) | 1.140 (1.133-1.147) | 1.168 (1.160-1.176) | 1.320 (1.317-1.324) | 1.272 (1.268-1.277) | 1.133 (1.127-1.139) |

### CNN tile evaluations per frame (change-triggered; mean over frames 0-39) - seed 20263003 / 20263103

| method | healthy | silent_A | sun_A | silent_B | silent_C | two_faults |
|---|---|---|---|---|---|---|
| arbiter | 27.38 | 29.61 | 28.43 | 27.38 | 27.38 | 28.35 |
| A-only | 27.38 | 38.38 | 32.28 | 27.38 | 27.38 | 32.09 |
| equal | 26.66 | 36.45 | 30.78 | 33.23 | 33.38 | 33.61 |
| static | 26.50 | 37.91 | 31.43 | 28.73 | 28.90 | 32.43 |
| tc-always | 26.57 | 29.40 | 27.84 | 27.14 | 27.23 | 28.13 |
| oracle | 25.92 | 27.95 | 26.72 | 26.04 | 26.13 | 27.01 |

### Arbiter switching - seed 20263003 / 20263103

| | healthy | silent_A | sun_A | silent_B | silent_C | two_faults |
|---|---|---|---|---|---|---|
| switched / all tile-frames | 0.0006 | 0.5644 | 0.2850 | 0.0006 | 0.0011 | 0.2086 |
| switched / A-faulted tile-frames | - | 0.9892 | 0.9866 | - | - | 0.9919 |

## Calibration (healthy static, seed 31, 200 trials; Phase C's frozen procedure)

k_arb 0.8678; tau_d 0.0425 m; static variances A 0.00066, B 0.00364, C 0.00341
