# Mixed sensor types: ToF + stereo, and vote-then-arbiter

Pre-registered in `criteria/mixed.yaml`:
- first committed at `f9e2979`;
- amendment 1 at `2789b65`, before the calibration and the run. It added the 0.15 px stereo sensitivity sets and disclosed the
  smoke test (timing and the regression check only).

Code `9d15f1d`, plus `01962cb` for the sensitivity sets. The runs record `5e19d57` for all 45 files; it differs from `01962cb` only
in the criteria, the calibration and its log. The calibration records `2789b65` (`results/mixed_calibration.json`).

After the run, one commit changed only the plot layout (`deeeebf`: shared axes and staggered labels). No metric changed. The tables
come from `results/mixed.md` / `.json`, and the plot from `python3 -m usecases.mixed --combine`. Results are final.

The setup is REPORT_VALIDITY.md's: scene, 30 Hz clock (faults in frames 15–44, metrics over those frames), cheap ToF model,
the same draws and trial seeds (20263501–3, reused by instruction), 900 trials per condition. Cheap cameras only; raw depth, no
CNN. Stereo cameras draw from their own generator.

**Regression check: PASS.** cheap-A, S1-arbiter and S1-vote equal REPORT_VALIDITY.md's cheap-A, cheap-arbiter and cheap-vote-t100
per trial in all 45 files. In the two stereo-only conditions they are compared against the healthy files. The calibrated k_S1
equals the premium study's k_arb (0.8602).

**Short answer:**
- **One stereo camera does not halve silent errors under faults common to all ToF cameras** (M1 fails: 0.81×). Two stereo
  cameras outvote the single ToF camera and do much better: 0.59×, not a criterion.
- **Stereo-specific faults** make the two-ToF + one-stereo set 1.20× worse than three ToF cameras (M2 fails).
- **On a specular floor, stereo is wrong wherever it is valid** (97% of its valid patch pixels), and agrees with ToF A on the
  wrong depth within 100 mm on 75% of them. So mixing does not catch it, and when only one ToF camera sees the reflection,
  adding stereo makes things worse.
- **Vote-then-arbiter does not beat either method** by the pre-registered margins (M4, M5 fail for every set). It sits between
  them: full coverage like the arbiter, silent errors 1.7–2.2× the vote's and 0.80–0.92× the arbiter's.
- **At 0.15 px stereo noise every mixed-set advantage shrinks or reverses** (M1–M3 at that setting all fail).

## 1. Model and sets

| item | value (every one an assumption) |
|---|---|
| stereo noise (primary) | σ_z = C·z² with C = 0.00255 m⁻¹: 10.2 mm at 2 m, cheap camera A's median at 1.9–2.1 m in this scene. Equals 0.058 px disparity noise at f = 457 px (640 px wide, 70° field of view) and b = 5 cm |
| stereo noise (sensitivity; your instruction) | 0.15 px, same f and b: C = 0.00656 m⁻¹, 26.3 mm at 2 m. The reason given: 0.058 px is optimistic for real-time stereo |
| stereo validity | invalid at its own depth edges; textureless surfaces (boxes 0 and 2 always, 8.1% of its view; the floor sheet in textureless_st, 22.2% in all) invalid with p = 0.5, otherwise 10× noise; low light: 4× noise and 20% invalid |
| stereo immunity | sunlight, ToF scattered light, multi-ToF interference, and noise_cm (the ToF common-cause noise) |
| stereo on the wet floor | sees the reflection's apparent depth (the same virtual range as the ToF specular return), in both specular conditions |
| stereo noise across the scene | 10th / 50th / 90th percentile 7.3 / 19.9 / 45.6 mm, against cheap A's 5.9 / 14.5 / 33.6 mm |

**Camera sets** (ToF A is always the reference):

| set | cameras |
|---|---|
| S1 | ToF A, B, C |
| S2 | ToF A, B + stereo at C (5 cm right) |
| S3 | ToF A + stereo at B (5 cm left) and C |
| S2-hi, S3-hi | S2 and S3 with 0.15 px stereo |

**Methods:**
- **vote:** the median of the valid cameras, used only if at least two agree within 100 mm.
- **arbiter:** the frozen arbiter, with k per set.
- **vta (vote-then-arbiter):** the vote where it decides; elsewhere, the valid camera with the lowest regional TC variance.

**Calibrated k** (the frozen procedure): S1 0.8602, S2 0.6608, S3 3.710, S2-hi 0.8279, S3-hi 0.9049.

**Conditions:**
- the 13 of REPORT_VALIDITY.md;
- ToF-common faults hitting every ToF camera: sun_cm, scatter_cm, interference, specular_cm;
- single-camera faults on ToF A;
- two stereo-specific faults hitting every stereo camera: textureless_st, lowlight_st.

## 2. The coverage / silent-error plot

![Coverage against silent error rate per camera set and fault group](results/mixed_tradeoff.png)

Columns are camera sets; rows are the fault groups (all faults, single-camera, ToF-common, stereo-specific). In every panel the
vote (blue) has the lowest silent error rate and less than full coverage. The arbiter (green) and vote-then-arbiter (orange) keep
every pixel, at higher silent error; ToF A alone is the grey triangle. The values are in the "points" table in section 4.

## 3. Criteria

