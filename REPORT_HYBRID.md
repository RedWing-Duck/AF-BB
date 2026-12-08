# Premium cameras plus cheap cameras and the arbiter (hybrid study)

Pre-registered in `criteria/premium_arbiter.yaml`: first committed at `3920260`, final at `bbab965` (a smoke test disclosed:
timing and the regression check only). Code `c58a1be`. The runs record `eae6410` for all 39 files; it differs from `c58a1be`
only in the criteria, the calibration and its log. The calibration records `bbab965` (`results/hybrid_calibration.json`).

Setup: REPORT_PREMIUM.md's setup exactly (`usecases/premium.py`, unchanged). That covers:
- the premium model, with its documented values quoted from the earlier prompt (not verified against SICK document 8027550)
  and its assumptions;
- the 30 Hz clock, with faults in frames 15–44 and every metric over those frames;
- the 13 conditions;
- the trial seeds 20263501–3, reused by instruction, with 3 × 300 = 900 trials per condition.

No arm uses a CNN; every arm outputs raw depth. The tables come from `results/hybrid.md` / `.json`
(`python3 -m usecases.hybrid --combine`). Results are final.

**Regression check: PASS.** premium-single and premium-dual (f0, f50, f100) reproduce REPORT_PREMIUM.md's per-trial rows exactly
in all 39 files.

**Short answer: yes for one premium camera, no for two.**
- **One premium camera (H1, H2 pass in every seed).** Two cheap cameras and the arbiter behind it cut silent errors, without
  losing coverage or healthy accuracy:
  - specular (independent): 0.087×
  - noise (independent): 0.43×
  - scattered light (independent): 0.965×, a small cut
- **Two premium cameras (H3 fails in every seed).** Replacing the dual's agreement check with triple collocation over two
  premium cameras and one cheap camera keeps more pixels, but lets more silent errors through in 10 of 13 conditions.
- **Common-mode faults (H5).** The cheap cameras add no protection in any meaningful amount. Two comparisons crossed the
  pre-registered line by negligible amounts (section 5).

## 1. Arms

| arm | cameras | rule |
|---|---|---|
| premium-single | P1 | its safety map; a camera-level error stops it (REPORT_PREMIUM.md) |
| premium-dual | P1, P2 (5 cm left) | a pixel is used only if both mark it valid and they agree within 50 mm; output is the mean |
| hybrid-P2C-respect | P1 as reference A; cheap B (5 cm left, 2×), cheap C (5 cm right, 1.5×) | details below |
| hybrid-P2C-fill | as respect | details below |
| hybrid-2P1C | P1 as A, P2 as B, cheap C as C | details below |

**hybrid-P2C-respect:**
- P1-invalid pixels stay withheld, and a camera-level error on P1 stops the system.
- On P1-valid pixels, the frozen switch test (triple collocation per 8×8 region) moves a region to TC-weighted B/C fusion.

**hybrid-P2C-fill:**
- As respect, but P1-invalid pixels are output as the B/C fusion where B and C are both valid and agree within 50 mm.
- After a camera-level error on P1 it falls back to B/C instead of stopping.

**hybrid-2P1C:**
- P2's flagged pixels count as invalid.
- The output rule is as respect: triple collocation isolates P1 and moves it to P2/C fusion.

**Interference:** f (0, 0.5, 1) is the fraction of interference stripes the safety map catches. It changes results only in the
interference condition, and f0 is primary. In the hybrids, P1 is the camera as it sits in a multi-camera system, so it gets
interference stripes like the dual's P1.

**Calibration** (the frozen procedure per camera set: healthy static scene, seed 31, 200 trials, the 30 Hz clock):

| camera set | k |
|---|---|
| P2C | 13.48 |
| 2P1C | 6.695 |

The cheap-only arbiter's k was 0.8602. These values are high because of the premium model's systematic error, which is up to
±20 mm and constant per trial. Triple collocation assigns it to P1's variance. In near, bright regions the cheap B and C are less
noisy than that, so on healthy frames v_A can exceed v_B and v_C several times over.

The result is that the switch fires only on large disagreements. On healthy frames it switches 0.02% of usable pixels.

## 2. Criteria

| criterion | result | detail |
|---|---|---|
| H1-respect-vs-single | PASS | noise_ind: silent ratio 0.433 (0.431-0.436); coverage 0.1363 vs 0.98 x 0.1369 = 0.1342 -> pass<br>specular_ind: silent ratio 0.087 (0.085-0.088); coverage 0.8956 vs 0.98 x 0.8960 = 0.8780 -> pass<br>scatter_ind: silent ratio 0.965 (0.964-0.966); coverage 0.9378 vs 0.98 x 0.9385 = 0.9197 -> pass |
| H2-healthy-rmse | PASS | 0.9999 (0.9998-0.9999) vs <= 1.02 |
| H3-2P1C-vs-dual | FAIL | healthy: silent 0.0000 vs 0.0002; coverage 0.9744 vs 0.8907 -> pass<br>noise_ind: silent 0.1179 vs 0.0065; coverage 0.1362 vs 0.0579 -> fail<br>noise_ind_rel: silent 0.2175 vs 0.0135; coverage 0.4368 vs 0.2670 -> fail<br>noise_cm: silent 0.5471 vs 0.1819; coverage 0.1369 vs 0.0162 -> fail<br>specular_ind: silent 0.0039 vs 0.0002; coverage 0.8958 vs 0.7339 -> fail<br>specular_cm: silent 0.0883 vs 0.0697; coverage 0.8960 vs 0.7865 -> fail<br>scatter_ind: silent 0.0478 vs 0.0013; coverage 0.9366 vs 0.8248 -> fail<br>scatter_cm: silent 0.0570 vs 0.0366; coverage 0.9385 vs 0.8547 -> fail<br>sun_ind: silent 0.0000 vs 0.0001; coverage 0.4855 vs 0.4590 -> pass<br>sun_cm: silent 0.0000 vs 0.0001; coverage 0.4855 vs 0.4410 -> pass<br>contamination: silent 0.2498 vs 0.0113; coverage 0.9698 vs 0.0559 -> fail<br>internal: silent 0.1993 vs 0.0301; coverage 0.9644 vs 0.7493 -> fail<br>interference: silent 0.0687 vs 0.0013; coverage 0.9452 vs 0.7213 -> fail |
| H4-fill-gain-and-cost | reported | healthy: coverage 0.9745 -> 0.9778 (+0.0033); silent 0.0000 -> 0.0006 (+0.0006); availability 1.000 -> 1.000<br>noise_ind: coverage 0.1363 -> 0.6900 (+0.5537); silent 0.2370 -> 0.0781 (-0.1589); availability 1.000 -> 1.000<br>noise_ind_rel: coverage 0.4375 -> 0.7818 (+0.3442); silent 0.3124 -> 0.1910 (-0.1214); availability 1.000 -> 1.000<br>noise_cm: coverage 0.1369 -> 0.1810 (+0.0441); silent 0.5471 -> 0.5556 (+0.0085); availability 1.000 -> 1.000<br>specular_ind: coverage 0.8956 -> 0.9703 (+0.0747); silent 0.0077 -> 0.0082 (+0.0006); availability 1.000 -> 1.000<br>specular_cm: coverage 0.8960 -> 0.9088 (+0.0129); silent 0.0883 -> 0.0947 (+0.0064); availability 1.000 -> 1.000<br>scatter_ind: coverage 0.9378 -> 0.9528 (+0.0150); silent 0.0550 -> 0.0567 (+0.0017); availability 1.000 -> 1.000<br>scatter_cm: coverage 0.9385 -> 0.9511 (+0.0127); silent 0.0570 -> 0.0655 (+0.0086); availability 1.000 -> 1.000<br>sun_ind: coverage 0.4855 -> 0.8151 (+0.3296); silent 0.0000 -> 0.0149 (+0.0149); availability 1.000 -> 1.000<br>sun_cm: coverage 0.4855 -> 0.5267 (+0.0411); silent 0.0000 -> 0.0307 (+0.0306); availability 1.000 -> 1.000<br>contamination: coverage 0.9757 -> 0.6847 (+-0.2910); silent 0.4821 -> 0.0780 (-0.4041); availability 0.067 -> 1.000<br>internal: coverage 0.9644 -> 0.6844 (+-0.2800); silent 0.2014 -> 0.0494 (-0.1520); availability 0.067 -> 1.000<br>interference: coverage 0.9452 -> 0.9594 (+0.0142); silent 0.0691 -> 0.0695 (+0.0004); availability 1.000 -> 1.000 |
| H5-common-mode | reported; expectation did not hold | noise_cm hybrid-P2C-respect / premium-single: 1.000 (1.000-1.000) no protection<br>noise_cm hybrid-P2C-fill / premium-single: 1.016 (1.015-1.016) no protection<br>noise_cm hybrid-2P1C / premium-dual: 3.007 (2.974-3.039) no protection<br>specular_cm hybrid-P2C-respect / premium-single: 1.000 (1.000-1.000) no protection<br>specular_cm hybrid-P2C-fill / premium-single: 1.072 (1.071-1.073) no protection<br>specular_cm hybrid-2P1C / premium-dual: 1.267 (1.263-1.271) no protection<br>scatter_cm hybrid-P2C-respect / premium-single: 0.999 (0.999-0.999) protection<br>scatter_cm hybrid-P2C-fill / premium-single: 1.150 (1.147-1.152) no protection<br>scatter_cm hybrid-2P1C / premium-dual: 1.557 (1.538-1.576) no protection<br>sun_cm hybrid-P2C-respect / premium-single: 1.000 (1.000-1.000) no protection<br>sun_cm hybrid-P2C-fill / premium-single: 801.081 (709.849-914.357) no protection<br>sun_cm hybrid-2P1C / premium-dual: 0.482 (0.399-0.599) protection |

