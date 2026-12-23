"""Real components of the sorting cell, drawn from the data sheets of the makers. Units mm.

Every function returns [(key, label, shape, colour[, transparency]), ...] in its own coordinates,
see its docstring.
conveyor_cell.py places them. "est." marks sizes that are not in the data sheet but estimated from
pictures.
Sources: see the table "Where the dimensions come from" in README.md.
"""
import math

import FreeCAD as App
import Part

from shapes import (
    ALU, BLACK, BLUE, BRASS, CHROME, COPPER, DARK, GLASS, GREEN, GREY, ORANGE, PANEL, RED,
    RUBBER, STEEL, V, WHITE, X, Y, YELLOW, Z, ZINC, at, box, cap_screw, cone, cyl, frame, fuse,
    hex_bolt, hexa, many, moved, pan_screw, placed, prism, rbox, ring, side, text, turn,
)


# =================================================================================================
# Pneumatics
# =================================================================================================
def tcm20_body(stroke):
    """Airtac TCM20X...S guided cylinder, fixed part (table for strokes 101-200).

    Origin: front of the front plate while the rods are in; x across (B = 83), +y to the rear, +z
    up with the ports on top.
    """
    y0, y1 = 16, 16 + 37 + stroke                                        # AB, AC + stroke
    b = rbox(-41.5, y0, -18, 41.5, y1, 18, 2.5, Y)                       # B 83, C 36
    n = y1 - y0 + 2
    t = [cyl((0, y0 - 1, 0), Y, 10.4, 20), cyl((0, y0 + 14, 0), Y, 20, y1 - y0 - 20)]
    t += [cyl((x, y0 - 1, 0), Y, 12.3, n) for x in (-27, 27)]             # G 54, D 12
    t += [cyl((0, y0 - 1, 0), Y, 23, 2.2), cyl((0, y1 - 1.2, 0), Y, 23, 3)]
    for x in (-5.5, 5.5):  # sensor grooves on both faces, est.
        for s in (-1, 1):
            t += [
                cyl((x, y0 - 1, s * 15.4), Y, 4.4, n),
                box(x - 1.6, y0 - 1, s * 15.4, x + 1.6, y1 + 1, s * 19),
            ]
    for x in (-22, 22):  # T-slots below: S 44, V 5.5, U 8.5, X 3, W 4.5
        t += [
            box(x - 2.75, y0 - 1, -19, x + 2.75, y1 + 1, -14),
            box(x - 4.25, y0 - 1, -15, x + 4.25, y1 + 1, -10.5),
        ]
    for x in (-14, 14):  # KB 28, MB 17, MC 120, M 9.5 x 5.5, N 5.5
        for y in (y0 + 17, y0 + 137):
            t += [cyl((x, y, 12.5), Z, 9.5, 6), cyl((x, y, -19), Z, 5.5, 40)]
    ports = [y0 + 10.5, y1 - 9]                                          # PD, PF; PB 25
    t += [cyl((25, y, 9), Z, 8.7, 10) for y in ports]
    # plugged ports on the side
    t += [cyl((38, y, 7), X, 8.7, 4) for y in (y0 + 10.5, y0 + 12.5 + stroke)]
    b = b.cut(t)

    def clip(y):
        return ring((0, y, 0), Y, 22.8, 18, 1).cut(box(-3, y - 1, -13, 3, y + 2, -8))

    plugs = [
        cyl((38, y, 7), X, 8.6, 2.6).cut(hexa((39, y, 7), X, 4, 2))
        for y in (y0 + 10.5, y0 + 12.5 + stroke)
    ]
    return [
        ("Body", f"Cylinder body TCM20X{stroke}S", b, ALU),
        ("Cap", "Rear cap of the cylinder", cyl((0, y1 - 3, 0), Y, 22.8, 2), DARK),
        (
            "Clips",
            "C clips and plugs of the side ports",
            many(clip(y0), clip(y1 - 1), *plugs),
            STEEL,
        ),
        (
            "Type",
            "Type text",
            text(f"TCM20x{stroke}S", 6, frame((-31, (y0 + y1) / 2, 18), Y, (-1, 0, 0))),
            BLACK,
        ),
    ]


def tcm20_head(stroke):
    """Moving part of the same cylinder.

    Front plate BA 81 x CA 30 x AD 10, guide rods 12 mm, piston rod 10 mm.
    """
    p = rbox(-40.5, 0, -15, 40.5, 10, 15, 2, Y)
    p = p.cut(
        [cyl((x, -1, z), Y, 4.2, 12) for x in (-35, 35) for z in (-9, 9)]
        + [cyl((x, -1, 0), Y, 11, 6) for x in (-27, 0, 27)]
    )
    rods = [cyl((x, 10, 0), Y, 12, 104 + stroke - 10) for x in (-27, 27)] + [
        cyl((0, 10, 0), Y, 10, stroke + 24)
    ]
    return [
        ("Plate", "Front plate of the cylinder", p, DARK),
        ("Rods", "Guide rods D12 and piston rod D10", many(rods), CHROME),
        ("Piston", "Piston D20 with magnet", cyl((0, stroke + 34, 0), Y, 19.6, 12), BRASS),
        (
            "Screws",
            "Front plate screws",
            many(
                [cyl((x, 5, 0), Y, 9, 4.9).cut(hexa((x, 4.9, 0), Y, 5, 3)) for x in (-27, 0, 27)]
            ),
            BLACK,
        ),
    ]


def pusher_pad(w):
    """Pusher plate w x 40 x 10 with a polyurethane pad.

    Screwed to the front plate of the cylinder. Origin: like the cylinder.
    """
    p = rbox(-w / 2, -10, -20, w / 2, 0, 20, 3, Y).cut(
        [cyl((x, -11, z), Y, 5.5, 12) for x in (-35, 35) for z in (-9, 9)]
        + [cyl((x, -10.1, z), Y, 9.5, 5.6) for x in (-35, 35) for z in (-9, 9)]
    )
    pad = rbox(-w / 2, -15, -20, w / 2, -10, 20, 3, Y)
    return [
        ("=PushPlate", f"Aluminium push plate {w} x 40 x 10", p, ALU),
        ("Pad", "PU pad 5 mm", pad, YELLOW),
        (
            "Screws",
            "M5 screws of the push plate",
            many(
                [
                    cyl((x, -9.8, z), Y, 8.5, 5).cut(hexa((x, -9.9, z), Y, 4, 2.6))
                    for x in (-35, 35)
                    for z in (-9, 9)
                ]
            ),
            BLACK,
        ),
    ]


def reed_switch():
    """Airtac CMSG reed switch in the round groove: 26.8 long.

    Origin: front end, axis of the groove; +y towards the cable.
    """
    b = fuse(cyl((0, 0, 0), Y, 4.2, 26.8), box(-1.4, 0, 0, 1.4, 26.8, 3.3))
    return [
        ("", "Reed switch body", b, BLACK),
        ("Led", "Reed switch LED", box(-0.8, 4, 3.3, 0.8, 7, 3.6), RED),
        ("Screw", "Reed switch lock screw", cyl((0, 11, 3.3), Z, 2.4, 0.5), BRASS),
    ]


def speed_controller():
    """Elbow speed controller G1/8 for 6 mm hose (Airtac PSL6-01).

    Origin: port face, +z out of the port, hose along +x from (24, 0, 13).
    """
    swivel = fuse(cyl((0, 0, 6), Z, 11.5, 14), cyl((0, 0, 13), X, 11, 20))
    knob = cyl((0, 0, 22), Z, 8.5, 8).cut(
        [box(3.9, -0.5, 21, 5, 0.5, 31)]
        + [placed(box(3.9, -0.5, 21, 5, 0.5, 31), turn(Z, 45 * i)) for i in range(1, 8)]
    )
    return [
        (
            "Hex",
            "Brass thread G1/8",
            fuse(hexa((0, 0, 0), Z, 12, 6), cyl((0, 0, 20), Z, 7, 2)),
            BRASS,
        ),
        ("", "Speed controller 6 mm", swivel, DARK),
        ("Knob", "Speed knob", knob, BLACK),
        ("Release", "Hose release ring", ring((20, 0, 13), X, 9.5, 6.2, 3), BLUE),
    ]


def push_in(size=6, hexagon=12):
    """Straight push-in fitting. Origin: port face, +z out; the hose starts at z = 18."""
    return [
        ("Hex", "Fitting thread", hexa((0, 0, 0), Z, hexagon, 7), BRASS),
        ("", f"Hose fitting {size} mm", cyl((0, 0, 7), Z, size + 5, 9), DARK),
        ("Release", "Hose release ring", ring((0, 0, 16), Z, size + 3.5, size + 0.2, 2.5), BLUE),
    ]


def silencer():
    """Sintered bronze silencer G1/8. Origin: port face, +z out."""
    b = cyl((0, 0, 5), Z, 10.5, 17)
    return [
        ("Hex", "Silencer thread", hexa((0, 0, 0), Z, 12, 5), BRASS),
        (
            "",
            "Bronze silencer G1/8",
            b.makeFillet(4, [e for e in b.Edges if e.BoundBox.ZMin > 21.9]),
            COPPER,
        ),
    ]


