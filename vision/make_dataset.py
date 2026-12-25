#!/usr/bin/env python3
"""Pictures of the simulated inspection camera with a YOLO label for every screw head.

Gazebo draws the machine from the FreeCAD model and this program puts the items under the camera,
so it knows where every screw is and nobody has to draw boxes. Each world has its own light and its
own set of items; the pictures for validation and test come from worlds that the training never
sees.

Run (half a minute): source ros2_ws/install/setup.bash; python3 vision/make_dataset.py
"""
import argparse
import math
import os
import pathlib
import random
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from xml.etree import ElementTree

import cv2
import numpy as np
from ament_index_python.packages import get_package_prefix, get_package_share_directory

HERE = pathlib.Path(__file__).resolve().parent
PKG = pathlib.Path(get_package_share_directory("openplc_gazebo"))
sys.path.insert(0, str(pathlib.Path(get_package_prefix("openplc_gazebo"), "lib/openplc_gazebo")))
from item_feeder import item_sdf  # noqa: E402  (the same items as on the simulated belt)

WORLDS = ["train"] * 4 + ["val", "test"]        # one simulation each
PICTURES = 25                                   # per world
AT_ONCE = 2                                     # simulations side by side
POOL = 26                                       # different items per world
SAVED = (960, 720)                              # pixels; the camera has 1440 x 1080
CLASS = "screw"
BELT_TOP, HALF_BELT = 0.750, 0.098              # m
ITEM = (0.080, 0.060)

# colours that replace those of the FreeCAD model in some of the items
# (weight, cover) and (weight, head, recess, shine)
COVERS = [
    (5, None), (1, (0.93, 0.93, 0.92)), (1, (0.62, 0.64, 0.65)), (1, (0.80, 0.76, 0.66)),
    (0.7, (0.40, 0.43, 0.46)),
]
HEADS = [
    (6, None, None, 0),
    (2.5, (0.70, 0.72, 0.74), (0.30, 0.31, 0.32), 0.5),
    (1, (0.45, 0.46, 0.48), (0.15, 0.15, 0.16), 0.4),
    (0.7, (0.74, 0.62, 0.32), (0.28, 0.23, 0.12), 0.4),
]


class Camera:
    """Projection of the camera in the Gazebo model.

    It looks straight down; image right = belt direction, image top = +y.
    """

    def __init__(self):
        s = ElementTree.parse(PKG / "models/conveyor_cell/model.sdf").find(
            ".//sensor[@name='camera']"
        )
        self.x, self.y, self.z, roll, pitch, yaw = (float(q) for q in s.findtext("pose").split())
        off = (roll - 1.5 * math.pi, pitch - math.pi / 2, yaw)
        assert max(abs(q) for q in off) < 1e-3, "the camera was turned"
        self.w = int(s.findtext("camera/image/width"))
        self.h = int(s.findtext("camera/image/height"))
        self.f = self.w / 2 / math.tan(float(s.findtext("camera/horizontal_fov")) / 2)

    def pixels(self, p):
        """(n, 3) points in m -> (n, 2) pixels"""
        d = self.z - p[:, 2]
        u = self.w / 2 + self.f * (p[:, 0] - self.x) / d
        v = self.h / 2 - self.f * (p[:, 1] - self.y) / d
        return np.stack([u, v], 1)


def turned(p, x, y, yaw):
    c, s = math.cos(yaw), math.sin(yaw)
    return np.stack([x + c * p[:, 0] - s * p[:, 1], y + s * p[:, 0] + c * p[:, 1], p[:, 2]], 1)


