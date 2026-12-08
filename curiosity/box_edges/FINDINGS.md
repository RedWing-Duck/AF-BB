# Box edges: EXPLORATORY findings

**Exploratory side curiosity.** It is not part of AF-BB or Focus 1. There is no criteria file and no pass/fail; everything
here is descriptive. Study A / A2 code is imported read-only, and nothing in `agreed_scene/` was changed.

- Code: `box_edges.py` (simulation, rule and calibration of k) and `analyse.py` (tables).
- Counts: `results/*_counts.npy`. Every number below: `results/summary.json` and `results/tables.md`.
- Seeds: trial base 20266000 and calibration base 20266900, both confirmed unused in this repository.

**Question.** Can a 2 x 2 box of four VL53L5CX, using only which sensor pairs disagree, tell (a) an edge from a faulty
sensor, and (b) a vertical edge from a horizontal one? It is compared with Study A's row of three.

## Setup

- **Layouts.**
  - box: 2 x 2 at 2.5 cm, and at 1.5 cm, centre spacing. A top-left, B top-right, C bottom-left, D bottom-right.
  - row: Study A's row of three at 2.5 cm, A in the middle.
  - Both face forward. Dark, rho = 0, N = 2, 60 frames per scene.
  - Each sensor has a U(-1, 1) deg yaw and pitch misalignment and its own flat-wall calibration, done while healthy.
- **Scenes (18).**
  - Study A's 15: flat boards, step targets, vertical-axis angled boards, the desk.
  - The step target rotated 90 deg (top half near) at 50 and 100 cm.
  - A table edge: the desk's tabletop alone, seen from 8 cm above it, pitched 5 deg down, edge at 0.5 m.