def valve_4v110():
    """Airtac 4V110-06, 5/2 single solenoid, spring return, 24 VDC.

    98 x 18 x 27, 53.5 high with plug.

    Origin: lower edge of the end cover, middle of the width; body along -x; ports A, B above, R,
    P, S below (x = -14, -28, -42).
    """
    b = rbox(-62, -9, 0, -8, 9, 27, 1.2, X)
    b = b.cut(
        [cyl((x, 0, -1), Z, 8.6, 9) for x in (-14, -28, -42)]
        + [cyl((x, 0, 19), Z, 8.6, 9) for x in (-21, -35)]
        + [cyl((x, -10, 4), Y, 3.3, 20) for x in (-21, -35)]
    )
    ends = [rbox(-8, -9, 0, 0, 9, 27, 1.2, X), rbox(-76, -9, 0, -62, 9, 27, 1.2, X)]
    coil = rbox(-98, -9, 1, -76, 9, 26, 2.5, Y)
    plug = fuse(rbox(-96, -8, 26, -78, 8, 53.5, 2, Z), cyl((-105, 0, 43), X, 11, 9)).cut(
        cyl((-106, 0, 43), X, 5.2, 12)
    )
    return [
        ("", "Valve body 4V110-06", b, ALU),
        ("Ends", "Valve end cover and pilot", many(ends), BLACK),
        ("Coil", "Coil 24 VDC", coil, BLACK),
        ("Plug", "DIN connector with LED", plug, DARK),
        ("Led", "Valve LED", rbox(-91, -3, 53.5, -83, 3, 54, 1), RED),
        ("Manual", "Manual button of the valve", cyl((-69, 0, 27), Z, 5, 1.2), ORANGE),
        ("Label", "Valve label", box(-58, -9.2, 11, -12, -9, 24), BLUE),
        (
            "Type",
            "Type text",
            text("4V110-06", 5.5, frame((-35, -9.2, 17.5), X, Z), fit=42),
            WHITE,
        ),
        (
            "Screws",
            "Valve cover screws",
            many([pan_screw((0, y, z), X, 3) for y, z in ((-5.5, 4), (5.5, 23))]),
            ZINC,
        ),
    ]


def gfr200():
    """Airtac GFR200-08 filter regulator with gauge.

    47 wide, 62 deep, 161 high, 93 of it below the ports. Origin: middle of the port axis (G1/4,
    along x); front towards -y; bracket holes 34 apart at (+-17, 24, 53).
    """
    b = rbox(-23.5, -20, -20, 23.5, 20, 24, 3).cut(
        [cyl((s * 13, 0, 0), (s, 0, 0), 11.6, 12) for s in (-1, 1)]
    )
    bonnet = fuse(cyl((0, 0, 24), Z, 40, 11), cyl((0, 0, 35), Z, 29.5, 9))
    knob = cyl((0, 0, 44), Z, 38, 24)
    knob = knob.makeFillet(3, [e for e in knob.Edges if e.BoundBox.ZMin > 67.9]).cut(
        [placed(box(18.2, -1, 46, 20, 1, 62), turn(Z, 20 * i)) for i in range(18)]
    )
    bracket = fuse(box(-27.5, 22, 36, 27.5, 24, 62), box(-20, -20, 36, 20, 24, 38)).cut(
        [cyl((0, 0, 35), Z, 30, 4)]
        + [rbox(s * 17 - 4, 20, 50.3, s * 17 + 4, 26, 55.7, 2.6, Y) for s in (-1, 1)]
    )
    bowl = fuse(cyl((0, 0, -72), Z, 35, 42), cone((0, 0, -80), Z, 22, 35, 8)).cut(
        cyl((0, 0, -70), Z, 31, 41)
    )
    dial = many(
        [
            placed(box(-0.4, -42.15, 13.5, 0.4, -42, 16), turn(Y, a, (0, 0, 4)))
            for a in range(-135, 136, 27)
        ]
    )
    gauge = ring((0, -22, 4), -Y, 37, 33, 20).fuse(cyl((0, -20, 4), -Y, 14, 3)).fuse(
        cyl((0, -22, 4), -Y, 37, 16)
    )
    return [
        ("", "Filter regulator body GFR200-08", b, GREY),
        ("Label", "Front label", rbox(-20, -20.4, -18, 20, -20, 22, 3, Y), BLUE),
        ("Gauge", "Pressure gauge housing", gauge, BLACK),
        ("Face", "Pressure gauge face 0-1 MPa", cyl((0, -38, 4), -Y, 33, 4), WHITE),
        (
            "Dial",
            "Pressure gauge scale and needle (0.5 MPa)",
            many(dial, placed(box(-0.5, -42.3, 4, 0.5, -42, 15), turn(Y, -5, (0, 0, 4)))),
            BLACK,
        ),
        ("Bonnet", "Regulator neck M30", bonnet, BLACK),
        ("Knob", "Pressure knob", knob, BLACK),
        ("Bracket", "Filter regulator bracket", bracket, STEEL),
        ("Ring", "Bowl ring", cyl((0, 0, -30), Z, 40, 10), BLACK),
        ("Bowl", "Filter bowl", bowl, GLASS, 55),
        ("Element", "Filter element 40 um", cyl((0, 0, -58), Z, 18, 28), WHITE),
        (
            "Drain",
            "Water drain",
            fuse(cyl((0, 0, -85), Z, 14, 5), cyl((0, 0, -93), Z, 8, 8)),
            BLACK,
        ),
    ]


def hand_valve():
    """Lockable slide valve G1/4 that vents the machine (Airtac HSV-08), est.

    Origin: middle, flow along x, 60 long.
    """
    s = cyl((-14, 0, 0), X, 30, 28).cut(
        [placed(box(-15, 14, -1, 15, 16, 1), turn(X, 20 * i)) for i in range(18)]
    )
    return [
        (
            "Ends",
            "Slide valve threads",
            many(hexa((-30, 0, 0), X, 19, 16), hexa((14, 0, 0), X, 19, 16)),
            BRASS,
        ),
        ("", "Slide valve HSV-08 (vents the machine, lockable)", s, RED),
    ]


# =================================================================================================
# Sensors and vision
# =================================================================================================
def e3z():
    """Omron E3Z-R81 retro-reflective sensor, PNP: 10.8 x 20 x 31, dome 2.1.

    Origin: optical axis on the front face, beam along +x, +z up. Screw holes at (-3, 12.7) and
    (-3, -12.7), cable from the lower rear corner.
    """
    b = prism(
        [(0, -15.5), (0, 15.5), (-20, 15.5), (-20, -9), (-13.5, -15.5)],
        10.8,
        frame((0, 5.4, 0), X, Z),
    )
    b = b.cut(
        [cyl((-3, -6, z), Y, 3.2, 12) for z in (-12.7, 12.7)]
        + [cyl((-1, 0, z), X, 7.4, 2) for z in (-4, 4)]
    )
    lens = many(*[cyl((-1, 0, z), X, 7, 1) for z in (-4, 4)])  # emitter 16.7 below the upper hole
    c = V(-16.75, 0, -12.25)
    d = V(-1, 0, -1).normalize()
    dome = cyl((-7.5, 0, 15.5), Z, 5, 1.1).fuse(
        Part.makeSphere(2.4, V(-7.5, 0, 15.2)).common(box(-12, -4, 15.5, -4, 4, 17.6))
    )
    return [
        ("", "Sensor body E3Z-R81", b, BLACK),
        ("Lens", "Emitter and receiver lenses", lens, (0.45, 0.05, 0.06)),
        ("Dome", "Indicator light", dome, (0.95, 0.55, 0.10)),
        (
            "Adjust",
            "Sensitivity and L-ON/D-ON adjusters",
            many(cyl((-11.2, 0, 15.5), Z, 3.4, 0.5), cyl((-15.7, 0, 15.5), Z, 3.4, 0.5)),
            WHITE,
        ),
        (
            "Label",
            "Sensor label",
            many(*[box(-18, s * 5.4, 1, -6.5, s * 5.5, 11) for s in (-1, 1)]),
            (0.75, 0.78, 0.80),
        ),
        ("Boot", "Cable boot", cyl(c - d * 1, d, 6.5, 6), BLACK),
        (
            "Type",
            "Sensor text",
            many(
                text("E3Z", 4.5, frame((-12.2, -5.5, 6), X, Z), fit=9.5),
                text("E3Z", 4.5, frame((-12.2, 5.5, 6), (-1, 0, 0), Z), fit=9.5),
            ),
            BLUE,
        ),
    ]


def e3z_cable(length=12):
    """First point and direction of the sensor cable (4 mm) in the coordinates of e3z()."""
    d = V(-1, 0, -1).normalize()
    a = V(-16.75, 0, -12.25) + d * 4
    return a, a + d * length


def e39_l104():
    """Bracket E39-L104 for the E3Z: the sensor sits on the +y face of the upright plate.

    Origin: as e3z(); foot below at z = -24.
    """
    y = 5.4
    up = prism(
        [(-23, -24), (6, -24), (6, 8), (2, 17), (-9, 17), (-23, -6)],
        1.2,
        frame((0, y + 1.2, 0), X, Z),
    )
    up = up.cut(
        [cyl((-3, y - 1, 12.7), Y, 3.4, 4), rbox(-6, y - 1, -14.4, 1.5, y + 3, -11, 1.6, Y)]
    )
    foot = rbox(-23, y, -24, 6, y + 15, -22.8, 2).cut(
        [rbox(-19, y + 5.5, -25, -10, y + 9.7, -22, 2), rbox(-6, y + 5.5, -25, 3, y + 9.7, -22, 2)]
    )
    screws = [pan_screw((-3, y + 1.2, z), Y, 3) for z in (-12.7, 12.7)] + [
        cap_screw((x, y + 7.6, -22.8), Z, 4) for x in (-14.5, -1.5)
    ]
    return [
        ("", "Bracket E39-L104", fuse(up, foot), ZINC),
        ("Screws", "M3 sensor screws and M4 bracket screws", many(screws), BLACK),
    ]


