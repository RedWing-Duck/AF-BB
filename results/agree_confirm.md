# Phase A results (criteria 6dbd4fa, code 24bfed8, 900 trials per cell pooled over 3 seeds)

## Pre-registered criteria (pooled)

| id | result | detail |
|---|---|---|
| A1-silent-single | PASS | silent_uniform_B: ct-agree/ct-conf 0.748 (95% CI 0.732-0.764) <= 0.85<br>silent_structured_B: ct-agree/ct-conf 0.701 (95% CI 0.686-0.717) <= 0.85<br>silent_intermittent_B: ct-agree/ct-conf 0.788 (95% CI 0.770-0.806) <= 0.85 |
| A2-two-silent | PASS | two_silent: ct-agree/ct-conf 0.742 (95% CI 0.740-0.745) <= 0.85 |
| A3-healthy | PASS | healthy: ct-agree/ct-conf 0.877 (95% CI 0.856-0.901) <= 1.05 |
| A4-sun | PASS | sun_moderate_A: ct-agree/ct-conf 1.172 (95% CI 1.168-1.176) <= 1.25 |
| A5-vs-grubbs | PASS | healthy: ct-agree/ct-grubbs-fusion 0.883 (95% CI 0.874-0.892) <= 1.05<br>sun_moderate_A: ct-agree/ct-grubbs-fusion 1.046 (95% CI 1.045-1.047) <= 1.05<br>silent_uniform_B: ct-agree/ct-grubbs-fusion 0.994 (95% CI 0.984-1.004) <= 1.05<br>silent_structured_B: ct-agree/ct-grubbs-fusion 0.928 (95% CI 0.917-0.938) <= 1.05<br>silent_intermittent_B: ct-agree/ct-grubbs-fusion 0.956 (95% CI 0.946-0.966) <= 1.05<br>two_silent: ct-agree/ct-grubbs-fusion 1.038 (95% CI 1.036-1.039) <= 1.05 |

## Per seed

| seed (CNN / trials) | A1-silent-single | A2-two-silent | A3-healthy | A4-sun | A5-vs-grubbs |
|---|---|---|---|---|---|
| 20262001 / 20262101 | PASS | PASS | PASS | PASS | PASS |
| 20262002 / 20262102 | PASS | PASS | PASS | PASS | FAIL |
| 20262003 / 20262103 | PASS | PASS | PASS | PASS | PASS |

## Per-pixel RMSE, frames 10-29 (m), pooled

| method | healthy | sun_moderate_A | silent_uniform_B | silent_structured_B | silent_intermittent_B | two_silent |
|---|---|---|---|---|---|---|
| ct-conf | 0.0432 | 0.1295 | 0.0563 | 0.0551 | 0.0513 | 0.2090 |
| ct-agree | 0.0379 | 0.1518 | 0.0422 | 0.0386 | 0.0405 | 0.1552 |
| ct-grubbs-fusion | 0.0429 | 0.1452 | 0.0424 | 0.0416 | 0.0423 | 0.1496 |
| full-gpu | 0.0417 | 0.1287 | 0.0518 | 0.0510 | 0.0479 | 0.2070 |

## RMSE ratios, pooled (paired bootstrap 95% CI over trials)

