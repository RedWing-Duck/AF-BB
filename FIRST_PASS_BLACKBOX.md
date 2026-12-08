# Phase B first pass: black-box sensors. Triple collocation names the faulted camera, but 3 of 5 criteria fail

**Status:** a single-seed first pass. I've stopped here for review; no second pass or amendment has been run.

**Pre-registered:** `criteria/agree_blackbox.yaml`, commit `1e4480e`. It was first committed in `1ea98a9`; `1e4480e` adds only the
disclosure of a timing-only smoke test. Both commits came before the run. **Code:** `usecases/blackbox.py`, code commit `74c0d22`,
stored with every condition's results. **Seed:** CNN 20262201 (trained on healthy data and committed before the run), trial seed
20262301, 300 trials per condition. **Raw results:** `results/blackbox_first_pass_<condition>.json`, combined in
`results/blackbox_first_pass.{json,md}`.

**Setting:** Phase A had two cameras and confidence outputs. Phase B changes this:
- **Three cameras.** A is the reference view. B is 5 cm to its left (2× A's noise) and C 5 cm to its right (1.5× A's noise). B and C
  are reprojected into A's view with the realism code, including the RA1 filter. Where a reprojection is invalid, the pixel takes
  A's value.
- **No confidence output.** Fusion sees depth only. The CNN's noise input is each method's own estimate of its fused noise.
- **Every fault is silent.**

Methods:
- **equal:** equal weights on A, B and C.
- **static:** fixed weights from healthy calibration.
- **agree-2** and **grubbs-2:** Phase A's agreement and Grubbs fusion, unchanged, on cameras A and B.
- **tc-3:** triple collocation on A, B and C, with agreement fusion's EWMA estimator.
- **oracle:** weights from each camera's true noise.

## Pre-registered criteria

| criterion | result | seed 0, 300 trials (paired bootstrap 95% CI) |
|---|---|---|
| B1: every faulted condition: TC RMSE ≤ 0.8 × equal AND ≤ 0.8 × static | **FAIL** | see the table below |
| B2: healthy: TC RMSE ≤ 1.05 × static | **FAIL** | 1.073 (1.068–1.077) |
| B3: TC names the faulted camera in ≥ 90% of tile-frames during single-camera faults | **PASS** | 1,152,993 / 1,172,256 = **0.984** (Wilson 0.983–0.984) |
| B4: two faults: TC RMSE ≤ 2-camera agreement fusion | **PASS** | 0.975 (0.973–0.978) |
| B5: every condition: TC RMSE ≤ 1.2 × oracle | **FAIL** | fails in silent_A 1.312, sun_A 1.263 and two_faults 1.297; the "oracle" is not an upper bound here (see below) |

**B1 in detail** (TC's RMSE as a fraction of each baseline's; threshold 0.8):

| condition | TC / equal | TC / static |
|---|---|---|
| silent_A | 1.009 ✗ | 0.745 ✓ |
| silent_B | 0.360 ✓ | 0.7998 ✓ (by 0.0002; CI 0.794–0.805) |
| silent_C | 0.364 ✓ | 0.774 ✓ |
| sun_A | 1.043 ✗ | 0.773 ✓ |
| intermittent_B | 0.427 ✓ | 0.891 ✗ |
| two_faults | 0.946 ✗ | 0.743 ✓ |

**B3 per condition** (reported, not criteria):

| condition | named correctly | named A / B / C |
|---|---|---|
| silent_A | 1.000 | 287,932 / 22 / 46 |
| silent_B | 0.983 | 3,153 / 283,206 / 1,641 |
| silent_C | 0.981 | 4,901 / 567 / 282,532 |
| sun_A | 1.000 | 143,957 / 19 / 24 |
| intermittent_B | 0.946 | 5,767 / 155,366 / 3,123 |

**Two criteria pass (B3, B4) and three fail (B1, B2, B5).**

## Per-pixel RMSE, frames 10–29 (m)

