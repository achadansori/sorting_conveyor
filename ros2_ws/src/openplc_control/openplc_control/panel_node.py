"""Operator panel: camera picture with the findings, state, counters, board LEDs and push buttons.

ROS runs in its own thread and only stores the newest messages; the window reads them 20 times per
second.
"""
import os
import signal
import sys
import threading
import time

import rclpy
from openplc_msgs.msg import (
    BoardInputs, BoardOutputs, InspectionResult, SorterStatus, SortingScore,
)
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QImage, QPixmap
from PyQt5.QtWidgets import (
    QApplication, QGridLayout, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget,
)
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile
from sensor_msgs.msg import Image
from std_srvs.srv import SetBool, Trigger

from openplc_control.plc_node import ALARMS
from openplc_control.sorter_program import DI_NAMES, DO_NAMES

STYLE = """
QWidget { background: #1d2126; color: #e4e7ea; font-family: 'DejaVu Sans'; font-size: 13px; }
QLabel#title { color: #8d98a3; font-size: 12px; font-weight: bold; }
QLabel#picture { background: #101316; border-radius: 6px; }
QLabel#number { font-size: 34px; font-weight: bold; }
QPushButton {
    border: none; border-radius: 6px; padding: 14px;
    font-size: 15px; font-weight: bold; color: white;
}
"""
ESTOP_STYLE = """
QPushButton { background: #c22f2f }
QPushButton:checked { background: #ffcc00; color: black }
"""
POWER_STYLE = """
QPushButton { background: #3a424a; padding: 7px; font-size: 12px }
QPushButton:checked { background: #ffcc00; color: black }
"""
STATES = {
    SorterStatus.READY: ("READY - press START", "#b98900"),
    SorterStatus.RUNNING: ("RUNNING", "#1c8a43"),
    SorterStatus.ALARM: ("ALARM", "#c22f2f"),
}
NO_ANSWER, WRONG = "No answer", "Sorted wrong (simulation)"
COUNTERS = (("OK", "#4cd07d"), ("NG", "#ff6b6b"), (NO_ANSWER, "#e4e7ea"), (WRONG, "#e4e7ea"))


class PanelNode(Node):
    def __init__(self):
        super().__init__("panel")
        self.last = {}                 # message type -> newest message
        self.lit = {}  # signal -> time it was last on, so that short pulses can be seen
        self.arrived = 0.0
        latched = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL)
        for kind, topic, qos in (
            (BoardInputs, "/board/inputs", 10),
            (BoardOutputs, "/board/outputs", 10),
            (SorterStatus, "/plc/status", 10),
            (InspectionResult, "/vision/result", 10),
            (Image, "/vision/image", 2),
            (SortingScore, "/sim/score", latched),
        ):
            self.create_subscription(kind, topic, lambda m, kind=kind: self.store(kind, m), qos)
        self.start = self.create_client(Trigger, "/panel/start")
        self.stop = self.create_client(Trigger, "/panel/stop")
        self.estop = self.create_client(SetBool, "/panel/estop")
        self.power = self.create_client(SetBool, "/panel/power")

    def store(self, kind, m):
        self.last[kind] = m
        now = time.monotonic()
        if kind is BoardInputs:
            self.arrived = now
            signals = {f"DI{i + 1}": v for i, v in enumerate(m.din)}
        elif kind is BoardOutputs:
            signals = {f"DO{i + 1}": v for i, v in enumerate(m.dout)}
            signals |= {"TRIG": m.trigger, "STB": m.strobe, "K1": m.relay}
        else:
            return
        self.lit.update({k: now for k, v in signals.items() if v})


