"""One industrial box: OpenPLC board, Orange Pi 5 Plus and 24 V protection board in a steel box.

Run: ../run_freecad.sh panel.py   -> stl/, step/, template/*.dxf, ../build/panel_*.brep
Units mm. Origin = lower left corner of the mounting plate, z = 0 is its front face, x right, y up,
z towards the door.
"""
import json
import os
import pathlib
import sys
import traceback

import FreeCAD as App
import MeshPart
import Part

HERE = pathlib.Path(__file__).resolve().parent
BUILD = HERE.parent / "build"
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
V = App.Vector

# ---- box and plate: measure the box you bought and change these ---------------------------------
BOX = (300.0, 400.0, 200.0)      # outside width, height, depth
STEEL = 1.5
PLATE = (250.0, 350.0, 3.0)      # aluminium; carries the heat of the Orange Pi
BEHIND = 15.0                    # gap between plate and rear wall
BX, BY = -(BOX[0] - PLATE[0]) / 2, -(BOX[1] - PLATE[1]) / 2
ZBACK = -PLATE[2] - BEHIND - STEEL
ZDOOR = ZBACK + BOX[2]

# ---- Orange Pi 5 Plus, component side towards the plate
# u = x on the board, v = distance from the LAN edge
OPI = (12.0, 215.0)              # plate position of u = v = 0
OPI_L, OPI_W, OPI_T = 100.0, 75.0, 1.6
# from the official photos, +-0.3 mm
OPI_HOLES = [(3.0, 19.5), (90.5, 19.5), (3.0, 69.0), (90.5, 69.0)]
STAND = 18.0                     # plate to the component side
SOC, SOC_H = (58.9, 38.4), 1.7   # RK3588 centre; height above the board: measure it
BLOCK, BLOCK_H = 25.0, 15.0      # aluminium square bar 25 x 25, 15 long
PAD = STAND - BLOCK_H - SOC_H    # 1.3: a 1.5 mm thermal pad, slightly compressed
# name, u0, u1, v0, v1, height, colour (heights are estimates, positions from the photos)
METAL, BLACK = (0.75, 0.76, 0.78), (0.12, 0.12, 0.13)
OPI_PARTS = [
    ("USB-C 5V", 2.0, 6.5, -6.0, 10, 10, METAL),
    ("2x LAN 2.5G", 9.1, 40.8, -7, 20.5, 14, METAL),
    ("HDMI OUT 1", 46.8, 52.4, -8, 18.5, 15.5, METAL),
    ("HDMI OUT 2", 59.7, 65.3, -8, 18.5, 15.5, METAL),
    ("HDMI IN", 72.5, 78.7, -8, 18.5, 15.5, METAL),
    ("2x USB2", 84.2, 99.4, -7.7, 12.5, 16, METAL),
    ("RK3588", 47.3, 70.4, 26.8, 49.9, SOC_H, METAL),
    ("40 pin", 94.7, 99.9, 19.8, 70.8, 8.5, BLACK),
    ("IDC socket", 94.2, 100.4, 19.3, 71.3, 15, BLACK),
    ("2x USB3", 23.2, 37.6, 57, 75.6, 16, METAL),
    ("USB-C DP", 11.5, 20.4, 68, 76.7, 3.5, METAL),
    ("Audio", 75.5, 83, 62, 77, 5, BLACK),
    ("M.2 E", 0, 22.7, 31.7, 39.8, 4, BLACK),
    ("Debug UART", 0.2, 2.6, 23.2, 30.5, 8.5, BLACK),
    ("RAM 1", 76.4, 87, 34.7, 49.8, 1.1, BLACK),
    ("RAM 2", 56, 71, 57, 67.3, 1.1, BLACK),
    ("PMU", 31, 38.5, 41, 49, 1.0, BLACK),
    ("eMMC", 23.3, 41.5, 29, 40, 4.0, BLACK),
    ("USB hub", 2.3, 12, 52.5, 62, 1.2, BLACK),
    ("Fan/RTC", 6.6, 23.5, 23.3, 28.8, 5, (0.9, 0.9, 0.85)),
]
# the SSD sits above the board
OPI_BACK = [
    ("SSD NVMe 2280", 12, 92, 41.1, 63.1, 2.6, 6.2, (0.1, 0.35, 0.2)),
    ("SD slot", 70.9, 86, 61, 75.4, 0, 2.0, METAL),
]
# two bars bolted behind the plate lead the heat on to the rear wall; a soft 3 mm thermal pad fills
# the rest of the gap
BARS = [(5.0, 215.0, 135.0, 235.0), (5.0, 265.0, 135.0, 285.0)]  # plate x0, y0, x1, y1
BAR_T = BEHIND - 3.0
BAR_SCREWS = [(30.0, 225.0), (85.0, 225.0), (30.0, 275.0), (85.0, 275.0)]
FLOOR, POST = 3.0, 6.8
U0, U1, V0, V1 = -9.0, 109.0, -17.0, 88.0      # outline of the cradle
CEIL, ROOF, WALL = 31.0, 2.4, 2.4               # inside of the cover, thicknesses
COLS = [(U0 + 4.5, V0 + 4.5), (U1 - 4.5, V0 + 4.5), (U0 + 4.5, V1 - 4.5), (U1 - 4.5, V1 - 4.5)]
BASE_SCREWS = [(U0 + 3.5, 44.0), (U1 - 3.5, 44.0)]

