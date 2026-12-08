# AF-BB: agreement fusion, then black-box sensors

## Goal

1. **Confirm agreement fusion.** The precision-relay realism study (REPORT_REALISM.md there, code commit
   `ebf3119`) found, as a secondary observation, that agreement fusion (`ct-agree`, `Agreement` in
   `usecases/tof_twosensor.py`: per-tile camera variances from the A-B residual and each camera's warped
   frame-to-frame residual, not from the cameras' reported confidence) was the best fusion under silent
   faults once camera B was offset 5 cm. That was not a pre-registered claim. Phase A tests it as one.
2. **Test it on sensors with no confidence output** (Phase B): if Phase A confirms it, check whether
   agreement fusion still works when the cameras report no noise/confidence at all (black-box sensors).

## Code

Copied unmodified from precision-relay @ `ebf3119`; see PROVENANCE.md for the file list, blob hashes and
the reproduction check. Paths in the prompts (`usecases/...`, `criteria/...`) refer to this repo.
Run tests with `python3 -m pytest -q harness/tests`. Requires numpy, scipy, pyyaml, matplotlib, torch.

- Changes to copied files go in their own commit and are noted in PROVENANCE.md (what, why, commit).
- Trained CNN weights are not in `ebf3119`; `usecases/tof_followup.load_cnn` trains a missing
  `models/tof_fu_cnn_s<seed>.pt` from the seed. See PROVENANCE.md on whether retraining is exact.
- No results or reports were copied from precision-relay. New results go in `results/`.

## Pre-registration rules

- Every test is pre-registered in `criteria/<name>.yaml` and committed **before** any real run: designs,
  comparators, conditions, seeds, trial counts, metrics, pass rule and criteria with numeric thresholds.
- Use new seeds (CNN and trial) not used before in this project or in precision-relay.
- Thresholds that must be calibrated are derived with a frozen procedure on healthy data only, stated
  in the criteria file.
- Smoke tests / dry runs (`--dry`) before the real run are allowed only to check that the code runs.
  Anything seen in them that bears on the outcome is disclosed in the criteria file before the run.
- Amendments are allowed only before the real run, committed and explained in the criteria file.
  **No amendments after the run starts**; results are final whatever they show.
- Results store the criteria commit and code commit. Reports list every criterion with pass/fail,
  pooled and per-seed numbers with 95% CIs, and every loss or tie, not just the wins.
- Do not change a design in response to a smoke test or a result and re-run under the same criteria.

## Stop rule (Phase A)

From the Phase A prompt, verbatim: **"STOP RULE: if A1 or A2 fails, do not run Phase B. Write the result up
and stop."**

- A1: silent uniform, structured and intermittent: agreement RMSE <= 0.85x confidence fusion.
- A2: two silent faults: agreement RMSE <= 0.85x confidence fusion.
- Phase A: `criteria/agree_confirm.yaml` -> `REPORT_AGREE_CONFIRM.md`.
- Phase B (only if A1 and A2 pass): `criteria/agree_blackbox.yaml`, single-seed first pass (seed 0, 300
  trials) -> `FIRST_PASS_BLACKBOX.md`, then stop for review.
- Never report numbers that did not come from a run.

## Status

- Phase A done: REPORT_AGREE_CONFIRM.md. A1-A5 pass pooled (A5 fails in 1 of 3 seeds); Grubbs fusion ties or beats
  agreement fusion in 3 of 6 conditions.
- Phase B first pass done: FIRST_PASS_BLACKBOX.md. B3, B4 pass; B1, B2, B5 fail. **Stopped for review**; nothing further
  is run until the user decides (the report lists the candidate changes, each needing new pre-registration).
- Phase B2 done (criteria/agree_blackbox2.yaml, 3 seeds): REPORT_BLACKBOX.md. C2, C3, C4 pass; C1 (A-faulted vs
  equal) and C5 (vs A alone when B/C faulted) fail, same verdicts in every seed. **Stopped for review.**
- Phase C first pass done (criteria/agree_gate.yaml, seed 0): FIRST_PASS_GATE.md. P3, P4, P5, P6 pass; P1 (healthy RMSE
  1.32x always-on) and P2 (matched compute, a tie) fail. **Stopped for review.**
- Phase C2 first pass done (criteria/agree_gate2.yaml, new seed): FIRST_PASS_GATE2.md. G4 (arbiter) passes; G1, G3 fail
  and G2 fails only on healthy frames (a 1.001-1.002 tie). Post-hoc: the reuse warp alone (nearest-pixel splat, 64x48) has
  0.065 m error in one step with true poses, above always-on's 0.019 m. **Stopped for review.**
- Arbiter confirmation done (criteria/arbiter_confirm.yaml, 3 new seeds): REPORT_ARBITER.md. K1, K2, K5, K6 pass;
  K3 (silent_C 1.024 vs 1.02) and K4 (1.006x always-on TC) fail by small margins. Results final. **Stopped.**
- Arbiter region-size sensitivity done (criteria/arbiter_region.yaml; arbiter-confirmation seeds reused by instruction):
  REPORT_REGION.md. No size meets R1 (16x16 marginally better, 3x3 worse); edge-masking and startup-baseline add-ons
  worse. Results final. **Stopped.**
- Fault-management cycle vs arbiter done (criteria/fdi_cycle.yaml; arbiter-confirmation seeds reused by instruction):
  REPORT_FDI.md. F1-F5 all fail in every seed; the cycle is worse than the arbiter in 8 of 9 conditions (better only in
  double_same_region, 0.992). Results final. **Stopped.**
- Arbiter parameter sweep done (criteria/arbiter_sweep.yaml; Part 1 on the arbiter-confirmation seeds by instruction):
  REPORT_SWEEP.md. No knob beats frozen by 2% (best: K1 per-region target 0.995, K3 0.998); Part 2 skipped as
  pre-registered. The frozen arbiter is the final design. Results final. **Stopped.**
- Perfection test done (criteria/perfection.yaml, 3 fresh seeds): REPORT_PERFECTION.md. Replication passes (every seed).
  Gaps, pooled faulted: G1 fault-finding 1.018 (<= 1.05 everywhere: solved), G2 region 1.001, G3 weighting 1.059 (interior
  1.155), G4 floor 1.089 (largest; edges under A faults, unused healthy-camera fusion when A is healthy). Results final. **Stopped.**
- Premium-sensor comparison done (criteria/premium.yaml, 3 new seeds, 30 Hz): REPORT_PREMIUM.md. P1 FAILS (cheap-arbiter /
  premium-single silent error rate: noise 0.29, specular 0.42, scatter 1.40); P2 passes by construction (cheap never stops, but
  passes 16-24% bad pixels meanwhile); P3 healthy RMSE 1.29x; P4: the arbiter catches no common-mode fault; the dual premium has
  a lower silent error rate than the cheap arbiter in every condition. Premium values quoted from the prompt, not verified
  against the SICK document. Results final. **Stopped.**
- Premium + arbiter hybrid done (criteria/premium_arbiter.yaml; premium-study trial seeds reused by instruction; premium arms
  reproduce REPORT_PREMIUM.md exactly): REPORT_HYBRID.md. H1 PASS (P1 + 2 cheap + arbiter vs premium-single silent rate:
  noise 0.43, specular 0.087, scatter 0.965; coverage kept), H2 PASS (1.000), H3 FAIL (2P1C worse than the dual in 10 of 13
  conditions, more coverage everywhere); H4 fill keeps availability but adds errors where the premium flags sunlight; H5 no
  meaningful common-mode protection (2 of 12 comparisons cross the line by negligible amounts). k_P2C 13.5, k_2P1C 6.7.
  Results final. **Stopped.**
- Hybrid follow-up, arms 6-9 done (criteria/premium_arbiter_b.yaml; same seeds by instruction; both regression checks pass):
  REPORT_HYBRID_B.md. H6 FAIL (dual-arbiter 13-16x the dual's coverage under noise/contamination but more silent errors in
  all 13 conditions; wrong decisions concentrate at depth edges, H7). L1 PASS (triple arbiter vs its reference: noise 0.116,
  specular 0.148, scatter 0.997), L3 PASS. L2/L4: the median vote beats the arbiter on silent errors in every condition for
  both the premium and the cheap triple (the arbiter keeps more pixels). L5: no meaningful common-mode protection. k_3P 42.4,
  tau_cons 0.204 m. Results final. **Stopped.**
- Validity output vs voting done (criteria/validity.yaml; same seeds by instruction; regression passes): REPORT_VALIDITY.md.
  W1 FAIL both triples (no arbiter+validity setting reaches the 50 mm vote's silent rate; coverage ratio 1.009 cheap, 0.888
  premium), W2 PASS cheap / FAIL premium (frozen image flagged late), W3 PASS cheap / FAIL premium (3.3x), W4: 'above' by the
  pre-registered rule only outside the vote's range (premium) or from coverage over operating frames (cheap stops on 41% of
  fault frames). Voting stays the better trade-off. Results final. **Stopped.**
