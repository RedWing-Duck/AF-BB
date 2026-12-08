# PAUSED: Studies S, F and E (paused 2026-09-30, at the user's instruction)

Studies S (3 ToF + sonar witness), F (4 identical ToF) and E (equal sensor count) were built and dry-run but **never
pre-registered and never run**: no criteria file was committed to `criteria/`, no full run was started, and no fault
metric was ever printed or saved. The session's scope changed to Focus 1 (Study A, `agreed_scene/`). No further changes
are made to these studies until the user resumes them.

## What was built (all committed; last change 91ce0e4)

| file | what it holds |
|---|---|
| `usecases/multisensor.py` | shared code: settings (legacy room, desk-dark, desk-5klx, desk-dark-lowsonar, room-zone8), the legacy cheap-ToF sensing (premium.py's model, reproduced bit-exactly), the zone8 VL53L5CX-like zone model (footprint mean + datasheet noise and range limits), robot-relative glass / absorber / wet faults, the sonar model (nearest surface in a cone, temperature error, own faults), the generalised N-sensor arbiter (least-squares variances; 'worse than all' and 'worse than at least two' rules), zone-window estimators, votes, correlated triple collocation (`docs/ctc_reference.md`), witness-3d |
| `usecases/desk.py` | the desk scene (sensors 8 cm above a table, table edge, box, sliding mug, wall; overhang monitor; raised sonar mount) |
| `usecases/sonar_witness.py`, `four_tof.py`, `equal_count.py` | the three study runners and their calibrations |
| `harness/tests/test_multisensor.py` | 33 unit tests (all pass at 8bd4a4e) |
| `CLAUDE.md` ('Arbiter-4 with an exact copy of A') | the exact-copy derivation |
| `drafts/study_sfe/*.yaml` | the three criteria drafts, marked NOT pre-registered |
| `drafts/study_sfe/dry_calibration/` | the last dry calibrations (healthy data, seed 31) and their logs (peak memory, wall time) |
| `drafts/study_sfe/pilot_logs/` | the last pilot (288 cells, 50 trials each, smoke-test seeds): timing and consistency checks only (all passed) |

## Calibration findings (healthy data only; no fault metric was seen)

1. **Zone model.** The zone8 model reported the mean of the true range over each zone's footprint. For a thin nearby
   surface (the top of a box or mug) in front of a wall, the zone mean is dominated by the wall, while a sonar returns the
   nearest surface. The desk witness thresholds therefore came out at 0.71 of range (first witness, raised sonar) and 3.06
   of range (witness-3d), so neither witness arm would flag a desk glass pane.
2. **Variance floor.** Single-frame least-squares variances from a 16-zone quadrant are often negative and were floored at
   the frozen 1e-6 m^2; arbiter-4's two-of-three statistic divides by the second-smallest other variance, so its calibrated
   k4 came out at 13,000-44,000 in every zone8 setting (legacy: 4.6): the rule would practically never fire.
3. **Sonar placement.** With the sonar coaxial with the ToF head (8 cm, 5 deg down), its 30 deg cone reaches the tabletop
   0.23 m ahead, so the healthy reading is the table. A raised, tilted mount (10 cm, 12 deg up; the cone's lower edge first
   meets the table 1.91 m ahead) was adopted as primary, the coaxial mount kept as a sensitivity.
4. **Witness mismatch.** Even with the raised sonar, the sonar's first echo and the ToF zones' values disagree on healthy
   frames (point 1); with the low mount the thresholds were 0.19 (witness) and 0.19 (witness-3d) of range at 30 deg; in the
   room (legacy) 0.047 and 0.022.
5. Also found and fixed before pausing: the desk platform drove into obstacles at 3 cm/s (now 1 cm/s, obstacles >= 10 cm
   away); glass and absorber faults existed outside the fault window (now only inside it).

## Open decisions (made by the user on 2026-09-30, NOT implemented)

1. **Zone model:** replace the footprint mean with a direct-ToF multitarget model: each zone returns up to N targets
   (distinct surfaces in its footprint, each with datasheet noise), nearest first, targets closer than a merge distance
   reported as one; N, ordering and merge distance stated as assumptions (UM2884 not reachable), with a sensitivity at N = 1
   (nearest only); the footprint-mean model kept as a reported sensitivity. The witness compares the sonar with the
   nearest target among the zones in the cone. Recalibrate.
2. **Arbiter-4 variance floor:** floor each estimated variance at the datasheet-derived noise variance for its range (from
   the VL53L5CX parameter file, `sensors/vl53l5cx_params.yaml`); arbiter-3 stays frozen and unchanged; arbiter-4 with the
   old 1e-6 floor reported as a sensitivity arm; record how often single-frame estimates hit the floor in each setting.
3. Still open from the drafts: the sensitivity trial counts (300 vs 900) and the witness-3d parameters (robot height 15 cm
   above the table / 1.4 m in the room; monitor 0.65 m ahead; glass behind it at 0.9 m).

Study E's design as the user specified it (three 4-sensor designs on the same scenes, faults and seeds; E1: 2tof+2sonar
silent errors on optical common-mode faults <= 0.5 x 4tof with healthy false flags <= 4tof + 0.5%) is implemented in
`usecases/equal_count.py` and drafted in `drafts/study_sfe/equal_count.yaml`.

## How to resume

1. Implement the two decisions above in `usecases/multisensor.py` (zone model, variance floor) with unit tests; the
   multitarget zone model built for Study A (`agreed_scene/`) can be reused.
2. Re-run the dry calibrations (`python3 -m usecases.<study> --calibrate --dry`, at most 4 processes) and the pilot (50
   trials per cell, smoke-test seeds, timing and consistency checks only), and update the drafts' disclosure sections.
3. Send the drafts for approval; only then move them to `criteria/`, commit, calibrate for real and run.