# ---- protection board ---------------------------------------------------------------------------
GUARD, G = (140.0, 205.0), 100.0
G_HOLES = [(4.0, 4.0), (96.0, 4.0), (4.0, 96.0), (96.0, 96.0)]
G_Z, G_T = 10.0, 1.6
G_CEIL = G_Z + G_T + 30.0
GREEN, BLUE = (0.10, 0.45, 0.20), (0.15, 0.25, 0.65)
# places come from the real PCB (../guard/layout_guard.py); here only names, heights above the
# board and colours
_G = {
    r: (x0, x1, y0, y1)
    for r, (x0, y0, x1, y1) in json.loads(
        (HERE.parent / "guard/build/layout.json").read_text()
    )["bodies"].items()
}
G_PARTS = [
    (f"{r} {n}", *_G[r], h, k)
    for r, n, h, k in (
        ("J1", "24V IN", 10, GREEN),
        ("J3", "FIELD", 10, GREEN),
        ("J4", "PF", 10, GREEN),
        ("J2", "TO PLC", 10, GREEN),
        ("F1", "6.3A", 15, BLACK),
        ("F3", "4A", 15, BLACK),
        ("F2", "5A", 15, BLACK),
        ("RV1", "14D470K", 20, BLUE),
        ("RV2", "14D470K", 20, BLUE),
        ("RV3", "14D470K", 20, BLUE),
        ("GDT1", "90V", 9, METAL),
        ("D2", "MBR20100CT", 20, BLACK),
        ("D1", "5KP30A", 10, BLACK),
        ("D3", "SB560", 6, BLACK),
        ("R2", "1k 1W", 5, BLUE),
        ("SW1", "charge/drain", 20, METAL),
        ("R1", "33R 20W", 19, (0.92, 0.92, 0.88)),
    )
]
G_ROUND = [
    (f"{r} {n}", (_G[r][0] + _G[r][1]) / 2, (_G[r][2] + _G[r][3]) / 2, d, h, k)
    for r, n, d, h, k in [("C1", "470uF", 13, 26, BLACK)] + [
        (f"C{i}", "25F 2.7V", 16, 28, (0.10, 0.16, 0.30)) for i in range(2, 14)
    ]
]
G_SW = ((_G["SW1"][0] + _G["SW1"][1]) / 2, (_G["SW1"][2] + _G["SW1"][3]) / 2)

# ---- OpenPLC with its printed enclosure on a DIN rail, and a circuit breaker beside it ----------
PLC = (5.0, 43.0, 22.5)          # shift of the PCB coordinates; the rail lies on the plate
RAIL = (2.0, 248.0, PLC[1] + 50.0)
MCB = (211.0, 247.0)

