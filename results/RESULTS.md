# AF-BB: compiled results

This file collects the outcome of every AF-BB study in one place. It adds no new runs or numbers: every figure below is copied
from the report named in its section, which holds the full tables, per-seed results, CIs and every loss and tie. Where this
summary and a report differ, the report is authoritative.

All studies are simulations, with 64 × 48 depth images. Unless stated otherwise:
- **Pre-registration:** every study was pre-registered in `criteria/<name>.yaml` and committed before its run, with no amendments
  after the run started; results are final.
- **Pass rule:** pooled point estimates decide. CIs are paired bootstrap 95% CIs.
- **Camera layout:** "A, B, C" are the three cheap cameras: A is the reference, 1× noise; B is 5 cm left, 2× noise; C is 5 cm
  right, 1.5× noise.
- **Silent error rate:** the share of usable pixels with |error| > 50 mm.

## Contents

| # | study | report | criteria | seeds (CNN / trials) | verdict in one line |
|---|---|---|---|---|---|
| 1 | Phase A: agreement fusion | [REPORT_AGREE_CONFIRM.md](../REPORT_AGREE_CONFIRM.md) | agree_confirm.yaml | 20262001–3 / 20262101–3 | A1–A5 pass; Grubbs fusion ties or beats agreement in 3 of 6 conditions |
| 2 | Phase B first pass: black-box sensors | [FIRST_PASS_BLACKBOX.md](../FIRST_PASS_BLACKBOX.md) | agree_blackbox.yaml | 20262201 / 20262301 (1 seed) | B3, B4 pass; B1, B2, B5 fail |
| 3 | Phase B2: corrected black-box design | [REPORT_BLACKBOX.md](../REPORT_BLACKBOX.md) | agree_blackbox2.yaml | 20262401–3 / 20262501–3 | C2–C4 pass; C1, C5 fail |
| 4 | Phase C first pass: arbiter + decision table | [FIRST_PASS_GATE.md](../FIRST_PASS_GATE.md) | agree_gate.yaml | 20262601 / 20262701 (1 seed) | P3–P6 pass; P1, P2 fail |
| 5 | Phase C2 first pass: warped reuse | [FIRST_PASS_GATE2.md](../FIRST_PASS_GATE2.md) | agree_gate2.yaml | 20262801 / 20262901 (1 seed) | G4 passes; G1–G3 fail |
| 6 | Arbiter confirmation | [REPORT_ARBITER.md](../REPORT_ARBITER.md) | arbiter_confirm.yaml | 20263001–3 / 20263101–3 | K1, K2, K5, K6 pass; K3, K4 fail narrowly |
| 7 | Arbiter region size | [REPORT_REGION.md](../REPORT_REGION.md) | arbiter_region.yaml | reused from 6 | 8×8 not beaten |
| 8 | Fault-management cycle vs arbiter | [REPORT_FDI.md](../REPORT_FDI.md) | fdi_cycle.yaml | reused from 6 | F1–F5 all fail |
| 9 | Arbiter parameter sweep | [REPORT_SWEEP.md](../REPORT_SWEEP.md) | arbiter_sweep.yaml | reused from 6 | frozen arbiter kept |
| 10 | Perfection test | [REPORT_PERFECTION.md](../REPORT_PERFECTION.md) | perfection.yaml | 20263201–3 / 20263301–3 | replication passes; arbiter 1.175× the unrealizable floor |
| 11 | Premium-sensor comparison | [REPORT_PREMIUM.md](../REPORT_PREMIUM.md) | premium.yaml | 20263401–3 / 20263501–3 | P1 fails; P2 passes |
| 12 | Premium + arbiter hybrid | [REPORT_HYBRID.md](../REPORT_HYBRID.md) | premium_arbiter.yaml | reused from 11 | H1, H2 pass; H3 fails |
| 13 | Hybrid follow-up, arms 6–9 | [REPORT_HYBRID_B.md](../REPORT_HYBRID_B.md) | premium_arbiter_b.yaml | reused from 11 | H6 fails; L1, L3 pass; the vote beats the arbiter on silent errors everywhere |
| 14 | Validity output vs voting | [REPORT_VALIDITY.md](../REPORT_VALIDITY.md) | validity.yaml | reused from 11 | W1 fails; voting stays the better trade-off |
| 15 | Post hoc: plain arbiter vs vote | [NOTE_VOTE_VS_ARBITER.md](../NOTE_VOTE_VS_ARBITER.md) | none (post hoc) | files of 14 | the two methods do not order |
| 16 | Mixed sensor types (ToF + stereo) | [REPORT_MIXED.md](../REPORT_MIXED.md) | mixed.yaml (amended once before the run) | reused from 11 | M1, M2 fail; M3 passes; M4, M5 fail |
| 17 | Navigation study | not run | not yet written | — | in progress (code only) |

