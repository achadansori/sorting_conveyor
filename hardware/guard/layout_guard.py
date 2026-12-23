#!/usr/bin/env python3
"""Placement, copper areas, vias and texts of the protection board.

Lengths in mm from the lower left corner of the board.
Run: python3 layout_guard.py   -> checks, build/layout.png and build/layout.json,
                                  which is in mil for easyeda_guard.js
Needs shapely and matplotlib.
"""
import json
import math
import pathlib

import matplotlib
import matplotlib.pyplot as plt
from matplotlib.patches import PathPatch
from matplotlib.path import Path
from shapely import affinity
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

import design_guard as D

matplotlib.use("Agg")
HERE = pathlib.Path(__file__).resolve().parent
SIZE, HOLES, HOLE_PAD, HOLE_D = 100.0, [(4, 4), (96, 4), (4, 96), (96, 96)], 6.4, 3.4
GAP, PE_GAP = 0.5, 1.0  # copper area to other nets, protective earth to everything else
# library footprints: pads (number, x, y, width, height), body box (x0, y0, x1, y1), drill;
# measured in the editor at rotation 0
P1 = 2.5
FP = {
    "C441205": (
        [(1, -5.08, 0, P1, P1), (2, 0, 0, P1, P1), (3, 5.08, 0, P1, P1)],
        (-7.81, -11.09, 7.77, 1.45),
    ),
    "C441204": ([(1, -2.54, 0, P1, P1), (2, 2.54, 0, P1, P1)], (-5.27, -11.22, 5.23, 1.33)),
    "C41371862": (
        [(1, -11.15, 0, 2.3, 2.3), (2, 11.15, 0, 2.3, 2.3)], (-14.38, -5.21, 14.4, 5.21)
    ),
    "C317811": ([(1, -3.75, 1.05, 2, 2), (2, 3.75, -1.05, 2, 2)], (-8.38, -2.05, 8.38, 2.05)),
    "C78313": ([(1, -5, 0, 1.52, 1.52), (2, 5, 0, 1.52, 1.52)], (-5.76, -4.13, 5.76, 4.13)),
    "C1984289": ([(1, -7, 0, 2.3, 2.3), (2, 7, 0, 2.3, 2.3)], (-8.25, -4.73, 8.25, 4.73)),
    "C49304914": ([(1, -2.5, 0, 1.8, 1.8), (2, 2.5, 0, 1.8, 1.8)], (-6.63, -6.63, 6.63, 6.63)),
    "C2995518": (
        [(1, 0, 2.54, 2.5, 2), (2, 0, 0, 2.5, 2), (3, 0, -2.54, 2.5, 2)],
        (-2.78, -5.23, 3.05, 5.23),
    ),
    "C119483": ([(1, -7.75, 0, 1.52, 1.52), (2, 7.75, 0, 1.52, 1.52)], (-8.51, -2.13, 8.51, 2.13)),
    "C138351": ([(1, -6.8, 0, 2.4, 2.4), (2, 6.8, 0, 2.4, 2.4)], (-8.08, -2.98, 8.08, 2.98)),
    "C273350": (
        [(1, -4.7, 0, 2, 3.5), (2, 0, 0, 2, 3.5), (3, 4.7, 0, 2, 3.5)], (-6.48, -3.56, 6.48, 3.56)
    ),
    "C3477068": ([(1, -32, 0, 1.8, 1.8), (2, 32, 0, 1.8, 1.8)], (-32.9, -6.38, 32.9, 6.38)),
    "C397154": ([(1, -3.75, 0, 2.2, 2.2), (2, 3.75, 0, 2.2, 2.2)], (-8.13, -8.13, 8.13, 8.13)),
    "C4410": ([(1, -1.48, 0, 1.2, 1.7), (2, 1.48, 0, 1.2, 1.7)], (-2.39, -1.16, 2.39, 1.16)),
}
ROUND = {"C49304914", "C397154"}
JY, FY, SY = 9.1, 17.9, 26.2                 # terminal pins, fuses, strip between fuses and cells
CX, CY = [13.3, 30.3, 47.3], [37.7, 54.6, 71.5, 88.4]
place = {
    # x, y, rotation (counter clockwise), layer
    "J2": (17.8, JY, 0, 1),
    "J4": (36, JY, 0, 1),
    "J3": (52, JY, 0, 1),
    "J1": (77.7, JY, 0, 1),
    "F2": (19.3, FY, 180, 1),
    "F3": (49.4, FY, 180, 1),
    "F1": (79.4, FY, 180, 1),
    "D2": (14, SY, 90, 1),
    "R2": (28, SY, 0, 1),
    "RV1": (68, 26, 0, 1),
    "RV2": (68, 31.5, 0, 1),
    "RV3": (68, 37, 0, 1),
    "GDT1": (72.5, 44.1, 0, 1),
    "D1": (66.8, 53.4, 0, 1),
    "C1": (66, 65, 0, 1),
    "D3": (67, 75.8, 180, 1),
    "SW1": (72, 88.4, 90, 1),
    "R1": (85.5, 56.4, 270, 1),
}
snake = [
    (2, 0), (1, 0), (0, 0), (0, 1), (1, 1), (2, 1), (2, 2), (1, 2), (0, 2), (0, 3), (1, 3), (2, 3)
]
for k, (i, j) in enumerate(snake):  # the bank runs right-left-right-left from the bottom row up
    rot = 180 if j % 2 == 0 else 0
    place[f"C{k + 2}"] = (CX[i], CY[j], rot, 1)
    # on the solder side between the two pins of its cell
    place[f"R{k + 4}"] = (CX[i], CY[j], 180 - rot, 2)