# ---- holes in the lower wall: x, z, diameter, text ----------------------------------------------
LOW = [
    (0, 95, 20.5, "M20 24V IN"), (45, 95, 20.5, "M20 DI"), (90, 95, 20.5, "M20 DO"),
    (135, 95, 20.5, "M20 AI/AO"), (178, 95, 16.5, "M16 RS485"), (216, 95, 16.5, "M16 RELAY"),
    (252, 95, 6.5, "PE M6"), (10, 145, 24, "CAMERA LAN"), (60, 145, 24, "PLANT LAN"),
    (110, 145, 24, "LAN PLC"), (160, 145, 24, "SERVICE USB"), (205, 145, 12.5, "VENT M12"),
    (248, 145, 20.5, "M20 CAMERA I/O"),
]
STUDS = [
    (12.5, 12.5),
    (PLATE[0] - 12.5, 12.5),
    (12.5, PLATE[1] - 12.5),
    (PLATE[0] - 12.5, PLATE[1] - 12.5),
]
TIES = [(60, 18), (125, 18), (185, 18), (128, 178), (128, 320), (60, 332), (190, 332)]


def box(x0, y0, z0, x1, y1, z1):
    return Part.makeBox(x1 - x0, y1 - y0, z1 - z0, V(x0, y0, z0))


def cyl(x, y, z0, z1, d):
    return Part.makeCylinder(d / 2, z1 - z0, V(x, y, z0))


def rbox(x0, y0, z0, x1, y1, z1, r):
    b = box(x0, y0, z0, x1, y1, z1)
    return b.makeFillet(r, [e for e in b.Edges if abs(e.Vertexes[0].Z - e.Vertexes[-1].Z) > 0.1])


def hexa(x, y, z0, z1, af, turn=0):
    r = af / 3 ** 0.5
    p = [
        V(x, y, z0) + App.Rotation(V(0, 0, 1), 60 * i + turn).multVec(V(r, 0, 0)) for i in range(7)
    ]
    return Part.Face(Part.makePolygon(p)).extrude(V(0, 0, z1 - z0))


def fuse(a, *b):
    return a.multiFuse([s for s in b]).removeSplitter()


def text(s, x, y, z, size, depth):
    """Letters centred on x, y, going down from z."""
    faces = []
    for w in Part.makeWireString(s, FONT, size, 0):
        if w:
            faces.append(Part.makeFace(w, "Part::FaceMakerBullseye"))
    c = Part.makeCompound(faces)
    b = c.BoundBox
    c.translate(V(x - (b.XMin + b.XMax) / 2, y - (b.YMin + b.YMax) / 2, z - depth))
    return (
        [s for f in c.Faces for s in f.extrude(V(0, 0, depth + 1)).Solids], (b.XLength, b.YLength)
    )


def plate_holes():
    """x, y, diameter, use"""
    o, g = OPI, GUARD
    h = [(x, y, 7.0, "box stud") for x, y in STUDS]
    h += [(x, RAIL[2], 4.3, "DIN rail M4") for x in (30.0, 125.0, 229.0)]
    h += [(o[0] + u, o[1] + v, 8.0, "clearance for the Orange Pi screws") for u, v in OPI_HOLES]
    h += [(o[0] + u, o[1] + v, 3.4, "Orange Pi case M3") for u, v in COLS + BASE_SCREWS]
    h += [(o[0] + SOC[0], o[1] + SOC[1], 4.3, "heat block M4, countersunk at the back")]
    h += [(g[0] + u, g[1] + v, 3.4, "protection board M3") for u, v in G_HOLES]
    h += [(x, y, 4.3, "heat bar M4, countersunk at the front") for x, y in BAR_SCREWS]
    h += [(214.0, 18.0, 5.5, "PE M5")]
    h += [(x, y, 4.3, "cable tie mount M4") for x, y in TIES]
    return h


def plate():
    p = rbox(0, 0, -PLATE[2], PLATE[0], PLATE[1], 0, 4)
    p = p.cut(Part.makeCompound([cyl(x, y, -PLATE[2] - 1, 1, d) for x, y, d, _ in plate_holes()]))
    x, y = OPI[0] + SOC[0], OPI[1] + SOC[1]
    return p.cut(
        Part.makeCompound(
            [Part.makeCone(4.6, 2.1, 2.5, V(x, y, -PLATE[2]))]
            + [Part.makeCone(2.1, 4.6, 2.5, V(a, b, -2.5)) for a, b in BAR_SCREWS]
        )
    )


