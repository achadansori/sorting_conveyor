# Sorting conveyor

A conveyor that inspects every item with a camera and pushes the defective ones off the belt. It is controlled by an open-source PLC board with an STM32F407. This repository holds the circuit boards, the FreeCAD model of the machine, the software in ROS 2 and a simulation in Gazebo.

![Items with a defect are pushed into the red bin](docs/images/sorting.gif)

*The simulation in Gazebo. The pusher moves three defective items into the red bin: two have the wrong label (orange) and one has a tilted label. The good items stay on the belt and end up in the green bin.*

**The machine has never been built.** Nothing has been bought, assembled or tested, and all results here come from simulation. There is no firmware for the STM32 yet, and there are no Gerber files.

## The machine

![The machine in FreeCAD](hardware/conveyor/png/cell.png)

| Part | Specification |
|---|---|
| Belt | 200 mm wide, 2.4 m between the rollers, 0.46 m/s at 50 Hz |
| Camera | Hikrobot MV-CS016-10GC, 1440 × 1080 pixels, 5 pixels per mm, two bar lights |
| Pusher | Airtac TCM20X150S cylinder, 150 mm stroke |
| Sensors | two Omron photo-eyes, Autonics encoder, reed switch on the pusher |
| Control | PLC board of this project with STM32F407VGT6, Orange Pi 5 Plus for the vision |
| Supply | 24 V with a protection board (fuses, surge protection, supercapacitors) |
| Safety | E-stop with safety relay and two contactors |

The components are drawn after real products. Their data sheets, the parts list and the wiring are in [hardware/conveyor](hardware/conveyor/README.md).

> The 220 VAC wiring is a proposal that nobody has checked. **A qualified electrician has to check it before anyone builds it.**

## Running the simulation

You need Ubuntu 24.04 with [ROS 2 Jazzy](https://docs.ros.org/en/jazzy/Installation/Ubuntu-Install-Debs.html). Install the other packages, including Gazebo Harmonic:

```bash
sudo apt install git python3-colcon-common-extensions python3-numpy python3-opencv python3-pyqt5 python3-pytest ros-jazzy-cv-bridge ros-jazzy-ros-base ros-jazzy-ros-gz
```

Download the repository (about 100 MB) and build it:

```bash
git clone --depth 1 https://github.com/achadansori/sorting_conveyor.git
cd sorting_conveyor/ros2_ws
source /opt/ros/jazzy/setup.bash
colcon build --symlink-install
```

Then start it:

```bash
source install/setup.bash
ros2 launch openplc_gazebo sorting_cell.launch.py
```

The conveyor starts by itself. Press Ctrl+C in the terminal to stop the simulation.

![Operator panel](docs/images/operator_panel.png)

*The operator panel. The camera picture shows the last inspection, here an item with a tilted label. The fields below show the terminals of the PLC board.*

| Option | Meaning |
|---|---|
| `belt_speed:=0.5` | belt speed in m/s, at most 0.5 (normally 0.25) |
| `ng_ratio:=0.5` | share of defective items (normally 0.3) |
| `seed:=1` | the same items in every run |
| `max_items:=30` | stop feeding after 30 items |
| `gui:=false panel:=false` | without the windows |

[docs/software.md](docs/software.md) lists all options and explains the program, the terminals and the alarms.

## Results

| Test | Result |
|---|---|
| 190 items in Gazebo, 5 runs with fixed seeds, at 0.25 and 0.5 m/s | all in the right bin |
| 38 unit tests of the PLC program and the inspection | all passed |
| 688 parts of the FreeCAD model | no collisions |
| YOLOv8n on 25 simulated pictures kept out of the training | mAP50 0.999, correct number of screws in 23 of 25 |

The sorting program inspects the items with OpenCV. The YOLOv8n model, which counts the screws, is not part of it yet. The details are in [docs/test-results.md](docs/test-results.md).

## What is where

| Folder | Contents |
|---|---|
| [hardware/controller](hardware/controller) | PLC board with STM32F407VGT6: netlist, layout, copper rules, parts list |
| [hardware/enclosure](hardware/enclosure) | printed enclosure of the PLC board for a DIN rail, STEP model of the board |
| [hardware/guard](hardware/guard) | 24 V protection board with supercapacitor backup |
| [hardware/panel](hardware/panel) | control box with PLC board, Orange Pi and protection board: wiring, drill templates, temperatures |
| [hardware/conveyor](hardware/conveyor) | the whole machine in FreeCAD, power panel, parts list, export to Gazebo |
| [ros2_ws/src](ros2_ws/src) | ROS 2 packages: `openplc_control` (PLC program, inspection, operator panel), `openplc_gazebo` (simulation), `openplc_msgs` |
| [vision](vision) | dataset and Google Colab notebook for YOLOv8n |
| [docs](docs) | [software](docs/software.md), [test results](docs/test-results.md), [rebuilding from scratch](docs/rebuilding.md) |

## Limitations

- **Only simulated items and light.** The inspection and the YOLOv8n model have never seen a real picture. Both have to be set up again with pictures from the real camera.
- **One sample product.** The items are electronic modules of 80 × 60 × 25 mm with four screws and a label. They are an example, not a real product.
- **No firmware.** In the simulation a ROS 2 node takes the place of the STM32, and ROS topics take the place of the link to the Orange Pi.
- **The boards are not ready to order.** Nobody has reviewed the circuits, and neither the EasyEDA project nor Gerber files are in the repository yet.
- **Proposed wiring.** The terminal list and the power panel are proposals, and there is no risk assessment for the machine.
- **Some dimensions are estimates.** They are marked (k) in the parts tables.

## Contributing

Two things would help most: a review of the circuits, and firmware for the STM32 that does what the PLC program does in the simulation. [CONTRIBUTING.md](CONTRIBUTING.md) explains how to test a change and lists more to do.

## Licence and data sources

The code, the models and the documents in this repository are under the [MIT licence](LICENSE), except for these:

- **3D models of the electronic parts** on the PLC board: they come from the EasyEDA library and belong to their authors. They are in `openplc_stm32_pcb.stpZ`, in the `.FCStd` files and in the Gazebo model of the control panel.
- **Detection model:** a YOLOv8n model trained with this dataset and [Ultralytics YOLOv8](https://github.com/ultralytics/ultralytics) falls under AGPL-3.0.

The dimensions of the components come from the data sheets listed in [hardware/conveyor](hardware/conveyor/README.md#where-the-dimensions-come-from). Product names belong to their owners; this project has no connection to them.