class Panel(QWidget):
    def __init__(self, node):
        super().__init__()
        self.node = node
        self.shown = None
        self.setWindowTitle("OpenPLC Vision Controller - OK / NG sorter")
        self.setStyleSheet(STYLE)

        self.picture = QLabel(
            "waiting for a camera picture", objectName="picture", alignment=Qt.AlignCenter
        )
        self.picture.setFixedSize(600, 450)
        self.state = QLabel(alignment=Qt.AlignCenter, wordWrap=True)
        self.state.setMinimumHeight(74)
        right = QVBoxLayout()
        right.addWidget(self.state)
        numbers = QGridLayout()
        self.numbers = {}
        for k, (name, colour) in enumerate(COUNTERS):
            cell = QVBoxLayout()
            cell.addWidget(QLabel(name, objectName="title"))
            self.numbers[name] = QLabel("0", objectName="number")
            self.numbers[name].setStyleSheet(f"color: {colour}")
            cell.addWidget(self.numbers[name])
            numbers.addLayout(cell, k // 2, k % 2)
        right.addLayout(numbers)
        right.addStretch()
        buttons = QHBoxLayout()
        self.estop = QPushButton("E-STOP", checkable=True)
        self.power = QPushButton("CUT 24 V", checkable=True)
        for text, colour, action in (
            ("START", "#1c8a43", lambda: self.press(node.start)),
            ("STOP / RESET", "#596570", lambda: self.press(node.stop)),
        ):
            b = QPushButton(text, clicked=action)
            b.setStyleSheet(f"background: {colour}")
            buttons.addWidget(b)
        right.addLayout(buttons)
        self.estop.setStyleSheet(ESTOP_STYLE)
        self.estop.toggled.connect(self.press_estop)
        right.addWidget(self.estop)
        self.power.setStyleSheet(POWER_STYLE)
        self.power.toggled.connect(self.cut_power)
        right.addWidget(self.power)

        top = QHBoxLayout()
        top.addWidget(self.picture)
        top.addLayout(right, 1)

        self.leds = {}
        board = QGridLayout()
        for row, (kind, names) in enumerate((("DI", DI_NAMES), ("DO", DO_NAMES))):
            for i, name in enumerate(names):
                board.addWidget(self.led(f"{kind}{i + 1}", name), row, i)
        others = (("TRIG", "Camera trigger"), ("STB", "Camera light"), ("K1", "Machine enable"))
        for i, (key, name) in enumerate(others):
            board.addWidget(self.led(key, name), 2, i)
        self.analog = QLabel()
        board.addWidget(self.analog, 2, 3, 1, 5)

        page = QVBoxLayout(self)
        page.addLayout(top)
        page.addWidget(QLabel("TERMINALS OF THE OPENPLC BOARD", objectName="title"))
        page.addLayout(board)
        self.timer = QTimer(self, interval=50, timeout=self.refresh)
        self.timer.start()

    def led(self, key, name):
        self.leds[key] = QLabel(f"{key}\n{name}", alignment=Qt.AlignCenter)
        self.leds[key].setMinimumWidth(112)
        return self.leds[key]

    def press(self, client):
        if client.service_is_ready():
            client.call_async(Trigger.Request())

    def press_estop(self, down):
        self.estop.setText("E-STOP PRESSED - click to release" if down else "E-STOP")
        if self.node.estop.service_is_ready():
            self.node.estop.call_async(SetBool.Request(data=down))

    def cut_power(self, off):
        self.power.setText("24 V OFF - click to switch on" if off else "CUT 24 V")
        if self.node.power.service_is_ready():
            self.node.power.call_async(SetBool.Request(data=not off))

    def colour_state(self, colour, size):
        self.state.setStyleSheet(
            f"background: {colour}; border-radius: 6px; font-size: {size}px; font-weight: bold"
        )

    def refresh(self):
        last, now = self.node.last, time.monotonic()
        for key, w in self.leds.items():
            on = now - self.node.lit.get(key, -9) < 0.15
            colours = (
                "background: #25a457; color: white"
                if on
                else "background: #2b3138; color: #8d98a3"
            )
            w.setStyleSheet(f"{colours}; border-radius: 5px; padding: 5px; font-size: 11px")
        status = last.get(SorterStatus)
        if status is None or now - self.node.arrived > 1.0:
            self.state.setText(
                "waiting for the simulation" if status is None else "simulation stopped"
            )
            self.colour_state("#3a424a", 20)
        else:
            text, colour = STATES[status.state]
            if status.alarm:
                text += f"\n{ALARMS[status.alarm]}"
            elif status.state == SorterStatus.READY and not status.vision_ok:
                text = "READY - waiting for the vision computer"
            self.state.setText(text)
            self.colour_state(colour, 15 if status.alarm else 22)
            for name, v in (("OK", status.ok), ("NG", status.ng), (NO_ANSWER, status.no_result)):
                self.numbers[name].setText(str(v))
        score = last.get(SortingScore)
        if score:
            self.numbers[WRONG].setText(str(score.ok_in_ng_bin + score.ng_in_ok_bin + score.lost))
        i, o = last.get(BoardInputs), last.get(BoardOutputs)
        if i and o:
            self.analog.setText(f"   Encoder TIM1: {i.encoder}      AO1: {o.aout[0]:.1f} V")
        m = last.get(Image)
        if m is not None and m is not self.shown:
            self.shown = m
            q = QImage(bytes(m.data), m.width, m.height, m.step, QImage.Format_BGR888)
            self.picture.setPixmap(
                QPixmap.fromImage(q).scaled(
                    self.picture.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation
                )
            )


def main():
    rclpy.init()
    node = PanelNode()

    def spin():
        try:
            rclpy.spin(node)
        except ExternalShutdownException:
            pass

    threading.Thread(target=spin, daemon=True).start()
    # with X11 GNOME draws its normal title bar and the window can choose its place
    os.environ.setdefault("QT_QPA_PLATFORM", "xcb;wayland")
    app = QApplication(sys.argv[:1])
    signal.signal(signal.SIGINT, lambda *_: app.quit())  # the timer lets Python handle the signal
    signal.signal(signal.SIGTERM, lambda *_: app.quit())
    window = Panel(node)
    area = app.primaryScreen().availableGeometry()
    # top right, beside Gazebo
    window.move(max(area.left(), area.right() + 1 - window.sizeHint().width()), area.top())
    window.show()
    app.exec_()
    rclpy.try_shutdown()
