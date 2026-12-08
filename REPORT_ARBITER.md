# Arbiter confirmation: it recovers A's faults and almost never switches wrongly, but 2 of 6 criteria fail by small margins

**Status:** final for this pre-registration. I've stopped here.

**Pre-registered:** `criteria/arbiter_confirm.yaml`, commit `8ca9128`. It was first committed in `33113a8`; `8ca9128` adds only the
disclosure of a timing-only smoke test. Both commits came before any run. The design is frozen from Phase C / C2, with no
amendments.

**Code:** `usecases/arbiter.py`, which reuses `usecases/gate.py` (arbiter, calibration, sensors) and `usecases/blackbox2.py`
(comparators) unchanged. The results carry two code commits, `edd6bbf` and `8eebd86`. They differ only in four empty log files
(`git diff --stat`): the two_faults runs for seeds 1 and 2 started after I committed the in-progress logs.

**Seeds** (all new): CNNs 20263001, 20263002 and 20263003, trained on healthy data and committed before the run, with trial seeds
20263101–20263103. 300 trials each, 900 per condition. **Raw results:** `results/arbiter_seed<i>_<condition>.json`, combined in
`results/arbiter.{json,md}` with full per-seed tables.

**CNN 20263003 is weaker than the other two.** Its training loss ended at 0.0092 m, against 0.0046 and 0.0038 m. It was not
replaced, since there is no exclusion rule, and its seed passes the same criteria as seed 20263001.

**Design (frozen):**
- **Sensors:** cameras A (reference view), B and C, with no confidence output.
- **Arbiter:** camera A alone, switching a tile to triple-collocation (TC) fusion of the valid cameras while TC's v_A > k·v_B and
  v_A > k·v_C, with k = 0.868 (the healthy 1% per-frame level).
- **Output and compute:** raw fused depth, with change-triggered CNN scheduling applied to each method's own image by the same rule.
- **Every condition** has the moving chair.

## Pre-registered criteria (pass rule: pooled point estimates)

| criterion | pooled (900 trials; paired bootstrap 95% CI) | per seed (20263001 / 20263002 / 20263003) |
|---|---|---|
| K1: healthy: arbiter ≤ 1.02 × A alone | **PASS**: 1.004 (1.002–1.006) | 1.003 / 1.008 / 1.002 |
| K2: A faulted: arbiter ≤ 0.6 × A alone | **PASS**: silent_A **0.534** (0.532–0.536); sun_A **0.549** (0.547–0.552) | silent_A 0.535 / 0.544 / 0.524; sun_A 0.562 / 0.558 / 0.532 |
| K3: B or C faulted: arbiter ≤ 1.02 × A alone | **FAIL**: silent_B 1.008 (1.006–1.010) ✓; silent_C **1.024** (1.020–1.029) ✗ | silent_C 1.019 / **1.047** / 1.011 (PASS / FAIL / PASS) |
| K4: A and B faulted: arbiter ≤ 0.8 × A alone AND ≤ always-on TC | **FAIL**: 0.517 (0.515–0.519) ✓ vs A alone; **1.006** (1.005–1.007) ✗ vs always-on TC | vs TC: 1.004 / 1.004 / 1.008 (FAIL in every seed) |
| K5: healthy false switches ≤ 1% of tile-frames | **PASS**: 856 / 1,728,000 = **0.05%** (0.046–0.053%) | 0.053% / 0.035% / 0.060% |
| K6: switches on ≥ 90% of A's faulted tile-frames | **PASS**: 1,602,239 / 1,620,000 = **98.9%** (98.89–98.92%) | 99.1% / 98.8% / 98.9% |

K6 by condition, pooled: silent_A 98.9%, sun_A 98.6%, two_faults 99.2%.

**Four criteria pass (K1, K2, K5, K6) and two fail (K3, K4), both by small margins.** K3 fails pooled because of silent_C (by
0.004); only seed 20263002 fails it on its own. K4 fails its second part (≤ always-on TC) by 0.4–0.8% in every seed.

## Depth RMSE, frames 10–39 (m), pooled

| method | healthy | silent_A | sun_A | silent_B | silent_C | two_faults |
|---|---|---|---|---|---|---|
| **arbiter** | 0.0210 | 0.1605 | 0.1057 | 0.0211 | 0.0214 | 0.1036 |
| A alone | **0.0209** | 0.3006 | 0.1923 | **0.0209** | **0.0209** | 0.2006 |
| equal | 0.0509 | 0.1766 | 0.1177 | 0.0833 | 0.0841 | 0.1308 |
| static | 0.0241 | 0.2469 | 0.1576 | 0.0330 | 0.0342 | 0.1664 |
| TC always on | 0.0220 | **0.1589** | **0.1048** | 0.0247 | 0.0260 | **0.1030** |
| error oracle (reference) | 0.0155 | 0.1396 | 0.0893 | 0.0169 | 0.0176 | 0.0917 |

