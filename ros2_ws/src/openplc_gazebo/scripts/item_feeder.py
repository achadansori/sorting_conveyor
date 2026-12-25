#!/usr/bin/env python3
"""Puts items on the belt and keeps the score.

Every item is made OK or NG here, so the feeder knows the truth. A new item comes after a fixed
belt distance, not after a fixed time, so nothing piles up while the belt stands still.
"""
import math
import pathlib
import random
from collections import deque
from xml.etree import ElementTree

from ament_index_python.packages import get_package_share_directory
from gz.msgs10.pose_v_pb2 import Pose_V
from gz.transport13 import Node as GzNode
from nav_msgs.msg import Odometry
from openplc_control.run import run
from openplc_msgs.msg import SortingScore
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile
from ros_gz_interfaces.msg import Entity
from ros_gz_interfaces.srv import DeleteEntity, SpawnEntity

WORLD = "sorting_cell"
# read with gz-transport: the ROS bridge drops the entity names of Pose_V, and the score needs them
POSES = f"/world/{WORLD}/dynamic_pose/info"
# the good item, made from the FreeCAD model
ITEM = pathlib.Path(
    get_package_share_directory("openplc_gazebo"), "models/item/model.sdf"
).read_text()
DEFECTS = ("missing screw", "wrong label", "tilted label", "scratch")
DARK = (
    "<material><ambient>0.1 0.1 0.11 1</ambient><diffuse>0.1 0.1 0.11 1</diffuse>"
    "<specular>0.05 0.05 0.05 1</specular></material>"
)


def item_sdf(rng, missing=0, wrong_label=False, tilt=0.0, scratch=False):
    """The good item with every screw at an angle of its own and, if wanted, with defects.

    tilt is the angle of the label in rad.
    """
    root = ElementTree.fromstring(ITEM)
    link = root.find("model/link")
    part = {v.get("name"): v for v in link.findall("visual")}
    screws = [v for name, v in part.items() if name.startswith("screw")]
    for v in screws:
        x, y, z, *_ = v.findtext("pose").split()
        v.find("pose").text = f"{x} {y} {z} 0 0 {rng.uniform(0, math.pi / 2):.3f}"
    for v in rng.sample(screws, missing):
        link.remove(v)
    if wrong_label:
        part["label"].find("geometry/mesh/uri").text = "model://item/meshes/label_wrong.obj"
    ElementTree.SubElement(part["label"], "pose").text = f"0 0 0 0 0 {tilt:.4f}"
    if scratch:
        top = 2 * float(link.findtext("collision/pose").split()[2])
        x = rng.uniform(-0.012, 0.012)
        y = rng.choice((-1, 1)) * rng.uniform(0.0175, 0.022)
        turn, length = rng.uniform(-0.15, 0.15), rng.uniform(0.012, 0.022)
        link.append(ElementTree.fromstring(f"""
            <visual name="scratch">
              <pose>{x:.4f} {y:.4f} {top} 0 0 {turn:.3f}</pose>
              <geometry><box><size>{length:.4f} 0.0018 0.0002</size></box></geometry>
              {DARK}
            </visual>"""))
    return ElementTree.tostring(root, encoding="unicode")


def with_defect(defect, rng):
    tilt = 0.0
    if defect == "tilted label":
        tilt = math.radians(rng.choice((-1, 1)) * rng.uniform(12, 30))
    return item_sdf(
        rng,
        missing=int(defect == "missing screw"),
        wrong_label=defect == "wrong label",
        tilt=tilt,
        scratch=defect == "scratch",
    )


