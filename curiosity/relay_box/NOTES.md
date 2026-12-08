# Relay box: NOTES (exploratory, curiosity only)

## 0a. The precision-gated relay in this repository

Source: `usecases/tof_followup.py`, inherited unmodified from precision-relay @ `ebf3119` (PROVENANCE.md lists its blob
hash). Constants come from `usecases/tof.py`. Functions: `eq2`, `solve_gain`, `opt_gain`, `Relay`, `eq2_vfun`,
`thresh_vfun`, `calibrate`. Unit tests: `harness/tests/test_tof_relay.py`.

### What it does

The ToF follow-up's setting is one ToF camera (64 x 48 px, 8 x 8-px tiles, 10 Hz) plus a map prediction `pred` of the
depth, rendered from an estimated pose. A CNN denoises the camera image.

Per tile and frame, the relay decides how much to trust the camera stream against the map:
- output = w x CNN + (1 - w) x pred, with a weight w in [0, 1] per tile;
- w = min(1, 2 R2 / (V + R2)) (mode 'blend'), so w = 1 while V <= R2 and falls as V grows. A 'switch' mode with
  hysteresis also exists; the follow-up's main arm is 'relay-blend'.

### Inputs and the precision estimate

1. **Residual.** r = meas - pred per pixel: the raw camera reading minus the map prediction.
2. **Winsorized EWMA of r^2 per tile** (`Relay.step`):
   - Each sample is clipped at CLIP x the tile's current EWMA (CLIP = 9).
   - The clip is skipped (a 'burst') when more than BURST x n / 64 of the tile's n samples exceed it (BURST = 25).
   - Update weight per frame: a_n = 1 - (1 - ALPHA)^(TILE^2), with ALPHA = 0.02 per sample and TILE^2 = 64 'whatever
     the tile size', so a_n = 0.726.
   - The EWMA starts at `ewma0`, the mean healthy tile EWMA.
3. **Noise variance and precision.** The tile's noise variance is n = max(EWMA - R2, 0.1 EWMA), where R2 is the healthy
   variance of the map's prediction error. Precision Pi = 1 / (n DT), with DT = 0.1 s, the frame period.

### Where Eq. 2 enters

`eq2(G, Pi, lam, Sigma) = (Sigma + G^2 / (2 Pi)) / (lam + G)`. This is the closed-form steady-state error variance of a
fixed-gain (gain G) filter tracking an Ornstein-Uhlenbeck latent (mean reversion lam, diffusion Sigma) observed with
precision Pi.

`eq2_vfun` maps EWMA -> V = eq2(G, Pi(EWMA), lam, Sigma), and V sets the weight. Higher residual variance means lower
precision, a larger V and a smaller w.

### Parameters and how they are set

Constants:
- ALPHA 0.02, CLIP 9.0, BURST 25, HYST 0.2 (switch mode only), TILE 8, DT 0.1 s.

Calibrated by `calibrate()` on healthy simulated frames along the robot path (seed 31, 200 trials):
- **lam, Sigma, R2.** An OU fit to the map prediction error e = depth - pred, pooled over frames, trials and pixels:
  - R2 = mean e^2;
  - rho1 = lag-1 autocorrelation;
  - lam = -ln(max(rho1, 1e-3)) / DT;
  - Sigma = lam R2.
- **var_h and Pi_h.** var_h is the mean healthy per-pixel noise variance from the noise model; Pi_h = 1 / (var_h DT).
- **G.** The CNN noise probe gives V_probe, the CNN's output error variance with white input noise of std sqrt(var_h).
  - G = solve_gain(V_probe, Pi_h, lam, Sigma): the larger root of eq2(G, Pi_h) = V_probe.
  - If there is no real root, amendment A1 uses opt_gain, the G that minimises Eq. 2 at Pi_h.
- **ewma0.** The mean healthy tile EWMA (frames >= 5).

The numeric values are not stored in this repository: no precision-relay results were copied. They depend on the CNN seed.

## 0b. The ablation: calibrated residual threshold ('resid-thresh')