Per seed:

| seed | H1-respect-vs-single | H2-healthy-rmse | H3-2P1C-vs-dual | H5-common-mode |
|---|---|---|---|---|
| 20263401 | PASS: noise_ind: silent ratio 0.442 (0.436-0.448); coverage 0.1387 vs 0.98 x 0.1393 = 0.1365 -> pass; specular_ind: silent ratio 0.083 (0.080-0.085); coverage 0.8970 vs 0.98 x 0.8973 = 0.8794 -> pass; scatter_ind: silent ratio 0.968 (0.966-0.969); coverage 0.9363 vs 0.98 x 0.9369 = 0.9182 -> pass | PASS: 0.9999 (0.9998-0.9999) vs <= 1.02 | FAIL: healthy: silent 0.0000 vs 0.0001; coverage 0.9742 vs 0.8901 -> pass; noise_ind: silent 0.1205 vs 0.0068; coverage 0.1386 vs 0.0596 -> fail; noise_ind_rel: silent 0.2176 vs 0.0133; coverage 0.4379 vs 0.2680 -> fail; noise_cm: silent 0.5405 vs 0.1765; coverage 0.1393 vs 0.0170 -> fail; specular_ind: silent 0.0036 vs 0.0002; coverage 0.8972 vs 0.7362 -> fail; specular_cm: silent 0.0868 vs 0.0688; coverage 0.8973 vs 0.7881 -> fail; scatter_ind: silent 0.0490 vs 0.0012; coverage 0.9351 vs 0.8223 -> fail; scatter_cm: silent 0.0578 vs 0.0360; coverage 0.9369 vs 0.8514 -> fail; sun_ind: silent 0.0000 vs 0.0001; coverage 0.4855 vs 0.4590 -> pass; sun_cm: silent 0.0000 vs 0.0001; coverage 0.4855 vs 0.4409 -> pass; contamination: silent 0.2584 vs 0.0186; coverage 0.9706 vs 0.0571 -> fail; internal: silent 0.2004 vs 0.0296; coverage 0.9646 vs 0.7452 -> fail; interference: silent 0.0690 vs 0.0013; coverage 0.9448 vs 0.7199 -> fail | expectation did not hold |
| 20263402 | PASS: noise_ind: silent ratio 0.435 (0.429-0.441); coverage 0.1357 vs 0.98 x 0.1363 = 0.1336 -> pass; specular_ind: silent ratio 0.092 (0.089-0.095); coverage 0.8953 vs 0.98 x 0.8957 = 0.8778 -> pass; scatter_ind: silent ratio 0.962 (0.960-0.963); coverage 0.9383 vs 0.98 x 0.9390 = 0.9203 -> pass | PASS: 0.9999 (0.9998-0.9999) vs <= 1.02 | FAIL: healthy: silent 0.0000 vs 0.0002; coverage 0.9747 vs 0.8900 -> pass; noise_ind: silent 0.1193 vs 0.0064; coverage 0.1356 vs 0.0574 -> fail; noise_ind_rel: silent 0.2172 vs 0.0133; coverage 0.4363 vs 0.2659 -> fail; noise_cm: silent 0.5471 vs 0.1765; coverage 0.1363 vs 0.0163 -> fail; specular_ind: silent 0.0044 vs 0.0002; coverage 0.8955 vs 0.7324 -> fail; specular_cm: silent 0.0887 vs 0.0695; coverage 0.8957 vs 0.7847 -> fail; scatter_ind: silent 0.0474 vs 0.0013; coverage 0.9374 vs 0.8254 -> fail; scatter_cm: silent 0.0561 vs 0.0362; coverage 0.9390 vs 0.8550 -> fail; sun_ind: silent 0.0000 vs 0.0001; coverage 0.4856 vs 0.4582 -> pass; sun_cm: silent 0.0000 vs 0.0001; coverage 0.4856 vs 0.4402 -> pass; contamination: silent 0.2449 vs 0.0112; coverage 0.9695 vs 0.0574 -> fail; internal: silent 0.1975 vs 0.0295; coverage 0.9646 vs 0.7496 -> fail; interference: silent 0.0683 vs 0.0013; coverage 0.9453 vs 0.7218 -> fail | expectation did not hold |
| 20263403 | PASS: noise_ind: silent ratio 0.423 (0.420-0.426); coverage 0.1345 vs 0.98 x 0.1351 = 0.1324 -> pass; specular_ind: silent ratio 0.085 (0.082-0.087); coverage 0.8945 vs 0.98 x 0.8949 = 0.8770 -> pass; scatter_ind: silent ratio 0.965 (0.963-0.967); coverage 0.9389 vs 0.98 x 0.9396 = 0.9208 -> pass | PASS: 0.9998 (0.9998-0.9999) vs <= 1.02 | FAIL: healthy: silent 0.0000 vs 0.0002; coverage 0.9745 vs 0.8921 -> pass; noise_ind: silent 0.1139 vs 0.0062; coverage 0.1344 vs 0.0565 -> fail; noise_ind_rel: silent 0.2177 vs 0.0140; coverage 0.4361 vs 0.2671 -> fail; noise_cm: silent 0.5537 vs 0.1938; coverage 0.1351 vs 0.0152 -> fail; specular_ind: silent 0.0039 vs 0.0002; coverage 0.8947 vs 0.7330 -> fail; specular_cm: silent 0.0896 vs 0.0709; coverage 0.8949 vs 0.7865 -> fail; scatter_ind: silent 0.0470 vs 0.0013; coverage 0.9375 vs 0.8267 -> fail; scatter_cm: silent 0.0570 vs 0.0376; coverage 0.9395 vs 0.8577 -> fail; sun_ind: silent 0.0000 vs 0.0001; coverage 0.4855 vs 0.4596 -> pass; sun_cm: silent 0.0000 vs 0.0001; coverage 0.4855 vs 0.4419 -> pass; contamination: silent 0.2463 vs 0.0034; coverage 0.9694 vs 0.0531 -> fail; internal: silent 0.2002 vs 0.0313; coverage 0.9640 vs 0.7532 -> fail; interference: silent 0.0690 vs 0.0014; coverage 0.9456 vs 0.7222 -> fail | expectation did not hold |

