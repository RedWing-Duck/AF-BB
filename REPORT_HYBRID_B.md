# Hybrid follow-up: arms 6–9 (dual-arbiter and three premium cameras)

Pre-registered in `criteria/premium_arbiter_b.yaml`: first committed at `30cb729`, final at `5f8f2a0` (a smoke test disclosed:
timing and the regression checks only). Code `183c35c`. The runs record `f311432` for all 39 files; it differs from `183c35c` only
in the criteria, the calibration and its log. The calibration records `5f8f2a0` (`results/hybrid_b_calibration.json`).

The setup is REPORT_HYBRID.md's exactly:
- the premium model and every documented and assumed parameter;
- the 30 Hz clock, with faults in frames 15–44 and every metric over those frames;
- the 13 conditions;
- the trial seeds 20263501–3, reused by instruction, with 3 × 300 = 900 trials per condition;
- the same random draws.

The third premium camera, P3 (camera C's pose), draws from its own generator, so the existing stream is unchanged. No arm uses a
CNN; every arm outputs raw depth. The tables come from `results/hybrid_b.md` / `.json` (`python3 -m usecases.hybrid_b --combine`).
Results are final.

**On the premium parameters:** you told me the parameters were checked against SICK document 8027550 (Tables 11 and 13, section
4.5.2) in the planning conversation. This environment still cannot read the document, so I record that check as your statement.
I have not verified it here.

**Regression checks: both PASS in all 39 files.**
- premium-single and premium-dual (f0, f50, f100) equal REPORT_HYBRID.md's per-trial rows.
- cheap-arbiter equals the premium study's cheap-arbiter-raw rows.

**Short answer:**
- **The dual-arbiter (H6 FAIL)** keeps many more pixels than the dual premium setup under noise and contamination (13–16×
  coverage). But it lets through more silent errors than 1.1× the dual in 10 of 13 conditions, mostly by trusting one camera at
  depth edges (H7).
- **The frozen arbiter on three premium cameras** beats its reference camera on the independent silent faults (L1 PASS) and
  keeps running through a camera fault with fewer silent errors than one premium camera (L3 PASS).
- **A simple median vote beats the arbiter on silent errors in every condition, for both the premium triple and the cheap
  triple (L2, L4).** The arbiter keeps more pixels.

## 1. Arms and calibration

| arm | cameras | rule |
|---|---|---|
| premium-single, premium-dual | P1; P1 + P2 | as REPORT_HYBRID.md |
| dual-arbiter (6) | P1 + P2 | agree within 50 mm and both valid: the mean; disagree: rules (a) and (b) below |
| premium-triple-ref (7) | P1, P2, P3 in the cheap layout | P1 alone, safety-valid pixels; stops on a camera-level error on P1 |
| premium-triple-vote (8) | P1, P2, P3 | the median of the valid cameras, used only if at least two agree within 50 mm |
| premium-triple-arbiter (9) | P1, P2, P3 | the frozen arbiter with invalid pixels dropped per camera; P1 where it is valid and its region is not switched, otherwise TC-weighted fusion of the valid cameras |
| cheap-A, cheap-triple-vote, cheap-arbiter | cheap A, B, C | raw; the same vote rule; the frozen arbiter (k 0.8602) |

**The dual-arbiter's disagreement rules:**
- **(a) Safety map:** if exactly one camera is safety-valid, use that camera.
- **(b) Consistency:** if both are valid, use the camera whose warped frame-to-frame residual is at or below tau_cons while
  the other's is above it.
- **Otherwise:** withhold, as premium-dual does.

**Interference:** f (0, 0.5, 1) is the safety map's interference catch fraction. It changes results only in the interference
condition, and f0 is primary.

**Calibration** (the frozen procedure: healthy static scene, seed 31, 200 trials, the 30 Hz clock):
- **k_3P = 42.38** for the premium triple. With three low-noise cameras, triple collocation mostly sees each camera's constant
  per-trial systematic offset (up to ±20–40 mm). A camera whose offset lies between the other two gets a near-zero variance
  estimate, so the healthy ratio v_A / v_B reaches 40×. The switch therefore fires only on very large disagreements.
- **tau_cons = 0.204 m.** The 99th percentile of the healthy warped frame-to-frame residual is dominated by the nearest-pixel
  warp's error at depth edges. Rule (b) can separate the cameras only when one is off by more than about 20 cm.
- **k_cheap = 0.8602,** the premium study's.

## 2. Criteria

| criterion | result | detail |
|---|---|---|
| H6-dual-arbiter | FAIL | coverage noise_ind: 0.7552 vs 1.5 x 0.0579 = 0.0868 -> pass<br>coverage contamination: 0.8824 vs 1.5 x 0.0559 = 0.0838 -> pass<br>silent healthy: 0.0015 vs 1.1 x 0.0002 = 0.0002 -> fail<br>silent noise_ind: 0.0216 vs 1.1 x 0.0065 = 0.0071 -> fail<br>silent noise_ind_rel: 0.0220 vs 1.1 x 0.0135 = 0.0149 -> fail<br>silent noise_cm: 0.5177 vs 1.1 x 0.1819 = 0.2001 -> fail<br>silent specular_ind: 0.0017 vs 1.1 x 0.0002 = 0.0002 -> fail<br>silent specular_cm: 0.0736 vs 1.1 x 0.0697 = 0.0767 -> pass<br>silent scatter_ind: 0.0076 vs 1.1 x 0.0013 = 0.0014 -> fail<br>silent scatter_cm: 0.0398 vs 1.1 x 0.0366 = 0.0403 -> pass<br>silent sun_ind: 0.0144 vs 1.1 x 0.0001 = 0.0001 -> fail<br>silent sun_cm: 0.0007 vs 1.1 x 0.0001 = 0.0001 -> fail<br>silent contamination: 0.0203 vs 1.1 x 0.0113 = 0.0124 -> fail<br>silent internal: 0.0331 vs 1.1 x 0.0301 = 0.0332 -> pass<br>silent interference: 0.0108 vs 1.1 x 0.0013 = 0.0015 -> fail |
| L1-triple-arbiter-vs-ref | PASS | noise_ind: silent ratio 0.116 (0.114-0.118); coverage 0.9693 vs 0.98 x 0.1369 -> pass<br>specular_ind: silent ratio 0.148 (0.142-0.154); coverage 0.9868 vs 0.98 x 0.8960 -> pass<br>scatter_ind: silent ratio 0.997 (0.995-0.999); coverage 0.9863 vs 0.98 x 0.9385 -> pass |
| L2-triple-arbiter-vs-vote | reported | healthy: silent 0.0017 vs vote 0.0002; coverage 0.9868 vs 0.9542<br>noise_ind: silent 0.0636 vs vote 0.0008; coverage 0.9693 vs 0.8186<br>noise_ind_rel: silent 0.1417 vs vote 0.0030; coverage 0.9750 vs 0.8588<br>noise_cm: silent 0.5440 vs vote 0.1984; coverage 0.2469 vs 0.0354<br>specular_ind: silent 0.0131 vs vote 0.0002; coverage 0.9868 vs 0.9529<br>specular_cm: silent 0.1002 vs vote 0.0781; coverage 0.9232 vs 0.8638<br>scatter_ind: silent 0.0568 vs vote 0.0010; coverage 0.9863 vs 0.9323<br>scatter_cm: silent 0.0622 vs vote 0.0422; coverage 0.9558 vs 0.9164<br>sun_ind: silent 0.0094 vs vote 0.0004; coverage 0.9751 vs 0.8705<br>sun_cm: silent 0.0016 vs vote 0.0002; coverage 0.5065 vs 0.4778<br>contamination: silent 0.0685 vs vote 0.0006; coverage 0.9707 vs 0.8126<br>internal: silent 0.0306 vs vote 0.0015; coverage 0.9702 vs 0.8198<br>interference: silent 0.0703 vs vote 0.0026; coverage 0.9835 vs 0.8984 |
| L3-camera-fault | PASS | contamination: availability 1.000 vs 0.067; silent 0.0685 vs 0.9337 -> pass<br>internal: availability 1.000 vs 0.067; silent 0.0306 vs 0.2014 -> pass |
| L5-common-mode | reported; expectation did not hold | noise_cm cheap-arbiter / cheap-A: 0.990 (0.990-0.990), handled 0.046 -> protection<br>noise_cm premium-triple-arbiter-f0 / premium-triple-ref-f0: 0.994 (0.993-0.996), handled 0.863 -> protection<br>specular_cm cheap-arbiter / cheap-A: 1.000 (1.000-1.000), handled 0.001 -> protection<br>specular_cm premium-triple-arbiter-f0 / premium-triple-ref-f0: 1.134 (1.134-1.135), handled 0.484 -> no protection<br>scatter_cm cheap-arbiter / cheap-A: 1.000 (1.000-1.000), handled 0.001 -> protection<br>scatter_cm premium-triple-arbiter-f0 / premium-triple-ref-f0: 1.090 (1.089-1.091), handled 0.437 -> no protection<br>sun_cm cheap-arbiter / cheap-A: 0.988 (0.988-0.988), handled 0.054 -> protection<br>sun_cm premium-triple-arbiter-f0 / premium-triple-ref-f0: 41.574 (36.740-47.251), handled 1.000 -> no protection |

Per seed:

| seed | H6 | L1 | L3 | L5 expectation |
|---|---|---|---|---|
| 20263401 | FAIL: silent healthy: 0.0015 vs 1.1 x 0.0001 = 0.0002 -> fail; silent noise_ind: 0.0215 vs 1.1 x 0.0068 = 0.0074 -> fail; silent noise_ind_rel: 0.0219 vs 1.1 x 0.0133 = 0.0146 -> fail; silent noise_cm: 0.5108 vs 1.1 x 0.1765 = 0.1941 -> fail; silent specular_ind: 0.0018 vs 1.1 x 0.0002 = 0.0002 -> fail; silent scatter_ind: 0.0078 vs 1.1 x 0.0012 = 0.0013 -> fail; silent sun_ind: 0.0142 vs 1.1 x 0.0001 = 0.0001 -> fail; silent sun_cm: 0.0006 vs 1.1 x 0.0001 = 0.0001 -> fail; silent internal: 0.0327 vs 1.1 x 0.0296 = 0.0325 -> fail; silent interference: 0.0109 vs 1.1 x 0.0013 = 0.0015 -> fail | PASS: noise_ind: silent ratio 0.119 (0.116-0.123); coverage 0.9693 vs 0.98 x 0.1393 -> pass; specular_ind: silent ratio 0.145 (0.135-0.157); coverage 0.9867 vs 0.98 x 0.8973 -> pass; scatter_ind: silent ratio 0.996 (0.993-1.000); coverage 0.9864 vs 0.98 x 0.9369 -> pass | PASS: contamination: availability 1.000 vs 0.067; silent 0.0686 vs 0.9333 -> pass; internal: availability 1.000 vs 0.067; silent 0.0308 vs 0.2024 -> pass | did not hold |
| 20263402 | FAIL: silent healthy: 0.0014 vs 1.1 x 0.0002 = 0.0002 -> fail; silent noise_ind: 0.0214 vs 1.1 x 0.0064 = 0.0071 -> fail; silent noise_ind_rel: 0.0218 vs 1.1 x 0.0133 = 0.0146 -> fail; silent noise_cm: 0.5183 vs 1.1 x 0.1765 = 0.1942 -> fail; silent specular_ind: 0.0017 vs 1.1 x 0.0002 = 0.0002 -> fail; silent scatter_ind: 0.0074 vs 1.1 x 0.0013 = 0.0014 -> fail; silent sun_ind: 0.0143 vs 1.1 x 0.0001 = 0.0001 -> fail; silent sun_cm: 0.0008 vs 1.1 x 0.0001 = 0.0001 -> fail; silent contamination: 0.0201 vs 1.1 x 0.0112 = 0.0124 -> fail; silent internal: 0.0329 vs 1.1 x 0.0295 = 0.0325 -> fail; silent interference: 0.0108 vs 1.1 x 0.0013 = 0.0015 -> fail | PASS: noise_ind: silent ratio 0.116 (0.113-0.120); coverage 0.9696 vs 0.98 x 0.1363 -> pass; specular_ind: silent ratio 0.148 (0.138-0.159); coverage 0.9872 vs 0.98 x 0.8957 -> pass; scatter_ind: silent ratio 1.000 (0.996-1.004); coverage 0.9863 vs 0.98 x 0.9390 -> pass | PASS: contamination: availability 1.000 vs 0.067; silent 0.0685 vs 0.9318 -> pass; internal: availability 1.000 vs 0.067; silent 0.0305 vs 0.1998 -> pass | did not hold |
| 20263403 | FAIL: silent healthy: 0.0014 vs 1.1 x 0.0002 = 0.0002 -> fail; silent noise_ind: 0.0218 vs 1.1 x 0.0062 = 0.0068 -> fail; silent noise_ind_rel: 0.0222 vs 1.1 x 0.0140 = 0.0154 -> fail; silent noise_cm: 0.5241 vs 1.1 x 0.1938 = 0.2132 -> fail; silent specular_ind: 0.0017 vs 1.1 x 0.0002 = 0.0002 -> fail; silent scatter_ind: 0.0077 vs 1.1 x 0.0013 = 0.0015 -> fail; silent sun_ind: 0.0146 vs 1.1 x 0.0001 = 0.0001 -> fail; silent sun_cm: 0.0007 vs 1.1 x 0.0001 = 0.0001 -> fail; silent contamination: 0.0204 vs 1.1 x 0.0034 = 0.0038 -> fail; silent interference: 0.0107 vs 1.1 x 0.0014 = 0.0015 -> fail | PASS: noise_ind: silent ratio 0.114 (0.111-0.117); coverage 0.9690 vs 0.98 x 0.1351 -> pass; specular_ind: silent ratio 0.151 (0.141-0.161); coverage 0.9867 vs 0.98 x 0.8949 -> pass; scatter_ind: silent ratio 0.995 (0.991-0.998); coverage 0.9863 vs 0.98 x 0.9396 -> pass | PASS: contamination: availability 1.000 vs 0.067; silent 0.0684 vs 0.9361 -> pass; internal: availability 1.000 vs 0.067; silent 0.0304 vs 0.2019 -> pass | did not hold |

**Per seed:**
- **H6 fails in every seed.** Contamination and internal pass or fail by seed: internal fails in seeds 20263401 and 20263402,
  and contamination fails in seed 20263402. The pooled internal pass is 0.0331 against a limit of 0.0332.
- **L1 passes in every seed.** In seed 20263402 the scatter_ind ratio is 1.000 (0.996–1.004), a tie.
- **L3 passes in every seed.**

## 3. Per-condition results

- **Handled:** the reference camera's fault-affected pixels (P1's; cheap A's for the cheap arms) that were withheld, or whose
  output does not take the reference's value (switched, replaced, or a vote median from another camera).
- **Detection:** the first fault frame with at least 50% handled; 0 is the first fault frame.

### healthy

| arm | silent error rate (95% CI) | coverage | availability | RMSE usable (m) | edge | interior | handled share of affected px | detected trials | median frames to detect (ms at 30 Hz) |
|---|---|---|---|---|---|---|---|---|---|
| premium-single | 0.0000 (0.0000-0.0000) | 0.9745 | 1.000 | 0.0145 | 0.0146 | 0.0145 | - | 0/0 | - |
| premium-dual-f0 | 0.0002 (0.0001-0.0002) | 0.8907 | 1.000 | 0.0118 | 0.0129 | 0.0116 | - | 0/0 | - |
| dual-arbiter-f0 | 0.0015 (0.0014-0.0015) | 0.8936 | 1.000 | 0.0463 | 0.1254 | 0.0116 | - | 0/0 | - |
| premium-triple-ref-f0 | 0.0000 (0.0000-0.0000) | 0.9745 | 1.000 | 0.0145 | 0.0146 | 0.0145 | - | 0/0 | - |
| premium-triple-vote-f0 | 0.0002 (0.0002-0.0003) | 0.9542 | 1.000 | 0.0141 | 0.0259 | 0.0112 | - | 0/0 | - |
| premium-triple-arbiter-f0 | 0.0017 (0.0016-0.0017) | 0.9868 | 1.000 | 0.0467 | 0.1145 | 0.0146 | - | 0/0 | - |
| cheap-A | 0.0448 (0.0448-0.0449) | 1.0000 | 1.000 | 0.0243 | 0.0303 | 0.0230 | - | 0/0 | - |
| cheap-triple-vote | 0.0212 (0.0212-0.0213) | 0.9059 | 1.000 | 0.0195 | 0.0268 | 0.0181 | - | 0/0 | - |
| cheap-arbiter | 0.0448 (0.0448-0.0449) | 1.0000 | 1.000 | 0.0243 | 0.0303 | 0.0230 | - | 0/0 | - |

### noise_ind

| arm | silent error rate (95% CI) | coverage | availability | RMSE usable (m) | edge | interior | handled share of affected px | detected trials | median frames to detect (ms at 30 Hz) |
|---|---|---|---|---|---|---|---|---|---|
| premium-single | 0.5471 (0.5445-0.5497) | 0.1369 | 1.000 | 0.1244 | 0.0971 | 0.1293 | 0.863 | 900/900 | 0 (0 ms) |
| premium-dual-f0 | 0.0065 (0.0061-0.0069) | 0.0579 | 1.000 | 0.0191 | 0.0187 | 0.0192 | 0.942 | 900/900 | 0 (0 ms) |
| dual-arbiter-f0 | 0.0216 (0.0205-0.0226) | 0.7552 | 1.000 | 0.0604 | 0.1572 | 0.0204 | 0.942 | 900/900 | 0 (0 ms) |
| premium-triple-ref-f0 | 0.5471 (0.5445-0.5497) | 0.1369 | 1.000 | 0.1244 | 0.0971 | 0.1293 | 0.863 | 900/900 | 0 (0 ms) |
| premium-triple-vote-f0 | 0.0008 (0.0007-0.0008) | 0.8186 | 1.000 | 0.0145 | 0.0289 | 0.0112 | 0.985 | 900/900 | 0 (0 ms) |
| premium-triple-arbiter-f0 | 0.0636 (0.0628-0.0646) | 0.9693 | 1.000 | 0.0830 | 0.1960 | 0.0422 | 0.906 | 900/900 | 0 (0 ms) |
| cheap-A | 0.8004 (0.7996-0.8011) | 1.0000 | 1.000 | 0.3887 | 0.4820 | 0.3678 | 0.000 | 0/900 | never |
| cheap-triple-vote | 0.0507 (0.0506-0.0507) | 0.7203 | 1.000 | 0.0270 | 0.0368 | 0.0251 | 0.940 | 900/900 | 0 (0 ms) |
| cheap-arbiter | 0.1697 (0.1695-0.1700) | 1.0000 | 1.000 | 0.1937 | 0.3612 | 0.1394 | 0.992 | 900/900 | 0 (0 ms) |

### noise_ind_rel

| arm | silent error rate (95% CI) | coverage | availability | RMSE usable (m) | edge | interior | handled share of affected px | detected trials | median frames to detect (ms at 30 Hz) |
|---|---|---|---|---|---|---|---|---|---|
| premium-single | 0.3351 (0.3340-0.3361) | 0.4380 | 1.000 | 0.0540 | 0.0522 | 0.0542 | 0.562 | 900/900 | 0 (0 ms) |
| premium-dual-f0 | 0.0135 (0.0129-0.0141) | 0.2670 | 1.000 | 0.0201 | 0.0211 | 0.0199 | 0.733 | 900/900 | 0 (0 ms) |
| dual-arbiter-f0 | 0.0220 (0.0211-0.0229) | 0.6158 | 1.000 | 0.0638 | 0.1663 | 0.0200 | 0.731 | 900/900 | 0 (0 ms) |
| premium-triple-ref-f0 | 0.3351 (0.3340-0.3361) | 0.4380 | 1.000 | 0.0540 | 0.0522 | 0.0542 | 0.562 | 900/900 | 0 (0 ms) |
| premium-triple-vote-f0 | 0.0030 (0.0029-0.0031) | 0.8588 | 1.000 | 0.0160 | 0.0292 | 0.0131 | 0.917 | 900/900 | 0 (0 ms) |
| premium-triple-arbiter-f0 | 0.1417 (0.1408-0.1427) | 0.9750 | 1.000 | 0.0745 | 0.1755 | 0.0361 | 0.600 | 900/900 | 0 (0 ms) |
| cheap-A | 0.8004 (0.7996-0.8011) | 1.0000 | 1.000 | 0.3887 | 0.4820 | 0.3678 | 0.000 | 0/900 | never |
| cheap-triple-vote | 0.0507 (0.0506-0.0507) | 0.7203 | 1.000 | 0.0270 | 0.0368 | 0.0251 | 0.940 | 900/900 | 0 (0 ms) |
| cheap-arbiter | 0.1697 (0.1695-0.1700) | 1.0000 | 1.000 | 0.1937 | 0.3612 | 0.1394 | 0.992 | 900/900 | 0 (0 ms) |

### noise_cm

| arm | silent error rate (95% CI) | coverage | availability | RMSE usable (m) | edge | interior | handled share of affected px | detected trials | median frames to detect (ms at 30 Hz) |
|---|---|---|---|---|---|---|---|---|---|
| premium-single | 0.5471 (0.5445-0.5497) | 0.1369 | 1.000 | 0.1244 | 0.0971 | 0.1293 | 0.863 | 900/900 | 0 (0 ms) |
| premium-dual-f0 | 0.1819 (0.1793-0.1847) | 0.0162 | 1.000 | 0.0424 | 0.0308 | 0.0466 | 0.984 | 900/900 | 0 (0 ms) |
| dual-arbiter-f0 | 0.5177 (0.5151-0.5203) | 0.1067 | 1.000 | 0.1334 | 0.1946 | 0.1173 | 0.942 | 900/900 | 0 (0 ms) |
| premium-triple-ref-f0 | 0.5471 (0.5445-0.5497) | 0.1369 | 1.000 | 0.1244 | 0.0971 | 0.1293 | 0.863 | 900/900 | 0 (0 ms) |
| premium-triple-vote-f0 | 0.1984 (0.1956-0.2010) | 0.0354 | 1.000 | 0.0466 | 0.0422 | 0.0482 | 0.980 | 900/900 | 0 (0 ms) |
| premium-triple-arbiter-f0 | 0.5440 (0.5420-0.5461) | 0.2469 | 1.000 | 0.1355 | 0.1809 | 0.1249 | 0.863 | 900/900 | 0 (0 ms) |
| cheap-A | 0.8004 (0.7996-0.8011) | 1.0000 | 1.000 | 0.3887 | 0.4820 | 0.3678 | 0.000 | 0/900 | never |
| cheap-triple-vote | 0.5412 (0.5384-0.5439) | 0.1890 | 1.000 | 0.1484 | 0.1397 | 0.1503 | 0.905 | 900/900 | 0 (0 ms) |
| cheap-arbiter | 0.7926 (0.7918-0.7934) | 1.0000 | 1.000 | 0.3882 | 0.4820 | 0.3672 | 0.046 | 0/900 | never |

### specular_ind

| arm | silent error rate (95% CI) | coverage | availability | RMSE usable (m) | edge | interior | handled share of affected px | detected trials | median frames to detect (ms at 30 Hz) |
|---|---|---|---|---|---|---|---|---|---|
| premium-single | 0.0883 (0.0878-0.0889) | 0.8960 | 1.000 | 0.8324 | 0.1328 | 0.9076 | 0.484 | 900/900 | 0 (0 ms) |
| premium-dual-f0 | 0.0002 (0.0001-0.0003) | 0.7339 | 1.000 | 0.0123 | 0.0129 | 0.0122 | 0.999 | 900/900 | 0 (0 ms) |
| dual-arbiter-f0 | 0.0017 (0.0017-0.0018) | 0.8138 | 1.000 | 0.0516 | 0.1329 | 0.0140 | 0.998 | 900/900 | 0 (0 ms) |
| premium-triple-ref-f0 | 0.0883 (0.0878-0.0889) | 0.8960 | 1.000 | 0.8324 | 0.1328 | 0.9076 | 0.484 | 900/900 | 0 (0 ms) |
| premium-triple-vote-f0 | 0.0002 (0.0002-0.0003) | 0.9529 | 1.000 | 0.0143 | 0.0260 | 0.0115 | 1.000 | 900/900 | 0 (0 ms) |
| premium-triple-arbiter-f0 | 0.0131 (0.0126-0.0136) | 0.9868 | 1.000 | 0.1958 | 0.1441 | 0.2037 | 0.928 | 900/900 | 0 (0 ms) |
| cheap-A | 0.1981 (0.1972-0.1990) | 1.0000 | 1.000 | 1.1674 | 0.2842 | 1.2698 | 0.000 | 0/900 | never |
| cheap-triple-vote | 0.0225 (0.0224-0.0225) | 0.8938 | 1.000 | 0.0202 | 0.0269 | 0.0190 | 1.000 | 900/900 | 0 (0 ms) |
| cheap-arbiter | 0.0554 (0.0554-0.0555) | 1.0000 | 1.000 | 0.1192 | 0.1217 | 0.1187 | 0.992 | 900/900 | 0 (0 ms) |

### specular_cm

| arm | silent error rate (95% CI) | coverage | availability | RMSE usable (m) | edge | interior | handled share of affected px | detected trials | median frames to detect (ms at 30 Hz) |
|---|---|---|---|---|---|---|---|---|---|
| premium-single | 0.0883 (0.0878-0.0889) | 0.8960 | 1.000 | 0.8324 | 0.1328 | 0.9076 | 0.484 | 900/900 | 0 (0 ms) |
| premium-dual-f0 | 0.0697 (0.0693-0.0701) | 0.7865 | 1.000 | 0.7147 | 0.0828 | 0.7711 | 0.643 | 900/900 | 0 (0 ms) |
| dual-arbiter-f0 | 0.0736 (0.0732-0.0741) | 0.7928 | 1.000 | 0.7315 | 0.1540 | 0.7879 | 0.636 | 900/900 | 0 (0 ms) |
| premium-triple-ref-f0 | 0.0883 (0.0878-0.0889) | 0.8960 | 1.000 | 0.8324 | 0.1328 | 0.9076 | 0.484 | 900/900 | 0 (0 ms) |
| premium-triple-vote-f0 | 0.0781 (0.0776-0.0785) | 0.8638 | 1.000 | 0.7675 | 0.0939 | 0.8290 | 0.790 | 900/900 | 0 (0 ms) |
| premium-triple-arbiter-f0 | 0.1002 (0.0996-0.1008) | 0.9232 | 1.000 | 0.8704 | 0.1832 | 0.9473 | 0.484 | 900/900 | 0 (0 ms) |
| cheap-A | 0.1981 (0.1972-0.1990) | 1.0000 | 1.000 | 1.1674 | 0.2842 | 1.2698 | 0.000 | 0/900 | never |
| cheap-triple-vote | 0.1060 (0.1055-0.1066) | 0.8212 | 1.000 | 0.7055 | 0.1310 | 0.7612 | 0.780 | 900/900 | 0 (0 ms) |
| cheap-arbiter | 0.1980 (0.1972-0.1989) | 1.0000 | 1.000 | 1.1674 | 0.2842 | 1.2698 | 0.001 | 0/900 | never |

### scatter_ind

| arm | silent error rate (95% CI) | coverage | availability | RMSE usable (m) | edge | interior | handled share of affected px | detected trials | median frames to detect (ms at 30 Hz) |
|---|---|---|---|---|---|---|---|---|---|
| premium-single | 0.0570 (0.0564-0.0577) | 0.9385 | 1.000 | 0.1151 | 0.3026 | 0.0275 | 0.437 | 350/900 | 0 (0 ms) |
| premium-dual-f0 | 0.0013 (0.0012-0.0014) | 0.8248 | 1.000 | 0.0120 | 0.0134 | 0.0118 | 0.970 | 900/900 | 0 (0 ms) |
| dual-arbiter-f0 | 0.0076 (0.0074-0.0079) | 0.8602 | 1.000 | 0.0520 | 0.1497 | 0.0128 | 0.954 | 900/900 | 0 (0 ms) |
| premium-triple-ref-f0 | 0.0570 (0.0564-0.0577) | 0.9385 | 1.000 | 0.1151 | 0.3026 | 0.0275 | 0.437 | 350/900 | 0 (0 ms) |
| premium-triple-vote-f0 | 0.0010 (0.0009-0.0011) | 0.9323 | 1.000 | 0.0144 | 0.0277 | 0.0115 | 0.995 | 900/900 | 0 (0 ms) |
| premium-triple-arbiter-f0 | 0.0568 (0.0562-0.0575) | 0.9863 | 1.000 | 0.1250 | 0.3138 | 0.0271 | 0.454 | 818/900 | 5 (167 ms) |
| cheap-A | 0.1280 (0.1271-0.1288) | 1.0000 | 1.000 | 0.1663 | 0.3999 | 0.0437 | 0.000 | 0/900 | never |
| cheap-triple-vote | 0.0263 (0.0262-0.0263) | 0.8846 | 1.000 | 0.0200 | 0.0260 | 0.0191 | 0.971 | 900/900 | 0 (0 ms) |
| cheap-arbiter | 0.0940 (0.0934-0.0945) | 1.0000 | 1.000 | 0.1467 | 0.3557 | 0.0326 | 0.808 | 900/900 | 1 (33 ms) |

### scatter_cm

| arm | silent error rate (95% CI) | coverage | availability | RMSE usable (m) | edge | interior | handled share of affected px | detected trials | median frames to detect (ms at 30 Hz) |
|---|---|---|---|---|---|---|---|---|---|
| premium-single | 0.0570 (0.0564-0.0577) | 0.9385 | 1.000 | 0.1151 | 0.3026 | 0.0275 | 0.437 | 350/900 | 0 (0 ms) |
| premium-dual-f0 | 0.0366 (0.0363-0.0370) | 0.8547 | 1.000 | 0.0644 | 0.1821 | 0.0205 | 0.670 | 900/900 | 0 (0 ms) |
| dual-arbiter-f0 | 0.0398 (0.0394-0.0401) | 0.8591 | 1.000 | 0.0840 | 0.2388 | 0.0221 | 0.662 | 900/900 | 0 (0 ms) |
| premium-triple-ref-f0 | 0.0570 (0.0564-0.0577) | 0.9385 | 1.000 | 0.1151 | 0.3026 | 0.0275 | 0.437 | 350/900 | 0 (0 ms) |
| premium-triple-vote-f0 | 0.0422 (0.0419-0.0426) | 0.9164 | 1.000 | 0.0717 | 0.1996 | 0.0219 | 0.765 | 900/900 | 0 (0 ms) |
| premium-triple-arbiter-f0 | 0.0622 (0.0614-0.0629) | 0.9558 | 1.000 | 0.1312 | 0.3421 | 0.0288 | 0.437 | 352/900 | 0 (0 ms) |
| cheap-A | 0.1280 (0.1271-0.1288) | 1.0000 | 1.000 | 0.1663 | 0.3999 | 0.0437 | 0.000 | 0/900 | never |
| cheap-triple-vote | 0.0797 (0.0794-0.0800) | 0.9005 | 1.000 | 0.0906 | 0.2370 | 0.0313 | 0.676 | 900/900 | 0 (0 ms) |
| cheap-arbiter | 0.1280 (0.1271-0.1288) | 1.0000 | 1.000 | 0.1663 | 0.3999 | 0.0437 | 0.001 | 0/900 | never |

### sun_ind

| arm | silent error rate (95% CI) | coverage | availability | RMSE usable (m) | edge | interior | handled share of affected px | detected trials | median frames to detect (ms at 30 Hz) |
|---|---|---|---|---|---|---|---|---|---|
| premium-single | 0.0000 (0.0000-0.0000) | 0.4855 | 1.000 | 0.0147 | 0.0150 | 0.0146 | 1.000 | 900/900 | 0 (0 ms) |
| premium-dual-f0 | 0.0001 (0.0001-0.0001) | 0.4590 | 1.000 | 0.0115 | 0.0133 | 0.0113 | 1.000 | 900/900 | 0 (0 ms) |
| dual-arbiter-f0 | 0.0144 (0.0135-0.0152) | 0.8197 | 1.000 | 0.0546 | 0.1506 | 0.0157 | 1.000 | 900/900 | 0 (0 ms) |
| premium-triple-ref-f0 | 0.0000 (0.0000-0.0000) | 0.4855 | 1.000 | 0.0147 | 0.0150 | 0.0146 | 1.000 | 900/900 | 0 (0 ms) |
| premium-triple-vote-f0 | 0.0004 (0.0004-0.0004) | 0.8705 | 1.000 | 0.0140 | 0.0274 | 0.0108 | 1.000 | 900/900 | 0 (0 ms) |
| premium-triple-arbiter-f0 | 0.0094 (0.0091-0.0097) | 0.9751 | 1.000 | 0.0635 | 0.1635 | 0.0157 | 1.000 | 900/900 | 0 (0 ms) |
| cheap-A | 0.4189 (0.4184-0.4193) | 1.0000 | 1.000 | 0.2621 | 0.3574 | 0.2392 | 0.000 | 0/900 | never |
| cheap-triple-vote | 0.0352 (0.0352-0.0353) | 0.8102 | 1.000 | 0.0232 | 0.0322 | 0.0215 | 0.937 | 900/900 | 0 (0 ms) |
| cheap-arbiter | 0.1103 (0.1100-0.1106) | 1.0000 | 1.000 | 0.1304 | 0.2743 | 0.0753 | 0.990 | 900/900 | 0 (0 ms) |

### sun_cm

| arm | silent error rate (95% CI) | coverage | availability | RMSE usable (m) | edge | interior | handled share of affected px | detected trials | median frames to detect (ms at 30 Hz) |
|---|---|---|---|---|---|---|---|---|---|
| premium-single | 0.0000 (0.0000-0.0000) | 0.4855 | 1.000 | 0.0147 | 0.0150 | 0.0146 | 1.000 | 900/900 | 0 (0 ms) |
| premium-dual-f0 | 0.0001 (0.0001-0.0001) | 0.4410 | 1.000 | 0.0115 | 0.0134 | 0.0113 | 1.000 | 900/900 | 0 (0 ms) |
| dual-arbiter-f0 | 0.0007 (0.0006-0.0007) | 0.4493 | 1.000 | 0.0263 | 0.0785 | 0.0113 | 1.000 | 900/900 | 0 (0 ms) |
| premium-triple-ref-f0 | 0.0000 (0.0000-0.0000) | 0.4855 | 1.000 | 0.0147 | 0.0150 | 0.0146 | 1.000 | 900/900 | 0 (0 ms) |
| premium-triple-vote-f0 | 0.0002 (0.0002-0.0002) | 0.4778 | 1.000 | 0.0130 | 0.0235 | 0.0112 | 1.000 | 900/900 | 0 (0 ms) |
| premium-triple-arbiter-f0 | 0.0016 (0.0015-0.0017) | 0.5065 | 1.000 | 0.0409 | 0.1109 | 0.0147 | 1.000 | 900/900 | 0 (0 ms) |
| cheap-A | 0.4189 (0.4184-0.4193) | 1.0000 | 1.000 | 0.2621 | 0.3574 | 0.2392 | 0.000 | 0/900 | never |
| cheap-triple-vote | 0.1072 (0.1069-0.1074) | 0.5546 | 1.000 | 0.0626 | 0.0764 | 0.0603 | 0.899 | 900/900 | 0 (0 ms) |
| cheap-arbiter | 0.4137 (0.4132-0.4142) | 1.0000 | 1.000 | 0.2616 | 0.3573 | 0.2386 | 0.054 | 0/900 | never |

### contamination

| arm | silent error rate (95% CI) | coverage | availability | RMSE usable (m) | edge | interior | handled share of affected px | detected trials | median frames to detect (ms at 30 Hz) |
|---|---|---|---|---|---|---|---|---|---|
| premium-single | 0.9337 (0.9330-0.9345) | 0.9907 | 0.067 | 0.6087 | 0.6494 | 0.5971 | 0.937 | 900/900 | 2 (67 ms) |
| premium-dual-f0 | 0.0113 (0.0082-0.0148) | 0.0559 | 0.067 | 0.0182 | 0.0188 | 0.0177 | 1.000 | 900/900 | 0 (0 ms) |
| dual-arbiter-f0 | 0.0203 (0.0193-0.0212) | 0.8824 | 1.000 | 0.0688 | 0.1582 | 0.0426 | 0.999 | 900/900 | 0 (0 ms) |
| premium-triple-ref-f0 | 0.9337 (0.9330-0.9345) | 0.9907 | 0.067 | 0.6087 | 0.6494 | 0.5971 | 0.937 | 900/900 | 2 (67 ms) |
| premium-triple-vote-f0 | 0.0006 (0.0006-0.0007) | 0.8126 | 1.000 | 0.0142 | 0.0288 | 0.0109 | 1.000 | 900/900 | 0 (0 ms) |
| premium-triple-arbiter-f0 | 0.0685 (0.0676-0.0695) | 0.9707 | 1.000 | 0.1556 | 0.2684 | 0.1281 | 0.950 | 900/900 | 2 (67 ms) |
| cheap-A | 0.9807 (0.9799-0.9815) | 1.0000 | 1.000 | 0.6049 | 0.7107 | 0.5820 | 0.000 | 0/900 | never |
| cheap-triple-vote | 0.0391 (0.0390-0.0391) | 0.6653 | 1.000 | 0.0268 | 0.0430 | 0.0235 | 0.999 | 900/900 | 0 (0 ms) |
| cheap-arbiter | 0.2445 (0.2441-0.2448) | 1.0000 | 1.000 | 0.2669 | 0.4882 | 0.1968 | 0.996 | 900/900 | 0 (0 ms) |

### internal

| arm | silent error rate (95% CI) | coverage | availability | RMSE usable (m) | edge | interior | handled share of affected px | detected trials | median frames to detect (ms at 30 Hz) |
|---|---|---|---|---|---|---|---|---|---|
| premium-single | 0.2014 (0.1991-0.2035) | 0.9644 | 0.067 | 0.2039 | 0.4393 | 0.0568 | 0.975 | 900/900 | 2 (67 ms) |
| premium-dual-f0 | 0.0301 (0.0292-0.0310) | 0.7493 | 0.067 | 0.0483 | 0.1161 | 0.0184 | 0.993 | 900/900 | 0 (0 ms) |
| dual-arbiter-f0 | 0.0331 (0.0316-0.0346) | 0.5224 | 1.000 | 0.0717 | 0.1579 | 0.0209 | 0.993 | 900/900 | 1 (33 ms) |
| premium-triple-ref-f0 | 0.2014 (0.1991-0.2035) | 0.9644 | 0.067 | 0.2039 | 0.4393 | 0.0568 | 0.975 | 900/900 | 2 (67 ms) |
| premium-triple-vote-f0 | 0.0015 (0.0014-0.0015) | 0.8198 | 1.000 | 0.0207 | 0.0524 | 0.0109 | 0.999 | 900/900 | 0 (0 ms) |
| premium-triple-arbiter-f0 | 0.0306 (0.0297-0.0314) | 0.9702 | 1.000 | 0.0883 | 0.2298 | 0.0217 | 0.976 | 900/900 | 2 (67 ms) |
| cheap-A | 0.5560 (0.5545-0.5576) | 1.0000 | 1.000 | 0.6343 | 1.0528 | 0.5146 | 0.000 | 0/900 | never |
| cheap-triple-vote | 0.0411 (0.0411-0.0412) | 0.7795 | 1.000 | 0.0379 | 0.0905 | 0.0226 | 0.983 | 900/900 | 0 (0 ms) |
| cheap-arbiter | 0.1621 (0.1616-0.1626) | 1.0000 | 1.000 | 0.2166 | 0.4947 | 0.0916 | 0.936 | 900/900 | 1 (33 ms) |

### interference

| arm | silent error rate (95% CI) | coverage | availability | RMSE usable (m) | edge | interior | handled share of affected px | detected trials | median frames to detect (ms at 30 Hz) |
|---|---|---|---|---|---|---|---|---|---|
| premium-single | 0.0000 (0.0000-0.0000) | 0.9745 | 1.000 | 0.0145 | 0.0146 | 0.0145 | - | 0/0 | - |
| premium-dual-f0 | 0.0013 (0.0013-0.0014) | 0.7213 | 1.000 | 0.0129 | 0.0135 | 0.0129 | 0.964 | 900/900 | 0 (0 ms) |
| premium-dual-f50 | 0.0005 (0.0005-0.0006) | 0.7057 | 1.000 | 0.0120 | 0.0129 | 0.0119 | 0.984 | 900/900 | 0 (0 ms) |
| premium-dual-f100 | 0.0001 (0.0001-0.0002) | 0.6905 | 1.000 | 0.0116 | 0.0125 | 0.0114 | 1.000 | 900/900 | 0 (0 ms) |
| dual-arbiter-f0 | 0.0108 (0.0105-0.0110) | 0.7841 | 1.000 | 0.0487 | 0.1284 | 0.0182 | 0.939 | 900/900 | 0 (0 ms) |
| dual-arbiter-f50 | 0.0093 (0.0091-0.0095) | 0.8029 | 1.000 | 0.0484 | 0.1270 | 0.0191 | 0.959 | 900/900 | 0 (0 ms) |
| dual-arbiter-f100 | 0.0040 (0.0038-0.0042) | 0.8176 | 1.000 | 0.0457 | 0.1252 | 0.0126 | 1.000 | 900/900 | 0 (0 ms) |
| premium-triple-ref-f0 | 0.0691 (0.0687-0.0696) | 0.9452 | 1.000 | 0.0602 | 0.0508 | 0.0616 | 0.187 | 0/900 | never |
| premium-triple-ref-f50 | 0.0361 (0.0358-0.0364) | 0.9034 | 1.000 | 0.0446 | 0.0379 | 0.0456 | 0.594 | 900/900 | 0 (0 ms) |
| premium-triple-ref-f100 | 0.0000 (0.0000-0.0000) | 0.8617 | 1.000 | 0.0145 | 0.0145 | 0.0145 | 1.000 | 900/900 | 0 (0 ms) |
| premium-triple-vote-f0 | 0.0026 (0.0026-0.0027) | 0.8984 | 1.000 | 0.0159 | 0.0253 | 0.0140 | 0.987 | 900/900 | 0 (0 ms) |
| premium-triple-vote-f50 | 0.0009 (0.0009-0.0010) | 0.8905 | 1.000 | 0.0144 | 0.0246 | 0.0122 | 0.994 | 900/900 | 0 (0 ms) |
| premium-triple-vote-f100 | 0.0003 (0.0003-0.0003) | 0.8832 | 1.000 | 0.0136 | 0.0241 | 0.0112 | 1.000 | 900/900 | 0 (0 ms) |
| premium-triple-arbiter-f0 | 0.0703 (0.0699-0.0707) | 0.9835 | 1.000 | 0.0746 | 0.1263 | 0.0610 | 0.187 | 3/900 | 13 (433 ms) |
| premium-triple-arbiter-f50 | 0.0383 (0.0379-0.0386) | 0.9822 | 1.000 | 0.0629 | 0.1226 | 0.0448 | 0.594 | 900/900 | 0 (0 ms) |
| premium-triple-arbiter-f100 | 0.0033 (0.0032-0.0034) | 0.9799 | 1.000 | 0.0479 | 0.1185 | 0.0148 | 1.000 | 900/900 | 0 (0 ms) |
| cheap-A | 0.1208 (0.1204-0.1212) | 1.0000 | 1.000 | 0.0678 | 0.0702 | 0.0673 | 0.000 | 0/900 | never |
| cheap-triple-vote | 0.0289 (0.0288-0.0290) | 0.8554 | 1.000 | 0.0222 | 0.0289 | 0.0210 | 0.968 | 900/900 | 0 (0 ms) |
| cheap-arbiter | 0.1061 (0.1058-0.1064) | 1.0000 | 1.000 | 0.0570 | 0.0686 | 0.0544 | 0.346 | 899/900 | 4 (133 ms) |

### H7: dual-arbiter decisions (f0; pixel-frames where it trusted one camera)

| condition | step | category | decided | wrong (chosen camera error > 50 mm) | share wrong | chose the camera with the larger error |
|---|---|---|---|---|---|---|
| healthy | (a) safety map | moving_object | 10605 | 2066 | 0.195 | 0.339 |
| healthy | (a) safety map | depth_edge | 93347 | 59147 | 0.634 | 0.698 |
| healthy | (a) safety map | elsewhere | 82483 | 2910 | 0.035 | 0.339 |
| healthy | (b) consistency | moving_object | 3929 | 455 | 0.116 | 0.213 |
| healthy | (b) consistency | depth_edge | 38891 | 32552 | 0.837 | 0.888 |
| healthy | (b) consistency | elsewhere | 5071 | 179 | 0.035 | 0.414 |
| noise_ind | (a) safety map | moving_object | 3431465 | 47814 | 0.014 | 0.009 |
| noise_ind | (a) safety map | depth_edge | 5017765 | 478446 | 0.095 | 0.031 |
| noise_ind | (a) safety map | elsewhere | 47685267 | 763441 | 0.016 | 0.004 |
| noise_ind | (b) consistency | moving_object | 106366 | 2400 | 0.023 | 0.027 |
| noise_ind | (b) consistency | depth_edge | 91839 | 7242 | 0.079 | 0.041 |
| noise_ind | (b) consistency | elsewhere | 1503503 | 19507 | 0.013 | 0.006 |
| noise_ind_rel | (a) safety map | moving_object | 1832278 | 35849 | 0.020 | 0.024 |
| noise_ind_rel | (a) safety map | depth_edge | 2755319 | 309087 | 0.112 | 0.093 |
| noise_ind_rel | (a) safety map | elsewhere | 23582723 | 436732 | 0.019 | 0.020 |
| noise_ind_rel | (b) consistency | moving_object | 41311 | 3122 | 0.076 | 0.096 |
| noise_ind_rel | (b) consistency | depth_edge | 75000 | 19034 | 0.254 | 0.238 |
| noise_ind_rel | (b) consistency | elsewhere | 648544 | 19619 | 0.030 | 0.028 |
| noise_cm | (a) safety map | moving_object | 1419239 | 599329 | 0.422 | 0.252 |
| noise_cm | (a) safety map | depth_edge | 394354 | 216634 | 0.549 | 0.293 |
| noise_cm | (a) safety map | elsewhere | 5534532 | 3435627 | 0.621 | 0.291 |
| noise_cm | (b) consistency | moving_object | 30020 | 13183 | 0.439 | 0.316 |
| noise_cm | (b) consistency | depth_edge | 4374 | 2542 | 0.581 | 0.439 |
| noise_cm | (b) consistency | elsewhere | 124138 | 69771 | 0.562 | 0.332 |
| specular_ind | (a) safety map | moving_object | 10538 | 2119 | 0.201 | 0.357 |
| specular_ind | (a) safety map | depth_edge | 181672 | 64016 | 0.352 | 0.361 |
| specular_ind | (a) safety map | elsewhere | 6074066 | 5272 | 0.001 | 0.005 |
| specular_ind | (b) consistency | moving_object | 4226 | 632 | 0.150 | 0.265 |
| specular_ind | (b) consistency | depth_edge | 42190 | 32853 | 0.779 | 0.821 |
| specular_ind | (b) consistency | elsewhere | 316448 | 244 | 0.001 | 0.007 |
| specular_cm | (a) safety map | moving_object | 9865 | 2019 | 0.205 | 0.372 |
| specular_cm | (a) safety map | depth_edge | 96370 | 62000 | 0.643 | 0.642 |
| specular_cm | (a) safety map | elsewhere | 366734 | 195525 | 0.533 | 0.309 |
| specular_cm | (b) consistency | moving_object | 3911 | 449 | 0.115 | 0.211 |
| specular_cm | (b) consistency | depth_edge | 39060 | 32720 | 0.838 | 0.884 |
| specular_cm | (b) consistency | elsewhere | 10171 | 2323 | 0.228 | 0.286 |
| scatter_ind | (a) safety map | moving_object | 7859 | 1117 | 0.142 | 0.222 |
| scatter_ind | (a) safety map | depth_edge | 1521933 | 274028 | 0.180 | 0.100 |
| scatter_ind | (a) safety map | elsewhere | 1091954 | 105341 | 0.096 | 0.079 |
| scatter_ind | (b) consistency | moving_object | 4011 | 249 | 0.062 | 0.106 |
| scatter_ind | (b) consistency | depth_edge | 245502 | 68273 | 0.278 | 0.191 |
| scatter_ind | (b) consistency | elsewhere | 66983 | 7553 | 0.113 | 0.049 |
| scatter_cm | (a) safety map | moving_object | 7428 | 2483 | 0.334 | 0.434 |
| scatter_cm | (a) safety map | depth_edge | 148092 | 130115 | 0.879 | 0.609 |
| scatter_cm | (a) safety map | elsewhere | 141839 | 46510 | 0.328 | 0.463 |
| scatter_cm | (b) consistency | moving_object | 4060 | 674 | 0.166 | 0.217 |
| scatter_cm | (b) consistency | depth_edge | 53710 | 52031 | 0.969 | 0.741 |
| scatter_cm | (b) consistency | elsewhere | 12595 | 9180 | 0.729 | 0.545 |
| sun_ind | (a) safety map | moving_object | 2130250 | 21984 | 0.010 | 0.008 |
| sun_ind | (a) safety map | depth_edge | 3357407 | 379281 | 0.113 | 0.041 |
| sun_ind | (a) safety map | elsewhere | 24417727 | 565226 | 0.023 | 0.006 |
| sun_ind | (b) consistency | moving_object | 2267 | 319 | 0.141 | 0.287 |
| sun_ind | (b) consistency | depth_edge | 9558 | 5991 | 0.627 | 0.768 |
| sun_ind | (b) consistency | elsewhere | 3985 | 135 | 0.034 | 0.402 |
| sun_cm | (a) safety map | moving_object | 266803 | 1706 | 0.006 | 0.011 |
| sun_cm | (a) safety map | depth_edge | 60641 | 15536 | 0.256 | 0.305 |
| sun_cm | (a) safety map | elsewhere | 345520 | 620 | 0.002 | 0.046 |
| sun_cm | (b) consistency | moving_object | 1977 | 193 | 0.098 | 0.230 |
| sun_cm | (b) consistency | depth_edge | 7043 | 3702 | 0.526 | 0.714 |
| sun_cm | (b) consistency | elsewhere | 3785 | 131 | 0.035 | 0.422 |
| contamination | (a) safety map | moving_object | 5733146 | 65437 | 0.011 | 0.002 |
| contamination | (a) safety map | depth_edge | 5540296 | 513194 | 0.093 | 0.021 |
| contamination | (a) safety map | elsewhere | 59958516 | 840464 | 0.014 | 0.001 |
| contamination | (b) consistency | moving_object | 31767 | 3762 | 0.118 | 0.119 |
| contamination | (b) consistency | depth_edge | 208706 | 21276 | 0.102 | 0.030 |
| contamination | (b) consistency | elsewhere | 1410717 | 37986 | 0.027 | 0.004 |
| internal | (a) safety map | moving_object | 5692665 | 58991 | 0.010 | 0.003 |
| internal | (a) safety map | depth_edge | 4493254 | 469294 | 0.104 | 0.016 |
| internal | (a) safety map | elsewhere | 28981347 | 777377 | 0.027 | 0.008 |
| internal | (b) consistency | moving_object | 6902 | 3805 | 0.551 | 0.584 |
| internal | (b) consistency | depth_edge | 5978 | 1387 | 0.232 | 0.185 |
| internal | (b) consistency | elsewhere | 3635 | 491 | 0.135 | 0.129 |
| interference | (a) safety map | moving_object | 364295 | 14143 | 0.039 | 0.044 |
| interference | (a) safety map | depth_edge | 455190 | 120543 | 0.265 | 0.271 |
| interference | (a) safety map | elsewhere | 1238545 | 182829 | 0.148 | 0.178 |
| interference | (b) consistency | moving_object | 190881 | 17052 | 0.089 | 0.060 |
| interference | (b) consistency | depth_edge | 210183 | 44484 | 0.212 | 0.212 |
| interference | (b) consistency | elsewhere | 2750003 | 242089 | 0.088 | 0.061 |

### L4: layering table (silent error rate ratio, paired bootstrap 95% CI; coverage)

| condition | cheap arbiter / cheap A | cheap arbiter / cheap vote | premium arbiter / premium ref | premium arbiter / premium vote | coverage cheap arb / A / vote | coverage premium arb / ref / vote |
|---|---|---|---|---|---|---|
| healthy | 1.000 (1.000-1.000) | 2.110 (2.106-2.114) | 50.504 (45.111-57.030) | 6.782 (6.160-7.490) | 1.000 / 1.000 / 0.906 | 0.987 / 0.974 / 0.954 |
| noise_ind | 0.212 (0.212-0.213) | 3.350 (3.343-3.356) | 0.116 (0.114-0.118) | 82.122 (77.306-87.009) | 1.000 / 1.000 / 0.720 | 0.969 / 0.137 / 0.819 |
| noise_ind_rel | 0.212 (0.212-0.213) | 3.350 (3.343-3.356) | 0.423 (0.421-0.426) | 46.839 (45.078-48.672) | 1.000 / 1.000 / 0.720 | 0.975 / 0.438 / 0.859 |
| noise_cm | 0.990 (0.990-0.990) | 1.464 (1.459-1.470) | 0.994 (0.993-0.996) | 2.742 (2.714-2.771) | 1.000 / 1.000 / 0.189 | 0.247 / 0.137 / 0.035 |
| specular_ind | 0.280 (0.279-0.281) | 2.468 (2.462-2.473) | 0.148 (0.142-0.154) | 53.174 (47.514-60.108) | 1.000 / 1.000 / 0.894 | 0.987 / 0.896 / 0.953 |
| specular_cm | 1.000 (1.000-1.000) | 1.868 (1.865-1.870) | 1.134 (1.134-1.135) | 1.283 (1.281-1.285) | 1.000 / 1.000 / 0.821 | 0.923 / 0.896 / 0.864 |
| scatter_ind | 0.734 (0.732-0.736) | 3.574 (3.550-3.599) | 0.997 (0.995-0.999) | 57.122 (53.550-60.962) | 1.000 / 1.000 / 0.885 | 0.986 / 0.939 / 0.932 |
| scatter_cm | 1.000 (1.000-1.000) | 1.605 (1.596-1.616) | 1.090 (1.089-1.091) | 1.472 (1.460-1.485) | 1.000 / 1.000 / 0.901 | 0.956 / 0.939 / 0.916 |
| sun_ind | 0.263 (0.263-0.264) | 3.131 (3.123-3.139) | 245.195 (218.204-278.821) | 22.793 (21.092-24.705) | 1.000 / 1.000 / 0.810 | 0.975 / 0.486 / 0.870 |
| sun_cm | 0.988 (0.988-0.988) | 3.861 (3.854-3.868) | 41.574 (36.740-47.251) | 9.178 (8.277-10.167) | 1.000 / 1.000 / 0.555 | 0.507 / 0.486 / 0.478 |
| contamination | 0.249 (0.249-0.250) | 6.258 (6.245-6.270) | 0.073 (0.072-0.074) | 106.105 (99.323-113.319) | 1.000 / 1.000 / 0.665 | 0.971 / 0.991 / 0.813 |
| internal | 0.291 (0.291-0.292) | 3.940 (3.929-3.952) | 0.152 (0.148-0.156) | 20.844 (20.346-21.364) | 1.000 / 1.000 / 0.779 | 0.970 / 0.964 / 0.820 |
| interference | 0.878 (0.876-0.880) | 3.670 (3.657-3.683) | 1.016 (1.015-1.017) | 26.665 (25.933-27.411) | 1.000 / 1.000 / 0.855 | 0.984 / 0.945 / 0.898 |

### Silent error rate / coverage per seed

| condition | arm | 20263401 | 20263402 | 20263403 |
|---|---|---|---|---|
| healthy | premium-single | 0.0000 / 0.9742 | 0.0000 / 0.9747 | 0.0000 / 0.9745 |
| healthy | premium-dual-f0 | 0.0001 / 0.8901 | 0.0002 / 0.8900 | 0.0002 / 0.8921 |
| healthy | dual-arbiter-f0 | 0.0015 / 0.8930 | 0.0014 / 0.8928 | 0.0014 / 0.8948 |
| healthy | premium-triple-ref-f0 | 0.0000 / 0.9742 | 0.0000 / 0.9747 | 0.0000 / 0.9745 |
| healthy | premium-triple-vote-f0 | 0.0003 / 0.9539 | 0.0003 / 0.9544 | 0.0002 / 0.9543 |
| healthy | premium-triple-arbiter-f0 | 0.0017 / 0.9866 | 0.0017 / 0.9871 | 0.0016 / 0.9865 |
| healthy | cheap-A | 0.0448 / 1.0000 | 0.0448 / 1.0000 | 0.0449 / 1.0000 |
| healthy | cheap-triple-vote | 0.0212 / 0.9057 | 0.0213 / 0.9059 | 0.0213 / 0.9061 |
| healthy | cheap-arbiter | 0.0448 / 1.0000 | 0.0448 / 1.0000 | 0.0449 / 1.0000 |
| noise_ind | premium-single | 0.5405 / 0.1393 | 0.5471 / 0.1363 | 0.5537 / 0.1351 |
| noise_ind | premium-dual-f0 | 0.0068 / 0.0596 | 0.0064 / 0.0574 | 0.0062 / 0.0565 |
| noise_ind | dual-arbiter-f0 | 0.0215 / 0.7540 | 0.0214 / 0.7558 | 0.0218 / 0.7556 |
| noise_ind | premium-triple-ref-f0 | 0.5405 / 0.1393 | 0.5471 / 0.1363 | 0.5537 / 0.1351 |
| noise_ind | premium-triple-vote-f0 | 0.0008 / 0.8191 | 0.0008 / 0.8173 | 0.0007 / 0.8193 |
| noise_ind | premium-triple-arbiter-f0 | 0.0645 / 0.9693 | 0.0634 / 0.9696 | 0.0629 / 0.9690 |
| noise_ind | cheap-A | 0.7982 / 1.0000 | 0.8009 / 1.0000 | 0.8020 / 1.0000 |
| noise_ind | cheap-triple-vote | 0.0507 / 0.7197 | 0.0508 / 0.7199 | 0.0505 / 0.7213 |
| noise_ind | cheap-arbiter | 0.1704 / 1.0000 | 0.1700 / 1.0000 | 0.1688 / 1.0000 |
| noise_ind_rel | premium-single | 0.3335 / 0.4391 | 0.3352 / 0.4376 | 0.3364 / 0.4373 |
| noise_ind_rel | premium-dual-f0 | 0.0133 / 0.2680 | 0.0133 / 0.2659 | 0.0140 / 0.2671 |
| noise_ind_rel | dual-arbiter-f0 | 0.0219 / 0.6156 | 0.0218 / 0.6153 | 0.0222 / 0.6166 |
| noise_ind_rel | premium-triple-ref-f0 | 0.3335 / 0.4391 | 0.3352 / 0.4376 | 0.3364 / 0.4373 |
| noise_ind_rel | premium-triple-vote-f0 | 0.0030 / 0.8587 | 0.0030 / 0.8582 | 0.0030 / 0.8597 |
| noise_ind_rel | premium-triple-arbiter-f0 | 0.1417 / 0.9749 | 0.1421 / 0.9753 | 0.1414 / 0.9747 |
| noise_ind_rel | cheap-A | 0.7982 / 1.0000 | 0.8009 / 1.0000 | 0.8020 / 1.0000 |
| noise_ind_rel | cheap-triple-vote | 0.0507 / 0.7197 | 0.0508 / 0.7199 | 0.0505 / 0.7213 |
| noise_ind_rel | cheap-arbiter | 0.1704 / 1.0000 | 0.1700 / 1.0000 | 0.1688 / 1.0000 |
| noise_cm | premium-single | 0.5405 / 0.1393 | 0.5471 / 0.1363 | 0.5537 / 0.1351 |
| noise_cm | premium-dual-f0 | 0.1765 / 0.0170 | 0.1765 / 0.0163 | 0.1938 / 0.0152 |
| noise_cm | dual-arbiter-f0 | 0.5108 / 0.1084 | 0.5183 / 0.1058 | 0.5241 / 0.1058 |
| noise_cm | premium-triple-ref-f0 | 0.5405 / 0.1393 | 0.5471 / 0.1363 | 0.5537 / 0.1351 |
| noise_cm | premium-triple-vote-f0 | 0.1924 / 0.0372 | 0.1951 / 0.0354 | 0.2085 / 0.0337 |
| noise_cm | premium-triple-arbiter-f0 | 0.5381 / 0.2503 | 0.5457 / 0.2453 | 0.5483 / 0.2451 |
| noise_cm | cheap-A | 0.7982 / 1.0000 | 0.8009 / 1.0000 | 0.8020 / 1.0000 |
| noise_cm | cheap-triple-vote | 0.5343 / 0.1917 | 0.5425 / 0.1876 | 0.5471 / 0.1879 |
| noise_cm | cheap-arbiter | 0.7903 / 1.0000 | 0.7935 / 1.0000 | 0.7941 / 1.0000 |
| specular_ind | premium-single | 0.0868 / 0.8973 | 0.0887 / 0.8957 | 0.0896 / 0.8949 |
| specular_ind | premium-dual-f0 | 0.0002 / 0.7362 | 0.0002 / 0.7324 | 0.0002 / 0.7330 |
| specular_ind | dual-arbiter-f0 | 0.0018 / 0.8145 | 0.0017 / 0.8128 | 0.0017 / 0.8141 |
| specular_ind | premium-triple-ref-f0 | 0.0868 / 0.8973 | 0.0887 / 0.8957 | 0.0896 / 0.8949 |
| specular_ind | premium-triple-vote-f0 | 0.0003 / 0.9525 | 0.0003 / 0.9530 | 0.0002 / 0.9531 |
| specular_ind | premium-triple-arbiter-f0 | 0.0126 / 0.9867 | 0.0131 / 0.9872 | 0.0135 / 0.9867 |
| specular_ind | cheap-A | 0.1954 / 1.0000 | 0.1986 / 1.0000 | 0.2001 / 1.0000 |
| specular_ind | cheap-triple-vote | 0.0224 / 0.8939 | 0.0225 / 0.8935 | 0.0225 / 0.8940 |
| specular_ind | cheap-arbiter | 0.0553 / 1.0000 | 0.0556 / 1.0000 | 0.0554 / 1.0000 |
| specular_cm | premium-single | 0.0868 / 0.8973 | 0.0887 / 0.8957 | 0.0896 / 0.8949 |
| specular_cm | premium-dual-f0 | 0.0688 / 0.7881 | 0.0695 / 0.7847 | 0.0709 / 0.7865 |
| specular_cm | dual-arbiter-f0 | 0.0728 / 0.7946 | 0.0735 / 0.7912 | 0.0746 / 0.7927 |
| specular_cm | premium-triple-ref-f0 | 0.0868 / 0.8973 | 0.0887 / 0.8957 | 0.0896 / 0.8949 |
| specular_cm | premium-triple-vote-f0 | 0.0769 / 0.8654 | 0.0781 / 0.8632 | 0.0793 / 0.8628 |
| specular_cm | premium-triple-arbiter-f0 | 0.0986 / 0.9245 | 0.1007 / 0.9232 | 0.1014 / 0.9219 |
| specular_cm | cheap-A | 0.1954 / 1.0000 | 0.1986 / 1.0000 | 0.2001 / 1.0000 |
| specular_cm | cheap-triple-vote | 0.1049 / 0.8229 | 0.1058 / 0.8203 | 0.1075 / 0.8205 |
| specular_cm | cheap-arbiter | 0.1954 / 1.0000 | 0.1986 / 1.0000 | 0.2001 / 1.0000 |
| scatter_ind | premium-single | 0.0578 / 0.9369 | 0.0562 / 0.9390 | 0.0571 / 0.9396 |
| scatter_ind | premium-dual-f0 | 0.0012 / 0.8223 | 0.0013 / 0.8254 | 0.0013 / 0.8267 |
| scatter_ind | dual-arbiter-f0 | 0.0078 / 0.8591 | 0.0074 / 0.8601 | 0.0077 / 0.8615 |
| scatter_ind | premium-triple-ref-f0 | 0.0578 / 0.9369 | 0.0562 / 0.9390 | 0.0571 / 0.9396 |
| scatter_ind | premium-triple-vote-f0 | 0.0010 / 0.9316 | 0.0011 / 0.9324 | 0.0010 / 0.9329 |
| scatter_ind | premium-triple-arbiter-f0 | 0.0576 / 0.9864 | 0.0562 / 0.9863 | 0.0568 / 0.9863 |
| scatter_ind | cheap-A | 0.1300 / 1.0000 | 0.1268 / 1.0000 | 0.1272 / 1.0000 |
| scatter_ind | cheap-triple-vote | 0.0262 / 0.8835 | 0.0263 / 0.8852 | 0.0263 / 0.8850 |
| scatter_ind | cheap-arbiter | 0.0954 / 1.0000 | 0.0937 / 1.0000 | 0.0928 / 1.0000 |
| scatter_cm | premium-single | 0.0578 / 0.9369 | 0.0562 / 0.9390 | 0.0571 / 0.9396 |
| scatter_cm | premium-dual-f0 | 0.0360 / 0.8514 | 0.0362 / 0.8550 | 0.0376 / 0.8577 |
| scatter_cm | dual-arbiter-f0 | 0.0395 / 0.8560 | 0.0393 / 0.8594 | 0.0407 / 0.8619 |
| scatter_cm | premium-triple-ref-f0 | 0.0578 / 0.9369 | 0.0562 / 0.9390 | 0.0571 / 0.9396 |
| scatter_cm | premium-triple-vote-f0 | 0.0420 / 0.9136 | 0.0416 / 0.9171 | 0.0431 / 0.9184 |
| scatter_cm | premium-triple-arbiter-f0 | 0.0631 / 0.9545 | 0.0613 / 0.9562 | 0.0621 / 0.9566 |
| scatter_cm | cheap-A | 0.1300 / 1.0000 | 0.1268 / 1.0000 | 0.1272 / 1.0000 |
| scatter_cm | cheap-triple-vote | 0.0795 / 0.8984 | 0.0787 / 0.9007 | 0.0810 / 0.9024 |
| scatter_cm | cheap-arbiter | 0.1300 / 1.0000 | 0.1268 / 1.0000 | 0.1272 / 1.0000 |
| sun_ind | premium-single | 0.0000 / 0.4855 | 0.0000 / 0.4856 | 0.0000 / 0.4855 |
| sun_ind | premium-dual-f0 | 0.0001 / 0.4590 | 0.0001 / 0.4582 | 0.0001 / 0.4596 |
| sun_ind | dual-arbiter-f0 | 0.0142 / 0.8183 | 0.0143 / 0.8194 | 0.0146 / 0.8214 |
| sun_ind | premium-triple-ref-f0 | 0.0000 / 0.4855 | 0.0000 / 0.4856 | 0.0000 / 0.4855 |
| sun_ind | premium-triple-vote-f0 | 0.0004 / 0.8709 | 0.0004 / 0.8710 | 0.0004 / 0.8695 |
| sun_ind | premium-triple-arbiter-f0 | 0.0099 / 0.9750 | 0.0091 / 0.9754 | 0.0092 / 0.9748 |
| sun_ind | cheap-A | 0.4175 / 1.0000 | 0.4192 / 1.0000 | 0.4200 / 1.0000 |
| sun_ind | cheap-triple-vote | 0.0352 / 0.8099 | 0.0353 / 0.8100 | 0.0352 / 0.8108 |
| sun_ind | cheap-arbiter | 0.1109 / 1.0000 | 0.1104 / 1.0000 | 0.1096 / 1.0000 |
| sun_cm | premium-single | 0.0000 / 0.4855 | 0.0000 / 0.4856 | 0.0000 / 0.4855 |
| sun_cm | premium-dual-f0 | 0.0001 / 0.4409 | 0.0001 / 0.4402 | 0.0001 / 0.4419 |
| sun_cm | dual-arbiter-f0 | 0.0006 / 0.4492 | 0.0008 / 0.4485 | 0.0007 / 0.4501 |
| sun_cm | premium-triple-ref-f0 | 0.0000 / 0.4855 | 0.0000 / 0.4856 | 0.0000 / 0.4855 |
| sun_cm | premium-triple-vote-f0 | 0.0002 / 0.4776 | 0.0002 / 0.4777 | 0.0002 / 0.4782 |
| sun_cm | premium-triple-arbiter-f0 | 0.0017 / 0.5066 | 0.0017 / 0.5068 | 0.0013 / 0.5061 |
| sun_cm | cheap-A | 0.4175 / 1.0000 | 0.4192 / 1.0000 | 0.4200 / 1.0000 |
| sun_cm | cheap-triple-vote | 0.1065 / 0.5560 | 0.1067 / 0.5537 | 0.1083 / 0.5542 |
| sun_cm | cheap-arbiter | 0.4123 / 1.0000 | 0.4143 / 1.0000 | 0.4146 / 1.0000 |
| contamination | premium-single | 0.9333 / 0.9903 | 0.9318 / 0.9907 | 0.9361 / 0.9909 |
| contamination | premium-dual-f0 | 0.0186 / 0.0571 | 0.0112 / 0.0574 | 0.0034 / 0.0531 |
| contamination | dual-arbiter-f0 | 0.0203 / 0.8802 | 0.0201 / 0.8817 | 0.0204 / 0.8854 |
| contamination | premium-triple-ref-f0 | 0.9333 / 0.9903 | 0.9318 / 0.9907 | 0.9361 / 0.9909 |
| contamination | premium-triple-vote-f0 | 0.0007 / 0.8129 | 0.0007 / 0.8112 | 0.0006 / 0.8138 |
| contamination | premium-triple-arbiter-f0 | 0.0686 / 0.9706 | 0.0685 / 0.9710 | 0.0684 / 0.9704 |
| contamination | cheap-A | 0.9790 / 1.0000 | 0.9784 / 1.0000 | 0.9848 / 1.0000 |
| contamination | cheap-triple-vote | 0.0391 / 0.6644 | 0.0392 / 0.6652 | 0.0389 / 0.6665 |
| contamination | cheap-arbiter | 0.2452 / 1.0000 | 0.2447 / 1.0000 | 0.2435 / 1.0000 |
| internal | premium-single | 0.2024 / 0.9646 | 0.1998 / 0.9646 | 0.2019 / 0.9640 |
| internal | premium-dual-f0 | 0.0296 / 0.7452 | 0.0295 / 0.7496 | 0.0313 / 0.7532 |
| internal | dual-arbiter-f0 | 0.0327 / 0.5266 | 0.0329 / 0.5210 | 0.0338 / 0.5195 |
| internal | premium-triple-ref-f0 | 0.2024 / 0.9646 | 0.1998 / 0.9646 | 0.2019 / 0.9640 |
| internal | premium-triple-vote-f0 | 0.0014 / 0.8199 | 0.0015 / 0.8184 | 0.0014 / 0.8211 |
| internal | premium-triple-arbiter-f0 | 0.0308 / 0.9702 | 0.0305 / 0.9705 | 0.0304 / 0.9699 |
| internal | cheap-A | 0.5606 / 1.0000 | 0.5547 / 1.0000 | 0.5527 / 1.0000 |
| internal | cheap-triple-vote | 0.0413 / 0.7775 | 0.0412 / 0.7796 | 0.0409 / 0.7813 |
| internal | cheap-arbiter | 0.1634 / 1.0000 | 0.1622 / 1.0000 | 0.1606 / 1.0000 |
| interference | premium-single | 0.0000 / 0.9742 | 0.0000 / 0.9747 | 0.0000 / 0.9745 |
| interference | premium-dual-f0 | 0.0013 / 0.7199 | 0.0013 / 0.7218 | 0.0014 / 0.7222 |
| interference | dual-arbiter-f0 | 0.0109 / 0.7832 | 0.0108 / 0.7844 | 0.0107 / 0.7847 |
| interference | premium-triple-ref-f0 | 0.0694 / 0.9448 | 0.0687 / 0.9453 | 0.0694 / 0.9456 |
| interference | premium-triple-vote-f0 | 0.0027 / 0.8970 | 0.0026 / 0.8991 | 0.0026 / 0.8992 |
| interference | premium-triple-arbiter-f0 | 0.0706 / 0.9834 | 0.0698 / 0.9837 | 0.0704 / 0.9834 |
| interference | cheap-A | 0.1212 / 1.0000 | 0.1205 / 1.0000 | 0.1206 / 1.0000 |
| interference | cheap-triple-vote | 0.0290 / 0.8546 | 0.0289 / 0.8557 | 0.0289 / 0.8560 |
| interference | cheap-arbiter | 0.1066 / 1.0000 | 0.1057 / 1.0000 | 0.1059 / 1.0000 |

## 4. H7: where the dual-arbiter decides wrongly

The H7 table in section 3 lists every pixel-frame where rule (a) or (b) chose one camera, by category and condition.
- **Categories:** moving obstacle; within 2 px of a true depth edge; elsewhere.
- **Wrong:** the chosen camera's error is above 50 mm.

**Findings:**
- **Depth edges are where it goes wrong.** On healthy frames, 63% of rule (a) decisions at edges are wrong, and 84% of rule
  (b) decisions. Elsewhere the rate is 3.5% for both rules. At edges the two cameras disagree through parallax and reprojection
  misalignment, not through a fault:
  - the isolated-pixel rule flags one of them, so (a) trusts the other, which is off by the misalignment;
  - the warp's own error is largest at edges, so (b) picks the wrong camera as often as not (it chose the camera with the
    larger error 89% of the time on healthy edges).
