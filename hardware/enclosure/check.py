"""Collision check of the enclosure against every part of the PCB.

Run: ../run_freecad.sh check.py   (CHECK=0..3 selects one quarter of the parts, so that four can
run at once)
"""
import json
import os
import pathlib
import sys
import time

import FreeCAD as App
import Part

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import enclosure as e  # noqa: E402

V = App.Vector
t0 = time.time()
job = int(os.environ.get("CHECK", "0"))


def load(n):
    return Part.read(str(e.BUILD / f"{n}.brep"))


cover, base = load("cover_plain"), load("base")
bbox = json.loads((HERE / "pcb_bbox.json").read_text())


def box(b, m=0.0, down=0.0):
    return Part.makeBox(
        b[3] - b[0] + 2 * m,
        b[4] - b[1] + 2 * m,
        b[5] - b[2] + 2 * m + down,
        V(b[0] - m, b[1] - m, b[2] - m - down),
    )


names = sorted(r for r in bbox if r != "Board")[job::4]
suspects = []
for r in names:
    # a part stretched downwards stands for all positions of the cover while it is lowered
    for what, shape, probe in (
        ("cover", cover, box(bbox[r], 0.2, 30)),
        ("base", base, box(bbox[r], 0.2) if bbox[r][2] < 0.2 else None),
    ):
        if probe is not None:
            c = shape.common(probe)
            if c.Volume > 1e-3:
                suspects.append((what, r, c.Volume, c.BoundBox))
print(f"job {job}: {len(names)} parts, {len(suspects)} closer than 0.2 mm (box check)")
if suspects:
    doc = App.openDocument(str(HERE / "openplc_pcb.FCStd"))
    for what, r, v, b in suspects:
        s = doc.getObject(f"P_{r}").Shape
        shape = cover if what == "cover" else base
        hit = sum(shape.common(q).Volume for q in s.Solids) if s.Solids else -1
        print(
            f"  {what} / {r}: box overlap {v:.2f} mm3 at x {b.XMin:.1f}..{b.XMax:.1f}"
            f" y {b.YMin:.1f}..{b.YMax:.1f} z {b.ZMin:.1f}..{b.ZMax:.1f};"
            f" real overlap {hit:.3f} mm3"
        )
if job == 0:
    clip = load("rail_clip")
    print("cover / base", round(cover.common(base).Volume, 4))
    board = box(bbox["Board"])
    for x, y in e.HOLES:
        board = board.cut(e.cyl(x, y, -1, 3, 3.2))
    print(
        "cover / board",
        round(cover.common(board).Volume, 4),
        " base / board",
        round(base.common(board).Volume, 4),
    )
    rail = e.box(-20, e.RAIL_Y - 17.5, e.BOT - 6, 220, e.RAIL_Y + 17.5, e.BOT - 5)
    for cx in e.CLIPS:
        c = clip.copy()
        c.Placement = e.clip_placement(cx)
        b = c.BoundBox
        print(
            f"clip {cx}: base {c.common(base).Volume:.4f} rail {c.common(rail).Volume:.4f}"
            f" z {b.ZMin:.1f}..{b.ZMax:.1f} y {b.YMin:.1f}..{b.YMax:.1f}"
        )
    # plugs: as wide as the socket, the high part starts at the face of the socket (5.08: 15 mm,
    # 3.81: 11.1 mm high)
    for ref, (x, step) in e.pins.items():
        b, low = bbox[ref], ref in ("J14", "J15", "J12", "J8")
        h = 15.5 if abs(step) > 5 else 11.6
        p = (
            e.box(b[0], b[1] - 12, 0.6, b[3], b[1] + 0.05, 0.6 + h)
            if low
            else e.box(b[0], b[4] - 0.05, 0.6, b[3], b[4] + 12, 0.6 + h)
        )
        v = cover.common(p).Volume + base.common(p).Volume
        up = p.copy()
        up.translate(V(0, 0, 20))
        free = cover.common(up).Volume < 1e-6
        print(f"plug {ref}: overlap {v:.3f}, screws reachable from above {free}")
print(f"done {time.time() - t0:.0f} s")
