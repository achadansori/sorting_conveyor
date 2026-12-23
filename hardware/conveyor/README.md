# Sorting conveyor: FreeCAD model

![The whole machine](png/cell.png)

A 2.4 m belt conveyor with a camera, a pneumatic pusher and two cabinets: the [control box](../panel/README.md) with the controller board, and a 220 VAC power panel. The Gazebo simulation in [`ros2_ws`](../../ros2_ws/src) is made from this model.

> Status: design. Nothing has been bought, assembled or tested yet.

| File | Contents |
|---|---|
| `conveyor_cell.FCStd` | the complete machine; every component is a group that can be moved |
| `conveyor_cell.py` | puts the machine together, looks for collisions and takes the pictures |
| `components.py` | the components: cylinder, sensors, camera, motor, contents of the panels, sample item |
| `panels.py` | contents and wiring of the two cabinets |
| `shapes.py` | small helpers for drawing |
| `export_gazebo.py` | makes the Gazebo models and `cell.yaml` from the FCStd file |
| `bom.csv` | parts list with search terms |

`conveyor_cell.py` overwrites `conveyor_cell.FCStd`, including changes made by hand. [docs/rebuilding.md](../../docs/rebuilding.md) explains how to run the scripts.

## Main dimensions

| Part | Value |
|---|---|
| Belt | 200 mm wide, 3 mm thick, 750 mm above the floor, 2400 mm between the rollers |
| Speed | 0.46 m/s at 50 Hz (gear ratio 10, roller ⌀60 mm) |
| Camera | lens 464 mm above the belt, sees 288 × 216 mm at 5 pixels per mm |
| Camera to pusher | 700 mm (photo-eye to pusher 665 mm) |
| Pusher | 150 mm stroke, 160 mm wide plate |
| NG chute | 40 mm downstream of the pusher, 35° slope |

The plate of the pusher is wider than the item and the chute sits a little downstream, because the belt keeps carrying the item while it is pushed. In the simulation it moved up to 110 mm along at 0.5 m/s.

![Pusher, chute and NG bin](png/reject.png)

## Where the dimensions come from

Values without a mark come from the data sheets. **(k)** marks an estimate or a value that could not be confirmed: measure the real part before you drill a hole for it.