- **Moving obstacle:** on healthy frames 20% of (a) and 12% of (b) decisions are wrong. Under the internal fault (a frozen P1
  image), (b) is wrong on 55% of its moving-obstacle decisions. P1's frozen image is consistent with its own history, so the
  warp cannot tell that it is stale where the obstacle moves.
- **Under the independent faults most decisions are right, but there are many of them:**
  - Elsewhere, rule (a) is wrong on 1.6% (noise_ind), 0.1% (specular_ind), 1.4% (contamination) and 2.7% (internal) of
    decisions.
  - At depth edges it is wrong on 9–10% (35% under specular_ind).
  - Rule (b) is wrong on 0.1–3% elsewhere (14% under internal).
  - Because the decisions cover most of the image (rule (a) alone makes 56 million pixel-frame decisions under noise_ind),
    even these rates raise the silent rate above the dual's.
- **Under common-mode faults (both cameras faulted), the decisions are near chance.** Wrong rates are 42–62% under noise_cm,
  and 33–97% under scatter_cm.

## 5. L2 and L4: the vote against the arbiter

**Stated plainly: the median vote beats the arbiter on silent error rate in every one of the 13 conditions, for both
triples.**

| triple | arbiter / vote, silent error rate | coverage |
|---|---|---|
| premium | 1.28× (specular_cm) up to 106× (contamination) | the arbiter keeps more in every condition: healthy 0.987 vs 0.954; noise_ind 0.969 vs 0.819; contamination 0.971 vs 0.813 |
| cheap | 1.46× (noise_cm) up to 6.26× (contamination) | the arbiter outputs every pixel; the vote 0.19–0.91 |

