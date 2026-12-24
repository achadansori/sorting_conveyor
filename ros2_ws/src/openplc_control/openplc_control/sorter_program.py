"""PLC program of the OK / NG sorter: one call of scan() is one PLC cycle.

No ROS in this file. It only uses what the board offers (inputs, outputs, a clock and the answer of
the vision computer), so it can be tested alone and later be written in Structured Text.

An item passes the photo-eye DI3: the camera is triggered and the item enters a queue with its
encoder position. The answer of the vision computer is written to the queue. When the belt has
carried the item to the pusher, it is pushed out unless the answer was OK. No answer counts as NG,
so a silent vision computer cannot let a bad item pass.
"""
import math
from collections import deque
from dataclasses import dataclass, field

# ---- wiring: index in the I/O image = terminal number - 1 (DI1 is the encoder)
DI_PUSHER_HOME = 1      # DI2 reed switch on the cylinder
DI_ITEM_AT_CAMERA = 2   # DI3 photo-eye
DI_NG_CONFIRM = 3       # DI4 photo-eye in the NG chute
DI_START = 4            # DI5 push button, normally open
DI_STOP = 5             # DI6 push button, normally closed; also resets an alarm
DI_ESTOP = 6            # DI7 safety relay, on = healthy
DI_POWER = 7            # DI8 PF of the 24 V protection board, on = 24 V present

DO_BELT = 0             # DO1
DO_PUSHER = 1           # DO2 solenoid valve
DO_GREEN = 2            # DO3 running
DO_YELLOW = 3           # DO4 ready
DO_RED = 4              # DO5 alarm
DO_BUZZER = 5           # DO6
DO_OK_LAMP = 6          # DO7
DO_NG_LAMP = 7          # DO8

DI_NAMES = (
    "Encoder A", "Pusher home", "Item at camera", "NG confirm", "START", "STOP (NC)",
    "E-STOP healthy", "24 V present",
)
DO_NAMES = (
    "Conveyor", "Pusher", "Green lamp", "Yellow lamp", "Red lamp", "Buzzer", "OK lamp", "NG lamp"
)

READY, RUNNING, ALARM = 0, 1, 2
NO_ALARM, ESTOP, VISION_LOST, PUSHER_JAM, REJECT_FAILED, POWER_LOST = range(6)
# somebody has to reach into the machine after these alarms, so K1 cuts motor and valve
POWER_OFF = (ESTOP, PUSHER_JAM, REJECT_FAILED, POWER_LOST)


@dataclass
class Settings:
    # encoder: 1000 pulses per turn, both edges; the belt runs on 63 mm (roller 60 + belt 3)
    counts_per_mm: float = 2 * 1000 / (math.pi * 63)
    eye_to_pusher: float = 665.0      # mm, DI3 beam to the centre of the pusher
    item_length: float = 80.0         # mm
    belt_speed: float = 250.0         # mm/s
    belt_speed_at_10v: float = 500.0  # mm/s, setting of the motor drive
    # s from the output until the item is half off the belt: valve 0.05, then 85 mm at 0.5 m/s
    pusher_lead: float = 0.22
    # s the valve stays on: valve 0.05, stroke 150 mm at 0.5 m/s, reserve
    pusher_on: float = 0.38
    pusher_return: float = 1.0        # s allowed to come home
    vision_timeout: float = 0.5       # s from trigger to answer
    vision_heartbeat: float = 1.5     # s without heartbeat until the vision counts as lost
    confirm_time: float = 1.5         # s from the pusher output until DI4 must have seen the item
    trigger_pulse: float = 0.02       # s
    lamp_pulse: float = 0.3           # s
    buzzer_time: float = 3.0          # s


@dataclass
class Item:
    number: int
    position: int            # encoder count when the front edge reached DI3
    triggered: float         # time of the camera trigger
    ok: bool | None = None   # None = no answer
    defects: tuple = ()


@dataclass
class Outputs:
    dout: list = field(default_factory=lambda: [False] * 8)
    trigger: bool = False
    relay: bool = False
    speed_volts: float = 0.0


