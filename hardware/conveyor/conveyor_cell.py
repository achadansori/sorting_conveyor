"""OK / NG sorting conveyor for the OpenPLC Vision Controller -> conveyor_cell.FCStd, png/*.png

Run: ../run_freecad.sh conveyor_cell.py   (after ../enclosure/enclosure.py and ../panel/panel.py)
CELL=nopictures skips the pictures, CELL=nocheck the collision check.
Units mm. x = belt direction, -y = operator side (FreeCAD front view), z = 0 is the floor.
components.py draws the real parts from their data sheets, panels.py the two cabinets; this file
puts them together and checks the result.
The labels name the board terminal of every sensor and actuator (DI, DO, TRIG ...), see
../controller/design.py.
Change the numbers below and run again; then run export_gazebo.py to renew the meshes of the
simulation.
"""
import collections
import math
import os
import pathlib
import re
import sys
import time
import traceback

import FreeCAD as App
import FreeCADGui as Gui
import Part

HERE = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import components as c  # noqa: E402
import panels  # noqa: E402
import picture  # noqa: E402
from shapes import (  # noqa: E402
    ALU, BLACK, BLUE, CHROME, GREEN, GREY, RED, RUBBER, STEEL, V, WHITE, X, Y, Z, ZINC, at,
    box, cap_screw, cyl, frame, fuse, hex_bolt, hexa, many, moved, pan_screw, placed, prism,
    rbox, ring, text, tube, turn,
)

# ---- main dimensions ----------------------------------------------------------------------------
BELT_W, BELT_T, BELT_TOP = 200, 3, 750
AXES, ROLL_R = 2400, 30          # distance between the rollers, roller radius
ITEM = c.ITEM                    # product: length, width, height
X_CAM, CAM_H = -450, 464         # camera station, lens front above the belt
# 8 mm lens on the 1/2.9" sensor IMX296
FOV = [2 * math.degrees(math.atan(s / 2 / 8)) for s in (4.968, 3.726)]
# DI3 sees the front edge of the item when the item is 5 mm before the camera centre
X_EYE, EYE_H = -415, 12
X_PUSH, Z_PUSH, STROKE = 250, 774, 150  # reject station: TCM20 cylinder
# the belt carries the item up to 110 mm along while it is pushed: wide pad, chute further on
PAD_W, X_CHUTE = 160, X_PUSH + 40
SLOPE, CHUTE_L, CHUTE_W = 35, 300, 220
BIN = (400, 300, 180)            # euro bin: long side, short side, height
# lower left corners of the two mounting plates
BOX_PLC, BOX_POWER = (-2205, 80.5, 925), (-1825, 81.5, 725)
# -------------------------------------------------------------------------------------------------
ZA = BELT_TOP - BELT_T - ROLL_R  # roller axis
SIDE = 112                       # |y| of the outer face of the side plates
Y_LEG = SIDE + 20
X_POST = X_CAM + 39.5            # camera post: the camera sits on its left side
FRAME_PLC, FRAME_POWER = frame(BOX_PLC, X, Z), frame(BOX_POWER, X, Z)

HOSE = (0.12, 0.36, 0.80)

t0 = time.time()


def log(*a):
    print(f"{time.time() - t0:5.1f} s", *a, file=sys.__stdout__, flush=True)


# ---- document -----------------------------------------------------------------------------------
Made = collections.namedtuple("Made", "obj shape group component kind")
# may touch or sink into their neighbours
SOFT = re.compile(r"(Screws|Bolts|Text|Type|Seal|Clips|Studs|Label|Marks|Flash|Sign|Edge)\d*$")
doc = None
made = {}      # object name -> Made
_group, _labels = None, {}


def group(name, label):
    global _group
    _group = doc.addObject("App::Part", name)
    _group.Label = label


def unique(label):
    """FreeCAD would count up the digits at the end of a label that exists already.

    A second UCF204 became a UCF205.
    """
    n = _labels[label] = _labels.get(label, 0) + 1
    return label if n == 1 else f"{label} ({n})"


def add(name, label, shape, colour, transparency=0, parent=None, kind=None, pl=at()):
    """One part in the current group.

    kind is hard, soft (screws, text), cable or inside (parts of the OpenPLC box, which
    ../panel/check_panel.py checks).
    """
    f = doc.addObject("Part::Feature", name)
    assert f.Name == name, (name, f.Name)
    f.Label, f.Shape = unique(label), shape
    v = f.ViewObject
    if isinstance(colour, list):
        v.DiffuseColor = [(*k, 1.0) for k in colour]     # one colour per face
        v.DisplayMode = "Shaded"
    else:
        v.ShapeColor = colour
        v.DisplayMode = "Shaded" if kind == "cable" else "Flat Lines"
    v.Transparency, v.LineWidth = transparency, 1
    (parent or _group).addObject(f)
    made[name] = Made(
        f,
        placed(shape, pl),
        _group.Name,
        parent.Name if parent else name,
        kind or ("soft" if SOFT.search(name) else "hard"),
    )


def put(name, label, parts, pl=at(), kind=None):
    """One component: a group of its own that can be moved as a whole in FreeCAD."""
    comp = doc.addObject("App::Part", name)
    assert comp.Name == name, (name, comp.Name)
    comp.Label, comp.Placement = unique(label), pl
    _group.addObject(comp)
    for key, lab, shape, colour, *more in parts:
        lab = "Body of " + lab if lab == label else lab
        add(
            key[1:] if key.startswith("=") else name + (key or "Body"),
            lab,
            shape,
            colour,
            *more,
            parent=comp,
            kind=kind,
            pl=pl,
        )


def repeat(parts, places):
    """The same component several times, as one."""
    return [(p[0], p[1], many(*[placed(p[2], pl) for pl in places]), *p[3:]) for p in parts]


def hit(name, x0, y0, z0, x1, y1, z1, pl=at()):
    """Hidden box in the current group: collision shape for Gazebo, read by export_gazebo.py."""
    b = doc.addObject("Part::Box", "Hit" + name)
    b.Label = "Collision shape " + name
    b.Length, b.Width, b.Height = x1 - x0, y1 - y0, z1 - z0
    b.Placement = pl.multiply(at(x0, y0, z0))
    b.ViewObject.Visibility = False
    _group.addObject(b)


# ---- helpers ------------------------------------------------------------------------------------
def front(x, y, z):
    """Placement on a surface that faces the operator."""
    return frame((x, y, z), X, Z)


def outside(x, z, s, y=SIDE):
    """Placement on the outer side s (-1 front, 1 back) of the conveyor.

    Local x along the belt, y outwards, z up.
    """
    return frame((x, s * y, z), (s, 0, 0), (0, s, 0))


def facing(x, z, s, y=SIDE):
    """The same place with local z outwards and y up."""
    return frame((x, s * y, z), (-s, 0, 0), Z)


def corner(p, a, b):
    """Placement of an angle bracket in the inner corner p, legs along a and b."""
    return frame(p, a, V(*b).cross(V(*a)))


LEFT, RIGHT, FRONT, BACK, DOWN, UP = (
    (-1, 0, 0), (1, 0, 0), (0, -1, 0), (0, 1, 0), (0, 0, -1), (0, 0, 1)
)


def beam(name, p, axis, length):
    add(name, f"Profile 4040 x {length:g} mm", c.profile(p, axis, length), ALU)


def cable(name, label, colour, d, points, r=None):
    add(name, label, tube(points, d, r), colour, kind="cable")


