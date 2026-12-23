"""PCB + base + cover + rail clips in one FreeCAD file, with pictures.

Run: ../run_freecad.sh assemble.py   (after pcb_to_freecad.py and enclosure.py)
"""
import os
import pathlib
import sys
import time
import traceback

import FreeCAD as App
import FreeCADGui as Gui
import Part

HERE = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import enclosure as e  # noqa: E402
import picture  # noqa: E402

V = App.Vector
t0 = time.time()


def log(*a):
    print(f"{time.time() - t0:.0f} s", *a, file=sys.__stdout__, flush=True)


def main():
    picture.hide_cube()
    doc = App.openDocument(str(HERE / "openplc_pcb.FCStd"))
    group = doc.addObject("App::Part", "Enclosure")
    group.Label = "Enclosure"
    made = {}

    def add(name, label, shape, colour, placement=App.Placement()):
        f = doc.addObject("Part::Feature", name)
        f.Label, f.Shape, f.Placement = label, shape, placement
        f.ViewObject.ShapeColor = colour
        f.ViewObject.DisplayMode = "Shaded" if name == "Cover" else "Flat Lines"
        f.ViewObject.LineWidth = 1
        group.addObject(f)
        made[name] = f
        return f

    def load(n):
        return Part.read(str(e.BUILD / f"{n}.brep"))

    add("Base", "Base (bottom)", load("base"), (0.24, 0.26, 0.29))
    c = add("Cover", "Cover (top)", load("cover"), (0.86, 0.87, 0.88))
    level = e.TOP + e.ROOF - e.DEPTH

    def ink(f):
        return f.BoundBox.ZMin > level - 0.01 and f.BoundBox.ZMax < level + 0.01 or (
            f.BoundBox.ZLength < e.DEPTH + 0.01 and abs(f.BoundBox.ZMin - level) < 0.01
        )

    c.ViewObject.DiffuseColor = [
        (0.08, 0.10, 0.14, 1.0) if ink(f) else (0.86, 0.87, 0.88, 1.0) for f in c.Shape.Faces
    ]
    for i, cx in enumerate(e.CLIPS):
        add(
            f"RailClip{i + 1}",
            f"DIN rail clip {i + 1}",
            load("rail_clip"),
            (0.90, 0.45, 0.10),
            e.clip_placement(cx),
        )
    y, z = e.RAIL_Y, e.BOT - 5
    p = [
        (-17.5, 0), (17.5, 0), (17.5, -1), (13.5, -1), (13.5, -7.5), (-13.5, -7.5), (-13.5, -1),
        (-17.5, -1),
    ]
    inner = [(-12.5, 0), (12.5, 0), (12.5, -6.5), (-12.5, -6.5)]

    def prof(q):
        return Part.Face(Part.makePolygon([V(-25, y + a, z + b) for a, b in [*q, q[0]]])).extrude(
            V(250, 0, 0)
        )

    add("Rail", "DIN rail 35 mm (reference)", prof(p).cut(prof(inner)), (0.72, 0.74, 0.76))
    doc.recompute()
    log("built")
    v = Gui.getDocument(doc.Name).activeView()
    v.setAnimationEnabled(False)  # otherwise the pictures show the camera on its way
    v.setCameraType("Orthographic")

    (HERE / "png").mkdir(exist_ok=True)

    def shot(name, direction, up=V(0, 0, 1), hide=(), move=None, size=(1600, 1000)):
        for n in hide:
            made[n].ViewObject.Visibility = False
        old = {n: made[n].Placement for n in move or {}}
        for n, d in (move or {}).items():
            made[n].Placement = App.Placement(V(0, 0, d), App.Rotation()).multiply(
                made[n].Placement
            )
        zaxis = V(*direction).normalize()
        xaxis = up.cross(zaxis).normalize()
        v.setCameraOrientation(App.Rotation(xaxis, zaxis.cross(xaxis), zaxis, "ZXY").Q)
        v.fitAll()
        picture.save(v, HERE / f"png/{name}.png", size)
        for n, q in old.items():
            made[n].Placement = q
        for n in hide:
            made[n].ViewObject.Visibility = True
        log("picture", name)

    shot("closed", (-0.45, -1, 0.95))
    shot(
        "exploded",
        (-0.55, -1, 0.7),
        move={"Cover": 55, "Base": -35, "RailClip1": -65, "RailClip2": -65, "Rail": -90},
    )
    shot(
        "top", (0, 0, 1), up=V(0, 1, 0), hide=("Rail", "RailClip1", "RailClip2"), size=(2000, 1150)
    )
    shot("bottom", (0.4, -0.9, -1.1))
    shot("back", (0.5, 1, 0.9))
    shot("open", (-0.45, -1, 0.95), hide=("Cover",))
    v.setCameraOrientation(App.Rotation(V(1, 0, 0), 55).multiply(App.Rotation(V(0, 0, 1), 0)).Q)
    v.fitAll()
    doc.saveAs(str(HERE / "openplc_assembly.FCStd"))
    log("saved")


try:
    main()
except BaseException:
    log(traceback.format_exc())
    os._exit(1)
os._exit(0)