Rows 2, 4 and 5 are single-seed first passes (300 trials per condition). Every other study uses 3 seeds × 300 = 900 trials per
condition. Seeds were reused only where the user instructed it; the report states each case.

## Main findings across the project

1. **Agreement fusion works under silent faults (Phase A)**, but a simpler estimator comes close. Agreement fusion beat confidence
   fusion by 21–30% under silent faults. Grubbs fusion tied or beat it in 3 of 6 conditions.
2. **Without confidence outputs, triple collocation (TC) identifies the faulted camera reliably**: 98.3–98.4% of tile-frames.
   But fusing all three cameras loses to camera A alone whenever A is healthy (Phase B2, C5).
3. **The arbiter solves that.** It uses camera A alone by default and switches a region to TC fusion only when TC says A is the
   outlier. In the arbiter confirmation (6), when A is healthy it costs nothing measurable (1.004× A alone). When A fails it
   roughly halves the error (0.52–0.55×), with 0.05% false switches. It replicated on fresh seeds (10).
4. **The arbiter cannot be improved much.** Other region sizes, a fault-management cycle and a sweep of five parameters all failed
   to beat it by the pre-registered margins (7, 8, 9). It is 1.175× an unrealizable error-oracle floor. Fault-finding is
   essentially solved (G1 1.018); the remaining gaps are reprojection error at depth edges and the weights (10).
5. **Against a safety-rated camera the arbiter wins on coverage and availability, not on safety.** The cheap triple never
   stops, but it passes more silent errors than a premium camera under scattered light, and than a dual premium system
   everywhere (11). One premium camera plus two cheap cameras and the arbiter beats the premium camera alone (12).
6. **Where cameras can vote, a 2-of-3 median vote lets through far fewer silent errors than the arbiter in every condition**, for
   cheap and premium cameras alike. The arbiter keeps more pixels (13, 14, 15). Adding a validity output to the arbiter does
   not change this (14). Neither method is better on both coverage and silent errors (15).
7. **No combination protects against faults all cameras of one type share.** Mixing in stereo helps only when stereo is the
   majority, brings its own common faults, and shares the specular fault with ToF in this model (11–13, 16).
8. **Open question:** whether the arbiter's extra coverage is worth its extra silent errors in use. The navigation study (17) is
   meant to answer it.

---

## 1. Phase A: agreement fusion confirmed

Settings: two cameras (B 5 cm from A, 2× noise), ±20% confidence miscalibration, a moving chair, faults in frames 10–29.
Change-triggered CNN on 24 of 48 tiles.

| criterion | result | pooled (95% CI) |
|---|---|---|
| A1: silent uniform / structured / intermittent: agreement RMSE ≤ 0.85 × confidence fusion | **PASS** | 0.748 / 0.701 / 0.788 |
| A2: two silent faults: ≤ 0.85 × confidence fusion | **PASS** | 0.742 (0.740–0.745) |
| A3: healthy: ≤ 1.05 × confidence fusion | **PASS** | 0.877 (0.856–0.901) |
| A4: sunlight on A: ≤ 1.25 × confidence fusion | **PASS** | 1.172 (1.168–1.176) |
| A5: ≤ 1.05 × Grubbs fusion in every condition | **PASS** (narrowly) | sunlight 1.046; two_silent 1.038; others 0.883–0.994 |

- **Per seed:** A1–A4 pass in every seed. A5 fails in seed 20262002 (sunlight 1.055).
- **Grubbs fusion ties or beats agreement fusion in 3 of 6 conditions:** sunlight, uniform and two_silent (ratios 0.994–1.046).
- **Loss:** confidence fusion stays best under sunlight: 0.1295 m against agreement's 0.1518 m.

## 2. Phase B first pass: black-box sensors (single seed)

Three cameras (A, B, C), no confidence output, every fault silent.

