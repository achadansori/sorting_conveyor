"""The two cabinets of the sorting cell. Units mm.

openplc_box(): the OpenPLC box of ../panel, ../enclosure and ../guard with its wiring,
               see ../panel/wiring_diagram.svg
power_box():   steel box 400 x 600 x 200 with mains, 24 V supply, motor drive and safety relay,
               wired as listed in README.md
Both return components [(name, label, parts, placement)] in plate coordinates as in
../panel/panel.py: origin = lower left corner of the mounting plate, x right, y up, z towards the
door, z = 0 the front face of the plate.
"""
import pathlib
import sys
import zipfile

import FreeCAD as App
import Part

import components as c
from shapes import (
    BLACK, DARK, PANEL, RUBBER, V, WHITE, X, Y, Z, ZINC, at, box, cyl, frame, many, pan_screw,
    placed, rbox, tube, turn,
)

HW = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HW / "panel"))
import panel as p  # noqa: E402

PRINT, INK = (0.86, 0.87, 0.88), (0.08, 0.10, 0.14)
WIRE = {
    "L": (0.36, 0.20, 0.10),
    "N": (0.16, 0.42, 0.80),
    "PE": (0.58, 0.74, 0.12),
    "+": (0.80, 0.08, 0.08),
    "0": (0.10, 0.22, 0.60),
    "s": (0.88, 0.88, 0.86),
    "k": (0.12, 0.12, 0.13),
    "o": (0.93, 0.45, 0.08),
    "v": (0.45, 0.25, 0.60),
    "g": (0.55, 0.57, 0.58),
}

# ---- cable entries in the bottom of the boxes: plate x, z, thread -------------------------------
GLANDS = {
    "mains": (340, 55, 20),
    "motor": (340, 115, 20),
    "lamp_rear": (300, 55, 12),
    "lamp_front": (300, 115, 12),
    "valve": (262, 55, 12),
    "eye_ng": (262, 115, 12),
    "reed": (226, 55, 12),
    "eye_in": (226, 115, 12),
    "encoder": (190, 55, 12),
    "buttons": (190, 115, 16),
    "l_24v": (112, 55, 16),
    "l_ao": (112, 115, 12),
    "l_di": (70, 55, 20),
    "l_do": (70, 115, 20),
    "l_k1": (30, 55, 12),
}
GLANDS_PLC = {
    "l_24v": (0, 95),
    "l_di": (45, 95),
    "l_do": (90, 95),
    "l_ao": (135, 95),
    "l_k1": (216, 95),
    "camera_io": (248, 145),
    "camera_lan": (10, 145),
    "plant_1": (60, 145),
    "plant_2": (110, 145),
}


def wires(name, label, runs):
    """runs: (colour key, diameter, points). One part per colour."""
    by = {}
    for col, d, pts in runs:
        by.setdefault(col, []).append(tube(pts, d, 2.2 * d))
    return (
        name,
        label,
        [
            (f"Wire{k.replace('+', 'P').replace('0', 'M').title()}", label, many(*s), WIRE[k])
            for k, s in by.items()
        ],
        at(),
    )


# =================================================================================================
# OpenPLC box
# =================================================================================================
def _engraved(shape, level, depth=0.6):
    """Colour of every face of a printed cover: the engraved letters are filled with dark paint."""

    def dark(b):
        return (abs(b.ZMax - level + depth) < 0.01 and b.ZLength < 0.01) or (
            abs(b.ZMax - level) < 0.01 and abs(b.ZLength - depth) < 0.01
        )

    return [INK if dark(f.BoundBox) else PRINT for f in shape.Faces]


def _brep(name, pl=None):
    """Shape saved by ../enclosure/enclosure.py or ../panel/panel.py."""
    file = HW / f"build/{name}.brep"
    if not file.exists():
        raise FileNotFoundError(f"{file}: run enclosure.py and panel.py first")
    s = Part.read(str(file))
    return placed(s, pl) if pl else s