def table(tag, x0, y0, x1, y1, top):
    """Table for a bin: four legs, a frame and a top plate."""
    legs = [(x, y) for x in (x0 + 20, x1 - 20) for y in (y0 + 20, y1 - 20)]
    for i, (x, y) in enumerate(legs, 1):
        beam(f"{tag}Leg{i}", (x, y, 60), Z, top - 65)
    put(
        f"{tag}Feet",
        "Levelling feet M12, 4 pcs",
        repeat(c.leveling_foot(), [at(x, y) for x, y in legs]),
    )
    z, br = top - 25, []
    for i, y in enumerate((y0 + 20, y1 - 20), 1):
        beam(f"{tag}BeamX{i}", (x0 + 40, y, z), X, x1 - x0 - 80)
        br += [corner((x0 + 40, y, z - 20), RIGHT, DOWN), corner((x1 - 40, y, z - 20), LEFT, DOWN)]
    for i, x in enumerate((x0 + 20, x1 - 20), 1):
        beam(f"{tag}BeamY{i}", (x, y0 + 40, z), Y, y1 - y0 - 80)
        br += [corner((x, y0 + 40, z - 20), BACK, DOWN), corner((x, y1 - 40, z - 20), FRONT, DOWN)]
    put(f"{tag}Brackets", "Angle brackets 40 x 40, 8 pcs", repeat(c.angle_bracket(), br))
    add(
        f"{tag}Top",
        "Table plate 5 mm",
        rbox(x0, y0, top - 5, x1, y1, top, 6).cut(
            [cyl((x, y, top - 6), Z, 6, 8) for x, y in legs]
        ),
        STEEL,
    )


def chute(pl, eye=None):
    """2 mm sheet.

    Eye = place of a photo-eye: opening in both walls and a shelf for the sensor bracket.
    """
    w, t, h = CHUTE_W / 2, 2, 45
    s = [
        box(0, -w - t, -t, CHUTE_L, w + t, 0),
        box(0, -w - t, 0, CHUTE_L, -w, h),
        box(0, w, 0, CHUTE_L, w + t, h),
    ]
    if eye:
        s += [
            box(eye - 26, -w - t - 31, -14, eye - 1, -w - t, -12),
            box(eye - 26, -w - t - 2, -14, eye - 1, -w - t, 10),
        ]
    s = fuse(*s)
    return placed(s.cut(cyl((eye, -w - 9, EYE_H), Y, 20, 2 * w + 18)) if eye else s, pl)


def hit_chute(tag, pl):
    w = CHUTE_W / 2
    hit(f"{tag}ChuteFloor", 0, -w - 2, -20, CHUTE_L, w + 2, 0, pl)
    hit(f"{tag}ChuteWall1", 0, -w - 12, -20, CHUTE_L, -w, 45, pl)
    hit(f"{tag}ChuteWall2", 0, w, -20, CHUTE_L, w + 12, 45, pl)


def bin_on_table(tag, x0, y0, z0, colour):
    l, w, h = BIN
    x1, y1 = x0 + l, y0 + w
    add(
        f"{tag}Bin",
        f"Bin {tag.upper()} {l} x {w} x {h}",
        placed(c.euro_bin(l, w, h), at(x0 + l / 2, y0 + w / 2, z0)),
        colour,
    )
    add(
        f"{tag}Text",
        f"Text {tag.upper()}",
        text(tag.upper(), 80, front(x0 + l / 2, y0 + 6, z0 + 80), 0.8),
        WHITE,
    )
    t, z1 = 20, z0 + h  # thicker than the real wall, so that nothing falls through
    hit(f"{tag}BinFloor", x0, y0, z0 + 4 - t, x1, y1, z0 + 4)
    hit(f"{tag}BinWall1", x0 + 9 - t, y0, z0, x0 + 9, y1, z1)
    hit(f"{tag}BinWall2", x1 - 9, y0, z0, x1 - 9 + t, y1, z1)
    hit(f"{tag}BinWall3", x0, y0 + 9 - t, z0, x1, y0 + 9, z1)
    hit(f"{tag}BinWall4", x0, y1 - 9, z0, x1, y1 - 9 + t, z1)
    table(tag, x0, y0, x1, y1, z0)