| criterion | result | value |
|---|---|---|
| B1: every faulted condition: TC ≤ 0.8 × equal AND ≤ 0.8 × static | **FAIL** | fails vs equal in silent_A 1.009, sun_A 1.043, two_faults 0.946; vs static in intermittent_B 0.891 |
| B2: healthy: TC ≤ 1.05 × static | **FAIL** | 1.073 (1.068–1.077) |
| B3: TC names the faulted camera in ≥ 90% of tile-frames | **PASS** | 0.984 |
| B4: two faults: TC ≤ 2-camera agreement fusion | **PASS** | 0.975 (0.973–0.978) |
| B5: every condition: TC ≤ 1.2 × oracle | **FAIL** | silent_A 1.312, sun_A 1.263, two_faults 1.297; the "oracle" was not an upper bound |

Stopped for review; the design was corrected in Phase B2.

## 3. Phase B2: corrected black-box design

Changes from Phase B: drop-invalid fill rule, an error-based oracle, and new baselines (camera A alone, best single camera in
hindsight).

| criterion | result | pooled |
|---|---|---|
| C1: every faulted condition: TC ≤ 0.8 × equal AND ≤ 0.9 × static | **FAIL** | vs equal: silent_A 0.866, sun_A 0.879 (A faulted); the others pass (0.268–0.767); vs static passes everywhere (0.59–0.75) |
| C2: healthy: TC ≤ 1.05 × static | **PASS** | 0.926 (0.920–0.932) |
| C3: fault isolation ≥ 90% | **PASS** | 0.983 |
| C4: two faults: TC ≤ 2-camera agreement | **PASS** | 0.767 (0.764–0.770) |
| C5: every condition: TC ≤ camera A alone | **FAIL** | silent_B 1.153, silent_C 1.243, intermittent_B 1.119; healthy 0.998 is a tie (two of three seeds above 1) |

- **Per seed:** every verdict is the same in all three seeds.
- **Main lesson:** TC helps a lot when A is faulted (0.49–0.52× A alone), but loses 12–24% to A alone when B or C is faulted.
  This motivated the arbiter.

## 4. Phase C first pass: arbiter + decision table (single seed)

The arbiter uses A alone by default and switches a tile to TC fusion when TC's v_A > k·v_B and v_A > k·v_C (k_arb 0.868). The
decision table reuses an updatable map to skip CNN evaluations.

| criterion | result | value |
|---|---|---|
| P1: healthy: decision table ≤ 1.05 × always-on RMSE with ≤ 60% of its CNN evaluations | **FAIL** | RMSE 1.321× |
| P2: at matched compute, decision table ≤ change-triggered in every condition | **FAIL** (a tie) | chair_moving 1.006, sun_A 1.003 |
| P3: moved chair learned into the map within 10 frames in ≥ 95% of trials | **PASS** | 300 / 300; median 3 frames |
| P4: under sensor faults, map error ≤ 1.1 × never-update | **PASS** (trivially in the static-scene faults) | 0.887–1.000 |
| P5: chair misses ≤ always-on + 0.02 | **PASS** (saturated) | 0 misses everywhere |
| P6: arbiter vs A alone: healthy ≤ 1.02×; A faulted ≤ 0.6× | **PASS** | healthy 1.000; silent_A 0.478; sun_A 0.497; silent_A + chair 0.562 |

**Takeaway:** the arbiter works; the gate saves compute only by giving up accuracy.

## 5. Phase C2 first pass: warped reuse (single seed)

| criterion | result | value |
|---|---|---|
| G1: healthy: decision table ≤ 1.05 × always-on with ≤ 40% of its CNN evaluations, for some N | **FAIL** | 5.53× at N = 4; 6.60× at N = 8; 7.41× at N = 16 |
| G2: decision table ≤ keyframe reuse at every N | **FAIL** (only on healthy frames) | healthy 1.001–1.002; all other conditions 0.46–0.90 |
| G3: every fault condition: ≤ 1.05 × always-on | **FAIL** | silent_A 1.06–1.10; sun_A 1.27–1.43; silent_B 4.35–5.60 |
| G4: arbiter vs A alone: healthy ≤ 1.02×; A faulted ≤ 0.6× | **PASS** | healthy 1.000; silent_A 0.464; sun_A 0.486; silent_A + chair 0.500 |

**Post hoc** (not pre-registered): with true poses and noise-free input, one step of the nearest-pixel warp alone has 0.065 m
error, against always-on's 0.019 m. Warped reuse fails because the warp is too coarse at 64 × 48.

## 6. Arbiter confirmation

The design is frozen from Phase C/C2 (k_arb 0.868, 8×8 regions). Every condition includes the moving chair.