def openplc_box(door_angle=115):
    out = [
        (
            "PlcBox",
            "Steel box 300 x 400 x 200",
            [("Case", "Steel box", _brep("panel_case"), PANEL)] + [
                (f"Entry{i}", n, s, k) for i, (n, s, k) in enumerate(p.fittings(), 1)
            ],
            at(),
        )
    ]
    door = [
        (k, n, s, col)
        for (k, n, col), s in zip(
            (("Door", "Door", PANEL), ("Lock", "Lock", DARK), ("Seal", "Gasket", RUBBER)), p.door()
        )
    ]
    out.append(
        ("PlcDoor", "Door of the OpenPLC box", door, turn(Y, -door_angle, (p.BX, 0, p.ZDOOR)))
    )

    def named(items):
        return [(f"P{i}", n, s, k) for i, (n, s, k) in enumerate(items, 1)]

    rail, _ = p.rail_and_breaker()
    out.append(
        (
            "PlcPlate",
            "Aluminium plate 3 mm, DIN rail and heat path",
            [
                ("", "Aluminium plate 250 x 350", _brep("panel_plate"), (0.20, 0.21, 0.22)),
                ("Rail", *rail),
            ] + named(p.heat()),
            at(),
        )
    )
    out.append(("PlcMcb", "MCB 2P 6A for 24 V", c.mcb_2p("C6", "24V"), at(p.MCB[0], p.RAIL[2])))
    opi, guard = at(*p.OPI, 0), at(*p.GUARD, 0)
    cover = _brep("panel_opi_cover")
    out.append(
        (
            "OrangePi",
            "Orange Pi 5 Plus in its case",
            named(p.opi()) + [
                ("Base", "Orange Pi base", _brep("panel_opi_base", opi), (0.24, 0.26, 0.29)),
                (
                    "Cover", "Orange Pi cover", placed(cover, opi),
                    _engraved(cover, p.CEIL + p.ROOF),
                ),
            ],
            at(),
        )
    )
    cover = _brep("panel_guard_cover")
    out.append(
        (
            "Guard24V",
            "24 V protection board",
            named(p.guard()) + [
                (
                    "Cover",
                    "Protection board cover",
                    placed(cover, guard),
                    _engraved(cover, p.G_CEIL + p.ROOF),
                )
            ],
            at(),
        )
    )

    # the controller: printed enclosure and the visible parts of the real PCB
    plc = at(*p.PLC)
    cover = _brep("cover")
    parts = [
        ("Base", "Enclosure base", _brep("base"), (0.24, 0.26, 0.29)),
        ("Cover", "Enclosure cover", cover, _engraved(cover, 19.4)),
        (
            "Clips",
            "DIN rail clips",
            many(
                *[
                    _brep("rail_clip", App.Placement(V(x, 50, -10), App.Rotation(Y, 180)))
                    for x in (52, 148)
                ]
            ),
            (0.90, 0.45, 0.10),
        ),
    ]
    z = zipfile.ZipFile(HW / "panel/openplc_panel.FCStd")

    def pcb(*refs):
        s = [Part.Shape() for _ in refs]
        for q, r in zip(s, refs):
            q.importBrepFromString(z.read(f"P_{r}.Shape.brp").decode())
        return many(*s)

    parts += [
        ("Pcb", "OpenPLC STM32F407 PCB", box(0, 0, 0, 200, 107, 1.6), (0.05, 0.30, 0.55)),
        (
            "Terminals",
            "Terminals DI, DO, AI/AO, RS485, CAN, relay, 24 V",
            pcb(*[f"J{i}" for i in (1, 2, 8, 9, 10, 11, 12, 13, 14, 15)]),
            (0.16, 0.55, 0.24),
        ),
        ("Ports", "RJ45 Ethernet and USB-C", pcb("J5", "J6"), ZINC),
        (
            "Buttons",
            "RST, BOOT, USER buttons and PC LINK connector",
            pcb("SW1", "SW2", "SW3", "J7"),
            BLACK,
        ),
    ]
    out.append(("Plc", "OpenPLC STM32F407VGT6 in its enclosure", parts, plc))
    out.append(_plc_wiring())
    return out


