# Enclosure of the controller board

![Base, board and cover](png/exploded.png)

A printed enclosure for the [controller board](../controller/README.md), mounted on a 35 mm DIN rail.

> Status: design. Nothing has been printed or assembled yet.

| File | Contents |
|---|---|
| `stl/` | parts for the 3D printer, already in printing position |
| `step/` | base, cover and rail clip for other CAD programs |
| `openplc_stm32_pcb.stpZ` | the board as EasyEDA exported it: a STEP file packed with gzip, 105 MB when unpacked. FreeCAD opens it directly |
| `pcb_bbox.json` | position and size of every part on the board |

## Printing

| Part | Quantity | Size (mm) |
|---|---|---|
| `openplc_base.stl` | 1 | 206 × 113 × 10 |
| `openplc_cover.stl` | 1 | 206 × 113 × 26.4 |
| `openplc_rail_clip.stl` | 2 | 86 × 85 × 9.3 |

- The print bed has to be at least 220 × 220 mm. Use a 0.4 mm nozzle, 0.2 mm layers and 4 walls.
- Print in PETG or ASA. PLA gets soft in a hot cabinet.
- The cover is printed upside down, with the lettering on the bed.

## Screws and material

| Item | Quantity | For |
|---|---|---|
| M3 × 10 screw | 4 | board to base |
| M3 × 8 screw | 4 | cover to base, from the left and the right |
| M3 × 8 countersunk screw | 8 | rail clips to base |
| M3 nut | 16 | all screws |
| Clear filament 1.75 mm | about 40 cm | light guides for the 21 LEDs |

## Assembly

1. Screw the two rail clips to the base. The screws go in from the inside of the base, the nuts sit in the clips.
2. Put nuts under the base (4) and into the slots at the sides (4).
3. Set the jumpers and insert the battery, then screw the board to the base.
4. Cut the clear filament into pieces of about 16 mm, push them into the LED holes of the cover and glue them from the inside.
5. Lower the cover from above and tighten the 4 screws at the sides.
6. Hook the upper edge onto the rail and press the lower edge until it clicks. To take it off, pull the lever of the clip down with a screwdriver.

A small screwdriver reaches the RST, BOOT and USER buttons through holes in the cover. To use the expansion header, cut the thin line on the inside of the cover.

## Scripts

| Script | What it does |
|---|---|
| `pcb_to_freecad.py` | turns the `.stpZ` file into `openplc_pcb.FCStd`, with one object per part |
| `enclosure.py` | makes the base, the cover and the clip; the dimensions are at the top |
| `check.py` | looks for collisions between the enclosure and every part of the board |
| `assemble.py` | puts everything into `openplc_assembly.FCStd` and takes the pictures |

The two `.FCStd` files are about 50 MB each and are not in the repository. [docs/rebuilding.md](../../docs/rebuilding.md) explains how to run the scripts.