# =================================================================================================
def conveyor():
    group("Conveyor", "1 Conveyor")
    half = AXES / 2

    def loop(r, w):
        return fuse(
            box(-half, -w / 2, ZA - r, half, w / 2, ZA + r),
            cyl((-half, -w / 2, ZA), Y, 2 * r, w),
            cyl((half, -w / 2, ZA), Y, 2 * r, w),
        )

    add(
        "Belt",
        f"Belt PU {BELT_W} x {BELT_T} mm",
        loop(ROLL_R + BELT_T, BELT_W).cut(loop(ROLL_R, BELT_W + 2)),
        (0.09, 0.10, 0.11),
    )

    def shell(x):
        return cyl((x, -102, ZA), Y, 2 * ROLL_R, 204).cut(
            [cyl((x, -103, ZA), Y, 50, 5), cyl((x, 98, ZA), Y, 50, 5)]
        )

    put(
        "RollerDrive",
        "Drive roller D60",
        [
            ("Shell", "Tube D60 with rubber coating", shell(half), (0.20, 0.20, 0.21)),
            (
                "Shaft",
                "Shaft D20, end D18 into the gearbox",
                fuse(cyl((half, -158, ZA), Y, 20, 314.5), cyl((half, 156.5, ZA), Y, 17.9, 78.5)),
                CHROME,
            ),
            (
                "EndBolts",
                "Retaining washer and M6 bolt",
                many(cyl((half, 235, ZA), Y, 28, 3), hex_bolt((half, 238, ZA), Y, 6)),
                ZINC,
            ),
        ],
    )
    put(
        "RollerTail",
        "Tail roller D60",
        [
            ("Shell", "Tube D60", shell(-half), STEEL),
            (
                "Shaft",
                "Shaft D20, end D6 to the encoder",
                fuse(cyl((-half, -158, ZA), Y, 20, 314.5), cyl((-half, -168, ZA), Y, 5.95, 10)),
                CHROME,
            ),
        ],
    )
    bars, legs = (-860, -280, 480, 860), (-950, 0, 950)
    bed = fuse(
        box(-half + 35, -100, BELT_TOP - BELT_T - 4, half - 35, 100, BELT_TOP - BELT_T),
        box(-half + 35, -88, 713, half - 35, -86, 743),
        box(-half + 35, 86, 713, half - 35, 88, 743),
    )
    add(
        "SliderBed",
        "Slider bed, stainless 4 mm",
        bed.cut([box(x - 21, -90, 700, x + 21, 90, 743) for x in bars]),
        CHROME,
    )
    for i, x in enumerate(bars, 1):
        beam(f"CrossBar{i}", (x, -104, 723), Y, 208)
    hit("Belt", -half, -BELT_W / 2, ZA - ROLL_R - BELT_T, half, BELT_W / 2, BELT_TOP)
    for i, x in enumerate((-half, half), 1):
        q = doc.addObject("Part::Cylinder", f"HitBeltEnd{i}")
        q.Radius, q.Height, q.Placement = (
            ROLL_R + BELT_T, BELT_W, App.Placement(V(x, BELT_W / 2, ZA), App.Rotation(X, 90))
        )
        q.Label, q.ViewObject.Visibility = f"Collision shape BeltEnd{i}", False
        _group.addObject(q)

    # frame
    bolts, brackets, caps, feet = [], [], [], []
    for tag, s in (("Front", -1), ("Back", 1)):
        hit(
            f"Side{tag}",
            -half - 70,
            min(s * 104, s * SIDE),
            680,
            half + 55,
            max(s * 104, s * SIDE),
            745,
        )
        add(
            f"SidePlate{tag}",
            "Side plate 8 mm",
            rbox(-1150, s * 104, 680, 1150, s * SIDE, 745, 6, Y),
            ALU,
        )
        bolts += [cap_screw((x, s * SIDE, 723), (0, s, 0), 8) for x in bars]
        for i, x in enumerate(legs, 1):
            beam(f"Leg{tag}{i}", (x, s * Y_LEG, 60), Z, 675)
            bolts += [cap_screw((x, s * 104, z), (0, -s, 0), 8) for z in (700, 730)]
            caps.append(c.end_cap((x, s * Y_LEG, 735), Z))
            feet.append(at(x, s * Y_LEG))
        for i, (x0, x1) in enumerate(zip(legs, legs[1:]), 1):
            beam(f"LongBeam{tag}{i}", (x0 + 20, s * Y_LEG, 300), X, x1 - x0 - 40)
            brackets += [
                corner((x0 + 20, s * Y_LEG, 280), RIGHT, DOWN),
                corner((x1 - 20, s * Y_LEG, 280), LEFT, DOWN),
            ]
        # end plates with bearings; the tail end can be pushed out to tension the belt
        for end, x, x0, x1, xb in (
            ("Tail", -half, -1270, -1075, -1090), ("Drive", half, 1110, 1255, 1130)
        ):
            q = rbox(x0, s * SIDE, 655, x1, s * 122, 782, 12, Y)
            if end == "Tail":
                q = fuse(q, box(-1135, s * 122, 704, -1123, s * 142, 730)).cut(
                    [
                        rbox(x - 33, -130, ZA - 18, x + 33, 130, ZA + 18, 17.9, Y),
                        cyl((-1140, s * 131, ZA), X, 10.2, 30),
                    ]
                )
                put(
                    f"TakeUp{tag}",
                    "Belt tension bolt M10",
                    [
                        (
                            "Bolts",
                            "M10 bolt and nuts",
                            many(
                                cyl((-1157, s * 131, ZA), X, 10, 60),
                                hexa((-1123, s * 131, ZA), X, 16, 8),
                                hexa((-1100, s * 131, ZA), X, 16, 6.5),
                            ),
                            ZINC,
                        )
                    ],
                )
            else:
                q = q.cut(cyl((x, -130, ZA), Y, 38, 260))
            add(f"EndPlate{tag}{end}", "End plate 10 mm", q, STEEL)
            put(f"Bearing{tag}{end}", "Bearing UCF204", c.ucf204(), facing(x, ZA, s, 122))
            bolts += [cap_screw((xb, s * 122, z), (0, s, 0), 8) for z in (695, 730)]
    for i, x in enumerate(legs, 1):
        beam(f"CrossBeam{i}", (x, -SIDE, 200), Y, 2 * SIDE)
        brackets += [corner((x, -SIDE, 180), BACK, DOWN), corner((x, SIDE, 180), FRONT, DOWN)]
    put("FrameFeet", "Levelling feet M12, 6 pcs", repeat(c.leveling_foot(), feet))
    put(
        "FrameBrackets",
        f"Angle brackets 40 x 40, {len(brackets)} pcs",
        repeat(c.angle_bracket(), brackets),
    )
    put(
        "FrameHardware",
        "M8 bolts and profile caps",
        [
            ("Bolts", "M8 bolts", many(bolts), ZINC),
            ("Caps", "Profile caps 4040", many(caps), BLACK),
        ],
    )
    for i, x in enumerate((-600, 600), 1):
        z = ZA - ROLL_R - BELT_T - 19
        hang = [
            rbox(x - 16, s * SIDE, z - 14, x + 16, s * (SIDE + 4), 700, 5, Y).cut(
                cyl((x, -130, z), Y, 12.2, 260)
            )
            for s in (-1, 1)
        ]
        put(
            f"ReturnRoller{i}",
            "Return roller D38",
            [
                ("Shell", "Tube D38", ring((x, -102, z), Y, 38, 12.2, 204), ZINC),
                ("Shaft", "Shaft D12", cyl((x, -120, z), Y, 12, 240), CHROME),
                ("Hangers", "Roller hangers", many(hang), STEEL),
                (
                    "Bolts",
                    "M6 bolts",
                    many([hex_bolt((x, s * (SIDE + 4), 690), (0, s, 0), 6) for s in (-1, 1)]),
                    ZINC,
                ),
            ],
        )

    # infeed guides
    for tag, s in (("Front", -1), ("Back", 1)):
        hit(f"Guide{tag}", -1130, min(s * 50, s * 56), 760, -600, max(s * 50, s * 56), 790)
        add(
            f"Guide{tag}",
            "Infeed guide, UHMW",
            rbox(-1130, s * 50, 760, -600, s * 56, 790, 3, Y),
            WHITE,
        )
        put(
            f"GuideHolder{tag}",
            "Guide holders, 2 pcs",
            repeat(c.rail_holder(), [outside(x, 775, s) for x in (-1035, -700)]),
        )
    add(
        "DirectionText",
        "Belt direction text",
        text("BELT DIRECTION >>>", 16, front(670, -SIDE, 713)),
        BLUE,
    )

    # drive: worm gear on the roller shaft, held by a torque arm at the leg
    put("Gearbox", "Gearbox NMRV040 i = 10", c.nmrv040(), frame((half, 196, ZA), DOWN, FRONT))
    put(
        "Motor",
        "Motor 0.18 kW 4 pole 63B14 (via drive: DO1 run, AO1 speed)",
        c.motor_63(),
        frame((half - 40, 196, ZA - 70), Y, X),
    )
    leg = (legs[-1], 690)
    arm = fuse(
        cyl((half, 155.5, ZA), Y, 100, 5),
        cyl((leg[0], 155.5, leg[1]), Y, 40, 5),
        prism(
            [
                (leg[0] + 4, leg[1] + 19),
                (half - 8, ZA + 38),
                (half - 8, ZA - 44),
                (leg[0] + 4, leg[1] - 19),
            ],
            5,
            frame((0, 160.5, 0), X, Z),
        ),
    )
    arm = arm.cut([cyl((half, 150, ZA), Y, 62, 20)] + [cyl((leg[0], 150, leg[1]), Y, 8.5, 20)])
    put(
        "TorqueArm",
        "Torque arm",
        [
            ("Plate", "Plate 5 mm", arm, STEEL),
            ("Bush", "Rubber bush", ring((leg[0], 152, leg[1]), Y, 28, 9, 3.5), RUBBER),
            ("Bolts", "M8 bolts", many(hex_bolt((leg[0], 160.5, leg[1]), Y, 8)), ZINC),
        ],
    )

    # encoder on the tail roller
    y = -190
    put(
        "Encoder",
        "Encoder Autonics E40S6-1000-3-T-24 (DI1 = phase A)",
        c.e40s6(),
        frame((-half, y, ZA), Y, LEFT),
    )
    put("Coupling", "Flexible coupling D6", c.coupling(), frame((-half, -169, ZA), Y, LEFT))
    plate = rbox(-half - 55, y, ZA - 27, -half + 55, y + 3, 785, 6, Y).cut(
        [cyl((-half, y - 1, ZA), Y, 20.4, 6)]
    )
    pins = [cyl((x, -187, 770), Y, 12, 65) for x in (-1240, -1160)]
    screws = [cap_screw((x, y, 770), FRONT, 5) for x in (-1240, -1160)] + [
        pan_screw(
            (-half + 15 * math.cos(math.radians(a)), y + 3, ZA + 15 * math.sin(math.radians(a))),
            Y,
            3,
        )
        for a in (90, 210, 330)
    ]
    put(
        "EncoderMount",
        "Encoder mount",
        [
            ("Plate", "Plate 3 mm", plate, ALU),
            ("Posts", "Spacer D12 x 65", many(pins), ZINC),
            ("Screws", "Encoder screws", many(screws), BLACK),
        ],
    )