def _plc_wiring():
    """Cables inside the OpenPLC box."""
    ox, oy, oz = p.PLC
    pin = {
        "J8": (105.54, 3.81),
        "J12": (60.32, 3.81),
        "J1": (24.13, -5.08),
        "J2": (38.10, -5.08),
        "J13": (52.07, -5.08),
        "J11": (130.17, -3.81),
        "J9": (143.76, -5.08),
        "J10": (186.05, -3.81),
    }
    low = {"J8", "J12"}
    runs, plugs, sheaths = [], [], []

    def tip(j, i):
        x0, step = pin[j]
        return ox + x0 + step * i

    def plug(j, n):
        a, b = sorted((tip(j, 0), tip(j, n - 1)))
        v0, v1 = (oy - 9.5, oy) if j in low else (oy + 106.9, oy + 116.4)
        holes = [
            cyl((tip(j, i), v0 - 1, oz + 3.5), Y, 2.4, 6) if j in low else cyl(
                (tip(j, i), v1 - 5, oz + 3.5), Y, 2.4, 6
            )
            for i in range(n)
        ]
        plugs.append(box(a - 2.5, v0, oz - 1.5, b + 2.5, v1, oz + 8.5).cut(holes))

    def cores(j, start, colours, d=1.7):
        """Fan from the end of a cable to the pins; colours[i] = None leaves pin i free."""
        x, v, z_ = start
        n = sum(1 for q in colours if q)
        k = 0
        for i, col in enumerate(colours):
            if not col:
                continue
            t, s = tip(j, i), -1 if j in low else 1
            edge = oy - 9.5 if j in low else oy + 116.4
            dx = (k - (n - 1) / 2) * 1.3
            k += 1
            runs.append(
                (
                    col,
                    d,
                    [
                        (x + dx, v, z_), (x + dx, v - s * 5, z_), (t, edge + s * 8, oz + 3.5),
                        (t, edge - s * 3, oz + 3.5),
                    ],
                )
            )

    def sheath(col, d, pts):
        sheaths.append((col, d, pts))
        return pts[-1]

    for j, n in (
        ("J8", 10), ("J12", 10), ("J1", 3), ("J2", 2), ("J13", 2), ("J11", 4), ("J9", 2),
        ("J10", 10),
    ):
        plug(j, n)
    # lower row: straight up from the glands
    e = sheath("g", 9, [(45, -40, 95), (45, -2, 95), (112, 8, 45), (127, 12, 34)])
    cores("J8", e, ["s", "o", "s", "o", "0", "s", "o", "s", None, "0"])
    e = sheath("g", 6, [(135, -40, 95), (135, -8, 95), (106, 8, 50), (98, 14, 32)])
    cores("J12", e, [None] * 7 + ["s", None, "0"])
    # upper row: along the left wall (24 V, DO) and up beside the breaker (relay, camera)
    y1 = oy + 128
    e = sheath(
        "g",
        9,
        [
            (90, -40, 95), (90, -6, 95), (20, 2, 70), (-14, 14, 40), (-14, y1 + 12, 30),
            (150, y1 + 12, 34), (166, y1 + 10, 32),
        ],
    )
    cores("J10", e, ["o", "s", "o", "s", "o", "s", None, None, "0", None])
    e = sheath(
        "k",
        6,
        [
            (216, -40, 95), (216, -5, 95), (260, 5, 60), (260, y1 + 21, 30), (64, y1 + 21, 34),
            (56, y1 + 14, 32), (54.5, y1 + 9, 32),
        ],
    )
    cores("J13", e, ["k", "g"])
    e = sheath(
        "k",
        6,
        [
            (248, -40, 145), (248, 0, 145), (267, 10, 70), (267, y1 + 24, 42), (140, y1 + 24, 42),
            (130, y1 + 17, 34), (130, y1 + 8, 32),
        ],
    )
    cores("J11", e, ["+", "s", None, "0"])
    # STB in the DO cable
    runs.append(
        (
            "s",
            1.7,
            [
                (163, y1 + 10, 33), (150, y1 + 4, 40), (tip("J11", 2), y1 + 1, oz + 3.5),
                (tip("J11", 2), y1 - 14, oz + 3.5),
            ],
        )
    )
    # 24 V: gland -> breaker -> protection board -> controller, field supply and power-fail input
    m0, m1, mv = p.MCB[0] + 9, p.MCB[0] + 27, p.RAIL[2]
    e = sheath("k", 8, [(0, -40, 95), (0, -4, 95), (60, 4, 70), (190, 4, 58), (212, 10, 48)])
    for col, x, dx in (("+", m0, 0), ("0", m1, 3)):
        runs.append(
            (col, 2.4, [(e[0] + dx, e[1], e[2]), (x, 22, 40), (x, 40, 29), (x, mv - 38, 29)])
        )
    gx, gy = p.GUARD
    gz = p.G_Z + p.G_T + 5
    g_plug = {"J2": (12.7, 3), "J4": (33.4, 2), "J3": (49.4, 2), "J1": (72.6, 3)}
    gp = {j: [gx + x + 5.08 * i for i in range(n)] for j, (x, n) in g_plug.items()}
    for j, xs in gp.items():
        plugs.append(box(xs[0] - 2.6, gy - 13, gz - 5, xs[-1] + 2.6, gy - 2.2, gz + 6))
    gv = gy - 13
    runs += [
        (
            "+",
            2.4,
            [
                (m0, mv + 38, 29),
                (m0, mv + 52, 29),
                (gp["J1"][0], gv - 12, gz),
                (gp["J1"][0], gv + 3, gz),
            ],
        ),
        (
            "0",
            2.4,
            [
                (m1, mv + 38, 29),
                (m1, mv + 50, 29),
                (gp["J1"][1], gv - 10, gz + 4),
                (gp["J1"][1], gv + 3, gz),
            ],
        ),
        (
            "PE",
            2.4,
            [
                (252, -8, 95),
                (252, 6, 80),
                (254, 30, 24),
                (254, mv + 60, 20),
                (gp["J1"][2], gv - 8, gz + 1),
                (gp["J1"][2], gv + 3, gz),
            ],
        ),
    ]
    for i, (col, src) in enumerate((("+", 0), ("0", 1), ("PE", 2))):
        t = tip("J1", i)
        runs.append(
            (
                col,
                2.2,
                [
                    (gp["J2"][src], gv + 3, gz),
                    (gp["J2"][src], gv - 5 - 1.5 * i, gz + 3),
                    (t, y1 + 4 + 3 * i, 24 + i),
                    (t, oy + 113, oz + 3.5),
                ],
            )
        )
    for i, col in enumerate(("+", "0")):
        t = tip("J9", i)
        runs.append(
            (
                col,
                1.9,
                [
                    (gp["J3"][i], gv + 3, gz),
                    (gp["J3"][i], gv - 4 - 2 * i, gz + 4),
                    (t, y1 + 3 + 2 * i, 33 + 2 * i),
                    (t, oy + 113, oz + 3.5),
                ],
            )
        )
    t = tip("J8", 8)
    # PF -> DI8
    runs.append(
        (
            "v",
            1.7,
            [
                (gp["J4"][0], gv + 3, gz),
                (gp["J4"][0], gv - 7, gz + 7),
                (207.5, y1 + 2, 46),
                (209, 100, 47),
                (207, 34, 47),
                (t, oy - 18, oz + 4),
                (t, oy - 6.5, oz + 3.5),
            ],
        )
    )
    # 5 V to the Orange Pi, ribbon cable to its 40 pin header, network cables
    ux, uy = p.OPI
    for i, (col, x) in enumerate((("+", ux + 3.3), ("0", ux + 5.6))):
        t = tip("J2", i)
        runs.append(
            (
                col,
                2.2,
                [
                    (t, oy + 113, oz + 3.5), (t, y1 + 5 + 2.5 * i, 30), (x, uy - 38, 14),
                    (x, uy - 28, 11),
                ],
            )
        )
    plugs_k = [rbox(ux + 0.6, uy - 30, 6.5, ux + 7.9, uy - 6, 15.5, 2, Y)]
    j7 = ox + 71.1
    ribbon = many(
        box(j7 - 6.4, oy + 106.4, oz + 3, j7 + 6.4, y1 + 17, oz + 4),
        box(j7 - 6.4, y1 + 5, oz + 4, 129, y1 + 17.7, oz + 5),
        box(116.4, y1 + 5, oz + 5, 129.2, uy + 46, oz + 6),
    )
    plugs_k += [
        box(116.6, uy + 20, 8, 129, uy + 71, 27),
        box(j7 - 7, oy + 100, oz + 1, j7 + 7, oy + 112, oz + 9),
    ]
    # Network cables of the Orange Pi run behind the controller, left of its rail clips. Between
    # the DIN rail and the casing are only 5 mm:
    # slim Cat6 cable (28 AWG, 3.8 mm) fits, a normal one of 6 mm does not.
    yb = oy - 3 - 14  # below the casing and the clips
    lan = [
        ((10, 145), ux + 17.0, [(10, 34, 145), (8, 34, 50), (5.6, 34, 10), (5.6, oy + 118, 10)]),
        (
            (60, 145),
            ux + 32.9,
            [(60, 34, 145), (60, 34, 40), (60, yb, 10), (10.4, yb, 10), (10.4, oy + 113, 10)],
        ),
    ]
    for (x, z_), t, way in lan:
        sheaths.append(("N", 3.8, [(x, 8, z_), *way, (t, way[-1][1] + 11, 11), (t, uy - 30, 11)]))
        plugs_k += [box(t - 5.8, uy - 32, 5, t + 5.8, uy - 7.5, 17), cyl((x, 8, z_), Y, 14, 16)]
    t = ox + 157.5
    sheaths.append(
        (
            "N",
            3.8,
            [
                (110, 8, 145), (110, 34, 145), (105, 34, 60), (105, yb, 12), (150, yb, 12),
                (152, -5, 14), (t, -5, oz + 7.5), (t, 16, oz + 7.5),
            ],
        )
    )
    plugs_k += [
        box(t - 5.8, 14, oz + 1.5, t + 5.8, oy - 0.6, oz + 13.5), cyl((110, 8, 145), Y, 14, 16)
    ]
    name, label, parts, pl = wires("PlcWire", "Wires in the OpenPLC box", runs + sheaths)
    parts += [
        ("Plugs", "Green terminal plugs", many(*plugs), (0.12, 0.62, 0.28)),
        (
            "Ribbon",
            "Ribbon cable J7 to the 40 pin header of the Orange Pi",
            ribbon,
            (0.60, 0.61, 0.62),
        ),
        ("PlugsK", "USB-C, RJ45 and IDC plugs", many(*plugs_k), BLACK),
    ]
    return name, label, parts, pl