| Component | Data used | Source |
|---|---|---|
| Cylinder Airtac TCM20X150S | bore 20 mm, 157 N at 0.5 MPa, 30–500 mm/s | [Airtac TCM](https://cdn.shopify.com/s/files/1/0714/2336/1327/files/airtac-tcl-tcm-ok199.pdf?v=1780229092) |
| Reed switch CMSG-020 | length 26.8 mm, 2 wires **(k)** | search result only |
| Valve 4V110-06 | 98 × 18 × 27 mm, 24 VDC | [data sheet](https://docs.rs-online.com/4af5/A700000013307346.pdf) |
| Filter regulator GFR200-08 | 47 × 62 × 161 mm, 40 µm | [dimensions](https://www.blpneumatic.com/filter-regulator/g-series-air-filter-regulator-product) |
| Speed controllers, silencer, valve HSV-08 | **(k)** | – |
| Photo-eye Omron E3Z-R81 | 10.8 × 20 × 31 mm, range 0.1–4 m, PNP | [Omron E3Z](https://assets.omron.com/m/326025743c37b967/original/E3Z-_-IL_-IO-Link-Photoelectric-Sensor-Datasheet.pdf) |
| Reflector E39-R1S | 40.3 × 59.9 × 7.5 mm; hole spacing 52 mm **(k)** | [Omron](https://www.ia.omron.com/products/family/433/dimension.html) |
| Encoder Autonics E40S6-1000-3-T-24 | ⌀40 mm, 6 mm shaft, 1000 pulses | [Autonics E40](https://res.cloudinary.com/iwh/image/upload/q_auto,g_center/assets/1/26/Autonics-E40-InstructionManual.pdf) |
| Camera Hikrobot MV-CS016-10GC | 29 × 29 × 42 mm, 1440 × 1080 pixels | [CS series](https://cdn.shopify.com/s/files/1/0630/8950/8583/files/MV-CS004-10GC.pdf) |
| Lens MVL-HF0828M-6MPE | 8 mm, ⌀33 × 34.5 mm | Hikrobot data sheet |
| Bar light MV-LLDS-H-200-30-W | 198 × 30 × 30 mm, 24 V 10.5 W | Hikrobot data sheet |
| Gearbox NMRV040, ratio 10 | housing and flange | [NMRV](https://docs.rs-online.com/2860/A700000007500407.pdf) |
| Motor 0.18 kW 63B14 | B14 flange; motor body **(k)** | [flange dimensions](https://inverterdrive.com/help-and-guidance/motor-dimensions-B5-and-B14) |
| Bearing UCF204 | 86 × 86 mm, hole spacing 64 mm | [NSK](https://www.nsk.com/engineering/products/bearing-units/flanged-ball-bearing-units/square-flanged-unit/ucf204d1-x-as3s.html) |
| Motor drive ATV12H018M2 | 0.18 kW, single phase 220 V | [Schneider](https://tlauk.net/document/43493/Altivar%2012_ATV12H018M2.pdf) |
| Contactor LC1D09BL | coil 24 VDC 2.4 W | [Schneider](https://cdn.yesss.co.uk/documents/2110699_03_LC1D09BL_Datasheet_3613104a988ad52d5bf91b81f311357e.pdf) |
| Safety relay XPSBAC14AP | terminals and function | [Schneider](https://www.se.com/be/en/product/XPSBAC14AP) |
| Power supply NDR-120-24 | 40 × 125.2 × 113.5 mm, 5 A | [Mean Well](https://www.meanwell.com/Upload/PDF/NDR-120/NDR-120-SPEC.PDF) |
| Tower light XVGB3SM | ⌀60 mm, 24 V, with buzzer | [Schneider](https://docs.rs-online.com/7589/A700000016198191.pdf) |
| E-stop XALK178E, push button box XALD213 | **(k)** | – |
| Circuit breakers, terminals, solid state relay | common DIN rail sizes **(k)** | – |

## Power panel, 220 VAC

![Inside of the power panel](png/panel_power.png)

> **A qualified electrician has to check and install this circuit.** It is a proposal that nobody has checked yet, and there is no risk assessment for the machine.

| Path | Circuit |
|---|---|
| Supply | X1 (L, N, PE) → Q1 2P C16 → F1 2P C6 → G1 24 V 5 A |
| Motor | Q1 → F2 2P C10 → KM1 → KM2 → U1 (ATV12) → shielded cable → motor |
| 24 V | G1 → F3 4 A control box, F4 2 A sensors and lamps, F5 1 A safety circuit, F6 spare |
| E-stop | 2 NC contacts to KS1; feedback Y1–Y2 through the NC contacts of KM1 and KM2 |
| KS1 13-14, 23-24 | coils of KM1 and KM2, in series with K1 (J13) of the controller board |
| KS1 33-34 | in series with DO2, so that the E-stop also cuts the valve of the pusher |
| KS1 43-44 | to DI7, so that the PLC knows the state of the E-stop |
| Camera light | STB → solid state relay K2 → bar lights (STB only carries 50 mA) |
| Speed | DO1 → LI1 (run), AO1 0–10 V → AI1 |

| Terminal X3 | Cable |
|---|---|
| S1.11, S1.12, S1.21, S1.22 | E-stop |
| +S, DI5, DI6 | START (NO) and STOP (NC) |
| +B1, -B1, DI1 | encoder |
| +B2, DI2 | reed switch of the pusher |
| +B3, -B3, DI3 | photo-eye at the camera |
| Y1+, Y1- | valve 4V110 |
| +B4, -B4, DI4 | photo-eye in the NG chute |
| E1+, E1-, E2+, E2- | the two bar lights |
| DO3–DO6, -P1 | tower light and buzzer |

Cables to the control box: 24 V 2 × 1.5 mm², DI 12 × 0.5, DO 12 × 0.5, AO 2 × 0.5 shielded, K1 2 × 0.75. The LAN cable and the I/O cable of the camera go straight to the control box.

## LAN cables in the control box

![Inside of the control box](png/panel_openplc.png)

The two LAN cables to the Orange Pi run behind the enclosure of the controller board and its own Ethernet cable runs below it, so that all terminal labels stay readable. The gap behind the enclosure is only 5 mm. Use **slim Cat6 cable, 28 AWG, ⌀3.8 mm**; a normal LAN cable (⌀6 mm) does not fit.

## Before you buy

- **The cables of the sensors are too short.** Photo-eyes, encoder and reed switch usually come with 2 m, but 2.4 to 3.6 m are needed. Choose the 5 m version or extend them with M12 connectors.
- `bom.csv` lists the main components and the cables. Count the screws and T-slot nuts again when you assemble the frame.
- The contents of the control box have their own list: [`../panel/bom.csv`](../panel/bom.csv).
