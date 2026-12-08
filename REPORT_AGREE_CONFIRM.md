# Phase A: agreement fusion confirmed on new seeds; it beats Grubbs fusion in 3 of 6 conditions

**Pre-registered:** `criteria/agree_confirm.yaml`, commit `6dbd4fa`. It was first committed in `e4286e6`; `6dbd4fa` only adds the
disclosure of a timing-only smoke test. Both commits came before any real run, and nothing was amended after the run
started. **Code:** `usecases/agree.py` → `usecases/tof_twosensor.py`, code commit `24bfed8` (stored with every seed's results).
**Raw results:** `results/agree_confirm_seed0.json` to `seed2.json`, pooled in `results/agree_confirm.json`; tables in
`results/agree_confirm.md`. **Seeds** (all new): CNNs 20262001, 20262002 and 20262003, trained on healthy data before the run and
committed in `24bfed8`, with trial seeds 20262101–20262103. 3 seeds × 300 trials per condition = 900 per cell.

**Setting:** the precision-relay realism model, unchanged:
- camera B 5 cm to the side of A, reprojected with the RA1 leak filter;
- ±20% confidence miscalibration per trial and camera;
- camera B at 2× A's noise;
- a slow moving chair, with faults in frames 10–29.

Every method uses change-triggered scheduling, the CNN on 24 of 48 tiles, and fused raw depth on skipped tiles.

**Methods:**
- **ct-conf:** confidence fusion.
- **ct-agree:** agreement fusion, frozen from the realism study. The code change that added Grubbs fusion left it unchanged: the
  pre-change and post-change runs give identical per-trial errors for all realism methods (PROVENANCE.md).
- **ct-grubbs-fusion:** new. Each camera's noise is var(dX) − cov(dA, dB), computed from frame-to-frame changes with amendment 4's
  estimator, with no gate and no confidence input.
- **full-gpu:** the reference, with confidence fusion and the CNN on all tiles.

## Pre-registered criteria

| criterion | result | pooled (900 trials per condition; paired bootstrap 95% CI) |
|---|---|---|
| A1: silent uniform, structured and intermittent: agreement RMSE ≤ 0.85 × confidence fusion | **PASS** | uniform 0.748 (0.732–0.764)<br>structured 0.701 (0.686–0.717)<br>intermittent 0.788 (0.770–0.806) |
| A2: two silent faults: agreement RMSE ≤ 0.85 × confidence fusion | **PASS** | 0.742 (0.740–0.745) |
| A3: healthy: agreement RMSE ≤ 1.05 × confidence fusion | **PASS** | 0.877 (0.856–0.901) |
| A4: sunlight on A: agreement RMSE ≤ 1.25 × confidence fusion | **PASS** | 1.172 (1.168–1.176) |
| A5: agreement RMSE ≤ 1.05 × Grubbs fusion in every condition | **PASS** (narrowly in two conditions) | healthy 0.883 (0.874–0.892)<br>sunlight 1.046 (1.045–1.047)<br>uniform 0.994 (0.984–1.004)<br>structured 0.928 (0.917–0.938)<br>intermittent 0.956 (0.946–0.966)<br>two_silent 1.038 (1.036–1.039) |

**All 5 criteria pass on the pooled point estimates. Under the stop rule (A1 and A2 pass), Phase B may run.**

## Per seed

| seed (CNN / trials) | A1 | A2 | A3 | A4 | A5 |
|---|---|---|---|---|---|
| 20262001 / 20262101 | PASS | PASS | PASS | PASS | PASS |
| 20262002 / 20262102 | PASS | PASS | PASS | PASS | **FAIL** (sunlight 1.055; two_silent 1.048 passes) |
| 20262003 / 20262103 | PASS | PASS | PASS | PASS | PASS |

| seed | agreement / confidence: healthy, sunlight, uniform, structured, intermittent, two_silent | agreement / Grubbs: same order |
|---|---|---|
| 20262001 | 1.011, 1.209, 0.777, 0.727, 0.846, 0.732 | 0.884, 1.041, 1.003, 0.948, 0.969, 1.036 |
| 20262002 | 0.872, 1.191, 0.751, 0.703, 0.795, 0.760 | 0.890, 1.055, 0.989, 0.926, 0.954, 1.048 |
| 20262003 | 0.805, 1.124, 0.723, 0.679, 0.740, 0.735 | 0.877, 1.041, 0.991, 0.912, 0.947, 1.029 |

A1–A4 pass in every seed. The healthy ratio varies most between seeds (0.805–1.011), because confidence fusion's healthy error
depends on the CNN: 0.0350, 0.0445 and 0.0489 m across the three seeds. Agreement fusion's healthy error is steadier: 0.0354, 0.0388
and 0.0393 m.

## Per-pixel RMSE, frames 10–29 (m), pooled

| method | healthy | sun_moderate_A | silent_uniform_B | silent_structured_B | silent_intermittent_B | two_silent |
|---|---|---|---|---|---|---|
| ct-conf | 0.0432 | **0.1295** | 0.0563 | 0.0551 | 0.0513 | 0.2090 |
| ct-agree | **0.0379** | 0.1518 | **0.0422** | **0.0386** | **0.0405** | 0.1552 |
| ct-grubbs-fusion | 0.0429 | 0.1452 | 0.0424 | 0.0416 | 0.0423 | **0.1496** |
| full-gpu (reference) | 0.0417 | 0.1287 | 0.0518 | 0.0510 | 0.0479 | 0.2070 |

Other pooled ratios (95% CI):
- **Grubbs / confidence:** 0.993 (0.972–1.016) healthy, 1.121 sunlight, 0.753 uniform, 0.756 structured, 0.824 intermittent,
  0.716 two_silent.
- **Agreement / full GPU:** 0.909 healthy, 1.180 sunlight, 0.814 uniform, 0.757 structured, 0.845 intermittent, 0.750 two_silent.
  Agreement fusion at half GPU beats confidence fusion at full GPU everywhere except sunlight.
- **Full GPU / confidence:** 0.920–0.993.

## Agreement fusion vs the classic method (Grubbs)

A5 passes by its threshold, but Grubbs fusion matches or beats agreement fusion in half the conditions.

- **Agreement fusion adds nothing over Grubbs fusion under uniform silent interference.** It is a tie: 0.994, with a CI of
  0.984–1.004 that includes 1.
- **Grubbs fusion beats agreement fusion in two conditions.** Under two silent faults at once, agreement fusion's error is 1.038×
  Grubbs's (0.1552 vs 0.1496 m). Under sunlight on A it is 1.046× (0.1518 vs 0.1452 m). Both are just under the pre-registered 1.05
  limit, and sunlight goes over it in seed 20262002 (1.055).
- **Agreement fusion does add something in the other three conditions:**
  - healthy: 0.883 of Grubbs's error (0.0379 vs 0.0429 m);
  - structured interference: 0.928;
  - intermittent interference: 0.956.

  On healthy frames Grubbs fusion is no better than confidence fusion (0.993), while agreement fusion is 0.877.

So most of agreement fusion's gain over confidence fusion under silent faults is available from the classic two-instrument estimate.
What agreement fusion adds is:
- better healthy accuracy under camera offset;
- somewhat better tracking of spatially structured and on/off interference.

The run does not show why. A plausible reading, not tested here, is that agreement fusion's winsorized EWMA of the A−B residual
responds to the offset's edge misregistration and to the fault's on/off switching differently from Grubbs's plain moment EWMAs.

## Every loss or tie

- **Agreement vs confidence fusion:** agreement fusion loses under visible sunlight on A (1.172×, 0.1518 vs 0.1295 m). This is the
  bounded loss the criteria expected where confidence is honest, and it is within A4's 1.25 limit in every seed (1.124–1.209). In
  seed 20262001, healthy is a near-tie (1.011).
- **Agreement vs Grubbs fusion:**
  - loses under sunlight (1.046) and two silent faults (1.038);
  - ties under uniform silent interference (0.994, CI includes 1).
- **Agreement vs full GPU:** agreement fusion loses only under sunlight (1.180).
- **Chair misses:** a tie. Every method missed the chair in 0 of 900 trials in every condition (95% CI 0.000–0.004), so this metric
  cannot separate the methods.
- **CPU:** agreement fusion costs about 1.8 ms per frame and Grubbs fusion about 1.7 ms, against about 0.1 ms for confidence fusion.
  Both warp the previous frame. These are measured Python times for the fusion and bookkeeping, not an optimised implementation.

## Comparison with the realism study (where this came from)

The realism study (REPORT_REALISM.md in precision-relay; CNNs 20261009–11) is where agreement fusion's advantage first appeared.

| agreement / confidence | healthy | uniform | structured | intermittent | two_silent | sunlight |
|---|---|---|---|---|---|---|
| realism study (pooled, from its RMSE table) | 0.829 | 0.739 | 0.692 | 0.774 | 0.744 | 1.138 |
| Phase A, new seeds | 0.877 | 0.748 | 0.701 | 0.788 | 0.742 | 1.172 |

The advantage under silent faults holds on new seeds to within 0.02 in every silent condition. The realism study's ratios are
computed here from its reported pooled RMSEs.

## Conclusion

Agreement fusion's realism-study advantage is confirmed on three new seeds. Its error is 0.70–0.79× confidence fusion's under every
single silent fault on camera B, 0.74× with two silent faults at once, and 0.88× on healthy frames. It costs 1.17× under honest
visible sunlight. All five pre-registered criteria pass.

It is only partly more than the classic two-instrument method:
- Grubbs fusion gets about the same gain under uniform silent interference;
- Grubbs fusion does better with two silent faults at once and under sunlight;
- agreement fusion wins on healthy frames and under structured and intermittent interference.

The stop rule is not triggered, so Phase B (black-box sensors) goes ahead as a single-seed first pass.