class SorterProgram:
    def __init__(self, settings=None):
        self.s = settings or Settings()
        self.state = READY
        self.alarm = NO_ALARM
        self.vision_ok = False
        self.items = deque()
        self.ok = self.ng = self.no_result = 0
        self.events = []             # text for the log, emptied by the caller
        self._number = 0
        self._last = None            # inputs of the previous scan
        self._last_trigger = None    # encoder count
        self._heartbeat = None       # time of the last heartbeat
        self._history = deque()      # (time, encoder) of the last 0.1 s, for the belt speed
        self._trigger_until = self._ok_until = self._ng_until = self._buzzer_until = 0.0
        self._pusher_until = 0.0
        self._home_by = None
        # one time limit for every pushed item that DI4 has not seen yet
        self._confirm_by = deque()

    # ---- signals of the vision computer
    def vision_result(self, now, picture_time, ok, defects=()):
        """The answer belongs to the last item that was triggered before the picture was taken.

        Late answers do not count.
        """
        item = next((i for i in reversed(self.items) if i.triggered <= picture_time), None)
        if item and item.ok is None and now - item.triggered <= self.s.vision_timeout:
            item.ok, item.defects = bool(ok), tuple(defects)
        else:
            self.events.append("vision answer is late or fits no item, ignored")

    def vision_alive(self, now):
        self._heartbeat = now

    # ---- one PLC cycle
    def scan(self, now, din, encoder):
        s, last = self.s, self._last or list(din)
        self._last = list(din)

        def rising(i):
            return din[i] and not last[i]

        stop_pressed = last[DI_STOP] and not din[DI_STOP]
        self.vision_ok = (
            self._heartbeat is not None and now - self._heartbeat <= s.vision_heartbeat
        )
        speed = self._speed(now, encoder)

        # alarms stay until the operator presses STOP with the E-STOP released
        if not din[DI_POWER]:
            self._raise(now, POWER_LOST)
        elif not din[DI_ESTOP]:
            self._raise(now, ESTOP)
        elif self.state == RUNNING and not self.vision_ok:
            self._raise(now, VISION_LOST)
        elif self._home_by is not None and now > self._home_by:
            self._raise(now, PUSHER_JAM)
        elif self._confirm_by and now > self._confirm_by[0]:
            self._raise(now, REJECT_FAILED)

        if self.state == ALARM and stop_pressed and din[DI_ESTOP]:
            self._home_by = None
            if self.alarm in (REJECT_FAILED, POWER_LOST):
                # the operator has looked after the item; after any other alarm it is still awaited
                self._confirm_by.clear()
            if self.alarm == POWER_LOST:
                # the encoder had no supply while the belt ran out, so nobody knows where they are
                self.items.clear()
            self.state, self.alarm = READY, NO_ALARM
            self.events.append("alarm reset")
        elif self.state == RUNNING and stop_pressed:
            self.state = READY
            self.events.append("STOP pressed")
        elif self.state == READY and rising(DI_START) and din[DI_STOP]:
            if not self.vision_ok:
                self._raise(now, VISION_LOST)
            elif self._home_by is None and not din[DI_PUSHER_HOME]:
                self._raise(now, PUSHER_JAM)  # no push is under way, so it is stuck over the belt
            else:
                self.state = RUNNING
                self.events.append("START pressed, conveyor runs")

        # a new item in front of the camera; the same item cannot trigger twice
        blanking = 0.75 * s.item_length * s.counts_per_mm
        new_item = self._last_trigger is None or abs(encoder - self._last_trigger) > blanking
        if rising(DI_ITEM_AT_CAMERA) and new_item:
            self._number += 1
            self._last_trigger = encoder
            self._trigger_until = now + s.trigger_pulse
            self.items.append(Item(self._number, encoder, now))

        # the first item in the queue reaches the pusher
        if self.items:
            item = self.items[0]
            travelled = (encoder - item.position) / s.counts_per_mm
            if travelled >= s.eye_to_pusher + s.item_length / 2 - speed * s.pusher_lead:
                self.items.popleft()
                self._decide(now, item)

        # every pushed item must appear in the NG chute, and the pusher must come home;
        # a full chute keeps DI4 on, so there is no new edge
        if rising(DI_NG_CONFIRM) and self._confirm_by:
            self._confirm_by.popleft()
        pusher = now < self._pusher_until and self.alarm not in POWER_OFF
        if pusher:
            self._home_by = self._pusher_until + s.pusher_return
        elif din[DI_PUSHER_HOME]:
            self._home_by = None

        out = Outputs()
        out.dout[DO_BELT] = self.state == RUNNING
        out.dout[DO_PUSHER] = pusher
        out.dout[DO_GREEN] = self.state == RUNNING
        out.dout[DO_YELLOW] = self.state == READY
        out.dout[DO_RED] = self.state == ALARM
        out.dout[DO_BUZZER] = self.state == ALARM and now < self._buzzer_until
        out.dout[DO_OK_LAMP] = now < self._ok_until
        out.dout[DO_NG_LAMP] = now < self._ng_until
        out.trigger = now < self._trigger_until
        out.relay = self.alarm not in POWER_OFF
        if self.state == RUNNING:
            out.speed_volts = min(10.0, 10.0 * s.belt_speed / s.belt_speed_at_10v)
        return out

    # ---- parts of the cycle
    def _raise(self, now, alarm):
        """The first alarm stays, but one that cuts the power replaces one that does not.

        Lost 24 V replaces all others, because it switches off their inputs too.
        """
        def rank(a):
            return 2 if a == POWER_LOST else a in POWER_OFF

        if self.state != ALARM or rank(alarm) > rank(self.alarm):
            self.state, self.alarm = ALARM, alarm
            self._buzzer_until = now + self.s.buzzer_time
            if alarm in POWER_OFF:
                self._pusher_until = 0.0

    def _speed(self, now, encoder):
        """Belt speed in mm/s over the last 0.1 s."""
        h = self._history
        h.append((now, encoder))
        while now - h[0][0] > 0.1:
            h.popleft()
        dt = now - h[0][0]
        return (encoder - h[0][1]) / self.s.counts_per_mm / dt if dt > 0 else 0.0

    def _decide(self, now, item):
        if item.ok:
            self.ok += 1
            self._ok_until = now + self.s.lamp_pulse
            self.events.append(f"item {item.number} OK, passes")
            return
        self.ng += 1
        if item.ok is None:
            self.no_result += 1
        self._ng_until = now + self.s.lamp_pulse
        self._pusher_until = now + self.s.pusher_on
        self._confirm_by.append(now + self.s.confirm_time)
        why = "no answer from the vision computer" if item.ok is None else ", ".join(item.defects)
        self.events.append(f"item {item.number} NG ({why}), pushed out")