- **Faults.** One sensor at a time, each sensor in turn, plus no fault, applied to all zones for the whole recording:
  - offset +5% of range;
  - noise x3 (extra N(0, 8 sigma^2));
  - stuck (every zone and frame reports the median of its first frame's readings);
  - dropout (no returns).
  - All fault cases are applied to the same healthy recording, so every comparison is paired.
- **Rule.** Per zone of A's grid, over non-overlapping windows of W = 1, 5 or 15 frames, first targets.
  - Every sensor is reprojected into A's grid with Study A2's sloped reprojection. The normals come from A's data, with
    A2's data-derived edge flag.
  - Each pair's z is the mean difference divided by the combined datasheet sigma of the mean.
  - A pair is evaluable with at least half the window's frames valid in both sensors.
  - The pair exceeds if |z| > k. k is set per layout and W at the 99th percentile of the zone-window maximum |z| on
    healthy flat boards (30 calibration trials, own seeds), then frozen.
- **Verdicts.**
  - Fault s: all evaluable pairs with s exceed (at least 2) and all evaluable pairs without s do not (at least 1).
  - Box vertical edge: some horizontally-offset pair (AB, CD) exceeds and neither vertically-offset pair (AC, BD) does.
    Horizontal edge: the reverse. The diagonal pairs are not used for orientation.
  - Row edge: some pair exceeds without the fault pattern.
  - Clear: no evaluable pair exceeds. Ambiguous: anything else.
- **Truth edges.** A zone of A's grid carries a vertical (horizontal) edge if any sensor's footprint has a jump of more
  than 5 cm between horizontally (vertically) neighbouring sub-rays, mapped into A's grid. A zone can be 'both'.

## Plain summary

1. **The box finds horizontal edges the row mostly misses.**
   - On the rotated steps and the table edge, the box flags 43 / 65 / 72% of horizontal-edge zone-windows at W = 1 / 5 /
     15, counting any non-fault disagreement. The row flags 13 / 24 / 31%.
   - The row is not blind to horizontal edges, because the sensors' pitch misalignments give it some vertical parallax.
     But it sees far less.
   - The box also finds vertical edges better: 43 / 67 / 75% on the step targets against 16 / 29 / 39%.
   - Its precision is higher too: 67-73% against 49-60%.
   - The box at 1.5 cm is a little less sensitive than at 2.5 cm.
2. **Orientation from pair patterns mostly works.** When the box names an orientation it is right 69-82% of the time
   overall: 72-91% on the step targets, 50-90% on the table edge.
   - But only 17-35% of edge zone-windows get an orientation, against 34-72% flagged at all. The rest are ambiguous: both horizontal and
     vertical pairs exceed, which is common at edge corners and where B or C's footprint straddles the edge differently.
   - Longer windows raise detection but not orientation. At W = 15 more zones become ambiguous.
3. **Edge vs faulty sensor.**
   - Offset +5%: almost never named at W = 1 (2.5%), named in 65-74% of non-edge zones at W = 5 and 88-95% at W = 15, for
     both layouts.
   - Stuck: named in 34-61%. The misses are zones where the stuck value happens to match the scene.
   - Noise x3: named in only 8-12% at every W. The rule tests the mean difference, which extra zero-mean noise barely
     moves.
   - Dropout: never named. The rule sees only disagreement, and a missing sensor has none.
   - **False blames are where box beats row.** With no fault, a healthy sensor is blamed in 0.1-0.4% of non-edge
     zone-windows for the box and 0.4-1.1% for the row. At edge zones it is 10-21% for the box and 22-41% for the row. An edge looks like
     'one sensor against the others' far more often with three sensors than with four.
   - Under a dropout the box blames a healthy sensor at 18-42% of edge zones: with D missing, three sensors behave like a
     row. The row then has only one pair left and blames no one.
4. **Window length W.** Larger W detects more edges and offsets. It also raises false blames at edges (box 10 -> 18%, row
   22 -> 41%) and the ambiguous share (box no-fault 1.9 -> 5.4%).
5. **Runtime.**
   - Calibrating k: 15 s (30 trials per layout, 3 layouts in parallel).
   - Main run: 252 s wall on 4 processes.
   - Per trial, all fault cases on the same recordings: box about 3.7 s for 17 cases x 18 scenes; row about 2.1 s for 13
     cases.

## Choices the numbers depend on

- **k.** The 1% false-flag calibration on flat boards gives k of about 3.09-3.14 (box) and 2.90-2.94 (row). Flat boards are
  the easiest scenes, so k is lenient for edges.
- **Evaluable pairs.** A pair needs at least half the window's frames; fault verdicts need at least 2 pairs with the
  sensor and at least 1 without.
- **Orientation.** At least one same-row pair exceeding is enough; the diagonals are ignored; the fault check comes first.
- **Truth edges.** The 5 cm sub-ray jump from any sensor's footprint. Zones flagged 'both' are reported separately.
- **Faults.**
  - Stuck as one value across the whole sensor.
  - Noise x3 with reported sigma unchanged, so the sensor does not report its own degradation.
  - Calibration done before the fault.
- **Reference grid.** A's grid for everything, with the sloped normals from A's data. When A itself is faulty the normals
  are degraded too: a stuck A is named least often, 36-40%.

## Limitations

- **Simulation.** Study A's assumptions: datasheet noise model, N = 2, an unverified 0.6 m merge distance, detection curve,
  independent frames, no crosstalk, dark lighting.
- **Static scenes only.** The slope normals and the data edge flag use 60-frame averages.
- **Faults.** Each fault is applied to a whole sensor for the whole recording, one sensor at a time. Partial-zone,
  intermittent and multiple faults were not tried.
- **Rule.**
  - The rule uses only mean differences, so it cannot see variance faults (noise) or missing data (dropout).
  - A practical system would add a validity check and a variance test.
- **Truth.** Truth edges come from simulation geometry.

---

# Tables (exploratory)

All numbers EXPLORATORY. Units: zone-windows in A's grid (8 x 8 zones x 60 / W windows per scene and trial), pooled over 100 trials; zone-windows with no evaluable pair excluded. Percentages.

## Frozen thresholds k (99th percentile of the zone-window max |z| on healthy flat boards, 30 calibration trials)

| layout | W = 1 | W = 5 | W = 15 |
|---|---|---|---|
| box25 | 3.088 | 3.092 | 3.135 |
| box15 | 3.101 | 3.099 | 3.145 |
| row25 | 2.897 | 2.898 | 2.941 |

## 1. Edge detection, no fault: precision and recall by true edge orientation

Detected = box: vertical or horizontal verdict ('oriented'), or any non-fault disagreement (vertical, horizontal or ambiguous: 'any'); row: 'edge'. Recall per true orientation (vertical only, horizontal only, both); precision = detected zone-windows with any true edge / all detected. The last two columns: recall of horizontal edges on the horizontal-edge scenes (rotated steps, table edge) and of vertical edges on the step targets.

| layout | detection | W | precision | recall vertical | recall horizontal | recall both | horizontal on steph + table edge | vertical on step_v |
|---|---|---|---|---|---|---|---|---|
| box25 | oriented | 1 | 69.7 | 21.6 | 27.2 | 14.3 | 27.6 | 28.2 |
| box25 | oriented | 5 | 62.7 | 24.1 | 34.5 | 18.3 | 34.7 | 30.2 |
| box25 | oriented | 15 | 54.7 | 20.4 | 26.8 | 19.7 | 26.0 | 22.1 |
| box25 | any | 1 | 71.5 | 34.3 | 42.4 | 35.0 | 43.3 | 43.5 |
| box25 | any | 5 | 70.1 | 53.4 | 64.1 | 49.5 | 65.3 | 66.8 |
| box25 | any | 15 | 67.4 | 63.0 | 70.6 | 60.3 | 71.9 | 75.1 |
| box15 | oriented | 1 | 69.6 | 18.7 | 23.7 | 14.8 | 22.7 | 23.3 |
| box15 | oriented | 5 | 62.6 | 22.1 | 23.0 | 16.9 | 23.8 | 27.6 |
| box15 | oriented | 15 | 54.8 | 19.8 | 17.4 | 15.4 | 18.5 | 22.7 |
| box15 | any | 1 | 72.1 | 30.2 | 37.8 | 33.9 | 36.2 | 36.2 |
| box15 | any | 5 | 73.0 | 47.9 | 58.1 | 50.0 | 57.5 | 57.8 |
| box15 | any | 15 | 71.9 | 58.1 | 68.4 | 58.6 | 68.5 | 67.6 |
| row25 | edge | 1 | 48.9 | 14.5 | 14.5 | 23.0 | 12.9 | 16.0 |
| row25 | edge | 5 | 57.1 | 26.8 | 25.4 | 38.7 | 23.8 | 29.4 |
| row25 | edge | 15 | 59.7 | 35.9 | 33.2 | 49.4 | 31.3 | 38.5 |

## 2. Orientation accuracy (box, no fault): of the zone-windows given an orientation, the share that is right

| layout | W | true vertical: called vertical | true horizontal: called horizontal | on step_v | on steph | on table edge |
|---|---|---|---|---|---|---|
| box25 | 1 | 78.4 | 73.3 | 79.6 | 82.7 | 62.7 |
| box25 | 5 | 81.6 | 75.9 | 84.9 | 89.6 | 62.1 |
| box25 | 15 | 76.4 | 68.6 | 85.1 | 90.5 | 49.9 |
| box15 | 1 | 70.4 | 80.2 | 72.6 | 72.4 | 89.9 |
| box15 | 5 | 75.4 | 78.7 | 78.3 | 77.6 | 81.0 |
| box15 | 15 | 69.1 | 74.2 | 74.0 | 75.2 | 63.3 |

## 3. Faults: faulty sensor correctly named, and a healthy sensor blamed (share of zone-windows)

Pooled over the faulty sensor (each sensor in turn) and all scenes; split by zones without / with a true edge. 'no fault' rows: any blame is false.

| layout | fault | W | named, no edge | named, edge | healthy blamed, no edge | healthy blamed, edge |
|---|---|---|---|---|---|---|
| box25 | none | 1 | - | - | 0.1 | 9.8 |
| box25 | none | 5 | - | - | 0.2 | 16.4 |
| box25 | none | 15 | - | - | 0.3 | 18.1 |
| box25 | offset | 1 | 2.5 | 5.8 | 0.1 | 7.8 |
| box25 | offset | 5 | 65.4 | 17.5 | 0.3 | 9.4 |
| box25 | offset | 15 | 90.0 | 18.3 | 0.3 | 7.2 |
| box25 | noise | 1 | 8.3 | 7.6 | 0.1 | 7.4 |
| box25 | noise | 5 | 8.3 | 6.5 | 0.2 | 11.7 |
| box25 | noise | 15 | 8.4 | 5.9 | 0.3 | 12.3 |
| box25 | stuck | 1 | 33.6 | 39.8 | 0.1 | 4.2 |
| box25 | stuck | 5 | 43.8 | 26.6 | 0.2 | 3.0 |
| box25 | stuck | 15 | 56.7 | 18.2 | 0.3 | 2.0 |
| box25 | dropout | 1 | 0.0 | 0.0 | 0.4 | 18.2 |
| box25 | dropout | 5 | 0.0 | 0.0 | 2.1 | 33.8 |
| box25 | dropout | 15 | 0.0 | 0.0 | 3.0 | 38.7 |
| box15 | none | 1 | - | - | 0.1 | 11.7 |
| box15 | none | 5 | - | - | 0.2 | 19.3 |
| box15 | none | 15 | - | - | 0.4 | 21.4 |
| box15 | offset | 1 | 2.4 | 6.2 | 0.1 | 8.6 |
| box15 | offset | 5 | 69.4 | 21.2 | 0.2 | 8.0 |
| box15 | offset | 15 | 95.1 | 21.5 | 0.1 | 6.0 |
| box15 | noise | 1 | 8.7 | 8.7 | 0.1 | 8.0 |
| box15 | noise | 5 | 8.8 | 7.8 | 0.2 | 12.8 |
| box15 | noise | 15 | 8.7 | 6.8 | 0.3 | 14.0 |
| box15 | stuck | 1 | 36.0 | 46.8 | 0.0 | 2.3 |
| box15 | stuck | 5 | 47.5 | 31.9 | 0.1 | 1.4 |
| box15 | stuck | 15 | 61.3 | 20.7 | 0.2 | 0.9 |
| box15 | dropout | 1 | 0.0 | 0.0 | 0.5 | 20.2 |
| box15 | dropout | 5 | 0.0 | 0.0 | 1.3 | 35.0 |
| box15 | dropout | 15 | 0.0 | 0.0 | 2.2 | 41.7 |
| row25 | none | 1 | - | - | 0.4 | 22.4 |
| row25 | none | 5 | - | - | 0.8 | 35.2 |
| row25 | none | 15 | - | - | 1.1 | 41.1 |
| row25 | offset | 1 | 6.4 | 13.9 | 0.5 | 14.1 |
| row25 | offset | 5 | 73.9 | 32.8 | 0.6 | 15.3 |
| row25 | offset | 15 | 88.5 | 32.3 | 0.3 | 12.1 |
| row25 | noise | 1 | 11.9 | 15.2 | 0.4 | 13.5 |
| row25 | noise | 5 | 12.1 | 16.2 | 0.7 | 21.2 |
| row25 | noise | 15 | 12.2 | 16.1 | 0.8 | 25.3 |
| row25 | stuck | 1 | 34.6 | 51.1 | 0.3 | 9.4 |
| row25 | stuck | 5 | 47.4 | 42.3 | 0.6 | 7.3 |
| row25 | stuck | 15 | 59.1 | 32.1 | 0.9 | 4.8 |
| row25 | dropout | 1 | 0.0 | 0.0 | 0.0 | 0.0 |
| row25 | dropout | 5 | 0.0 | 0.0 | 0.0 | 0.0 |
| row25 | dropout | 15 | 0.0 | 0.0 | 0.0 | 0.0 |

### Naming by faulty sensor (W = 5, all zones)

| layout | fault | sensor A | sensor B | sensor C | sensor D |
|---|---|---|---|---|---|
| box25 | offset | 63.4 | 61.3 | 60.6 | 58.0 |
| box25 | noise | 8.2 | 8.1 | 8.3 | 8.0 |
| box25 | stuck | 35.8 | 43.0 | 45.2 | 44.4 |
| box25 | dropout | 0.0 | 0.0 | 0.0 | 0.0 |
| box15 | offset | 67.2 | 65.3 | 64.5 | 63.0 |
| box15 | noise | 8.8 | 8.6 | 8.8 | 8.5 |
| box15 | stuck | 40.1 | 47.0 | 48.9 | 48.3 |
| box15 | dropout | 0.0 | 0.0 | 0.0 | 0.0 |
| row25 | offset | 70.7 | 70.9 | 70.3 | - |
| row25 | noise | 12.1 | 13.0 | 12.3 | - |
| row25 | stuck | 41.0 | 50.0 | 49.9 | - |
| row25 | dropout | 0.0 | 0.0 | 0.0 | - |

## 4. Verdict shares (all scenes, all zones): clear / fault / oriented or edge / ambiguous

| layout | case | W | clear | any fault verdict | vertical | horizontal | edge (row) | ambiguous |
|---|---|---|---|---|---|---|---|---|
| box25 | no fault | 1 | 93.8 | 1.0 | 1.5 | 1.7 | 0.0 | 1.9 |
| box25 | no fault | 5 | 90.2 | 1.8 | 2.0 | 2.3 | 0.0 | 3.6 |
| box25 | no fault | 15 | 88.5 | 2.0 | 2.0 | 2.1 | 0.0 | 5.4 |
| box25 | offset | 1 | 71.8 | 3.6 | 8.0 | 8.2 | 0.0 | 8.3 |
| box25 | offset | 5 | 7.6 | 62.0 | 9.4 | 9.2 | 0.0 | 11.8 |
| box25 | offset | 15 | 3.9 | 84.1 | 2.3 | 2.0 | 0.0 | 7.8 |
| box25 | noise | 1 | 72.4 | 9.0 | 6.0 | 6.2 | 0.0 | 6.4 |
| box25 | noise | 5 | 69.0 | 9.5 | 6.5 | 6.7 | 0.0 | 8.2 |
| box25 | noise | 15 | 67.5 | 9.6 | 6.4 | 6.6 | 0.0 | 9.9 |
| box25 | stuck | 1 | 54.3 | 34.7 | 2.8 | 2.9 | 0.0 | 5.3 |
| box25 | stuck | 5 | 34.6 | 42.6 | 5.2 | 5.2 | 0.0 | 12.4 |
| box25 | stuck | 15 | 21.9 | 53.4 | 4.7 | 4.7 | 0.0 | 15.2 |
| box25 | dropout | 1 | 94.7 | 2.1 | 0.8 | 0.9 | 0.0 | 1.5 |
| box25 | dropout | 5 | 89.8 | 5.1 | 1.2 | 1.0 | 0.0 | 2.9 |
| box25 | dropout | 15 | 87.4 | 6.4 | 1.1 | 0.9 | 0.0 | 4.2 |
| box15 | no fault | 1 | 94.5 | 1.1 | 1.1 | 1.5 | 0.0 | 1.7 |
| box15 | no fault | 5 | 91.4 | 2.0 | 1.5 | 1.7 | 0.0 | 3.4 |
| box15 | no fault | 15 | 89.7 | 2.3 | 1.4 | 1.6 | 0.0 | 5.0 |
| box15 | offset | 1 | 71.7 | 3.6 | 7.9 | 8.2 | 0.0 | 8.5 |
| box15 | offset | 5 | 5.1 | 65.9 | 8.6 | 8.6 | 0.0 | 11.8 |
| box15 | offset | 15 | 1.9 | 89.0 | 1.0 | 0.8 | 0.0 | 7.3 |
| box15 | noise | 1 | 72.1 | 9.5 | 5.8 | 6.1 | 0.0 | 6.4 |
| box15 | noise | 5 | 69.3 | 10.0 | 6.1 | 6.3 | 0.0 | 8.3 |
| box15 | noise | 15 | 68.1 | 10.1 | 6.0 | 6.1 | 0.0 | 9.7 |
| box15 | stuck | 1 | 52.3 | 37.2 | 2.5 | 2.5 | 0.0 | 5.4 |
| box15 | stuck | 5 | 32.5 | 46.3 | 4.7 | 4.7 | 0.0 | 11.8 |
| box15 | stuck | 15 | 19.7 | 57.9 | 4.1 | 4.0 | 0.0 | 14.4 |
| box15 | dropout | 1 | 95.1 | 2.3 | 0.5 | 0.8 | 0.0 | 1.2 |
| box15 | dropout | 5 | 91.2 | 4.4 | 0.9 | 0.9 | 0.0 | 2.6 |
| box15 | dropout | 15 | 88.7 | 5.8 | 0.8 | 0.9 | 0.0 | 3.8 |
| row25 | no fault | 1 | 95.4 | 2.2 | 0.0 | 0.0 | 2.5 | 0.0 |
| row25 | no fault | 5 | 92.7 | 3.5 | 0.0 | 0.0 | 3.8 | 0.0 |
| row25 | no fault | 15 | 91.1 | 4.2 | 0.0 | 0.0 | 4.7 | 0.0 |
| row25 | offset | 1 | 72.4 | 8.5 | 0.0 | 0.0 | 19.1 | 0.0 |
| row25 | offset | 5 | 7.7 | 72.4 | 0.0 | 0.0 | 19.9 | 0.0 |
| row25 | offset | 15 | 3.3 | 85.3 | 0.0 | 0.0 | 11.4 | 0.0 |
| row25 | noise | 1 | 73.1 | 13.6 | 0.0 | 0.0 | 13.4 | 0.0 |
| row25 | noise | 5 | 70.6 | 14.7 | 0.0 | 0.0 | 14.7 | 0.0 |
| row25 | noise | 15 | 69.3 | 15.2 | 0.0 | 0.0 | 15.5 | 0.0 |
| row25 | stuck | 1 | 53.3 | 36.9 | 0.0 | 0.0 | 9.7 | 0.0 |
| row25 | stuck | 5 | 33.8 | 48.1 | 0.0 | 0.0 | 18.1 | 0.0 |
| row25 | stuck | 15 | 21.2 | 58.2 | 0.0 | 0.0 | 20.7 | 0.0 |
| row25 | dropout | 1 | 96.4 | 0.0 | 0.0 | 0.0 | 3.6 | 0.0 |
| row25 | dropout | 5 | 92.6 | 0.0 | 0.0 | 0.0 | 7.4 | 0.0 |
| row25 | dropout | 15 | 90.5 | 0.0 | 0.0 | 0.0 | 9.5 | 0.0 |

## 5. Runtime

Calibration of k (30 trials per layout, 3 layouts in parallel): 15 s wall. Main run wall time 252 s on 4 processes (including calibration). CPU seconds per layout (100 trials, every fault case analysed on the same recordings): box25 369 s (3.7 s per trial, 17 cases x 18 scenes), box15 356 s (3.6 s per trial, 17 cases x 18 scenes), row25 211 s (2.1 s per trial, 13 cases x 18 scenes).

