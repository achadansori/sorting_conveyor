"""Printable DIN-rail enclosure for the OpenPLC PCB: base, cover and rail clip -> stl/, step/

The shapes also go to ../build/*.brep for the other scripts.
Run: ../run_freecad.sh enclosure.py
Units mm. x, y = PCB coordinates (origin bottom left), z = 0 is the bottom face of the PCB. The
cover drops on from above.
Fits a 220 x 220 mm printer bed. Hardware: only M3 screws and nuts, 1.75 mm clear filament as light
guides.
"""
import json
import math
import os
import pathlib
import sys
import time
import traceback

import FreeCAD as App
import MeshPart
import Part

HERE = pathlib.Path(__file__).resolve().parent
BUILD = HERE.parent / "build"
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
V = App.Vector
bbox = json.loads((HERE / "pcb_bbox.json").read_text())
labels = json.loads((HERE.parent / "controller/build/route.json").read_text())
groups, labels = labels["groups"], {k: v.split() for k, v in labels["labels"].items()}

# ---- parameters ---------------------------------------------------------------------------------
L, W = 200.0, 107.0           # PCB
GAP, WALL, ROOF = 0.6, 2.4, 2.4  # PCB edge to cover, side wall, top plate
TOP = 17.0                    # inside of the top plate; the relay is 16.0 high
FLOOR_TOP, FLOOR = -7.0, 3.0  # space for the solder side, floor thickness
BOT = FLOOR_TOP - FLOOR
HOLES = [(5.08, 5.08), (194.92, 5.08), (5.08, 101.93), (194.92, 101.93)]
SIDE = [25.0, 82.0]           # y of the cover screws
SCREW, NUT = 3.4, 5.8         # M3 clearance hole, nut across flats + 0.3
CLIPS, RAIL_Y = (52.0, 148.0), 50.0
OUT = GAP + WALL
DEPTH = 0.6                   # engraving

# x of pin 1 and signed pitch, read from the pads of the finished PCB
pins = {
    "J14": (12.06, 3.81),
    "J15": (40.00, 3.81),
    "J12": (60.32, 3.81),
    "J8": (105.54, 3.81),
    "J1": (24.13, -5.08),
    "J2": (38.10, -5.08),
    "J13": (52.07, -5.08),
    "J11": (130.17, -3.81),
    "J9": (143.76, -5.08),
    "J10": (186.05, -3.81),
}
bays_low = [("J14",), ("J15",), ("J12",), ("J8",)]  # plug recesses on the lower edge
bays_high = [("J1", "J2", "J13"), ("J11", "J9", "J10")]            # and on the upper edge
leds = {
    "LED1": "PWR",
    "LED2": "RUN",
    "LED3": "COM",
    "LED4": "ERR",
    "LED21": "RLY",
    **{f"LED{4 + i}": f"DI{i}" for i in range(1, 9)},
    **{f"LED{12 + i}": f"DO{i}" for i in range(1, 9)},
}
buttons = {"SW1": "RST", "SW2": "BOOT", "SW3": "USER"}
roof_vents = [(x, 55, 75) for x in (9, 13.5, 18, 22.5, 27, 31.5, 36)] + [
    (x, 70, 84) for x in (142, 146.5, 151, 155.5, 168.5, 172.5)
]
floor_vents = [
    (x, 77, 91) for x in (13.5, 18, 22.5, 27, 31.5, 36, 142, 146.5, 151, 155.5, 168.5, 172.5)
]
pillars = [
    (35.5, 8), (55.9, 8), (100, 8), (146, 14), (28.3, 99), (57.8, 95), (108, 100), (134, 99),
    (148.1, 99), (100, 80), (30, 40), (125, 40), (185, 50),
]


def box(x0, y0, z0, x1, y1, z1):
    return Part.makeBox(x1 - x0, y1 - y0, z1 - z0, V(x0, y0, z0))


def cyl(x, y, z0, z1, d):
    return Part.makeCylinder(d / 2, z1 - z0, V(x, y, z0))


def rbox(x0, y0, z0, x1, y1, z1, r):
    b = box(x0, y0, z0, x1, y1, z1)
    return b.makeFillet(r, [e for e in b.Edges if abs(e.Vertexes[0].Z - e.Vertexes[-1].Z) > 0.1])


def hexagon(af, h, base, axis, turn=0):
    r = af / 3 ** 0.5
    p = [
        V(r * math.cos(math.radians(60 * i + turn)), r * math.sin(math.radians(60 * i + turn)), 0)
        for i in range(7)
    ]
    s = Part.Face(Part.makePolygon(p)).extrude(V(0, 0, h))
    s.Placement = App.Placement(base, App.Rotation(V(0, 0, 1), axis))
    return s