**The layering** (section 3, L4 table): relative to its own reference camera, each arbiter helps on independent faults:

| condition | cheap arbiter / cheap A | premium arbiter / its reference |
|---|---|---|
| noise_ind | 0.212 | 0.116 |
| specular_ind | 0.280 | 0.148 |
| contamination | 0.249 | 0.073 |
| internal | 0.291 | 0.152 |
| scattered light (independent) | 0.734 | 0.997, a tie |

**Where each arbiter loses to its own reference camera:**
- **The premium arbiter:**
  - healthy: 50× (0.0017 vs 0.0000);
  - sun_ind 245× and sun_cm 42×;
  - specular_cm 1.13× and scatter_cm 1.09×;
  - interference 1.016×.

  It replaces P1's flagged pixels (at depth edges, and the sunlit half) with fused P2/P3 values, and those carry
  reprojection and sunlight errors that the reference withholds. Its edge RMSE on healthy frames is 0.114 m, against 0.015 m.
- **The cheap arbiter** never loses to cheap A: it is at worst equal (1.000 on healthy frames, specular_cm and scatter_cm).

The vote wins because it needs agreement per pixel. A single wrong camera, or a misaligned edge pixel, cannot reach the output
unless a second camera agrees with it. The arbiter decides per 8×8 region, and with k_3P = 42 it rarely switches. When P1 is
invalid it fuses whatever is valid, without any agreement test.