| criterion | result | detail |
|---|---|---|
| M1-ToF-common | FAIL | S2-vote / S1-vote silent rate, pooled sun_cm, scatter_cm, interference, specular_cm: 0.814 (0.810-0.819) vs <= 0.5 |
| M2-stereo-specific | FAIL | S2-vote / S1-vote silent rate, pooled textureless_st, lowlight_st: 1.196 (1.175-1.216) vs <= 1 |
| M3-healthy-RMSE | PASS | S2-vote / S1-vote RMSE: 0.8595 (0.8478-0.8695) vs <= 1.05 |
| M1-ToF-common-hi | FAIL | S2-hi-vote / S1-vote silent rate, pooled sun_cm, scatter_cm, interference, specular_cm (sensitivity, 0.15 px): 1.077 (1.073-1.081) vs <= 0.5 |
| M2-stereo-specific-hi | FAIL | S2-hi-vote / S1-vote silent rate, pooled textureless_st, lowlight_st (sensitivity, 0.15 px): 1.546 (1.542-1.550) vs <= 1 |
| M3-healthy-RMSE-hi | FAIL | S2-hi-vote / S1-vote RMSE (sensitivity, 0.15 px): 1.0971 (1.0823-1.1099) vs <= 1.05 |
| M4-S1 | FAIL | coverage 1.0000 vs vote 0.8365 + 0.05; silent ratio vta / vote 2.249 (2.233-2.265) vs <= 1.25 |
| M4-S2 | FAIL | coverage 1.0000 vs vote 0.8454 + 0.05; silent ratio vta / vote 2.173 (2.156-2.191) vs <= 1.25 |
| M4-S3 | FAIL | coverage 1.0000 vs vote 0.8597 + 0.05; silent ratio vta / vote 1.669 (1.660-1.678) vs <= 1.25 |
| M5-S1 | FAIL | silent ratio vta / arbiter 0.918 (0.916-0.920) vs <= 0.75; coverage 1.0000 vs 0.97 x 1.0000 |
| M5-S2 | FAIL | silent ratio vta / arbiter 0.843 (0.841-0.844) vs <= 0.75; coverage 1.0000 vs 0.97 x 1.0000 |
| M5-S3 | FAIL | silent ratio vta / arbiter 0.800 (0.796-0.804) vs <= 0.75; coverage 1.0000 vs 0.97 x 1.0000 |
| M6-specular | reported | specular_ind S1 A vs B (tof): of A's wrong patch pixels where B is valid, B also wrong 0.027 of B-valid patch px; agree within 100 mm on the wrong value 0.001<br>specular_ind S1 A vs C (tof): of A's wrong patch pixels where C is valid, C also wrong 0.008 of C-valid patch px; agree within 100 mm on the wrong value 0.000<br>specular_ind S2 A vs B (tof): of A's wrong patch pixels where B is valid, B also wrong 0.027 of B-valid patch px; agree within 100 mm on the wrong value 0.001<br>specular_ind S2 A vs C (stereo): of A's wrong patch pixels where C is valid, C also wrong 0.970 of C-valid patch px; agree within 100 mm on the wrong value 0.755<br>specular_ind S3 A vs B (stereo): of A's wrong patch pixels where B is valid, B also wrong 0.970 of B-valid patch px; agree within 100 mm on the wrong value 0.757<br>specular_ind S3 A vs C (stereo): of A's wrong patch pixels where C is valid, C also wrong 0.970 of C-valid patch px; agree within 100 mm on the wrong value 0.755<br>specular_ind S2-hi A vs B (tof): of A's wrong patch pixels where B is valid, B also wrong 0.027 of B-valid patch px; agree within 100 mm on the wrong value 0.001<br>specular_ind S2-hi A vs C (stereo_hi): of A's wrong patch pixels where C is valid, C also wrong 0.957 of C-valid patch px; agree within 100 mm on the wrong value 0.623<br>specular_ind S3-hi A vs B (stereo_hi): of A's wrong patch pixels where B is valid, B also wrong 0.959 of B-valid patch px; agree within 100 mm on the wrong value 0.627<br>specular_ind S3-hi A vs C (stereo_hi): of A's wrong patch pixels where C is valid, C also wrong 0.957 of C-valid patch px; agree within 100 mm on the wrong value 0.623<br>specular_cm S1 A vs B (tof): of A's wrong patch pixels where B is valid, B also wrong 0.961 of B-valid patch px; agree within 100 mm on the wrong value 0.646<br>specular_cm S1 A vs C (tof): of A's wrong patch pixels where C is valid, C also wrong 0.965 of C-valid patch px; agree within 100 mm on the wrong value 0.702<br>specular_cm S2 A vs B (tof): of A's wrong patch pixels where B is valid, B also wrong 0.961 of B-valid patch px; agree within 100 mm on the wrong value 0.646<br>specular_cm S2 A vs C (stereo): of A's wrong patch pixels where C is valid, C also wrong 0.970 of C-valid patch px; agree within 100 mm on the wrong value 0.755<br>specular_cm S3 A vs B (stereo): of A's wrong patch pixels where B is valid, B also wrong 0.970 of B-valid patch px; agree within 100 mm on the wrong value 0.757<br>specular_cm S3 A vs C (stereo): of A's wrong patch pixels where C is valid, C also wrong 0.970 of C-valid patch px; agree within 100 mm on the wrong value 0.755<br>specular_cm S2-hi A vs B (tof): of A's wrong patch pixels where B is valid, B also wrong 0.961 of B-valid patch px; agree within 100 mm on the wrong value 0.646<br>specular_cm S2-hi A vs C (stereo_hi): of A's wrong patch pixels where C is valid, C also wrong 0.957 of C-valid patch px; agree within 100 mm on the wrong value 0.623<br>specular_cm S3-hi A vs B (stereo_hi): of A's wrong patch pixels where B is valid, B also wrong 0.959 of B-valid patch px; agree within 100 mm on the wrong value 0.627<br>specular_cm S3-hi A vs C (stereo_hi): of A's wrong patch pixels where C is valid, C also wrong 0.957 of C-valid patch px; agree within 100 mm on the wrong value 0.623 |

Per seed:

| seed | M1-ToF-common | M2-stereo-specific | M3-healthy-RMSE | M1-ToF-common-hi | M2-stereo-specific-hi | M3-healthy-RMSE-hi | M4-S1 | M4-S2 | M4-S3 | M5-S1 | M5-S2 | M5-S3 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 20263401 | FAIL: S2-vote / S1-vote silent rate, pooled sun_cm, scatter_cm, interference, specular_cm: 0.813 (0.805-0.821) vs <= 0.5 | FAIL: S2-vote / S1-vote silent rate, pooled textureless_st, lowlight_st: 1.194 (1.155-1.229) vs <= 1 | PASS: S2-vote / S1-vote RMSE: 0.8406 (0.8173-0.8618) vs <= 1.05 | FAIL: S2-hi-vote / S1-vote silent rate, pooled sun_cm, scatter_cm, interference, specular_cm (sensitivity, 0.15 px): 1.077 (1.069-1.085) vs <= 0.5 | FAIL: S2-hi-vote / S1-vote silent rate, pooled textureless_st, lowlight_st (sensitivity, 0.15 px): 1.543 (1.536-1.551) vs <= 1 | FAIL: S2-hi-vote / S1-vote RMSE (sensitivity, 0.15 px): 1.0724 (1.0425-1.0994) vs <= 1.05 | FAIL: coverage 1.0000 vs vote 0.8364 + 0.05; silent ratio vta / vote 2.252 (2.223-2.279) vs <= 1.25 | FAIL: coverage 1.0000 vs vote 0.8454 + 0.05; silent ratio vta / vote 2.177 (2.146-2.208) vs <= 1.25 | FAIL: coverage 1.0000 vs vote 0.8602 + 0.05; silent ratio vta / vote 1.671 (1.654-1.686) vs <= 1.25 | FAIL: silent ratio vta / arbiter 0.917 (0.913-0.921) vs <= 0.75; coverage 1.0000 vs 0.97 x 1.0000 | FAIL: silent ratio vta / arbiter 0.842 (0.839-0.844) vs <= 0.75; coverage 1.0000 vs 0.97 x 1.0000 | FAIL: silent ratio vta / arbiter 0.796 (0.790-0.803) vs <= 0.75; coverage 1.0000 vs 0.97 x 1.0000 |
| 20263402 | FAIL: S2-vote / S1-vote silent rate, pooled sun_cm, scatter_cm, interference, specular_cm: 0.816 (0.807-0.824) vs <= 0.5 | FAIL: S2-vote / S1-vote silent rate, pooled textureless_st, lowlight_st: 1.196 (1.157-1.231) vs <= 1 | PASS: S2-vote / S1-vote RMSE: 0.8364 (0.8163-0.8577) vs <= 1.05 | FAIL: S2-hi-vote / S1-vote silent rate, pooled sun_cm, scatter_cm, interference, specular_cm (sensitivity, 0.15 px): 1.079 (1.071-1.087) vs <= 0.5 | FAIL: S2-hi-vote / S1-vote silent rate, pooled textureless_st, lowlight_st (sensitivity, 0.15 px): 1.548 (1.541-1.556) vs <= 1 | FAIL: S2-hi-vote / S1-vote RMSE (sensitivity, 0.15 px): 1.0681 (1.0426-1.0957) vs <= 1.05 | FAIL: coverage 1.0000 vs vote 0.8364 + 0.05; silent ratio vta / vote 2.252 (2.223-2.280) vs <= 1.25 | FAIL: coverage 1.0000 vs vote 0.8453 + 0.05; silent ratio vta / vote 2.174 (2.143-2.205) vs <= 1.25 | FAIL: coverage 1.0000 vs vote 0.8598 + 0.05; silent ratio vta / vote 1.665 (1.648-1.681) vs <= 1.25 | FAIL: silent ratio vta / arbiter 0.918 (0.915-0.922) vs <= 0.75; coverage 1.0000 vs 0.97 x 1.0000 | FAIL: silent ratio vta / arbiter 0.842 (0.840-0.845) vs <= 0.75; coverage 1.0000 vs 0.97 x 1.0000 | FAIL: silent ratio vta / arbiter 0.799 (0.793-0.806) vs <= 0.75; coverage 1.0000 vs 0.97 x 1.0000 |
| 20263403 | FAIL: S2-vote / S1-vote silent rate, pooled sun_cm, scatter_cm, interference, specular_cm: 0.814 (0.805-0.823) vs <= 0.5 | FAIL: S2-vote / S1-vote silent rate, pooled textureless_st, lowlight_st: 1.196 (1.156-1.231) vs <= 1 | PASS: S2-vote / S1-vote RMSE: 0.9066 (0.9056-0.9076) vs <= 1.05 | FAIL: S2-hi-vote / S1-vote silent rate, pooled sun_cm, scatter_cm, interference, specular_cm (sensitivity, 0.15 px): 1.074 (1.066-1.082) vs <= 0.5 | FAIL: S2-hi-vote / S1-vote silent rate, pooled textureless_st, lowlight_st (sensitivity, 0.15 px): 1.546 (1.539-1.554) vs <= 1 | FAIL: S2-hi-vote / S1-vote RMSE (sensitivity, 0.15 px): 1.1574 (1.1565-1.1585) vs <= 1.05 | FAIL: coverage 1.0000 vs vote 0.8367 + 0.05; silent ratio vta / vote 2.243 (2.214-2.271) vs <= 1.25 | FAIL: coverage 1.0000 vs vote 0.8454 + 0.05; silent ratio vta / vote 2.167 (2.136-2.198) vs <= 1.25 | FAIL: coverage 1.0000 vs vote 0.8590 + 0.05; silent ratio vta / vote 1.670 (1.654-1.687) vs <= 1.25 | FAIL: silent ratio vta / arbiter 0.919 (0.916-0.923) vs <= 0.75; coverage 1.0000 vs 0.97 x 1.0000 | FAIL: silent ratio vta / arbiter 0.844 (0.841-0.846) vs <= 0.75; coverage 1.0000 vs 0.97 x 1.0000 | FAIL: silent ratio vta / arbiter 0.805 (0.799-0.812) vs <= 0.75; coverage 1.0000 vs 0.97 x 1.0000 |