def recoloured(folder, name, tag, new):
    """Copy of a mesh of the item with other colours.

    new = [(colour in the FreeCAD model, colour, shine), ...]
    """
    src = PKG / "models/item/meshes"
    obj, mtl, used = folder / f"{name}_{tag}.obj", [], []
    text = (src / f"{name}.obj").read_text()
    obj.write_text(text.replace(f"mtllib {name}.mtl", f"mtllib {name}_{tag}.mtl", 1))
    for block in (src / f"{name}.mtl").read_text().split("newmtl ")[1:]:
        now = [float(q) for q in block.split("Kd ")[1].split()[:3]]
        for old, rgb, shine in new:
            if max(abs(a - b) for a, b in zip(now, old)) < 0.01:
                c = " ".join(f"{q:.3f}" for q in rgb)
                block = (
                    f"{block.split()[0]}\nKa {c}\nKd {c}\nKs {shine} {shine} {shine}\n"
                    "Ns 50\nd 1\nillum 2\n"
                )
                used.append(old)
        mtl.append("newmtl " + block)
    assert len(used) == len(new), f"{name}: the colours of the FreeCAD model have changed"
    obj.with_suffix(".mtl").write_text("\n".join(mtl))
    return f"model://dataset_item/{obj.name}"


def make_pool(rng, folder):
    """The items of one world: SDF text and the places of the screws that are really there."""
    out = []
    for k in range(POOL):
        missing = rng.choices(range(5), (45, 25, 12, 8, 10))[0]
        wrong_label = rng.random() < 0.25
        tilt = math.radians(rng.uniform(-30, 30)) if rng.random() < 0.25 else 0.0
        scratch = rng.random() < 0.2
        root = ElementTree.fromstring(item_sdf(rng, missing, wrong_label, tilt, scratch))
        model, link = root.find("model"), root.find("model/link")
        model.set("name", f"it_{k}")
        model.find("static").text = "true"
        ElementTree.SubElement(model, "pose").text = f"{k * 0.1} 3 -2 0 0 0"
        part = {v.get("name"): v for v in link.findall("visual")}
        cover = rng.choices(COVERS, [q[0] for q in COVERS])[0][1]
        if cover:
            base = tuple(0.82 * c for c in cover)
            new = [((0.86, 0.86, 0.83), cover, 0.12), ((0.70, 0.71, 0.70), base, 0.12)]
            uri = recoloured(folder, "housing", k, new)
            part["housing"].find("geometry/mesh/uri").text = uri
        _, head, recess, shine = rng.choices(HEADS, [q[0] for q in HEADS])[0]
        screws = [v for n, v in part.items() if n.startswith("screw")]
        if head and screws:
            new = [((0.11, 0.11, 0.12), head, shine), ((0.07, 0.08, 0.08), recess, shine / 2)]
            uri = recoloured(folder, "screw", k, new)
            for v in screws:
                v.find("geometry/mesh/uri").text = uri
        places = [tuple(float(q) for q in v.findtext("pose").split()[:2]) for v in screws]
        out.append((ElementTree.tostring(model, encoding="unicode"), places))
    return out


def arrange(rng, pool, cam, head):
    """Items under the camera: [(item, x, y, yaw)] and the boxes of the screw heads in pixels."""
    n = rng.choices(range(4), (4, 40, 40, 16))[0]
    size = (ITEM[0] * 1000 + 3, ITEM[1] * 1000 + 3)
    edge = np.array([(a * ITEM[0] / 2, b * ITEM[1] / 2, 0) for a in (-1, 1) for b in (-1, 1)])

    def rect(place):
        _, x, y, yaw = place
        return (x * 1000, y * 1000), size, math.degrees(yaw)

    def overlap(a, b):
        return cv2.rotatedRectangleIntersection(rect(a), rect(b))[0]

    while True:
        placed, boxes, good = [], [], True
        for k in rng.sample(range(len(pool)), n):
            x, y = cam.x + rng.uniform(-0.165, 0.165), rng.uniform(-0.06, 0.06)
            if rng.random() < 0.5:   # lengthwise, as from the feeder
                yaw = rng.choice((0, math.pi)) + math.radians(rng.uniform(-14, 14))
            else:
                yaw = rng.uniform(0, 2 * math.pi)
            place = (k, x, y, yaw)
            off_belt = abs(turned(edge, x, y, yaw)[:, 1]).max() > HALF_BELT
            if off_belt or any(overlap(place, q) for q in placed):
                good = False
                break
            placed.append(place)
            for sx, sy in pool[k][1]:
                p = turned(head + (sx, sy, 0), x, y, yaw)
                p[:, 2] += BELT_TOP
                q = cam.pixels(p)
                x0, y0, x1, y1 = *q.min(0), *q.max(0)
                a0, b0, a1, b1 = max(x0, 0), max(y0, 0), min(x1, cam.w), min(y1, cam.h)
                seen = max(a1 - a0, 0) * max(b1 - b0, 0) / ((x1 - x0) * (y1 - y0))
                if 0 < seen < 0.4:
                    good = False      # neither a screw nor no screw: take another arrangement
                elif seen:
                    boxes.append((a0, b0, a1, b1))
        if good:
            return placed, boxes


