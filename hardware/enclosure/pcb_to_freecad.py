"""EasyEDA STEP export -> openplc_pcb.FCStd, one coloured object per part.

3D models that are wrong or missing in the export are repaired here.
Run: ../run_freecad.sh pcb_to_freecad.py
Units mm, origin = bottom left corner of the board, z = 0 is the bottom face of the board.
"""
import gzip
import json
import os
import pathlib
import shutil
import sys
import tempfile
import traceback

import FreeCAD as App
import FreeCADGui as Gui
import ImportGui
import Part

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import picture  # noqa: E402

LICENCE = "MIT, except the 3D models of the electronic parts (EasyEDA library)"
V = App.Vector
GREEN, METAL, DARK = (0.36, 0.66, 0.40), (0.80, 0.80, 0.82), (0.22, 0.22, 0.24)


def log(*a):
    print(*a, file=sys.__stdout__, flush=True)  # FreeCAD sends normal prints to its report view


def leaves(o, pl):
    if o.TypeId == "App::Part":
        for c in o.Group:
            yield from leaves(c, pl.multiply(o.Placement))
    elif o.isDerivedFrom("Part::Feature") and not o.Shape.isNull():
        yield o, pl


def colours(o, n):
    c = [tuple(x[:3]) for x in o.ViewObject.DiffuseColor]
    return c if len(c) == n else [c[0]] * n


def terminal(cx, top, pins):
    """KF2EDGR-3.81: closed right-angle header, outline from the datasheet.

    The opening faces the board edge.
    """
    w = 3.81 * pins + 0.8
    body = Part.makeBox(w, 9.2, 7.0, V(cx - w / 2, 0.13, 1.5)).cut(
        Part.makeBox(w - 1.6, 7.6, 5.4, V(cx - w / 2 + 0.8, 0.13, 2.3))
    )
    parts, col = [body], [GREEN] * len(body.Faces)
    for i in range(pins):
        x = cx + (i - (pins - 1) / 2) * 3.81
        for p in (
            Part.makeBox(0.8, 6.5, 0.8, V(x - 0.4, 1.6, 4.6)),
            Part.makeBox(0.8, 0.8, 7.4, V(x - 0.4, 7.63, -2.2)),
        ):
            parts.append(p)
            col += [METAL] * 6
    s = Part.makeCompound(parts)
    if top:  # connector on the upper edge, turned by 180 degrees
        s.rotate(V(cx, 53.505, 0), V(0, 0, 1), 180)
    return s, col


def coil(cx, cy):
    b = Part.makeBox(10, 10, 3.8, V(cx - 5, cy - 5, 1.8))
    b = b.makeChamfer(0.8, [e for e in b.Edges if abs(e.Vertexes[0].Z - e.Vertexes[-1].Z) > 1])
    pads = [Part.makeBox(1.6, 3, 0.4, V(x, cy - 1.5, 1.6)) for x in (cx - 5.5, cx + 3.9)]
    return Part.makeCompound([b, *pads]), [DARK] * len(b.Faces) + [METAL] * 12


def main():
    picture.hide_cube()
    parts = json.loads((HERE.parent / "controller/build/design.json").read_text())["parts"]
    raw = App.newDocument("raw")
    with tempfile.TemporaryDirectory() as tmp:
        step = pathlib.Path(tmp) / "openplc_stm32_pcb.step"
        with gzip.open(HERE / "openplc_stm32_pcb.stpZ") as packed, open(step, "wb") as out:
            shutil.copyfileobj(packed, out)
        ImportGui.insert(str(step), raw.Name)
    root = next(
        o
        for o in raw.Objects
        if o.TypeId == "App::Part" and not [p for p in o.InList if p.TypeId == "App::Part"]
    )
    log("imported", len(raw.Objects), "objects,", len(root.Group), "top level")
    made = {}
    for c in root.Group:
        ref = c.Label.split("~")[0]
        shapes, col = [], []
        for o, pl in leaves(c, root.Placement):
            s = o.Shape.copy()
            s.Placement = pl.multiply(o.Placement)
            shapes.append(s)
            col += colours(o, len(s.Faces))
        made[ref] = [Part.makeCompound(shapes), col, c.Placement.Base]
    # models that EasyEDA scales wrongly: factor, then shift in the frame of the part
    for ref, k, shift in [("J4", 1 / 5.6255, V(-8.89, 1.27, 0))] + [
        (f"D{i}", 0.4, V(0, 0, 0)) for i in range(9, 17)
    ]:
        s, _, base = made[ref]
        s.scale(k, base)
        s.translate(shift)
    made["J15"][:2] = terminal(45.72, False, 4)
    made["J11"][:2] = terminal(124.46, True, 4)
    made["L1"] = [*coil(13.84, 68.83), None]

    doc = App.newDocument("openplc_pcb")
    doc.License = LICENCE
    group = doc.addObject("App::Part", "PCB")
    group.Label = "OpenPLC PCB rev 0.1"
    for ref in sorted(
        made,
        key=lambda r: (
            r != "Board",
            r.rstrip("0123456789"),
            int("0" + "".join(ch for ch in r if ch.isdigit())),
        ),
    ):
        s, col, _ = made[ref]
        f = doc.addObject("Part::Feature", f"P_{ref}")
        f.Shape = s
        f.Label = ref if ref not in parts else f"{ref} {parts[ref]['value']}"
        assert len(col) == len(s.Faces), (ref, len(col), len(s.Faces))
        f.ViewObject.DiffuseColor = [(*x, 1.0) for x in col]  # alpha 1 = opaque
        f.ViewObject.DisplayMode = "Shaded"
        group.addObject(f)
    doc.recompute()
    missing = sorted(set(parts) - set(made))
    b = {r: made[r][0].BoundBox for r in made}
    log("parts", len(made), "missing", missing)
    corners = {
        r: [round(v, 2) for v in (q.XMin, q.YMin, q.ZMin, q.XMax, q.YMax, q.ZMax)]
        for r, q in b.items()
    }
    (HERE / "pcb_bbox.json").write_text(json.dumps(corners))
    v = Gui.getDocument(doc.Name).activeView()
    v.setAnimationEnabled(False)
    v.viewIsometric()
    v.fitAll()
    (HERE / "png").mkdir(exist_ok=True)
    picture.save(v, HERE / "png/pcb_3d.png", (1500, 900))
    doc.saveAs(str(HERE / "openplc_pcb.FCStd"))
    log("saved")


try:
    main()
except BaseException:
    log(traceback.format_exc())
    os._exit(1)
os._exit(0)