Every verdict is the same in each of the three seeds.

## 4. Tables

### Coverage / silent error rate points, pooled by fault group

| group | cheap-A | S1-vote | S1-arbiter | S1-vta | S2-vote | S2-arbiter | S2-vta | S3-vote | S3-arbiter | S3-vta | S2-hi-vote | S2-hi-arbiter | S2-hi-vta | S3-hi-vote | S3-hi-arbiter | S3-hi-vta |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| all faults | 0.3721 / 1.0000 | 0.0805 / 0.8365 | 0.1972 / 1.0000 | 0.1811 / 1.0000 | 0.0795 / 0.8454 | 0.2051 / 1.0000 | 0.1728 / 1.0000 | 0.0682 / 0.8597 | 0.1424 / 1.0000 | 0.1139 / 1.0000 | 0.1122 / 0.7982 | 0.2428 / 1.0000 | 0.2229 / 1.0000 | 0.1626 / 0.7233 | 0.2143 / 1.0000 | 0.2347 / 1.0000 |
| single-camera | 0.5137 / 1.0000 | 0.0600 / 0.8885 | 0.1393 / 1.0000 | 0.1167 / 1.0000 | 0.0789 / 0.8682 | 0.1812 / 1.0000 | 0.1461 / 1.0000 | 0.0754 / 0.8700 | 0.1797 / 1.0000 | 0.1374 / 1.0000 | 0.1195 / 0.7971 | 0.2528 / 1.0000 | 0.2207 / 1.0000 | 0.1782 / 0.7380 | 0.2840 / 1.0000 | 0.2894 / 1.0000 |
| ToF-common | 0.2164 / 1.0000 | 0.0990 / 0.8399 | 0.2115 / 1.0000 | 0.1985 / 1.0000 | 0.0806 / 0.8678 | 0.1976 / 1.0000 | 0.1674 / 1.0000 | 0.0584 / 0.8996 | 0.1291 / 1.0000 | 0.0940 / 1.0000 | 0.1066 / 0.8381 | 0.2052 / 1.0000 | 0.1993 / 1.0000 | 0.1368 / 0.8055 | 0.1570 / 1.0000 | 0.1896 / 1.0000 |
| stereo-specific | 0.0448 / 1.0000 | 0.0272 / 0.9422 | 0.0448 / 1.0000 | 0.0421 / 1.0000 | 0.0325 / 0.9267 | 0.0448 / 1.0000 | 0.0474 / 1.0000 | 0.0587 / 0.7502 | 0.0448 / 1.0000 | 0.0626 / 1.0000 | 0.0421 / 0.9031 | 0.0448 / 1.0000 | 0.0606 / 1.0000 | 0.1246 / 0.5225 | 0.0448 / 1.0000 | 0.0942 / 1.0000 |
| healthy | 0.0448 / 1.0000 | 0.0272 / 0.9422 | 0.0448 / 1.0000 | 0.0421 / 1.0000 | 0.0201 / 0.9511 | 0.0448 / 1.0000 | 0.0315 / 1.0000 | 0.0169 / 0.9240 | 0.0448 / 1.0000 | 0.0243 / 1.0000 | 0.0440 / 0.9289 | 0.0448 / 1.0000 | 0.0583 / 1.0000 | 0.0892 / 0.8500 | 0.0448 / 1.0000 | 0.0929 / 1.0000 |

### Per condition: silent error rate (95% CI) / coverage