def e39_r1s():
    """Reflector E39-R1S, 40.3 x 59.9 x 7.5, holes 52 apart.

    Origin: middle of the reflecting face, which looks along -x.
    """
    b = rbox(0.5, -20.15, -29.95, 7.5, 20.15, 29.95, 4, X).cut(
        [cyl((-1, 0, z), X, 3.5, 10) for z in (-26, 26)]
    )
    p = rbox(0, -17.5, -21.5, 0.5, 17.5, 21.5, 1, X)
    grid = [box(-0.1, y - 0.15, -22, 0.25, y + 0.15, 22) for y in range(-14, 15, 7)] + [
        box(-0.1, -18, z - 0.15, 0.25, 18, z + 0.15) for z in range(-14, 15, 7)
    ]
    return [
        ("Body", "Reflector frame", b, WHITE),
        ("", "Reflector E39-R1S", p.cut(grid), (0.86, 0.88, 0.90)),
        (
            "Screws",
            "M3 reflector screws",
            many([pan_screw((0.5, 0, z), (-1, 0, 0), 3) for z in (-26, 26)]),
            ZINC,
        ),
    ]


def e40s6():
    """Autonics E40S6-1000-3-T-24 encoder.

    Origin: mounting face, shaft along +x (6 mm, tip at 20); body 40 x 31 behind it.
    """
    front = cyl((-8, 0, 0), X, 40, 8).cut(
        [
            cyl((-4, 15 * math.cos(math.radians(a)), 15 * math.sin(math.radians(a))), X, 2.6, 5)
            for a in (90, 210, 330)
        ]
    )
    rear = cyl((-31, 0, 0), X, 39.6, 23)
    rear = rear.makeFillet(2, [e for e in rear.Edges if e.BoundBox.XMax < -30.9])
    shaft = cyl((5, 0, 0), X, 6, 15).cut(box(10, -4, 2, 21, 4, 4))
    return [
        ("Front", "Encoder flange", fuse(front, cyl((0, 0, 0), X, 20, 5)), ALU),
        ("", "Encoder E40S6-1000-3-T-24 (DI1 = phase A)", rear, BLACK),
        ("Shaft", "Encoder shaft D6", shaft, CHROME),
        (
            "Boot",
            "Encoder cable boot",
            fuse(cyl((-22, 0, -17), (0, 0, -1), 9, 9), cyl((-22, 0, -26), (0, 0, -1), 7, 6)),
            BLACK,
        ),
        (
            "Label",
            "Encoder label",
            placed(box(-26, -9, 19.6, -12, 9, 19.95), at()),
            (0.75, 0.78, 0.80),
        ),
    ]


def coupling():
    """Autonics coupling 6 mm: 15 x 22, slits, four M3 set screws. Origin: middle, axis x."""
    b = ring((-11, 0, 0), X, 15, 6.1, 22)
    cuts = [
        box(-4.4 + 2.4 * i, -8 if i % 2 else -3, -8, -3.6 + 2.4 * i, 8 if not i % 2 else 3, 8)
        for i in range(5)
    ]
    cuts += [cyl((x, 0, 4), Z, 3, 5) for x in (-8.2, 8.2)]
    return [
        ("", "Flexible coupling D6", b.cut(cuts), ALU),
        (
            "Screws",
            "M3 coupling screws",
            many([cyl((x, 0, 4), Z, 2.9, 2.6) for x in (-8.2, 8.2)]),
            BLACK,
        ),
    ]


def camera():
    """Hikrobot MV-CS016-10GC (29 x 29 x 42) with lens MVL-HF0828M-6MPE (33 x 34.47).

    Origin: front of the lens on the optical axis; the camera looks along -z, the connectors are on
    top.
    """
    z1 = 34.47                                       # flange
    lens = fuse(
        cyl((0, 0, 0), Z, 33, 9),
        cyl((0, 0, 9), Z, 31, 2),
        cyl((0, 0, 11), Z, 33, 9),
        cyl((0, 0, 20), Z, 31.5, 1.5),
        cyl((0, 0, 21.5), Z, 33, 9),
        cyl((0, 0, 30.5), Z, 29, z1 - 30.5),
    )
    knurl = [
        placed(box(16.1, -0.6, z, 18, 0.6, z + 6), turn(Z, 15 * i))
        for z in (12.5, 23)
        for i in range(24)
    ]
    lens = lens.cut([cone((0, 0, -0.01), Z, 29, 22, 6)] + knurl)
    z2 = z1 + 10                                     # C-mount ring in front of the body, est.
    body = rbox(-14.5, -14.5, z2, 14.5, 14.5, z2 + 42, 1.5)
    body = body.cut(
        [
            box(-15, s * 14.5, z2 + 8 + 5 * i, 15, s * 13.9, z2 + 10 + 5 * i)
            for i in range(6)
            for s in (-1, 1)
        ]
    )
    top = z2 + 42
    jack = box(-8.2, -1.5, top, 8.2, 13, top + 3).cut(box(-6, 0.5, top + 0.5, 6, 11, top + 4))
    return [
        ("=Lens", "Lens MVL-HF0828M-6MPE 8 mm", lens, BLACK),
        ("Glass", "Lens glass", cyl((0, 0, 5), Z, 22, 1), (0.10, 0.12, 0.30)),
        ("Mount", "C-mount", cyl((0, 0, z1), Z, 28.6, 10), STEEL),
        ("", "Camera MV-CS016-10GC", body, DARK),
        (
            "Name",
            "Camera text",
            text("MV-CS016-10GC", 3, frame((-14.5, 0, z2 + 38), (0, -1, 0), Z), fit=25),
            WHITE,
        ),
        ("Jack", "RJ45 GigE", jack, ZINC),
        (
            "Io",
            "I/O connector 6 pin (TRIG)",
            ring((0, -7.5, top), Z, 9.5, 7, 6).fuse(cyl((0, -7.5, top), Z, 7, 2)),
            ZINC,
        ),
        ("Led", "Camera LED", cyl((11, -9, top), Z, 2, 0.6), GREEN),
    ]


def bar_light():
    """Hikrobot MV-LLDS-H-200-30-W bar light, 198 x 30 x 30, 24 V 10.5 W.

    Origin: middle of the diffuser, light along -z, length along x.
    """
    prof = (
        [(-15, 1), (-13, 0), (13, 0), (15, 1), (15, 24), (12, 30)]
        + [
            q
            for i in range(5)
            for q in (
                (10 - 4.4 * i, 30), (10 - 4.4 * i, 25), (7.6 - 4.4 * i, 25), (7.6 - 4.4 * i, 30)
            )
        ]
        + [(-12, 30), (-15, 24)]
    )
    body = side(prof, -96, 96).cut(box(-93.5, -11, -1, 93.5, 11, 1))
    caps = [
        side([(-15, 0), (15, 0), (15, 25), (10, 30), (-10, 30), (-15, 25)], x0, x0 + 3)
        for x0 in (-99, 96)
    ]
    screws = [pan_screw((s * 99, y, 15), (s, 0, 0), 3) for s in (-1, 1) for y in (-9, 9)]
    return [
        ("", "Bar light MV-LLDS-H-200-30-W", body, BLACK),
        ("Caps", "End caps of the light", many(caps), DARK),
        (
            "Diffuser", "Light surface 186 x 21.6 mm", box(-93, -10.8, -0.3, 93, 10.8, 1),
            (0.97, 0.98, 1.0),
        ),
        ("Screws", "M3 screws of the light", many(screws), ZINC),
    ]


# =================================================================================================
# Mechanics
# =================================================================================================
def _profile_face():
    """Cross section of a 40 x 40 profile with 8 mm slots (item / Bosch style)."""
    s = [
        (-18, 20), (-4.1, 20), (-4.1, 15.5), (-10, 15.5), (-10, 13.5), (-4.6, 7.75), (4.6, 7.75),
        (10, 13.5), (10, 15.5), (4.1, 15.5), (4.1, 20), (18, 20),
    ]
    m = 18 + 2 / math.sqrt(2)

    def spin(p, k):
        for _ in range(k):
            p = (p[1], -p[0])
        return V(p[0], p[1], 0)

    e = []
    for k in range(4):
        q = [spin(p, k) for p in s]
        e += [Part.makeLine(a, b) for a, b in zip(q, q[1:])]
        e.append(Part.Arc(q[-1], spin((m, m), k), spin(s[0], k + 1)).toShape())
    return Part.Face(Part.Wire(e)).cut(Part.Face(Part.Wire(Part.makeCircle(3.4)))).Faces[0]


PROFILE = _profile_face()


def profile(p, axis, length):
    """4040 profile whose axis starts at p."""
    return placed(
        PROFILE.extrude(V(0, 0, length)), App.Placement(V(*p), App.Rotation(Z, V(*axis)))
    )


def end_cap(p, axis):
    """Plastic cap on the end of a 4040 profile."""
    return placed(
        rbox(-19.8, -19.8, 0, 19.8, 19.8, 3, 2), App.Placement(V(*p), App.Rotation(Z, V(*axis)))
    )