# =================================================================================================
# Power panel
# =================================================================================================
BOX_B = (400, 600, 200)
ROW = {"A": 400, "B": 196, "C": 70}
DUCT = {"top": 537.5, "mid": 270.5, "low": 120.5}
# field terminals X3 from left to right: type, name, colour of the wire to the duct
X3 = [
    ("g", "S1.11", "k"), ("g", "S1.12", "k"), ("g", "S1.21", "k"), ("g", "S1.22", "k"),
    ("r", "+S", "+"), ("g", "DI5", "s"), ("g", "DI6", "s"), ("r", "+B1", "+"), ("b", "-B1", "0"),
    ("g", "DI1", "s"), ("r", "+B2", "+"), ("g", "DI2", "s"), ("r", "+B3", "+"), ("b", "-B3", "0"),
    ("g", "DI3", "s"), ("g", "Y1+", "o"), ("b", "Y1-", "0"), ("r", "+B4", "+"), ("b", "-B4", "0"),
    ("g", "DI4", "s"), ("g", "E1+", "o"), ("b", "E1-", "0"), ("g", "E2+", "o"), ("b", "E2-", "0"),
    ("g", "DO3", "s"), ("g", "DO4", "s"), ("g", "DO5", "s"), ("g", "DO6", "s"), ("b", "-P1", "0"),
]
X3_AT, X1_AT = 110.0, 296.0
# cable -> terminals of its cores
CORES = {
    "buttons": ("S1.11", "S1.12", "S1.21", "S1.22", "+S", "DI5", "DI6"),
    "encoder": ("+B1", "-B1", "DI1"),
    "reed": ("+B2", "DI2"),
    "eye_in": ("+B3", "-B3", "DI3"),
    "valve": ("Y1+", "Y1-"),
    "eye_ng": ("+B4", "-B4", "DI4"),
    "lamp_front": ("E1+", "E1-"),
    "lamp_rear": ("E2+", "E2-"),
}
CORE_COLOUR = {"+": "L", "-": "N"}      # sensor cables: brown +24 V, blue 0 V, black signal