- Mixed sensor types done (criteria/mixed.yaml, amended once before the run for the 0.15 px stereo sensitivity; same seeds by
  instruction; regression passes): REPORT_MIXED.md. M1 FAIL (S2-vote 0.81x S1 under ToF-common faults; one stereo is outvoted;
  S3 0.59x post hoc), M2 FAIL (1.20x, low light), M3 PASS (0.86x); at 0.15 px M1-M3 all fail. M4, M5 FAIL every set:
  vote-then-arbiter lands between vote and arbiter. M6: specular is common-mode across ToF and stereo in this model (75% agree
  on the wrong depth). Results final. **Stopped.**

- Studies S, F, E (sonar witness, four ToF, equal sensor count): built and dry-run, never pre-registered or run.
  **Paused** (PAUSED.md; drafts in drafts/study_sfe/, marked NOT pre-registered).
- **Current focus (Focus 1): Study A, agreed scene** (`agreed_scene/`): the minimum information three identical 8x8 ToF
  sensors need to build a scene they agree on. Healthy conditions only: no sonar, no fault injection, no arbiter, no
  combining rules, no robot, no firmware. Done (criteria/agreed_scene.yaml, approved with nine changes;
  1000/300 trials): RESULTS_A.md. A1 PASS (pairs 0.945-0.972; flat boards 0.9973 = the 3-sigma noise rate), A2 FAIL (edge
  13x elsewhere, close range 1.17x). P1, P2, P4 hold; P3 fails pooled (holds on flat boards). Agreement is met at 1 zone x
  1 frame; difference-form TC meets on flat boards at 1 zone x 30 frames (rho 0) but never on depth-varied scenes or the
  desk, where geometry dominates; covariance form meets there at 4-16 zones x 15 frames. Results final. **Stopped.**
