"""The PLC program against a simple belt: 10 ms scans, 250 mm/s."""
import pytest

from openplc_control import sorter_program as sp

DT = 0.01


class Line:
    """Moves items over the belt and plays the sensors, the pusher and the vision computer."""

    def __init__(self, **settings):
        self.plc = sp.SorterProgram(sp.Settings(**settings))
        self.t, self.belt, self.count = 0.0, 0.0, 0.0  # s, mm, encoder
        self.items = []                           # [start on belt, ok, state]
        self.pusher, self.valve = 0.0, []         # mm, coil in the last scans
        self.estop = self.start = self.stop = False
        self.power = True                         # 24 V
        self.vision_delay, self.vision_on = 0.05, True
        self.chute_blocked = self.chute_full = self.jam = False
        self.answers = []                         # (time, picture time, ok)
        self.ng_seen_until = 0.0
        self.passed, self.rejected = [], []
        self.out = sp.Outputs()
        self.pushes = 0

    def add(self, ok, before_eye=100.0):
        self.items.append(dict(start=self.belt + before_eye, ok=ok))

    def step(self, seconds=DT):
        for _ in range(round(seconds / DT)):
            self.t += DT
            if self.out.dout[sp.DO_BELT] and self.out.relay:
                self.belt += self.out.speed_volts * 50 * DT
                self.count += (
                    self.out.speed_volts * 50 * DT * self.plc.s.counts_per_mm * self.power
                )
            self.valve = [
                *self.valve[-4:], self.out.dout[sp.DO_PUSHER] and self.out.relay and self.power
            ]
            target = 150.0 if self.valve[0] or (self.jam and self.pusher > 75) else 0.0
            self.pusher += max(-500 * DT, min(500 * DT, target - self.pusher))
            # front edge after DI3 in mm
            front = {id(i): self.belt - i["start"] for i in self.items}
            for i in list(self.items):
                x = front[id(i)] - 40 - 665  # centre of the item, from the pusher centre
                if self.pusher > 100 and abs(x) < 60:
                    self.items.remove(i)
                    self.rejected.append(i)
                    if not self.chute_blocked:
                        self.ng_seen_until = self.t + 0.3
                elif x > 500:
                    self.items.remove(i)
                    self.passed.append(i)
            din = [False] * 8
            din[sp.DI_ITEM_AT_CAMERA] = any(0 <= f <= 80 for f in front.values())
            din[sp.DI_NG_CONFIRM] = (
                self.chute_full or self.ng_seen_until - 0.1 < self.t < self.ng_seen_until
            )
            din[sp.DI_START], din[sp.DI_STOP], din[sp.DI_ESTOP] = (
                self.start, not self.stop, not self.estop
            )
            din[sp.DI_PUSHER_HOME], din[sp.DI_POWER] = self.pusher < 5, True
            din = [v and self.power for v in din]
            if self.vision_on:
                self.plc.vision_alive(self.t)
            for a in [a for a in self.answers if a[0] <= self.t]:
                self.answers.remove(a)
                self.plc.vision_result(self.t, a[1], a[2], () if a[2] else ("scratch",))
            was = self.out
            self.out = self.plc.scan(self.t, din, round(self.count))
            if self.out.trigger and not was.trigger and self.vision_on:
                item = next(i for i in self.items if 0 <= front[id(i)] <= 80)
                self.answers.append((self.t + self.vision_delay, self.t + 0.01, item["ok"]))
            self.pushes += self.out.dout[sp.DO_PUSHER] and not was.dout[sp.DO_PUSHER]

    def step_until(self, condition, limit=20):
        end = self.t + limit
        while not condition():
            assert self.t < end, "did not happen in time"
            self.step()

    def press(self, button):
        setattr(self, button, True)
        self.step(0.1)
        setattr(self, button, False)
        self.step(0.1)


@pytest.fixture
def line():
    x = Line()
    x.step(0.1)
    x.press("start")
    assert x.plc.state == sp.RUNNING
    return x


def test_ok_passes_and_ng_is_pushed_out(line):
    pattern = [True, False, True, True, False, False, True]
    for ok in pattern:
        line.add(ok)
        line.step(1.0)
    line.step(8)
    assert [i["ok"] for i in line.passed] == [True] * 4
    assert [i["ok"] for i in line.rejected] == [False] * 3
    assert (line.plc.ok, line.plc.ng, line.plc.no_result, line.pushes) == (4, 3, 0, 3)
    assert line.plc.state == sp.RUNNING


def test_no_answer_counts_as_ng(line):
    line.vision_delay = 99
    line.add(True)
    line.step(6)
    assert (line.plc.ng, line.plc.no_result, len(line.rejected)) == (1, 1, 1)


def test_late_answer_does_not_go_to_the_next_item(line):
    # the answer for the first (good) item arrives while the second (bad) one waits
    line.vision_delay = 1.1
    line.add(True)
    line.step(1.0)
    line.add(False)
    line.step(8)
    assert line.plc.ok == 0 and len(line.rejected) == 2


def test_belt_stop_keeps_track_of_the_items(line):
    line.add(False)
    line.add(True, before_eye=350)
    line.step(2)
    line.press("stop")
    assert line.plc.state == sp.READY and not line.out.dout[sp.DO_BELT] and line.out.relay
    line.step(5)
    line.press("start")
    line.step(8)
    assert [i["ok"] for i in line.rejected] == [False] and [i["ok"] for i in line.passed] == [True]