def case():
    w, h, d = BOX
    b = rbox(BX, BY, ZBACK, BX + w, BY + h, ZDOOR, 3).cut(
        box(BX + STEEL, BY + STEEL, ZBACK + STEEL, BX + w - STEEL, BY + h - STEEL, ZDOOR + 1)
    )
    lip = box(BX, BY, ZDOOR - STEEL, BX + w, BY + h, ZDOOR).cut(
        box(BX + 14, BY + 14, ZDOOR - 5, BX + w - 14, BY + h - 14, ZDOOR + 1)
    )
    studs = [cyl(x, y, ZBACK + STEEL, 5, 6) for x, y in STUDS] + [
        cyl(x, y, ZBACK + STEEL, -PLATE[2], 12) for x, y in STUDS
    ]
    lugs = [
        rbox(x - 12, y - 14, ZBACK, x + 12, y + 14, ZBACK + 2.5, 5).cut(
            cyl(x, y + s * 7, ZBACK - 1, ZBACK + 4, 8.5)
        )
        for x in (BX + 30, BX + w - 30)
        for y, s in ((BY - 8, -1), (BY + h + 8, 1))
    ]
    b = b.multiFuse([lip, *studs, *lugs])
    cuts = [Part.makeCylinder(dia / 2, 10, V(x, BY - 4, z), V(0, 1, 0)) for x, z, dia, _ in LOW]
    return b.cut(Part.makeCompound(cuts))


def door():
    w, h, _ = BOX
    z = ZDOOR + 1.5
    d = rbox(BX, BY, z, BX + w, BY + h, z + 18, 3).cut(
        box(BX + STEEL, BY + STEEL, z - 1, BX + w - STEEL, BY + h - STEEL, z + 18 - STEEL)
    )
    lock = cyl(BX + w - 22, BY + h / 2, z + 5, z + 24, 22)
    seal = box(BX + 6, BY + 6, z, BX + w - 6, BY + h - 6, z + 10).cut(
        box(BX + 16, BY + 16, z - 1, BX + w - 16, BY + h - 16, z + 11)
    )
    return d, lock, seal


def fittings():
    """Glands and connectors in the lower wall: (label, shape, colour)."""
    out, y = [], BY
    down, up = V(0, -1, 0), V(0, 1, 0)

    def c(x, z, d, length, axis, shift=0):
        return Part.makeCylinder(d / 2, length, V(x, y + shift, z), axis)

    for x, z, dia, name in LOW:
        if dia in (20.5, 16.5):
            k = 26 if dia == 20.5 else 21
            s = c(x, z, k, 6, down).multiFuse(
                [
                    c(x, z, k - 3, 20, down, -6),
                    c(x, z, dia - 0.5, 10, up),
                    c(x, z, k, 5, up, STEEL),
                ]
            )
            out.append((name, s.cut(c(x, z, dia * 0.5, 60, up, -30)), (0.18, 0.18, 0.2)))
        elif dia == 24:
            s = box(x - 13, y - 3, z - 15.5, x + 13, y, z + 15.5).multiFuse(
                [c(x, z, 23, 35, up), c(x, z, 25, 7, down, -3)]
            )
            out.append((name, s, (0.35, 0.36, 0.38)))
        elif dia == 6.5:
            out.append(
                (
                    name,
                    c(x, z, 6, 45, up, -22).multiFuse(
                        [c(x, z, 14, 3, down), c(x, z, 11, 5, down, -3), c(x, z, 11, 5, up, STEEL)]
                    ),
                    (0.85, 0.70, 0.25),
                )
            )
        else:
            out.append((name, c(x, z, 18, 7, down).fuse(c(x, z, 12, 9, up)), (0.18, 0.18, 0.2)))
    return out


def opi():
    """Orange Pi in place: (label, shape, colour)."""
    ox, oy = OPI
    b = rbox(ox, oy, STAND, ox + OPI_L, oy + OPI_W, STAND + OPI_T, 3)
    b = b.cut(
        Part.makeCompound([cyl(ox + u, oy + v, STAND - 1, STAND + 3, 3.2) for u, v in OPI_HOLES])
    )
    out = [("Orange Pi 5 Plus PCB", b, (0.05, 0.35, 0.62))]
    out += [
        (n, box(ox + a, oy + c, STAND - h, ox + b_, oy + d, STAND), k)
        for n, a, b_, c, d, h, k in OPI_PARTS
    ]
    top = STAND + OPI_T
    return out + [
        (n, box(ox + a, oy + c, top + l, ox + b_, oy + d, top + h), k)
        for n, a, b_, c, d, l, h, k in OPI_BACK
    ]


