# Software

The program of the machine runs in ROS 2 Jazzy. Gazebo stands in for the machine, and `board_io.py` stands in for the wires between the machine and the controller board. All signals use the terminal numbers of the real board, so the wiring and the logic can be tried before the board exists.

```
Gazebo -- sensors ------------> board_io ---- /board/inputs ---> plc_node -- /board/outputs --> board_io -- actuators --> Gazebo
Gazebo -- /camera/image_raw --> vision_node -- /vision/result --> plc_node
```

| Package | Contents |
|---|---|
| `openplc_msgs` | messages: inputs and outputs of the board, state of the PLC, result of the inspection |
| `openplc_control` | `plc_node` (PLC program), `vision_node` (inspection with OpenCV), `panel_node` (operator panel) |
| `openplc_gazebo` | world, models from FreeCAD, launch file, `board_io.py` (the wiring), `item_feeder.py` (puts items on the belt and keeps the score) |

**There is no firmware yet.** `plc_node` replaces the STM32. The logic is in [sorter_program.py](../ros2_ws/src/openplc_control/openplc_control/sorter_program.py), which does not use ROS on purpose, so that it can be written again as firmware or in Structured Text.

## Terminals

| Terminal | Function |
|---|---|
| DI1 (J8) | belt encoder, channel A, 10.1 counts per mm |
| DI2 | reed switch, pusher is back |
| DI3 | photo-eye, item in front of the camera |
| DI4 | photo-eye in the NG chute, proof that an NG item has left the belt |
| DI5 | START button (NO) |
| DI6 | STOP button (NC), also resets an alarm |
| DI7 | E-stop state from the safety relay, on = healthy |
| DI8 | PF signal of the 24 V protection board, on = 24 V present |
| DO1, DO2 (J10) | belt motor, pusher valve |
| DO3, DO4, DO5 | tower light: green = running, yellow = ready, red = alarm |
| DO6, DO7, DO8 | buzzer, OK lamp, NG lamp |
| TRIG, STB (J11) | camera trigger, the two bar lights (through a solid state relay) |
| K1 (J13) | machine enable. It releases the contactors of the motor. The program switches off the pusher valve, and at an E-stop the safety relay does that too |
| AO1 (J12) | belt speed, 0–10 V = 0–0.5 m/s |
| SBC LINK (J7) | result and heartbeat of the vision program; ROS topics in the simulation |

DI2 and DI8 follow the wiring of the [control box](../hardware/panel/README.md). The other terminals are a proposal. The wiring of the power panel is in [hardware/conveyor](../hardware/conveyor/README.md#power-panel-220-vac). To use other terminals, change the list at the top of `sorter_program.py`.

## PLC program

1. DI3 comes on: the camera is triggered and the encoder position of the item is stored.
2. The vision program answers OK or NG within 0.5 seconds.
3. When the item reaches the pusher, it only passes if the answer was OK. **No answer counts as NG**, so a fault cannot let a defective item through.
4. DI4 has to see every NG item within 1.5 seconds.

| Alarm | Cause | K1 | What to do |
|---|---|---|---|
| `ESTOP` | E-stop pressed | off | release the E-stop, press STOP, then START |
| `VISION_LOST` | no heartbeat from the vision program for 1.5 seconds | stays on | start the vision program, press STOP, then START |
| `PUSHER_JAM` | the pusher did not come back | off | free the pusher, press STOP, then START |
| `REJECT_FAILED` | DI4 did not see the NG item, or the chute is full | off | take the item off the belt, press STOP, then START |
| `POWER_LOST` | 24 V is gone (DI8 off) | off | restore the 24 V, take all items off the belt, press STOP, then START |

In Gazebo, right-click an item and choose **Remove** to take it off the belt. An NG item that stays on the belt runs into the OK bin and counts as sorted wrong.

## Inspection

`vision_node` cuts the item out of the picture, turns it straight and measures it. The rules are in [inspector.py](../ros2_ws/src/openplc_control/openplc_control/inspector.py):

| Defect | Rule |
|---|---|
| missing screw | one of the four corners has no dark screw head |
| missing label | less than half of the label area is coloured |
| wrong label | the label is not blue |
| tilted label | more than 6° between label and housing |
| scratch | more than 8 mm² of dark spots on the housing |

The feeder makes four of these defects at random: missing screw, wrong label, tilted label and scratch.

## Launch options

| Option | Default | Meaning |
|---|---|---|
| `belt_speed` | `0.25` | belt speed in m/s, at most 0.5 |
| `ng_ratio` | `0.3` | share of defective items, 0 to 1 |
| `max_items` | `0` | stop feeding after this many items, 0 = never |
| `seed` | `0` | the same number gives the same items, 0 = random |
| `autostart` | `true` | `false`: press START yourself |
| `gui`, `panel` | `true` | `false`: no Gazebo window / no operator panel |

## Topics and services

| Topic | Contents |
|---|---|
| `/board/inputs`, `/board/outputs` | terminals of the board |
| `/plc/status` | state, alarm and counters |
| `/vision/image` | camera picture with the findings drawn on it |
| `/sim/score` | bin in which every item really landed; exists only in the simulation |

The buttons of the operator panel also work from a terminal:

```bash
ros2 service call /panel/start std_srvs/srv/Trigger
```

```bash
ros2 service call /panel/stop std_srvs/srv/Trigger
```

```bash
ros2 service call /panel/estop std_srvs/srv/SetBool "{data: true}"
```

```bash
ros2 service call /panel/power std_srvs/srv/SetBool "{data: false}"
```

The last command cuts the 24 V of the machine; `true` switches it on again.

## Good to know

- The buzzer, the bar lights and the OK and NG lamps only show in the operator panel, not in the 3D view.
- With the Gazebo window open the simulation can be slower than real time, because the model is detailed. The sorting does not change, because all programs use the simulation clock.
- The reset button of Gazebo stops the simulation, because its camera keeps drawing the old items after a reset. Start the launch file again.
- The 3D view may stay white for a few seconds after the start. If it takes longer than 15 seconds, close it and start again.
- Red messages after Ctrl+C, such as `[gz-1]: process has died` or `cmdsim8.rb ... No such process`, come from Gazebo and are harmless.
- If the launch file was killed, Gazebo may still run in the background and disturb the next start. Check with `pgrep -af "gz sim"`.