def expose(picture, rng, noise):
    """Exposure, sharpness and noise of a real camera, in the size that is saved."""
    a = cv2.resize(picture, SAVED, interpolation=cv2.INTER_AREA).astype(np.float32) / 255
    blur = rng.uniform(0, 1.1)
    if blur > 0.35:
        a = cv2.GaussianBlur(a, (0, 0), blur)
    a = np.clip(a * rng.uniform(0.65, 1.2), 0, 1) ** rng.uniform(0.8, 1.25)
    a = a + noise.normal(0, rng.uniform(0, 0.02), a.shape).astype(np.float32)
    return (np.clip(a, 0, 1) * 255).astype(np.uint8)


def simulate(number, out, pictures):
    """One world: start Gazebo, move the items, take the pictures, write the labels."""
    from gz.msgs10.boolean_pb2 import Boolean
    from gz.msgs10.image_pb2 import Image
    from gz.msgs10.light_pb2 import Light
    from gz.msgs10.pose_v_pb2 import Pose_V

    split, rng, noise = (
        WORLDS[number], random.Random(1000 + number), np.random.default_rng(1000 + number)
    )
    cam = Camera()
    mesh = (PKG / "models/item/meshes/screw.obj").read_text().splitlines()
    head = np.array([[float(q) for q in s.split()[1:4]] for s in mesh if s.startswith("v ")])
    folder = pathlib.Path(tempfile.mkdtemp(prefix="openplc_dataset_"))
    (folder / "dataset_item").mkdir()
    pool = make_pool(rng, folder / "dataset_item")

    root = ElementTree.parse(PKG / "worlds/sorting_cell.sdf").getroot()
    world = root.find("world")
    for i in world.findall("include"):
        if i.findtext("uri").endswith("pusher"):
            world.remove(i)
    ambient = rng.uniform(0.30, 0.50)
    blue = ambient * rng.uniform(0.92, 1.08)
    world.find("scene/ambient").text = f"{ambient:.2f} {ambient:.2f} {blue:.2f} 1"
    for side in (-1, 1):  # the two bar lights
        world.append(ElementTree.fromstring(f"""
            <light type="spot" name="bar_{side}">
              <pose>{cam.x} {side * 0.17} 1.0 0 0 0</pose>
              <diffuse>0 0 0 1</diffuse>
              <specular>0 0 0 1</specular>
              <attenuation>
                <range>2</range>
                <constant>0.6</constant><linear>0.4</linear><quadratic>0.5</quadratic>
              </attenuation>
              <direction>0 {-side * 0.56} -0.83</direction>
              <spot>
                <inner_angle>0.9</inner_angle><outer_angle>1.6</outer_angle><falloff>1</falloff>
              </spot>
            </light>"""))
    for text, _ in pool:
        world.append(ElementTree.fromstring(text))
    file = folder / "world.sdf"
    file.write_text(ElementTree.tostring(root, encoding="unicode"))

    os.environ["GZ_PARTITION"] = f"openplc_dataset_{os.getpid()}"
    os.environ["GZ_SIM_RESOURCE_PATH"] = f"{PKG / 'models'}:{folder}"
    log = open(folder / "gz.log", "w")
    gz = subprocess.Popen(
        ["gz", "sim", "-r", "-s", "--headless-rendering", str(file)],
        stdout=log,
        stderr=subprocess.STDOUT,
        start_new_session=True,
    )
    from gz.transport13 import Node  # reads the partition when it is made
    node, new, latest = Node(), threading.Condition(), [None]

    def on_picture(m):
        rgb = np.frombuffer(m.data, np.uint8).reshape(m.height, m.width, 3)
        with new:
            stamp = m.header.stamp.sec + m.header.stamp.nsec * 1e-9
            latest[0] = (stamp, rgb[:, :, ::-1].copy())
            new.notify()

    def ask(service, message, kind):
        for _ in range(3):
            done, answer = node.request(
                f"/world/sorting_cell/{service}", message, kind, Boolean, 3000
            )
            if done and answer.data:
                return
        raise RuntimeError(f"no answer from {service}")

    def photo(after=None):
        """Next picture; with after: one that was taken at least 40 ms of simulation later."""
        for _ in range(60):
            with new:
                latest[0] = None
                trigger.publish(Boolean(data=True))
                if new.wait_for(lambda: latest[0] is not None, 1.0):
                    if after is None or latest[0][0] >= after + 0.04:
                        return latest[0]
        raise RuntimeError("no picture from the camera")

    def relight():
        """Another hour of the day: direction, strength and colour of the lights."""
        a, up = rng.uniform(0, 2 * math.pi), math.radians(rng.uniform(38, 75))
        sun, warm = rng.uniform(0.30, 0.80), rng.uniform(0.94, 1.06)
        lamps = rng.choice((0, rng.uniform(0.15, 0.6)))
        flat = math.cos(up)
        down = (math.cos(a) * flat, math.sin(a) * flat, -math.sin(up))
        fill = rng.uniform(0.1, 0.35)
        side = (rng.uniform(-0.5, 0.5), rng.uniform(-0.8, 0.8), -0.5)
        for name, kind, strength, d, shadows in (
            ("hall_light", Light.DIRECTIONAL, sun, down, True),
            ("front_fill", Light.DIRECTIONAL, fill, side, False),
            ("bar_-1", Light.SPOT, lamps, (0, 0.56, -0.83), False),
            ("bar_1", Light.SPOT, lamps, (0, -0.56, -0.83), False),
        ):
            m = Light(name=name, type=kind, cast_shadows=shadows, intensity=1.0)
            m.range = 2.0 if kind == Light.SPOT else 0.0
            m.diffuse.r, m.diffuse.g, m.diffuse.b, m.diffuse.a = (
                strength * warm, strength, strength / warm, 1
            )
            m.specular.r = m.specular.g = m.specular.b = 0.5 * strength
            m.direction.x, m.direction.y, m.direction.z = d
            if kind == Light.SPOT:
                p = m.pose.position
                p.x, p.y, p.z = cam.x, -0.17 if name == "bar_-1" else 0.17, 1.0
                m.pose.orientation.w = 1
                m.attenuation_constant = 0.6
                m.attenuation_linear = 0.4
                m.attenuation_quadratic = 0.5
                m.spot_inner_angle, m.spot_outer_angle, m.spot_falloff = 0.9, 1.6, 1.0
            ask("light_config", m, Light)

    try:
        node.subscribe(Image, "/camera/image_raw", on_picture)
        trigger = node.advertise("/camera/trigger", Boolean)
        start = time.time()
        while not trigger.has_connections():
            if gz.poll() is not None or time.time() - start > 60:
                raise RuntimeError(
                    "Gazebo did not start:\n" + (folder / "gz.log").read_text()[-2000:]
                )
            time.sleep(0.2)
        stamp, _ = photo()
        shown, n_boxes = [], 0
        for i in range(pictures):
            if i % 4 == 0:
                relight()
            items, boxes = arrange(rng, pool, cam, head)
            m = Pose_V()
            now = {k for k, *_ in items}
            places = [(k, 0.1 * k, 3, -2, 0) for k, *_ in shown if k not in now]
            places += [(k, x, y, BELT_TOP, yaw) for k, x, y, yaw in items]
            for k, x, y, z, yaw in places:
                p = m.pose.add(name=f"it_{k}")
                p.position.x, p.position.y, p.position.z = x, y, z
                p.orientation.z, p.orientation.w = math.sin(yaw / 2), math.cos(yaw / 2)
            if len(m.pose):
                ask("set_pose_vector", m, Pose_V)
            shown = items
            # the first picture sets the clock, it may still show the old places
            stamp, _ = photo()
            stamp, picture = photo(after=stamp)
            name = f"{split}_{number}_{i:03d}"
            jpg, quality = out / "images" / split / f"{name}.jpg", [cv2.IMWRITE_JPEG_QUALITY, 85]
            cv2.imwrite(str(jpg), expose(picture, rng, noise), quality)
            lines = []
            for a, b, c, d in boxes:
                centre = f"{(a + c) / 2 / cam.w:.6f} {(b + d) / 2 / cam.h:.6f}"
                lines.append(f"0 {centre} {(c - a) / cam.w:.6f} {(d - b) / cam.h:.6f}\n")
            (out / "labels" / split / f"{name}.txt").write_text("".join(lines))
            n_boxes += len(boxes)
        seconds = time.time() - start
        print(
            f"world {number} ({split}): {pictures} pictures, {n_boxes} screws, {seconds:.0f} s",
            flush=True,
        )
    finally:
        os.killpg(gz.pid, signal.SIGINT)
        try:
            gz.wait(6)
        except subprocess.TimeoutExpired:
            os.killpg(gz.pid, signal.SIGKILL)
        shutil.rmtree(folder, ignore_errors=True)


