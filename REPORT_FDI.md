# Fault-management cycle vs the soft-weighting arbiter: the cycle is worse, and all five criteria fail

**Status:** final for this pre-registration. I've stopped here.

**Pre-registered:** `criteria/fdi_cycle.yaml`, commit `8e4f8a9`. It was first committed in `8d2276a`; `8e4f8a9` adds only the dry-run
disclosure. Both commits came before the calibration and the run. No amendments after the run started.

**Code:** `usecases/fdi.py`. Every run records the same code commit, `47c8bb2`; the calibration was made at `8e4f8a9`, with identical
`usecases/` and `harness/`, which the runner checks.

**Seeds:** reused by instruction from the arbiter confirmation: CNNs 20263001–3, trial seeds 20263101–3, 3 × 300 = 900 trials per
condition. **Raw results:** `results/fdi_seed<i>_<condition>.json`, `results/fdi_calibration.json`, combined in `results/fdi.{json,md}`.

**Regression check:** the arbiter arm's per-trial SSE equals the arbiter confirmation's exactly in **18 of 18** shared condition × seed
files. It also matched in the pre-run dry check.

**The two arms:**
- **Arbiter:** the frozen confirmed design (soft weighting).
- **fdi-cycle,** per 8×8 region:
  - *nominal:* camera A alone;
  - *isolate:* A with the arbiter's exact rule (k_arb = 0.868). B and C with the same statistic normalised by each camera's healthy
    level (k_bc = 2.903). The criteria file explains why raw k_arb cannot be used for B and C.
  - *exclude:* inverse-variance fusion of the remaining pair;
  - *monitor:* a "degraded" flag when the pair's normalised disagreement exceeds tau_pair (4.7–5.6), after which it outputs the
    remaining camera with the lower variance;
  - *recover:* readmit after P = 10 consecutive frames without isolation.
- **All thresholds** are calibrated on healthy data (seed 31, 200 trials, 1% per-frame target).
- **Shared by both arms:** change-triggered CNN scheduling. CNN use is within 0.5 tiles per frame of each other in every condition.

## Criteria (pooled; the same verdict in every seed)

| criterion | result | pooled (paired bootstrap 95% CI) | per seed (20263001 / 20263002 / 20263003) |
|---|---|---|---|
| F1: fdi-cycle RMSE ≤ arbiter in every faulted condition, ≤ 1.02× in healthy | **FAIL** | worse in 7 of 8 faulted conditions: 1.056–1.288. Better only in double_same_region, 0.992 (0.992–0.993). Healthy 1.031 (1.025–1.039). | FAIL / FAIL / FAIL |
| F2: healthy false exclusions ≤ 1% of region-frames | **FAIL** | 52,398 / 1,728,000 = **3.03%** (3.01–3.06%) | 2.78% / 3.16% / 3.16% |
| F3: double_same_region flag ≥ 90% of affected region-frames; false-positive rate ≤ 1% elsewhere | **FAIL** | flag on **63.9%** (63.8–64.1%). False positives: healthy 0.006%, silent_B 0.07%, silent_C 0.21%, but sun_A 2.6%, recovery 4.0%, two_faults 4.3%, intermittent_A 3.7%, silent_A 7.8% | FAIL / FAIL / FAIL |
| F4: recovery: A readmitted within P + 5 = 15 frames in ≥ 95% of trials | **FAIL** | 840 / 900 = **93.3%** (91.5–94.8%); 30 trials not readmitted by frame 39 | 93.0% / 93.0% / 94.0% |
| F5: intermittent_A: fdi-cycle RMSE ≤ arbiter | **FAIL** | **1.131** (1.125–1.136) | 1.109 / 1.152 / 1.129 |

## RMSE by condition, both arms (frames 10–39, m; edge = within 2 px of a true depth edge)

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

## Isolation during faults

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

The "double_same_region / A" row covers the single region-frame where only A's fault reached; it is not meaningful. The row that counts
is "A and B", the affected region-frames.

## Isolation and recovery timing

| condition | frames to isolate: fdi median / 90th pct / never | arbiter (A faults) | frames to readmit after the fault ends: fdi median / 90th pct / not by frame 39 | arbiter (switch back) |
|---|---|---|---|---|
| silent_A | 0 / 0 / 0 | 0 / 0 / 0 | - / - / 900 (of 10 frames after) | 4 / 5 / 0 |
| sun_A | 0 / 0 / 0 | 0 / 0 / 0 | - / - / 900 (of 10 frames after) | 4 / 5 / 0 |
| silent_B | 2 / 3 / 0 | - | - / - / 900 (of 10 frames after) | - |
| silent_C | 2 / 2 / 0 | - | - / - / 900 (of 10 frames after) | - |
| intermittent_A | 0 / 0 / 0 | 0 / 0 / 0 | 9 / 9 / 775 (of 10 frames after) | 3 / 4 / 0 |
| recovery | 0 / 0 / 0 | 0 / 0 / 0 | 13 / 15 / 30 (of 20 frames after) | 4 / 5 / 0 |

Isolation is timed as the first fault frame with ≥ 50% of the faulted camera's regions excluded (arbiter: switched). Readmission is timed
from the fault's end until no region excludes the camera (arbiter: switches back). In silent_A and sun_A the fault ends at frame 30,
which leaves only 10 frames: fewer than P, so no readmission can complete there, by design. The recovery condition (fault ends at
frame 20) is the one that measures readmission.