| ratio | healthy | sun_moderate_A | silent_uniform_B | silent_structured_B | silent_intermittent_B | two_silent |
|---|---|---|---|---|---|---|
| ct-agree / ct-conf | 0.877 (0.856-0.901) | 1.172 (1.168-1.176) | 0.748 (0.732-0.764) | 0.701 (0.686-0.717) | 0.788 (0.770-0.806) | 0.742 (0.740-0.745) |
| ct-grubbs-fusion / ct-conf | 0.993 (0.972-1.016) | 1.121 (1.117-1.125) | 0.753 (0.741-0.766) | 0.756 (0.745-0.768) | 0.824 (0.810-0.839) | 0.716 (0.714-0.718) |
| ct-agree / ct-grubbs-fusion | 0.883 (0.874-0.892) | 1.046 (1.045-1.047) | 0.994 (0.984-1.004) | 0.928 (0.917-0.938) | 0.956 (0.946-0.966) | 1.038 (1.036-1.039) |
| full-gpu / ct-conf | 0.965 (0.963-0.967) | 0.993 (0.993-0.993) | 0.920 (0.917-0.923) | 0.926 (0.924-0.929) | 0.933 (0.930-0.936) | 0.990 (0.990-0.990) |
| ct-agree / full-gpu | 0.909 (0.885-0.934) | 1.180 (1.176-1.184) | 0.814 (0.794-0.833) | 0.757 (0.739-0.776) | 0.845 (0.824-0.866) | 0.750 (0.747-0.752) |

## RMSE ratios per seed (point estimates)

| seed | ratio | healthy | sun_moderate_A | silent_uniform_B | silent_structured_B | silent_intermittent_B | two_silent |
|---|---|---|---|---|---|---|---|
| 20262001 | ct-agree / ct-conf | 1.011 | 1.209 | 0.777 | 0.727 | 0.846 | 0.732 |
| 20262001 | ct-agree / ct-grubbs-fusion | 0.884 | 1.041 | 1.003 | 0.948 | 0.969 | 1.036 |
| 20262002 | ct-agree / ct-conf | 0.872 | 1.191 | 0.751 | 0.703 | 0.795 | 0.760 |
| 20262002 | ct-agree / ct-grubbs-fusion | 0.890 | 1.055 | 0.989 | 0.926 | 0.954 | 1.048 |
| 20262003 | ct-agree / ct-conf | 0.805 | 1.124 | 0.723 | 0.679 | 0.740 | 0.735 |
| 20262003 | ct-agree / ct-grubbs-fusion | 0.877 | 1.041 | 0.991 | 0.912 | 0.947 | 1.029 |

## Chair misses (trials, pooled; Wilson 95% CI)

| method | healthy | sun_moderate_A | silent_uniform_B | silent_structured_B | silent_intermittent_B | two_silent |
|---|---|---|---|---|---|---|
| ct-conf | 0 / 900 (0.000-0.004) | 0 / 900 (0.000-0.004) | 0 / 900 (0.000-0.004) | 0 / 900 (0.000-0.004) | 0 / 900 (0.000-0.004) | 0 / 900 (0.000-0.004) |
| ct-agree | 0 / 900 (0.000-0.004) | 0 / 900 (0.000-0.004) | 0 / 900 (0.000-0.004) | 0 / 900 (0.000-0.004) | 0 / 900 (0.000-0.004) | 0 / 900 (0.000-0.004) |
| ct-grubbs-fusion | 0 / 900 (0.000-0.004) | 0 / 900 (0.000-0.004) | 0 / 900 (0.000-0.004) | 0 / 900 (0.000-0.004) | 0 / 900 (0.000-0.004) | 0 / 900 (0.000-0.004) |
| full-gpu | 0 / 900 (0.000-0.004) | 0 / 900 (0.000-0.004) | 0 / 900 (0.000-0.004) | 0 / 900 (0.000-0.004) | 0 / 900 (0.000-0.004) | 0 / 900 (0.000-0.004) |

## CPU per frame (us, fusion + scheduling bookkeeping, mean over seeds)

| method | healthy | sun_moderate_A | silent_uniform_B | silent_structured_B | silent_intermittent_B | two_silent |
|---|---|---|---|---|---|---|
| ct-conf | 97 | 97 | 98 | 97 | 98 | 97 |
| ct-agree | 1780 | 1802 | 1784 | 1779 | 1798 | 1789 |
| ct-grubbs-fusion | 1712 | 1737 | 1713 | 1711 | 1739 | 1715 |
| full-gpu | 70 | 71 | 71 | 71 | 71 | 70 |