**How to read these results:**
- **H1 passes with a small margin on scattered light.**
  - The respect arm switches only 0.79% of its usable pixels there and detects the fault late: 840 of 900 trials, median
    12 frames (400 ms).
  - With k at 13.5, most of the halo is not isolated. The small gain (0.965×) comes on top of the premium's own isolated-pixel
    withholding.
- **H1 is large on specular and noise.**
  - Specular: 0.0883 → 0.0077. The specular return in P1 disagrees with B and C by metres, far past k.
  - Noise: 0.547 → 0.237. The respect arm switches 59% of usable pixels to B/C.
  - Coverage is unchanged, because switching replaces pixels rather than withholding them.
- **H3 fails because the dual's agreement check is stricter.** In the independent faults, the dual withholds P1's faulty pixels
  whenever the two premium cameras disagree by more than 50 mm. 2P1C replaces them only when triple collocation isolates P1
  past k = 6.7, per region.
  - 2P1C keeps far more pixels: coverage is at least the dual's in every condition, for example 0.97 vs 0.06 under
    contamination.
  - It lets more errors through: 18× the dual's silent rate under noise, 20× under specular, 37× under scattered light.
  - It beats the dual only where the dual's own averaging adds errors: healthy 0.213×, sun_ind 0.394×, sun_cm 0.482×. In all
    three, 2P1C's silent rate is at or below 0.0000.

## 3. Per-condition results

The primary arms (f0) are shown, with all f variants under interference.
- **Switched and filled shares:** shares of usable pixels.
- **Handled:** P1's fault-affected pixels whose output does not take P1's value (withheld, switched or filled).
- **Detection:** the first fault frame with at least 50% handled; 0 is the first fault frame.

### healthy

| arm | silent error rate (95% CI) | coverage | availability | RMSE usable (m) | edge | interior | handled share of affected px | detected trials | median frames to detect (ms at 30 Hz) | switched px share of usable | filled px share of usable |
|---|---|---|---|---|---|---|---|---|---|---|---|
| premium-single | 0.0000 (0.0000-0.0000) | 0.9745 | 1.000 | 0.0145 | 0.0146 | 0.0145 | - | 0/0 | - | - | - |
| premium-dual-f0 | 0.0002 (0.0001-0.0002) | 0.8907 | 1.000 | 0.0118 | 0.0129 | 0.0116 | - | 0/0 | - | - | - |
| hybrid-P2C-respect-f0 | 0.0000 (0.0000-0.0000) | 0.9745 | 1.000 | 0.0145 | 0.0146 | 0.0145 | - | 0/0 | - | 0.0002 | 0.0000 |
| hybrid-P2C-fill-f0 | 0.0006 (0.0006-0.0007) | 0.9778 | 1.000 | 0.0150 | 0.0166 | 0.0147 | - | 0/0 | - | 0.0002 | 0.0034 |
| hybrid-2P1C-f0 | 0.0000 (0.0000-0.0000) | 0.9744 | 1.000 | 0.0146 | 0.0147 | 0.0145 | - | 0/0 | - | 0.0002 | 0.0000 |

### noise_ind

| arm | silent error rate (95% CI) | coverage | availability | RMSE usable (m) | edge | interior | handled share of affected px | detected trials | median frames to detect (ms at 30 Hz) | switched px share of usable | filled px share of usable |
|---|---|---|---|---|---|---|---|---|---|---|---|
| premium-single | 0.5471 (0.5445-0.5497) | 0.1369 | 1.000 | 0.1244 | 0.0971 | 0.1293 | 0.863 | 900/900 | 0 (0 ms) | - | - |
| premium-dual-f0 | 0.0065 (0.0061-0.0069) | 0.0579 | 1.000 | 0.0191 | 0.0187 | 0.0192 | 0.942 | 900/900 | 0 (0 ms) | - | - |
| hybrid-P2C-respect-f0 | 0.2370 (0.2364-0.2378) | 0.1363 | 1.000 | 0.0922 | 0.0825 | 0.0940 | 0.944 | 900/900 | 0 (0 ms) | 0.5882 | 0.0000 |
| hybrid-P2C-fill-f0 | 0.0781 (0.0777-0.0785) | 0.6900 | 1.000 | 0.0466 | 0.0517 | 0.0458 | 0.944 | 900/900 | 0 (0 ms) | 0.1162 | 0.8025 |
| hybrid-2P1C-f0 | 0.1179 (0.1170-0.1191) | 0.1362 | 1.000 | 0.0656 | 0.0738 | 0.0638 | 0.968 | 900/900 | 0 (0 ms) | 0.7660 | 0.0000 |

### noise_ind_rel

| arm | silent error rate (95% CI) | coverage | availability | RMSE usable (m) | edge | interior | handled share of affected px | detected trials | median frames to detect (ms at 30 Hz) | switched px share of usable | filled px share of usable |
|---|---|---|---|---|---|---|---|---|---|---|---|
| premium-single | 0.3351 (0.3340-0.3361) | 0.4380 | 1.000 | 0.0540 | 0.0522 | 0.0542 | 0.562 | 900/900 | 0 (0 ms) | - | - |
| premium-dual-f0 | 0.0135 (0.0129-0.0141) | 0.2670 | 1.000 | 0.0201 | 0.0211 | 0.0199 | 0.733 | 900/900 | 0 (0 ms) | - | - |
| hybrid-P2C-respect-f0 | 0.3124 (0.3116-0.3133) | 0.4375 | 1.000 | 0.0525 | 0.0524 | 0.0525 | 0.598 | 900/900 | 0 (0 ms) | 0.0808 | 0.0000 |
| hybrid-P2C-fill-f0 | 0.1910 (0.1905-0.1915) | 0.7818 | 1.000 | 0.0426 | 0.0464 | 0.0420 | 0.598 | 900/900 | 0 (0 ms) | 0.0452 | 0.4403 |
| hybrid-2P1C-f0 | 0.2175 (0.2161-0.2190) | 0.4368 | 1.000 | 0.0455 | 0.0531 | 0.0442 | 0.725 | 900/900 | 0 (0 ms) | 0.3705 | 0.0000 |

### noise_cm

| arm | silent error rate (95% CI) | coverage | availability | RMSE usable (m) | edge | interior | handled share of affected px | detected trials | median frames to detect (ms at 30 Hz) | switched px share of usable | filled px share of usable |
|---|---|---|---|---|---|---|---|---|---|---|---|
| premium-single | 0.5471 (0.5445-0.5497) | 0.1369 | 1.000 | 0.1244 | 0.0971 | 0.1293 | 0.863 | 900/900 | 0 (0 ms) | - | - |
| premium-dual-f0 | 0.1819 (0.1793-0.1847) | 0.0162 | 1.000 | 0.0424 | 0.0308 | 0.0466 | 0.984 | 900/900 | 0 (0 ms) | - | - |
| hybrid-P2C-respect-f0 | 0.5471 (0.5445-0.5497) | 0.1369 | 1.000 | 0.1244 | 0.0971 | 0.1293 | 0.863 | 900/900 | 0 (0 ms) | 0.0000 | 0.0000 |
| hybrid-P2C-fill-f0 | 0.5556 (0.5531-0.5581) | 0.1810 | 1.000 | 0.1348 | 0.1177 | 0.1380 | 0.863 | 900/900 | 0 (0 ms) | 0.0000 | 0.2438 |
| hybrid-2P1C-f0 | 0.5471 (0.5445-0.5497) | 0.1369 | 1.000 | 0.1244 | 0.0971 | 0.1293 | 0.863 | 900/900 | 0 (0 ms) | 0.0000 | 0.0000 |

