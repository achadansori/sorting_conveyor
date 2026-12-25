"""Vision computer: one picture per camera trigger in, one OK / NG answer out.

A heartbeat tells the PLC that this node is alive.
"""
from cv_bridge import CvBridge
from openplc_msgs.msg import InspectionResult
from rclpy.node import Node
from sensor_msgs.msg import Image
from std_msgs.msg import Bool

from openplc_control.inspector import inspect
from openplc_control.run import run


class VisionNode(Node):
    def __init__(self):
        super().__init__("vision")
        self.bridge = CvBridge()
        self.count = 0
        self.beat = False
        self.result = self.create_publisher(InspectionResult, "/vision/result", 10)
        self.picture = self.create_publisher(Image, "/vision/image", 10)
        self.heartbeat = self.create_publisher(Bool, "/vision/heartbeat", 10)
        self.create_subscription(Image, "/camera/image_raw", self.on_picture, 10)
        self.create_timer(0.2, self.on_timer)

    def on_timer(self):
        self.beat = not self.beat
        self.heartbeat.publish(Bool(data=self.beat))

    def on_picture(self, m):
        self.count += 1
        r = inspect(self.bridge.imgmsg_to_cv2(m, "bgr8"))
        self.result.publish(
            InspectionResult(header=m.header, picture=self.count, ok=r.ok, defects=r.defects)
        )
        self.picture.publish(self.bridge.cv2_to_imgmsg(r.picture, "bgr8", m.header))


def main():
    run(VisionNode)
