#!/bin/sh
# Runs one of the FreeCAD scripts without a window:  ./run_freecad.sh panel/panel.py
# Set FREECAD to the AppImage (or its AppRun) if freecad and freecadcmd are not in the PATH.
set -e
export QT_QPA_PLATFORM=offscreen FREECAD_QT_QPA_PLATFORM=offscreen PYTHONDONTWRITEBYTECODE=1

# scripts that save colours or pictures need the graphical FreeCAD, the others only the console
if grep -q "^import FreeCADGui" "$1"; then mode=freecad; else mode=freecadcmd; fi

if [ -n "$FREECAD" ]; then
    exec "$FREECAD" "$mode" "$1" < /dev/null
fi
exec "$mode" "$1" < /dev/null