| criterion | result | pooled (95% CI) |
|---|---|---|
| K1: healthy: arbiter ≤ 1.02 × A alone | **PASS** | 1.004 (1.002–1.006) |
| K2: A faulted: ≤ 0.6 × A alone | **PASS** | silent_A 0.534; sun_A 0.549 |
| K3: B or C faulted: ≤ 1.02 × A alone | **FAIL** | silent_B 1.008 passes; silent_C **1.024** (1.020–1.029) fails; only seed 20263002 fails on its own (1.047) |
| K4: A and B faulted: ≤ 0.8 × A alone AND ≤ always-on TC | **FAIL** | 0.517 vs A alone passes; **1.006** vs always-on TC fails, in every seed |
| K5: healthy false switches ≤ 1% of tile-frames | **PASS** | 0.05% |
| K6: switches on ≥ 90% of A's faulted tile-frames | **PASS** | 98.9% |

**Pooled RMSE (m):**

| method | healthy | silent_A | sun_A | silent_B | silent_C | two_faults |
|---|---|---|---|---|---|---|
| arbiter | 0.0210 | 0.1605 | 0.1057 | 0.0211 | 0.0214 | 0.1036 |
| A alone | 0.0209 | 0.3006 | 0.1923 | 0.0209 | 0.0209 | 0.2006 |
| TC always on | 0.0220 | 0.1589 | 0.1048 | 0.0247 | 0.0260 | 0.1030 |

**Losses:** the arbiter is slightly behind A alone when B or C is faulted, and slightly behind always-on TC when A is faulted.

## 7. Arbiter region-size sensitivity

Seeds reused from study 6. The regression check passes (18 of 18 files).

| id | result |
|---|---|
| R1: some size improves on 8×8 (≤ 0.95× in silent_A and sun_A, ≤ 1.02× elsewhere) | **No size meets it.** The closest is 16×16: silent_A 0.986, sun_A 0.998. |
| R2: 3×3 | Worse: switches on only 69.8% of A's faulted pixel-frames (k 6.77); silent_A 1.575× 8×8 |
| P-mid: a size in 5×5–16×16 beats 8×8 in silent_A and sun_A | Confirmed pooled, by 16×16 only and by a small margin; not in seed 20263002 |
| E1/E2: edge masking | Worse: 8×8 + edge 1.539 / 1.485× |
| E3: startup baseline | Worse, and refused in 48% of trials |

## 8. Fault-management cycle vs the arbiter

Seeds reused from study 6. The regression check passes (18 of 18 files).

| criterion | result | pooled |
|---|---|---|
| F1: cycle RMSE ≤ arbiter in every faulted condition, ≤ 1.02× healthy | **FAIL** | worse in 7 of 8 faulted conditions (1.056–1.288); better only in double_same_region (0.992); healthy 1.031 |
| F2: healthy false exclusions ≤ 1% | **FAIL** | 3.03% |
| F3: double_same_region flagged ≥ 90%; false positives ≤ 1% | **FAIL** | 63.9%; false positives up to 7.8% |
| F4: A readmitted within 15 frames in ≥ 95% of trials | **FAIL** | 93.3% |
| F5: intermittent_A: cycle ≤ arbiter | **FAIL** | 1.131 |

Every verdict is the same in each seed.

## 9. Arbiter parameter sweep

Seeds reused from study 6. The regression check passes (24 of 24 files). The rule: a knob replaces its frozen value only if it
beats frozen by more than 2% on pooled faulted RMSE.

| knob | best eligible value | pooled faulted RMSE vs frozen | winner |
|---|---|---|---|
| K1 false-alarm target | per region-frame | 0.995 | frozen (within 2%) |
| K2 EWMA half-life | frozen | 1.000 | frozen |
| K3 switch-back rule | clear at 0.5k, hold 4 | 0.998 | frozen (within 2%) |
| K4 clip level | frozen | 1.000 | frozen |
| K5 fill rule | frozen | 1.000 | frozen |

Part 2 (confirmation on fresh seeds) was skipped as pre-registered. **The frozen arbiter is the final design.**

## 10. Perfection test: how far is the arbiter from perfect?

**Replication check: PASS**, pooled and in every seed:
- healthy: 1.000× A alone;
- silent_A: 0.521×;
- sun_A: 0.541×;
- false switches: 0.036%.

**Gaps** (pooled faulted, all pixels; their product is arbiter / error-oracle = 1.175):