## Exclusions, switches and flags (share of all region-frames)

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

- **Estimated FLOPs per frame for the checks:** arbiter 84,480; fdi-cycle 85,632. The triple-collocation estimator (47,520) is shared,
  so the cycle's extra bookkeeping costs about 1,200 FLOPs per frame, less than 0.1% of one CNN tile (1.41 MFLOP).
- **CNN use** is the same within 0.5 tiles per frame in every condition.
- **Wall-clock** (numpy, secondary): the cycle's code takes about 0.76 ms per frame against 0.08 ms for the arbiter's, because the
  numpy implementation isn't vectorised well. This is not an intrinsic cost.

## Why the cycle loses (read from the run's own counts; the mechanisms are not separately tested)

1. **Probation keeps a recovered camera out.** The cycle holds an excluded camera out for at least 10 frames after its fault clears; the
   arbiter returns to A as soon as the evidence clears (median 4 frames after the fault ends, against 13 for the cycle in recovery).
   Everything else follows from that:
   - **Recovery:** 1.097.
   - **intermittent_A:** 1.131. Its on/off segments (3–8 frames) are shorter than P, so A stays excluded through its healthy spells: 72%
     of region-frames against the arbiter's 44% switched.
   - **Healthy false exclusions:** 3.0%. Each false isolation holds for 10+ frames. A is excluded on 0.33% of healthy region-frames,
     against 0.05% switched for the arbiter under the same rule.
2. **Excluding B or C replaces A alone with a pair fusion.** When B or C is excluded, the cycle fuses A with the remaining offset
   camera; the arbiter keeps A alone. That costs 17% under silent_B and 29% under silent_C, and it contributes to the healthy loss,
   since most healthy false exclusions are of B (1.9%) and C (0.8%). Phase B2 found the same: fusing in the noisier, offset cameras is
   worse than A alone while A is healthy.
3. **The cycle wins in the interior but loses at edges when A is faulted.** For interior pixels it is better than the arbiter under
   every A fault (0.949–0.973), because it gives A zero weight. At depth edges it is worse (1.09–1.20), and edges decide the overall
   ratio. My untested reading: after excluding A, an edge pixel where one of B or C has no valid reprojection is left with a single,
   misregistered camera.
4. **False "degraded" flags cluster where A is faulted:** 2.6–7.8% of region-frames under the A faults, against ≤ 0.21% under
   healthy, silent_B and silent_C.
   - Those flags come from the B–C pair while A is excluded, so B–C disagreement rises when A is faulted.
   - The pre-registered estimator inputs fill invalid B and C pixels with A's value, as since Phase B2, so a noisy A leaks into the
     B–C statistic. That fits the pattern, but it is not tested.
5. **With two cameras faulted in the same region, the cycle detects the problem but often blames the wrong camera.**
   - **Detection:** it flagged 63.9% of the affected region-frames (target 90%).
   - **Isolation:** it excluded A or B in only 33% of them. C, which is healthy, was excluded on 12.7% of all region-frames in this
     condition, against 0.7–0.8% in every other condition where C is healthy. When C is excluded, the A–B pair disagrees, so the flag fires, but for
     the wrong reason.
   - **Accuracy:** still 0.8% better than the arbiter here (0.1972 vs 0.1987 m), which switched on only 21% of those region-frames.

## Every loss or tie (fdi-cycle vs arbiter)

- **Losses:**
  - healthy 1.031;
  - silent_A 1.061 and sun_A 1.056;
  - silent_B 1.172 and silent_C 1.288;
  - two_faults 1.081;
  - intermittent_A 1.131 and recovery 1.097.
- **Win:** double_same_region 0.992.
- **Edge pixels:** worse in every condition (1.015–1.338).
- **Interior pixels:** better under every A fault and in double_same_region (0.949–0.985); about equal on healthy frames (1.003); worse
  under silent_B and silent_C (1.15, 1.25).
- **Isolation of A:** the same as the arbiter's switching (it uses the same rule), 97.9–98.9%.
- **Isolation of B and C:** 86% and 88% with B or C faulted alone; 78% for B in two_faults.
- **CNN compute:** a tie.

## Conclusion

A full detect–isolate–exclude–monitor–recover cycle does **not** beat the soft-weighting arbiter in this simulation. It is worse in 8 of
9 conditions and fails all five pre-registered criteria, in every seed.
- **What makes it worse is its commitments.** A 10-frame probation keeps a recovered camera out. Excluding a noisier camera means
  fusing the others instead of trusting the reference camera. Hard exclusion at depth edges leaves a single misregistered camera. The
  arbiter's soft, immediately reversible weighting avoids all three.
- **The one thing it adds is a partial answer to faults the arbiter can't see.** With two cameras failing in the same region it raises
  a "degraded" flag on 64% of affected region-frames and is slightly more accurate. But the flag often comes after excluding the wrong,
  healthy camera, and it also fires falsely on 2.6–7.8% of region-frames whenever A alone is faulted.
- **So the flag is not yet a reliable fault signal.** In this setup the arbiter remains the better design.
