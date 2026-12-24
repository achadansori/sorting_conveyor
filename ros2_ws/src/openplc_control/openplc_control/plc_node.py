"""Virtual OpenPLC Vision Controller.

Every /board/inputs message runs one PLC scan and gives one /board/outputs message. All times come
from the stamps of the inputs, so the program runs in simulated time. On the real machine the STM32
board does this job, and a bridge that copies the I/O image over Modbus TCP replaces this node.
"""
from openplc_msgs.msg import BoardInputs, BoardOutputs, InspectionResult, SorterStatus
from rclpy.node import Node
from std_msgs.msg import Bool

from openplc_control.run import run
from openplc_control.sorter_program import Settings, SorterProgram

ALARMS = {
    SorterStatus.ESTOP: "E-STOP pressed, release it first",
    SorterStatus.VISION_LOST: "the vision computer does not answer",
    SorterStatus.PUSHER_JAM: "the pusher did not come home",
    SorterStatus.REJECT_FAILED: "NG item not seen in the chute, take it off the belt",
    SorterStatus.POWER_LOST: "24 V lost, switch it on and clear the belt up to the pusher",
}


def seconds(stamp):
    return stamp.sec + stamp.nanosec * 1e-9


class PlcNode(Node):
    def __init__(self):
        super().__init__("plc")
        default = Settings()
        metres = {
            k: self.declare_parameter(k, getattr(default, k) / 1000).value
            for k in ("eye_to_pusher", "belt_speed", "belt_speed_at_10v")
        }
        self.settings = Settings(
            counts_per_mm=self.declare_parameter("counts_per_mm", default.counts_per_mm).value,
            **{k: 1000 * v for k, v in metres.items()},
        )
        self.cold_start()
        self.outputs = self.create_publisher(BoardOutputs, "/board/outputs", 10)
        self.status = self.create_publisher(SorterStatus, "/plc/status", 10)
        self.create_subscription(BoardInputs, "/board/inputs", self.on_inputs, 10)
        self.create_subscription(InspectionResult, "/vision/result", self.on_result, 10)
        self.create_subscription(Bool, "/vision/heartbeat", self.on_heartbeat, 10)

    def cold_start(self):
        self.program = SorterProgram(self.settings)
        self.now, self.scans, self.alarm = 0.0, 0, 0

    def on_heartbeat(self, _):
        self.program.vision_alive(self.now)

    def on_result(self, m):
        self.program.vision_result(self.now, seconds(m.header.stamp), m.ok, m.defects)

    def on_inputs(self, m):
        now = seconds(m.stamp)
        if now < self.now:
            self.get_logger().warn("simulation time went back: the PLC program starts again")
            self.cold_start()
        self.now = now
        p = self.program
        o = p.scan(now, list(m.din), m.encoder)
        self.outputs.publish(
            BoardOutputs(
                stamp=m.stamp,
                dout=o.dout,
                trigger=o.trigger,
                strobe=o.trigger,
                relay=o.relay,
                aout=[o.speed_volts, 0.0],
            )
        )

        for e in p.events:
            self.get_logger().info(e)
        p.events.clear()
        if p.alarm != self.alarm:
            self.alarm = p.alarm
            if p.alarm:
                self.get_logger().error(
                    f"ALARM: {ALARMS[p.alarm]}. Press STOP to reset, then START."
                )
        if self.scans % 10 == 0:
            self.status.publish(
                SorterStatus(
                    stamp=m.stamp,
                    state=p.state,
                    alarm=p.alarm,
                    vision_ok=p.vision_ok,
                    ok=p.ok,
                    ng=p.ng,
                    no_result=p.no_result,
                    tracked=len(p.items),
                )
            )
        self.scans += 1


def main():
    run(PlcNode)