def camera_station():
    group("CameraStation", "2 Camera station")
    x, z_lens, z = X_POST, BELT_TOP + CAM_H, BELT_TOP + EYE_H
    floor, br = [], []
    for i, s in enumerate((-1, 1), 1):
        y = s * 185
        beam(f"CamPost{i}", (x, y, 10), Z, 1250)
        floor.append(at(x, y))
        br += [corner((x + d * 20, y, 10), (d, 0, 0), UP) for d in (-1, 1)] + [
            corner((x, y - s * 20, 1260), (0, -s, 0), DOWN)
        ]
    base = rbox(-60, -60, 0, 60, 60, 10, 8).cut(
        [cyl((a, b, -1), Z, 12, 12) for a in (-48, 48) for b in (-48, 48)]
    )
    put(
        "CamBases",
        "Floor plates 120 x 120 x 10, 2 pcs",
        repeat(
            [
                ("", "Floor plate", base, STEEL),
                (
                    "Bolts",
                    "M10 anchors",
                    many([hex_bolt((a, b, 10), Z, 10) for a in (-48, 48) for b in (-48, 48)]),
                    ZINC,
                ),
            ],
            floor,
        ),
    )
    beam("CamBeam", (x, -205, 1280), Y, 410)
    put("CamBrackets", "Angle brackets 40 x 40, 6 pcs", repeat(c.angle_bracket(), br))
    add(
        "CamCaps",
        "Profile caps 4040",
        many(c.end_cap((x, 205, 1280), Y), c.end_cap((x, -205, 1280), FRONT)),
        BLACK,
    )
    put("Camera", "Camera Hikrobot MV-CS016-10GC (TRIG)", c.camera(), at(X_CAM, 0, z_lens))
    xp = X_CAM + 14.5
    put(
        "CamPlate",
        "Camera plate 5 mm",
        [
            ("", "Camera plate", rbox(xp, -32, z_lens + 45, xp + 5, 32, z_lens + 86, 3, X), ALU),
            (
                "Screws",
                "M8 bolts",
                many([cap_screw((xp, y, 1280), LEFT, 8) for y in (-23, 23)]),
                BLACK,
            ),
        ],
    )

    # two bar lights that look at the item from the front and from the back
    for i, s in enumerate((-1, 1), 1):
        y, zl = s * 130, 950
        d = V(0, y, zl - BELT_TOP).normalize()                     # from the belt to the lamp
        put(
            f"BarLight{i}",
            "Bar light MV-LLDS-H-200-30-W (STB, via SSR K2)",
            c.bar_light(),
            frame((X_CAM, y, zl), X, d.cross(X)),
        )
        u = d.cross(X)
        a, b = V(0, y, zl) + d * 41 + u * 9, V(0, y, zl) + d * 41 - u * 9
        up, low = (a, b) if a.z > b.z else (b, a)
        web = Part.Face(
            Part.makePolygon(
                [
                    V(x - 9, q.y, q.z)
                    for q in (up, low, V(0, s * 163, low.z), V(0, s * 163, 1002), up)
                ]
            )
        ).extrude(V(18, 0, 0))
        strap = many(
            *[
                box(e - 1, -9, 5, e + 1, 9, 41).cut(cyl((e - 2, 0, 20), X, 6, 4))
                for e in (-100.2, 100.2)
            ],
            box(-99.2, -9, 38.5, 99.2, 9, 41),
        )
        put(
            f"BarMount{i}",
            "Bar light bracket",
            [
                ("Strap", "U plate 2 mm", placed(strap, frame((X_CAM, y, zl), X, u)), BLACK),
                (
                    "Arm",
                    "Angle to the post",
                    many(web, box(x - 18, s * 162, 975, x + 18, s * 165, 1035)),
                    BLACK,
                ),
                ("Screws", "M8 bolts", cap_screw((x, s * 162, 1020), (0, -s, 0), 8), ZINC),
            ],
        )

    # photo-eye that announces an item
    eye = frame((X_EYE, -119, z), Y, LEFT)
    put("EyeIn", "Photo-eye Omron E3Z-R81, item at the camera (DI3)", c.e3z(), eye)
    put("EyeInBracket", "Bracket E39-L104", c.e39_l104(), eye)
    shelf = many(
        box(X_EYE - 45, -143, 735, X_EYE - 4, -SIDE, 738),
        box(X_EYE - 45, -115, 695, X_EYE - 4, -SIDE, 735),
    )
    put(
        "EyeInShelf",
        "Photo-eye angle 3 mm",
        [
            ("", "Angle", shelf, STEEL),
            (
                "Screws",
                "M6 bolts",
                many([cap_screw((X_EYE + d, -115, 712), FRONT, 6) for d in (-36, -14)]),
                ZINC,
            ),
        ],
    )

    def named(parts, name):
        return [("=" + name if q[0] == "" else q[0], *q[1:]) for q in parts]

    put(
        "EyeInMirror",
        "Reflector E39-R1S",
        named(c.e39_r1s(), "EyeInReflector"),
        frame((X_EYE, 117, z), Y, LEFT),
    )
    back = many(
        box(X_EYE - 20, SIDE, 690, X_EYE + 20, 115, 722),
        box(X_EYE - 20, SIDE, 722, X_EYE + 20, 126.5, 725),
        box(X_EYE - 20, 124.5, 725, X_EYE + 20, 126.5, 793),
    )
    put(
        "EyeInMirrorArm",
        "Reflector bracket",
        [
            ("", "Bent plate 2 mm", back, STEEL),
            (
                "Screws",
                "M6 bolts",
                many([cap_screw((X_EYE + d, 115, 706), BACK, 6) for d in (-12, 12)]),
                ZINC,
            ),
        ],
    )


