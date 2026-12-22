# Controller board

![The board in FreeCAD](../enclosure/png/pcb_3d.png)

A PLC board for 24 V machines, built around an STM32F407VGT6. It has isolated inputs and outputs, analog channels, fieldbus ports, Ethernet and a link to a small Linux computer that does the vision.

> Status: the board is placed and routed, but there are no Gerber files and there is no firmware. It has never been ordered, built or tested, and nobody else has reviewed the circuit.

| | |
|---|---|
| Board | 200 × 107 mm, 4 layers, 413 parts |
| Controller | STM32F407VGT6 with an 8 MHz crystal, the same chip as on the STM32F4 Discovery board |
| Supply | 24 V with fuse, TVS diode, choke and reverse polarity protection; 5 V 5 A converter (TPS54560) |
| Memory and clock | FRAM 64 kbit, real-time clock with a CR2032 battery |
| Supervision | watchdog, board temperature sensor, 21 LEDs |
| Buttons | RESET, BOOT0, USER |

## Connectors

| Connector | Signals |
|---|---|
| J1 | 24 V supply and PE |
| J2 | 5 V for the Linux computer; the STM32 can switch it off and on |
| J3 | SWD, for programming the STM32 |
| J4 | expansion header |
| J5 | Ethernet (W5500) |
| J6 | USB-C for programming and debugging (CH340C) |
| J7 | link to the Linux computer: UART, heartbeat, shutdown, remote flashing |
| J8 | 8 isolated 24 V inputs, PNP or NPN depending on the COM terminal; DI1 to DI4 are fast |
| J9 | separate 24 V supply for the outputs |
| J10 | 8 isolated 24 V outputs, 0.5 A each, with current limit (TPS4H160B) |
| J11 | camera trigger and strobe, 50 mA, switched to 0 V |
| J12 | 4 analog inputs, 0–10 V or 4–20 mA by jumper, and 2 analog outputs, 0–10 V |
| J13 | relay contact for the machine enable, 30 VDC at most |
| J14 | 2 isolated RS485 ports (Modbus RTU) |
| J15 | isolated CAN |

[docs/software.md](../../docs/software.md#terminals) shows what the conveyor connects to each terminal.

## Files

The netlist, the floor plan and the copper rules are Python scripts. The JavaScript files draw them in EasyEDA Pro.

| File | Contents |
|---|---|
| `design.py` | netlist and its checks → `build/design.json`, `build/bom.csv` |
| `layout.py` | outline, position of the connectors, zones for the other parts → `build/layout.json` |
| `route.py` | isolated areas, copper planes, track classes → `build/route.json` |
| `easyeda_place.js` | draws the schematic, one page per function |
| `easyeda_layout.js` | places the parts inside their zones by simulated annealing |
| `easyeda_route.js` | checks the isolation, makes the planes, routes the board and verifies the result |

To change the circuit, edit `design.py` and run the three Python scripts again. They only need Python 3:

```bash
python3 design.py
python3 layout.py
python3 route.py
```

The JavaScript files run in the browser console of the EasyEDA Pro editor and use its extension API. They were written for this one board and need care: run them in a copy of a project. The EasyEDA project itself is not in this repository yet. What is here is its STEP export, [`openplc_stm32_pcb.stpZ`](../enclosure).
