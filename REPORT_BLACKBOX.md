# Phase B2: corrected black-box design. Triple collocation fixes a faulted reference camera, but loses to camera A alone when A is healthy

**Status:** final for this pre-registration. I've stopped here for review.

**Pre-registered:** `criteria/agree_blackbox2.yaml`, commit `e7719d2`. It was first committed in `e28dd23`; `e7719d2` adds only the
disclosure of a timing-only smoke test. Both commits came before the run, and nothing was amended after it started.

**Code:** `usecases/blackbox2.py`, which reuses `usecases/blackbox.py` from Phase B unchanged. The results carry two code commits,
`066a549` and `2758ca4`. They differ only in four empty log files (`git diff --stat`): I committed the log files after starting the
main processes, and the later two_faults runs for seeds 1 and 2 recorded the newer HEAD.

**Seeds** (all new): CNNs 20262401, 20262402 and 20262403, trained on healthy data and committed before the run, with trial seeds
20262501–20262503. 3 × 300 = 900 trials per condition. **Raw results:** `results/blackbox2_seed<i>_<condition>.json`, combined in
`results/blackbox2.{json,md}` with full per-seed tables.

**CNN 20262402 is weaker than the other two.** Its training loss stayed at 0.007–0.010 m (the others ended near 0.004 m); it was
trained with the same recipe and not replaced, since the pre-registration has no exclusion rule. It lowers seed 1's A-only accuracy
(healthy 0.0244 m against 0.0213 and 0.0214), but every criterion gets the same verdict in all three seeds.

**Changes from Phase B (only these):**
- **Fill rule:** a camera with no valid reprojection at a pixel is dropped there, and the remaining valid cameras are fused.
- **Oracle:** weights now come from each camera's actual error against the truth, including reprojection error, averaged over the
  same EWMA window as the other methods and including the current frame. It is a reference, not a bound.
- **New baselines:** camera A alone, and the best single camera in hindsight, chosen per trial after the fact.

Everything else is Phase B's:
- no confidence output: fusion sees depth only;
- cameras A (1×), B (2×, 5 cm left) and C (1.5×, 5 cm right);
- all seven conditions;
- methods: equal weighting, static calibration, agree-2, grubbs-2 and tc-3 (triple collocation).

## Pre-registered criteria (pass rule: pooled point estimates)

| criterion | pooled | per seed (20262401 / 20262402 / 20262403) |
|---|---|---|
| C1: every faulted condition, A faulted included: TC ≤ 0.8 × equal AND ≤ 0.9 × static | **FAIL** | FAIL / FAIL / FAIL |
| C2: healthy: TC ≤ 1.05 × static | **PASS**: 0.926 (0.920–0.932) | 0.923 / 0.907 / 0.951 |
| C3: fault isolation ≥ 90% of tile-frames during single-camera faults | **PASS**: 3,453,969 / 3,512,592 = **0.983** (Wilson 0.9832–0.9834) | PASS / PASS / PASS |
| C4: two faults: TC ≤ 2-camera agreement fusion | **PASS**: 0.767 (0.764–0.770) | 0.754 / 0.795 / 0.748 |
| C5: every condition: TC ≤ camera A alone | **FAIL** | FAIL / FAIL / FAIL |

**C1 in detail.** Against static calibration TC passes everywhere (0.59–0.75, threshold 0.9). Against equal weighting (threshold
0.8) it fails exactly where camera A is faulted:

| TC / equal | silent_A | silent_B | silent_C | sun_A | intermittent_B | two_faults |
|---|---|---|---|---|---|---|
| pooled (95% CI) | **0.866** (0.865–0.868) ✗ | 0.268 ✓ | 0.287 ✓ | **0.879** (0.877–0.881) ✗ | 0.314 ✓ | 0.767 ✓ |
| per seed | 0.865 / 0.867 / 0.867 | 0.274 / 0.253 / 0.282 | 0.296 / 0.268 / 0.302 | 0.889 / 0.859 / 0.893 | 0.317 / 0.299 / 0.330 | 0.757 / 0.778 / 0.765 |

