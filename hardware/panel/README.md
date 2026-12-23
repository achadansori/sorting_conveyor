# Control box: OpenPLC board, Orange Pi 5 Plus and 24 V protection

![The box with the door open](png/open.png)

A steel box of 300 × 400 × 200 mm. Only 24 VDC goes in; the 220 VAC power supply stays outside, in the [power panel](../conveyor/README.md#power-panel-220-vac) of the conveyor.

> Status: design. Nothing has been printed, assembled or tested, and the box is not a certified product.

| File | Contents |
|---|---|
| `openplc_panel.FCStd` | the complete box in FreeCAD |
| `stl/` | printed parts `opi_base`, `opi_cover` and `guard_cover`, already in printing position. The enclosure of the controller board is in [`../enclosure`](../enclosure/README.md) |
| `step/plate.step`, `template/plate.dxf` | mounting plate, for a laser cutting service |
| `template/*.pdf` | drill templates at 1:1: plate on A3, bottom of the box on A4 |
| `protection_circuit.svg`, `wiring_diagram.svg` | circuit of the protection board and wiring of the box |
| `bom.csv` | parts list with search terms |

![Wiring of the box](wiring_diagram.png)

## Protection

| Fault | Protection |
|---|---|
| Surge on the 24 V cable | varistors and gas discharge tube to PE, then TVS diode 5KP30A, then TVS diode on the controller board |
| Short circuit | 6 A circuit breaker, main fuse F1, separate fuse F3 for the field side, so that a shorted output does not switch off the PLC |
| Reversed polarity | D1 conducts and blows F1 |
| 24 V fails | 12 supercapacitors keep the controller board and the Orange Pi running, while the field outputs lose their supply at once |
| Linux hangs | the controller board watches a heartbeat and can switch the 5 V of the Orange Pi off and on |
| Heat | chip → aluminium block → plate → bars → rear wall, without a fan |
| Dust and water | box with gasket, cable glands, capped panel connectors, vent with membrane |
| Vibration | all boards are screwed down, the plugs of the Orange Pi are tied to its case |
| Electrical noise | metal box connected to PE, isolated inputs, cable shields clamped next to the glands |

An emergency stop needs its own safety relay. It must not depend on the STM32 or on Linux.

![Circuit of the protection board](protection_circuit.png)

## Backup time (calculated)

| Load | New supercapacitors | Old ones (70 % capacity, twice the ESR) |
|---|---|---|
| 20 W, everything at full load | 22 s | 15 s |
| 14 W | 33 s | 22 s |
| 8 W | 58 s | 40 s |

The first charge to 95 % takes about 3.5 minutes. Each cell works at 2.0 V; its limit is 2.7 V.

## Temperature (calculated)

At 40 °C outside, with a plate painted matt black and both aluminium bars. The heat transfer coefficients may be off by about 30 %.

| Load | Air in the box | RK3588 chip |
|---|---|---|
| Full load, chip 11 W | 48 °C | 78 °C |
| Normal vision work, chip 6 W | 45 °C | 61 °C |

With a bare plate and no bars the chip reaches 94 °C. With the steel plate that comes with such a box it reaches 117 °C, so **the plate has to be aluminium**. `python3 thermal.py` prints more cases.

## Cable from J7 to the 40-pin header of the Orange Pi

| J7 | Function | Orange Pi |
|---|---|---|
| 1 | GND | pin 6 |
| 3 | data to the Orange Pi | pin 10 (UART6 RX) |
| 4 | data from the Orange Pi | pin 8 (UART6 TX) |
| 5 | heartbeat from the Orange Pi | pin 11 |
| 6 | shutdown request | pin 13 |
| 7, 8, 9 | **leave open** | |

Pins 7 (NRST) and 8 (BOOT) stay open because an Orange Pi without power could pull NRST to 0 V and reset the PLC. Pin 9 (+5 V) stays open so that power only enters through USB-C. Switch UART6 on with `orangepi-config` (`uart6-m1`).

## What the software has to do (not written yet)

1. DI8 (PF) is off for more than 2 seconds: the STM32 asks for a shutdown, the Orange Pi closes its programs and runs `poweroff`.
2. The heartbeat stops, or 12 seconds have passed: the STM32 switches off the 5 V of the Orange Pi. Before that it sets its TX and shutdown pins low or to high impedance, so that no current flows into the chip without supply.
3. The 24 V returns: wait 5 seconds, then switch the 5 V of the Orange Pi on.
4. Linux: read-only root file system, logs on a separate partition, watchdog of the RK3588 active.
5. Vision is off or late: the PLC treats the item as NG.

COM B has to be connected to 0 V (PNP sensors on DI5 to DI7), otherwise DI8 cannot read PF.

## Assembly

1. **Measure first:** the studs and the gap behind the plate of your box, the mounting holes of the Orange Pi, and the height of its chip above the board. If they differ, change the numbers at the top of `panel.py`.
2. Drill the bottom of the box and the plate. Paint the plate matt black, except under the block, the bars and the PE screw.
3. Screw the block (from behind) and the two bars (from the front) to the plate with thermal paste. Stick a 3 mm thermal pad to the back of each bar.
4. Mount the DIN rail, the spacers of the protection board (M3 × 6 from behind, not longer) and the base of the Orange Pi (two M3 × 10). Put an insulating sheet on the plate under the Orange Pi.
5. Stick a 1.5 mm thermal pad to the block, insert the M3 nuts from below the base and mount the Orange Pi **upside down** with four M3 × 20. Tighten them in turns, a little at a time.
6. Connect all cables, tie down the plugs and fit the cover (M3 × 40).
7. Connect PE to the M6 stud of the box, the plate and the door. The resistance between them has to be below 0.1 Ω.

The HDMI port cannot be used once the Orange Pi is mounted, because the plug would hit the plate. Set the system up on the bench first and use SSH afterwards.

**Before you work on the box:** switch off the circuit breaker, move SW1 to DRAIN and wait 5 minutes. The supercapacitors store about 580 J, enough to melt the tip of a screwdriver.

## Tests before it goes into a factory

1. Supply limited to 0.5 A, without the Orange Pi: check the 24 V, the 5 V and the direction in which the supercapacitors charge.
2. Cut the 24 V at full load and note how long the 5 V lasts. Repeat this at least 100 times; the system has to boot every time.
3. Run at full load for 72 hours at the highest temperature the box will see, and log the chip temperature.
4. Switch motors, inverters and contactors nearby while watching the communication for errors.
5. Spray water on the empty box with its glands before the electronics go in.

## Scripts

| Script | What it does |
|---|---|
| `panel.py` | plate, box and printed parts; the dimensions are at the top |
| `check_panel.py` | looks for overlaps between the parts and checks that every plug has room |
| `thermal.py` | temperature estimate |
| `drawings.py` | circuit, wiring diagram and drill templates |
| `assemble_panel.py` | puts everything into `openplc_panel.FCStd` and takes the pictures |

[docs/rebuilding.md](../../docs/rebuilding.md) explains how to run them. The data of the Orange Pi comes from its [official wiki](http://www.orangepi.org/orangepiwiki/index.php/Orange_Pi_5_Plus). The positions of its mounting holes were measured on the official photos, and the heights of its parts are estimates.