**Not pre-registered, reported for context:** the cheap triple vote's silent rate is below one premium camera's under the
independent faults, for example noise_ind 0.051 vs 0.547 and specular_ind 0.022 vs 0.088. It is worse on healthy frames (0.021
vs 0.000) and under sunlight.

## 6. L3 and L5

**L3 PASS.** When P1 is contaminated or frozen, the premium triple arbiter keeps running and lets through fewer silent errors
than a single premium camera:

| condition | availability (arbiter vs single) | silent rate (arbiter vs single) | vote's silent rate |
|---|---|---|---|
| contamination | 1.000 vs 0.067 | 0.0685 vs 0.934 | 0.0006 |
| internal | 1.000 vs 0.067 | 0.0306 vs 0.201 | 0.0015 |

The premium triple vote also keeps running, with far fewer silent errors.

**L5.** The expectation was that neither triple catches common-mode faults, read as: the upper CI of arbiter / reference is not
below 1. **By that reading it did not hold in 5 of 8 comparisons, but every such effect is 1.2% or less:**

| arbiter / its reference | ratio | handled share of affected pixels |
|---|---|---|
| cheap, noise_cm | 0.990 | 0.046 |
| cheap, sun_cm | 0.988 | 0.054 |
| cheap, specular_cm | 1.000 | 0.001 |
| cheap, scatter_cm | 1.000 | 0.001 |
| premium, noise_cm | 0.994 | 0.863, mostly the safety map's isolated-pixel rule, as in REPORT_PREMIUM.md |