| method | healthy | silent_A | silent_B | silent_C | sun_A | intermittent_B | two_faults |
|---|---|---|---|---|---|---|---|
| equal | 0.0306 | 0.2310 | 0.0720 | 0.0720 | **0.1442** | 0.0586 | 0.1637 |
| static | **0.0204** | 0.3126 | 0.0324 | 0.0339 | 0.1945 | 0.0281 | 0.2083 |
| agree-2 (A, B) | 0.0298 | 0.2372 | 0.0362 | 0.0298 | 0.1531 | 0.0352 | 0.1588 |
| grubbs-2 (A, B) | 0.0361 | 0.2315 | 0.0340 | 0.0361 | 0.1498 | 0.0343 | 0.1557 |
| tc-3 (A, B, C) | 0.0219 | 0.2330 | **0.0259** | **0.0262** | 0.1503 | **0.0250** | **0.1548** |
| oracle (true noise) | 0.0500 | **0.1777** | 0.0412 | 0.0338 | 0.1190 | 0.0450 | 0.1194 |

The oracle row is bold only where it is actually lowest.

Ratios with 95% CIs for every pair are in `results/blackbox_first_pass.md`. Selected ratios:

| ratio | healthy | silent_A | silent_B | silent_C | sun_A | intermittent_B | two_faults |
|---|---|---|---|---|---|---|---|
| TC / agree-2 | 0.734 | 0.982 | 0.715 | 0.879 | 0.982 | 0.711 | 0.975 |
| TC / grubbs-2 | 0.606 | 1.006 | 0.763 | 0.726 | 1.004 | 0.730 | 0.994 |
| agree-2 / grubbs-2 | 0.826 | 1.025 | 1.067 | 0.826 | 1.023 | 1.027 | 1.020 |
| static / equal | 0.667 | 1.353 | 0.450 | 0.470 | 1.349 | 0.479 | 1.272 |

The two-camera methods don't use camera C, so silent_C is healthy for them: their silent_C and healthy numbers are identical, as
they should be.

**Chair misses:** 0 of 300 for every method in every condition, so this metric cannot separate the methods. **Calibration**
(healthy, seed 31): static variances A 0.00066, B 0.00364, C 0.00341 m²; TC's healthy levels A 0.000204, B 0.00177, C 0.00124 m².

## What the first pass shows

1. **Triple collocation finds the faulted camera without any confidence output.** It names it in 98.4% of fault tile-frames: 100%
   for camera A's faults, 98% for B and C, and 94.6% for the on/off fault.
2. **When B or C is faulted, finding the camera turns into accuracy.** TC's error is 0.36–0.43× equal weighting's and 0.77–0.89×
   static calibration's. TC is also 0.71–0.88× two-camera agreement fusion's error in these conditions, so the third camera is worth
   having.
3. **When the reference camera A is faulted, TC does no better than equal weighting.** TC's error is 1.009× equal's in silent_A and
   1.043× in sun_A, despite naming A correctly 100% of the time.
4. **Healthy: static calibration beats TC** (0.0204 vs 0.0219 m, 1.073×). Its fixed weights are the right ones when nothing changes,
   while TC pays for estimating them on the fly. That is B2's failure.
5. **B4 passes narrowly** (0.975). With A and B faulted in different regions, three cameras beat two only a little.
6. **Two-camera agreement vs Grubbs without confidence:** agreement fusion wins on healthy frames (0.826). Grubbs fusion is 2–7%
   better in every faulted condition that involves A or B. This only partly matches Phase A, where agreement fusion won the
   on/off (intermittent) fault; here Grubbs fusion does (1.027).
7. **CPU (fusion only, Python):** TC about 0.1 ms per frame, since it needs no warp. Agreement and Grubbs fusion need about 1.7 ms,
   equal and static about 0.02 ms.

## Why B1 (A faults) and B5 fail: post-hoc diagnostic, not pre-registered

`diagnostics/blackbox_posthoc.py` was run after the first pass: raw fusion without the CNN, 50 trials of the same trial seed. Output
is in `diagnostics/blackbox_posthoc.log` and `.json`. It splits each method's squared error by pixel class:

| raw fusion, share of squared error | clean pixels | a valid B/C pixel misregistered (> 0.1 m, noise-free) | B or C invalid, no misregistration |
|---|---|---|---|
| pixel share (healthy, silent_A, sun_A) | 0.863 | 0.004 | 0.134 |
| TC, silent_A | 0.019 | 0.039 | **0.942** |
| TC, sun_A | 0.026 | 0.051 | **0.923** |
| oracle, healthy | 0.069 | **0.841** | 0.090 |
| oracle, silent_B | 0.042 | **0.753** | 0.205 |

- **A faults (B1, B5):** the rule I pre-registered is to blame. Where B's or C's reprojection is invalid, that slot takes **A's**
  value, a rule carried over from the two-camera realism model. With three cameras this puts the faulty A into B's or C's place, and
  it gets their weight. That happens on 13% of pixels in any frame (more at depth edges and image borders), and those pixels carry
  92–94% of TC's squared error when A is faulted. Equal weighting and the oracle suffer from the same rule. It does not hurt B or C
  faults, because A is healthy then.
- **The "oracle" is not an upper bound (B5).** Its weights come from each camera's true sensor noise, which knows nothing of
  reprojection misregistration. A valid but misregistered B/C pixel (0.4% of pixels, at depth edges) gets full trust. On healthy
  frames those pixels carry 84% of the oracle's squared error, which puts it at 2.45× static calibration's RMSE. TC and static
  calibration estimate variances from the data, so they absorb misregistration. B5 therefore fails in the conditions where A is
  faulted (both effects together), and passes with the oracle *worse* than TC elsewhere (TC / oracle 0.44–0.78).
- **The RA1 leak filter also hides faults.** Under a silent fault on B, 55% of pixels have B or C invalid, against 13% healthy: the
  filter discards many noisy B pixels and puts A there. This was disclosed in the criteria before the run.
- **Camera A alone is a strong baseline here** (not a pre-registered method; raw fusion in the diagnostic only). A-only raw RMSE is
  0.0245 m on healthy frames and under silent_B, close to TC's 0.0227 and 0.0261 m. Two added cameras with 1.5–2× A's noise, offset
  5 cm, buy little over A alone as long as A is healthy.

These explanations come from a post-hoc diagnostic on raw fusion. They are not pre-registered results, and nothing was changed or
re-run in response.

## Every loss or tie (triple collocation)

- **vs equal weighting:**
  - a tie in silent_A (1.009);
  - a loss under sunlight on A (1.043);
  - only 0.946 in two_faults (threshold 0.8).
- **vs static calibration:**
  - a loss on healthy frames (1.073);
  - 0.891 in intermittent_B (threshold 0.8);
  - silent_B passes by 0.0002 (CI 0.794–0.805).
- **vs the oracle:** a loss in silent_A (1.312), sun_A (1.263) and two_faults (1.297).
- **vs Grubbs fusion on two cameras:** ties in silent_A (1.006), sun_A (1.004) and two_faults (0.994).
- **vs agreement fusion on two cameras:** no losses (0.71–0.98).
- **Chair misses:** a tie at 0 for all methods.

## For review (not done; each would need new pre-registration)

- **Renormalise over valid cameras.** A pixel with no valid reprojection from B or C should drop that camera, not copy A into its
  slot. The diagnostic suggests this is what separates "TC finds A's fault" from "TC fixes A's fault".
- **Redefine the oracle** to include reprojection error, or drop it as an upper bound, and use a confidence-fusion reference instead.
- **Add A-only as a baseline.**
- **Mind the single seed.** This is a first pass on one seed; the pass/fail margins at B1 silent_B (0.7998) and B4 (0.975) are small.

## Answer to the question

When the sensors report nothing, agreement-based precision on three cameras (triple collocation) recovers **which** camera is bad
almost perfectly (98%). It recovers most of the accuracy **when an offset camera fails**: 0.36–0.43× equal weighting's error,
0.77–0.89× static calibration's. On healthy frames it gets within 7% of static calibration.

It recovers **nothing when the reference-view camera fails** (1.01–1.04× equal weighting's error). The diagnostic points at the
pre-registered fill rule for invalid reprojections, not at triple collocation itself. Three of five pre-registered criteria fail.