def heat():
    x, y = OPI[0] + SOC[0], OPI[1] + SOC[1]
    h = BLOCK / 2
    b = box(x - h, y - h, 0, x + h, y + h, BLOCK_H).cut(cyl(x, y, -1, 11, 3.3))
    z = -PLATE[2]
    bars = [
        (
            "Aluminium bar 20x12x130",
            box(a, c, z - BAR_T, b_, d, z).cut(
                Part.makeCompound([cyl(u, v, z - 10, z + 1, 3.3) for u, v in BAR_SCREWS])
            ),
            (0.80, 0.82, 0.85),
        )
        for a, c, b_, d in BARS
    ]
    bars += [
        ("Thermal pad 3 mm", box(a, c, z - BEHIND, b_, d, z - BAR_T), (0.45, 0.62, 0.85))
        for a, c, b_, d in BARS
    ]
    return bars + [
        ("Aluminium block 25x25x15", b, (0.80, 0.82, 0.85)),
        (
            "Thermal pad 1.5 mm",
            box(x - h, y - h, BLOCK_H, x + h, y + h, BLOCK_H + PAD),
            (0.45, 0.62, 0.85),
        ),
    ]


def cradle():
    """Printed base under the Orange Pi, local coordinates u, v."""
    ring = rbox(U0, V0, 0, U1, V1, FLOOR, 4).cut(
        box(U0 + 7, V0 + 7, -1, U1 - 7, V1 - 7, FLOOR + 1)
    )
    add = []
    for u, v in OPI_HOLES:
        a, b = (U0 + 3, u) if u < 50 else (u, U1 - 3)
        add += [
            box(a, v - 4.6, 0, b, v + 4.6, FLOOR),
            cyl(u, v, 0, FLOOR, 9.2),
            cyl(u, v, 0, STAND, POST),
        ]
    for u, v in BASE_SCREWS:
        add.append(cyl(u, v, 0, FLOOR, 9))
    for u, v in COLS:
        add.append(cyl(u, v, 0, CEIL, 8.6))
    b = fuse(ring, *add).common(rbox(U0, V0, 0, U1, V1, CEIL, 4))
    cut = []
    for u, v in OPI_HOLES:
        cut += [cyl(u, v, -1, STAND + 1, 4.0), hexa(u, v, -1, 2.8, 6.2, 90)]
    cut += [cyl(u, v, -1, CEIL + 1, 3.4) for u, v in COLS + BASE_SCREWS]
    cut += [Part.makeCone(1.7, 3.4, 1.7, V(u, v, FLOOR - 1.7)) for u, v in BASE_SCREWS]
    # pairs of slots for cable ties that hold the plugs; lower bar where the USB 3 plugs pass
    for u, v in [(4.2, V0), (17, V0), (33, V0), (92, V0), (16, V1 - 7), (30.4, V1 - 7)]:
        cut += [
            box(u - 6.5, v + 1.6, -1, u - 3.5, v + 5.4, 9),
            box(u + 3.5, v + 1.6, -1, u + 6.5, v + 5.4, 9),
        ]
    cut.append(box(21.5, V1 - 7.5, 1.4, 39.5, V1 + 1, 9))
    cut.append(box(94.0, 0, 1.4, 101.0, 80, STAND + 1))  # room for the flat cable socket
    return b.cut(Part.makeCompound(cut))