### specular_ind

| arm | silent error rate (95% CI) | coverage | availability | RMSE usable (m) | edge | interior | handled share of affected px | detected trials | median frames to detect (ms at 30 Hz) | switched px share of usable | filled px share of usable |
|---|---|---|---|---|---|---|---|---|---|---|---|
| premium-single | 0.0883 (0.0878-0.0889) | 0.8960 | 1.000 | 0.8324 | 0.1328 | 0.9076 | 0.484 | 900/900 | 0 (0 ms) | - | - |
| premium-dual-f0 | 0.0002 (0.0001-0.0003) | 0.7339 | 1.000 | 0.0123 | 0.0129 | 0.0122 | 0.999 | 900/900 | 0 (0 ms) | - | - |
| hybrid-P2C-respect-f0 | 0.0077 (0.0075-0.0078) | 0.8956 | 1.000 | 0.1102 | 0.0738 | 0.1160 | 0.981 | 900/900 | 0 (0 ms) | 0.1316 | 0.0000 |
| hybrid-P2C-fill-f0 | 0.0082 (0.0081-0.0084) | 0.9703 | 1.000 | 0.1061 | 0.0736 | 0.1109 | 0.981 | 900/900 | 0 (0 ms) | 0.1215 | 0.0770 |
| hybrid-2P1C-f0 | 0.0039 (0.0038-0.0040) | 0.8958 | 1.000 | 0.1100 | 0.0755 | 0.1155 | 0.982 | 900/900 | 0 (0 ms) | 0.1318 | 0.0000 |

### specular_cm

| arm | silent error rate (95% CI) | coverage | availability | RMSE usable (m) | edge | interior | handled share of affected px | detected trials | median frames to detect (ms at 30 Hz) | switched px share of usable | filled px share of usable |
|---|---|---|---|---|---|---|---|---|---|---|---|
| premium-single | 0.0883 (0.0878-0.0889) | 0.8960 | 1.000 | 0.8324 | 0.1328 | 0.9076 | 0.484 | 900/900 | 0 (0 ms) | - | - |
| premium-dual-f0 | 0.0697 (0.0693-0.0701) | 0.7865 | 1.000 | 0.7147 | 0.0828 | 0.7711 | 0.643 | 900/900 | 0 (0 ms) | - | - |
| hybrid-P2C-respect-f0 | 0.0883 (0.0878-0.0889) | 0.8960 | 1.000 | 0.8324 | 0.1328 | 0.9076 | 0.484 | 900/900 | 0 (0 ms) | 0.0002 | 0.0000 |
| hybrid-P2C-fill-f0 | 0.0947 (0.0941-0.0953) | 0.9088 | 1.000 | 0.8480 | 0.1399 | 0.9242 | 0.484 | 900/900 | 0 (0 ms) | 0.0002 | 0.0141 |
| hybrid-2P1C-f0 | 0.0883 (0.0878-0.0889) | 0.8960 | 1.000 | 0.8324 | 0.1328 | 0.9076 | 0.484 | 900/900 | 0 (0 ms) | 0.0002 | 0.0000 |

### scatter_ind

| arm | silent error rate (95% CI) | coverage | availability | RMSE usable (m) | edge | interior | handled share of affected px | detected trials | median frames to detect (ms at 30 Hz) | switched px share of usable | filled px share of usable |
|---|---|---|---|---|---|---|---|---|---|---|---|
| premium-single | 0.0570 (0.0564-0.0577) | 0.9385 | 1.000 | 0.1151 | 0.3026 | 0.0275 | 0.437 | 350/900 | 0 (0 ms) | - | - |
| premium-dual-f0 | 0.0013 (0.0012-0.0014) | 0.8248 | 1.000 | 0.0120 | 0.0134 | 0.0118 | 0.970 | 900/900 | 0 (0 ms) | - | - |
| hybrid-P2C-respect-f0 | 0.0550 (0.0544-0.0557) | 0.9378 | 1.000 | 0.1118 | 0.2941 | 0.0273 | 0.459 | 840/900 | 12 (400 ms) | 0.0079 | 0.0000 |
| hybrid-P2C-fill-f0 | 0.0567 (0.0560-0.0573) | 0.9528 | 1.000 | 0.1110 | 0.2859 | 0.0275 | 0.459 | 840/900 | 12 (400 ms) | 0.0078 | 0.0157 |
| hybrid-2P1C-f0 | 0.0478 (0.0472-0.0483) | 0.9366 | 1.000 | 0.1063 | 0.2809 | 0.0258 | 0.540 | 900/900 | 3 (100 ms) | 0.0308 | 0.0000 |

### scatter_cm

| arm | silent error rate (95% CI) | coverage | availability | RMSE usable (m) | edge | interior | handled share of affected px | detected trials | median frames to detect (ms at 30 Hz) | switched px share of usable | filled px share of usable |
|---|---|---|---|---|---|---|---|---|---|---|---|
| premium-single | 0.0570 (0.0564-0.0577) | 0.9385 | 1.000 | 0.1151 | 0.3026 | 0.0275 | 0.437 | 350/900 | 0 (0 ms) | - | - |
| premium-dual-f0 | 0.0366 (0.0363-0.0370) | 0.8547 | 1.000 | 0.0644 | 0.1821 | 0.0205 | 0.670 | 900/900 | 0 (0 ms) | - | - |
| hybrid-P2C-respect-f0 | 0.0570 (0.0563-0.0576) | 0.9385 | 1.000 | 0.1150 | 0.3024 | 0.0275 | 0.438 | 378/900 | 0 (0 ms) | 0.0011 | 0.0000 |
| hybrid-P2C-fill-f0 | 0.0655 (0.0649-0.0662) | 0.9511 | 1.000 | 0.1183 | 0.3056 | 0.0295 | 0.438 | 378/900 | 0 (0 ms) | 0.0010 | 0.0133 |
| hybrid-2P1C-f0 | 0.0570 (0.0563-0.0577) | 0.9385 | 1.000 | 0.1151 | 0.3026 | 0.0275 | 0.437 | 380/900 | 0 (0 ms) | 0.0007 | 0.0000 |

### sun_ind

| arm | silent error rate (95% CI) | coverage | availability | RMSE usable (m) | edge | interior | handled share of affected px | detected trials | median frames to detect (ms at 30 Hz) | switched px share of usable | filled px share of usable |
|---|---|---|---|---|---|---|---|---|---|---|---|
| premium-single | 0.0000 (0.0000-0.0000) | 0.4855 | 1.000 | 0.0147 | 0.0150 | 0.0146 | 1.000 | 900/900 | 0 (0 ms) | - | - |
| premium-dual-f0 | 0.0001 (0.0001-0.0001) | 0.4590 | 1.000 | 0.0115 | 0.0133 | 0.0113 | 1.000 | 900/900 | 0 (0 ms) | - | - |
| hybrid-P2C-respect-f0 | 0.0000 (0.0000-0.0000) | 0.4855 | 1.000 | 0.0147 | 0.0150 | 0.0146 | 1.000 | 900/900 | 0 (0 ms) | 0.0000 | 0.0000 |
| hybrid-P2C-fill-f0 | 0.0149 (0.0149-0.0149) | 0.8151 | 1.000 | 0.0190 | 0.0233 | 0.0182 | 1.000 | 900/900 | 0 (0 ms) | 0.0000 | 0.4043 |
| hybrid-2P1C-f0 | 0.0000 (0.0000-0.0000) | 0.4855 | 1.000 | 0.0147 | 0.0150 | 0.0146 | 1.000 | 900/900 | 0 (0 ms) | 0.0000 | 0.0000 |