def main():
    parser = argparse.ArgumentParser(
        description="Screw dataset from the simulated camera, YOLO format"
    )
    parser.add_argument("--out", type=pathlib.Path, default=HERE / "dataset", help="output folder")
    parser.add_argument("--pictures", type=int, default=PICTURES, help="pictures per world")
    every = list(range(len(WORLDS)))
    parser.add_argument(
        "--worlds", type=int, nargs="*", default=every, help="which worlds to make"
    )
    # one simulation, called by this program itself
    parser.add_argument("--world", type=int, help=argparse.SUPPRESS)
    a = parser.parse_args()
    out = a.out.resolve()
    if a.world is not None:
        simulate(a.world, out, a.pictures)
        sys.stdout.flush()
        os._exit(0)  # the threads of gz-transport do not have to be waited for

    if out.exists() and any(
        q.name not in ("images", "labels", "data.yaml") for q in out.iterdir()
    ):
        sys.exit(f"{out} holds other files, choose an empty folder")
    for kind in ("images", "labels"):
        shutil.rmtree(out / kind, ignore_errors=True)
        for split in ("train", "val", "test"):
            (out / kind / split).mkdir(parents=True)
    (out / "data.yaml").write_text(
        "# made by vision/make_dataset.py\n"
        "train: images/train\nval: images/val\ntest: images/test\n"
        f"names:\n  0: {CLASS}\n"
    )
    waiting, running, failed = list(a.worlds), [], []
    while waiting or running:
        while waiting and len(running) < AT_ONCE:
            k = waiting.pop(0)
            command = [sys.executable, __file__, "--world", str(k), "--out", str(out)]
            command += ["--pictures", str(a.pictures)]
            running.append((k, subprocess.Popen(command)))
        time.sleep(0.3)
        failed += [k for k, p in running if p.poll()]
        running = [(k, p) for k, p in running if p.poll() is None]
    if failed:
        sys.exit(f"worlds {failed} failed")
    pictures = list((out / "images").rglob("*.jpg"))
    archive = shutil.make_archive(str(out.parent / f"{out.name}_{CLASS}"), "zip", out)
    size = sum(q.stat().st_size for q in pictures) / 1e6
    print(f"{len(pictures)} pictures, {size:.1f} MB in {out}\nfor Colab: {archive}")


if __name__ == "__main__":
    main()