- **Study A2** (sloped-surface reprojection, triangle layout; `agreed_scene/a2.py`): pre-registered in
  criteria/agreed_scene_a2.yaml (approved 2026-09-30); regression check vs Study A passed (50/50 trials exact); done:
  RESULTS_A2.md. B1 PASS (angled-board d_BC/(d_AB+d_AC) 1.04 -> 0.51, v_A within 0.2% of noise), B2 PASS; P1 holds, P2 fails
  (slope worsens edge zones, desk-driven), P3 fails (reprojection effect 2.6x layout, needed 3x; slope medians 0.94-1.02).
  Slope raises pooled agreement 0.965 -> 0.979 and makes pooled TC meet at 1 zone x 30 frames (rho 0). The data edge flag
  hurts on the desk (slope_truth better). Results final. **Stopped.**

## How the frozen arbiter decides

Code: `gate.arbiter` (decision and output), `blackbox.TripleCollocation` (variances), `tof_twosensor.Agreement._update` and
`tof_followup.Relay` (the estimator), `blackbox2.fuse_valid` (fusion). Results summary: `results/RESULTS.md`.

1. **Inputs.** Three depth images, all in camera A's view (64 x 48): A as measured; B and C (5 cm left and right) reprojected
   into A's view with the estimated poses (`tof_twosensor.reproject`). No confidence output. Where a reprojection is invalid
   the image holds A's value and the camera is marked invalid there.
2. **Pairwise disagreement per region.** For each pair (A-B, A-C, B-C), the per-pixel squared difference is averaged over each
   8 x 8-pixel region (48 regions) by a winsorized EWMA: each sample is clipped at 9x the region's current EWMA, unless more
   than 25 of the region's 64 samples exceed it (then a real change is accepted unclipped). The update weight per frame is
   1 - 0.98^64 = 0.73, so the estimate follows the last one to two frames. The first frame initialises it with the plain
   region mean.
3. **Triple collocation (TC).** Each camera's error variance per region: v_A = (d_AB + d_AC - d_BC) / 2, and likewise for B
   and C, floored at 1e-6. The errors of the three cameras are assumed independent; a fault shared by two cameras breaks it.
4. **Decision.** A region switches when v_A > k·v_B AND v_A > k·v_C, i.e. when TC names A as the clear outlier. k is the only
   threshold: the 99th percentile, on healthy data (seed 31, 200 trials, frames >= 5), of the per-frame maximum over regions
   of min(v_A / v_B, v_A / v_C), so a region switches in about 1% of healthy frames. k_arb = 0.8678 at 10 Hz, 0.8602 at
   30 Hz. No hysteresis and no hold: the decision is re-made every frame.
