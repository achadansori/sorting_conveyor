#!/usr/bin/env python3
"""Floor plan of the OpenPLC controller PCB -> build/layout.json (units: mil, origin bottom left).

Parts in `fixed` get an exact position. All other parts are placed inside their zone by
easyeda_layout.js.
Each isolated ground domain owns its own zones; only isolators, Y capacitors and bleeders touch two
domains.
"""
import json

import design as d

W, H = 7874, 4213  # 200 x 107 mm, fits a 107 mm DIN-rail carrier profile
HOLES = [(200, 200), (W - 200, 200), (200, H - 200), (W - 200, H - 200)]  # M3

fixed = {
    # top edge, left to right (rotation 180 = wires enter from the top edge)
    "J1": (750, H - 437, 180),
    "J2": (1400, H - 442, 180),
    "J13": (1950, H - 442, 180),
    "K1": (1950, 3480, 180),
    "J7": (2800, H - 190, 180),
    "J4": (2800, 3700, 0),
    "J3": (3640, H - 80, 0),
    "SW1": (3420, 3890, 0),
    "SW2": (3680, 3890, 0),
    "SW3": (3940, 3890, 0),
    "J11": (4900, H - 316, 180),
    "J9": (5560, H - 442, 180),
    "J10": (6650, H - 316, 180),
    # digital output isolators and drivers: pins 1-8 (logic) face down, field side faces up
    "U17": (4900, 2750, 0),
    "U16": (5750, 2750, 0),
    "U15": (6600, 2750, 0),
    "U19": (5950, 3330, 0),
    "U18": (6850, 3330, 0),
    # 24 V supply of the outputs, in current order: J9 -> F2 -> D7 -> Q4 -> C81; C82 / C83 sit
    # right at the driver supply pins
    "F2": (5560, 3632, 180),
    "D7": (5560, 3460, 0),
    "Q4": (5190, 3520, 180),
    "C81": (4760, 3425, 180),
    "C82": (6910, 3565, 0),
    "C83": (6010, 3565, 0),
    # bottom edge, left to right
    "J14": (850, 316, 0),
    "J15": (1800, 316, 0),
    "J12": (3050, 316, 0),
    "J8": (4830, 316, 0),
    "J5": (6200, 500, 0),
    "J6": (6850, 190, 0),
    "U22": (600, 1350, 180),
    "U23": (1110, 1350, 180),
    "U24": (1800, 1350, 180),
    "U10": (4250, 1500, 180),
    "U11": (4640, 1500, 180),
    "U12": (5030, 1500, 180),
    "U13": (5420, 1500, 180),
    # logic
    "U3": (3400, 2250, 0),
    "BT1": (2160, 2330, 0),
    "U6": (6200, 1500, 0),
}
# buck converter: hot loop and switch node by hand, relative to U1
bx, by = 1120, 2560
for ref, (x, y, r) in {
    "U1": (0, 0, 0),
    "C11": (-52, -203, 180),
    "C12": (-195, -112, 180),
    "D3": (-100, 345, 0),
    "L1": (-575, 150, 180),
    "C7": (-60, -322, 180),
    "C8": (-60, -472, 180),
    "C9": (185, -472, 0),
    "C10": (185, -622, 0),
    "C15": (-880, 250, 90),
    "C16": (-880, 20, 90),
    "C17": (-700, -140, 0),
}.items():
    fixed[ref] = (bx + x, by + y, r)

# zone name -> rectangles (x0, y0, x1, y1)
zones = {
    "PWR": [(50, 1930, 1580, 3700)],
    "PWR2": [(1230, 2830, 2330, 3700)],
    "V33": [(2330, 2820, 3320, 3560)],
    "MCU": [(2650, 1580, 4430, 2850)],
    "SYS": [(3280, 2850, 4430, 4140), (2650, 1580, 4430, 2850)],
    "MID": [(1640, 1580, 2920, 1870), (2640, 1580, 2920, 2820), (3900, 1700, 4430, 2850)],
    "TOPMID": [(2330, 2820, 3320, 3990)],
    "BUS_L": [(50, 1600, 2250, 1890)],
    "RS1": [(50, 400, 805, 1125)],
    "RS2": [(895, 400, 1365, 1125)],
    "CAN": [(1435, 400, 2160, 1125)],
    "AI": [(2240, 390, 3870, 1560)],
    "DI_F": [(4030, 390, 5630, 1415)],
    "DI_L": [(4000, 1585, 5640, 2060)],
    "DO_F": [(4500, 2890, 7820, 4000)],
    "DO_L": [(4500, 2060, 7100, 2620)],
    "ETH": [(5720, 20, 6620, 2560), (6620, 1100, 7820, 2560)],
    "USB": [(6620, 260, 7820, 1500)],
}

zone_of_block = {
    0: "PWR", 1: "PWR", 2: "V33", 3: "PWR2", 5: "MCU", 6: "MCU", 7: "SYS", 9: "ETH", 10: "USB",
    11: "TOPMID", 12: "MID", 14: "DO_F", 16: "DO_F", 17: "DO_F", 18: "AI", 19: "AI", 20: "PWR2",
}


def zone(ref, p):
    nets = {n for n in p["pins"].values() if n}
    b = p["block"]
    if b == 13:
        return "DI_F" if any(n[-2:] in ("_F", "_S", "_I", "_P", "_T") for n in nets) else "DI_L"
    if b == 15:
        return "DO_F" if "GNDO" in nets else "DO_L"
    if b in (21, 22):
        for key, name in (("RS1", "RS1"), ("RS2", "RS2"), ("CAN", "CAN")):
            if f"GND_{key}" in nets or f"{key}_TERM" in nets:
                return name
        return "BUS_L"
    return zone_of_block[b]


