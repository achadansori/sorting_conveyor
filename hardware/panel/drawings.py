"""Circuit of the protection board, wiring of the box and 1:1 drill templates.

Run: python3 drawings.py   (the templates need template/*.dxf from panel.py)
"""
import pathlib
import re

import matplotlib
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, FancyBboxPatch, Polygon, Rectangle

matplotlib.use("Agg")
HERE = pathlib.Path(__file__).resolve().parent
plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "font.size": 9,
        "svg.fonttype": "none",
        "svg.hashsalt": "openplc",
    }
)
RED, BLU, GRN, ORA, GRY, INK, PUR = (
    "#c62828", "#1f4e9c", "#2e7d32", "#c96a00", "#666666", "#1b1f24", "#6a3d9a"
)


def save(figure, name):
    figure.savefig(HERE / f"{name}.svg", bbox_inches="tight", metadata={"Date": None})
    figure.savefig(HERE / f"{name}.png", dpi=130, bbox_inches="tight")


# ---------------------------------------------------------------- circuit
def circuit():
    f, a = plt.subplots(figsize=(15, 8.6))
    a.set_xlim(0, 150)
    a.set_ylim(0, 86)
    a.axis("off")

    def L(*p, c=INK, w=1.6):
        return a.plot(
            [q[0] for q in p], [q[1] for q in p], color=c, lw=w, solid_capstyle="round", zorder=2
        )

    def T(x, y, s, c=INK, k=9, h="center", v="center", b="normal"):
        return a.text(x, y, s, color=c, fontsize=k, ha=h, va=v, fontweight=b, zorder=5)

    def dot(x, y, c=INK):
        return a.add_patch(Circle((x, y), 0.55, color=c, zorder=4))

    def R(x, y, w, h):
        return a.add_patch(
            Rectangle((x - w / 2, y - h / 2), w, h, fc="white", ec=INK, lw=1.5, zorder=3)
        )

    def fuse(x, y, s):
        R(x, y, 7, 2.6)
        L((x - 3.5, y), (x + 3.5, y), w=1)
        T(x, y + 3.2, s)

    def diode(x, y, s, d=1, side=3.6):
        """d = 1 to the right, 2 up (cathode on that side)"""
        if d == 1:
            a.add_patch(
                Polygon(
                    [(x - 1.8, y - 1.8), (x - 1.8, y + 1.8), (x + 1.6, y)],
                    fc="white",
                    ec=INK,
                    lw=1.5,
                    zorder=3,
                )
            )
            L((x + 1.6, y - 1.8), (x + 1.6, y + 1.8))
            T(x, y + side, s)
        else:
            a.add_patch(
                Polygon(
                    [(x - 1.8, y - 1.6), (x + 1.8, y - 1.6), (x, y + 1.8)],
                    fc="white",
                    ec=INK,
                    lw=1.5,
                    zorder=3,
                )
            )
            L((x - 1.8, y + 1.8), (x + 1.8, y + 1.8))
            T(x + 2.8, y, s, h="left")

    def term(x, y0, name, pins, left=True):
        h = len(pins) * 5
        a.add_patch(
            FancyBboxPatch(
                (x, y0 - h + 2.5),
                13,
                h,
                boxstyle="round,pad=0,rounding_size=1",
                fc="#e8f3e8",
                ec=GRN,
                lw=1.5,
                zorder=3,
            )
        )
        T(x + 6.5, y0 + 4.6, name, GRN, 9.5, b="bold")
        for i, s in enumerate(pins):
            T(x + 6.5, y0 - 5 * i, s, k=8.5)

    top, gnd, cap = 74, 12, 44
    T(75, 84.3, "24 V protection board: surge, fuses and supercapacitor backup", k=14, b="bold")
    # input
    term(2, top, "J1  24V IN", ["+24 V", "0 V", "PE"])
    L((15, top), (19, top), c=RED)
    fuse(22.5, top, "F1  T6.3A")
    L((26, top), (66, top), c=RED)
    L((15, top - 5), (18, top - 5), (18, gnd), (134, gnd), c=BLU)
    T(60, top + 2, "VP", RED, 10, b="bold")
    T(100, gnd - 2.4, "0 V", BLU, 10, b="bold")
    L((15, top - 10), (16.5, top - 10), (16.5, 5), (134, 5), c=GRN)
    T(100, 2.7, "PE  (4 PCB screws to the plate)", GRN, 9.5, b="bold")
    # varistors and gas tube
    x = 30
    dot(x, top, RED)
    L((x, top), (x, 22))
    R(x, 55, 3, 8)
    T(x + 2.4, 55, "RV2\n14D\n470K", h="left", k=8.5)
    L((24, gnd), (24, 22), (30, 22))
    R(24, 17, 3, 6)
    T(24, 24.6, "RV3 14D470K", k=8)
    dot(24, gnd, BLU)
    dot(30, 22)
    L((30, 22), (30, 5))
    a.add_patch(Circle((30, 9.2), 1.9, fc="white", ec=INK, lw=1.5, zorder=3))
    T(30, 9.2, "·", k=16)
    T(33, 8.4, "GDT1 90 V", h="left", k=8.5)
    dot(30, 5, GRN)
    a.add_patch(Circle((30, gnd), 0.9, fc="white", ec="white", zorder=2.5))
    L((30, 11.2), (30, 13.2))
    x = 41.5
    dot(x, top, RED)
    dot(x, gnd, BLU)
    L((x, top), (x, gnd))
    R(x, 55, 3, 8)
    T(x + 2.4, 55, "RV1\n14D\n470K", h="left", k=8.5)
    x = 52
    dot(x, top, RED)
    dot(x, gnd, BLU)
    L((x, top), (x, gnd))
    diode(x, 55, "D1\n5KP30A", 2)
    x = 62
    dot(x, top, RED)
    dot(x, gnd, BLU)
    L((x, top), (x, 40.9))
    L((x, 39.3), (x, gnd))
    L((x - 2.5, 40.9), (x + 2.5, 40.9), w=2.4)
    L((x - 2.5, 39.3), (x + 2.5, 39.3), w=2.4)
    T(x + 3.2, 40.1, "C1\n470 µF\n63 V", h="left", k=8)
    # hold path
    L((66, top), (109, top), c=RED)
    diode(100, top, "D2a  MBR20100CT", side=-4)
    L((101.6, top), (134, top), c=RED)
    T(119, top + 2.2, "VOUT, stays on when 24 V fails", RED, 9)
    # charger
    dot(72, top, RED)
    L((72, top), (72, cap), (75, cap))
    diode(76.6, cap, "D3  SB560", side=-3.4)
    L((78, cap), (82, cap))
    a.add_patch(Circle((82, cap), 0.6, fc="white", ec=INK, lw=1.4, zorder=4))
    a.add_patch(Circle((82, cap - 5), 0.6, fc="white", ec=INK, lw=1.4, zorder=4))
    a.add_patch(Circle((87, cap - 2.5), 0.6, fc="white", ec=INK, lw=1.4, zorder=4))
    L((86.5, cap - 2.2), (82.6, cap - 0.3), w=2)
    L((82, cap - 5.6), (82, gnd))
    dot(82, gnd, BLU)
    T(83.5, cap + 6.2, "SW1 (SPDT)", k=8.5)
    T(81.6, cap + 2.6, "CHARGE", k=7.5, h="right")
    T(82.6, cap - 5.3, "DRAIN", k=7.5, h="left")
    L((87.6, cap - 2.5), (108, cap - 2.5))
    R(94, cap - 2.5, 7, 2.6)
    T(94, cap + 0.9, "R1  33 Ω 20 W", k=8.5)
    y = cap - 2.5
    T(103.5, y + 2, "VCAP", ORA, 9.5, b="bold")
    dot(108, y)
    L((108, y), (108, 60))
    a.add_patch(Rectangle((106.7, 47), 2.6, 7, fc="white", ec=INK, lw=1.5, zorder=3))
    L((108, 47), (108, 54), w=1)
    T(110.3, 50.5, "F2  T5A", h="left")
    diode(108, 62, "D2b", 2)
    L((108, 63.8), (108, top))
    dot(108, top, RED)
    # bank
    L((108, y), (108, 36.8))
    L((108, 35.2), (108, 31))
    L((108, 25), (108, 21.8))
    L((108, 20.2), (108, gnd))
    dot(108, gnd, BLU)
    for q in (36, 21):
        L((105.5, q + 0.8), (110.5, q + 0.8), w=2.4)
        L((105.5, q - 0.8), (110.5, q - 0.8), w=2.4)
        L((108, q + 3.4), (115, q + 3.4), (115, q - 3.4), (108, q - 3.4))
        R(115, q, 2.6, 4.4)
        dot(108, q + 3.4)
        dot(108, q - 3.4)
    a.plot([108, 108], [25, 31], ls=":", color=INK, lw=2)
    T(117.2, 36, "R4–R15\n1 kΩ across\neach cell", h="left", k=8.5)
    T(117.2, 28, "C2–C13\nin series:\n12 × 25 F\n2.7 V each\n= 2.1 F 32 V", h="left", b="bold")
    # outputs
    term(134, top, "J2  TO PLC", ["+24 V", "0 V", "PE"])
    L((134, top - 5), (131, top - 5), (131, gnd), c=BLU)
    L((134, top - 10), (132.5, top - 10), (132.5, 5), c=GRN)
    dot(131, gnd, BLU)
    dot(132.5, 5, GRN)
    a.add_patch(Circle((132.5, gnd), 0.9, fc="white", ec="white", zorder=2.5))
    L((132.5, 11), (132.5, 13), c=GRN)
    L((134, gnd), (131, gnd), c="white", w=2.2)
    L((134, 5), (132.5, 5), c="white", w=2.2)
    # field and power-fail
    dot(67.5, top, RED)
    L((67.5, top), (67.5, 80.3), (84, 80.3), c=RED)
    a.add_patch(Rectangle((71, 79), 7, 2.6, fc="white", ec=INK, lw=1.5, zorder=3))
    L((71, 80.3), (78, 80.3), w=1)
    T(74.5, 77.4, "F3  T4A", k=8.5)
    T(85, 80.3, "J3  FIELD (+ and 0 V): to DO SUPPLY and sensors", GRN, 9.5, "left", b="bold")
    dot(72, 63, RED)
    L((72, 63), (92, 63))
    R(80, 63, 7, 2.6)
    T(80, 66.2, "R2  1 kΩ 1 W", k=8.5)
    T(93, 63, "J4  PF\nto DI8", GRN, 9.5, "left", b="bold")
    save(f, "protection_circuit")


