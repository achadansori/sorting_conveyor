"""Collisions between all parts of the box.

Run: ../run_freecad.sh check_panel.py   (after ../enclosure/enclosure.py and panel.py)
"""
import itertools
import os
import pathlib
import sys

import FreeCAD as App
import Part

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import panel as p  # noqa: E402

V, B = App.Vector, p.BUILD


def load(name, move=(0, 0, 0)):
    s = Part.read(str(B / f"{name}.brep"))
    s.translate(V(*move))
    return s


sets = {
    "case": [("box", load("panel_case"))] + [(n, s) for n, s, _ in p.fittings()],
    "plate": [("plate", load("panel_plate"))] + [(n, s) for n, s, _ in p.rail_and_breaker()],
    "heat": [(n, s) for n, s, _ in p.heat()],
    "opi": [(n, s) for n, s, _ in p.opi()],
    "opi_base": [("base", load("panel_opi_base", (*p.OPI, 0)))],
    "opi_cover": [("cover", load("panel_opi_cover", (*p.OPI, 0)))],
    "guard": [(n, s) for n, s, _ in p.guard()],
    "guard_cover": [("cover", load("panel_guard_cover", (*p.GUARD, 0)))],
    "plc": [("base", load("base", p.PLC)), ("cover", load("cover_plain", p.PLC))],
}
print(
    "plate volume",
    round(sets["plate"][0][1].Volume / 1000, 1),
    "cm3, solids",
    len(sets["plate"][0][1].Solids),
)
bad = 0
for a, b in itertools.combinations(sets, 2):
    for (n, s), (m, t) in itertools.product(sets[a], sets[b]):
        if s.BoundBox.intersect(t.BoundBox):
            v = s.common(t).Volume
            if v > 0.01:
                bad += 1
                print(f"OVERLAP {a}/{n} - {b}/{m}: {v:.2f} mm3")
for a, l in sets.items():       # parts within the two boards
    if a in ("opi", "guard"):
        for (n, s), (m, t) in itertools.combinations(l, 2):
            if (
                s.BoundBox.intersect(t.BoundBox)
                and s.common(t).Volume > 0.01
                and "40 pin" not in (n, m)
            ):
                bad += 1
                print(f"OVERLAP in {a}: {n} - {m}: {s.common(t).Volume:.1f}")
# smallest distances of the printed parts to the boards, and of the Orange Pi to the plate


def near(a, b):
    return min(
        (s.distToShape(t)[0], n, m) for (n, s), (m, t) in itertools.product(sets[a], sets[b])
    )


for a, b in (
    ("opi_cover", "opi"), ("guard_cover", "guard"), ("opi", "plate"), ("opi_base", "opi"),
    ("plc", "opi_cover"), ("plc", "opi_base"), ("plc", "guard_cover"),
    ("opi_cover", "guard_cover"), ("guard", "plate"),
):
    d = near(a, b)
    print(f"{a} - {b}: {d[0]:.2f} mm ({d[1]} / {d[2]})")
comps = [(n, s) for n, s in sets["opi"] if "PCB" not in n]
d = min((s.distToShape(sets["opi_base"][0][1])[0], n) for n, s in comps)
print(f"opi_base - component: {d[0]:.2f} mm ({d[1]})")
d = sorted(
    (s.distToShape([s for n, s in sets["heat"] if n.startswith("Aluminium block")][0])[0], n)
    for n, s in comps
)[:3]
print("block - components:", [(round(x, 2), n) for x, n in d])
# room for plugs: boxes in front of each used connector that must stay free
ox, oy = p.OPI
gx, gy = p.GUARD
plug = {
    "LAN plugs": Part.makeBox(30, 45, 14, V(ox + 10, oy - 8 - 45, 4)),
    "USB-C plug": Part.makeBox(8, 28, 13, V(ox + 0.3, oy - 6 - 28, 5)),
    "USB3 plugs": Part.makeBox(15, 40, 15, V(ox + 23, oy + 76, 2.5)),
    "guard plugs": Part.makeBox(78, 20, 15.5, V(gx + 9, gy - 22.2, p.G_Z + p.G_T)),
    "PLC LAN plug": Part.makeBox(
        14, 45, 14, V(p.PLC[0] + 150.5, p.PLC[1] - 0.4 - 45, p.PLC[2] + 0.5)
    ),
}
for n, s in plug.items():
    hits = [
        (a, m, round(s.common(t).Volume, 1))
        for a, l in sets.items()
        for m, t in l
        if s.BoundBox.intersect(t.BoundBox) and s.common(t).Volume > 0.5
    ]
    print("free" if not hits else "BLOCKED", n, hits)
top = max(s.BoundBox.ZMax for a, l in sets.items() if a != "case" for _, s in l)
print(f"highest part {top:.1f} mm above the plate, door at {p.ZDOOR} mm; overlaps: {bad}")
sys.stdout.flush()
os._exit(1 if bad else 0)