| condition | cheap-A | S1-vote | S1-arbiter | S1-vta | S2-vote | S2-arbiter | S2-vta | S3-vote | S3-arbiter | S3-vta | S2-hi-vote | S2-hi-arbiter | S2-hi-vta | S3-hi-vote | S3-hi-arbiter | S3-hi-vta |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| healthy | 0.0448 (0.0448-0.0449) / 1.000 | 0.0272 (0.0271-0.0273) / 0.942 | 0.0448 (0.0448-0.0449) / 1.000 | 0.0421 (0.0421-0.0422) / 1.000 | 0.0201 (0.0201-0.0201) / 0.951 | 0.0448 (0.0447-0.0449) / 1.000 | 0.0315 (0.0315-0.0316) / 1.000 | 0.0169 (0.0168-0.0169) / 0.924 | 0.0448 (0.0447-0.0449) / 1.000 | 0.0243 (0.0243-0.0244) / 1.000 | 0.0440 (0.0439-0.0441) / 0.929 | 0.0448 (0.0448-0.0449) / 1.000 | 0.0583 (0.0582-0.0584) / 1.000 | 0.0892 (0.0891-0.0893) / 0.850 | 0.0448 (0.0447-0.0449) / 1.000 | 0.0929 (0.0928-0.0931) / 1.000 |
| noise_ind | 0.8004 (0.7996-0.8011) / 1.000 | 0.0862 (0.0861-0.0864) / 0.856 | 0.1697 (0.1695-0.1700) / 1.000 | 0.1617 (0.1616-0.1618) / 1.000 | 0.0976 (0.0975-0.0977) / 0.841 | 0.2002 (0.1996-0.2008) / 1.000 | 0.1709 (0.1705-0.1714) / 1.000 | 0.0827 (0.0826-0.0828) / 0.857 | 0.1666 (0.1659-0.1673) / 1.000 | 0.1545 (0.1539-0.1551) / 1.000 | 0.1699 (0.1697-0.1702) / 0.760 | 0.3105 (0.3100-0.3111) / 1.000 | 0.2763 (0.2759-0.2768) / 1.000 | 0.2380 (0.2376-0.2383) / 0.708 | 0.3640 (0.3636-0.3646) / 1.000 | 0.3682 (0.3676-0.3687) / 1.000 |
| noise_ind_rel | 0.8004 (0.7996-0.8011) / 1.000 | 0.0862 (0.0861-0.0864) / 0.856 | 0.1697 (0.1695-0.1700) / 1.000 | 0.1617 (0.1616-0.1618) / 1.000 | 0.0976 (0.0975-0.0977) / 0.841 | 0.2002 (0.1996-0.2008) / 1.000 | 0.1709 (0.1705-0.1714) / 1.000 | 0.0827 (0.0826-0.0828) / 0.857 | 0.1666 (0.1659-0.1673) / 1.000 | 0.1545 (0.1539-0.1551) / 1.000 | 0.1699 (0.1697-0.1702) / 0.760 | 0.3105 (0.3100-0.3111) / 1.000 | 0.2763 (0.2759-0.2768) / 1.000 | 0.2380 (0.2376-0.2383) / 0.708 | 0.3640 (0.3636-0.3646) / 1.000 | 0.3682 (0.3676-0.3687) / 1.000 |
| noise_cm | 0.8004 (0.7996-0.8011) / 1.000 | 0.5743 (0.5720-0.5765) / 0.300 | 0.7926 (0.7918-0.7934) / 1.000 | 0.7759 (0.7749-0.7769) / 1.000 | 0.2690 (0.2683-0.2697) / 0.457 | 0.6996 (0.6986-0.7006) / 1.000 | 0.6060 (0.6052-0.6069) / 1.000 | 0.0827 (0.0826-0.0828) / 0.857 | 0.1666 (0.1659-0.1673) / 1.000 | 0.1545 (0.1539-0.1551) / 1.000 | 0.3652 (0.3641-0.3662) / 0.435 | 0.7286 (0.7276-0.7296) / 1.000 | 0.6550 (0.6540-0.6560) / 1.000 | 0.2380 (0.2376-0.2383) / 0.708 | 0.3640 (0.3636-0.3646) / 1.000 | 0.3682 (0.3676-0.3687) / 1.000 |
| specular_ind | 0.1981 (0.1972-0.1990) / 1.000 | 0.0298 (0.0297-0.0299) / 0.939 | 0.0554 (0.0554-0.0555) / 1.000 | 0.0458 (0.0457-0.0458) / 1.000 | 0.1147 (0.1141-0.1153) / 0.882 | 0.1980 (0.1971-0.1989) / 1.000 | 0.1830 (0.1821-0.1839) / 1.000 | 0.1383 (0.1374-0.1391) / 0.877 | 0.1980 (0.1971-0.1989) / 1.000 | 0.1775 (0.1766-0.1784) / 1.000 | 0.1095 (0.1090-0.1099) / 0.828 | 0.1981 (0.1972-0.1990) / 1.000 | 0.2093 (0.2084-0.2103) / 1.000 | 0.1883 (0.1876-0.1890) / 0.766 | 0.1980 (0.1971-0.1989) / 1.000 | 0.2458 (0.2448-0.2467) / 1.000 |
| specular_cm | 0.1981 (0.1972-0.1990) / 1.000 | 0.1293 (0.1286-0.1300) / 0.878 | 0.1980 (0.1972-0.1989) / 1.000 | 0.1953 (0.1944-0.1962) / 1.000 | 0.1286 (0.1279-0.1293) / 0.894 | 0.1980 (0.1971-0.1989) / 1.000 | 0.1847 (0.1838-0.1856) / 1.000 | 0.1383 (0.1374-0.1391) / 0.877 | 0.1980 (0.1971-0.1989) / 1.000 | 0.1775 (0.1766-0.1784) / 1.000 | 0.1361 (0.1354-0.1366) / 0.852 | 0.1980 (0.1972-0.1989) / 1.000 | 0.2112 (0.2103-0.2121) / 1.000 | 0.1883 (0.1876-0.1890) / 0.766 | 0.1980 (0.1971-0.1989) / 1.000 | 0.2458 (0.2448-0.2467) / 1.000 |
| scatter_ind | 0.1280 (0.1271-0.1288) / 1.000 | 0.0363 (0.0363-0.0364) / 0.930 | 0.0940 (0.0934-0.0945) / 1.000 | 0.0777 (0.0773-0.0780) / 1.000 | 0.0318 (0.0318-0.0319) / 0.934 | 0.1003 (0.0998-0.1007) / 1.000 | 0.0733 (0.0730-0.0735) / 1.000 | 0.0273 (0.0272-0.0273) / 0.914 | 0.1055 (0.1049-0.1061) / 1.000 | 0.0640 (0.0638-0.0642) / 1.000 | 0.0590 (0.0589-0.0591) / 0.907 | 0.1189 (0.1182-0.1195) / 1.000 | 0.1123 (0.1119-0.1128) / 1.000 | 0.1052 (0.1051-0.1053) / 0.836 | 0.1210 (0.1204-0.1215) / 1.000 | 0.1540 (0.1535-0.1544) / 1.000 |
| scatter_cm | 0.1280 (0.1271-0.1288) / 1.000 | 0.0891 (0.0888-0.0894) / 0.936 | 0.1280 (0.1271-0.1288) / 1.000 | 0.1261 (0.1252-0.1269) / 1.000 | 0.0701 (0.0698-0.0703) / 0.938 | 0.1280 (0.1271-0.1288) / 1.000 | 0.1120 (0.1111-0.1128) / 1.000 | 0.0273 (0.0272-0.0273) / 0.914 | 0.1055 (0.1049-0.1061) / 1.000 | 0.0640 (0.0638-0.0642) / 1.000 | 0.0946 (0.0944-0.0948) / 0.920 | 0.1280 (0.1271-0.1288) / 1.000 | 0.1372 (0.1364-0.1380) / 1.000 | 0.1052 (0.1051-0.1053) / 0.836 | 0.1210 (0.1204-0.1215) / 1.000 | 0.1540 (0.1535-0.1544) / 1.000 |
| sun_ind | 0.4189 (0.4184-0.4193) / 1.000 | 0.0576 (0.0575-0.0577) / 0.898 | 0.1103 (0.1100-0.1106) / 1.000 | 0.1063 (0.1061-0.1064) / 1.000 | 0.0575 (0.0574-0.0576) / 0.895 | 0.1262 (0.1261-0.1263) / 1.000 | 0.1046 (0.1045-0.1048) / 1.000 | 0.0478 (0.0477-0.0478) / 0.890 | 0.1122 (0.1118-0.1125) / 1.000 | 0.0959 (0.0957-0.0962) / 1.000 | 0.1001 (0.1000-0.1003) / 0.847 | 0.1751 (0.1749-0.1752) / 1.000 | 0.1684 (0.1683-0.1686) / 1.000 | 0.1562 (0.1560-0.1565) / 0.781 | 0.2053 (0.2051-0.2055) / 1.000 | 0.2335 (0.2332-0.2338) / 1.000 |
| sun_cm | 0.4189 (0.4184-0.4193) / 1.000 | 0.1543 (0.1539-0.1546) / 0.629 | 0.4137 (0.4132-0.4142) / 1.000 | 0.4012 (0.4006-0.4017) / 1.000 | 0.0987 (0.0985-0.0989) / 0.706 | 0.3741 (0.3735-0.3746) / 1.000 | 0.3197 (0.3192-0.3201) / 1.000 | 0.0478 (0.0477-0.0478) / 0.890 | 0.1122 (0.1118-0.1125) / 1.000 | 0.0959 (0.0957-0.0962) / 1.000 | 0.1425 (0.1422-0.1428) / 0.683 | 0.3870 (0.3864-0.3875) / 1.000 | 0.3554 (0.3548-0.3559) / 1.000 | 0.1562 (0.1560-0.1565) / 0.781 | 0.2053 (0.2051-0.2055) / 1.000 | 0.2335 (0.2332-0.2338) / 1.000 |
| contamination | 0.9807 (0.9799-0.9815) / 1.000 | 0.0866 (0.0864-0.0867) / 0.822 | 0.2445 (0.2441-0.2448) / 1.000 | 0.1783 (0.1781-0.1784) / 1.000 | 0.1000 (0.0998-0.1001) / 0.794 | 0.2710 (0.2703-0.2719) / 1.000 | 0.1952 (0.1946-0.1958) / 1.000 | 0.0828 (0.0827-0.0829) / 0.823 | 0.2345 (0.2335-0.2356) / 1.000 | 0.1755 (0.1749-0.1762) / 1.000 | 0.1642 (0.1639-0.1645) / 0.666 | 0.4226 (0.4220-0.4233) / 1.000 | 0.3198 (0.3192-0.3205) / 1.000 | 0.2146 (0.2143-0.2150) / 0.609 | 0.4609 (0.4606-0.4614) / 1.000 | 0.4063 (0.4057-0.4069) / 1.000 |
| internal | 0.5560 (0.5545-0.5576) / 1.000 | 0.0690 (0.0689-0.0691) / 0.887 | 0.1621 (0.1616-0.1626) / 1.000 | 0.1304 (0.1303-0.1306) / 1.000 | 0.0781 (0.0780-0.0781) / 0.863 | 0.1915 (0.1911-0.1919) / 1.000 | 0.1493 (0.1489-0.1498) / 1.000 | 0.0766 (0.0765-0.0767) / 0.860 | 0.2613 (0.2605-0.2621) / 1.000 | 0.1572 (0.1566-0.1580) / 1.000 | 0.1345 (0.1343-0.1346) / 0.775 | 0.2917 (0.2913-0.2921) / 1.000 | 0.2382 (0.2379-0.2386) / 1.000 | 0.1863 (0.1861-0.1866) / 0.727 | 0.3545 (0.3541-0.3548) / 1.000 | 0.3285 (0.3281-0.3290) / 1.000 |
| interference | 0.1208 (0.1204-0.1212) / 1.000 | 0.0423 (0.0422-0.0425) / 0.917 | 0.1061 (0.1058-0.1064) / 1.000 | 0.0715 (0.0713-0.0717) / 1.000 | 0.0317 (0.0316-0.0317) / 0.933 | 0.0902 (0.0899-0.0905) / 1.000 | 0.0532 (0.0530-0.0533) / 1.000 | 0.0233 (0.0233-0.0234) / 0.918 | 0.1007 (0.1003-0.1010) / 1.000 | 0.0388 (0.0386-0.0389) / 1.000 | 0.0638 (0.0636-0.0639) / 0.898 | 0.1078 (0.1075-0.1081) / 1.000 | 0.0933 (0.0931-0.0935) / 1.000 | 0.1034 (0.1032-0.1035) / 0.839 | 0.1037 (0.1033-0.1040) / 1.000 | 0.1252 (0.1249-0.1254) / 1.000 |
| textureless_st | 0.0448 (0.0448-0.0449) / 1.000 | 0.0272 (0.0271-0.0273) / 0.942 | 0.0448 (0.0448-0.0449) / 1.000 | 0.0421 (0.0421-0.0422) / 1.000 | 0.0208 (0.0208-0.0209) / 0.950 | 0.0448 (0.0447-0.0449) / 1.000 | 0.0322 (0.0322-0.0323) / 1.000 | 0.0263 (0.0262-0.0264) / 0.855 | 0.0448 (0.0447-0.0449) / 1.000 | 0.0315 (0.0314-0.0316) / 1.000 | 0.0442 (0.0442-0.0443) / 0.927 | 0.0448 (0.0448-0.0449) / 1.000 | 0.0584 (0.0583-0.0585) / 1.000 | 0.1105 (0.1103-0.1108) / 0.715 | 0.0448 (0.0447-0.0449) / 1.000 | 0.0963 (0.0962-0.0965) / 1.000 |
| lowlight_st | 0.0448 (0.0448-0.0449) / 1.000 | 0.0272 (0.0271-0.0273) / 0.942 | 0.0448 (0.0448-0.0449) / 1.000 | 0.0421 (0.0421-0.0422) / 1.000 | 0.0448 (0.0447-0.0449) / 0.904 | 0.0448 (0.0448-0.0449) / 1.000 | 0.0627 (0.0626-0.0628) / 1.000 | 0.1017 (0.1015-0.1020) / 0.645 | 0.0448 (0.0448-0.0449) / 1.000 | 0.0936 (0.0935-0.0938) / 1.000 | 0.0398 (0.0397-0.0398) / 0.879 | 0.0448 (0.0448-0.0449) / 1.000 | 0.0627 (0.0626-0.0628) / 1.000 | 0.1552 (0.1546-0.1558) / 0.330 | 0.0448 (0.0448-0.0449) / 1.000 | 0.0920 (0.0919-0.0922) / 1.000 |