def cradle_cover():
    o = 0.3
    z0, zt = FLOOR + 0.3, CEIL + ROOF
    outer = rbox(U0 - WALL - o, V0, z0, U1 + WALL + o, V1, zt, 4)
    inner = box(U0 - o, V0 - 1, z0 - 1, U1 + o, V1 + 1, CEIL)
    ends = [box(U0, V0, 22.5, U1, V0 + WALL, CEIL), box(U0, V1 - WALL, 22.5, U1, V1, CEIL)]
    c = fuse(outer.cut(inner), *ends)
    cut = [cyl(u, v, CEIL - 9, zt + 1, 3.4) for u, v in COLS] + [
        cyl(u, v, 20, CEIL, 9.2) for u, v in COLS
    ]
    cut += [box(u - 1.5, 26, CEIL - 1, u + 1.5, 62, zt + 1) for u in range(8, 97, 7)]
    for u in (U0 - WALL - 1, U1 - 1):
        cut += [
            box(u, v - 1.5, 20 if u > 0 else 9, u + WALL + 2, v + 1.5, 28) for v in range(8, 72, 7)
        ]
    cut.append(box(U1 - 1, 17, z0 - 1, U1 + WALL + 2, 74, 15))  # flat cable of the 40 pin header
    notes, sizes = [], []
    for s, u, v, k in [
        ("ORANGE PI 5 PLUS", 50, 16.5, 5.0),
        ("5V", 4.2, -8, 3.2),
        ("LAN 1", 17, -8, 3.2),
        ("LAN 2", 33, -8, 3.2),
        ("HDMI", 62.5, -8, 3.2),
        ("USB2", 91, -8, 3.2),
        ("USB-C", 15, 81.5, 3.2),
        ("USB3", 31.5, 81.5, 3.2),
        ("SD", 78.5, 81.5, 3.2),
    ]:
        f, (w, h) = text(s, u, v, zt, k, 0.6)
        notes += f
        sizes.append((s, u, v, w, h))
    for i, a in enumerate(sizes):
        for b in sizes[:i]:
            assert abs(a[1] - b[1]) > (a[3] + b[3]) / 2 + 1 or abs(a[2] - b[2]) > (
                a[4] + b[4]
            ) / 2 + 1, (a, b)
    return c.cut(Part.makeCompound(cut)).cut(Part.makeCompound(notes))


def guard():
    gx, gy = GUARD
    b = rbox(gx, gy, G_Z, gx + G, gy + G, G_Z + G_T, 3).cut(
        Part.makeCompound([cyl(gx + u, gy + v, 0, 20, 3.4) for u, v in G_HOLES])
    )
    z = G_Z + G_T
    out = [("Protection PCB 100x100", b, (0.05, 0.35, 0.20))]
    out += [
        (n, box(gx + a, gy + c, z, gx + b_, gy + d, z + h), k) for n, a, b_, c, d, h, k in G_PARTS
    ]
    out += [(n, cyl(gx + u, gy + v, z, z + h, d), k) for n, u, v, d, h, k in G_ROUND]
    out += [
        (
            "Spacer M3, 10 mm",
            hexa(gx + u, gy + v, 0, G_Z, 5.5).cut(cyl(gx + u, gy + v, -1, 20, 2.6)),
            (0.85, 0.70, 0.25),
        )
        for u, v in G_HOLES
    ]
    return out


def guard_cover():
    o, zt, z = 0.6 + WALL, G_CEIL + ROOF, G_Z + G_T
    c = rbox(-o, -o, G_Z - 2, G + o, G + o, zt, 4).cut(
        box(-0.6, -0.6, 0, G + 0.6, G + 0.6, G_CEIL)
    )
    c = fuse(c, *[cyl(u, v, z + 0.1, G_CEIL + 1, 7) for u, v in G_HOLES])
    cut = [cyl(u, v, 0, zt + 1, 3.4) for u, v in G_HOLES]
    cut.append(box(8, -o - 1, 0, 88, 0.5, z + 17))                                        # plugs
    cut.append(cyl(*G_SW, G_CEIL - 1, zt + 1, 13))  # charge / discharge switch
    cut += [box(u - 1.5, 34, G_CEIL - 1, u + 1.5, 82, zt + 1) for u in range(10, 95, 7)]
    for y in (-o - 1, G + 0.4):
        cut += [
            box(u - 1.5, y, 32 if y < 0 else 16, u + 1.5, y + WALL + 1.4, 40)
            for u in range(12, 92, 7)
        ]
    notes = []
    for s, u, v, k in [
        ("24V PROTECTION", 34, 91, 4.6),
        ("DRAIN SUPERCAPS FIRST", 32.5, 25, 3.0),
        ("CHARGE", 87, 92.3, 3.0),
        ("DRAIN", 86, 84.6, 3.0),
        ("F2 5A", 19.3, 18, 2.8),
        ("F3 4A", 49.4, 18, 2.8),
        ("F1 6.3A", 79.4, 18, 2.8),
        ("TO PLC", 17.7, 5, 3.0),
        ("PF", 36.2, 5, 3.0),
        ("FIELD", 52.2, 5, 3.0),
        ("24V IN", 77.7, 5, 3.0),
    ]:
        notes += text(s, u, v, zt, k, 0.6)[0]
    return c.cut(Part.makeCompound(cut)).cut(Part.makeCompound(notes))