def pusher():
    x, z = X_PUSH, Z_PUSH
    home = at(x, 75, z)  # front of the cylinder plate at rest
    group("Pusher", "3 NG pusher (fixed)")
    put(
        "Cylinder",
        f"Guided cylinder Airtac TCM20X{STROKE}S",
        c.tcm20_body(STROKE) + [
            (
                "Screws",
                "M5 screws to the base plate",
                many(
                    [
                        cyl((dx, y, 12.6), Z, 8.5, 5).cut(hexa((dx, y, 15), Z, 4, 3))
                        for dx in (-14, 14)
                        for y in (33, 153)
                    ]
                ),
                BLACK,
            )
        ],
        home,
    )
    put(
        "ReedHome",
        "Reed switch Airtac CMSG-020, rest position (DI2)",
        c.reed_switch(),
        home.multiply(at(-5.5, 175, 15.4)),
    )
    ports = {"Front": 26.5, "Rear": 44 + STROKE}  # rod side = back to rest, cap side = push
    for tag, y in ports.items():
        put(
            f"Speed{tag}",
            "Speed controller PSL6-01",
            c.speed_controller(),
            home.multiply(frame((25, y, 18), LEFT, FRONT)),
        )
    posts = (172, 262)
    add("PusherBase", "Pusher base plate 10 mm", rbox(x - 45, 102, 746, x + 45, 288, 756, 5), ALU)
    br = [corner((x, 152, 320), FRONT, UP)]
    for i, y in enumerate(posts, 1):
        beam(f"PusherPost{i}", (x, y, 10), Z, 736)
        br += [corner((x + d * 20, y, 10), (d, 0, 0), UP) for d in (-1, 1)]
    holes = [(a, b) for a in (x - 78, x + 78) for b in (137, 297)]
    put(
        "PusherFoot",
        "Pusher floor plate 10 mm",
        [
            (
                "",
                "Floor plate",
                rbox(x - 95, 120, 0, x + 95, 314, 10, 8).cut(
                    [cyl((a, b, -1), Z, 12, 12) for a, b in holes]
                ),
                STEEL,
            ),
            ("Bolts", "M10 anchors", many([hex_bolt((a, b, 10), Z, 10) for a, b in holes]), ZINC),
        ],
    )
    put("PusherBrackets", "Angle brackets 40 x 40, 5 pcs", repeat(c.angle_bracket(), br))

    # pneumatic plate on the left side of the posts: air flows from the back to the front
    xp, zf, zv, yv = x - 23, 500, 600, 180
    put(
        "AirPlate",
        "Pneumatics plate 3 mm",
        [
            ("", "Plate", rbox(xp, 156, 530, xp + 3, 334, 662, 6, X), ALU),
            (
                "Screws",
                "M8 bolts",
                many(cap_screw((xp, 172, 650), LEFT, 8), cap_screw((xp, 262, 578), LEFT, 8)),
                ZINC,
            ),
        ],
    )
    frl = frame((xp - 24, 300, zf), FRONT, X)
    put(
        "AirFilter",
        "Filter regulator Airtac GFR200-08, 0.5 MPa",
        c.gfr200() + [
            (
                "Screws",
                "M5 screws",
                many([cap_screw((q, 22, 53), FRONT, 5) for q in (-17, 17)]),
                ZINC,
            )
        ],
        frl,
    )
    put("AirLock", "Slide valve HSV-08", c.hand_valve(), frl.multiply(at(-53.5, 0, 0)))
    v = frame((xp - 9, yv, zv), FRONT, X)
    put(
        "Valve",
        "Valve Airtac 4V110-06 24 VDC (DO2)",
        c.valve_4v110() + [
            (
                "MountScrews",
                "M3 screws",
                many([pan_screw((q, -9, 4), FRONT, 3) for q in (-21, -35)]),
                ZINC,
            )
        ],
        v,
    )
    fit = {
        "FitIn": (frl.multiply(at(-83.5, 0, 0)).Base, BACK, 8, 14),
        "FitOut": (frl.multiply(at(23.5, 0, 0)).Base, FRONT, 6, 14),
        "FitP": (v.multVec(V(-28, 0, 0)), DOWN, 6, 11),
        "FitA": (v.multVec(V(-21, 0, 27)), UP, 6, 11),
        "FitB": (v.multVec(V(-35, 0, 27)), UP, 6, 11),
    }
    for n, (p, axis, size, af) in fit.items():
        put(
            n,
            f"Hose fitting {size} mm",
            c.push_in(size, af),
            App.Placement(p, App.Rotation(Z, V(*axis))),
        )
    put(
        "Silencers",
        "Bronze silencers 1/8, 2 pcs",
        repeat(
            c.silencer(),
            [v.multiply(App.Placement(V(q, 0, 0), App.Rotation(X, 180))) for q in (-14, -42)],
        ),
    )

    def end(n, h):
        return tuple(fit[n][0] + V(*fit[n][1]) * h)

    ya, yb, yp = (v.multVec(V(q, 0, 0)).y for q in (-21, -35, -28))
    xv, xf, zc = xp - 9, xp - 24, z + 18 + 13
    cable(
        "HoseP",
        "Hose 6 mm, regulator to valve",
        HOSE,
        6,
        [end("FitOut", 16), (xf, yp, zf), (xf, yp, zf + 28), (xv, yp, zf + 62), end("FitP", 16)],
        14,
    )
    cable(
        "HoseA",
        "Hose 6 mm, A to the rear port (push)",
        HOSE,
        6,
        [
            end("FitA", 16),
            (xv, ya, zv + 62),
            (x - 58, ya + 6, zv + 92),
            (x - 58, 75 + ports["Rear"], z - 20),
            (x - 58, 75 + ports["Rear"], zc),
            (x + 4, 75 + ports["Rear"], zc),
        ],
        16,
    )
    cable(
        "HoseB",
        "Hose 6 mm, B to the front port (return)",
        HOSE,
        6,
        [
            end("FitB", 16),
            (xv, yb, zv + 62),
            (x - 67, yb - 6, zv + 92),
            (x - 67, yb - 6, zc),
            (x - 67, 75 + ports["Front"], zc),
            (x + 4, 75 + ports["Front"], zc),
        ],
        16,
    )
    cable(
        "HoseSupply",
        "Supply hose 8 mm, 6 bar",
        (0.10, 0.10, 0.12),
        8,
        [end("FitIn", 16), (xf, 450, zf), (xf, 450, 14), (xf, 600, 14)],
        40,
    )
    put("AirPoint", "Air outlet 6 bar with quick coupler", c.air_point(), at(xf, 600, 14))

    group("PusherMoving", "4 NG pusher (moving)")
    _group.addProperty("App::PropertyLength", "Stroke", "Motion", "Stroke towards -y")
    _group.Stroke = STROKE
    hit("PushPlate", x - PAD_W / 2, 60, z - 20, x + PAD_W / 2, 75, z + 20)
    put("PusherHead", "Push plate with PU pad", c.pusher_pad(PAD_W), home)
    put("CylinderHead", "Front plate, guide rods and piston rod TCM20", c.tcm20_head(STROKE), home)


def ng_lane():
    group("NgLane", "5 NG lane")
    x, a = X_CHUTE, math.radians(SLOPE)
    pl = frame((x, -SIDE - 2, 743), (0, -math.cos(a), -math.sin(a)), X)
    d, w = 120, CHUTE_W / 2 + 2  # photo-eye along the chute, outside of the walls
    add("NgChute", "NG chute, stainless 2 mm", chute(pl, d), CHROME)
    hit_chute("Ng", pl)
    put(
        "NgFlange",
        "Chute flange to the side plate",
        [
            ("", "Flange 2 mm", box(x - w, -SIDE, 690, x + w, -SIDE - 2, 739), CHROME),
            (
                "Screws",
                "M6 bolts",
                many([cap_screw((x + q, -SIDE - 2, 706), FRONT, 6) for q in (-90, 0, 90)]),
                ZINC,
            ),
        ],
    )
    eye = pl.multiply(frame((d, -w - 8.5, EYE_H), Y, LEFT))
    put("EyeNg", "Photo-eye Omron E3Z-R81, NG confirmation (DI4)", c.e3z(), eye)
    put("EyeNgBracket", "Bracket E39-L104", c.e39_l104(), eye)
    named = [("=EyeNgReflector" if q[0] == "" else q[0], *q[1:]) for q in c.e39_r1s()]
    put("EyeNgMirror", "Reflector E39-R1S", named, pl.multiply(frame((d, w + 0.2, EYE_H), Y, Z)))
    y = -285
    along_chute = (-y - SIDE - 2) / math.cos(a)
    for i, s in enumerate((-1, 1), 1):
        beam(f"NgPost{i}", (x + s * (w + 20), y, 60), Z, 600)
    put(
        "NgPostFeet",
        "Levelling feet M12, 2 pcs",
        repeat(c.leveling_foot(), [at(x + s * (w + 20), y) for s in (-1, 1)]),
    )
    put(
        "NgPostHardware",
        "Chute screws and profile caps",
        [
            (
                "Caps",
                "Profile caps",
                many([c.end_cap((x + s * (w + 20), y, 660), Z) for s in (-1, 1)]),
                BLACK,
            ),
            (
                "Screws",
                "M6 pan head screws",
                many(
                    [
                        placed(pan_screw((along_chute, s * (w - 2), 18), (0, -s, 0), 6), pl)
                        for s in (-1, 1)
                    ]
                ),
                ZINC,
            ),
        ],
    )
    bin_on_table("Ng", x - BIN[0] / 2, -340 - BIN[1], 375, RED)


def ok_lane():
    group("OkLane", "6 OK lane")
    a, w = math.radians(SLOPE), CHUTE_W / 2 + 2
    x = AXES / 2 + 36
    pl = frame((x, 0, 733), (math.cos(a), 0, -math.sin(a)), Y)
    add("OkChute", "OK chute, stainless 2 mm", chute(pl), CHROME)
    hit_chute("Ok", pl)
    for i, s in enumerate((-1, 1), 1):
        beam(f"OkPost{i}", (x + 150, s * (w + 20), 60), Z, 590)
    put(
        "OkPostFeet",
        "Levelling feet M12, 2 pcs",
        repeat(c.leveling_foot(), [at(x + 150, s * (w + 20)) for s in (-1, 1)]),
    )
    put(
        "OkPostHardware",
        "Chute screws and profile caps",
        [
            (
                "Caps",
                "Profile caps",
                many([c.end_cap((x + 150, s * (w + 20), 650), Z) for s in (-1, 1)]),
                BLACK,
            ),
            (
                "Screws",
                "M6 pan head screws",
                many(
                    [
                        placed(pan_screw((150 / math.cos(a), s * (w - 2), 16), (0, -s, 0), 6), pl)
                        for s in (-1, 1)
                    ]
                ),
                ZINC,
            ),
        ],
    )
    bin_on_table("Ok", x + 210, -BIN[1] / 2, 375, GREEN)