| gap | value (95% CI) | reading |
|---|---|---|
| G1 fault-finding (arbiter / oracle-region) | 1.018 (1.018–1.019) | essentially solved: ≤ 1.05 in every condition, max 1.027 |
| G2 region (oracle-region / oracle-pixel) | 1.001 (1.001–1.001) | negligible |
| G3 weighting (TC weights / true noise weights) | 1.059 (1.057–1.060) | interior pixels 1.155 |
| G4 floor (true weights / error-oracle) | 1.089 (1.086–1.091) | the largest gap: edges under A faults (1.145–1.166); unused healthy-camera fusion when A is healthy (1.20–1.34) |

## 11. Premium-sensor comparison

This study moves to a 30 Hz clock, with faults in frames 15–44, and has 13 conditions. The premium model uses values quoted
from SICK document 8027550. That document could not be read from this environment; the user states the values were checked
in planning. The arbiter is recalibrated to this clock by its frozen procedure: k_arb 0.8602.

| criterion | result | value |
|---|---|---|
| P1: cheap-arbiter silent rate ≤ premium-single's, each independent silent fault | **FAIL** | noise 0.294; specular 0.419; scatter **1.400** |
| P2: cheap-arbiter availability ≥ premium-single's | **PASS** (by construction) | contamination and internal: 1.000 vs 0.067 |
| P3: healthy RMSE ratio (reported) | — | 1.292 (1.262–1.324) |
| P4: common-mode faults (reported) | expectation did not hold | the premium catches noise_cm and sun_cm; the cheap arbiter catches none |

- **Per seed:** every verdict is the same in all three seeds.
- **Wins:** the cheap system never stops. Under noise, specular, contamination and a frozen image it passes fewer silent errors
  than one premium camera.
- **Losses:**
  - It loses on independent scattered light, on every visible fault, on every common-mode fault, and in healthy operation.
  - While running through contamination and internal faults it passes 16–24% bad pixels.
  - The dual premium system has fewer silent errors than the cheap system in every condition.

## 12. Premium + arbiter hybrid

Seeds reused from study 11. The regression check passes (39 of 39 files).

| criterion | result | value |
|---|---|---|
| H1: P1 + 2 cheap + arbiter vs premium-single: fewer silent errors, coverage kept | **PASS** | silent ratio: noise 0.433; specular 0.087; scatter 0.965 |
| H2: healthy RMSE ≤ 1.02× | **PASS** | 0.9999 |
| H3: 2 premium + 1 cheap with TC vs the dual premium | **FAIL** | more silent errors in 10 of 13 conditions; more coverage everywhere |
| H4: filling premium-invalid pixels (reported) | — | keeps availability (contamination, internal: 0.067 → 1.000), but adds errors where the premium correctly flags sunlight |
| H5: common-mode protection (reported) | expectation did not hold | no meaningful protection; 2 of 12 comparisons cross the line by negligible amounts |

Every verdict is the same in all three seeds. Calibrated k: k_P2C 13.5, k_2P1C 6.7.

## 13. Hybrid follow-up, arms 6–9

Seeds reused from study 11. Both regression checks pass (39 of 39 files).

| criterion | result | value |
|---|---|---|
| H6: dual-arbiter: coverage ≥ 1.5 × the dual's AND silent ≤ 1.1 × the dual's | **FAIL** | coverage 0.755 vs 0.058 (noise), 0.882 vs 0.056 (contamination); more silent errors than the dual in all 13 conditions |
| H7: where it decides wrongly (reported) | — | wrong decisions concentrate at depth edges |
| L1: premium triple + arbiter vs its reference camera | **PASS** | silent ratio: noise 0.116; specular 0.148; scatter 0.997 |
| L2 / L4: arbiter vs median vote (reported) | — | the vote has fewer silent errors in every condition, for both triples; the arbiter keeps more pixels |
| L3: runs through a camera fault with fewer silent errors than one premium camera | **PASS** | contamination 0.0685 vs 0.9337; internal 0.0306 vs 0.2014 |
| L5: common-mode protection (reported) | expectation did not hold | no meaningful protection |

- **Per seed:** H6 fails and L1 and L3 pass in every seed. In seed 20263402, L1's scatter ratio is 1.000, a tie.
- **Calibrated values:** k_3P 42.4; tau_cons 0.204 m.

## 14. Validity output vs voting

Seeds reused from study 11. The regression check passes (39 of 39 files).