### sun_cm

| arm | silent error rate (95% CI) | coverage | availability | RMSE usable (m) | edge | interior | handled share of affected px | detected trials | median frames to detect (ms at 30 Hz) | switched px share of usable | filled px share of usable |
|---|---|---|---|---|---|---|---|---|---|---|---|
| premium-single | 0.0000 (0.0000-0.0000) | 0.4855 | 1.000 | 0.0147 | 0.0150 | 0.0146 | 1.000 | 900/900 | 0 (0 ms) | - | - |
| premium-dual-f0 | 0.0001 (0.0001-0.0001) | 0.4410 | 1.000 | 0.0115 | 0.0134 | 0.0113 | 1.000 | 900/900 | 0 (0 ms) | - | - |
| hybrid-P2C-respect-f0 | 0.0000 (0.0000-0.0000) | 0.4855 | 1.000 | 0.0147 | 0.0150 | 0.0146 | 1.000 | 900/900 | 0 (0 ms) | 0.0000 | 0.0000 |
| hybrid-P2C-fill-f0 | 0.0307 (0.0306-0.0308) | 0.5267 | 1.000 | 0.0373 | 0.0465 | 0.0358 | 1.000 | 900/900 | 0 (0 ms) | 0.0000 | 0.0781 |
| hybrid-2P1C-f0 | 0.0000 (0.0000-0.0000) | 0.4855 | 1.000 | 0.0147 | 0.0150 | 0.0146 | 1.000 | 900/900 | 0 (0 ms) | 0.0000 | 0.0000 |

### contamination

| arm | silent error rate (95% CI) | coverage | availability | RMSE usable (m) | edge | interior | handled share of affected px | detected trials | median frames to detect (ms at 30 Hz) | switched px share of usable | filled px share of usable |
|---|---|---|---|---|---|---|---|---|---|---|---|
| premium-single | 0.9337 (0.9330-0.9345) | 0.9907 | 0.067 | 0.6087 | 0.6494 | 0.5971 | 0.937 | 900/900 | 2 (67 ms) | - | - |
| premium-dual-f0 | 0.0113 (0.0082-0.0148) | 0.0559 | 0.067 | 0.0182 | 0.0188 | 0.0177 | 1.000 | 900/900 | 0 (0 ms) | - | - |
| hybrid-P2C-respect-f0 | 0.4821 (0.4789-0.4854) | 0.9757 | 0.067 | 0.4288 | 0.5305 | 0.3980 | 0.973 | 900/900 | 0 (0 ms) | 0.5344 | 0.0000 |
| hybrid-P2C-fill-f0 | 0.0780 (0.0777-0.0783) | 0.6847 | 1.000 | 0.1341 | 0.2078 | 0.1191 | 0.973 | 900/900 | 0 (0 ms) | 0.0508 | 0.9050 |
| hybrid-2P1C-f0 | 0.2498 (0.2456-0.2544) | 0.9698 | 0.067 | 0.3235 | 0.4408 | 0.2868 | 0.988 | 900/900 | 0 (0 ms) | 0.7525 | 0.0000 |

### internal

| arm | silent error rate (95% CI) | coverage | availability | RMSE usable (m) | edge | interior | handled share of affected px | detected trials | median frames to detect (ms at 30 Hz) | switched px share of usable | filled px share of usable |
|---|---|---|---|---|---|---|---|---|---|---|---|
| premium-single | 0.2014 (0.1991-0.2035) | 0.9644 | 0.067 | 0.2039 | 0.4393 | 0.0568 | 0.975 | 900/900 | 2 (67 ms) | - | - |
| premium-dual-f0 | 0.0301 (0.0292-0.0310) | 0.7493 | 0.067 | 0.0483 | 0.1161 | 0.0184 | 0.993 | 900/900 | 0 (0 ms) | - | - |
| hybrid-P2C-respect-f0 | 0.2014 (0.1991-0.2035) | 0.9644 | 0.067 | 0.2039 | 0.4393 | 0.0568 | 0.975 | 900/900 | 2 (67 ms) | 0.0009 | 0.0000 |
| hybrid-P2C-fill-f0 | 0.0494 (0.0491-0.0496) | 0.6844 | 1.000 | 0.0662 | 0.1699 | 0.0267 | 0.975 | 900/900 | 2 (67 ms) | 0.0001 | 0.9061 |
| hybrid-2P1C-f0 | 0.1993 (0.1972-0.2014) | 0.9644 | 0.067 | 0.2034 | 0.4383 | 0.0566 | 0.976 | 900/900 | 2 (67 ms) | 0.0039 | 0.0000 |

### interference

| arm | silent error rate (95% CI) | coverage | availability | RMSE usable (m) | edge | interior | handled share of affected px | detected trials | median frames to detect (ms at 30 Hz) | switched px share of usable | filled px share of usable |
|---|---|---|---|---|---|---|---|---|---|---|---|
| premium-single | 0.0000 (0.0000-0.0000) | 0.9745 | 1.000 | 0.0145 | 0.0146 | 0.0145 | - | 0/0 | - | - | - |
| premium-dual-f0 | 0.0013 (0.0013-0.0014) | 0.7213 | 1.000 | 0.0129 | 0.0135 | 0.0129 | 0.964 | 900/900 | 0 (0 ms) | - | - |
| premium-dual-f50 | 0.0005 (0.0005-0.0006) | 0.7057 | 1.000 | 0.0120 | 0.0129 | 0.0119 | 0.984 | 900/900 | 0 (0 ms) | - | - |
| premium-dual-f100 | 0.0001 (0.0001-0.0002) | 0.6905 | 1.000 | 0.0116 | 0.0125 | 0.0114 | 1.000 | 900/900 | 0 (0 ms) | - | - |
| hybrid-P2C-respect-f0 | 0.0691 (0.0687-0.0695) | 0.9452 | 1.000 | 0.0602 | 0.0507 | 0.0616 | 0.188 | 5/900 | 16 (533 ms) | 0.0003 | 0.0000 |
| hybrid-P2C-respect-f50 | 0.0361 (0.0358-0.0364) | 0.9034 | 1.000 | 0.0446 | 0.0379 | 0.0456 | 0.594 | 900/900 | 0 (0 ms) | 0.0002 | 0.0000 |
| hybrid-P2C-respect-f100 | 0.0000 (0.0000-0.0000) | 0.8617 | 1.000 | 0.0145 | 0.0146 | 0.0145 | 1.000 | 900/900 | 0 (0 ms) | 0.0002 | 0.0000 |
| hybrid-P2C-fill-f0 | 0.0695 (0.0691-0.0699) | 0.9594 | 1.000 | 0.0600 | 0.0509 | 0.0614 | 0.188 | 5/900 | 16 (533 ms) | 0.0003 | 0.0148 |
| hybrid-P2C-fill-f50 | 0.0368 (0.0365-0.0371) | 0.9419 | 1.000 | 0.0441 | 0.0386 | 0.0450 | 0.594 | 900/900 | 0 (0 ms) | 0.0002 | 0.0408 |
| hybrid-P2C-fill-f100 | 0.0031 (0.0030-0.0031) | 0.9244 | 1.000 | 0.0159 | 0.0186 | 0.0154 | 1.000 | 900/900 | 0 (0 ms) | 0.0002 | 0.0679 |
| hybrid-2P1C-f0 | 0.0687 (0.0683-0.0692) | 0.9452 | 1.000 | 0.0600 | 0.0507 | 0.0614 | 0.193 | 41/900 | 15 (500 ms) | 0.0022 | 0.0000 |
| hybrid-2P1C-f50 | 0.0359 (0.0356-0.0362) | 0.9034 | 1.000 | 0.0445 | 0.0379 | 0.0455 | 0.597 | 900/900 | 0 (0 ms) | 0.0019 | 0.0000 |
| hybrid-2P1C-f100 | 0.0000 (0.0000-0.0001) | 0.8617 | 1.000 | 0.0145 | 0.0147 | 0.0145 | 1.000 | 900/900 | 0 (0 ms) | 0.0013 | 0.0000 |