def control_panel():
    group("ControlPanel", "7 Electrical panels and buttons")
    inner = {"PlcPlate", "PlcMcb", "OrangePi", "Guard24V", "Plc"}
    for name, label, parts, pl in panels.openplc_box():
        put(
            name,
            label,
            parts,
            FRAME_PLC.multiply(pl),
            "inside" if name in inner else "cable" if name == "PlcWire" else None,
        )
    for name, label, parts, pl in panels.power_box():
        put(name, label, parts, FRAME_POWER.multiply(pl), "cable" if name == "PowerWire" else None)
    put(
        "PlcBoxFixing",
        "Bolts of the OpenPLC box to the frame",
        [
            (
                "Bolts",
                "M8 bolts",
                many([hex_bolt((u, v, -17), Z, 8) for u in (5, 245) for v in (-40, 390)]),
                ZINC,
            )
        ],
        FRAME_PLC,
    )
    put("TowerLight", "Tower light XVGB3SM", c.tower_light(), at(-1510, 0, 1300))

    # stand
    y, posts, br = 120, (-2250, -1890, -1430), []
    for i, x in enumerate(posts, 1):
        beam(f"StandFoot{i}", (x, -180, 80), Y, 420)
        beam(f"StandPost{i}", (x, y, 100), Z, 1240)
        beam(f"StandArm{i}", (x, -62, 200), Y, 162)
        br += [
            corner((x, y - 20, 100), FRONT, UP),
            corner((x, y + 20, 100), BACK, UP),
            corner((x, y - 20, 180), FRONT, DOWN),
        ]
    for i, (x0, x1, z) in enumerate(
        ((-2250, -1890, 1315), (-2250, -1890, 885), (-1890, -1430, 1315), (-1890, -1430, 685)), 1
    ):
        beam(f"StandBeam{i}", (x0 + 20, y, z), X, x1 - x0 - 40)
        br += [corner((x0 + 20, y, z - 20), RIGHT, DOWN), corner((x1 - 20, y, z - 20), LEFT, DOWN)]
    put("StandBrackets", f"Angle brackets 40 x 40, {len(br)} pcs", repeat(c.angle_bracket(), br))
    put(
        "StandFeet",
        "Levelling feet M12, 6 pcs",
        repeat(c.leveling_foot(), [at(x, q) for x in posts for q in (-160, 220)]),
    )
    add(
        "StandCaps",
        "Profile caps 4040",
        many(
            [c.end_cap((x, y, 1340), Z) for x in posts]
            + [c.end_cap((x, q, 80), (0, d, 0)) for x in posts for q, d in ((-180, -1), (240, 1))]
            + [c.end_cap((x, -62, 200), FRONT) for x in posts]
        ),
        BLACK,
    )

    # operator boxes on the camera post
    put(
        "StartStop",
        "START / STOP box Schneider XALD213 (DI5, DI6)",
        c.start_stop(),
        front(X_POST, -205, 1040),
    )
    put("EmergencyStop", "E-stop Schneider XALK178E, 2 NC", c.e_stop(), front(X_POST, -205, 1145))
    put(
        "ButtonGland", "Cable gland M16", c.gland(16), frame((X_POST, -228, 987), X, FRONT), "soft"
    )
    add("ButtonNipple", "M20 nipple between the boxes", cyl((X_POST, -228, 1093), Z, 20, 18), ZINC)