**C5 in detail** (TC / A-only):

| | healthy | silent_A | silent_B | silent_C | sun_A | intermittent_B | two_faults |
|---|---|---|---|---|---|---|---|
| pooled (95% CI) | 0.998 (0.995–1.002) | 0.501 | **1.153** (1.145–1.161) ✗ | **1.243** (1.234–1.254) ✗ | 0.521 | **1.119** (1.112–1.127) ✗ | 0.491 |
| per seed | **1.041** / 0.937 / **1.031** | 0.495 / 0.509 / 0.497 | 1.224 / 1.078 / 1.175 | 1.326 / 1.153 / 1.272 | 0.525 / 0.512 / 0.530 | 1.183 / 1.046 / 1.145 | 0.481 / 0.503 / 0.486 |

- **Healthy:** passes pooled (0.998) only because seed 20262402, the weaker CNN, favours TC (0.937). The CI includes 1, and the
  other two seeds fail (1.041 and 1.031), so healthy is a tie.
- **Faults on camera B or C:** TC loses to A alone by 12–24% in every seed.

**C3 per condition** (named correctly; named A / B / C):

| condition | named correctly | named A / B / C |
|---|---|---|
| silent_A | 0.999 | 863,549 / 177 / 274 |
| silent_B | 0.983 | 8,999 / 849,731 / 5,270 |
| silent_C | 0.981 | 14,754 / 1,922 / 847,324 |
| sun_A | 0.999 | 431,651 / 122 / 227 |
| intermittent_B | 0.945 | 17,192 / 461,714 / 9,686 |

**Three criteria pass (C2, C3, C4) and two fail (C1, C5), with the same verdicts in every seed.**

## Per-pixel RMSE, frames 10–29 (m), pooled over 900 trials

| method | healthy | silent_A | silent_B | silent_C | sun_A | intermittent_B | two_faults |
|---|---|---|---|---|---|---|---|
| equal | 0.0478 | 0.2168 | 0.0962 | 0.0970 | 0.1403 | 0.0798 | 0.1575 |
| static | 0.0241 | 0.3082 | 0.0385 | 0.0400 | 0.1940 | 0.0333 | 0.2046 |
| agree-2 (A, B) | 0.0361 | 0.2372 | 0.0416 | 0.0361 | 0.1548 | 0.0395 | 0.1576 |
| grubbs-2 (A, B) | 0.0420 | 0.2297 | 0.0414 | 0.0420 | 0.1501 | 0.0411 | 0.1537 |
| **tc-3 (A, B, C)** | 0.0224 | **0.1878** | 0.0258 | 0.0278 | **0.1233** | 0.0251 | **0.1209** |
| **A-only** | **0.0224** | 0.3752 | **0.0224** | **0.0224** | 0.2365 | **0.0224** | 0.2462 |
| best single camera in hindsight | 0.0224 | 0.2231 | 0.0224 | 0.0224 | 0.1455 | 0.0224 | 0.1617 |
| error oracle (reference) | 0.0159 | 0.1636 | 0.0177 | 0.0185 | 0.1050 | 0.0172 | 0.1064 |

B-only and C-only were run only to pick the best camera in hindsight; they are in `results/blackbox2.md`. Bold marks the best
non-reference method. Every method missed the chair in 0 of 900 trials in every condition.

## C6 (reported, no pass/fail): TC against the references

| TC / … (pooled, 95% CI) | healthy | silent_A | silent_B | silent_C | sun_A | intermittent_B | two_faults |
|---|---|---|---|---|---|---|---|
| error oracle | 1.404 (1.401–1.408) | 1.148 | 1.461 | 1.505 | 1.174 | 1.458 | 1.136 |
| best single camera in hindsight | 0.998 (0.995–1.002) | 0.842 | 1.153 | 1.243 | 0.847 | 1.119 | 0.747 |

- **Best single camera in hindsight:** when A is healthy it is always A, so it equals A-only in those conditions. When A is faulted,
  TC beats even the best single camera chosen after the fact (0.75–0.85×).