class ItemFeeder(Node):
    def __init__(self):
        super().__init__("item_feeder")
        self.pitch = self.declare_parameter("pitch", 0.50).value  # m of belt between two items
        self.jitter = self.declare_parameter("pitch_jitter", 0.05).value
        self.ng_ratio = self.declare_parameter("ng_ratio", 0.3).value
        self.max_items = self.declare_parameter("max_items", 0).value         # 0 = no limit
        # older items are taken out of the bin
        self.keep = self.declare_parameter("keep_in_bin", 8).value
        self.infeed = self.declare_parameter("infeed", [-1.0, 0.0, 0.75]).value
        self.bins = {
            "NG": self.declare_parameter("ng_bin", [0.0] * 6).value,
            "OK": self.declare_parameter("ok_bin", [0.0] * 6).value,
        }
        seed = self.declare_parameter("seed", 0).value
        self.rng = random.Random(seed or None)
        self.count, self.next_at, self.travel, self.now = 0, 0.0, 0.0, 0.0
        self.on_belt = {}  # name -> (defect, belt position at the start)
        self.done = {"OK": deque(), "NG": deque()}
        self.poses = {}
        self.score = SortingScore()

        latched = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL)
        self.publisher = self.create_publisher(SortingScore, "/sim/score", latched)
        self.publisher.publish(self.score)
        self.spawn = self.create_client(SpawnEntity, f"/world/{WORLD}/create")
        self.remove = self.create_client(DeleteEntity, f"/world/{WORLD}/remove")
        self.create_subscription(Odometry, "/sim/belt/odometry", self.on_belt_moved, 10)
        self.create_timer(0.2, self.check)
        self.gz = GzNode()
        self.gz.subscribe(Pose_V, POSES, self.on_poses)

    def destroy_node(self):
        self.gz.unsubscribe(POSES)  # its thread must not call Python while the interpreter closes
        super().destroy_node()

    def on_poses(self, m):  # runs in a thread of gz-transport
        self.poses = {
            p.name: (p.position.x, p.position.y, p.position.z)
            for p in m.pose
            if p.name.startswith("item_")
        }

    def on_belt_moved(self, m):
        now = m.header.stamp.sec + m.header.stamp.nanosec * 1e-9
        if now < self.now:
            self.get_logger().fatal(
                "The Gazebo world was reset, but its camera still draws the old items."
                " Start the launch file again."
            )
            raise SystemExit(1)
        self.now, self.travel = now, m.pose.pose.position.x
        moving = m.twist.twist.linear.x > 0.01
        if moving and self.travel >= self.next_at and not 0 < self.max_items <= self.count:
            self.next_at = self.travel + self.pitch + self.rng.uniform(-self.jitter, self.jitter)
            self.feed()

    def feed(self):
        self.count += 1
        name = f"item_{self.count:04d}"
        defect = self.rng.choice(DEFECTS) if self.rng.random() < self.ng_ratio else None
        q = SpawnEntity.Request()
        q.entity_factory.name = name
        q.entity_factory.sdf = with_defect(defect, self.rng)
        p, yaw = q.entity_factory.pose, math.radians(self.rng.uniform(-8, 8))
        p.position.x, p.position.y = (
            self.infeed[0], self.infeed[1] + self.rng.uniform(-0.006, 0.006)
        )
        p.position.z = self.infeed[2] + 0.003
        p.orientation.z, p.orientation.w = math.sin(yaw / 2), math.cos(yaw / 2)
        self.on_belt[name] = (defect, self.travel)
        self.spawn.call_async(q)

    def check(self):
        """Where did the items end up?"""
        for name, (defect, start) in list(self.on_belt.items()):
            if name not in self.poses:
                continue
            x, y, z = self.poses[name]
            where = next(
                (
                    k
                    for k, b in self.bins.items()
                    if b[0] < x < b[1] and b[2] < y < b[3] and z < b[5]
                ),
                None,
            )
            if where is None and z > 0.3 and self.travel - start < 3.5:
                continue
            del self.on_belt[name]
            s, made = self.score, "NG" if defect else "OK"
            if where is None:
                s.lost += 1
            else:
                counter = f"{made.lower()}_in_{where.lower()}_bin"
                setattr(s, counter, getattr(s, counter) + 1)
            made_as = f"{made} ({defect})" if defect else made
            text = f"{name} {made_as} -> {f'bin {where}' if where else 'fallen or stuck'}"
            if where == made:
                self.get_logger().info(text)
            else:
                self.get_logger().error(text + "  WRONG")
            self.publisher.publish(s)
            pile = self.done[where or "NG"]
            pile.append(name)
            while len(pile) > self.keep:
                old = Entity(name=pile.popleft(), type=Entity.MODEL)
                self.remove.call_async(DeleteEntity.Request(entity=old))


if __name__ == "__main__":
    run(ItemFeeder)
