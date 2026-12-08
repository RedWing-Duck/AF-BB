# Phase C first pass: the arbiter works; the gate saves compute only by giving up accuracy

**Status:** a single-seed first pass. I've stopped here for review; nothing has been run since.

**Pre-registered:** `criteria/agree_gate.yaml`, commit `ee3c50f`. It was first committed in `90132c7`; `ee3c50f` adds only the
disclosure of a timing-only smoke test. Both commits came before the run. **Code:** `usecases/gate.py`, code commit `7f5b863`,
the same in every condition's results. It reuses Phase B/B2's code unchanged. The map renderer (`tof.render`) was already in AF-BB,
so nothing new was copied (PROVENANCE.md). **Seed:** CNN 20262601 (trained on healthy data and committed before the run), trial seed
20262701, 300 trials per condition. **Raw results:** `results/gate_first_pass_<condition>.json`, combined in
`results/gate_first_pass.{json,md}`.

**Setting:** Phase B2's three cameras with no confidence output (A reference 1×, B 2×, C 1.5×; drop-invalid fill rule; triple
collocation, TC).

**The design under test:**
- **Arbiter:** camera A alone by default. A tile switches to TC fusion when TC estimates A's variance above both others' by
  k_arb = 0.868, the healthy 1% per-frame level.
- **Updatable map:** the previous map image, forward-warped to the current pose. Pixels never rewritten take the static render.
- **Decision table**, per tile each frame:
  - **(a)** sensors agree with each other and with the map: skip the CNN and output the arbiter's raw depth;
  - **(b)** sensors agree but the map doesn't: CNN; after M = 3 frames, write the CNN output into the map;
  - **(c)** sensors disagree: CNN, no map update.

The healthy-data thresholds:
- **tau_s** (sensors disagree): 11.27;
- **tau_m** (map disagrees): 0.116 m;
- **tau_mg** (model-gate): 0.195 m;
- **tau_d** (change-triggered): 0.0425 m.

## Pre-registered criteria

| criterion | result | seed 0, 300 trials (paired bootstrap 95% CI) |
|---|---|---|
| P1: healthy static: decision-table RMSE ≤ 1.05 × always-on, using ≤ 60% of its CNN evaluations | **FAIL** | RMSE **1.321** (1.321–1.322); CNN evaluations 0.08 / 48 per frame = 0.002 |
| P2: at matched compute, decision-table RMSE ≤ change-triggered in every condition | **FAIL** (a tie) | see the table below |
| P3: chair moved: learned into the map within 10 frames in ≥ 95% of trials | **PASS**, but see "map quality" | 300 / 300 (Wilson 0.987–1.000); median 3 frames |
| P4: sensor faults: decision-table map error ≤ 1.1 × never-update | **PASS** (trivially, in the three static-scene faults) | see the table below |
| P5: chair misses ≤ always-on + 0.02 in every condition | **PASS** (saturated) | 0 / 300 for every method in every condition |
| P6: arbiter vs A alone (both CNN on every tile): healthy ≤ 1.02×; A faulted ≤ 0.6× | **PASS** | healthy **1.000** (1.000–1.000); silent_A **0.478** (0.476–0.479); sun_A **0.497** (0.495–0.498); silent_A + chair **0.562** (0.558–0.565) |

**P2 in detail** (decision-table / change-triggered at the same CNN budget per trial and frame):

| healthy_static | chair_moved | chair_moving | silent_A | silent_B | sun_A | silent_A_chair_moved |
|---|---|---|---|---|---|---|
| 1.000 (0.999–1.000) | 1.000 | **1.006** (1.006–1.007) ✗ | 1.000 | **0.978** (0.978–0.978) | **1.003** (1.002–1.003) ✗ | 1.000 |

**P4 in detail** (map RMSE, frames 10–39):

| condition | decision-table | never-update | ratio | naive-update |
|---|---|---|---|---|
| silent_A | 0.0975 | 0.0975 | 1.000 | 0.1738 |
| silent_B | 0.0975 | 0.0975 | 1.000 | 0.1183 |
| sun_A | 0.0975 | 0.0975 | 1.000 | 0.1442 |
| silent_A_chair_moved | 0.6895 | 0.7775 | 0.887 | 0.4476 |