def cables():
    group("Cables", "8 Cable routes")
    x0, x1, zt = -2285, 1015, 220
    tray = box(x0, -50, zt, x1, 50, zt + 50).cut(
        box(x0 - 1, -48.5, zt + 1.5, x1 + 1, 48.5, zt + 51)
    )
    n = int((x1 - x0) // 50)
    tray = tray.cut(
        [
            box(x0 + 13 + 50 * i, y - 3.5, zt - 1, x0 + 38 + 50 * i, y + 3.5, zt + 2)
            for i in range(n)
            for y in (-28, 0, 28)
        ]
        + [box(x0 + 13 + 50 * i, -51, zt + 22, x0 + 38 + 50 * i, 51, zt + 29) for i in range(n)]
    )
    add("Tray", "Perforated cable tray 100 x 50", tray, ZINC)
    # field cables follow the legs and posts down to the tray

    def glb(f, *q):
        return tuple(f.multVec(V(*q)))

    over = zt + 55  # cables cross the edge of the tray here, below the long beams

    def to_power(name, label, col, d, start, lane, key):
        """From a device through the tray and a gland into the power panel."""
        u, zg, _ = panels.GLANDS[key]
        x, y, z = glb(FRAME_POWER, u, -47, zg)
        xi, low = start[-1][0], zt + 2 + d / 2
        cable(
            name,
            label,
            col,
            d,
            [
                *start,
                (xi, lane, over),
                (xi, lane, low),
                (x, lane, low),
                (x, lane, 470),
                (x, y, 590),
                (x, y, z),
                *[glb(FRAME_POWER, *q) for q in panels.inside(key)],
            ],
            3.5 * d,
        )

    def box_a(key):
        u, zg = panels.GLANDS_PLC[key]
        return glb(FRAME_PLC, u, -45, zg)

    m = made["MotorBody"].obj.getParentGeoFeatureGroup().Placement
    to_power(
        "CableMotor",
        "Motor cable 4G1.5, shielded",
        (0.93, 0.50, 0.12),
        9,
        [
            glb(m, 74, 0, 114.5), glb(m, 74, 0, 150), (1160, 270, 450), (975, 132, 400),
            (975, 132, over),
        ],
        -38,
        "motor",
    )
    for i, (key, lane, s) in enumerate((("lamp_front", -28, -1), ("lamp_rear", 42, 1)), 1):
        q = made[f"BarLight{i}Body"].obj.getParentGeoFeatureGroup().Placement
        a, b = glb(q, 99, 0, 20), glb(q, 116, 0, 20)
        to_power(
            f"CableLamp{i}",
            "Bar light cable 2 x 0.5",
            BLACK,
            5,
            [
                a,
                b,
                (b[0], s * 178, 935),
                (X_POST + 26.5, s * 185, 880),
                (X_POST + 26.5, s * 185, over),
            ],
            lane,
            key,
        )
    to_power(
        "CableButtons",
        "Button and E-stop cable 8 x 0.5",
        GREY,
        8,
        [
            (X_POST, -228, 975), (X_POST, -228, 930), (X_POST, -212, 880), (X_POST, -212, 330),
            (X_POST + 44, -212, over),
        ],
        -6,
        "buttons",
    )
    for name, label, eye, lane, key in (
        ("CableEyeIn", "Photo-eye cable DI3", "EyeIn", -15, "eye_in"),
        ("CableEyeNg", "Photo-eye cable DI4", "EyeNg", -21, "eye_ng"),
    ):
        q = made[eye + "Body"].obj.getParentGeoFeatureGroup().Placement
        a, b = (tuple(q.multVec(V(*k))) for k in c.e3z_cable(11))
        down = (
            [(b[0], -162.5, b[2] - 25), (b[0], -162.5, over)]
            if eye == "EyeIn"
            else [
                (85, -180, 645), (30, -160, 635), (0, -154.5, 600), (0, -154.5, 345),
                (75, -154.5, over),
            ]
        )
        # along the camera post, along the leg of the conveyor
        to_power(name, label, BLACK, 4, [a, b, *down], lane, key)
    to_power(
        "CableEncoder",
        "Encoder cable 5 x 0.2, shielded",
        BLACK,
        5,
        [
            (-1200, -212, ZA - 32), (-1200, -212, ZA - 54), (-1180, -190, 635), (-1000, -138, 635),
            (-973, -132, 600), (-973, -132, over),
        ],
        22,
        "encoder",
    )
    x = X_PUSH
    to_power(
        "CableReed",
        "Reed switch cable",
        GREY,
        3.5,
        [
            (x - 5.5, 276.5, 789.4), (x - 5.5, 298, 789.4), (x - 4, 298, 762), (x - 4, 296, 738),
            (x - 4, 284.5, 700), (x - 4, 284.5, 345), (x + 24, 284.5, over),
        ],
        29,
        "reed",
    )
    q = made["ValveBody"].obj.getParentGeoFeatureGroup().Placement
    a, b = glb(q, -98, 0, 43), glb(q, -112, 0, 43)
    to_power(
        "CableValve",
        "Valve cable 2 x 0.75",
        BLACK,
        5,
        [
            a,
            b,
            (a[0], 341, a[2]),
            (x + 7, 341, 620),
            (x + 7, 285.5, 580),
            (x + 7, 285.5, 345),
            (x + 30, 285.5, over),
        ],
        35,
        "valve",
    )

    # camera to the OpenPLC box: network and trigger, over the beam and down the back post
    zc = BELT_TOP + CAM_H + 86.5
    plug = [
        box(X_CAM - 5.8, -1.2, zc + 3, X_CAM + 5.8, 12.7, zc + 22),
        cyl((X_CAM, -7.5, zc + 6), Z, 9.5, 16),
    ]
    add("CameraPlugs", "RJ45 and I/O plugs of the camera", many(plug), BLACK)
    for name, label, col, d, y, xb, xd, lane, key in (
        (
            "CableLan", "Camera LAN cable, Cat6", (0.16, 0.42, 0.80), 3.8, 5.75, X_POST - 6,
            X_POST - 28, 14, "camera_lan",
        ),
        (
            "CableCamIo", "Camera I/O cable (TRIG)", BLACK, 6, -7.5, X_POST + 7, X_POST + 40, 7,
            "camera_io",
        ),
    ):
        xa, ya, za = box_a(key)
        low = zt + 2 + d / 2
        cable(
            name,
            label,
            col,
            d,
            [
                (X_CAM, y, zc + 21), (X_CAM, y, zc + 48), (xb, y + 14, zc + 48), (xb, 44, 1306),
                (xb, 224, 1306), (xb, 224, 340), (xd, 224, over), (xd, lane, over),
                (xd, lane, low), (xa, lane, low), (xa, lane, 520), (xa, ya, 760), (xa, ya, za),
            ],
            12,
        )
    # network of the plant: out of the left end of the tray
    ends = [x0 - 25, x0 - 50]
    for k, (xd, lane) in enumerate(zip(ends, (-10, -16)), 1):
        xa, ya, za = box_a(f"plant_{k}")
        cable(
            f"CablePlant{k}",
            f"Plant LAN cable, {('LAN 2 Orange Pi', 'Ethernet OpenPLC')[k - 1]}",
            (0.16, 0.42, 0.80),
            3.8,
            [
                (xa, ya, za), (xa, ya, 760), (xa, lane, 520), (xa, lane, zt + 4),
                (xd, lane, zt + 4), (xd, lane, 5), (xd, 250, 5), (xd, 270, 30), (xd, 296, 30),
            ],
            14,
        )
    put(
        "PlantBox",
        "Plant LAN box",
        c.floor_box("LAN", [xd - sum(ends) / 2 for xd in ends], 12),
        at(sum(ends) / 2, 300),
    )
    # links between the two boxes: second layer in the tray
    for name, label, col, d, key, lane in (
        ("Link24V", "24 V to the OpenPLC box 2 x 1.5", BLACK, 8, "l_24v", 40),
        ("LinkDi", "DI cable 12 x 0.5", GREY, 9, "l_di", 28),
        ("LinkK1", "Relay K1 cable 2 x 0.75", BLACK, 6, "l_k1", 16),
        ("LinkDo", "DO and STB cable 12 x 0.5", GREY, 9, "l_do", -24),
        ("LinkAo", "AO1 cable, shielded", GREY, 6, "l_ao", -37),
    ):
        u, zg, _ = panels.GLANDS[key]
        x, y, z = glb(FRAME_POWER, u, -47, zg)
        xa, ya, za = box_a(key)
        low = zt + 14 + d / 2
        cable(
            name,
            label,
            col,
            d,
            [
                *[glb(FRAME_POWER, *q) for q in panels.inside(key)][::-1],
                (x, y, z),
                (x, y, 590),
                (x, lane, 470),
                (x, lane, low),
                (xa, lane, low),
                (xa, lane, 560),
                (xa, ya, 760),
                (xa, ya, za),
            ],
            3 * d,
        )
    u, zg, _ = panels.GLANDS["mains"]
    x, y, z = glb(FRAME_POWER, u, -47, zg)
    cable(
        "CableMains",
        "Supply cable 220 VAC 3G1.5",
        BLACK,
        8,
        [
            (x, 296, 30),
            (x, 268, 30),
            (x, 240, 6),
            (x, 78, 6),
            (x, 78, 520),
            (x, y, 600),
            (x, y, z),
            *[glb(FRAME_POWER, *q) for q in panels.inside("mains")],
        ],
        30,
    )
    put(
        "SupplyBox",
        "Supply box 220 VAC from the MCB of the building",
        c.floor_box("220 VAC", [0], 20),
        at(x, 300),
    )


def item(tag, x, y=0, yaw=0, defect=None):
    """Example product. The simulation spawns the same parts, see item_feeder.py."""
    parts = c.item_housing()
    for i, (a, b) in enumerate(c.SCREWS[:3 if defect == "missing screw" else 4], 1):
        parts += moved(c.item_screw(37 * i), at(a, b), f"Screw{i}")
    parts += moved(
        c.item_label(defect == "wrong label"),
        turn(Z, 22 if defect == "tilted label" else 0),
        "Label",
    )
    if defect == "scratch":
        parts.append(
            (
                "Scratch",
                "Scratch",
                placed(
                    box(-9, -1, ITEM[2], 9, 1, ITEM[2] + 0.1),
                    App.Placement(V(4, 19, 0), App.Rotation(Z, 12)),
                ),
                BLACK,
            )
        )
    put(
        tag,
        f"Item {'NG: ' + defect if defect else 'OK'}",
        parts,
        App.Placement(V(x, y, BELT_TOP), App.Rotation(Z, yaw)),
    )


def samples():
    group("Samples", "9 Sample items")
    item("ItemA", -900, 4, 5, "wrong label")
    item("ItemB", X_CAM, 0, -6, "tilted label")
    item("ItemC", 60, -4, 3, "missing screw")
    item("ItemD", 620, 5, -4)


def helpers():
    group("Helpers", "10 Helpers: camera view and sensor beams")
    a, b = (math.tan(math.radians(f / 2)) * CAM_H for f in FOV)
    apex, z = V(X_CAM, 0, BELT_TOP + CAM_H), BELT_TOP + 0.5
    q = [V(X_CAM + sx * a, sy * b, z) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    faces = [Part.Face(Part.makePolygon([q[i], q[(i + 1) % 4], apex, q[i]])) for i in range(4)] + [
        Part.Face(Part.makePolygon([*q, q[0]]))
    ]
    s = Part.Solid(Part.Shell(faces))
    add(
        "Fov",
        f"Camera view {2 * a:.0f} x {2 * b:.0f} mm",
        s if s.Volume > 0 else s.reversed(),
        (0.3, 0.7, 1.0),
        85,
    )
    for name, label, eye in (("BeamIn", "Beam DI3", "EyeIn"), ("BeamNg", "Beam DI4", "EyeNg")):
        p, r = made[eye + "Lens"].shape, made[eye + "Reflector"].shape
        u = r.BoundBox.Center - p.BoundBox.Center
        add(
            name,
            label,
            cyl(
                p.BoundBox.Center + u.normalize() * 1.5,
                u,
                2,
                r.distToShape(Part.Vertex(p.BoundBox.Center))[0] - 2,
            ),
            RED,
        )


# ---- checks -------------------------------------------------------------------------------------
def boxes(shape):
    b = shape.BoundBox
    return b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax


def overlap(a, b, gap=0.02):
    """Common volume of two lists of (solid, box)."""
    v = 0
    for s, p in a:
        for t, q in b:
            if all(p[i] < q[i + 3] - gap and q[i] < p[i + 3] - gap for i in range(3)):
                v += s.common(t).Volume
    return v


def check():
    """Everything that would make the real machine, or the simulation of it, jam.

    Returns errors and places where a cable cuts into a part.
    """
    errors, notes = [], []
    solids = {n: [(s, boxes(s)) for s in (m.shape.Solids or [m.shape])] for n, m in made.items()}
    whole = {n: boxes(m.shape) for n, m in made.items()}

    def near(n, m):
        return all(
            whole[n][i] < whole[m][i + 3] and whole[m][i] < whole[n][i + 3] for i in range(3)
        )

    skip = ("Samples", "Helpers")
    static = [
        n for n, m in made.items() if m.group not in (*skip, "PusherMoving") and m.kind == "hard"
    ]
    for i, n in enumerate(static):
        for m in static[i + 1:]:
            if made[n].component != made[m].component and near(n, m):
                v = overlap(solids[n], solids[m])
                if v > 1:
                    errors.append(f"{n} and {m} overlap by {v:.0f} mm3")
    log("static parts checked")
    for n in (n for n, m in made.items() if m.kind == "cable" and m.component == n):
        for m in static:
            if near(n, m):
                v = overlap(solids[n], solids[m])
                if v > 15:
                    notes.append(f"{n} cuts {v:.0f} mm3 into {m}")
    log("cables checked")
    fixed = [
        n for n, m in made.items() if m.group not in (*skip, "PusherMoving") and m.kind != "inside"
    ]
    moving = {n: m.shape for n, m in made.items() if m.group == "PusherMoving"}
    for s in range(0, STROKE + 1, 25):
        for n, shape in moving.items():
            q = shape.copy()
            q.translate(V(0, -s, 0))
            qs, w = [(t, boxes(t)) for t in q.Solids], boxes(q)
            for m in fixed:
                if all(w[i] < whole[m][i + 3] and whole[m][i] < w[i + 3] for i in range(3)):
                    v = overlap(qs, solids[m])
                    if v > 1:
                        errors.append(f"pusher at {s} mm: {n} hits {m}, {v:.0f} mm3")
    l, w, h = ITEM
    way = {
        "item on the belt": box(
            -1150, -w / 2 - 14, BELT_TOP + 0.5, AXES / 2, w / 2 + 14, BELT_TOP + h + 5
        ),
        "camera view": made["Fov"].shape,
        "beam DI3": made["BeamIn"].shape,
        "beam DI4": made["BeamNg"].shape,
    }
    for what, shape in way.items():
        qs, w = [(shape, boxes(shape))], boxes(shape)
        for n in (n for n, m in made.items() if m.group not in skip and m.kind != "inside"):
            if all(w[i] < whole[n][i + 3] and whole[n][i] < w[i + 3] for i in range(3)):
                v = overlap(qs, solids[n], 0)
                if v > 0.1:
                    errors.append(f"{what} is blocked by {n}, {v:.0f} mm3")
    return errors, notes


# ---- pictures -----------------------------------------------------------------------------------
def pictures():
    (HERE / "png").mkdir(exist_ok=True)
    v = Gui.getDocument(doc.Name).activeView()

    def shot(name, direction, show, up=Z, size=(3000, 1700), camera="Perspective"):
        """show: function that says whether a Made is in the picture."""
        for m in made.values():
            m.obj.ViewObject.Visibility = bool(show(m))
        v.setCameraType(camera)
        z = V(*direction).normalize()
        x = up.cross(z).normalize()
        v.setCameraOrientation(App.Rotation(x, z.cross(x), z, "ZXY").Q)
        v.fitAll()
        picture.save(v, HERE / f"png/{name}.png", size)
        log("picture", name)

    def groups(*g):
        return lambda m: m.group in g

    def parts(pattern):
        return lambda m: re.match(pattern, m.component)

    def every(m):
        return m.group != "Helpers"

    shot("cell", (0.35, -1, 0.55), every)
    shot("cell_back", (-0.35, 1, 0.55), every)
    shot("cell_top", (0, 0, 1), every, up=Y)
    shot(
        "camera",
        (0.75, -1, 0.35),
        lambda m: m.group == "CameraStation" or m.component in ("Fov", "BeamIn", "ItemB"),
        size=(1800, 2000),
    )
    shot(
        "camera_close",
        (-0.8, -0.75, 0.3),
        parts("Camera|CamPlate|CamBeam|BarLight|BarMount"),
        size=(1800, 1800),
    )
    shot("operator", (0.35, -1, 0.2), parts("StartStop|EmergencyStop|Button"), size=(1000, 1800))
    shot("reject", (0.8, -0.7, 0.7), groups("Pusher", "PusherMoving", "NgLane"), size=(2200, 1800))
    shot("pusher", (-0.8, 0.75, 0.5), groups("Pusher", "PusherMoving"), size=(1800, 2000))
    shot(
        "cylinder",
        (0.75, 0.55, 0.75),
        parts("Cylinder|PusherHead|ReedHome|Speed|PusherBase$"),
        size=(2000, 1400),
    )
    shot("sensors", (0.45, -1, 0.45), parts("EyeIn"), size=(1800, 1400))
    shot(
        "encoder",
        (-0.55, -1, 0.35),
        parts("Encoder|Coupling|RollerTail|BearingFrontTail|EndPlateFrontTail|TakeUpFront"),
        size=(1800, 1600),
    )
    shot(
        "drive",
        (0.6, 1, 0.35),
        parts("Motor|Gearbox|TorqueArm|RollerDrive|BearingBackDrive|EndPlateBackDrive"),
        size=(1600, 2000),
    )
    shot(
        "panel",
        (0.12, -1, 0.14),
        lambda m: m.group == "ControlPanel" and not re.match(
            "StartStop|EmergencyStop|Button", m.component
        ),
        size=(2600, 2200),
    )
    shot(
        "panel_power",
        (0, -1, 0),
        parts("Power|Gland|Dev|Clamp|U1|PeBar"),
        size=(2000, 2200),
        camera="Orthographic",
    )
    shot(
        "panel_openplc",
        (0, -1, 0),
        parts("Plc|OrangePi|Guard24V"),
        size=(2000, 2000),
        camera="Orthographic",
    )
    for m in made.values():
        m.obj.ViewObject.Visibility = m.group != "Helpers"


def main():
    global doc
    picture.hide_cube()
    doc = App.newDocument("conveyor_cell")
    doc.License = "MIT, except the 3D models of the electronic parts (EasyEDA library)"
    for build in (
        conveyor, camera_station, pusher, ng_lane, ok_lane, control_panel, cables, samples, helpers
    ):
        build()
        log(build.__name__)
    doc.recompute()
    bad = [n for n, m in made.items() if not m.shape.isValid() or m.shape.Volume <= 0]
    log(
        len(made),
        "parts in",
        len({m.component for m in made.values()}),
        "components, invalid shapes:",
        bad or "none",
    )
    lengths = [
        float(m.obj.Label.split()[3])
        for m in made.values()
        if m.obj.Label.startswith("Profile 4040")
    ]
    log(f"profile 4040: {len(lengths)} pieces, {sum(lengths) / 1000:.1f} m")
    if "nocheck" not in os.environ.get("CELL", ""):
        errors, notes = check()
        for e in errors:
            log("ERROR", e)
        for e in notes:
            log("note:", e)
        log(
            "check:",
            f"{len(errors)} problems"
            if errors
            else "no collisions, belt path, camera view and sensor beams are free",
        )
    if "nopictures" not in os.environ.get("CELL", ""):
        pictures()
    v = Gui.getDocument(doc.Name).activeView()
    v.setCameraType("Perspective")
    v.setCameraOrientation(App.Rotation(X, 60).Q)
    v.fitAll()
    doc.saveAs(str(HERE / "conveyor_cell.FCStd"))
    log("saved")


try:
    main()
except BaseException:
    log(traceback.format_exc())
    os._exit(1)
os._exit(0)