def tf(ref, x, y):
    X, Y, r, layer = place[ref]
    if layer == 2:
        x = -x
    a = math.radians(r)
    return X + x * math.cos(a) - y * math.sin(a), Y + x * math.sin(a) + y * math.cos(a)


pads, bodies = [], {}                        # pad: ref, number, net, layers, shape, centre
for ref, p in D.parts.items():
    fp, bb = FP[p["code"]]
    X, Y, r, layer = place[ref]
    bodies[ref] = (
        Point(X, Y).buffer(bb[2]) if p["code"] in ROUND else Polygon(
            [tf(ref, *c) for c in ((bb[0], bb[1]), (bb[2], bb[1]), (bb[2], bb[3]), (bb[0], bb[3]))]
        ),
        layer,
    )
    for n, x, y, w, h in fp:
        c = tf(ref, x, y)
        s = (
            affinity.rotate(box(-w / 2, -h / 2, w / 2, h / 2), r)
            if w != h or layer == 2
            else Point(0, 0).buffer(w / 2)
        )
        pads.append(
            (
                ref,
                n,
                p["pins"][str(n)],
                {2} if layer == 2 else {1, 2},
                affinity.translate(s, *c),
                c,
            )
        )
for i, (x, y) in enumerate(HOLES):
    pads.append((f"M{i + 1}", 1, "PE", {1, 2}, Point(x, y).buffer(HOLE_PAD / 2), (x, y)))


def pad(ref, n):
    return next(p[5] for p in pads if p[0] == ref and p[1] == n)