### Per condition: RMSE usable (m), edge / interior

| condition | cheap-A | S1-vote | S1-arbiter | S1-vta | S2-vote | S2-arbiter | S2-vta | S3-vote | S3-arbiter | S3-vta | S2-hi-vote | S2-hi-arbiter | S2-hi-vta | S3-hi-vote | S3-hi-arbiter | S3-hi-vta |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| healthy | 0.0243 (0.030 / 0.023) | 0.0208 (0.028 / 0.019) | 0.0243 (0.030 / 0.023) | 0.0248 (0.034 / 0.022) | 0.0179 (0.020 / 0.018) | 0.0243 (0.030 / 0.023) | 0.0219 (0.030 / 0.020) | 0.0170 (0.020 / 0.017) | 0.0243 (0.030 / 0.023) | 0.0203 (0.030 / 0.018) | 0.0229 (0.024 / 0.023) | 0.0243 (0.030 / 0.023) | 0.0265 (0.032 / 0.025) | 0.0310 (0.033 / 0.031) | 0.0243 (0.030 / 0.023) | 0.0323 (0.035 / 0.032) |
| noise_ind | 0.3887 (0.482 / 0.368) | 0.0316 (0.042 / 0.030) | 0.1937 (0.361 / 0.139) | 0.1928 (0.371 / 0.132) | 0.0308 (0.037 / 0.030) | 0.1806 (0.372 / 0.110) | 0.1774 (0.371 / 0.104) | 0.0284 (0.036 / 0.027) | 0.1716 (0.379 / 0.085) | 0.1570 (0.359 / 0.066) | 0.0428 (0.046 / 0.042) | 0.2193 (0.409 / 0.158) | 0.2117 (0.401 / 0.149) | 0.0534 (0.057 / 0.053) | 0.2242 (0.412 / 0.164) | 0.2146 (0.404 / 0.152) |
| noise_ind_rel | 0.3887 (0.482 / 0.368) | 0.0316 (0.042 / 0.030) | 0.1937 (0.361 / 0.139) | 0.1928 (0.371 / 0.132) | 0.0308 (0.037 / 0.030) | 0.1806 (0.372 / 0.110) | 0.1774 (0.371 / 0.104) | 0.0284 (0.036 / 0.027) | 0.1716 (0.379 / 0.085) | 0.1570 (0.359 / 0.066) | 0.0428 (0.046 / 0.042) | 0.2193 (0.409 / 0.158) | 0.2117 (0.401 / 0.149) | 0.0534 (0.057 / 0.053) | 0.2242 (0.412 / 0.164) | 0.2146 (0.404 / 0.152) |
| noise_cm | 0.3887 (0.482 / 0.368) | 0.1601 (0.160 / 0.160) | 0.3882 (0.482 / 0.367) | 0.3872 (0.482 / 0.366) | 0.0837 (0.094 / 0.082) | 0.3791 (0.480 / 0.356) | 0.3769 (0.478 / 0.354) | 0.0284 (0.036 / 0.027) | 0.1716 (0.379 / 0.085) | 0.1570 (0.359 / 0.066) | 0.0949 (0.102 / 0.094) | 0.3835 (0.481 / 0.362) | 0.3786 (0.478 / 0.356) | 0.0534 (0.057 / 0.053) | 0.2242 (0.412 / 0.164) | 0.2146 (0.404 / 0.152) |
| specular_ind | 1.1674 (0.284 / 1.270) | 0.0217 (0.028 / 0.020) | 0.1192 (0.122 / 0.119) | 0.0835 (0.102 / 0.079) | 0.7902 (0.139 / 0.851) | 1.1667 (0.284 / 1.269) | 1.1508 (0.280 / 1.252) | 0.9770 (0.197 / 1.034) | 1.1674 (0.284 / 1.270) | 1.1650 (0.283 / 1.267) | 0.4723 (0.090 / 0.509) | 1.1666 (0.284 / 1.269) | 1.1419 (0.280 / 1.242) | 0.6827 (0.155 / 0.722) | 1.1674 (0.284 / 1.270) | 1.1645 (0.284 / 1.267) |
| specular_cm | 1.1674 (0.284 / 1.270) | 0.8386 (0.155 / 0.905) | 1.1674 (0.284 / 1.270) | 1.1648 (0.284 / 1.267) | 0.8920 (0.164 / 0.959) | 1.1673 (0.284 / 1.270) | 1.1652 (0.284 / 1.267) | 0.9770 (0.197 / 1.034) | 1.1674 (0.284 / 1.270) | 1.1650 (0.283 / 1.267) | 0.7266 (0.141 / 0.782) | 1.1674 (0.284 / 1.270) | 1.1645 (0.284 / 1.267) | 0.6827 (0.155 / 0.722) | 1.1674 (0.284 / 1.270) | 1.1645 (0.284 / 1.267) |
| scatter_ind | 0.1663 (0.400 / 0.044) | 0.0229 (0.034 / 0.021) | 0.1467 (0.356 / 0.033) | 0.1448 (0.352 / 0.030) | 0.0210 (0.031 / 0.019) | 0.1425 (0.346 / 0.031) | 0.1403 (0.342 / 0.028) | 0.0197 (0.032 / 0.018) | 0.1500 (0.363 / 0.035) | 0.1324 (0.324 / 0.022) | 0.0270 (0.039 / 0.025) | 0.1541 (0.372 / 0.038) | 0.1492 (0.360 / 0.036) | 0.0352 (0.053 / 0.033) | 0.1563 (0.377 / 0.040) | 0.1522 (0.364 / 0.043) |
| scatter_cm | 0.1663 (0.400 / 0.044) | 0.1000 (0.260 / 0.034) | 0.1663 (0.400 / 0.044) | 0.1666 (0.400 / 0.044) | 0.0833 (0.224 / 0.028) | 0.1663 (0.400 / 0.044) | 0.1652 (0.398 / 0.041) | 0.0197 (0.032 / 0.018) | 0.1500 (0.363 / 0.035) | 0.1324 (0.324 / 0.022) | 0.0859 (0.226 / 0.033) | 0.1663 (0.400 / 0.044) | 0.1660 (0.399 / 0.044) | 0.0352 (0.053 / 0.033) | 0.1563 (0.377 / 0.040) | 0.1522 (0.364 / 0.043) |
| sun_ind | 0.2621 (0.357 / 0.239) | 0.0268 (0.036 / 0.025) | 0.1304 (0.274 / 0.075) | 0.1310 (0.280 / 0.072) | 0.0251 (0.031 / 0.024) | 0.1236 (0.276 / 0.059) | 0.1221 (0.278 / 0.052) | 0.0232 (0.030 / 0.022) | 0.1199 (0.280 / 0.044) | 0.1135 (0.267 / 0.039) | 0.0330 (0.036 / 0.033) | 0.1448 (0.302 / 0.086) | 0.1420 (0.300 / 0.081) | 0.0422 (0.047 / 0.042) | 0.1490 (0.305 / 0.091) | 0.1459 (0.301 / 0.089) |
| sun_cm | 0.2621 (0.357 / 0.239) | 0.0787 (0.095 / 0.076) | 0.2616 (0.357 / 0.239) | 0.2609 (0.358 / 0.238) | 0.0490 (0.060 / 0.047) | 0.2564 (0.356 / 0.232) | 0.2540 (0.354 / 0.229) | 0.0232 (0.030 / 0.022) | 0.1199 (0.280 / 0.044) | 0.1135 (0.267 / 0.039) | 0.0554 (0.065 / 0.054) | 0.2589 (0.357 / 0.235) | 0.2553 (0.355 / 0.231) | 0.0422 (0.047 / 0.042) | 0.1490 (0.305 / 0.091) | 0.1459 (0.301 / 0.089) |
| contamination | 0.6049 (0.711 / 0.582) | 0.0333 (0.051 / 0.030) | 0.2669 (0.488 / 0.197) | 0.2539 (0.482 / 0.178) | 0.0324 (0.049 / 0.030) | 0.2473 (0.505 / 0.153) | 0.2413 (0.495 / 0.148) | 0.0307 (0.048 / 0.028) | 0.2285 (0.510 / 0.108) | 0.2098 (0.481 / 0.087) | 0.0409 (0.054 / 0.039) | 0.3072 (0.566 / 0.224) | 0.2857 (0.543 / 0.201) | 0.0506 (0.062 / 0.049) | 0.3182 (0.569 / 0.241) | 0.2930 (0.549 / 0.209) |
| internal | 0.6343 (1.053 / 0.515) | 0.0451 (0.106 / 0.026) | 0.2166 (0.495 / 0.092) | 0.2104 (0.484 / 0.085) | 0.0391 (0.093 / 0.027) | 0.2588 (0.603 / 0.096) | 0.2440 (0.573 / 0.085) | 0.0268 (0.032 / 0.026) | 0.3264 (0.751 / 0.133) | 0.2763 (0.659 / 0.082) | 0.0484 (0.103 / 0.037) | 0.3023 (0.689 / 0.130) | 0.2737 (0.626 / 0.115) | 0.0494 (0.062 / 0.048) | 0.3235 (0.731 / 0.145) | 0.3096 (0.705 / 0.133) |
| interference | 0.0678 (0.070 / 0.067) | 0.0252 (0.033 / 0.024) | 0.0570 (0.069 / 0.054) | 0.0446 (0.068 / 0.038) | 0.0209 (0.023 / 0.020) | 0.0499 (0.066 / 0.046) | 0.0362 (0.056 / 0.031) | 0.0184 (0.022 / 0.018) | 0.0605 (0.068 / 0.059) | 0.0304 (0.054 / 0.023) | 0.0274 (0.028 / 0.027) | 0.0583 (0.068 / 0.056) | 0.0448 (0.062 / 0.041) | 0.0336 (0.036 / 0.033) | 0.0548 (0.066 / 0.052) | 0.0495 (0.063 / 0.046) |
| textureless_st | 0.0243 (0.030 / 0.023) | 0.0208 (0.028 / 0.019) | 0.0243 (0.030 / 0.023) | 0.0248 (0.034 / 0.022) | 0.0184 (0.020 / 0.018) | 0.0243 (0.030 / 0.023) | 0.0223 (0.030 / 0.021) | 0.0200 (0.020 / 0.020) | 0.0243 (0.030 / 0.023) | 0.0224 (0.030 / 0.021) | 0.0229 (0.024 / 0.023) | 0.0243 (0.030 / 0.023) | 0.0265 (0.032 / 0.025) | 0.0352 (0.034 / 0.035) | 0.0243 (0.030 / 0.023) | 0.0336 (0.035 / 0.033) |
| lowlight_st | 0.0243 (0.030 / 0.023) | 0.0208 (0.028 / 0.019) | 0.0243 (0.030 / 0.023) | 0.0248 (0.034 / 0.022) | 0.0235 (0.024 / 0.023) | 0.0243 (0.030 / 0.023) | 0.0275 (0.033 / 0.026) | 0.0365 (0.038 / 0.036) | 0.0243 (0.030 / 0.023) | 0.0349 (0.036 / 0.035) | 0.0228 (0.023 / 0.023) | 0.0243 (0.030 / 0.023) | 0.0277 (0.032 / 0.027) | 0.0630 (0.061 / 0.063) | 0.0243 (0.030 / 0.023) | 0.0428 (0.041 / 0.043) |

