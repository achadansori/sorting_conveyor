# 24 V protection board

![Copper of both sides](build/layout.png)

Fuses, surge protection and a supercapacitor backup for the [controller board](../controller/README.md) and the Orange Pi next to it. 100 × 100 mm, 2 layers, 1.6 mm thick, 1 oz copper, 42 parts.

> Status: design. It has never been ordered, built or tested, and there are no Gerber files yet.

The circuit is in [protection_circuit.svg](../panel/protection_circuit.svg).

## Terminals, from left to right

| Terminal | Pins | Function |
|---|---|---|
| J2 | PLC+, 0V, PE | supply of the controller board, held by the supercapacitors |
| J4 | PF, 0V | tells DI8 of the controller that the 24 V is there |
| J3 | FLD+, 0V | sensors and actuators, not held by the supercapacitors |
| J1 | IN+, 0V, PE | 24 V from the circuit breaker |

## Before you order the board

Print the layout at 1:1 and lay the parts you bought on it. Dimensions differ between makers:

| Part | Lead spacing | Body |
|---|---|---|
| Supercapacitors C2–C13 | 7.5 mm | ⌀16 mm |
| Fuse holder BLX-A | 22.3 mm | 28.8 × 10.4 mm |
| R1, 33 Ω 20 W | 64 mm | 60 × 12.5 mm |
| D1, 5KP30A | 14 mm | ⌀9 mm |
| SW1, MTS-102 | 4.7 mm | 13 × 7 mm |
| C1, 470 µF 63 V | 5 mm | ⌀13 mm |

## Soldering order

1. R4–R15 (size 1206) on the **solder side**, between the two leads of each supercapacitor.
2. R2, D3, D1, GDT1, RV1–RV3. The cathode bands of D1 and D3 follow the lines on the board.
3. D2, terminals, fuse holders, SW1, C1.
4. R1, about 5 mm above the board, because it gets hot while the capacitors charge.
5. The supercapacitors last, and **empty**. The plus sign is on the board. From here on the board stores energy.

## First test

1. Without fuses and supercapacitors, check the contacts of SW1. In position CHARGE it connects R1 to D3, in position DRAIN it connects R1 to 0V. If it is the other way round, turn the switch or the label before you go on.
2. Insert F1 and F3 and connect a 24 V supply limited to 0.5 A. FLD+, PLC+ and PF have to carry 24 V.
3. Insert the supercapacitors and F2 and charge to 24 V. Measure every cell: about 2.0 V, never more than 2.5 V.
4. Drain the board, wait 5 minutes and measure 0 V before you touch it.

## Files

| File | Contents |
|---|---|
| `design_guard.py` | netlist with LCSC codes → `build/design.json`, `build/bom.csv` |
| `layout_guard.py` | positions, copper, vias, texts and the checks → `build/layout.json`, `build/layout.png`; needs matplotlib and shapely |
| `easyeda_guard.js` | draws `layout.json` on a board in EasyEDA Pro |

The FreeCAD model in [`../panel`](../panel/README.md) reads the positions of the parts from `build/layout.json`.