def test_estop_needs_release_reset_and_start(line):
    line.estop = True
    line.step(0.05)
    assert (
        line.plc.alarm == sp.ESTOP
        and not line.out.relay
        and not line.out.dout[sp.DO_BELT]
        and line.out.dout[sp.DO_RED]
    )
    line.press("stop")
    assert line.plc.state == sp.ALARM    # still pressed
    line.estop = False
    line.press("start")
    assert line.plc.state == sp.ALARM    # start alone does not restart the machine
    line.press("stop")
    assert line.plc.state == sp.READY and not line.out.dout[sp.DO_BELT]
    line.press("start")
    assert line.plc.state == sp.RUNNING


def test_estop_during_a_push_reports_the_unconfirmed_item(line):
    line.add(False)
    line.step_until(lambda: line.out.dout[sp.DO_PUSHER])
    line.step(0.05)
    line.estop = True
    line.step(0.5)
    assert not line.out.dout[sp.DO_PUSHER]
    line.estop = False
    line.press("stop")
    line.step(1.5)
    assert (line.plc.state, line.plc.alarm) == (sp.ALARM, sp.REJECT_FAILED)
    line.press("stop")
    line.step(2)
    assert line.plc.state == sp.READY


def test_lost_vision_stops_the_belt(line):
    line.vision_on = False
    line.step(2)
    assert line.plc.alarm == sp.VISION_LOST and not line.out.dout[sp.DO_BELT]
    line.press("stop")
    line.press("start")
    assert line.plc.alarm == sp.VISION_LOST  # no start without vision
    line.vision_on = True
    line.press("stop")
    line.press("start")
    assert line.plc.state == sp.RUNNING


def test_push_is_finished_when_the_vision_dies(line):
    line.add(False)
    line.step_until(lambda: line.out.dout[sp.DO_PUSHER])
    line.plc._heartbeat = -9.0           # lost at the worst moment
    line.vision_on = False
    line.step(1)
    assert line.plc.alarm == sp.VISION_LOST and not line.out.dout[sp.DO_BELT] and line.out.relay
    assert len(line.rejected) == 1
    line.vision_on = True
    line.press("stop")
    line.step(2)
    assert line.plc.state == sp.READY    # DI4 has seen the item, nothing is left to do


def test_estop_wins_over_an_older_alarm(line):
    line.vision_on = False
    line.step(2)
    assert line.plc.alarm == sp.VISION_LOST and line.out.relay
    line.estop = True
    line.step(0.05)
    assert line.plc.alarm == sp.ESTOP and not line.out.relay


def test_lost_24v_is_reported_as_such_and_forgets_the_items(line):
    line.add(True)
    line.step(1.5)                       # between camera and pusher
    line.power = False                   # E-STOP, STOP and all other inputs go off with it
    line.step(0.05)
    assert line.plc.alarm == sp.POWER_LOST and not line.out.relay and not line.out.dout[sp.DO_BELT]
    line.press("start")
    line.power = True
    line.step(1)
    line.press("start")
    assert line.plc.state == sp.ALARM    # does not start by itself
    line.press("stop")
    assert line.plc.state == sp.READY and not line.plc.items
    line.items.clear()                   # the operator clears the belt
    line.press("start")
    line.add(False)
    line.step(6)
    assert line.plc.state == sp.RUNNING and [i["ok"] for i in line.rejected] == [False]


def test_lost_24v_wins_over_the_estop_alarm(line):
    line.estop = True                    # the safety relay may drop out one scan earlier
    line.step(DT)
    line.power = False
    line.step(DT)
    assert line.plc.alarm == sp.POWER_LOST


def test_missing_confirmation_stops_the_belt(line):
    line.chute_blocked = True
    line.add(False)
    line.step(6)
    assert (
        line.plc.alarm == sp.REJECT_FAILED and not line.out.dout[sp.DO_BELT] and not line.out.relay
    )


def test_full_chute_stops_the_belt(line):
    line.chute_full = True               # DI4 stays on
    line.add(False)
    line.step(6)
    assert line.plc.alarm == sp.REJECT_FAILED


def test_next_ng_item_does_not_hide_a_missing_one(line):
    line.add(False)
    line.add(False, before_eye=350)      # one second later
    line.chute_blocked = True
    line.step_until(lambda: line.rejected)
    line.chute_blocked = False
    line.step(3)
    assert line.plc.alarm == sp.REJECT_FAILED


def test_no_start_while_the_pusher_is_over_the_belt(line):
    line.press("stop")
    line.jam, line.pusher = True, 150.0
    line.press("start")
    assert line.plc.alarm == sp.PUSHER_JAM and not line.out.dout[sp.DO_BELT]
    line.jam = False
    line.step(1)
    line.press("stop")
    line.press("start")
    assert line.plc.state == sp.RUNNING


def test_pusher_that_does_not_come_home_stops_the_belt(line):
    line.jam = True
    line.add(False)
    line.step(6)
    assert line.plc.alarm == sp.PUSHER_JAM and not line.out.relay


def test_flicker_of_the_photo_eye_gives_one_trigger():
    plc, triggers, was = sp.SorterProgram(), 0, False
    for k in range(60):
        din = [False, True, k % 4 < 2, False, False, True, True, True]
        out = plc.scan(k * DT, din, k * 5)
        triggers += out.trigger and not was
        was = out.trigger
    assert triggers == 1


def test_encoder_may_run_through_zero():
    plc = sp.SorterProgram(sp.Settings(counts_per_mm=10))
    home = [False, True, False, False, False, True, True, True]
    eye = [False, True, True, False, False, True, True, True]
    plc.scan(0.0, home, -3000)
    plc.scan(0.01, eye, -3000)
    plc.vision_result(0.05, 0.02, False, ("scratch",))
    pushed_at = next(
        c
        for c in range(-3000, 9000, 25)
        if plc.scan(0.01 + (c + 3000) / 2500, home, c).dout[sp.DO_PUSHER]
    )
    assert pushed_at + 3000 == pytest.approx((665 + 40 - 250 * plc.s.pusher_lead) * 10, abs=60)