### Silent error rate ratios (paired bootstrap 95% CI)

| condition | respect / single | fill / single | 2P1C / dual | 2P1C / single | respect RMSE / single |
|---|---|---|---|---|---|
| healthy | 1.000 (1.000-1.000) | 19.499 (17.471-21.931) | 0.213 (0.168-0.283) | 1.020 (1.013-1.027) | 1.000 (1.000-1.000) |
| noise_ind | 0.433 (0.431-0.436) | 0.143 (0.141-0.144) | 18.257 (17.248-19.338) | 0.216 (0.213-0.218) | 0.741 (0.739-0.742) |
| noise_ind_rel | 0.932 (0.932-0.933) | 0.570 (0.569-0.571) | 16.109 (15.497-16.808) | 0.649 (0.646-0.653) | 0.974 (0.973-0.974) |
| noise_cm | 1.000 (1.000-1.000) | 1.016 (1.015-1.016) | 3.007 (2.974-3.039) | 1.000 (1.000-1.000) | 1.000 (1.000-1.000) |
| specular_ind | 0.087 (0.085-0.088) | 0.093 (0.092-0.095) | 20.242 (15.544-27.758) | 0.044 (0.043-0.046) | 0.132 (0.131-0.134) |
| specular_cm | 1.000 (1.000-1.000) | 1.072 (1.071-1.073) | 1.267 (1.263-1.271) | 1.000 (1.000-1.000) | 1.000 (1.000-1.000) |
| scatter_ind | 0.965 (0.964-0.966) | 0.994 (0.993-0.996) | 36.926 (34.378-39.799) | 0.838 (0.835-0.841) | 0.971 (0.970-0.972) |
| scatter_cm | 0.999 (0.999-0.999) | 1.150 (1.147-1.152) | 1.557 (1.538-1.576) | 1.000 (1.000-1.000) | 0.999 (0.999-0.999) |
| sun_ind | 1.000 (1.000-1.000) | 389.116 (344.951-444.032) | 0.394 (0.325-0.494) | 1.000 (1.000-1.000) | 1.000 (1.000-1.000) |
| sun_cm | 1.000 (1.000-1.000) | 801.081 (709.849-914.357) | 0.482 (0.399-0.599) | 1.000 (1.000-1.000) | 1.000 (1.000-1.000) |
| contamination | 0.516 (0.513-0.520) | 0.083 (0.083-0.084) | 22.160 (16.991-30.243) | 0.268 (0.263-0.273) | 0.704 (0.701-0.708) |
| internal | 1.000 (1.000-1.000) | 0.245 (0.243-0.247) | 6.613 (6.420-6.828) | 0.990 (0.988-0.992) | 1.000 (1.000-1.000) |
| interference | 2094.262 (1869.578-2370.486) | 2105.921 (1880.111-2383.412) | 51.045 (48.387-53.845) | 2083.952 (1860.079-2359.291) | 4.136 (4.043-4.231) |

### Silent error rate and coverage per seed