5. **Output.** Unswitched regions output camera A's raw depth. Switched regions output the inverse-TC-variance fusion of the
   cameras valid at each pixel (`fuse_valid`; A is included with its large variance, and an invalid B or C is dropped).
6. **What it can and cannot do.** It only ever leaves A, and only when A disagrees with both B and C. A fault on B or C is
   never repaired; it only costs the occasional wrong switch. A fault shared by two or three cameras is invisible, or wrongly
   blamed on the healthy camera. Every pixel is output, so there is no validity output.

## Arbiter-4 with an exact copy of A (derivation, Study F; before any full run)

Arbiter-4 estimates each sensor's error variance by least squares from the six pairwise mean squared differences
d_XY, assuming independent errors: d_XY = v_X + v_Y. The normal equations give

    v_X = (S_X - D / 3) / 2,   S_X = sum of the three d involving X,   D = sum of all six d.

Let A, B, C have independent errors with variances a, b, c, and let D be an exact copy of A (same readings, so the same
error). Then, in expectation:

    d_AB = a + b,   d_AC = a + c,   d_BC = b + c,   d_AD = 0,   d_BD = d_AB = a + b,   d_CD = d_AC = a + c
    D = 2 d_AB + 2 d_AC + d_BC = 4a + 3b + 3c
    S_A = d_AB + d_AC + d_AD = 2a + b + c          ->  v_A = (2a + b + c - (4a + 3b + 3c) / 3) / 2 = a / 3
    S_D = d_AD + d_BD + d_CD = 2a + b + c          ->  v_D = a / 3
    S_B = d_AB + d_BC + d_BD = 2a + 3b + c         ->  v_B = (2a + 3b + c - (4a + 3b + 3c) / 3) / 2 = b + a / 3
    S_C = 2a + b + 3c                              ->  v_C = c + a / 3

In terms of the measured differences (exact, not only in expectation): v_A = v_D = (d_AB + d_AC - d_BC) / 6, i.e. one
third of triple collocation's v_A; v_B = (2 d_AB - d_AC + d_BC) / 3; v_C = (2 d_AC - d_AB + d_BC) / 3.

Why A's variance falls to about 1/3: the zero A-D difference is read as evidence that both A and D are nearly
noise-free. Least squares spreads A's real error over the other sensors (each gains a / 3). Consequences:
- **Perfectly correlated sensors look more trustworthy.** This is a documented finding, not a bug: any error the two share
  is invisible to pairwise differences, and the estimator credits the pair with precision it does not have.
- The switch rule needs v_A > k v_D = k v_A, which holds only if k < 1. With the calibrated k4 >= 1 (Study F legacy box
  1.81, row 1.66 in the dry calibration), arbiter-4 with an exact copy of A never switches. With k < 1 it switches only
  when a / 3 > k (b + a / 3), i.e. a (1 - k) / 3 > k b, i.e. a > 3 k b / (1 - k) (and likewise for c): at k = 0.86 that
  is a > 18 b, against a > 0.86 b for arbiter-3 (triple collocation estimates v_A = a, v_B = b). So "arbiter-4 equals arbiter-3 when the 4th sensor is a copy of A" does not hold.
- Tests (harness/tests/test_multisensor.py) assert these values: exactly from the d's, and in expectation from simulated
  noise with known a, b, c. A second test gives the 4th sensor A's noise level with independent noise: arbiter-4 must be
  no worse than arbiter-3.

## Roadmap

1. **Test 2: validity output vs voting** (criteria/validity.yaml; done: REPORT_VALIDITY.md, voting stays better). Tune the arbiter's trade-off and find where it
   beats voting on coverage at equal silent error.
2. **Test 3: mixed sensor types** (criteria/mixed.yaml; done: REPORT_MIXED.md, mixing helps only when the other technology is the majority). Break common-mode faults, which neither voting nor the arbiter can catch with identical
   cameras.
3. **Navigation study.** Feed the best settings into an occupancy map and path planner, and measure phantom stops, map
   completeness, path efficiency and collisions. That's where the arbiter's strength, keeping the whole picture, should show
   up in terms robot builders care about.
4. **Final confirmation** of the winning design on fresh seeds.
5. **Paper update and the desk test with real sensors.**