### Time to detect (faults on ToF camera A): handled share of A's affected pixels; detected trials; median frames (ms at 30 Hz)

| condition | S1-vote | S1-arbiter | S1-vta | S2-vote | S2-arbiter | S2-vta | S3-vote | S3-arbiter | S3-vta | S2-hi-vote | S2-hi-arbiter | S2-hi-vta | S3-hi-vote | S3-hi-arbiter | S3-hi-vta |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| noise_ind | 0.927; 900/900; 0 (0 ms) | 0.992; 900/900; 0 (0 ms) | 0.910; 900/900; 0 (0 ms) | 0.908; 900/900; 0 (0 ms) | 0.967; 900/900; 0 (0 ms) | 0.900; 900/900; 0 (0 ms) | 0.928; 900/900; 0 (0 ms) | 0.930; 900/900; 0 (0 ms) | 0.886; 900/900; 0 (0 ms) | 0.876; 900/900; 0 (0 ms) | 0.923; 900/900; 0 (0 ms) | 0.861; 900/900; 0 (0 ms) | 0.880; 900/900; 0 (0 ms) | 0.929; 900/900; 0 (0 ms) | 0.820; 900/900; 0 (0 ms) |
| noise_ind_rel | 0.927; 900/900; 0 (0 ms) | 0.992; 900/900; 0 (0 ms) | 0.910; 900/900; 0 (0 ms) | 0.908; 900/900; 0 (0 ms) | 0.967; 900/900; 0 (0 ms) | 0.900; 900/900; 0 (0 ms) | 0.928; 900/900; 0 (0 ms) | 0.930; 900/900; 0 (0 ms) | 0.886; 900/900; 0 (0 ms) | 0.876; 900/900; 0 (0 ms) | 0.923; 900/900; 0 (0 ms) | 0.861; 900/900; 0 (0 ms) | 0.880; 900/900; 0 (0 ms) | 0.929; 900/900; 0 (0 ms) | 0.820; 900/900; 0 (0 ms) |
| noise_cm | 0.839; 900/900; 0 (0 ms) | 0.046; 0/900; never | 0.257; 0/900; never | 0.758; 900/900; 0 (0 ms) | 0.309; 9/900; 23 (767 ms) | 0.442; 70/900; 16 (533 ms) | 0.928; 900/900; 0 (0 ms) | 0.930; 900/900; 0 (0 ms) | 0.886; 900/900; 0 (0 ms) | 0.771; 900/900; 0 (0 ms) | 0.201; 0/900; never | 0.415; 0/900; never | 0.880; 900/900; 0 (0 ms) | 0.929; 900/900; 0 (0 ms) | 0.820; 900/900; 0 (0 ms) |
| specular_ind | 1.000; 900/900; 0 (0 ms) | 0.992; 900/900; 0 (0 ms) | 0.995; 900/900; 0 (0 ms) | 0.732; 900/900; 0 (0 ms) | 0.002; 0/900; never | 0.400; 48/900; 26 (883 ms) | 0.700; 900/900; 0 (0 ms) | 0.000; 0/900; never | 0.500; 900/900; 6 (200 ms) | 0.844; 900/900; 0 (0 ms) | 0.002; 0/900; never | 0.356; 0/900; never | 0.756; 900/900; 0 (0 ms) | 0.001; 0/900; never | 0.317; 0/900; never |
| specular_cm | 0.689; 900/900; 0 (0 ms) | 0.001; 0/900; never | 0.399; 6/900; 28 (933 ms) | 0.665; 900/900; 0 (0 ms) | 0.006; 0/900; never | 0.441; 425/900; 25 (833 ms) | 0.700; 900/900; 0 (0 ms) | 0.000; 0/900; never | 0.500; 900/900; 6 (200 ms) | 0.723; 900/900; 0 (0 ms) | 0.001; 0/900; never | 0.345; 0/900; never | 0.756; 900/900; 0 (0 ms) | 0.001; 0/900; never | 0.317; 0/900; never |
| scatter_ind | 0.956; 900/900; 0 (0 ms) | 0.808; 900/900; 1 (33 ms) | 0.711; 900/900; 0 (0 ms) | 0.934; 900/900; 0 (0 ms) | 0.734; 900/900; 1 (33 ms) | 0.650; 900/900; 0 (0 ms) | 0.961; 900/900; 0 (0 ms) | 0.412; 896/900; 12 (400 ms) | 0.658; 900/900; 0 (0 ms) | 0.892; 900/900; 0 (0 ms) | 0.438; 888/900; 5 (167 ms) | 0.527; 900/900; 2 (67 ms) | 0.901; 900/900; 0 (0 ms) | 0.349; 830/900; 11 (367 ms) | 0.436; 772/900; 13 (433 ms) |
| scatter_cm | 0.614; 900/900; 0 (0 ms) | 0.001; 0/900; never | 0.382; 301/900; 23 (767 ms) | 0.647; 900/900; 0 (0 ms) | 0.002; 0/900; never | 0.353; 667/900; 22 (733 ms) | 0.961; 900/900; 0 (0 ms) | 0.412; 896/900; 12 (400 ms) | 0.658; 900/900; 0 (0 ms) | 0.613; 900/900; 0 (0 ms) | 0.000; 0/900; never | 0.393; 765/900; 21 (700 ms) | 0.901; 900/900; 0 (0 ms) | 0.349; 830/900; 11 (367 ms) | 0.436; 772/900; 13 (433 ms) |
| sun_ind | 0.924; 900/900; 0 (0 ms) | 0.990; 900/900; 0 (0 ms) | 0.907; 900/900; 0 (0 ms) | 0.895; 900/900; 0 (0 ms) | 0.964; 900/900; 0 (0 ms) | 0.895; 900/900; 0 (0 ms) | 0.921; 900/900; 0 (0 ms) | 0.914; 900/900; 0 (0 ms) | 0.868; 900/900; 0 (0 ms) | 0.865; 900/900; 0 (0 ms) | 0.912; 900/900; 0 (0 ms) | 0.859; 900/900; 0 (0 ms) | 0.877; 900/900; 0 (0 ms) | 0.924; 900/900; 0 (0 ms) | 0.805; 900/900; 0 (0 ms) |
| sun_cm | 0.834; 900/900; 0 (0 ms) | 0.054; 0/900; never | 0.270; 0/900; never | 0.750; 900/900; 0 (0 ms) | 0.270; 45/900; 11 (367 ms) | 0.435; 452/900; 0 (0 ms) | 0.921; 900/900; 0 (0 ms) | 0.914; 900/900; 0 (0 ms) | 0.868; 900/900; 0 (0 ms) | 0.761; 900/900; 0 (0 ms) | 0.177; 0/900; never | 0.411; 230/900; 0 (0 ms) | 0.877; 900/900; 0 (0 ms) | 0.924; 900/900; 0 (0 ms) | 0.805; 900/900; 0 (0 ms) |
| contamination | 0.996; 900/900; 0 (0 ms) | 0.996; 900/900; 0 (0 ms) | 0.958; 900/900; 0 (0 ms) | 0.993; 900/900; 0 (0 ms) | 0.974; 900/900; 0 (0 ms) | 0.946; 900/900; 0 (0 ms) | 0.994; 900/900; 0 (0 ms) | 0.929; 900/900; 0 (0 ms) | 0.934; 900/900; 0 (0 ms) | 0.993; 900/900; 0 (0 ms) | 0.942; 900/900; 0 (0 ms) | 0.924; 900/900; 0 (0 ms) | 0.993; 900/900; 0 (0 ms) | 0.961; 900/900; 0 (0 ms) | 0.902; 900/900; 0 (0 ms) |
| internal | 0.969; 900/900; 0 (0 ms) | 0.936; 900/900; 1 (33 ms) | 0.924; 900/900; 0 (0 ms) | 0.962; 900/900; 0 (0 ms) | 0.896; 900/900; 2 (67 ms) | 0.900; 900/900; 0 (0 ms) | 0.978; 900/900; 0 (0 ms) | 0.710; 900/900; 6 (200 ms) | 0.884; 900/900; 0 (0 ms) | 0.939; 900/900; 0 (0 ms) | 0.799; 900/900; 4 (133 ms) | 0.851; 900/900; 0 (0 ms) | 0.931; 900/900; 0 (0 ms) | 0.791; 900/900; 4 (133 ms) | 0.794; 900/900; 2 (67 ms) |
| interference | 0.935; 900/900; 0 (0 ms) | 0.346; 899/900; 4 (133 ms) | 0.804; 900/900; 0 (0 ms) | 0.939; 900/900; 0 (0 ms) | 0.494; 900/900; 2 (67 ms) | 0.834; 900/900; 0 (0 ms) | 0.968; 900/900; 0 (0 ms) | 0.214; 798/900; 11 (367 ms) | 0.883; 900/900; 0 (0 ms) | 0.913; 900/900; 0 (0 ms) | 0.285; 895/900; 7 (233 ms) | 0.752; 900/900; 0 (0 ms) | 0.918; 900/900; 0 (0 ms) | 0.384; 900/900; 4 (133 ms) | 0.714; 900/900; 0 (0 ms) |

