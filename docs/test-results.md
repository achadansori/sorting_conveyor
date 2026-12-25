# Test results

All numbers here come from simulation or calculation. No part of the machine exists yet. The tests were run on a laptop with a Ryzen 7 7730U and no separate GPU.

## Sorting in Gazebo

The complete program runs: feeder, camera, inspection with OpenCV, PLC program, pusher. A second program knows how every item was made and checks in which bin it lands. The seed is fixed, so every run can be repeated with the same items.

| Seed | Belt speed | Items | Defective | In the wrong bin | Defect named wrongly |
|---|---|---|---|---|---|
| 1 | 0.5 m/s | 30 | 10 | 0 | 0 |
| 2 | 0.25 m/s | 40 | 14 | 0 | 0 |
| 3 | 0.5 m/s | 40 | 17 | 0 | 0 |
| 4 | 0.25 m/s | 40 | 18 | 0 | 0 |
| 5 | 0.5 m/s | 40 | 8 | 0 | 0 |
| all | | 190 | 67 | 0 | 0 |

The 67 defects were 23 tilted labels, 17 scratches, 14 missing screws and 13 wrong labels. The share of defective items (`ng_ratio`) was 0.3 for seeds 1, 2 and 5, and 0.5 for seeds 3 and 4.

This is an easy test: the light never changes, there is one type of item, and the limits of the inspection were set with pictures from the same simulated camera. **It says nothing about real items under a real camera.**

To repeat the first run:

```bash
ros2 launch openplc_gazebo sorting_cell.launch.py gui:=false panel:=false seed:=1 belt_speed:=0.5 max_items:=30
```

## Unit tests

`colcon test --packages-select openplc_control` runs 38 tests, and all of them pass. They check the PLC program with a simulated belt (order of the items, no answer from the vision program, E-stop, 24 V lost, vision off, pusher stuck, chute full) and the inspection with six pictures of the simulated camera.

## Detection of the screws with YOLOv8n

Trained on 100 simulated pictures and tested on 25 others: mAP50 0.999, correct number of screws in 23 of 25 pictures. The sorting program does not use this model yet. Details and the two mistakes are in [vision/README.md](../vision/README.md#results).

## Machine in FreeCAD

| Check | Result |
|---|---|
| Machine, 688 parts in 240 components | no collisions; belt path, camera view and sensor beams are free |
| Controller board in its enclosure, 413 parts | no overlap, and the screws of all plugs can be reached |
| Control box | no overlap, and every plug has room |

The camera I/O cable is drawn through its plug (28 mm³), which the check reports as a note.

## Circuit boards

The scripts check the netlist of both boards, and `layout_guard.py` also checks the clearances and the copper of the protection board. On 23 December 2026 the design rule check of EasyEDA showed no errors for the protection board and two warnings for the controller board, both about the length of an Ethernet pair. The lettering of the protection board has been changed since then and has only been checked by the script.

## Calculated, not tested

[hardware/panel](../hardware/panel/README.md#backup-time-calculated) lists the calculated backup time and temperatures of the control box.
