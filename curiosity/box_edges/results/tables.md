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

