#!/usr/bin/env python3
"""The wires between the machine in Gazebo and the terminals of the OpenPLC Vision Controller.

Sensors and push buttons -> /board/inputs, one message = one PLC scan, 100 Hz of simulated time,
                            paced by the encoder
/board/outputs           -> motor drive, solenoid valve, camera trigger, tower light

The push buttons are services: /panel/start, /panel/stop (std_srvs/Trigger) and /panel/estop
(std_srvs/SetBool). /panel/power (std_srvs/SetBool) takes the 24 V away from sensors, valve and
contactors; the PLC then runs on its supercaps.
"""
import math
from collections import deque

from nav_msgs.msg import Odometry
from openplc_control.run import run
from openplc_msgs.msg import BoardInputs, BoardOutputs, SorterStatus
from rclpy.node import Node
from ros_gz_interfaces.msg import Entity, MaterialColor
from sensor_msgs.msg import JointState, LaserScan
from std_msgs.msg import Bool, Float64
from std_srvs.srv import SetBool, Trigger

# output of the board: visual in Gazebo, colour
LAMPS = {
    2: ("lamp_green", (0.05, 0.9, 0.2)),
    3: ("lamp_yellow", (1.0, 0.75, 0.05)),
    4: ("lamp_red", (1.0, 0.05, 0.05)),
}
BUTTON_TIME = 0.3   # s a push button stays pressed
VALVE_DELAY = 0.05  # s, solenoid valve 4V110


class BoardIo(Node):
    def __init__(self):
        super().__init__("board_io")
        self.counts_per_metre = 1000 * self.declare_parameter("counts_per_mm", 10.105).value
        self.speed_at_10v = self.declare_parameter("belt_speed_at_10v", 0.5).value     # m/s
        self.stroke = self.declare_parameter("pusher_stroke", 0.15).value              # m
        self.autostart = self.declare_parameter("autostart", True).value
        self.item_at_camera = self.ng_confirm = False
        self.pusher_home = True
        self.estop, self.power = False, True
        self.now = 0.0
        # encoder: true position of the belt, counter of the board
        self.position = self.count = 0
        # state of the valve, (time, coil) still to come
        self.air, self.valve = False, deque()
        self.pressed_until = {"start": 0.0, "stop": 0.0}
        self.out = BoardOutputs()
        self.lamps = {}

        self.inputs = self.create_publisher(BoardInputs, "/board/inputs", 10)
        self.belt = self.create_publisher(Float64, "/sim/belt/cmd_vel", 10)
        self.pusher = self.create_publisher(Float64, "/sim/pusher/cmd_pos", 10)
        self.trigger = self.create_publisher(Bool, "/camera/trigger", 10)
        self.colour = self.create_publisher(MaterialColor, "/sim/material_color", 10)
        self.create_subscription(
            LaserScan, "/sim/photo_eye/part_at_camera", self.on_item_at_camera, 10
        )
        self.create_subscription(LaserScan, "/sim/photo_eye/ng_confirm", self.on_ng_confirm, 10)
        self.create_subscription(JointState, "/sim/pusher/joint_state", self.on_pusher, 10)
        self.create_subscription(Odometry, "/sim/belt/odometry", self.on_encoder, 10)
        self.create_subscription(BoardOutputs, "/board/outputs", self.on_outputs, 10)
        self.create_service(Trigger, "/panel/start", lambda q, r: self.press("start", r))
        self.create_service(Trigger, "/panel/stop", lambda q, r: self.press("stop", r))
        self.create_service(SetBool, "/panel/estop", self.press_estop)
        self.create_service(SetBool, "/panel/power", self.switch_power)
        self.create_subscription(SorterStatus, "/plc/status", self.on_status, 10)

    # ---- sensors
    # The beam of a photo-eye ends at its reflector. A measured range means that it is blocked.
    def on_item_at_camera(self, m):
        self.item_at_camera = math.isfinite(m.ranges[0])

    def on_ng_confirm(self, m):
        self.ng_confirm = math.isfinite(m.ranges[0])

    def on_pusher(self, m):
        self.pusher_home = m.position[m.name.index("pusher")] < 0.005

    def on_encoder(self, m):
        self.now = m.header.stamp.sec + m.header.stamp.nanosec * 1e-9
        position = round(m.pose.pose.position.x * self.counts_per_metre)
        self.count += (position - self.position) * self.power
        self.position = position
        i = BoardInputs(stamp=m.header.stamp, encoder=(self.count + 2 ** 31) % 2 ** 32 - 2 ** 31)
        signals = (
            self.count % 2 == 1,
            self.pusher_home,
            self.item_at_camera,
            self.ng_confirm,
            self.now < self.pressed_until["start"],
            not self.now < self.pressed_until["stop"],
            not self.estop,
            True,
        )
        i.din = [s and self.power for s in signals]
        self.inputs.publish(i)

    # ---- actuators
    def on_outputs(self, m):
        if m.trigger and not self.out.trigger:
            self.trigger.publish(Bool(data=True))
        self.out = m
        # the safety relay cuts motor and valve without the PLC
        safe = m.relay and not self.estop and self.power
        speed = m.aout[0] / 10 * self.speed_at_10v if safe and m.dout[0] else 0.0
        self.belt.publish(Float64(data=speed))
        now = m.stamp.sec + m.stamp.nanosec * 1e-9
        self.valve.append((now + VALVE_DELAY, safe and m.dout[1]))
        while self.valve[0][0] <= now:
            self.air = self.valve.popleft()[1]
        self.pusher.publish(Float64(data=self.stroke if self.air else 0.0))
        for k, (name, rgb) in LAMPS.items():
            on = m.dout[k] and self.power
            if self.lamps.get(name) != on:
                self.lamps[name] = on
                self.paint(name, rgb, on)

    def paint(self, name, rgb, on):
        c = MaterialColor(entity=Entity(name=name, type=Entity.VISUAL))
        shade, glow = (1.0, 0.9) if on else (0.25, 0.0)
        for field, k in ((c.ambient, shade), (c.diffuse, shade), (c.emissive, glow)):
            field.r, field.g, field.b, field.a = *(k * v for v in rgb), 1.0
        c.specular.a = 1.0
        self.colour.publish(c)

    # ---- push buttons
    def press(self, name, response):
        self.pressed_until[name] = self.now + BUTTON_TIME
        response.success = True
        return response

    def press_estop(self, request, response):
        self.estop = request.data
        response.success = True
        return response

    def switch_power(self, request, response):
        self.power = request.data
        response.success = True
        return response

    def on_status(self, m):
        """Autostart: press START once, when the PLC is ready and hears the vision computer."""
        if self.autostart and m.state == SorterStatus.READY and m.vision_ok:
            self.autostart = False
            self.get_logger().info("autostart: START button pressed")
            self.pressed_until["start"] = self.now + BUTTON_TIME


if __name__ == "__main__":
    run(BoardIo)