Bold marks the best method other than the oracle.

The arbiter's error relative to each comparator (pooled; CIs in `results/arbiter.md`):

| arbiter / … | healthy | silent_A | sun_A | silent_B | silent_C | two_faults |
|---|---|---|---|---|---|---|
| A alone | 1.004 | 0.534 | 0.549 | 1.008 | 1.024 | 0.517 |
| equal | 0.413 | 0.909 | 0.898 | 0.253 | 0.255 | 0.792 |
| static | 0.873 | 0.650 | 0.671 | 0.639 | 0.627 | 0.623 |
| TC always on | 0.956 | 1.010 | 1.008 | 0.853 | 0.826 | 1.006 |
| error oracle | 1.353 | 1.150 | 1.183 | 1.247 | 1.220 | 1.130 |

**CNN compute** (change-triggered, tiles per frame of 48, pooled):

| method | healthy | silent_A | sun_A | silent_B | silent_C | two_faults |
|---|---|---|---|---|---|---|
| arbiter | 27.4 | 29.6 | 28.4 | 27.4 | 27.4 | 28.3 |
| A alone | 27.4 | 38.4 | 32.3 | 27.4 | 27.4 | 32.1 |

The other methods' usage is in `results/arbiter.md`.

## What it shows

1. **The arbiter is the best general-purpose choice without a confidence output.** No single comparator is better everywhere:
   - **A alone** is best when A is healthy, but its error roughly doubles when A fails (0.53–0.55× the arbiter's error there).
   - **TC always on** is best when A fails, but its error is 1.18–1.24× A alone's when B or C fails.
   - **The arbiter** stays within 0.4–2.4% of the better of the two in every condition. That is the pattern it was designed for.
2. **Switching is accurate.** False switches on healthy frames are 0.05% of tile-frames, 20× under the 1% limit. The arbiter switches
   on 98.9% of A's faulted tile-frames.
3. **Why K3 fails (silent_C, 1.024).** The arbiter's output equals A alone's on every unswitched tile, and it switched on only 0.10%
   of tile-frames under silent_C. The run's per-frame switch counts (logged in the results) show where those switches cluster:
   about one tile per trial at frame 10, the frame C's fault starts, against 0.00–0.03 on other fault frames.
   - **A plausible reading, not tested:** at a fault's onset TC's pairwise EWMAs briefly misattribute the jump. A tile switches to
     TC fusion while C's variance is still underestimated, so C's large noise enters that tile for a frame or two.
   - **silent_B shows a smaller onset spike** (0.20 tiles per frame at frame 10) and a smaller loss (1.008).
   - A 2.4% RMSE loss from 0.1% of tile-frames implies errors of the order of 0.15 m on the switched tiles.
4. **Why K4's second part fails (1.006 vs always-on TC).** It is the same small cost the arbiter pays under every A fault: 1.010
   under silent_A and 1.008 under sun_A, against TC always on. The arbiter keeps A on a tile until TC's estimate of A's variance
   crosses k × both others. Always-on TC down-weights A continuously, including on frames and tiles just below the switch threshold.
   Against A alone, the arbiter cuts the error by 48% (0.517).

## Every loss or tie (arbiter)

- **vs A alone:**
  - loses under silent_C (1.024, CI 1.020–1.029);
  - small losses on healthy frames (1.004) and under silent_B (1.008), both within K1's and K3's 1.02 limit.
- **vs TC always on:** loses under silent_A (1.010), sun_A (1.008) and two_faults (1.006).
- **vs equal weighting and static calibration:** no losses.
- **vs the error oracle** (which sees the current error; a reference): worse everywhere (1.13–1.35).
- **Compute:** the same as A alone when A is healthy (27.4 CNN tiles per frame). Fewer CNN tiles than A alone when A is faulted
  (29.6 vs 38.4), because A's noise inflates A alone's frame differences.

## Answer

On three new seeds, the frozen arbiter confirms its core claims:
- it costs nothing measurable when the reference camera is healthy (1.004× A alone);
- it about halves the error when the reference camera fails (0.52–0.55×);
- it switches correctly (0.05% false switches; 98.9% of A's faulted tiles).

It does not meet two of the pre-registered margins:
- **A fault on camera C costs 2.4%** (limit 2%), apparently from one-frame switches at the fault's onset.
- **With A and B faulted it is 0.6% worse than running TC fusion everywhere.**

Both losses are small next to what the arbiter gains or avoids elsewhere: TC always on has 1.18–1.24× A alone's error when B or C fails,
and A alone roughly doubles its error when A fails. The results are final.