def text(s, x, y, cap, rot=0, align="c"):
    """Flat faces of a text.

    (x, y) is the middle of the text, or its left / right end for align l / r.
    """
    k = cap / 0.729  # DejaVu Bold: capital height / font size
    faces = [
        Part.makeFace(ws, "Part::FaceMakerBullseye")
        for ws in Part.makeWireString(s, FONT, 10, 0)
        if ws
    ]
    c = Part.makeCompound(faces)
    b = c.BoundBox
    c.translate(
        V(
            -b.XMin - {"c": b.XLength / 2, "l": 0, "r": b.XLength}[align],
            -b.YMin - (b.YLength / 2),
            0,
        )
    )
    c.scale(cap / b.YLength if len(s) else k)
    c.rotate(V(), V(0, 0, 1), rot)
    c.translate(V(x, y, 0))
    return c


def base():
    s = rbox(-OUT, -OUT, BOT, L + OUT, W + OUT, FLOOR_TOP, 3)
    s = s.makeChamfer(
        0.6,
        [
            e
            for e in s.Edges
            if abs(e.BoundBox.ZMax - BOT) < 1e-6 and abs(e.BoundBox.ZMin - BOT) < 1e-6
        ],
    )
    g = GAP - 0.3
    add = [
        rbox(-g, -g, FLOOR_TOP - 0.5, L + g, W + g, -0.4, 1).cut(
            box(2 - g, 2 - g, FLOOR_TOP - 1, L + g - 2, W + g - 2, 1)
        )
    ]
    add += [cyl(x, y, FLOOR_TOP - 0.5, 0, 9.5) for x, y in HOLES] + [
        cyl(x, y, FLOOR_TOP - 0.5, -0.1, 5) for x, y in pillars
    ]
    for y in SIDE:
        add += [
            box(-g, y - 5.5, FLOOR_TOP - 0.5, 7, y + 5.5, -0.5),
            box(L - 7, y - 5.5, FLOOR_TOP - 0.5, L + g, y + 5.5, -0.5),
        ]
    s = s.multiFuse(add)
    # bosses must not stick out of the base wall
    limit = rbox(-g, -g, FLOOR_TOP, L + g, W + g, 1, 1)
    s = s.cut(rbox(-OUT - 5, -OUT - 5, FLOOR_TOP, L + OUT + 5, W + OUT + 5, 2, 1).cut(limit))
    cut = [box(148, -2, -2.6, 181, 2.2, 1)]  # solder tabs of the USB and RJ45 sockets
    for x, y in HOLES:
        cut += [cyl(x, y, BOT - 1, 1, SCREW), hexagon(NUT, 4.0, V(x, y, BOT), V(0, 0, 1))]
    for y in SIDE:
        cut += [
            Part.makeCylinder(SCREW / 2, 9, V(-1, y, -3.6), V(1, 0, 0)),
            box(2.2, y - NUT / 2, -6.85, 4.9, y + NUT / 2, 1),
            Part.makeCylinder(SCREW / 2, 9, V(L + 1, y, -3.6), V(-1, 0, 0)),
            box(L - 4.9, y - NUT / 2, -6.85, L - 2.2, y + NUT / 2, 1),
        ]
    for cx in CLIPS:
        for x, y in clip_screws(cx):
            cut += [
                cyl(x, y, BOT - 1, 0, SCREW),
                Part.makeCone(SCREW / 2, 3.2, 1.75, V(x, y, FLOOR_TOP - 1.75)),
            ]
    cut += [box(x - 1, y0, BOT - 1, x + 1, y1, FLOOR_TOP + 0.1) for x, y0, y1 in floor_vents]
    return s.cut(cut).removeSplitter()


def clip_screws(cx):
    return [(cx + a, RAIL_Y + u) for a in (-39, 39) for u in (-36, 4)]