- **Error oracle:** it sees each camera's current error, so it is optimistic. It beats every method in every condition; TC is
  1.14–1.51× its error.

## What changed from Phase B

The Phase B first pass used a different seed and one seed only, so this is a rough comparison.
- **The fill rule was the problem when A is faulted.** With the invalid camera dropped instead of replaced by A, TC's error with A
  faulted fell to about half of A alone's:
  - silent_A 0.501× A-only;
  - sun_A 0.521×;
  - two faults 0.491×.

  In Phase B TC tied equal weighting (1.01–1.04). It now beats it by 12–13% in silent_A and sun_A, still short of C1's 20%.
- **The corrected oracle now behaves as a reference:** it is the lowest error in every condition. Phase B's true-noise "oracle" was
  2.45× static calibration's error on healthy frames.

## Where it fails, and why (from the pre-registered numbers)

1. **A healthy and B or C faulted: A alone is better** (C5 fails; TC is 1.12–1.24× A-only). Camera A is the least noisy camera and
   defines the view, so it has no reprojection error. Fusing in B and C gains nothing, even at the right weights; it only costs.
   - **Healthy:** at best a tie (0.998 pooled; 0.94–1.04 per seed).
   - **B or C faulted:** TC names the faulty camera 98% of the time and cuts its weight. It is still 0.27–0.31× equal weighting and
     0.62–0.77× two-camera agreement fusion. But the residual weight on the faulty camera, plus the estimation noise, leaves TC 12–24%
     behind A alone.
   - **No other method beats A alone here either** (except the error oracle, 0.71–0.83×): static calibration is 1.08–1.79×,
     2-camera agreement 1.61–1.86× and equal weighting 2.1–4.3× A alone.
   - **What would decide it:** why the residual weight stays above zero is not established by this run. The candidates are the tile
     EWMA's lag and noise in the healthy cameras' variance estimates; separating them would need a separate, pre-registered test.
2. **A faulted: TC helps a lot, but not by 20% over equal weighting** (C1 fails in silent_A 0.866 and sun_A 0.879). Equal weighting
   already gives the faulty A at most 1/3 weight. TC's remaining gap to the error oracle is 15–17% (1.148 and 1.174).
3. **Two cameras faulted in different regions: the only case where the full design clearly works.** TC is:
   - 0.491× A alone;
   - 0.767× two-camera agreement fusion (C4);
   - 0.767× equal weighting;
   - 0.591× static calibration;
   - 0.747× the best single camera in hindsight.

## Every loss or tie (triple collocation)

- **vs A alone:** a tie on healthy frames (0.998, CI 0.995–1.002; 1.041 and 1.031 in two of three seeds). Losses under silent_B
  (1.153), silent_C (1.243) and intermittent_B (1.119).
- **vs equal weighting:** no losses. Short of the 0.8 threshold in silent_A (0.866) and sun_A (0.879).
- **vs static calibration:** no losses (0.59–0.93).
- **vs agree-2 and grubbs-2:** no losses (0.53–0.82).
- **vs the best single camera in hindsight:** the same losses and tie as vs A alone.
- **vs the error oracle:** worse in every condition (1.14–1.51).
- **Chair misses:** a tie at 0 for every method.
- **CPU (fusion only, Python):** TC about 0.15 ms per frame, equal and static about 0.06 ms, agreement and Grubbs fusion about
  1.7 ms (they warp the previous frame).

## Answer

With sensors that report nothing about their own quality, three-camera agreement (triple collocation) recovers **which** camera is
faulty in 98% of tile-frames, in every seed. With the corrected fill rule, it recovers most of the accuracy lost to a faulted
reference camera: about half of A alone's error, and 15–17% above an oracle that sees the true current error.

It does **not** beat the single best camera when that camera is healthy. When the reference camera is fine, adding two noisier,
offset cameras costs 12–24% under their faults and at best ties on healthy frames. It also misses the 20% margin over equal
weighting when the reference camera fails.

So, in this simulation, agreement-based precision is worth it when **any** camera, including the best one, may fail silently and you
cannot tell which. It is not worth it as a general replacement for trusting a known-good reference camera.