### Check cost per frame (hand counts, FLOPs; stereo matching inside the camera not counted)

- vote: two reprojections 301,056 + vote 61,440 = 362,496
- arbiter: 385,536 (TC, switch, two reprojections)
- vote-then-arbiter: 465,408 (arbiter's TC and reprojections + vote + per-pixel choice)

Calibration (frozen procedure): k_S1 0.8602 (premium study's k_arb 0.8602); k_S2 0.6608; k_S3 3.71; k_S2-hi 0.8279; k_S3-hi 0.9049

## 5. What the results show

**M1 (faults common to all ToF cameras): one stereo camera is outvoted.** In S2 the two ToF cameras share the fault and often
agree with each other within 100 mm, so the vote passes their wrong value. S2-vote / S1-vote per condition:
- sun_cm 0.64 (0.0987 vs 0.1543)
- scatter_cm 0.79
- interference 0.75
- specular_cm 0.99

With two stereo cameras (S3), the stereo pair forms the majority, and ToF-common silent errors fall to 0.59× S1 pooled (0.0584 vs
0.0990): sun_cm 0.31×, scatter_cm 0.31×, interference 0.55×. That is post-hoc arithmetic on the S3 rows; M1 was pre-registered
on S2 only.

S3's arbiter also catches ToF-common faults: it handles 91% of the affected pixels under sun_cm from the first frame, where
S1's handles 5%. It does so because the two stereo cameras isolate the ToF reference.

**noise_cm** (stereo unaffected by assumption) shows the same pattern: S1-vote 0.574, S2 0.269, S3 0.083.

**M2 (stereo-specific faults): stereo costs silent errors in low light.**
- Under textureless_st, S2-vote is slightly better than S1 (0.0208 vs 0.0272), because textureless pixels are mostly flagged
  invalid.
- Under lowlight_st it is worse (0.0448 vs 0.0272): 4× stereo noise creates pixels where the noisy stereo value and a noisy
  ToF value agree within 100 mm on a wrong depth.

**M3 (healthy accuracy):** S2-vote's RMSE is 0.86× S1-vote's. At 0.058 px the stereo camera helps the median, but at 0.15 px it
is 1.10× (M3-hi fails).

**M6 (specular): the wet floor is common-mode across technologies in this model.**
- Where camera A (ToF) is wrong on the patch (99% of patch pixels), a valid stereo camera is also wrong on 96–97% of its valid
  patch pixels, and agrees with A within 100 mm on the wrong value on 75% (62% at 0.15 px).
- The ToF cameras B and C agree with A on the wrong value in specular_cm (65–70%), but not in specular_ind (≤ 0.1%): the ToF
  model assumes only A is at the specular angle.
- **Adding stereo makes specular_ind worse.** S1-vote 0.030; S2-vote 0.115; S3-vote 0.138. Stereo sides with A's wrong value,
  where the off-angle ToF cameras would have outvoted it.

The pre-registered expectation was "partly common-mode". Under this model the specular fault is mostly common-mode across
technologies. That follows directly from the assumption that stereo matches the reflected scene on a mirror-like floor.

**M4 / M5 (vote-then-arbiter): it lands between the two methods.** Pooled over all faults:

| set | vta silent vs vote | vta coverage vs vote | vta silent vs arbiter (M5 needed ≤ 0.75) |
|---|---|---|---|
| S1 | 2.25× | 1.000 vs 0.837 | 0.92× |
| S2 | 2.17× | 1.000 vs 0.845 | 0.84× |
| S3 | 1.67× | 1.000 vs 0.860 | 0.80× |

The pixels the vote cannot decide are exactly the ones where the cameras disagree. Taking the regionally most-trusted camera there
gives back most of the arbiter's silent errors. As in NOTE_VOTE_VS_ARBITER.md, no method is better on both axes in any set.

**0.15 px sensitivity: the benefit of mixing shrinks or reverses.** Compared with S1-vote:

| sensitivity set | ToF-common silent rate | stereo-specific silent rate | healthy silent rate |
|---|---|---|---|
| S2-hi | 1.08× (M1-hi) | 1.55× (M2-hi) | 0.044 vs 0.027 |
| S3-hi | 1.38× (0.137 vs 0.099) | — | 0.089 |

S3-hi's vote coverage drops to 0.52 under the stereo-specific faults.

**Time to detect (A's faults):**
- The vote handles most of A's affected pixels from the first fault frame in every set.
- The arbiter never handles 50% of them under ToF-common faults in S1 and S2.
- In S3 the arbiter handles ToF-common faults immediately (sun_cm, noise_cm), but scattered light only after a median 12 frames
  (400 ms).

**Check cost per frame** (hand counts, stereo matching not counted):

| method | FLOPs per frame |
|---|---|
| vote | 362,496 |
| arbiter | 385,536 |
| vote-then-arbiter | 465,408 |

## 6. Every loss and tie

- **S2-vote vs S1-vote, silent error rate:**
  - **Worse:** specular_ind (3.9×), noise_ind (1.13×), contamination (1.15×), internal (1.13×), lowlight_st (1.65×).
  - **Tie:** sun_ind 0.998×.
  - **Better:** healthy, scatter_ind, sun_cm, scatter_cm, interference, noise_cm, textureless_st.
  - **Nearly equal:** specular_cm 0.99×.
- **S3-vote vs S1-vote:**
  - **Worse:** specular_ind (4.6×), specular_cm (1.07×), lowlight_st (3.7×), internal (1.11×).
  - **Better:** healthy, noise_ind, noise_cm, scatter_ind, scatter_cm, sun_ind, sun_cm, contamination, interference,
    textureless_st.
  - **Lower coverage** under the stereo faults (0.75 pooled).
- **Arbiters:** S2-arbiter and S3-arbiter equal cheap-A (0.0448) under the stereo-specific faults and on healthy frames. They
  never switch there, so the stereo camera's extra information is unused.
- **Vote-then-arbiter vs the arbiter:**
  - **Worse:** under the stereo-specific faults in S2 and S3 (0.047 and 0.063 vs 0.045), in S3-hi pooled (0.235 vs 0.214), and
    in S2-hi on healthy frames.
  - **Better:** in every primary set pooled over all faults, but by less than the 0.75× M5 needs.
- **Sensitivity:** every mixed-set advantage above shrinks at 0.15 px. S3-hi's vote is worse than S1's on the pooled faults
  (0.163 vs 0.081).

## 7. Limitations

- **Simulation.** The stereo model is a set of assumptions, not a device:
  - noise is independent per pixel, where real stereo noise is spatially correlated;
  - no repetitive-texture mismatches or calibration drift;
  - a single low-light magnitude;
  - stereo is unaffected by noise_cm by assumption.
- **Specular.** The mirror assumption makes the specular fault common-mode across technologies by construction. A glossy rather
  than mirror-like floor would give stereo a mix of floor and reflection.
- **Resolution and systematic error.** Every camera is 64 × 48, and neither the stereo nor the cheap ToF model has a systematic
  error.
- **The seeds are reused,** so the results are not independent of REPORT_VALIDITY.md.
- **Criteria scope.** M1–M3 test S2 only. S3's larger gains under ToF-common faults are post-hoc arithmetic, not a pre-registered
  result.

## 8. Conclusion

Mixing technologies catches a fault that fools every camera of one type only when the other technology is the majority:
- one stereo camera among three is outvoted by two ToF cameras that share a fault (M1 fails);
- two stereo cameras cut ToF-common silent errors to about 0.6× (post hoc);
- stereo brings its own common faults (low light, textureless surfaces) and shares the specular one with ToF in this model, so
  mixing trades one set of blind spots for another;
- with realistic real-time stereo noise (0.15 px) the benefit largely disappears.

"Vote first, arbiter second" is not a better trade-off than either method alone. It keeps every pixel, as the arbiter does, and
recovers most of the arbiter's silent errors along with them. The vote remains the method with the fewest silent errors in every
camera set.

Stopped here, as instructed.