def leveling_foot():
    """M12 foot with 60 mm base for a 4040 profile that starts at z = 60. Origin: on the floor."""
    base = fuse(cyl((0, 0, 0), Z, 60, 8), cone((0, 0, 8), Z, 60, 30, 8), cyl((0, 0, 16), Z, 24, 6))
    stem = fuse(cyl((0, 0, 22), Z, 11.8, 34), hexa((0, 0, 46), Z, 19, 10))
    return [
        ("", "Levelling foot base 60 mm", base, BLACK),
        (
            "Stem",
            "M12 thread, nut and end plate",
            many(stem, rbox(-19.5, -19.5, 56, 19.5, 19.5, 60, 2)),
            ZINC,
        ),
    ]


def angle_bracket():
    """Die-cast 40 x 40 x 36 bracket for two 4040 profiles, two M8 screws.

    Origin: inner corner, legs along +x and +z.
    """
    rib = [(5, 5), (38, 5), (38, 8), (8, 38), (5, 38)]
    b = fuse(
        box(0, -18, 0, 40, 18, 5),
        box(0, -18, 0, 5, 18, 40),
        *[prism(rib, 4, frame((0, y, 0), X, Z)) for y in (-14, 18)],
    )
    return [
        ("", "Angle bracket 40 x 40", b, ALU),
        (
            "Screws",
            "M8 screws and T-nuts",
            many(cap_screw((23, 0, 5), Z, 8), cap_screw((5, 0, 23), X, 8)),
            ZINC,
        ),
    ]


def rail_holder():
    """Bracket, 12 mm rods and cross clamp for a guide rail.

    Origin: outer face of the side plate, height of the rod; +y outwards.
    """
    base = box(-15, 0, -70, 15, 24, -45).cut(cyl((0, 12, -71), Z, 12, 30))
    clamp = rbox(-11, 1, -14, 30, 23, 14, 3, Z).cut(
        [cyl((0, 12, -20), Z, 12, 40), cyl((19, 0, 0), Y, 12, 30)]
    )
    return [
        ("Base", "Rod base", base, ALU),
        (
            "Rods",
            "Rods D12",
            many(cyl((0, 12, -70), Z, 12, 95), cyl((19, -56, 0), Y, 12, 88)),
            CHROME,
        ),
        ("Clamp", "Cross clamp", clamp, BLACK),
        (
            "Screws",
            "Clamp and base screws",
            many(
                cap_screw((10, 24, -57.5), Y, 5),
                cap_screw((-10, 24, -57.5), Y, 5),
                cap_screw((9.5, 23, 0), Y, 6),
            ),
            ZINC,
        ),
    ]


def ucf204():
    """Flange bearing UCF204: 86 x 86, holes 12 mm 64 apart, 33.3 high.

    Origin: centre of the mounting face, +z outwards.
    """
    f = rbox(-43, -43, 0, 43, 43, 12, 13)
    hub = cone((0, 0, 11), Z, 66, 58, 14.5)
    b = fuse(f, hub).cut(
        [cyl((x, y, -1), Z, 12, 20) for x in (-32, 32) for y in (-32, 32)]
        + [cyl((0, 0, -1), Z, 40, 40)]
    )
    inner = ring((0, 0, 2.3), Z, 29, 20.1, 31)
    screws = [
        cyl((10 * c, 10 * s, 30), (c, s, 0), 5, 5.5)
        for c, s in ((1, 0), (math.cos(math.radians(120)), math.sin(math.radians(120))))
    ]
    nipple = V(math.cos(math.radians(45)), math.sin(math.radians(45)), 0) * 29 + V(0, 0, 18)
    return [
        ("", "Bearing housing UCF204", b, (0.13, 0.30, 0.25)),
        ("Seal", "Bearing seal", ring((0, 0, 8), Z, 40, 29, 14), (0.55, 0.12, 0.10)),
        ("Ring", "Inner ring and set screws", many(inner.fuse(screws)), CHROME),
        ("Nipple", "Grease nipple", cyl(nipple, (1, 1, 0.6), 6, 9), BRASS),
        (
            "Bolts",
            "M10 bolts",
            many([hex_bolt((x, y, 12), Z, 10) for x in (-32, 32) for y in (-32, 32)]),
            ZINC,
        ),
    ]


def nmrv040():
    """Worm gearbox NMRV040 i = 10 with 63B14 input flange: 100 x 121.5 x 71, hub 78 long, bore 18.

    Origin: centre of the output bore, output axis y; worm axis 40 above it, input flange at x =
    +70.
    """
    drum = [cyl((0, -35.5, 0), Y, 87, 71)] + [
        cyl((46 * math.cos(math.radians(a)), -35.5, 46 * math.sin(math.radians(a))), Y, 12, 71)
        for a in range(23, 383, 45)
    ]
    foot = [
        box(-50, -35.5, -50, 50, 35.5, -43.5),
        box(-42, -30, -50, 42, 30, -25),
        box(-50, -35.5, 65, 50, 35.5, 71.5),
    ]
    worm = [
        cyl((-50, 0, 40), X, 56, 104),
        box(-44, -29, 8, 44, 29, 68),
        box(-50, -35.5, 56, -43.5, 35.5, 71.5),
        box(43.5, -35.5, 56, 50, 35.5, 71.5),
    ]
    b = fuse(
        *drum, *foot, *worm, cyl((-53, 0, 40), X, 34, 4), cyl((52, 0, 40), X, 68, 8),
        cyl((59, 0, 40), X, 90, 11), ring((0, -36.5, 0), Y, 60, 40, 73),
    )
    b = b.cut(
        [cyl((0, -40, 0), Y, 36, 80)]
        + [cyl((x, y, z), Z, 6.5, 9) for x in (-35, 35) for y in (-30, 30) for z in (-51, 64)]
        + [
            cyl(
                (37.5 * math.cos(math.radians(a)), s * 25, 37.5 * math.sin(math.radians(a))),
                (0, s, 0),
                5,
                12,
            )
            for a in range(0, 360, 45)
            for s in (-1, 1)
        ]
    )
    hub = ring((0, -39, 0), Y, 30, 18, 78).cut(box(-3, -40, 0, 3, 40, 11.8))
    ang = [
        (46 * math.cos(math.radians(a)), 46 * math.sin(math.radians(a)))
        for a in range(23, 383, 45)
    ]
    return [
        ("", "Gearbox NMRV040 i = 10", b, (0.16, 0.28, 0.44)),
        ("Hub", "Hollow shaft D18", hub, CHROME),
        (
            "Seal",
            "Oil seal",
            many(
                [
                    ring((0, s * 35.5 - (3 if s > 0 else -3) * 0.5 - 1.5, 0), Y, 36, 30, 3)
                    for s in (-1, 1)
                ]
            ),
            BLACK,
        ),
        (
            "Screws",
            "Gearbox cover screws",
            many([cap_screw((x, s * 35.5, z), (0, s, 0), 5) for x, z in ang for s in (-1, 1)]),
            ZINC,
        ),
        ("Plug", "Oil plug", hexa((-20, -29, 45), (0, -1, 0), 12, 5), BRASS),
        ("Plate", "Gearbox name plate", box(-18, -29.4, 46, 22, -28.9, 64), ZINC),
        (
            "PlateText",
            "Name plate text",
            text("NMRV040 i=10", 3.6, frame((2, -29.4, 55), X, Z), fit=36),
            BLACK,
        ),
    ]


def motor_63():
    """Three-phase motor 0.18 kW, 4 poles, frame 63 B14: flange 90, holes 75, spigot 60.

    The body of 123 x 190 is an estimate. Origin: flange face, +z towards the fan; terminal box on
    the +x side with an M20 gland that points along +z.
    """
    n = 30
    star = []
    for i in range(n):
        a, w = 2 * math.pi * i / n, 1.25
        for r, s in ((54, -1), (61.5, -1), (61.5, 1), (54, 1)):
            star.append(
                (r * math.cos(a) - s * w * math.sin(a), r * math.sin(a) + s * w * math.cos(a))
            )
    fins = placed(prism(star, 108), at(0, 0, 18))
    front = fuse(cyl((0, 0, 0), Z, 90, 8), cone((0, 0, 8), Z, 96, 122, 10))
    rear = cyl((0, 0, 126), Z, 121, 9)
    fan = cyl((0, 0, 135), Z, 124, 55)
    fan = fan.makeFillet(8, [e for e in fan.Edges if e.BoundBox.ZMin > 189.9])
    fan = fan.cut([placed(box(14, -1.6, 188, 50, 1.6, 192), turn(Z, 15 * i)) for i in range(24)])
    tbox = rbox(52, -42, 30, 96, 42, 114, 5, X)
    lid = rbox(96, -44, 28, 103, 44, 116, 5, X)
    sc = [pan_screw((103, y, z), X, 5) for y in (-36, 36) for z in (36, 108)]
    return (
        [
            ("", "Finned motor housing", fins, (0.16, 0.28, 0.44)),
            ("Shields", "Motor end shields", many(front, rear), (0.16, 0.28, 0.44)),
            ("Fan", "Fan cover", fan, (0.12, 0.13, 0.15)),
            ("Box", "Terminal box", tbox, (0.16, 0.28, 0.44)),
            ("Lid", "Terminal box cover", lid, DARK),
            ("Screws", "Terminal box screws", many(sc), ZINC),
            ("Plate", "Motor name plate", placed(box(-30, -62.2, 45, 30, -61, 85), at()), ZINC),
            (
                "PlateText",
                "Name plate text",
                many(
                    *[
                        text(t, 5, frame((0, -62.2, z), (-1, 0, 0), (0, 0, -1)), fit=54)
                        for t, z in (
                            ("3~ 0.18 kW  4P", 54),
                            ("230/400 V  50 Hz", 65),
                            ("1400/min  IP55", 76),
                        )
                    ]
                ),
                BLACK,
            ),
        ]
        + moved(gland(20), frame((74, 0, 114), X, (0, 1, 0)), "Gland")
    )