def rail_and_breaker():
    x0, x1, y = RAIL
    p = [
        (-17.5, 7.5), (17.5, 7.5), (17.5, 6.5), (13.5, 6.5), (13.5, 0), (-13.5, 0), (-13.5, 6.5),
        (-17.5, 6.5),
    ]
    q = [(-12.5, 7.5), (12.5, 7.5), (12.5, 1), (-12.5, 1)]

    def prof(k):
        return Part.Face(Part.makePolygon([V(x0, y + a, b) for a, b in [*k, k[0]]])).extrude(
            V(x1 - x0, 0, 0)
        )

    a, b = MCB
    m = box(a, y - 42, 9, b, y + 42, 50).multiFuse(
        [box(a, y - 22.5, 50, b, y + 22.5, 68), box(a + 6, y - 5, 68, b - 6, y + 5, 78)]
    )
    return [
        ("DIN rail 35 mm", prof(p).cut(prof(q)), (0.72, 0.74, 0.76)),
        ("MCB 2P 6A", m, (0.92, 0.93, 0.93)),
    ]


def dxf(path, items, outline):
    """Plain R12 file: circles and lines."""
    e = []
    for x, y, d in items:
        e.append(f"0\nCIRCLE\n8\nHOLES\n10\n{x:.3f}\n20\n{y:.3f}\n40\n{d / 2:.3f}")
    for (a, b), (c, d) in zip(outline, outline[1:] + outline[:1]):
        e.append(f"0\nLINE\n8\nOUTLINE\n10\n{a:.3f}\n20\n{b:.3f}\n11\n{c:.3f}\n21\n{d:.3f}")
    head = "0\nSECTION\n2\nHEADER\n9\n$ACADVER\n1\nAC1009\n9\n$INSUNITS\n70\n4\n0\nENDSEC\n"
    body = "0\nSECTION\n2\nENTITIES\n" + "\n".join(e) + "\n0\nENDSEC\n0\nEOF\n"
    path.write_text(head + body)


def main():
    for d in (BUILD, HERE / "stl", HERE / "step", HERE / "template"):
        d.mkdir(exist_ok=True)
    made = {
        "plate": plate(),
        "case": case(),
        "opi_base": cradle(),
        "opi_cover": cradle_cover(),
        "guard_cover": guard_cover(),
    }
    for n, s in made.items():
        b = s.BoundBox
        s.exportBrep(str(BUILD / f"panel_{n}.brep"))
        info = (
            f"{n}: {b.XLength:.1f} x {b.YLength:.1f} x {b.ZLength:.1f} mm,"
            f" solids {len(s.Solids)}, valid {s.isValid()}, volume {s.Volume / 1000:.1f} cm3"
        )
        if n in ("opi_base", "opi_cover", "guard_cover"):
            p = s.copy()
            if "cover" in n:
                p.rotate(V(0, 0, 0), V(1, 0, 0), 180)
            b = p.BoundBox
            p.translate(V(-b.XMin, -b.YMin, -b.ZMin))
            m = MeshPart.meshFromShape(
                Shape=p, LinearDeflection=0.05, AngularDeflection=0.35, Relative=False
            )
            m.write(str(HERE / f"stl/{n}.stl"))
            p.exportStep(str(HERE / f"step/{n}.step"))
            info += f", mesh solid {m.isSolid()}"
        elif n == "plate":
            s.exportStep(str(HERE / "step/plate.step"))
        print(info)
    dxf(
        HERE / "template/plate.dxf",
        [h[:3] for h in plate_holes()],
        [(0, 0), (PLATE[0], 0), (PLATE[0], PLATE[1]), (0, PLATE[1])],
    )
    zc = ZDOOR - ZBACK
    dxf(
        HERE / "template/box_bottom.dxf",
        [(x - BX, z - ZBACK, d) for x, z, d, _ in LOW],
        [(0, 0), (BOX[0], 0), (BOX[0], zc), (0, zc)],
    )


# FreeCAD runs a script under its file name, not as __main__
if pathlib.Path(sys.argv[-1]).name == "panel.py":
    try:
        main()
    except BaseException:
        traceback.print_exc()
        os._exit(1)
