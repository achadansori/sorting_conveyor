# Contributing

Questions, bug reports and ideas are welcome in the Issues. Small changes can go straight into a pull request. For a large change, please open an issue first so that we can discuss the direction.

## What would help most

- **A second look at the circuits.** Nobody has reviewed the [controller board](hardware/controller/README.md) and the [24 V protection board](hardware/guard/README.md) yet. The [220 VAC power panel](hardware/conveyor/README.md#power-panel-220-vac) needs the opinion of a qualified electrician.
- **Firmware for the STM32F407.** The PLC program only runs in ROS 2 so far. [sorter_program.py](ros2_ws/src/openplc_control/openplc_control/sorter_program.py) does not depend on ROS and can serve as the template. The control box also needs the behaviour listed in [hardware/panel](hardware/panel/README.md#what-the-software-has-to-do-not-written-yet).
- **Real pictures.** The YOLOv8n model has only seen pictures from Gazebo. Wanted: electronic modules with screws, seen from above by a conveyor camera, with permission to publish them.
- **Real dimensions.** Values marked (k) in [hardware/conveyor](hardware/conveyor/README.md#where-the-dimensions-come-from) are estimates. If you own one of these parts, measure it.

## Testing a change

Build the workspace and run the tests. They try the PLC program with a simulated belt, including the faults (E-stop, 24 V lost, vision off, pusher stuck, chute full), and the inspection with pictures from the simulated camera:

```bash
cd ros2_ws
source /opt/ros/jazzy/setup.bash
colcon build --symlink-install
source install/setup.bash
colcon test --packages-select openplc_control
colcon test-result --verbose
```

Then run the simulation without a window. The same seed always gives the same items:

```bash
ros2 launch openplc_gazebo sorting_cell.launch.py gui:=false panel:=false seed:=1 belt_speed:=0.5 max_items:=30
```

The log shows in which bin every item lands. All 30 items have to be sorted correctly; a wrong one is marked with `WRONG`. Stop the simulation with Ctrl+C after the last item.

If you changed the machine in FreeCAD, `conveyor_cell.py` has to report no collisions. The steps are in [docs/rebuilding.md](docs/rebuilding.md#2-machine).

## Code style

- Everything in the repository is in English: code, comments, documents and the operator panel.
- Python lines have at most 99 characters, and `flake8 --max-line-length 99 --select E,F,W --ignore W503,W504` gives no warnings.
- Values from data sheets have a source. Estimates are marked (k).
- `hardware/conveyor/export_gazebo.py` makes the files in `ros2_ws/src/openplc_gazebo/models`. Change the FreeCAD model, not the `.obj` files.