Same file, same `Relay` class and EWMA, but `thresh_vfun(R2, tau)`: V = R2 x EWMA / tau. Eq. 2 is replaced by a linear
map, so the weight becomes w = min(1, 2 tau / (EWMA + tau)): full trust while EWMA <= tau, falling above it.

- tau = the 99.5% quantile (TAU_Q = 0.995) of the healthy tile EWMA (frames >= 5), calibrated in the same `calibrate()`
  call.
- It is the follow-up's 'no Eq. 2' ablation.
- Per the request, the earlier follow-up found it tied with the relay. That result lives in precision-relay and is not
  in this repository, so it is quoted here, not verified.

## 2. Adapting the relay to a 2 x 2 box of four sensors: every choice

The original has one sensor stream and one reference prediction (the map). For four sensors:

1. **Structure: primary plus reference.** Sensor A (top-left; A's grid is the common frame, as in curiosity/box_edges)
   is the stream. The reference 'pred' is the median of B, C and D reprojected into A's grid. This keeps the original's
   two-stream form exactly: output = w x A + (1 - w) x median(B, C, D).
   - All four sensors are inputs. A symmetric four-way relay is not attempted: the original has no rule for it.
2. **Tile = one zone.** The relay is applied per zone of A's 8 x 8 grid, with one sample per zone and frame.
   - The original update weight formula is kept literally: a_n = 1 - (1 - 0.02)^64 = 0.726, '64 samples per tile-frame
     whatever the tile size'.
   - With one sample per tile the burst rule fires whenever the sample exceeds the clip (count > 25/64 x 1 = 0.39), so
     the winsorizing never acts. This is a consequence of keeping the original constants, not a change.
3. **No CNN.** The stream is A's raw first-target reading, so 'CNN' in the output equation is A's reading.
4. **DT = 1/15 s**, the VL53L5CX 8 x 8 frame period (sensors/vl53l5cx_params.yaml timing.frame_rate_hz_8x8). The
   original's 0.1 s was its camera's frame period. DT enters Pi and lam.
5. **Calibrated the same way, on healthy flat boards** (Study A's 10 boards, 30 calibration trials, own seeds;
   frames >= 5 for the EWMA statistics):
   - R2, lam and Sigma: an OU fit of e = truth - reference, as the original fits truth - map.
   - var_h: the mean reported (datasheet) sigma_A^2, as the original used its noise model's variance.
   - V_probe: A's own output error variance, mean (A - truth)^2. The original probed the CNN's output; here the stream is
     the raw sensor.
   - G: solve_gain, or opt_gain if there is no root (amendment A1, as in the original).
   - ewma0: the mean healthy EWMA.
   - tau: its 99.5% quantile.
6. **Missing data.**
   - When A or the reference is missing in a zone-frame, the EWMA is not updated.
   - If A is missing the output is the reference; if the reference is missing it is A; if both are missing there is no
     output.
   - The reference needs at least one of B, C, D (the median of whatever is valid).
7. **No validity output.** The relay outputs every zone it can (coverage), as in the original. There is no alarm-based
   withholding.
8. **The ablation** gets the identical adaptation with thresh_vfun(R2, tau).

## Other methods (same recordings, common random numbers)

- **median of four:** the median of A and the reprojected B, C, D that are valid.
- **box rule** (from curiosity/box_edges):
  - It uses the mean-difference rule with a causal trailing window of W = 5 frames (box_edges used non-overlapping
    blocks).
  - k is box_edges' frozen value for box25, W = 5: 3.0917.
  - If A is named faulty, the output is median(B, C, D); otherwise it is A. Its output therefore equals A alone unless A
    is flagged.
- **sensor A alone:** A's first target.

## Shared assumptions

- Comparisons are in A's grid with Study A2's sloped reprojection (normals from A's data and A2's data-derived edge flag),
  as in box_edges. A faulty A therefore also degrades the reprojection of the others. This is a limitation.
- Sensors, scenes and faults:
  - Study A's sensor model: dark, rho = 0, N = 2, 60 frames.
  - The box layout at 2.5 cm.
  - box_edges' fault models and added scenes (rotated step, table edge), with the faults applied after calibration.