# ---------------------------------------------------------------- wiring
def wiring():
    f, a = plt.subplots(figsize=(15, 10))
    a.set_xlim(0, 150)
    a.set_ylim(0, 100)
    a.axis("off")

    def T(x, y, s, c=INK, k=9.5, h="center", v="center", b="normal"):
        return a.text(x, y, s, color=c, fontsize=k, ha=h, va=v, fontweight=b, zorder=6)

    def B(x, y, w, h, title, sub="", fc="#f3f5f7", ec=INK):
        a.add_patch(
            FancyBboxPatch(
                (x, y),
                w,
                h,
                boxstyle="round,pad=0,rounding_size=1.2",
                fc=fc,
                ec=ec,
                lw=1.7,
                zorder=3,
            )
        )
        T(x + w / 2, y + h - 3, title, k=11, b="bold")
        if sub:
            T(x + w / 2, y + h - 6.2, sub, GRY, 8.5)

    def P(x, y, s, side):
        a.add_patch(Rectangle((x - 1, y - 1), 2, 2, fc="white", ec=INK, lw=1.2, zorder=5))
        dx, h = {"l": (1.8, "left"), "r": (-1.8, "right")}.get(side, (0, "center"))
        T(x + dx, y + {"t": -2.4, "b": 2.4}.get(side, 0), s, k=8, h=h)

    def W(c, *p, w=2.2):
        return a.plot(
            [q[0] for q in p], [q[1] for q in p], color=c, lw=w, solid_joinstyle="round", zorder=4
        )

    def note(x, y, s, c, h="center"):
        return a.text(
            x,
            y,
            s,
            color=c,
            fontsize=8,
            ha=h,
            va="center",
            zorder=7,
            bbox=dict(fc="white", ec="none", pad=0.8),
        )

    T(75, 97.5, "Wiring of the box: 24 V input, OpenPLC, Orange Pi 5 Plus", k=14, b="bold")
    a.add_patch(
        FancyBboxPatch(
            (17, 5),
            116,
            88,
            boxstyle="round,pad=0,rounding_size=1.5",
            fc="none",
            ec=GRY,
            lw=2,
            ls="--",
        )
    )
    T(19, 91, "STEEL BOX 300 × 400 × 200", GRY, 9, "left", b="bold")
    B(1, 72, 12, 15.5, "PSU 24 V", "external", "#fff4e0")
    P(13, 79, "+", "r")
    P(13, 75.5, "−", "r")
    B(24, 71, 13, 15, "MCB 2P 6A")
    P(24, 79, "1", "l")
    P(24, 75.5, "3", "l")
    P(37, 79, "2", "r")
    P(37, 75.5, "4", "r")
    W(RED, (13, 79), (24, 79))
    W(BLU, (13, 75.5), (24, 75.5))
    note(18.5, 81.3, "1.5 mm²", GRY)
    B(50, 62, 29, 27, "24 V PROTECTION", "fuses, surge, supercap", "#e9f4ec")
    for y, s in ((79, "J1 +24 V"), (75.5, "J1 0 V"), (72, "J1 PE")):
        P(50, y, s, "l")
    W(RED, (37, 79), (50, 79))
    W(BLU, (37, 75.5), (50, 75.5))
    for x, s in ((56, "J2\n+ / 0 / PE"), (65, "J4\nPF"), (73, "J3\nFIELD")):
        P(x, 62, "", "b")
        T(x, 66, s, k=8)
    B(98, 60, 31, 30, "ORANGE PI 5 PLUS", "upside down, chip on the plate", "#e7f0fa")
    for y, s in (
        (79, "USB-C 5V (next to LAN)"), (74.5, "Pin 6   GND"), (71.5, "Pin 10  UART6 RX"),
        (68.5, "Pin 8   UART6 TX"), (65.5, "Pin 11  heartbeat"), (62.5, "Pin 13  shutdown"),
    ):
        P(98, y, s, "l")
    P(129, 79, "LAN 1", "r")
    P(129, 74.5, "LAN 2", "r")
    P(129, 66, "USB 3", "r")
    B(26, 20, 91, 27, "", "", "#f3f5f7")
    T(71.5, 34.5, "OPENPLC  STM32F407", k=13, b="bold")
    T(71.5, 31, "red line = pair of + and 0 V", GRY, 8.5)
    up = {
        "J1 24V": 33,
        "J2 5V": 42,
        "J13 RELAY": 51,
        "J7 PC LINK": 63,
        "J11 CAMERA": 80,
        "J9 DO SUPPLY": 95,
        "J10 DO1–8": 110,
    }
    for s, x in up.items():
        P(x, 47, "", "t")
        T(x, 43.8, s, k=8)
    dn = {
        "J14 RS485": 34,
        "J15 CAN": 45,
        "J12 AI/AO": 57,
        "J8 DI1–7": 71,
        "J8 DI8 / COM B": 85,
        "J5 LAN": 100,
    }
    for s, x in dn.items():
        P(x, 20, "", "b")
        T(x, 23.2, s, k=8)
    # power of the PLC
    W(RED, (56, 62), (56, 58.7), (33, 58.7), (33, 47))
    note(44, 58.7, "24 V with backup, 1 mm²", RED)
    W(RED, (42, 47), (42, 53.6), (88, 53.6), (88, 79), (98, 79))
    note(63, 53.6, "5 V 4 A, 1 mm², to the USB-C plug, as short as possible", RED)
    for i, y in enumerate((74.5, 71.5, 68.5, 65.5, 62.5)):
        W(
            PUR,
            (61.6 + 0.7 * i, 47),
            (61.6 + 0.7 * i, 48.8 + 0.6 * i),
            (91 + 0.8 * i, 48.8 + 0.6 * i),
            (91 + 0.8 * i, y),
            (98, y),
            w=1.4,
        )
    note(78, 50.2, "J7 pins 1, 3, 4, 5, 6   (7, 8, 9 stay open)", PUR)
    W(RED, (73, 62), (73, 58.7), (96, 58.7), (96, 47))
    note(80.5, 58.7, "field", RED)
    W(ORA, (65, 62), (65, 56.2), (22.5, 56.2), (22.5, 12.5), (85, 12.5), (85, 20))
    note(45, 12.5, "PF: 24 V present / lost", ORA)
    # to the wall
    W(INK, (51, 47), (51, 50), (19.6, 50), (19.6, 5), w=1.8)
    T(19.6, 2, "M16\nRELAY", k=8.5)
    W(INK, (45, 20), (45, 15.5), (34, 15.5), w=1.8)
    for x, s, c in [
        (34, "M16\nRS485, CAN", INK),
        (57, "M20\nAI/AO", INK),
        (71, "M20\nDI", INK),
        (100, "RJ45\nLAN PLC", BLU),
    ]:
        W(c, (x, 20), (x, 5), w=1.8)
        T(x, 2, s, c, 8.5)
    W(INK, (110, 47), (110, 50.4), (121, 50.4), (121, 5), w=1.8)
    T(120.5, 2, "M20\nDO", k=8.5)
    W(INK, (80, 47), (80, 48), (129, 48), (129, 5), w=1.8)
    T(129.5, 2, "M20\nCAMERA I/O", k=8.5)
    for y, s in ((79, "RJ45\nCAMERA"), (74.5, ""), (66, "USB\nSERVICE")):
        W(BLU, (129, y), (133, y), w=1.8)
        T(134, y, s, BLU, 8.5, "left")
    T(134, 73.2, "RJ45\nPLANT", BLU, 8.5, "left")
    # earth
    a.plot([50, 41, 41], [72, 72, 67.5], color=GRN, lw=2.2, zorder=4)
    T(40, 64.8, "PE: plate, door,\nM6 stud of the box, earth", GRN, 8.5)
    save(f, "wiring_diagram")