- **The cheap specular_cm and scatter_cm rows** are "protection" only because their upper CI rounds below 1.
- **The premium triple arbiter is worse than its reference** in specular_cm (1.13×), scatter_cm (1.09×) and sun_cm (42×).
- **In practice neither triple's arbiter catches the shared faults.** Under common-mode faults the premium vote is also
  much worse than under independent ones (noise_cm 0.198, specular_cm 0.078), though still below the reference.

## 7. Every loss and tie

- **dual-arbiter vs premium-dual:**
  - **Coverage:** higher in every condition except internal (0.522 vs 0.749, over 30 operating frames against the dual's 2).
  - **Silent rate:** higher in all 13 conditions. It is within 1.1× only in specular_cm, scatter_cm and internal.
- **premium-triple-arbiter vs premium-triple-ref:**
  - **Better:** noise_ind, noise_ind_rel, noise_cm (0.994), specular_ind, contamination, internal.
  - **Tie:** scatter_ind 0.997, and 1.000 in one seed.
  - **Worse:** healthy, specular_cm, scatter_cm, sun_ind, sun_cm, interference.
- **premium-triple-arbiter vs premium-triple-vote:** worse on silent errors in all 13 conditions; higher coverage in all 13.
- **cheap-arbiter vs cheap-triple-vote:** worse on silent errors in all 13 conditions; higher coverage in all 13.
- **cheap-arbiter vs cheap-A:**
  - **Better:** every independent fault, and interference (0.878).
  - **Nearly equal:** noise_cm and sun_cm (0.990, 0.988).
  - **Ties:** healthy, specular_cm and scatter_cm (1.000).
- **Interference:** the premium triple's reference P1 is interfered with by P2 and P3, so premium-triple-ref (0.069 at f0) is
  worse than premium-single (0.000). The triple vote (0.0026) is too, and the triple arbiter (0.070) is about equal to its
  reference.

## 8. Check cost per frame

These are hand counts:

| check | FLOPs per frame |
|---|---|
| dual-arbiter (dual check + two warps + decisions) | 500,736 |
| premium triple vote (two reprojections + vote) | 362,496 |
| premium triple arbiter (TC, switch, two reprojections) | 385,536 |
| premium-dual | 162,816 |
| premium internal diagnostics | not documented |

## 9. Limitations

- **Everything in REPORT_PREMIUM.md §9 and REPORT_HYBRID.md §8 applies.** In particular:
  - it is a simulation;
  - at 64 × 48 the premium's isolated-pixel rule flags edge and halo pixels;
  - the diagnostic coverage is undocumented;
  - the cheap model has no systematic error;
  - edge flying pixels are not modelled;
  - each fault has a single magnitude;
  - independent faults are always on P1 / A.
- **The premium parameters** are the earlier prompt's quoted values. The check against the SICK document is your statement,
  not verified here.
- **Two thresholds are extreme,** set by the premium model's systematic-error assumption (k_3P = 42) and by the nearest-pixel
  warp (tau_cons = 0.20 m). A different systematic-error model or a better warp would change the dual-arbiter and the triple
  arbiter.
- **The dual-arbiter's disagreement rule** applies only where the raw values disagree, as specified. Pixels that agree but
  carry a flag are withheld, as in premium-dual.
- **The trial seeds are reused by instruction,** so the results are not independent of REPORT_PREMIUM.md and REPORT_HYBRID.md.

## 10. Conclusion

- **Two premium cameras cannot resolve their own disagreements safely with a safety map and frame-to-frame consistency
  alone.** The dual-arbiter recovers most of the coverage the dual premium setup throws away (0.76 vs 0.06 under noise; 0.88
  vs 0.06 under contamination). But its decisions at depth edges are wrong most of the time, so it lets more silent errors
  through than the dual in every condition (H6 fails).
- **With three premium cameras, the frozen arbiter improves on its reference camera** for single-camera faults (L1) and keeps
  the system running through a camera fault (L3).
- **The simplest rule wins in both the cheap and the premium triple.** Wherever cameras can vote, a per-pixel median that needs
  two cameras to agree within 50 mm lets through far fewer silent errors than the arbiter in every condition, at some cost in
  coverage.
- **The arbiter's advantage is coverage, not safety,** as in REPORT_PREMIUM.md and REPORT_HYBRID.md.
- **No combination here protects against faults all cameras share.**

Stopped here, as instructed.