def place_led_labels(taken):
    """Puts every LED name next to its hole without touching another hole, name or vent."""
    pos = {r: ((bbox[r][0] + bbox[r][3]) / 2, (bbox[r][1] + bbox[r][4]) / 2) for r in leds}
    cap, size = 2.6, {r: text(n, 0, 0, 2.6).BoundBox for r, n in leds.items()}
    holes = [(x - 1.5, y - 1.5, x + 1.5, y + 1.5) for x, y in pos.values()]

    def hit(a, b):
        return a[0] < b[2] + 0.4 and b[0] < a[2] + 0.4 and a[1] < b[3] + 0.4 and b[1] < a[3] + 0.4

    choice = {}
    for r in leds:
        x, y = pos[r]
        w, h = size[r].XLength / 2, cap / 2
        slide = [k * w / 4 for k in (0, 1, -1, 2, -2, 3, -3, 4, -4)]
        c = [(x + dx, y + v) for v in (2.0 + h, -2.0 - h) for dx in slide] + [
            (x + v, y + dy) for v in (2.1 + w, -2.1 - w) for dy in (0, 0.8, -0.8, 1.6, -1.6)
        ]
        choice[r] = [
            q
            for q in c
            if not any(hit((q[0] - w, q[1] - h, q[0] + w, q[1] + h), t) for t in holes + taken)
        ]
    order, out = sorted(leds, key=lambda r: len(choice[r])), {}

    def solve(i):
        if i == len(order):
            return True
        r = order[i]
        w, h = size[r].XLength / 2, cap / 2
        for q in choice[r]:
            b = (q[0] - w, q[1] - h, q[0] + w, q[1] + h)
            if not any(hit(b, o[1]) for o in out.values()):
                out[r] = (q, b)
                if solve(i + 1):
                    return True
                del out[r]
        return False

    if not solve(0):
        places = {leds[r]: len(c) for r, c in choice.items()}
        raise SystemExit(f"no room for the LED names, free places: {places}")
    return pos, {r: v[0] for r, v in out.items()}