**Four criteria pass (P3, P4, P5, P6) and two fail (P1, P2).**

## Accuracy and compute (seed 0, 300 trials)

| method | healthy RMSE (m) | healthy CNN tiles/frame | silent_A RMSE | silent_A CNN tiles | silent_B RMSE | silent_B CNN tiles | chair_moving RMSE | chair_moving CNN tiles |
|---|---|---|---|---|---|---|---|---|
| always-on (arbiter) | **0.0191** | 48 | **0.1449** | 48 | **0.0191** | 48 | **0.0199** | 48 |
| always-on-A | 0.0191 | 48 | 0.3034 | 48 | 0.0191 | 48 | 0.0199 | 48 |
| change-triggered | 0.0220 | 25.0 | 0.1451 | 28.2 | 0.0220 | 25.0 | 0.0219 | 27.5 |
| model-gate | 0.0253 | 1.2 | 0.1607 | 1.3 | 0.0253 | 1.2 | 0.0237 | 1.4 |
| **decision-table** | 0.0253 | **0.08** | 0.1451 | 26.2 | 0.0220 | 13.3 | 0.0241 | 4.3 |
| dt-never | 0.0253 | 0.08 | 0.1451 | 26.2 | 0.0220 | 13.3 | 0.0242 | 4.3 |
| dt-naive | 0.0252 | 0.41 | 0.1451 | 26.4 | 0.0220 | 13.5 | 0.0238 | 1.6 |

All seven conditions, all twelve methods and the matched variants are in `results/gate_first_pass.md`.

**Estimated FLOPs per frame** (MFLOP; a hand count of the cheap checks plus 1.41 MFLOP per CNN tile, times each method's measured
CNN tiles per frame; an estimate, not a measurement):

| method | healthy | chair_moved | silent_A | silent_B |
|---|---|---|---|---|
| always-on | 67.8 | 67.8 | 67.8 | 67.8 |
| change-triggered | 35.4 | 42.6 | 39.9 | 35.4 |
| model-gate | 2.0 | 2.1 | 2.1 | 2.0 |
| decision-table | **1.1** | 6.6 | 37.9 | 19.7 |

Per-frame costs:
- **Decision table:** its checks cost about 1.0 MFLOP per frame (TC 0.05, arbiter 0.04, map render 0.61, two map warps 0.31,
  statistics 0.03), less than one CNN tile's 1.41 MFLOP.
- **Map writes:** 0.85 tiles per frame with the moved chair and 1.18 with the moving chair. None in any static-scene fault.
- **Wall-clock** (secondary; numpy, per trial): TC 0.12 ms, arbiter 0.10 ms, map render 4.1 ms, map warp and update 2.6 ms,
  decision statistics 0.08 ms. Rendering and warping dominate the gate's own cost.

## What the first pass shows

1. **The arbiter does what it should (P6).** It is identical to A alone on healthy frames (1.000) and halves the error when A is
   faulted (0.48–0.56). On healthy frames it switched 0.02 tiles per frame; under silent_A, 27.3 per frame averaged over all 40 frames.
2. **The decision table runs the CNN only when something is wrong, and there it matches always-on.** On healthy frames it uses
   0.08 CNN tiles per frame (0.2% of always-on), about 1.6% of always-on's estimated FLOPs. Under faults it runs the CNN on the
   faulted tiles (case c: 54% of tile-frames under silent_A, 28% under silent_B, 27% under sun_A). Its error there is 1.002×
   always-on under silent_A and 1.010× under sun_A, with 26 and 13 CNN tiles per frame against always-on's 48.
3. **But skipping the CNN on healthy tiles costs 32% RMSE (P1 fails).** On case-(a) tiles it outputs raw arbiter depth, and the
   CNN's denoising is worth 0.0253 → 0.0191 m on healthy frames. "Sensors agree with the map" says the scene is as expected, not
   that the raw depth is as good as the CNN's. The CNN's gain is denoising, which every frame needs. This is a design limit, not a
   threshold problem.
   - Outputting the map instead (the other reading of "map/fused raw") would have been worse here. The map prediction's own RMSE on
     healthy frames is 0.0975 m, from pose error at depth edges, against the decision table's 0.0253 m output.