# copper areas: net, layer, corner list. Everything that is left becomes 0V on both layers
def rect(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


zones = [
    (
        "RAW24",
        1,
        [(71.2, 7.6), (74.2, 7.6), (74.2, 11.6), (93.6, 11.6), (93.6, 21.4), (71.2, 21.4)],
    ),
    (
        "VP",
        1,
        [
            (56, 14), (70.4, 14), (70.4, 23.2), (66.4, 23.9), (66.4, 34), (62.6, 36), (62.6, 60.5),
            (65.8, 61.5), (65.8, 68.5), (62.6, 69.5), (62.6, 78.4), (56.2, 78.4), (56.2, 34),
            (15.6, 34), (15.6, 23.4), (56, 23.4),
        ],
    ),
    (
        "VOUT",
        1,
        [
            (10.6, 7.6), (15.4, 7.6), (15.4, 22.6), (15, 23.2), (15, 28), (13, 28), (13, 24.6),
            (10.6, 22.4),
        ],
    ),
    (
        "HOLD",
        1,
        [(4.9, 14.4), (10, 14.4), (10, 22.8), (12.4, 25), (12.4, 28), (9.8, 28), (4.9, 24)],
    ),
    (
        "FIELD",
        1,
        [(36.4, 11.6), (47.6, 11.6), (47.6, 7.6), (51.2, 7.6), (51.2, 21.4), (36.4, 21.4)],
    ),
    (
        "SURGE_M",
        1,
        [
            (69.6, 28), (78, 28), (78, 38.6), (74, 41.6), (74, 46.8), (65.4, 46.8), (65.4, 41.4),
            (69.6, 38),
        ],
    ),
    ("CHG", 1, [(70.4, 73.4), (76, 73.4), (76, 85.4), (70, 85.4), (70, 80), (70.4, 79.6)]),
    ("SWC", 1, [(69.8, 86.6), (87.4, 86.6), (87.4, 90.3), (69.8, 90.3)]),
    (
        "VCAP",
        2,
        [
            (28.4, 15.4), (32.6, 15.4), (32.6, 19.7), (82, 19.7), (87.4, 22), (87.4, 26),
            (83.6, 26), (82, 23.3), (53.3, 23.3), (53.3, 39.8), (47.9, 39.8), (47.9, 23.3),
            (28.4, 23.3),
        ],
    ),
]
tracks = []                                  # net, layer, points, width, locked
for k in range(11):                          # series links of the bank
    a, b = pad(f"C{k + 2}", 2), pad(f"C{k + 3}", 1)
    tracks.append((f"S{k + 1}", 1, [a, b], 4.0, False))
for k in range(12):                          # balancing resistors to the pins of their cell
    for n in (1, 2):
        net = D.parts[f"R{k + 4}"]["pins"][str(n)]
        tracks.append((net, 2, [pad(f"R{k + 4}", n), pad(f"C{k + 2}", n)], 1.0, False))
tracks.append(("PF", 1, [pad("R2", 2), (34.4, 24.8), (34.4, 10), pad("J4", 1)], 1.0, False))
ring = [
    (6, 2), (94, 2), (96, 4), (98, 6), (98, 94), (96, 96), (94, 98), (6, 98), (4, 96), (2, 94),
    (2, 6), (4, 4), (6, 2),
]
for layer in (1, 2):
    tracks.append(("PE", layer, ring, 3.0, True))
    for r in ("J1", "J2"):
        tracks.append(("PE", layer, [pad(r, 3), (pad(r, 3)[0], 2)], 3.0, True))
    tracks.append(("PE", layer, [pad("GDT1", 2), (97.5, pad("GDT1", 2)[1])], 3.6, True))


def line(t):
    return LineString(t[2]).buffer(t[3] / 2)


outline = Polygon(rect(3, 3, 97, 97)).buffer(3)
pe = unary_union([line(t) for t in tracks if t[0] == "PE"] + [p[4] for p in pads if p[2] == "PE"])
gnd = Polygon(rect(0, 0, 100, 100)).buffer(-0.5).difference(
    pe.buffer(PE_GAP, join_style=2)
).buffer(-0.6).buffer(0.6)
gnd = sorted(gnd.geoms, key=lambda g: -g.area) if gnd.geom_type == "MultiPolygon" else [gnd]
gnd_main = gnd[0].simplify(0.02)


def copper(net, layer, filled=True):
    """What the pour of `net` becomes on a layer after the editor cuts it back from other nets."""
    other = [p[4].buffer(GAP) for p in pads if layer in p[3] and p[2] != net] + [
        line(t).buffer(GAP) for t in tracks if t[1] == layer and t[0] != net
    ]
    areas = (
        [Polygon(z[2]) for z in zones if z[0] == net and z[1] == layer]
        if net != "0V"
        else [gnd_main]
    )
    if net == "0V":
        other += [Polygon(z[2]).buffer(GAP) for z in zones if z[1] == layer]
    c = unary_union(areas).difference(unary_union(other)).buffer(-0.125).buffer(0.125)
    own = [p[4] for p in pads if layer in p[3] and p[2] == net] + [
        line(t) for t in tracks if t[1] == layer and t[0] == net
    ]
    return unary_union([c] + own)


nets = sorted({p[2] for p in pads})
errors = []
# bodies
refs = list(bodies)
for i, a in enumerate(refs):
    for b in refs[i + 1:]:
        if bodies[a][1] == bodies[b][1] and bodies[a][0].distance(bodies[b][0]) < 0.15:
            errors.append(f"bodies {a} {b} {bodies[a][0].distance(bodies[b][0]):.2f}")
for r, (b, layer) in bodies.items():
    for h in HOLES:
        if b.distance(Point(h)) < 3.6:
            errors.append(f"{r} under the screw head at {h}: {b.distance(Point(h)):.2f}")
# copper drawn as given: spacing between nets
cu = {}
for layer in (1, 2):
    for net in nets:
        shapes = (
            [p[4] for p in pads if layer in p[3] and p[2] == net]
            + [line(t) for t in tracks if t[1] == layer and t[0] == net]
            + [Polygon(z[2]) for z in zones if z[0] == net and z[1] == layer]
        )
        if shapes:
            cu[net, layer] = unary_union(shapes)
fixed = {
    k: unary_union(
        [p[4] for p in pads if k[1] in p[3] and p[2] == k[0]]
        + [line(t) for t in tracks if t[1] == k[1] and t[0] == k[0]]
    )
    for k in cu
}
keys = list(cu)
for i, a in enumerate(keys):
    for b in keys[i + 1:]:
        if a[1] == b[1]:
            need = PE_GAP if "PE" in (a[0], b[0]) else 0.39
            if fixed[a].distance(fixed[b]) < need - 1e-6 and not {a[0], b[0]} <= {
                "HOLD", "VOUT", "VP"
            }:
                errors.append(f"tracks/pads {a} {b} {fixed[a].distance(fixed[b]):.2f}")
zp = [(z[0], z[1], Polygon(z[2])) for z in zones]
for i, a in enumerate(zp):
    if not a[2].is_valid:
        errors.append(f"zone {a[0]} invalid")
    if a[2].distance(fixed["PE", a[1]]) < PE_GAP - 1e-6:
        errors.append(f"zone {a[0]} to PE {a[2].distance(fixed['PE', a[1]]):.2f}")
    for b in zp[i + 1:]:
        if a[1] == b[1] and a[2].distance(b[2]) < GAP - 1e-6:
            errors.append(f"zones {a[0]} {b[0]} {a[2].distance(b[2]):.2f}")
J = JY + 2.55
texts = [
    (1, x, J, t, 1.15, 0)
    for x, t in (
        (12.72, "PLC+"), (17.8, "0V"), (22.88, "PE"), (28.5, "F2 T5A"), (33.6, "PF"),
        (38.54, "0V"), (43.9, "F3 T4A"), (49.46, "FLD+"), (54.54, "0V"), (72.0, "IN+"),
        (77.7, "0V"), (82.78, "PE"), (89.6, "F1 T6.3A"),
    )
]
texts += [
    (1, 62.4, 93.6, "PROTECTION", 1.3, 0),
    (1, 62.4, 90.8, "24V REV A", 1.4, 0),
    (1, 62.4, 87.6, "OpenPLC", 1.4, 0),
    (1, 72, 96.1, "CHARGE", 1.3, 0),
    (1, 72, 80.6, "DRAIN", 1.3, 0),
    (1, 94.2, 55, "DRAIN THE SUPERCAPS BEFORE TOUCHING", 1.4, 90),
    (1, 94.2, 86.5, "R1 HOT", 1.4, 90),
]
texts += [
    (2, 66, 62, "24V PROTECTION REV A", 1.6, 0),
    (2, 66, 59, "R4-R15: 1K 1206, SOLDER SIDE", 1.2, 0),
    (2, 66, 56.4, "DRAIN SUPERCAPS FIRST (SW1)", 1.2, 0),
]

# component names: next to the part where there is room, else inside its outline
names = {r: (x, y, 1.0, 0) for r, (x, y, _, layer) in place.items() if layer == 1}
names.update({f"C{k + 2}": (CX[i], CY[j] + 4.2, 1.2, 0) for k, (i, j) in enumerate(snake)})
names.update({f"R{k + 4}": (CX[i], CY[j] - 1.9, 1.0, 0) for k, (i, j) in enumerate(snake)})
names.update(
    {
        "J1": (77.7, 4.9, 1.2, 0),
        "J2": (17.8, 4.9, 1.2, 0),
        "J3": (52, 4.9, 1.2, 0),
        "J4": (36, 4.9, 1.2, 0),
        "D2": (10.2, 28.45, 1.0, 0),
        "C1": (66, 68.6, 1.2, 0),
        "R1": (85.5, 56.4, 1.6, 90),
        "SW1": (66.4, 83.6, 1.2, 0),
        "F1": (79.4, 20.4, 1.2, 0),
        "F2": (19.3, 20.4, 1.2, 0),
        "F3": (49.4, 20.4, 1.2, 0),
    }
)


def printed(x, y, t, h, r):
    w = len(t) * h * 0.95
    return (
        box(x - h / 2, y - w / 2, x + h / 2, y + w / 2)
        if r
        else box(x - w / 2, y - h / 2, x + w / 2, y + h / 2)
    )


ink = unary_union(
    [printed(x, y, t, h, r) for _, x, y, t, h, r in texts]
    + [printed(x, y, n, h, r) for n, (x, y, h, r) in names.items()]
)
# stitching vias of 0V and PE
VIA, DRILL = 0.61, 0.305
g1, g2 = copper("0V", 1), copper("0V", 2)
free = g1.intersection(g2).buffer(-(VIA / 2 + 0.25)).difference(
    unary_union([p[4].buffer(1.0) for p in pads] + [ink.buffer(VIA / 2 + 0.1)])
)
vias = []


def drop(net, area, step, off=0.0):
    n = int(SIZE / step) + 1
    for i in range(n):
        for j in range(n):
            q = Point(off + i * step + (step / 2 if j % 2 else 0), off + j * step)
            if area.contains(q) and all(
                math.hypot(q.x - v[1], q.y - v[2]) > step * 0.8 for v in vias
            ):
                vias.append((net, round(q.x, 3), round(q.y, 3)))


drop("0V", free, 5, 1.3)
for isl_layer, g in ((1, g1), (2, g2)):      # every island needs its own vias
    for part in getattr(g, "geoms", [g]):
        if (
            part.area > 1.5
            and not any(part.contains(Point(v[1:])) for v in vias)
            and not any(p[2] == "0V" and p[3] == {1, 2} and p[4].intersects(part) for p in pads)
        ):
            a = part.intersection(free)
            if a.area > 0.05:
                q = a.representative_point()
                vias.append(("0V", round(q.x, 3), round(q.y, 3)))
            else:
                x, y = part.centroid.x, part.centroid.y
                errors.append(
                    f"0V island {part.area:.1f} mm2 on layer {isl_layer} at {x:.0f},{y:.0f}"
                    " without connection"
                )
pv = (
    [(x, 2) for x in range(12, 92, 8)]
    + [(x, 98) for x in range(12, 92, 8)]
    + [(2, y) for y in range(12, 92, 8)]
    + [(98, y) for y in range(12, 92, 8)]
)
pv += [(x, y) for x in (80, 84, 88, 92, 95.5) for y in (43, 45.2)]
vias += [("PE", x, y) for x, y in pv]
# connectivity of every net over both layers
bad_net = []
for net in nets:
    layers = {k: list(getattr(copper(net, k), "geoms", [copper(net, k)])) for k in (1, 2)}
    nodes = [(k, i) for k in layers for i in range(len(layers[k]))]
    parent = {n: n for n in nodes}

    def find(n):
        while parent[n] != n:
            n = parent[n]
        return n

    links = [p[5] for p in pads if p[2] == net and p[3] == {1, 2}] + [
        v[1:] for v in vias if v[0] == net
    ]
    for c in links:
        hit = [
            (k, i) for k in layers for i, s in enumerate(layers[k]) if s.distance(Point(c)) < 0.01
        ]
        for h in hit[1:]:
            parent[find(h)] = find(hit[0])
    groups = {
        find((k, i))
        for p in pads
        if p[2] == net
        for k in p[3]
        for i, s in enumerate(layers[k])
        if s.distance(Point(p[5])) < 0.01
    }
    if len(groups) != 1:
        bad_net.append(net)
        errors.append(f"net {net} in {len(groups)} pieces")
    # smallest width that still joins all pads of the net on its main layer
    if net not in ("0V", "PE") and sum(p[2] == net for p in pads) > 1:
        k = next((z[1] for z in zones if z[0] == net), 1)
        g, w = copper(net, k), 0
        need = [p for p in pads if p[2] == net and k in p[3] and len(p[3]) == 2]
        while w < 8:
            s = g.buffer(-(w + 0.2) / 2)
            comp = [c for c in getattr(s, "geoms", [s]) if not c.is_empty]
            if not any(all(c.distance(p[4]) < (w + 0.2) / 2 + 0.05 for p in need) for c in comp):
                break
            w += 0.2
        print(f"{net:8} narrowest copper between all its pads: {w:.1f} mm")


def picture():
    """Both copper layers, parts and texts -> build/layout.png."""
    col = {
        "0V": "#b9c7d6",
        "PE": "#3a9d5d",
        "VP": "#d9534f",
        "VOUT": "#f0ad4e",
        "HOLD": "#8e6bbf",
        "VCAP": "#c2589b",
        "RAW24": "#a33",
        "FIELD": "#e07b39",
        "SURGE_M": "#5bc0de",
        "CHG": "#caa",
        "SWC": "#997",
        "PF": "#357",
    }
    fig, axs = plt.subplots(1, 2, figsize=(22, 11.4))
    for ax, layer in zip(axs, (1, 2)):
        for net in ["0V"] + [n for n in nets if n != "0V"]:
            g = copper(net, layer)
            for s in getattr(g, "geoms", [g]):
                if not s.is_empty:
                    path = Path.make_compound_path(
                        *[Path(list(r.coords), closed=True) for r in [s.exterior, *s.interiors]]
                    )
                    ax.add_patch(PathPatch(path, fc=col.get(net, "#d8c25a"), lw=0))
        for p in pads:
            if layer in p[3]:
                ax.fill(*p[4].exterior.xy, color="#222", lw=0)
        for r, (b, side) in bodies.items():
            if side == layer:
                ax.plot(*b.exterior.xy, color="k", lw=0.8)
                ax.text(b.centroid.x, b.centroid.y, r, fontsize=8, ha="center", va="center")
        for v in vias:
            ax.plot(v[1], v[2], "o", ms=2.5, color="#024" if v[0] == "0V" else "#060")
        for side, x, y, t, s, r in texts:
            if side == layer:
                ax.text(
                    x, y, t, fontsize=s * 5, ha="center", va="center", rotation=r, color="blue"
                )
        ax.plot(*outline.exterior.xy, color="m")
        ax.set_aspect("equal")
        ax.set_title("top" if layer == 1 else "bottom (seen through the board)")
    fig.tight_layout()
    fig.savefig(HERE / "build" / "layout.png", dpi=70)


if __name__ == "__main__":
    print("\n".join(errors) or "no errors")
    print(
        f"{len(vias)} vias ({sum(v[0] == '0V' for v in vias)} 0V),"
        f" 0V copper top {g1.area / 100:.0f}% bottom {g2.area / 100:.0f}%,"
        f" 0V pour pieces {len(gnd)} {[round(g.area) for g in gnd]}"
    )

    def m(v):
        return round(v / 0.0254, 2)

    out = dict(
        size=m(SIZE),
        corner=m(3),
        holes=[[m(x), m(y)] for x, y in HOLES],
        hole_pad=m(HOLE_PAD),
        hole_d=m(HOLE_D),
        place={r: [m(x), m(y), rot, k] for r, (x, y, rot, k) in place.items()},
        # mm, used by ../panel/panel.py
        bodies={r: [round(v, 2) for v in b.bounds] for r, (b, _) in bodies.items()},
        pads={f"{p[0]}.{p[1]}": [m(p[5][0]), m(p[5][1]), p[2]] for p in pads},
        zones=[[n, k, [[m(x), m(y)] for x, y in pts]] for n, k, pts in zones],
        gnd=[
            [[m(x), m(y)] for x, y in g.simplify(0.02).exterior.coords[:-1]]
            for g in gnd
            if g.area > 5
        ],
        tracks=[
            [n, side, [[m(x), m(y)] for x, y in pts], m(w), k] for n, side, pts, w, k in tracks
        ],
        vias=[[n, m(x), m(y)] for n, x, y in vias],
        via=[m(DRILL), m(VIA)],
        names={r: [m(x), m(y), m(h), a] for r, (x, y, h, a) in names.items()},
        texts=[[k, m(x), m(y), t, m(s), r] for k, x, y, t, s, r in texts],
    )
    (HERE / "build" / "layout.json").write_text(json.dumps(out, separators=(",", ":")))
    picture()
