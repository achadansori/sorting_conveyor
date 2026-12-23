#!/usr/bin/env python3
"""Protection board (24 V in, fuses, surge, supercap hold-up) - netlist source of truth.

Run: python3 design_guard.py   -> checks, build/design.json, build/bom.csv
Circuit: ../panel/protection_circuit.svg
"""
import csv
import json
import pathlib
from collections import defaultdict

OUT = pathlib.Path(__file__).parent / "build"
blocks = [
    ("Protection", "24V INPUT: FUSE, SURGE"),
    ("Protection", "OUTPUTS: TO PLC (HELD), FIELD, POWER FAIL"),
    ("Protection", "SUPERCAP BANK 12 x 25F: CHARGE / DRAIN / HOLD"),
]
parts = {}


def add(block, ref, code, value, *nets):
    parts[ref] = dict(
        code=code, pins={str(i): n for i, n in enumerate(nets, 1)}, block=block, value=value
    )


# input and surge. Two pin parts: order = pad 1, pad 2 of the library footprint, checked against
# its pin names in the editor
add(0, "J1", "C441205", "24V IN: +24V, 0V, PE", "RAW24", "0V", "PE")
add(0, "F1", "C41371862", "T6.3A 5x20", "RAW24", "VP")
add(0, "RV1", "C317811", "14D470K", "VP", "0V")
add(0, "RV2", "C317811", "14D470K", "VP", "SURGE_M")
add(0, "RV3", "C317811", "14D470K", "0V", "SURGE_M")
add(0, "GDT1", "C78313", "2RM090L-8", "SURGE_M", "PE")
# 1 = cathode (C1974135 has its stripe on the wrong pad)
add(0, "D1", "C1984289", "5KP30A", "VP", "0V")
add(0, "C1", "C49304914", "470uF 63V", "VP", "0V")          # 1 = plus
# outputs
add(1, "D2", "C2995518", "MBR20100CT", "HOLD", "VOUT", "VP")  # anode, common cathode, anode
add(1, "J2", "C441205", "TO PLC: +24V, 0V, PE", "VOUT", "0V", "PE")
add(1, "F3", "C41371862", "T4A 5x20", "VP", "FIELD")
add(1, "J3", "C441204", "FIELD: +24V, 0V", "FIELD", "0V")
add(1, "R2", "C119483", "1k 1W", "VP", "PF")
add(1, "J4", "C441204", "POWER FAIL: PF, 0V", "PF", "0V")
# bank
add(2, "D3", "C138351", "SB560", "CHG", "VP")               # 1 = cathode
add(2, "SW1", "C273350", "SPDT MTS-102", "CHG", "SWC", "0V")  # charge / common / drain
add(2, "R1", "C3477068", "33R 20W", "SWC", "VCAP")
add(2, "F2", "C41371862", "T5A 5x20", "VCAP", "HOLD")
chain = ["VCAP"] + [f"S{i}" for i in range(1, 12)] + ["0V"]
for i in range(12):
    add(2, f"C{i + 2}", "C397154", "25F 2.7V", chain[i], chain[i + 1])
    add(2, f"R{i + 4}", "C4410", "1k 1206", chain[i], chain[i + 1])


def nets():
    n = defaultdict(list)
    for ref, p in parts.items():
        for pin, net in p["pins"].items():
            n[net].append(f"{ref}.{pin}")
    return n


if __name__ == "__main__":
    n = nets()
    lonely = {k: v for k, v in n.items() if len(v) < 2}
    assert not lonely, lonely
    OUT.mkdir(exist_ok=True)
    (OUT / "design.json").write_text(
        json.dumps(dict(blocks=blocks, parts=parts), separators=(",", ":"))
    )
    bom = defaultdict(list)
    for ref, p in parts.items():
        bom[(p["code"], p["value"])].append(ref)
    with open(OUT / "bom.csv", "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["LCSC", "Value", "Qty", "Designators"])
        for (c, v), r in bom.items():
            w.writerow([c, v, len(r), " ".join(r)])
    print(len(parts), "parts", len(n), "nets")
    for k, v in n.items():
        print(f"{k:8} {' '.join(v)}")