# decoupling capacitors and protection parts are tied to the pin they serve
anchors = []


def tie(refs, target, weight=3):
    for ref in refs.split():
        anchors.append((ref, "1", *target.split("."), weight))


for cap, pin in zip(range(24, 30), (11, 19, 28, 50, 75, 100)):
    tie(f"C{cap}", f"U3.{pin}", 9)
for cap, pin in zip(range(57, 63), (4, 8, 11, 15, 17, 21)):
    tie(f"C{cap}", f"U6.{pin}", 4)
for refs, target in {
    "C36": "U3.28",
    "C37": "U3.49",
    "C38": "U3.73",
    "C39 C40": "U3.22",
    "C41 C42": "U3.21",
    "C43": "X1.1",
    "C30": "X1.2",
    "C46": "U3.6",
    "C47": "U5.5",
    "C48": "U5.1",
    "C63": "FB2.2",
    "C64": "U6.28",
    "C65": "D6.5",
    "C66": "U7.16",
    "C67": "U8.8",
    "C68": "U9.8",
    "C69": "U10.2",
    "C70": "U11.2",
    "C71": "U12.2",
    "C72": "U13.2",
    "C87": "U15.1",
    "C88": "U15.16",
    "C89": "U16.1",
    "C90": "U16.16",
    "C91": "U17.1",
    "C92": "U17.16",
    "C93 C94": "U18.21",
    "C95 C96": "U19.21",
    "C81": "Q4.3",
    "C82": "U18.22",
    "C83": "U19.22",
    "C84": "U14.1",
    "C85": "U14.5",
    "D7": "F2.2",
    "C86 R73": "J9.2",
    "C113": "U20.4",
    "C114 C115": "U21.8",
    "C120 C121": "U22.1",
    "C122": "U22.7",
    "C123 C124": "U22.16",
    "C125": "U22.14",
    "C127 C128": "U23.1",
    "C129": "U23.7",
    "C130 C131": "U23.16",
    "C132": "U23.14",
    "C134 C135": "U24.1",
    "C136": "U24.7",
    "C137 C138": "U24.16",
    "C139": "U24.11",
    "C140 R143": "J15.4",
    "C126 R136": "J14.3",
    "C133 R140": "J14.6",
    "C19": "U2.3",
    "C20 C21": "U2.2",
    "C22": "Q2.4",
    "C23 D4": "J2.1",
    "C1 C2": "J1.3",
    "C3": "Q1.3",
    "C4": "C9.1",
    "C18": "L1.2",
    "D1": "F1.2",
    "C6 R4": "J1.3",
    "U2": "J4.1",
    "F5": "J11.1",
    "F2": "J9.1",
    "F1": "J1.1",
    "F8": "J12.1",
    "R119": "D27.1",
}.items():
    tie(
        refs,
        target,
        8
        if refs in ("D7", "C37", "C38", "C39 C40", "C46", "C82", "C83", "C93 C94", "C95 C96")
        else 3,
    )
for i in range(8):
    tie(f"D{9 + i}", f"J10.{i + 1}", 2)
    tie(f"C{97 + i}", f"J10.{i + 1}", 2)
    tie(f"BR{i + 1}", f"J8.{i + 1 + (i > 3)}", 1)

weights = {
    n: 0
    for n in (
        "GND", "+3V3", "GNDO", "GND_RS1", "GND_RS2", "GND_CAN", "PE", "+5VDO", "+3V3E", "+3V3A"
    )
}
weights |= {
    "+5V": 0.1, "VIN": 0.3, "24VDO": 0.1, "+5V_SBC": 0.5, "SW": 3, "BST": 2, "BUCK_FB": 3,
    "BUCK_COMP": 3, "BUCK_RT": 3, "COMP_RC": 2, "BUCK_EN": 2, "LSE_IN": 5, "LSE_OUT": 5,
    "HSE_IN": 3, "HSE_OUT": 3, "HSE_X": 3, "VREF": 2, "ETH_XI": 4, "ETH_XO": 4, "ETH_TXP": 3,
    "ETH_TXN": 3, "ETH_RXP": 3, "ETH_RXN": 3, "ETH_RDP": 3, "ETH_RDN": 3, "ETH_EXRES": 3,
    "ETH_TOCAP": 3, "ETH_1V2": 3, "USB_DP": 3, "USB_DN": 3, "VIN_RAW": 2, "VIN_F": 2, "VIN_C": 2,
    "0V_IN": 1.5, "24VDO_RAW": 2, "24VDO_F": 2,
}

if __name__ == "__main__":
    zoned = {ref: zone(ref, p) for ref, p in d.parts.items() if ref not in fixed}
    for a in anchors:
        assert a[0] in d.parts and a[2] in d.parts and a[3] in d.parts[a[2]]["pins"], a
        n1, n2 = d.parts[a[0]]["pins"][a[1]], d.parts[a[2]]["pins"][a[3]]
        if n1 != n2 and a[0] not in (
            "C126", "C133", "C140", "R136", "R140", "R143", "C1", "C2", "C6", "R4", "C86", "R73"
        ):
            print("anchor on another net:", a, n1, n2)
    out = dict(
        w=W,
        h=H,
        holes=HOLES,
        fixed=fixed,
        zones=zones,
        zoned=zoned,
        anchors=anchors,
        weights=weights,
    )
    (d.OUT / "layout.json").write_text(json.dumps(out, separators=(",", ":")))
    print(len(fixed), "fixed,", len(zoned), "to place,", len(anchors), "anchors")