# =================================================================================================
# Electrical panel. DIN rail devices: origin left edge, middle of the rail, front of the mounting
# plate; y up, z towards the door.
# =================================================================================================
def rail_gap(w):
    return box(-1, -17.8, -1, w + 1, 17.8, 7.7)


def din_rail(length):
    """TS 35 x 7.5 with slots, along +x."""
    p = [
        (-17.5, 7.5), (-17.5, 6.5), (-13.5, 6.5), (-13.5, 0), (13.5, 0), (13.5, 6.5), (17.5, 6.5),
        (17.5, 7.5), (12.5, 7.5), (12.5, 1), (-12.5, 1), (-12.5, 7.5),
    ]
    s = side(p, 0, length)
    n = int((length - 10) // 25)
    return [
        (
            "",
            "DIN rail 35 x 7.5",
            s.cut([rbox(8 + 25 * i, -2.6, -1, 23 + 25 * i, 2.6, 2, 2.5) for i in range(n)]),
            ZINC,
        ),
        (
            "Screws",
            "M5 rail screws",
            many(*[pan_screw((15.5 + 25 * i, 0, 1), Z, 5) for i in (0, n - 1)]),
            ZINC,
        ),
    ]


def duct(length, w=25, h=60):
    """Slotted cable duct with cover, along +x, middle at y = 0."""
    n = int((length - 6) // 12.5)
    cut = [
        box(3 + 12.5 * i, -w, 12, 8 + 12.5 * i, w, h - 8)
        for i in range(n + 1)
        if 8 + 12.5 * i < length - 2
    ]
    b = box(0, -w / 2, 0, length, w / 2, h - 1.5).cut(
        [box(-1, -w / 2 + 1.5, 1.5, length + 1, w / 2 - 1.5, h)] + cut
    )
    return [
        ("", f"Cable duct {w} x {h}", b, GREY),
        ("Cover", "Cable duct cover", box(0, -w / 2 - 0.5, h - 1.5, length, w / 2 + 0.5, h), GREY),
    ]


def mcb_2p(rating="C10", label="MCB"):
    """Miniature circuit breaker 2P, 36 x 85 x 78.5 (Schneider iC60N)."""
    p = [
        (-42.5, 3), (42.5, 3), (42.5, 47), (34, 50), (22.5, 50), (22.5, 68), (-22.5, 68),
        (-22.5, 50), (-34, 50), (-42.5, 47),
    ]
    b = side(p, 0, 36).cut(
        [rail_gap(36), box(17.8, -43, 44, 18.2, 43, 80)]
        + [cyl((x, s * 31, 40), Z, 7, 12) for x in (9, 27) for s in (-1, 1)]
        + [box(x - 4.5, s * 38, 24, x + 4.5, s * 43, 34) for x in (9, 27) for s in (-1, 1)]
    )
    lever = rbox(3, -1, 68, 33, 9, 78.5, 2, X)
    return [
        ("", f"MCB 2P {rating}", b, WHITE),
        ("Lever", "MCB lever", lever, BLACK),
        (
            "Screws",
            "MCB terminal screws",
            many([pan_screw((x, s * 31, 42), Z, 3.4) for x in (9, 27) for s in (-1, 1)]),
            ZINC,
        ),
        (
            "Stripe",
            "ON position marks",
            many([box(x - 5, 10.5, 68, x + 5, 13, 68.2) for x in (9, 27)]),
            RED,
        ),
        (
            "Text",
            "MCB text",
            many(text(rating, 5, at(18, -10, 68)), text(label, 4, at(18, 17.5, 68))),
            BLACK,
        ),
    ]


def ndr120():
    """Mean Well NDR-120-24, 24 V 5 A.

    40 x 125.2 x 113.5; mains below (FG, N, L), 24 V above (- - + +).
    """
    p = [
        (-62.6, 2), (62.6, 2), (62.6, 96), (51, 96), (50, 112), (46, 115.5), (-46, 115.5),
        (-50, 112), (-51, 96), (-62.6, 96),
    ]
    b = side(p, 0, 40).cut(
        [rail_gap(40)]
        + [
            hexa((5 + 6 * i + 3 * (j % 2), s * 62.6 - s * 0.8, 18 + 7 * j), (0, s, 0), 4.6, 2)
            for i in range(6)
            for j in range(10)
            for s in (-1, 1)
            if 5 + 6 * i + 3 * (j % 2) < 38
        ]
    )

    def tb(s, n):
        return box(20 - 4.2 * n, s * 51.5, 96, 20 + 4.2 * n, s * 62.6, 108)

    def scr(s, n):
        return [pan_screw((20 - 4.2 * n + 8.4 * i + 4.2, s * 57, 108), Z, 3.2) for i in range(n)]

    y = 115.5
    return [
        ("", "Power supply NDR-120-24", b, ZINC),
        ("Front", "Power supply front", box(1.5, -44, y, 38.5, 44, y + 0.3), DARK),
        ("Tb", "Power supply terminals", many(tb(1, 4), tb(-1, 3)), BLACK),
        ("Screws", "Terminal screws", many(scr(1, 4), scr(-1, 3)), CHROME),
        ("Led", "DC OK LED", cyl((9, 36, y + 0.3), Z, 3, 1), GREEN),
        ("Adj", "+V ADJ trimmer", cyl((20, 36, y + 0.3), Z, 5, 0.6), ORANGE),
        (
            "Text",
            "Power supply text",
            many(
                text("24V 5A", 7, at(20, 12, y + 0.3), fit=33),
                text("NDR-120-24", 4.6, at(20, 0, y + 0.3), fit=33),
                text("DC OK", 2.4, at(10, 30.5, y + 0.3), fit=12),
                text("+V ADJ", 2.4, at(26, 30.5, y + 0.3), fit=15),
                text("- - + +", 4, at(20, 41, y + 0.3)),
                text("PE N L", 4, at(20, -40, y + 0.3)),
            ),
            WHITE,
        ),
    ]


def lc1d09(label="KM1"):
    """Schneider LC1D09BL contactor, 24 VDC low consumption coil: 45 x 77 x 95."""
    p = [
        (-38.5, 2), (38.5, 2), (38.5, 50), (36, 52), (36, 70), (22, 70), (20, 88), (-20, 88),
        (-22, 70), (-36, 70), (-36, 52), (-38.5, 50),
    ]
    b = side(p, 0, 45).cut(
        [rail_gap(45)]
        + [box(x - 4, s * 30, 56, x + 4, s * 37, 65) for x in (7, 17.3, 27.6, 38) for s in (-1, 1)]
    )
    s1 = [pan_screw((x, s * 29, 70), Z, 3.5) for x in (7, 17.3, 27.6, 38) for s in (-1, 1)]
    s1 += [pan_screw((x, 38.5 - 3, 50.1), Z, 2.2) for x in (6, 39)]
    cover = side([(-19, 88), (19, 88), (18, 95), (-18, 95)], 1, 44)
    return [
        ("", "Contactor LC1D09BL", b, DARK),
        ("Cover", "Contactor front cover", cover, GREY),
        ("Push", "Contact indicator", box(18, -7, 95, 27, 3, 96), BLACK),
        ("Screws", "Contactor terminal screws", many(s1), ZINC),
        ("Name", "Contactor label", box(12, 7, 95, 33, 15, 95.3), WHITE),
        (
            "Text",
            "Contactor text",
            many(
                text(label, 5, at(22.5, 11, 95.3), fit=17),
                text("LC1D09BL", 3.6, at(22.5, -13, 95), fit=32),
            ),
            BLACK,
        ),
    ]


def xpsbac():
    """Schneider XPSBAC14AP emergency stop module.

    22.5 x 99 x 117, removable screw terminals above and below.
    """
    b = side([(-49.5, 2), (49.5, 2), (49.5, 112), (-49.5, 112)], 0, 22.5).cut(
        [rail_gap(22.5)] + [box(-1, s * 40, 62, 24, s * 50, 104) for s in (-1, 1)]
    )
    plug = [
        box(0.8, s * 40, 63 + 20.5 * k, 21.7, s * 54.5, 82.5 + 20.5 * k)
        for s in (-1, 1)
        for k in (0, 1)
    ]
    holes = [
        box(3.4 + 5.2 * i - 1.6, s * 50, 66 + 20.5 * k, 3.4 + 5.2 * i + 1.6, s * 55, 70 + 20.5 * k)
        for i in range(4)
        for s in (-1, 1)
        for k in (0, 1)
    ]
    scr = [
        pan_screw((3.4 + 5.2 * i, s * 54.5, 76 + 20.5 * k), (0, s, 0), 2)
        for i in range(4)
        for s in (-1, 1)
        for k in (0, 1)
    ]

    def led(i):
        return cyl((5.5, 24 - 7 * i, 117), Z, 2.6, 0.6)

    return [
        ("", "Safety relay XPSBAC14AP", b, DARK),
        ("Front", "Safety relay front", box(0.6, -38, 112, 21.9, 38, 117), GREY),
        (
            "Plugs",
            "Pluggable terminals of the safety relay",
            many(*[p.cut(holes) for p in plug]),
            BLACK,
        ),
        ("Screws", "Terminal screws", many(scr), ZINC),
        ("Led", "Safety relay LEDs", many(led(0), led(2), led(3), led(4)), GREEN),
        ("Err", "Error LED", led(1), RED),
        ("Stripe", "Yellow safety stripe", box(0.6, 30, 117, 21.9, 35, 117.3), YELLOW),
        (
            "Text",
            "Safety relay text",
            many(
                text("KS1", 4.2, at(14.5, 23, 117), fit=11),
                text("XPSBAC", 3.6, frame((14, -14, 117), Y, (-1, 0, 0))),
            ),
            BLACK,
        ),
    ]


def atv12():
    """Schneider ATV12H018M2 drive, 0.18 kW, 1 x 200-240 V: 72 x 142 x 102.2, holes 60 x 131.

    Screwed to the plate: origin lower left corner, z = 0 on the plate.
    """
    plate = box(0, 0, 0, 72, 142, 4).cut(
        [
            cyl((6, 5, -1), Z, 5, 6), cyl((66, 136, -1), Z, 5, 6), cyl((66, 5, -1), Z, 5, 6),
            cyl((6, 136, -1), Z, 5, 6),
        ]
    )
    sink = fuse(
        box(3, 10, 4, 69, 132, 9), *[box(5 + 6 * i, 10, 4, 7 + 6 * i, 132, 28) for i in range(11)]
    )
    b = rbox(0, 8, 28, 72, 135, 94, 2.5).cut(
        [box(-1, 30 + 7 * i, 34, 1.2, 33.5 + 7 * i, 84) for i in range(12)]
        + [box(70.8, 30 + 7 * i, 34, 73, 33.5 + 7 * i, 84) for i in range(12)]
        + [box(6 + 10.2 * i, 7, 40, 13 + 10.2 * i, 13, 52) for i in range(6)]
    )
    f = rbox(2, 26, 94, 70, 133, 100, 3)
    dial = cyl((36, 72, 100), Z, 24, 2.2)
    dial = dial.cut(
        [
            placed(box(35.3, 82, 101, 36.7, 85, 103), turn(Z, 30 * i, (36, 72, 0)))
            for i in range(12)
        ]
    )
    return [
        ("Sink", "Heat sink", many(plate, sink), ALU),
        ("", "Motor drive ATV12H018M2", b, (0.20, 0.21, 0.23)),
        ("Front", "Front cover", f, (0.30, 0.31, 0.33)),
        ("Display", "Display", box(14, 96, 100, 58, 116, 100.4), (0.10, 0.02, 0.02)),
        (
            "Digits",
            "Frequency on the display",
            text("25.0", 12, at(36, 106, 100.4), fit=36),
            (1.0, 0.18, 0.10),
        ),
        (
            "Dial",
            "Knob and buttons",
            many(dial, cyl((16, 58, 100), Z, 9, 1.6), cyl((56, 58, 100), Z, 9, 1.6)),
            GREY,
        ),
        ("Terminal", "Power terminals", box(4, 9, 94, 68, 24, 98), BLACK),
        (
            "Screws",
            "Terminal screws",
            many([pan_screw((10 + 10.4 * i, 17, 98), Z, 3.4) for i in range(6)]),
            ZINC,
        ),
        ("Brand", "Green stripe", box(4, 123, 100, 68, 131, 100.3), GREEN),
        (
            "Text",
            "Lettering",
            many(
                text("ATV12", 5, at(22, 127, 100.3), fit=28),
                text("0.18 kW", 3.6, at(54, 127, 100.3), fit=22),
                text("L1 L2 U V W", 3.6, at(36, 29.5, 100)),
            ),
            WHITE,
        ),
    ]


UT = [
    (-23.85, 3), (23.85, 3), (23.85, 27), (19, 36), (9, 38), (9, 47.5), (-9, 47.5), (-9, 38),
    (-19, 36), (-23.85, 27),
]


def terminals(kinds):
    """Row of Phoenix UT 2,5 terminals, 5.2 x 47.7 x 47.5 each.

    Kinds: g grey, b blue, r red, p protective earth, f fuse (UT 4-HESI, 6.2 wide).
    """
    look = {"g": GREY, "b": (0.10, 0.35, 0.75), "r": RED, "p": (0.12, 0.55, 0.20), "f": BLACK}
    group, screws, stripes, marks, x, ends = {}, [], [], [], 0, []
    for k in kinds:
        w = 6.2 if k == "f" else 5.2
        s = side(UT, x + 0.05, x + w - 0.1).cut(
            [box(x - 1, -17.8, -1, x + w + 1, 17.8, 7.7)]
            + [cyl((x + w / 2, q * 14, 30), Z, 3.8, 9) for q in (-1, 1)]
        )
        group.setdefault(k, []).append(s)
        screws += [
            cyl((x + w / 2, q * 14, 31), Z, 3.6, 3).cut(
                box(x, q * 14 - 0.4, 33, x + w, q * 14 + 0.4, 35)
            )
            for q in (-1, 1)
        ]
        if k == "p":
            stripes.append(box(x + 1.4, -9, 47.5, x + 3.8, 9, 47.7))
        elif k == "f":
            stripes.append(box(x + 0.8, -8, 47.5, x + w - 0.8, 8, 54))
        else:
            marks += [
                box(x + 0.6, q * 5 - 2.4, 47.5, x + w - 0.6, q * 5 + 2.4, 47.8) for q in (-1, 1)
            ]
        ends.append(x + w / 2)
        x += w
    names = {
        "g": "Terminal UT 2,5",
        "b": "Terminal UT 2,5 blue (0 V / N)",
        "r": "Terminal UT 2,5 red (+24 V)",
        "p": "Terminal UT 2,5-PE",
        "f": "Fuse terminal UT 4-HESI",
    }
    out = [(k, names[k], many(s), look[k]) for k, s in group.items()] + [
        ("Screws", "Terminal screws", many(screws), ZINC)
    ]
    if marks:
        out.append(("Marks", "Terminal markers", many(marks), WHITE))
    if stripes:
        out.append(("Stripes", "Yellow PE stripes and fuse levers", many(stripes), YELLOW))
    return out, x, ends


def end_clamp():
    """End clamp E/NS 35 N, 9.5 wide."""
    b = side([(-22, 3), (22, 3), (22, 14), (10, 34), (-10, 34), (-22, 14)], 0, 9.5).cut(
        rail_gap(9.5)
    )
    return [
        ("", "DIN rail end clamp", b, GREY),
        ("Screw", "End clamp screw", pan_screw((4.75, 0, 34), Z, 3.5), ZINC),
    ]


def slim_relay(label="K2"):
    """Slim solid state relay on a socket, 6.2 x 93 x 83 (Finder 38.81).

    24 VDC in, 24 VDC 2 A out.
    """
    b = side(
        [(-46.5, 3), (46.5, 3), (46.5, 40), (30, 62), (30, 70), (-30, 70), (-30, 62), (-46.5, 40)],
        0.05,
        6.1,
    ).cut(rail_gap(6.2))
    return [
        ("", "Slim SSR 24 VDC (camera lights, from STB)", b, GREY),
        ("Relay", "SSR 2 A", box(0.5, -22, 70, 5.7, 14, 83), ORANGE),
        ("Led", "Relay LED", box(1.8, 20, 70, 4.4, 23, 70.6), GREEN),
        (
            "Screws",
            "Relay screws",
            many(
                [
                    cyl((3.1, s * (39 - 6 * i), 46 + 8 * i), Z, 3.4, 3)
                    for s in (-1, 1)
                    for i in range(2)
                ]
            ),
            ZINC,
        ),
        (
            "Text",
            "Relay text",
            text(label, 3.4, frame((3.1, -4, 83), Y, (-1, 0, 0)), fit=20),
            BLACK,
        ),
    ]


def pe_bar(n=10):
    """Copper earth bar 12 x 5 with M5 screws on two stand-offs, along +x."""
    w = 10 * n + 20
    b = box(0, -6, 10, w, 6, 15)
    return [
        ("", "Copper PE bar", b, COPPER),
        (
            "Screws",
            "M5 screws of the PE bar",
            many([cap_screw((15 + 10 * i, 0, 15), Z, 4) for i in range(n)]),
            BRASS,
        ),
        (
            "Posts",
            "PE bar stand-offs",
            many(cyl((5, 0, 0), Z, 9, 10), cyl((w - 5, 0, 0), Z, 9, 10)),
            ZINC,
        ),
    ]


def gland(m, wall=1.5):
    """Nickel-plated cable gland.

    Origin: outer face of the wall, +z outwards; the lock nut is on the inside.
    """
    af, d = {12: (15, 12), 16: (20, 16), 20: (24, 20), 25: (30, 25)}[m]
    cap = cyl((0, 0, 7), Z, af + 1, 15)
    cap = cap.makeFillet(af * 0.22, [e for e in cap.Edges if e.BoundBox.ZMin > 21.9])
    b = fuse(hexa((0, 0, 0), Z, af, 7), cap, cyl((0, 0, -9 - wall), Z, d - 0.4, 9 + wall)).cut(
        cyl((0, 0, -20), Z, d * 0.55, 60)
    )
    return [
        (
            "",
            f"Cable gland M{m}",
            many(b, hexa((0, 0, -4.5 - wall), Z, af, 4.5).cut(cyl((0, 0, -20), Z, d - 0.3, 40))),
            ZINC,
        )
    ]


def steel_box(w, h, d, holes, hinge="right"):
    """Wall cabinet with mounting plate and door, same coordinates as hardware/panel/panel.py:

    origin = lower left corner of the mounting plate (25 mm inside the box), z = 0 its front face,
    z towards the door.
    holes: (x, z, gland size) in the bottom. Returns (fixed parts, door parts, z of the door
    plane).
    """
    t, bx, by = 1.5, -25.0, -25.0
    zb = -18.5
    zd = zb + d
    b = rbox(bx, by, zb, bx + w, by + h, zd, 3).cut(
        box(bx + t, by + t, zb + t, bx + w - t, by + h - t, zd + 1)
    )
    lip = box(bx, by, zd - t, bx + w, by + h, zd).cut(
        box(bx + 14, by + 14, zd - 5, bx + w - 14, by + h - 14, zd + 1)
    )
    lugs = [
        rbox(x - 12, y - 14, zb, x + 12, y + 14, zb + 2.5, 5).cut(
            cyl((x, y + s * 7, zb - 1), Z, 8.5, 5)
        )
        for x in (bx + 30, bx + w - 30)
        for y, s in ((by - 8, -1), (by + h + 8, 1))
    ]
    b = b.multiFuse([lip, *lugs]).cut([cyl((x, by - 1, z), Y, m + 0.5, 4) for x, z, m in holes])
    pw, ph = w - 50, h - 50
    st = [(x, y) for x in (12.5, pw - 12.5) for y in (12.5, ph - 12.5)]
    plate = rbox(0, 0, -2, pw, ph, 0, 4).cut([cyl((x, y, -3), Z, 9, 5) for x, y in st])
    fixed = [
        ("", f"Steel cabinet {w} x {h} x {d}", b, PANEL),
        ("Plate", "Galvanised mounting plate 2 mm", plate, (0.74, 0.76, 0.76)),
        (
            "Studs",
            "M8 studs and nuts",
            many(
                [cyl((x, y, zb + t), Z, 8, 25) for x, y in st]
                + [hexa((x, y, 0), Z, 13, 6.5).cut(cyl((x, y, -1), Z, 8, 10)) for x, y in st]
            ),
            ZINC,
        ),
        (
            "WallBolts",
            "M8 bolts to the frame",
            many(
                [
                    hex_bolt((x, y + s * 7, zb + 2.5), Z, 8)
                    for x in (bx + 30, bx + w - 30)
                    for y, s in ((by - 8, -1), (by + h + 8, 1))
                ]
            ),
            ZINC,
        ),
    ]
    z = zd + 1.5
    door = rbox(bx, by, z, bx + w, by + h, z + 18, 3).cut(
        box(bx + t, by + t, z - 1, bx + w - t, by + h - t, z + 18 - t)
    )
    s = 1 if hinge == "right" else -1
    xl = bx + 22 if s > 0 else bx + w - 22                                # lock side
    xh = bx + w if s > 0 else bx
    lock = [
        fuse(cyl((xl, by + h * q, z + 18), Z, 24, 2), cyl((xl, by + h * q, z + 20), Z, 20, 3)).cut(
            box(xl - 7, by + h * q - 1.2, z + 21, xl + 7, by + h * q + 1.2, z + 24)
        )
        for q in (0.2, 0.8)
    ]
    cams = [
        box(xl - 8, by + h * q - 22, z + 4, xl + 8, by + h * q + 4, z + 7).fuse(
            cyl((xl, by + h * q, z + 4), Z, 14, 13)
        )
        for q in (0.2, 0.8)
    ]
    seal = box(bx + 6, by + 6, z + 8, bx + w - 6, by + h - 6, z + 16).cut(
        box(bx + 16, by + 16, z - 1, bx + w - 16, by + h - 16, z + 17)
    )
    hinges = [
        cyl((xh + s * 5, by + h * q - 25, zd + 1), Y, 9, 50).fuse(
            box(xh, by + h * q - 25, zd - 14, xh + s * 3, by + h * q + 25, zd)
        )
        for q in (0.15, 0.85)
    ]
    fixed.append(("Hinges", "Door hinges", many(hinges), ZINC))
    doors = [
        ("Door", "Cabinet door", door, PANEL),
        ("Lock", "Door lock", many(lock, cams), DARK),
        ("Seal", "Door gasket", seal, RUBBER),
    ]
    return fixed, doors, z


def floor_box(word, holes, m):
    """Junction box 130 x 90 x 75 on the floor, where the machine ends and the building begins.

    Origin: middle of the front edge on the floor, +y to the back.
    """
    b = rbox(-65, 0, 0, 65, 90, 66, 5).cut([cyl((x, -1, 30), Y, m, 10) for x in holes])
    out = [
        ("", f"Junction box {word}", b, GREY),
        ("Lid", "Junction box cover", rbox(-65, 0, 66, 65, 90, 75, 5), WHITE),
        ("Text", "Junction box text", text(word, 14, frame((0, 45, 75), X, Y), fit=105), BLACK),
        (
            "Screws",
            "Junction box screws",
            many([pan_screw((x, y, 75), Z, 4) for x in (-56, 56) for y in (9, 81)]),
            ZINC,
        ),
    ]
    for i, x in enumerate(holes, 1):
        out += moved(gland(m), frame((x, 0, 30), X, Z), f"Gland{i}")
    return out


def air_point():
    """Compressed air outlet on the floor with a quick coupler.

    Origin: end of the hose, 14 above the floor; +y to the back.
    """
    return [
        ("", "Air outlet block", rbox(-30, 45, -14, 30, 105, 30, 4), ALU),
        (
            "Coupler",
            "Quick coupler",
            fuse(
                cyl((0, 0, 0), Y, 13, 12), cyl((0, 12, 0), Y, 22, 24), hexa((0, 36, 0), Y, 19, 9)
            ),
            BRASS,
        ),
        ("Text", "Air outlet text", text("6 BAR", 12, frame((0, 75, 30), X, Y), fit=48), BLACK),
        (
            "Screws",
            "Air outlet screws",
            many([pan_screw((x, y, 30), Z, 5) for x in (-22, 22) for y in (53, 97)]),
            ZINC,
        ),
    ]


def warning_sign(size=70):
    """Yellow triangle with a flash (ISO 7010 W012). Origin: middle, in the xy plane, facing +z."""
    h = size * math.sqrt(3) / 2

    def tri(k):
        return [(-size / 2 * k, -h / 3 * k), (size / 2 * k, -h / 3 * k), (0, 2 * h / 3 * k)]

    bolt = [(3, 26), (-9, 0), (-1, 1), (-6, -16), (9, 6), (1, 5), (8, 26)]
    f = size / 80
    return [
        ("Edge", "Electrical hazard sign", prism(tri(1), 0.4), BLACK),
        ("Sign", "Electrical hazard sign", placed(prism(tri(0.84), 0.3), at(0, 0, 0.4)), YELLOW),
        (
            "Flash",
            "Electrical hazard sign",
            placed(prism([(a * f, (b - 6) * f) for a, b in bolt], 0.3), at(0, 0, 0.7)),
            BLACK,
        ),
    ]


# ---- operator -----------------------------------------------------------------------------------
def button_box(h, lid):
    """Harmony XALD housing, 68 wide, 53 deep.

    Origin: middle of the back, z towards the operator.
    """
    b = rbox(-34, -h / 2, 0, 34, h / 2, 40, 4)
    c = rbox(-34, -h / 2, 40.6, 34, h / 2, 53, 4)
    s = [
        pan_screw((x, y, 53), Z, 4)
        for x, y in ((-27, h / 2 - 7), (27, h / 2 - 7), (-27, 7 - h / 2), (27, 7 - h / 2))
    ]
    return [
        ("", "Button box XALD", b, DARK if lid == YELLOW else (0.55, 0.57, 0.59)),
        ("Lid", "Button box cover", c, lid),
        ("Seal", "Box seal", box(-32, -h / 2 + 2, 40, 32, h / 2 - 2, 40.6), RUBBER),
        ("Screws", "Button box screws", many(s), ZINC),
    ]


def start_stop():
    """Schneider XALD213: flush green START (1 NO) above flush red STOP (1 NC), 68 x 106."""
    out = button_box(106, (0.86, 0.86, 0.84))
    for key, label, y, col, word in (
        ("=ButtonStart", "START button, NO (DI5)", 18, GREEN, "START"),
        ("=ButtonStop", "STOP button, NC (DI6)", -18, RED, "STOP"),
    ):
        out += [
            (word.title() + "Ring", "Button ring 22 mm", ring((0, y, 53), Z, 29, 22.5, 6), BLACK),
            (key, label, cyl((0, y, 53), Z, 22, 6), col),
            (
                word.title() + "Text",
                "Button text",
                text(word, 5, at(0, y - 23 if word == "STOP" else y + 20, 53)),
                BLACK,
            ),
        ]
    return out


def e_stop():
    """Schneider XALK178E: red mushroom head 40 mm, turn to release, 2 NC, 68 x 68 x 92.5."""
    head = fuse(cyl((0, 0, 73), Z, 30, 5), cyl((0, 0, 78), Z, 40, 9))
    head = head.fuse(cone((0, 0, 87), Z, 40, 30, 5.5)).removeSplitter()
    arrow = [placed(box(9, -1, 92.5, 13, 1, 92.8), turn(Z, a)) for a in (90, 210, 330)]
    return button_box(68, YELLOW) + [
        (
            "Neck",
            "E-stop neck",
            fuse(cyl((0, 0, 53), Z, 30, 6), cyl((0, 0, 59), Z, 22, 14)),
            BLACK,
        ),
        ("=Estop", "E-STOP button 2 NC (safety relay, then DI7)", head, RED),
        ("Arrow", "Release arrows", many(arrow), WHITE),
        ("Text", "Button text", text("E-STOP", 5, at(0, -27, 53)), BLACK),
    ]


def tower_light():
    """Tower light Schneider XVGB3SM, 60 mm: red, orange and green 24 V LED with buzzer.

    Folding base 90 mm, 475.7 high. Origin: base.
    """
    base = fuse(
        cyl((0, 0, 0), Z, 90, 5), cone((0, 0, 5), Z, 86, 40, 14), box(-17, -9, 15, 17, 9, 48),
        cyl((-17, 0, 45), X, 26, 34), cyl((0, 0, 48), Z, 27, 30.6),
    )
    z = 282.6
    foot = fuse(
        cyl((0, 0, z), Z, 30, 18),
        cone((0, 0, z + 18), Z, 40, 58, 10),
        cyl((0, 0, z + 28), Z, 60, 26.4),
    )
    z += 54.4
    slots = [
        placed(box(29.4, -4, z - 20 + 4 * i, 31, 4, z - 18.4 + 4 * i), turn(Z, a))
        for i in range(4)
        for a in (0, 120, 240)
    ]
    cap = cyl((0, 0, z + 120), Z, 60, 18.7)
    cap = cap.makeFillet(9, [e for e in cap.Edges if e.BoundBox.ZMin > z + 138])

    def lamp(i):
        return cyl((0, 0, z + 40 * i), Z, 58, 39.4)

    return [
        ("Base", "Folding bracket of the tower light", base, DARK),
        ("Lever", "Bracket lever", cyl((-24, 0, 45), X, 12, 48), BLACK),
        ("Tube", "Tube D20", cyl((0, 0, 78.6), Z, 20, 204), CHROME),
        ("=Buzzer", "Lamp base with buzzer (DO6)", foot.cut(slots), BLACK),
        ("=LampGreen", "Green lamp (DO3)", lamp(0), GREEN, 15),
        ("=LampYellow", "Yellow lamp (DO4)", lamp(1), YELLOW, 15),
        ("=LampRed", "Red lamp (DO5)", lamp(2), RED, 15),
        (
            "Rings",
            "Rings between the lamps",
            many([cyl((0, 0, z + 40 * i + 39.4), Z, 60, 0.6) for i in range(3)]),
            BLACK,
        ),
        ("Cap", "Top cap", cap, BLACK),
    ]


# =================================================================================================
# Product (example)
# =================================================================================================
ITEM = (80, 60, 25)                                                    # length, width, height
SCREWS = [(sx * 32, sy * 22) for sx in (-1, 1) for sy in (-1, 1)]      # middle of the screws
ABS_LIGHT, ABS_BASE, LABEL_BLUE, LABEL_WRONG = (
    (0.86, 0.86, 0.83), (0.70, 0.71, 0.70), (0.04, 0.20, 0.72), (0.85, 0.28, 0.04)
)
HEAD = 1.6  # top of the screw heads above the cover


def item_housing():
    """Sensor module in an ABS housing 80 x 60 x 25.

    Base and screwed cover, socket in one end, ribs in the long sides. Origin: middle of the
    bottom.
    """
    l, w, h = ITEM
    seam = 15.0
    base = rbox(-l / 2, -w / 2, 0, l / 2, w / 2, seam, 4)
    base = base.cut(
        [box(-l / 2 - 1, -7.5, 5, -l / 2 + 5, 7.5, 11)]
        + [
            box(x, s * (w / 2 - 0.8), 3, x + 2, s * (w / 2 + 1), 12)
            for x in range(-24, 25, 6)
            for s in (-1, 1)
        ]
    )
    neck = rbox(-l / 2 + 0.6, -w / 2 + 0.6, seam, l / 2 - 0.6, w / 2 - 0.6, seam + 0.5, 3.4)
    cover = rbox(-l / 2, -w / 2, seam + 0.5, l / 2, w / 2, h, 4)
    cover = cover.makeFillet(1.2, [e for e in cover.Edges if e.BoundBox.ZMin > h - 0.01])
    wells = [
        q
        for x, y in SCREWS
        for q in (cyl((x, y, h - 1.2), Z, 9.6, 2), cyl((x, y, h - 9), Z, 3.4, 9))
    ]
    # seats of the screws and of the label
    cover = cover.cut(wells + [rbox(-20, -12, h - 0.4, 20, 12, h + 1, 1.5)])
    contacts = many(
        box(-l / 2 + 4.6, -5.5, 7.4, -l / 2 + 5, 5.5, 8.6),
        *[box(-l / 2 + 2.5, y - 0.4, 7.2, -l / 2 + 5, y + 0.4, 8.8) for y in (-4, -2, 0, 2, 4)],
    )
    # a dark plug closes every screw hole at the bottom, so that an empty hole looks deep
    return [
        ("", "ABS base", fuse(base, neck), ABS_BASE),
        ("Cover", "ABS cover", cover, ABS_LIGHT),
        ("Contacts", "Connector socket", contacts, BRASS),
        (
            "Holes",
            "Threaded holes",
            many([cyl((x, y, h - 8.9), Z, 3.3, 7.2) for x, y in SCREWS]),
            RUBBER,
        ),
    ]


def item_screw(angle=0.0):
    """Pan head screw M4 with cross recess (ISO 7045, black oxide).

    Head 8 x 2.8 with a round edge. Origin: middle of the item's cover, height of the bottom of the
    item.
    """
    z = ITEM[2] - 1.2
    top = ITEM[2] + HEAD
    head = cyl((0, 0, z), Z, 8, top - z)
    head = head.makeFillet(1.3, [e for e in head.Edges if e.BoundBox.ZMin > top - 0.01])
    cut = [
        prism(
            [(-2.3, -0.45), (2.3, -0.45), (2.3, 0.45), (-2.3, 0.45)],
            2,
            turn(Z, a).multiply(at(0, 0, top - 1.3)),
        )
        for a in (angle, angle + 90)
    ]
    return [
        (
            "",
            "Screw M4 x 12 ISO 7045",
            head.cut(cut + [cone((0, 0, top - 1.3), Z, 1.2, 2.6, 1.31)]),
            BLACK,
        ),
        (
            "Recess",
            "Bottom of the screw recess",
            many(
                [
                    prism(
                        [(-2.2, -0.4), (2.2, -0.4), (2.2, 0.4), (-2.2, 0.4)],
                        0.3,
                        turn(Z, a).multiply(at(0, 0, top - 1.6)),
                    )
                    for a in (angle, angle + 90)
                ]
            ),
            RUBBER,
        ),
    ]


def item_label(wrong=False):
    """Printed label 36 x 20; the wrong one belongs to another product.

    Origin: middle of the item, height of its bottom.
    """
    z = ITEM[2] + 0.1
    colour = LABEL_WRONG if wrong else LABEL_BLUE
    lines = (
        ("SM-24V" if not wrong else "RM-12V", 4.4, 5.2, 24),
        ("SENSOR MODULE" if not wrong else "RELAY MODULE", 1.9, 0.6, 28),
        ("SN 2026-0417", 1.7, -7.8, 15),
    )
    ink = [text(t, size, at(0, y, z + 0.02), 0.06, fit=fit) for t, size, y, fit in lines]
    bars, x = [], -14.0
    for i, q in enumerate("3112231121321123113212"):
        if i % 2 == 0:
            bars.append(box(x, -5.6, z + 0.02, x + 0.62 * int(q), -2.0, z + 0.08))
        x += 0.62 * int(q)
    return [
        ("", "Label", rbox(-18, -10, ITEM[2] - 0.4, 18, 10, z + 0.02, 1), colour),
        ("Text", "Label text", many(*ink, *bars), WHITE),
    ]


# ---- containers ---------------------------------------------------------------------------------
def euro_bin(length, w, h):
    """Stacking bin with rim, ribs and handles. Origin: middle of the bottom."""
    b = rbox(-length / 2 + 6, -w / 2 + 6, 0, length / 2 - 6, w / 2 - 6, h, 14)
    b = b.fuse(rbox(-length / 2, -w / 2, h - 22, length / 2, w / 2, h, 18))
    ribs = [
        box(x - 1.5, s * (w / 2 - 6), 8, x + 1.5, s * (w / 2 - 1), h - 22)
        for x in (-length * 0.36, -length * 0.27, length * 0.27, length * 0.36)
        for s in (-1, 1)
    ]
    ribs += [
        box(s * (length / 2 - 6), y - 1.5, 8, s * (length / 2 - 1), y + 1.5, h - 22)
        for y in (-w * 0.34, w * 0.34)
        for s in (-1, 1)
    ]
    b = b.multiFuse(ribs)
    i = rbox(-length / 2 + 9, -w / 2 + 9, 3, length / 2 - 9, w / 2 - 9, h + 1, 12)
    under = rbox(-length / 2 + 3, -w / 2 + 3, h - 23, length / 2 - 3, w / 2 - 3, h - 3, 16).cut(
        rbox(-length / 2 + 6, -w / 2 + 6, h - 24, length / 2 - 6, w / 2 - 6, h, 14)
    )
    return b.cut([i, under] + [rbox(-length, -45, h - 62, length, 45, h - 34, 10, X)])