def cover():
    s = rbox(-OUT, -OUT, FLOOR_TOP, L + OUT, W + OUT, TOP + ROOF, 3)
    s = s.makeChamfer(1.0, [e for e in s.Edges if e.BoundBox.ZMin > TOP + ROOF - 1e-6])
    s = s.cut(rbox(-GAP, -GAP, FLOOR_TOP - 1, L + GAP, W + GAP, TOP, 1))
    add, cut = [], []
    for bays, low in ((bays_low, True), (bays_high, False)):
        for refs in bays:
            q = [bbox[r] for r in refs]
            a, b = min(v[0] for v in q) - 1, max(v[3] for v in q) + 1
            if low:
                # the panel ends just behind the face of the sockets
                f = max(v[1] for v in q) + 0.1
                add.append(box(a - 1.6, -GAP - 0.5, 2.1, b + 1.6, f + 2, TOP + 0.5))
                cut.append(box(a, -OUT - 5, -1.0, b, f, TOP + ROOF + 1))
                cut += [box(v[0] - 0.5, -OUT - 5, -2.5, v[3] + 0.5, f + 3, v[5] + 0.4) for v in q]
            else:
                f = min(v[4] for v in q) - 0.1
                add.append(box(a - 1.6, f - 2, 2.1, b + 1.6, W + GAP + 0.5, TOP + 0.5))
                cut.append(box(a, f, -1.0, b, W + OUT + 5, TOP + ROOF + 1))
                cut += [
                    box(v[0] - 0.5, f - 3, -2.5, v[3] + 0.5, W + OUT + 5, v[5] + 0.4) for v in q
                ]
    # RJ45 and USB-C windows, the USB window lets the plug body in
    r, u = bbox["J5"], bbox["J6"]
    cut.append(box(r[0] - 0.6, -OUT - 1, r[2] + 1.6, r[3] + 0.6, 0, r[5] + 0.7))
    c = (u[0] + u[3]) / 2
    w = Part.makeBox(13, 6, 8.4, V(c - 6.5, -5.5, -1.0))
    cut.append(
        w.makeFillet(2, [e for e in w.Edges if abs(e.Vertexes[0].Y - e.Vertexes[-1].Y) > 1])
    )
    # ribbon cable to the PC (J7): closed shelf around the header, open to the edge
    j = bbox["J7"]
    add.append(box(57.8, 96.2, j[5] + 0.4, 83.6, W + GAP + 0.5, TOP + 0.5))
    cut += [
        box(59.0, 97.4, j[5] + 1.7, 82.4, W + OUT + 5, TOP + ROOF + 1),
        box(j[0] - 0.2, j[1] - 0.2, j[5], j[3] + 0.2, j[4] + 0.2, TOP),
    ]
    # SWD header (J3): shaft for a normal jumper wire plug
    add.append(box(82.7, 101.7, 4.8, 102.2, W + GAP + 0.5, TOP + 0.5))
    cut.append(box(83.9, 102.9, 4, 101.0, W + GAP, TOP + ROOF + 1))
    # expansion header (J4): thin line on the inside, cut it out when the header is used
    cut.append(
        box(59.5, 91.2, TOP - 1, 82.7, 95.6, TOP + ROOF - 0.6).cut(
            box(60.5, 92.2, TOP - 2, 81.7, 94.6, TOP + ROOF)
        )
    )
    # buttons: press with a pen or a small screwdriver
    for ref in buttons:
        x, y = (bbox[ref][0] + bbox[ref][3]) / 2, (bbox[ref][1] + bbox[ref][4]) / 2
        add.append(cyl(x, y, bbox[ref][5] + 1.1, TOP + 0.5, 6.2))
        cut += [
            cyl(x, y, 0, TOP + ROOF + 1, 3.4),
            Part.makeCone(1.7, 2.7, 1.0, V(x, y, TOP + ROOF - 1)),
        ]
    # engraving
    marks, taken = [], []

    def put(*a, **k):
        t = text(*a, **k)
        b = t.BoundBox
        taken.append((b.XMin, b.YMin, b.XMax, b.YMax))
        marks.append(t)

    for ref, (x, step) in pins.items():
        low = ref in ("J14", "J15", "J12", "J8")
        for i, name in enumerate(labels[ref]):
            put(name, x + i * step, 3.4 if low else 103.2, 2.8, rot=90, align="l" if low else "r")
        n = len(labels[ref])
        y = 18.5 if low else {"J11": 90.2, "J9": 86.6, "J10": 92.4}.get(ref, 89.8)
        put(
            {"J1": "24V IN"}.get(ref, groups[ref]),
            x + (n - 1) / 2 * step,
            y,
            2.4 if ref in ("J1", "J2", "J13") else 2.6,
        )
    for ref, name in buttons.items():
        put(name, (bbox[ref][0] + bbox[ref][3]) / 2, 90.8 if ref == "SW2" else 93.8, 2.2)
    # the relay terminals are only 0.76 mm away from +5 V on the PCB
    put("MAX 30VDC", 47.0, 86.2, 2.0)
    put("SWD", 106.2, 105.2, 2.6)
    put("PC LINK", 71.1, 93.4, 2.2)
    put("EXPANSION", 71.1, 88.6, 2.2)
    put("ETHERNET", 157.5, 3.4, 2.6)
    put("USB", 174.0, 3.4, 2.6)
    for i, (t, cap) in enumerate(
        (("OPENPLC CONTROLLER", 5.0), ("STM32F407VGT6", 3.4), ("REV 0.1", 3.0))
    ):
        put(t, 155, 65 - 7.5 * i, cap)
    taken += [(x - 1, y0, x + 1, y1) for x, y0, y1 in roof_vents]
    taken += [
        (
            (q[0] + q[3]) / 2 - 2.8,
            (q[1] + q[4]) / 2 - 2.8,
            (q[0] + q[3]) / 2 + 2.8,
            (q[1] + q[4]) / 2 + 2.8,
        )
        for q in (bbox[b] for b in buttons)
    ]
    for i, a in enumerate(taken):
        for b in taken[i + 1:]:
            if a[0] < b[2] + 0.3 and b[0] < a[2] + 0.3 and a[1] < b[3] + 0.3 and b[1] < a[3] + 0.3:
                pair = [[round(v, 1) for v in q] for q in (a, b)]
                raise SystemExit(f"texts or openings touch: {pair}")
    pos, names = place_led_labels(taken)
    marks += [text(leds[r], *names[r], 2.6) for r in leds]
    # light guides: 1.75 mm clear filament; no sleeve next to the relay
    for r, (x, y) in pos.items():
        if r != "LED21":
            add.append(cyl(x, y, 10.6, TOP + 0.5, 3.8))
        cut.append(cyl(x, y, 9, TOP + ROOF + 1, 2.0))
    cut += [box(x - 1, y0, TOP - 1, x + 1, y1, TOP + ROOF + 1) for x, y0, y1 in roof_vents]
    for y in SIDE:
        cut += [
            Part.makeCylinder(SCREW / 2, 6, V(-OUT - 1, y, -3.6), V(1, 0, 0)),
            Part.makeCylinder(SCREW / 2, 6, V(L + OUT + 1, y, -3.6), V(-1, 0, 0)),
        ]
    s = s.multiFuse(add).cut(cut)
    s.exportBrep(str(BUILD / "cover_plain.brep"))  # without engraving, for the collision check
    ink = []
    for m in marks:
        m.translate(V(0, 0, TOP + ROOF - DEPTH))
        ink += [f.extrude(V(0, 0, DEPTH + 1)) for f in m.Faces]
    return s.cut(ink).removeSplitter()