4. **At matched compute the gate's tile choice is no better than frame differencing (P2 fails, a tie).** Against change-triggered
   at the same budget, the ratios are 0.978–1.006. The gate chooses better only under silent_B (0.978). It loses by 0.6% with the
   moving chair and 0.3% under sunlight on A. Against a random choice of the same number of tiles:
   - it is better under silent_B and sun_A (0.955, 0.959);
   - it is worse with the chair (moved 1.025, moving 1.033).
5. **Model-gate** (forward-warped previous output, no cross-check) is cheapest after the decision table, at 1.2–1.4 CNN tiles per
   frame. It misses sensor faults: 0.1607 m under silent_A against the decision table's 0.1451 (decision-table / model-gate 0.87–0.93
   in the four sensor-fault conditions). Without the sensor cross-check it cannot tell a fault from a static scene.

## Map quality: the gate protects the map but learns objects poorly

- **Faults don't corrupt the map (P4), but trivially.** In the three static-scene faults the decision table never wrote to the map
  (0.00 writes per frame): every faulted tile went to case (c). Its map is therefore identical to never-update (1.000). The naive
  map, which always writes the sensors, is corrupted: 1.78× never-update under silent_A, 1.48× under sun_A, 1.21× under silent_B.
- **P3 passes, but on a weak definition.** "Learned" means the median map error on the chair's pixels was ≤ 0.15 m on some frame:
  in 3 frames for 203 trials, 4 for 67 and 5 for 30. The map is still mostly wrong on the chair. The run's per-frame chair-pixel map
  RMSE (logged in the results, not a criterion) falls only from 1.82 m to 1.1–1.6 m after the write, against 1.5–1.95 m for
  never-update. The decision table's full-image map RMSE over frames 10–39 is 0.628 m, against 0.778 m never-update and 0.430 m naive.
  The run doesn't show why. A plausible reading, untested: as the camera approaches, the chair spreads into tiles where it covers too
  little to move the tile median past tau_m, and those tiles are never written.
- **A moving object makes the updatable map worse than no update.** With the moving chair the decision table's map RMSE is 0.507 m,
  against 0.467 m for never-update. It writes the chair where it was, and the write persists after the chair has moved on.
- **A sensor fault blocks learning a real change.** With silent_A and the chair moved together, the decision table learned the chair
  within 10 frames in 0 of 300 trials. In 255 it had not learned it by frame 39; the other 45 learned it later (median 16 frames after appearance,
  some while the fault was still active). Case (c) is intended to block map writes during sensor faults, and here it also blocked
  learning the chair.

## Every loss or tie (decision table)

- **vs always-on:**
  - loses on healthy frames (1.321), with the chair moved (1.182), with the chair moving (1.215) and under silent_B (1.153);
  - near-ties under silent_A (1.002), sun_A (1.010) and silent_A + chair (1.001).
- **vs change-triggered at matched compute:** loses with the chair moving (1.006) and under sun_A (1.003); ties in four conditions;
  wins only under silent_B (0.978).
- **vs change-triggered at its own compute (25–32 tiles):** loses on healthy frames (1.149) and with the chair moved and moving
  (1.090, 1.104); ties under faults (1.000–1.006).
- **vs its ablations (depth output):** within ±1.6% everywhere, so updating the map barely changes the output.
  - vs never-update: 0.986 with the chair moved, 0.996 with it moving;
  - vs naive: 1.016 with the chair moved, 1.014 with it moving, where the naive table ran fewer CNN tiles.
- **Chair misses:** a tie at 0 for every method in every condition. The metric cannot separate the methods here (as in every
  earlier phase).
- **Map:** worse than never-update with the moving chair (0.507 vs 0.467 m). Worse than naive with the chair moved (0.628 vs 0.430 m).

## For review (not done; each would need new pre-registration)

- **Run the CNN on agreeing tiles** at a low fixed duty cycle, or accept a raw-depth accuracy target instead of P1's 1.05×.
- **Write any tile where a changed object covers enough pixels**, not only where it moves the tile median. Or write at pixel level.
- **Don't write moving objects into the map**, for example by requiring the change to stay put over M frames in world coordinates.
- **Let the unfaulted cameras update the map during a single-camera fault**, since the arbiter already knows which camera is bad.
- **Replace the chair-miss metric**, which is saturated again.
- **Confirm on more seeds.** This is a single seed.