def power_box(door_angle=115):
    w, h, d = BOX_B
    fixed, door, _ = c.steel_box(w, h, d, [(x, z, m) for x, z, m in GLANDS.values()])
    out = [("PowerBox", "Steel box 400 x 600 x 200", fixed, at())]
    out += [
        (f"Gland_{n}", f"Cable gland {n}", c.gland(m), frame((x, -25, z), X, (0, 0, 1)))
        for n, (x, z, m) in GLANDS.items()
    ]
    zd = -18.5 + d
    hinge = (380, 0, zd + 1)
    door += c.moved(c.warning_sign(110), at(175, 380, zd + 19.5), "Sign") + [
        (
            "Pocket",
            "Pocket for the A4 drawings",
            box(65, 150, zd + 2, 295, 360, zd + 18).cut(box(67, 152, zd + 4, 293, 361, zd + 16)),
            (0.70, 0.72, 0.73),
        ),
        ("Paper", "Electrical drawings", box(72, 154, zd + 8, 286, 372, zd + 11), WHITE),
    ]
    out.append(("PowerDoor", "Door of the power panel", door, turn(Y, door_angle, hinge)))

    for i, (row, u0, u1) in enumerate((("A", 28, 241), ("B", 28, 322), ("C", 28, 322)), 1):
        out.append((f"PowerRail{i}", "DIN rail 35 x 7.5", c.din_rail(u1 - u0), at(u0, ROW[row])))
    for i, (u0, u1, v) in enumerate(
        ((28, 322, DUCT["top"]), (26, 324, DUCT["mid"]), (26, 324, DUCT["low"])), 1
    ):
        out.append((f"PowerDuct{i}", "Cable duct 25 x 60", c.duct(u1 - u0), at(u0, v)))
    for i, u in enumerate((12.5, 337.5), 4):
        out.append(
            (f"PowerDuct{i}", "Cable duct 25 x 60", c.duct(494), frame((u, 28, 0), Y, (-1, 0, 0)))
        )

    # ---- devices: (name, label, parts, plate x, row)
    x3, _, ends = c.terminals("".join(t[0] for t in X3))
    x1, _, ends1 = c.terminals("gbp")
    dist, _, endsd = c.terminals("rrrbbbbbb")
    fuses, _, endsf = c.terminals("ffff")
    U = {
        "Q1": 41.5, "F1": 77.5, "F2": 113.5, "G1": 162, "KM1": 41.5, "KM2": 86.5, "KS1": 141,
        "K2": 169.5, "XF": 182, "XD": 206.9,
    }
    rowed = [
        ("Q1", "Main MCB 2P C16", c.mcb_2p("C16", "Q1"), "A"),
        ("F1", "Power supply MCB 2P C6", c.mcb_2p("C6", "F1"), "A"),
        ("F2", "Drive MCB 2P C10", c.mcb_2p("C10", "F2"), "A"),
        ("G1", "Power supply Mean Well NDR-120-24", c.ndr120(), "A"),
        ("KM1", "Contactor KM1 LC1D09BL", c.lc1d09("KM1"), "B"),
        ("KM2", "Contactor KM2 LC1D09BL", c.lc1d09("KM2"), "B"),
        ("KS1", "Safety relay XPSBAC14AP", c.xpsbac(), "B"),
        ("K2", "SSR of the camera lights (STB)", c.slim_relay("K2"), "B"),
        ("XF", "Fuse terminals F3-F6", fuses, "B"),
        ("XD", "Distribution terminals 24 V and 0 V", dist, "B"),
    ]
    out += [(f"Dev{n}", label, parts, at(U[n], ROW[row])) for n, label, parts, row in rowed]
    out += [
        ("DevX3", "Field terminals X3", x3, at(X3_AT, ROW["C"])),
        ("DevX1", "220 V terminals X1", x1, at(X1_AT, ROW["C"])),
    ]
    for i, (u, row) in enumerate(
        (
            (32, "A"), (208, "A"), (32, "B"), (254.2, "B"), (X3_AT - 9.6, "C"),
            (X3_AT + 150.9, "C"), (X1_AT - 9.6, "C"), (X1_AT + 15.7, "C"),
        ),
        1,
    ):
        out.append((f"Clamp{i}", "End clamp", c.end_clamp(), at(u, ROW[row])))
    out.append(
        (
            "U1",
            "Motor drive ATV12H018M2",
            c.atv12() + [
                (
                    "Mount",
                    "Drive screws",
                    many(pan_screw((6, 5, 4), Z, 4), pan_screw((66, 136, 4), Z, 4)),
                    ZINC,
                )
            ],
            at(246, 333),
        )
    )
    out.append(("PeBar", "PE bar", c.pe_bar(14), at(95, 22)))

    # ---- wires from the terminals into the ducts
    runs = []

    def stub(u, v, z, duct, col, d=2.0, deep=36):
        edge = DUCT[duct] + (-12.5 if DUCT[duct] > v else 12.5)
        s = 1 if edge > v else -1
        runs.append(
            (
                col,
                d,
                [
                    (u, v - 2 * s, z),
                    (u, v + min(6, abs(edge - v) / 3) * s, z),
                    (u, edge - min(8, abs(edge - v) / 3) * s, deep),
                    (u, edge + 6 * s, deep),
                ],
            )
        )

    a, b_, r = ROW["A"], ROW["B"], ROW["C"]
    for n in ("Q1", "F1", "F2"):
        for x, col in ((9, "L"), (27, "N")):
            stub(U[n] + x, a + 42, 29, "top", col, 2.6)
            stub(U[n] + x, a - 42, 29, "mid", col, 2.6)
    for i, col in enumerate(("0", "0", "+", "+")):
        stub(U["G1"] + 7.4 + 8.4 * i, a + 62, 102, "top", col, 2.4)
    for i, col in enumerate(("PE", "N", "L")):
        stub(U["G1"] + 11.6 + 8.4 * i, a - 62, 102, "mid", col, 2.4)
    for i, col in enumerate(("L", "N", None, "k", "k", "k")):
        if col:
            stub(246 + 10 + 10.4 * i, 342, 96, "mid", col, 2.4)
    for i, col in enumerate(("s", "s", "0", "s", "k")):
        stub(246 + 9.5 + 10.2 * i, 341, 46, "mid", col, 1.6, 20)
    for n in ("KM1", "KM2"):
        for x, col in ((7, "L"), (17.3, "N"), (38, "s")):
            stub(U[n] + x, b_ + 36, 60, "mid", col, 2.4 if col != "s" else 1.8)
            stub(U[n] + x, b_ - 36, 60, "low", col, 2.4 if col != "s" else 1.8)
        stub(U[n] + 12, b_ + 38, 44, "mid", "o", 1.8, 24)
        stub(U[n] + 33, b_ + 38, 44, "mid", "0", 1.8, 24)
    # A1 13 23 33 / Y1 43, ...
    for i, (t, q) in enumerate((("+", "k"), ("s", "o"), ("s", "o"), ("k", "s"))):
        u = U["KS1"] + 3.4 + 5.2 * i
        stub(u, b_ + 54, 88.5, "mid", t, 1.8, 44)
        stub(u, b_ + 54, 68, "mid", q, 1.8, 24)
        stub(u, b_ - 54, 88.5, "low", ("0", "o", "o", "s")[i], 1.8, 44)
        if i < 2:
            stub(u, b_ - 54, 68, "low", "s", 1.8, 24)
    for z, col, deep in ((52, "+", 44), (36, "s", 24)):
        stub(U["K2"] + 3.1, b_ + 45, z, "mid", col, 1.8, deep)
        stub(U["K2"] + 3.1, b_ - 45, z, "low", "o" if col == "+" else "0", 1.8, deep)
    for e in endsf:
        stub(U["XF"] + e, b_ + 23, 18, "mid", "+")
        stub(U["XF"] + e, b_ - 23, 18, "low", "+")
    for i, e in enumerate(endsd):
        col = "+" if i < 3 else "0"
        stub(U["XD"] + e, b_ + 23, 18, "mid", col)
        stub(U["XD"] + e, b_ - 23, 18, "low", col)
    for e, t in zip(ends, X3):
        stub(X3_AT + e, r + 23, 18, "low", t[2], 1.8)
    for e, col in zip(ends1, ("L", "N", "PE")):
        stub(X1_AT + e, r + 23, 18, "low", col, 2.6)

    # ---- cores of the field cables: from the end of the sheath to the terminals
    where = {t[1]: X3_AT + e for e, t in zip(ends, X3)}

    def fan(cable, targets, d=1.6):
        x, z, _ = GLANDS[cable]
        for i, (u, col) in enumerate(targets):
            dx = (i - (len(targets) - 1) / 2) * min(1.7, 7 / len(targets))
            runs.append((col, d, [(x + dx, 2, z), (x + dx, 9, z), (u, 34, 26), (u, r - 20, 18)]))

    for cable, names in CORES.items():
        fan(
            cable,
            [
                (
                    where[n],
                    "s" if n[0] == "S" else CORE_COLOUR.get(n[0], CORE_COLOUR.get(n[-1], "k")),
                )
                for n in names
            ],
        )
    fan("mains", [(X1_AT + e, col) for e, col in zip(ends1, ("L", "N", "PE"))], 2.6)
    for i, u in enumerate((205, 215, 225)):  # earth: plate, supply, drive
        runs.append(
            (
                "PE",
                2.6,
                [
                    (u, 22, 18), (u, 9 - 3.2 * i, 22), (329 + 4 * i, 9 - 3.2 * i, 22),
                    (329 + 4 * i, 40, 22),
                ],
            )
        )
    q = turn(Y, door_angle, hinge).multVec(V(345, 30, zd + 10))  # and door
    runs.append(
        (
            "PE",
            3.2,
            [
                (235, 22, 18), (235, 30, 30), (300, 28, 105), (358, 26, 150), (372, 28, zd + 14),
                tuple(q + V(0, 0, 0)),
            ],
        )
    )
    out.append(wires("PowerWire", "Wires in the power panel", runs))
    return out


def inside(cable):
    """End of the sheath of a cable inside the power panel, in plate coordinates.

    Points after the gland.
    """
    x, z, _ = GLANDS[cable]
    to_duct = {
        "l_24v": (18, 34),
        "l_ao": (6, 34),
        "l_di": (18, 22),
        "l_do": (7, 22),
        "l_k1": (12.5, 46),
        "motor": (337.5, 34),
    }
    if cable in to_duct:
        u, zd = to_duct[cable]
        return [(x, 2, z), (u, 20, zd), (u, 45, zd)]
    return [(x, 3, z)]