| condition | arm | 20263401 | 20263402 | 20263403 |
|---|---|---|---|---|
| healthy | premium-single | 0.0000 / 0.9742 | 0.0000 / 0.9747 | 0.0000 / 0.9745 |
| healthy | premium-dual-f0 | 0.0001 / 0.8901 | 0.0002 / 0.8900 | 0.0002 / 0.8921 |
| healthy | hybrid-P2C-respect-f0 | 0.0000 / 0.9742 | 0.0000 / 0.9747 | 0.0000 / 0.9745 |
| healthy | hybrid-P2C-fill-f0 | 0.0006 / 0.9775 | 0.0006 / 0.9780 | 0.0006 / 0.9778 |
| healthy | hybrid-2P1C-f0 | 0.0000 / 0.9742 | 0.0000 / 0.9747 | 0.0000 / 0.9745 |
| noise_ind | premium-single | 0.5405 / 0.1393 | 0.5471 / 0.1363 | 0.5537 / 0.1351 |
| noise_ind | premium-dual-f0 | 0.0068 / 0.0596 | 0.0064 / 0.0574 | 0.0062 / 0.0565 |
| noise_ind | hybrid-P2C-respect-f0 | 0.2389 / 0.1387 | 0.2378 / 0.1357 | 0.2342 / 0.1345 |
| noise_ind | hybrid-P2C-fill-f0 | 0.0793 / 0.6891 | 0.0781 / 0.6896 | 0.0769 / 0.6913 |
| noise_ind | hybrid-2P1C-f0 | 0.1205 / 0.1386 | 0.1193 / 0.1356 | 0.1139 / 0.1344 |
| noise_ind_rel | premium-single | 0.3335 / 0.4391 | 0.3352 / 0.4376 | 0.3364 / 0.4373 |
| noise_ind_rel | premium-dual-f0 | 0.0133 / 0.2680 | 0.0133 / 0.2659 | 0.0140 / 0.2671 |
| noise_ind_rel | hybrid-P2C-respect-f0 | 0.3114 / 0.4386 | 0.3129 / 0.4371 | 0.3129 / 0.4369 |
| noise_ind_rel | hybrid-P2C-fill-f0 | 0.1911 / 0.7809 | 0.1912 / 0.7816 | 0.1908 / 0.7828 |
| noise_ind_rel | hybrid-2P1C-f0 | 0.2176 / 0.4379 | 0.2172 / 0.4363 | 0.2177 / 0.4361 |
| noise_cm | premium-single | 0.5405 / 0.1393 | 0.5471 / 0.1363 | 0.5537 / 0.1351 |
| noise_cm | premium-dual-f0 | 0.1765 / 0.0170 | 0.1765 / 0.0163 | 0.1938 / 0.0152 |
| noise_cm | hybrid-P2C-respect-f0 | 0.5405 / 0.1393 | 0.5471 / 0.1363 | 0.5537 / 0.1351 |
| noise_cm | hybrid-P2C-fill-f0 | 0.5492 / 0.1838 | 0.5564 / 0.1800 | 0.5614 / 0.1794 |
| noise_cm | hybrid-2P1C-f0 | 0.5405 / 0.1393 | 0.5471 / 0.1363 | 0.5537 / 0.1351 |
| specular_ind | premium-single | 0.0868 / 0.8973 | 0.0887 / 0.8957 | 0.0896 / 0.8949 |
| specular_ind | premium-dual-f0 | 0.0002 / 0.7362 | 0.0002 / 0.7324 | 0.0002 / 0.7330 |
| specular_ind | hybrid-P2C-respect-f0 | 0.0072 / 0.8970 | 0.0082 / 0.8953 | 0.0076 / 0.8945 |
| specular_ind | hybrid-P2C-fill-f0 | 0.0078 / 0.9702 | 0.0087 / 0.9704 | 0.0082 / 0.9703 |
| specular_ind | hybrid-2P1C-f0 | 0.0036 / 0.8972 | 0.0044 / 0.8955 | 0.0039 / 0.8947 |
| specular_cm | premium-single | 0.0868 / 0.8973 | 0.0887 / 0.8957 | 0.0896 / 0.8949 |
| specular_cm | premium-dual-f0 | 0.0688 / 0.7881 | 0.0695 / 0.7847 | 0.0709 / 0.7865 |
| specular_cm | hybrid-P2C-respect-f0 | 0.0868 / 0.8973 | 0.0887 / 0.8957 | 0.0896 / 0.8949 |
| specular_cm | hybrid-P2C-fill-f0 | 0.0930 / 0.9099 | 0.0950 / 0.9087 | 0.0961 / 0.9079 |
| specular_cm | hybrid-2P1C-f0 | 0.0868 / 0.8973 | 0.0887 / 0.8957 | 0.0896 / 0.8949 |
| scatter_ind | premium-single | 0.0578 / 0.9369 | 0.0562 / 0.9390 | 0.0571 / 0.9396 |
| scatter_ind | premium-dual-f0 | 0.0012 / 0.8223 | 0.0013 / 0.8254 | 0.0013 / 0.8267 |
| scatter_ind | hybrid-P2C-respect-f0 | 0.0560 / 0.9363 | 0.0540 / 0.9383 | 0.0550 / 0.9389 |
| scatter_ind | hybrid-P2C-fill-f0 | 0.0577 / 0.9518 | 0.0557 / 0.9530 | 0.0567 / 0.9535 |
| scatter_ind | hybrid-2P1C-f0 | 0.0490 / 0.9351 | 0.0474 / 0.9374 | 0.0470 / 0.9375 |
| scatter_cm | premium-single | 0.0578 / 0.9369 | 0.0562 / 0.9390 | 0.0571 / 0.9396 |
| scatter_cm | premium-dual-f0 | 0.0360 / 0.8514 | 0.0362 / 0.8550 | 0.0376 / 0.8577 |
| scatter_cm | hybrid-P2C-respect-f0 | 0.0578 / 0.9369 | 0.0561 / 0.9390 | 0.0570 / 0.9395 |
| scatter_cm | hybrid-P2C-fill-f0 | 0.0662 / 0.9494 | 0.0646 / 0.9515 | 0.0659 / 0.9524 |
| scatter_cm | hybrid-2P1C-f0 | 0.0578 / 0.9369 | 0.0561 / 0.9390 | 0.0570 / 0.9395 |
| sun_ind | premium-single | 0.0000 / 0.4855 | 0.0000 / 0.4856 | 0.0000 / 0.4855 |
| sun_ind | premium-dual-f0 | 0.0001 / 0.4590 | 0.0001 / 0.4582 | 0.0001 / 0.4596 |
| sun_ind | hybrid-P2C-respect-f0 | 0.0000 / 0.4855 | 0.0000 / 0.4856 | 0.0000 / 0.4855 |
| sun_ind | hybrid-P2C-fill-f0 | 0.0149 / 0.8145 | 0.0149 / 0.8148 | 0.0149 / 0.8160 |
| sun_ind | hybrid-2P1C-f0 | 0.0000 / 0.4855 | 0.0000 / 0.4856 | 0.0000 / 0.4855 |
| sun_cm | premium-single | 0.0000 / 0.4855 | 0.0000 / 0.4856 | 0.0000 / 0.4855 |
| sun_cm | premium-dual-f0 | 0.0001 / 0.4409 | 0.0001 / 0.4402 | 0.0001 / 0.4419 |
| sun_cm | hybrid-P2C-respect-f0 | 0.0000 / 0.4855 | 0.0000 / 0.4856 | 0.0000 / 0.4855 |
| sun_cm | hybrid-P2C-fill-f0 | 0.0306 / 0.5275 | 0.0303 / 0.5264 | 0.0311 / 0.5262 |
| sun_cm | hybrid-2P1C-f0 | 0.0000 / 0.4855 | 0.0000 / 0.4856 | 0.0000 / 0.4855 |
| contamination | premium-single | 0.9333 / 0.9903 | 0.9318 / 0.9907 | 0.9361 / 0.9909 |
| contamination | premium-dual-f0 | 0.0186 / 0.0571 | 0.0112 / 0.0574 | 0.0034 / 0.0531 |
| contamination | hybrid-P2C-respect-f0 | 0.4901 / 0.9760 | 0.4774 / 0.9753 | 0.4788 / 0.9759 |
| contamination | hybrid-P2C-fill-f0 | 0.0788 / 0.6834 | 0.0776 / 0.6841 | 0.0775 / 0.6867 |
| contamination | hybrid-2P1C-f0 | 0.2584 / 0.9706 | 0.2449 / 0.9695 | 0.2463 / 0.9694 |
| internal | premium-single | 0.2024 / 0.9646 | 0.1998 / 0.9646 | 0.2019 / 0.9640 |
| internal | premium-dual-f0 | 0.0296 / 0.7452 | 0.0295 / 0.7496 | 0.0313 / 0.7532 |
| internal | hybrid-P2C-respect-f0 | 0.2024 / 0.9646 | 0.1998 / 0.9646 | 0.2019 / 0.9640 |
| internal | hybrid-P2C-fill-f0 | 0.0494 / 0.6831 | 0.0493 / 0.6839 | 0.0494 / 0.6864 |
| internal | hybrid-2P1C-f0 | 0.2004 / 0.9646 | 0.1975 / 0.9646 | 0.2002 / 0.9640 |
| interference | premium-single | 0.0000 / 0.9742 | 0.0000 / 0.9747 | 0.0000 / 0.9745 |
| interference | premium-dual-f0 | 0.0013 / 0.7199 | 0.0013 / 0.7218 | 0.0014 / 0.7222 |
| interference | hybrid-P2C-respect-f0 | 0.0693 / 0.9448 | 0.0686 / 0.9453 | 0.0693 / 0.9456 |
| interference | hybrid-P2C-fill-f0 | 0.0697 / 0.9589 | 0.0690 / 0.9595 | 0.0697 / 0.9598 |
| interference | hybrid-2P1C-f0 | 0.0690 / 0.9448 | 0.0683 / 0.9453 | 0.0690 / 0.9456 |

### False handling on unaffected pixels

| arm | healthy | noise_ind | noise_ind_rel | noise_cm | specular_ind | specular_cm | scatter_ind | scatter_cm | sun_ind | sun_cm | contamination | internal | interference |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| premium-single | 0.0255 | nan | nan | nan | 0.0352 | 0.0352 | 0.0227 | 0.0227 | 0.0289 | 0.0289 | 0.7560 | 0.8913 | 0.0255 |
| premium-dual-f0 | 0.1093 | nan | nan | nan | 0.1335 | 0.1357 | 0.0930 | 0.0911 | 0.0821 | 0.1180 | 0.8121 | 0.9016 | 0.2190 |
| hybrid-P2C-respect-f0 | 0.0257 | nan | nan | nan | 0.0848 | 0.0354 | 0.0294 | 0.0238 | 0.0289 | 0.0289 | 0.8002 | 0.8915 | 0.0434 |
| hybrid-P2C-fill-f0 | 0.0257 | nan | nan | nan | 0.0848 | 0.0354 | 0.0294 | 0.0238 | 0.0289 | 0.0289 | 0.8002 | 0.8915 | 0.0434 |
| hybrid-2P1C-f0 | 0.0258 | nan | nan | nan | 0.0846 | 0.0355 | 0.0459 | 0.0233 | 0.0290 | 0.0289 | 0.7993 | 0.8916 | 0.0450 |

In the false-handling table, nan means there are no unaffected pixels, because the noise faults affect every pixel. Stopped frames count every pixel as withheld.

## 4. H4: what filling costs and gains

The fill arm's coverage gain over respect, and its silent-error cost, taken from the H4 row above:

| condition | coverage gain | silent error rate | availability |
|---|---|---|---|
| healthy | +0.0033 | +0.0006 (0.0000 → 0.0006) | — |
| sun_ind | +0.330 (0.486 → 0.815) | 0.0000 → 0.0149 | — |
| sun_cm | +0.041 | 0.0000 → 0.0307 | — |
| noise_ind | +0.554 (0.136 → 0.690) | 0.237 → 0.078 | — |
| noise_ind_rel | +0.344 | 0.312 → 0.191 | — |
| specular_ind | +0.075 | +0.0006 | — |
| scatter_ind | +0.015 | +0.0017 | — |
| noise_cm | +0.044 | +0.0085 | — |
| specular_cm | +0.013 | +0.0064 | — |
| scatter_cm | +0.013 | +0.0086 | — |
| contamination | coverage 0.68 while operating | 0.078 while operating | 0.067 → 1.000 |
| internal | coverage 0.68 while operating | 0.049 while operating | 0.067 → 1.000 |
| interference | +0.014 | +0.0004 | — |

- **Where the premium flags pixels for good reason** (sunlight above 10 klx), filling puts cheap-camera errors back. The fill
  arm is 389× (sun_ind) and 801× (sun_cm) premium-single's near-zero silent rate.
- **Under noise, filling lowers the silent rate.** Filled B/C pixels are more accurate than P1-valid pixels that the switch
  did not reach.
- **Filling is slightly worse in every common-mode fault.**
- **Under contamination and internal faults, filling keeps the system running.** The respect arm's silent rate is over only its
  2 operating frames (0.48 contamination, 0.20 internal).

## 5. H5: common-mode faults

The pre-registered expectation was that the cheap cameras add no protection against faults all ToF cameras share, read as: the
upper 95% bound of the silent-rate ratio is not below 1. **By that reading the expectation did not hold, in 2 of 12
comparisons, but both effects are negligible and neither comes from the cheap cameras catching the fault:**

- **scatter_cm, respect / single: 0.999 (0.999–0.999).** The silent rate is 0.0570 vs 0.0570. The respect arm switched 0.11% of
  usable pixels.
- **sun_cm, 2P1C / dual: 0.482 (0.399–0.599).** 2P1C switched no pixels (0.0000). Its rate (0.0000) is below the dual's
  (0.0001) because 2P1C outputs P1's value where the dual outputs the mean with P2. That difference exists without the cheap
  camera.

**Everywhere else:**
- The respect arm and 2P1C equal premium-single to four decimals in noise_cm, specular_cm, sun_cm and scatter_cm (switched
  shares 0.0000–0.0011).
- Fill is worse than premium-single in all four: 1.016×, 1.072×, 1.150×, and 801× under sun_cm.
- 2P1C is worse than the dual in noise_cm (3.0×), specular_cm (1.27×) and scatter_cm (1.56×).

## 6. Time to detect and check cost

Median frames after onset for the primary arms, with ms at 30 Hz and the trials that reached detection:
- **Where the switch fires** (noise_ind, specular_ind, contamination), every arm detects in 0 frames.
- **Scattered light, independent:** the respect arm takes 12 frames (400 ms, 840 of 900 trials), 2P1C 3 frames (100 ms, 900 of
  900), and premium-single 0 frames in 350 of 900 trials (its isolated-pixel rule).
- **Internal fault:** 2 frames (67 ms) for every arm, the modelled response time. Within those 2 frames the frozen image barely
  differs from the scene, and the switch did not fire.
- **Interference at f0:** P2C detects in only 5 of 900 trials and 2P1C in 41 of 900 (median 16 and 15 frames). The stripes are
  new in each frame, and triple collocation is an average over frames.

Check cost per frame, as hand counts:

| check | FLOPs per frame |
|---|---|
| hybrid-P2C-respect | 410,112 |
| hybrid-P2C-fill | 422,400 |
| hybrid-2P1C | 410,112 |
| premium-dual agreement check | 162,816 |
| premium's own diagnostics | not documented |

## 7. Every loss and tie

**hybrid-P2C-respect vs premium-single** (silent error rate):
- **Better:**
  - noise_ind 0.433
  - noise_ind_rel 0.932
  - specular_ind 0.087
  - scatter_ind 0.965
  - contamination 0.516, over the 2 frames before both stop
- **Ties** (ratio 1.000, identical to four decimals): healthy, noise_cm, specular_cm, sun_ind, sun_cm, internal. scatter_cm is
  0.999.
- **Worse:** interference, 0.0691 vs 0.0000. premium-single has no second emitter, while the hybrid's P1 is interfered with
  by B and C. At f0 the switch handles 19% of the stripe pixels. At f50 the rate is 0.0361; at f100 it is 0.0000.
- **Coverage:** equal within 0.001 in every condition except contamination (0.976 vs 0.991) and interference (0.945 vs 0.975).
- **RMSE:** 1.000× healthy; 4.14× under interference.

**hybrid-2P1C vs premium-dual:**
- **Worse on silent errors in 10 of 13 conditions.** It is better only in healthy, sun_ind and sun_cm (section 2).
- **Coverage higher in every condition.**

**hybrid-2P1C vs premium-single:**
- **Better:**
  - noise_ind 0.216
  - noise_ind_rel 0.649
  - specular_ind 0.044
  - scatter_ind 0.838
  - contamination 0.268
  - internal 0.990
- **Ties:** noise_cm, specular_cm, scatter_cm, sun_ind, sun_cm.
- **Worse:** healthy 1.020, and interference (0.0687 vs 0.0000).

**hybrid-P2C-fill vs premium-single:**
- **Better:**
  - noise_ind 0.143
  - specular_ind 0.093
  - scatter_ind 0.994
  - contamination 0.083
  - internal 0.245
- **Worse:**
  - healthy 19.5× (0.0006 vs 0.0000)
  - sun_ind 389×
  - sun_cm 801×
  - noise_cm 1.016
  - specular_cm 1.072
  - scatter_cm 1.150
  - interference

## 8. Limitations

- **Everything in REPORT_PREMIUM.md §9 applies.** In particular:
  - it is a simulation;
  - the premium values come from the earlier prompt and are not checked against the document;
  - at 64 × 48 the premium's isolated-pixel rule withholds about half of the specular and scattered-light pixels;
  - the diagnostic coverage is undocumented;
  - the cheap model has no systematic error;
  - edge flying pixels are not modelled;
  - each fault has a single magnitude;
  - in independent faults the faulted camera is always P1, the hybrids' reference.
- **The calibrated switch factors (13.5, 6.7) come from the modelled premium systematic error.** A different systematic-error
  model would give different k and a different switch sensitivity.
- **Interference is an assumption.** The hybrids add emitters, so under the interference model the premium camera is
  interfered with where premium-single is not.
- **The trial seeds are reused by instruction.** That is what makes the premium arms reproducible per trial. The criteria
  are not independent of REPORT_PREMIUM.md's data.

## 9. Conclusion

**One premium camera plus two cheap cameras and the frozen arbiter lets through fewer silent errors than the premium camera
alone,** in every independent silent-fault condition (H1), with the same coverage and the same healthy accuracy (H2):
- the specular patch: a 91% cut;
- extra noise: 57%;
- scattered light: only 3.5%, because the calibrated switch factor is high and the halo is not isolated.

**It costs** about 2.5× the dual premium's check computation (410,112 vs 162,816 FLOPs per frame) and adds emitters: under the modelled interference it is worse than
the single camera unless the safety map catches the stripes.

**It does not replace a second premium camera.** Two premium cameras plus one cheap camera with triple collocation keep far more
pixels than the dual premium system. But they let more silent errors through in 10 of 13 conditions (H3 fails), because the
dual's pixel-wise 50 mm agreement check withholds disagreements that per-region isolation lets through.

**Filling premium-invalid pixels from the cheap cameras** (H4) keeps the system available through contamination and internal
faults and adds coverage under noise and sunlight. But it puts cheap-camera errors back where the premium flagged pixels
correctly: 1.5–3% silent under sunlight, against 0.

**Against faults all ToF cameras share** (H5), the cheap cameras add no protection in any meaningful amount.

Stopped here, as instructed.