# ---------------------------------------------------------------- 1:1 templates
def template(name, size, paper, title, names):
    t = (HERE / f"template/{name}.dxf").read_text()
    holes = [
        tuple(float(v) for v in m)
        for m in re.findall(r"CIRCLE\n8\nHOLES\n10\n(\S+)\n20\n(\S+)\n40\n(\S+)", t)
    ]
    assert len(holes) == len(names), (name, len(holes), len(names))
    f = plt.figure(figsize=(paper[0] / 25.4, paper[1] / 25.4))
    a = f.add_axes([0, 0, 1, 1])
    x0, y0 = (size[0] - paper[0]) / 2, (size[1] - paper[1]) / 2
    a.set_xlim(x0, x0 + paper[0])
    a.set_ylim(y0, y0 + paper[1])
    a.axis("off")
    a.add_patch(Rectangle((0, 0), *size, fc="none", ec=INK, lw=0.8))
    for (x, y, r), s in zip(holes, names):
        a.add_patch(Circle((x, y), r, fc="none", ec=RED, lw=0.7))
        a.plot([x - r - 3, x + r + 3], [y, y], color=INK, lw=0.35)
        a.plot([x, x], [y - r - 3, y + r + 3], color=INK, lw=0.35)
        a.text(x, y - r - 3.5, f"{s}  ⌀{2 * r:g}", ha="center", va="top", fontsize=6)
    cx = size[0] / 2
    a.text(
        cx, 38 if name == "box_bottom" else 142, title, ha="center", fontsize=9, fontweight="bold"
    )
    yb = 24 if name == "box_bottom" else 134
    a.plot([cx - 50, cx + 50], [yb, yb], color=INK, lw=1)
    [a.plot([cx + s, cx + s], [yb - 2, yb + 2], color=INK, lw=1) for s in (-50, 50)]
    a.text(
        cx,
        yb - 3,
        "this line must be 100 mm long: print at 100 % scale",
        ha="center",
        va="top",
        fontsize=7,
    )
    f.savefig(HERE / f"template/{name}.pdf", metadata={"CreationDate": None})


circuit()
wiring()
src = (HERE / "panel.py").read_text()
low = re.findall(r'"([^"]+)"\)', src[src.index("\nLOW = ["):src.index("STUDS =")])
template(
    "box_bottom", (300, 200), (297, 210), "BOTTOM OF THE BOX, seen from outside, door side up", low
)
# in the order of plate_holes() in panel.py
uses = (
    ["box stud"] * 4
    + ["rail M4"] * 3
    + ["clearance"] * 4
    + ["M3"] * 6
    + ["M4 block (csk back)"]
    + ["M3"] * 4
    + ["M4 csk front"] * 4
    + ["PE M5"]
    + ["cable tie M4"] * 7
)
template(
    "plate", (250, 350), (297, 420), "ALUMINIUM PLATE 250 x 350 x 3, seen from the front", uses
)
print(len(low), "holes in the bottom of the box,", len(uses), "in the plate")
