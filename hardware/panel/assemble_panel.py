"""The complete box in one FreeCAD file, with pictures.

Run: ../run_freecad.sh assemble_panel.py   (after ../enclosure/assemble.py and panel.py)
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
import panel as p  # noqa: E402
import picture  # noqa: E402

V, B = App.Vector, p.BUILD
t0 = time.time()


def log(*a):
    print(f"{time.time() - t0:.0f} s", *a, file=sys.__stdout__, flush=True)


def main():
    picture.hide_cube()
    doc = App.openDocument(str(HERE.parent / "enclosure/openplc_assembly.FCStd"))
    pcb, casing = doc.getObject("PCB"), doc.getObject("Enclosure")
    old = doc.getObject("Rail")
    casing.removeObject(old)
    doc.removeObject(old.Name)
    plc = doc.addObject("App::Part", "OpenPLC")
    plc.Label = "OpenPLC in its enclosure"
    plc.addObject(pcb)
    plc.addObject(casing)
    plc.Placement = App.Placement(V(*p.PLC), App.Rotation())
    G = {}

    def group(name, label):
        g = G[name] = doc.addObject("App::Part", name)
        g.Label = label
        return g

    def add(g, label, shape, colour, lines=False):
        f = doc.addObject("Part::Feature", "Part")
        f.Label, f.Shape = label, shape
        f.ViewObject.ShapeColor = colour
        f.ViewObject.DisplayMode = "Flat Lines" if lines else "Shaded"
        f.ViewObject.LineWidth = 1
        G[g].addObject(f)
        return f

    def printed(g, label, shape, level):
        f = add(g, label, shape, (0.86, 0.87, 0.88))

        def dark(k):
            return (
                abs(k.BoundBox.ZMax - (level - 0.6)) < 0.01 and k.BoundBox.ZLength < 0.01
                or abs(k.BoundBox.ZMax - level) < 0.01 and abs(k.BoundBox.ZLength - 0.6) < 0.01
            )

        f.ViewObject.DiffuseColor = [
            (0.08, 0.10, 0.14, 1.0) if dark(k) else (0.86, 0.87, 0.88, 1.0) for k in shape.Faces
        ]
        return f

    def load(n):
        return Part.read(str(B / f"panel_{n}.brep"))

    group("Case", "Steel box 300x400x200")
    add("Case", "Steel box", load("case"), (0.80, 0.80, 0.78), True)
    for n, s, k in p.fittings():
        add("Case", n, s, k)
    group("Door", "Door with lock")
    for n, s, k in zip(
        ("Door", "Lock", "Gasket"),
        p.door(),
        ((0.80, 0.80, 0.78), (0.25, 0.25, 0.27), (0.12, 0.12, 0.13)),
    ):
        add("Door", n, s, k, n == "Door")
    group("Plate", "Aluminium plate 3 mm")
    add("Plate", "Plate", load("plate"), (0.20, 0.21, 0.22), True)  # painted matt black
    for n, s, k in p.rail_and_breaker() + p.heat():
        add("Plate", n, s, k, n.startswith(("MCB", "Aluminium block")))
    group("OrangePi", "Orange Pi 5 Plus")
    for n, s, k in p.opi():
        add("OrangePi", n, s, k, True)
    group("OpiCasing", "Orange Pi case")
    b = add("OpiCasing", "Orange Pi base", load("opi_base"), (0.24, 0.26, 0.29))
    c = printed("OpiCasing", "Orange Pi cover", load("opi_cover"), p.CEIL + p.ROOF)
    G["OpiCasing"].Placement = App.Placement(V(*p.OPI, 0), App.Rotation())
    group("Guard", "24 V protection board")
    for n, s, k in p.guard():
        add("Guard", n, s, k, True)
    group("GuardCasing", "Protection board case")
    g = printed("GuardCasing", "Protection board cover", load("guard_cover"), p.G_CEIL + p.ROOF)
    G["GuardCasing"].Placement = App.Placement(V(*p.GUARD, 0), App.Rotation())
    doc.recompute()
    log("built")
    v = Gui.getDocument(doc.Name).activeView()
    v.setAnimationEnabled(False)
    v.setCameraType("Orthographic")
    plc_cover = doc.getObject("Cover")

    (HERE / "png").mkdir(exist_ok=True)

    def shot(name, direction, up=V(0, 1, 0), hide=(), move=None, size=(1500, 1500)):
        for o in hide:
            o.ViewObject.Visibility = False
        was = {o: o.Placement for o in move or {}}
        for o, q in (move or {}).items():
            o.Placement = q.multiply(o.Placement)
        z = V(*direction).normalize()
        x = up.cross(z).normalize()
        v.setCameraOrientation(App.Rotation(x, z.cross(x), z, "ZXY").Q)
        v.fitAll()
        picture.save(v, HERE / f"png/{name}.png", size)
        for o, q in was.items():
            o.Placement = q
        for o in hide:
            o.ViewObject.Visibility = True
        log("picture", name)

    hinge = App.Placement(V(0, 0, 0), App.Rotation(V(0, 1, 0), -115), V(p.BX, 0, p.ZDOOR))
    door = G["Door"]
    shot("front", (0, 0, 1), hide=(door,))
    shot("inside", (0, 0, 1), hide=(door, c, g, plc_cover))
    shot("open", (0.55, 0.35, 1), move={door: hinge})
    shot("closed", (0.6, -0.45, 1))
    shot("bottom", (0, -1, 0), up=V(0, 0, 1), size=(1500, 1100))

    def lift(d):
        return App.Placement(V(0, 0, d), App.Rotation())

    shot(
        "exploded",
        (0.75, 0.45, 0.8),
        hide=(door,),
        move={
            G["Case"]: lift(-260),
            G["Plate"]: lift(0),
            G["OpiCasing"]: lift(0),
            c: lift(150),
            G["OrangePi"]: lift(75),
            b: lift(35),
            G["Guard"]: lift(50),
            g: lift(100),
            plc: lift(70),
        },
    )
    # orange pi from the side: the heat path
    shot(
        "heat",
        (1, 0, 0.0001),
        hide=(door, G["Case"], G["Guard"], G["GuardCasing"], plc, c),
        size=(1800, 700),
    )
    door.Placement = hinge.multiply(door.Placement)
    v.setCameraOrientation(App.Rotation(V(0, 0, 1), 0).Q)
    v.fitAll()
    doc.saveAs(str(HERE / "openplc_panel.FCStd"))
    log("saved")


try:
    main()
except BaseException:
    log(traceback.format_exc())
    os._exit(1)
os._exit(0)