def clip(cx=0.0):
    """Rail clip in one piece: fixed hook above, spring-loaded latch below.

    Flat side down when printing.
    """
    t = 5.0

    def plate(x0, u0, x1, u1, w0=0.0, w1=t):
        return box(x0, u0, w0, x1, u1, w1)

    s = plate(-43, 4, 43, 23).multiFuse(
        [
            plate(-43, -50, -35, 5), plate(35, -50, 43, 5), plate(-7, -62, 7, -21),
            plate(-10, -23, 10, -12),
        ]
        + [plate(-36, u - 0.8, 36, u + 0.8) for u in (-27, -40)]
    )

    def prof(pts, x0, x1):
        return Part.Face(Part.makePolygon([V(x0, u, w) for u, w in [*pts, pts[0]]])).extrude(
            V(x1 - x0, 0, 0)
        )

    s = s.fuse(
        prof(
            [
                (17.8, t - 1), (17.8, t + 1.4), (15.5, t + 1.4), (15.5, t + 2.6), (17, t + 3.9),
                (23, t + 3.9), (23, t - 1),
            ],
            -43,
            43,
        )
    )
    s = s.fuse(
        prof(
            [
                (-17.7, t - 1), (-17.7, t + 1.4), (-15.7, t + 1.4), (-15.7, t + 2.0),
                (-18.2, t + 4.3), (-21.5, t + 4.3), (-21.5, t - 1),
            ],
            -10,
            10,
        )
    ).removeSplitter()
    root = [
        e
        for e in s.Edges
        if abs(e.Vertexes[0].Z - e.Vertexes[-1].Z) > 4.9 and any(
            abs(abs(e.Vertexes[0].X) - x) < 0.01 and abs(abs(e.Vertexes[0].Y - u) - 0.8) < 0.01
            for x in (7, 35)
            for u in (-27, -40)
        )
    ]
    s = s.makeFillet(1.0, root)
    cut = [plate(-3, -58.5, 3, -55.5, -1, t + 1)]  # slot for a screwdriver
    for x, y in clip_screws(0):
        cut += [
            cyl(x, y - RAIL_Y, -1, t + 5, SCREW),
            hexagon(NUT, 9, V(x, y - RAIL_Y, t - 2.6), V(0, 0, 1)),
        ]
    return s.cut(cut).removeSplitter(), len(root)


def clip_placement(cx):
    # local (x, u, w) -> x, y = RAIL_Y + u, z = BOT - w: mirrored in z, which equals a turn because
    # the clip is symmetric in x
    return App.Placement(V(cx, RAIL_Y, BOT), App.Rotation(V(0, 1, 0), 180))


def main():
    for d in (BUILD, HERE / "stl", HERE / "step"):
        d.mkdir(exist_ok=True)
    for name, make in (("base", base), ("cover", cover), ("rail_clip", lambda: clip()[0])):
        t0 = time.time()
        s = make()
        s = s.Solids[0] if len(s.Solids) == 1 else s
        s.exportBrep(str(BUILD / f"{name}.brep"))
        s.exportStep(str(HERE / f"step/openplc_{name}.step"))
        p = s.copy()
        if name == "cover":  # print orientation: top plate on the bed
            p.rotate(V(L / 2, W / 2, 0), V(1, 0, 0), 180)
        p.translate(V(-p.BoundBox.XMin, -p.BoundBox.YMin, -p.BoundBox.ZMin))
        m = MeshPart.meshFromShape(Shape=p, LinearDeflection=0.05, AngularDeflection=0.35)
        m.write(str(HERE / f"stl/openplc_{name}.stl"))
        b = p.BoundBox
        print(
            f"{name}: {b.XLength:.1f} x {b.YLength:.1f} x {b.ZLength:.1f} mm,"
            f" solids {len(s.Solids)}, valid {s.isValid()}, volume {s.Volume / 1000:.1f} cm3,"
            f" mesh solid {m.isSolid()}, {time.time() - t0:.0f} s",
            flush=True,
        )


# FreeCAD runs a script under its file name, not as __main__
if pathlib.Path(sys.argv[-1]).name == "enclosure.py":
    try:
        main()
    except BaseException:  # FreeCAD hides SystemExit and carries on after an error
        traceback.print_exc()
        os._exit(1)