| criterion | result | value |
|---|---|---|
| W1-cheap: at the validity setting whose silent rate is closest to the 50 mm vote's, coverage ≥ 1.05 × the vote's | **FAIL** | closest setting: silent 0.057 vs 0.035; coverage ratio 1.009 |
| W1-premium | **FAIL** | closest setting: silent 0.024 vs 0.0008; coverage ratio 0.888 |
| W2-cheap: reference camera flagged within 3 frames in ≥ 95% of contamination and of internal trials; healthy trials with any flag ≤ 1% | **PASS** | 100% on time; 0 false flags |
| W2-premium | **FAIL** | frozen image flagged on time in only 2.7% of trials |
| W3-cheap: healthy RMSE at W1's setting ≤ 1.02 × its own reference camera's | **PASS** | 0.870 |
| W3-premium | **FAIL** | 3.3× |
| W4: some setting above the vote's curve (reported) | "above" by the rule | only outside the vote's range (premium), or from coverage counted over operating frames (cheap, which stops on 41% of fault frames) |

**Pooled over the five W1 conditions** (silent rate / coverage):
- cheap arbiter: 0.145 / 1.000;
- cheap vote 50 mm: 0.035 / 0.789;
- premium arbiter: 0.046 / 0.977;
- premium vote 50 mm: 0.0008 / 0.867.

**Voting stays the better trade-off.** Plots: `validity_tradeoff*.png` in this folder.

## 15. Post hoc: plain arbiter vs the vote at 100 and 200 mm

This comparison was not pre-registered and used no new run. It reads study 14's saved files.
- **Result:** no vote setting matches the plain arbiter's coverage with fewer silent errors, in any condition, for either triple.
- **Coverage:** the arbiter always keeps more pixels.
- **Silent errors:** the vote always lets through fewer, with no overlapping CIs.

| pooled over the five conditions | vote 100 mm silent / arbiter's | vote 200 mm silent / arbiter's | coverage given up at 200 mm |
|---|---|---|---|
| cheap | 0.42× | 0.58× | 7.8 points |
| premium | 0.032× | 0.056× | 5.1 points |

The two methods do not order: neither is better on both axes.

## 16. Mixed sensor types (ToF + stereo)

Setup:
- **Stereo model:** 0.058 px disparity noise primary; 0.15 px as a sensitivity added by amendment 1, before the run.
- **Camera sets:** S1 = three ToF cameras; S2 = two ToF + one stereo; S3 = one ToF + two stereo.
- **Seeds:** reused from study 11. The regression check passes (45 of 45 files).

| criterion | result | value |
|---|---|---|
| M1: ToF-common faults: S2-vote silent ≤ 0.5 × S1-vote's | **FAIL** | 0.814 (S3, post hoc: 0.59) |
| M2: stereo-specific faults: S2-vote ≤ S1-vote | **FAIL** | 1.196 |
| M3: healthy RMSE: S2-vote ≤ 1.05 × S1-vote | **PASS** | 0.860 |
| M1–M3 at 0.15 px | **all FAIL** | 1.077; 1.546; 1.097 |
| M4 (per set): vote-then-arbiter coverage ≥ vote + 0.05 AND silent ≤ 1.25 × vote | **FAIL** every set | silent 1.67–2.25× the vote's |
| M5 (per set): vote-then-arbiter silent ≤ 0.75 × arbiter's, coverage ≥ 0.97× | **FAIL** every set | 0.80–0.92× the arbiter's |
| M6: specular (reported) | common-mode across technologies | stereo is wrong on 97% of its valid patch pixels and agrees with ToF A on the wrong depth on 75% |

Every verdict is the same in each seed. Mixing helps only when the other technology is the majority. Vote-then-arbiter lands
between the vote and the arbiter. Plot: `mixed_tradeoff.png`.

## 17. Navigation study (not run)

- **Status:** only the simulator code is written: `usecases/navigation.py`, committed as work in progress in `72cde0d`. It has
  not run.
- **Not yet written:** the criteria file (`criteria/navigation.yaml`), the runner and the tests.
- **Open decision:** the Stage 2 trial count. The specified 900 closed-loop trials per condition are estimated at several hundred
  CPU-hours here, so the scope needs the user's choice.
- **No navigation results exist.**

## Where the raw data is

- Per-trial result files: `results/<study>_seed<i>_<condition>.json`.
- Combined tables: `results/<study>.{json,md}`.
- Calibrations: `results/<study>_calibration.json`.
- How to reproduce each study: `REPRODUCIBILITY.md` at the repository root.
