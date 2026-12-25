# Rebuilding from scratch

All results are already in the repository, so start with the part that you change. If only the software changes, you do not need FreeCAD.

Run all commands from the main folder of the repository.

## 1. Circuit boards

These scripts only need Python 3. `layout_guard.py` also needs matplotlib and shapely.

```bash
python3 hardware/controller/design.py        # netlist, checks and parts list of the controller board
python3 hardware/controller/layout.py        # positions and zones
python3 hardware/controller/route.py         # isolated areas and copper
python3 hardware/guard/design_guard.py       # netlist of the 24 V protection board
python3 hardware/guard/layout_guard.py       # its layout and the checks
```

The `easyeda_*.js` files next to them draw the results in EasyEDA Pro, see [hardware/controller](../hardware/controller/README.md#files).

## 2. Machine

This needs FreeCAD (tried with version 26.3) and the DejaVu fonts. `run_freecad.sh` runs a script without a window. If the commands `freecad` and `freecadcmd` are not in your PATH, set the variable `FREECAD` to the AppImage:

```bash
export FREECAD=~/Downloads/FreeCAD.AppImage
```

Each script uses the results of the one before it:

```bash
hardware/run_freecad.sh hardware/enclosure/enclosure.py          # enclosure of the controller board
hardware/run_freecad.sh hardware/panel/panel.py                  # control box
hardware/run_freecad.sh hardware/conveyor/conveyor_cell.py       # the whole machine, checks and pictures
hardware/run_freecad.sh hardware/conveyor/export_gazebo.py       # models for the simulation
```

You can ignore messages such as `No valid GL context found!`.

Then build the ROS 2 workspace again. The export also writes the distance from the photo-eye to the pusher to `config/cell.yaml`, so the PLC program adapts by itself.

The machine can also be changed by hand: open `hardware/conveyor/conveyor_cell.FCStd` in FreeCAD, save it, and run only `export_gazebo.py`. `conveyor_cell.py` would overwrite the changes. Do not edit the files in `ros2_ws/src/openplc_gazebo/models`; the export replaces them.

## 3. Detailed model of the control box

`hardware/panel/openplc_panel.FCStd` holds every part of the controller board. It is only needed again when the board or the box changes. The first command takes about 3 minutes and 3 GB of memory:

```bash
hardware/run_freecad.sh hardware/enclosure/pcb_to_freecad.py     # board with one object per part
hardware/run_freecad.sh hardware/enclosure/check.py              # collisions, a quarter of the parts
hardware/run_freecad.sh hardware/enclosure/assemble.py           # board and enclosure
hardware/run_freecad.sh hardware/panel/check_panel.py            # overlaps in the box
hardware/run_freecad.sh hardware/panel/assemble_panel.py         # the complete box
python3 hardware/panel/drawings.py                               # circuit, wiring, drill templates
python3 hardware/panel/thermal.py                                # temperatures
```

`check.py` checks one quarter of the parts per run. Choose the quarter with `CHECK=0` to `CHECK=3`.

`drawings.py` needs matplotlib, and `thermal.py` needs numpy and scipy.

The first and the third command write `openplc_pcb.FCStd` and `openplc_assembly.FCStd`. They are about 50 MB each and hold the same board as `openplc_panel.FCStd`, so they are not in the repository.

## 4. Detection model

See [vision/README.md](../vision/README.md#training-again).

## 5. Tests

See [CONTRIBUTING.md](../CONTRIBUTING.md#testing-a-change).
