#!/usr/bin/env python3
"""Isolation areas, copper planes and track classes of the PCB -> build/route.json.

Units: mil, origin bottom left.
"""
import json

import design as d
from layout import H, W

ISOLATORS = {"U10", "U11", "U12", "U13", "U15", "U16", "U17", "U22", "U23", "U24", "K1"}
CONNECTORS = {"J14"}  # carries two isolated ports
LINKS = {"DO_ENB": "DO"}  # nets that only join isolators
GROUNDS = {"GND": "LOGIC", "GNDO": "DO", "GND_RS1": "RS1", "GND_RS2": "RS2", "GND_CAN": "CAN"}

# isolated areas (x0, y0, x1, y1), outer limits are the middle of the barrier; everything else is
# LOGIC
areas = {
    "DO": (4465, 2750, W, H),
    "DI": (3950, 0, 5675, 1500),
    "RS1": (0, 0, 850, 1350),
    "RS2": (850, 0, 1400, 1350),
    "CAN": (1400, 0, 2200, 1350),
}


# no tracks and no vias inside a barrier (top and bottom layer); `edge` leaves room for the PE ring
# on the bottom layer
barriers = {
    "DO_LOGIC": (4432, 2630, W, 2870),
    "DO_SIDE": (4432, 2630, 4498, H),
    "DI_LOGIC": (3872, 1440, 5715, 1564),
    "DI_LEFT": (3872, 0, 4028, 1564),
    "DI_RIGHT": (5640, 0, 5715, 1564),
    "BUS_LOGIC": (0, 1225, 2238, 1475),
    "RS1_RS2": (825, 0, 875, 1475),
    "RS2_CAN": (1367, 0, 1433, 1475),
    "CAN_AI": (2162, 0, 2238, 1475),
    "SLOT1": (5897, 344, 6052, 480),
    "SLOT2": (6347, 344, 6502, 480),  # pegs of the RJ45 jack
}
EDGE = 90


# copper areas: polygon per ground / supply. e = distance to the board edge
def logic(e):
    return [
        (e, H - e), (4430, H - e), (4430, 2630), (W - e, 2630), (W - e, e), (5717, e),
        (5717, 1566), (3870, 1566), (3870, e), (2240, e), (2240, 1477), (e, 1477),
    ]


def box(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def grounds(e):
    return {
        "GND": logic(e),
        "GNDO": box(4500, 2872, W - e, H - e),
        "GND_RS1": box(e, e, 823, 1223),
        "GND_RS2": box(877, e, 1365, 1223),
        "GND_CAN": box(1435, e, 2160, 1223),
    }


pours = []  # layer, net, polygon, priority (1 = filled first)
for layer, e in ((1, 25), (15, 25), (2, EDGE)):
    pours += [dict(layer=layer, net=n, poly=p, prio=9) for n, p in grounds(e).items()]
eth_island = [(5735, 205), (5850, 205), (5850, 290), (6610, 290), (6610, 1650), (5735, 1650)]
supply5 = box(25, 1900, 2160, 3990)
pours += [
    dict(layer=16, net="+3V3E", poly=eth_island, prio=1),
    dict(layer=16, net="+5V", poly=supply5, prio=2),
    dict(layer=16, net="+3V3", poly=logic(25), prio=9),
    dict(layer=16, net="24VDO", poly=box(4500, 2872, W - 25, H - 25), prio=9),
]
pours += [
    dict(layer=16, net=n, poly=p, prio=9)
    for n, p in grounds(25).items()
    if n in ("GND_RS1", "GND_RS2", "GND_CAN")
]

# short, wide copper on the top layer around the high current pins: net, pads, margin (x0, y0, x1,
# y1)
local = [
    ("SW", ["L1.1", "D3.1", "U1.8"], (0, 0, 0, 0)),
    ("+5V", ["C15.1", "C16.1", "C17.1", "L1.2"], (10, 10, 10, 10)),
    ("VIN", ["C7.1", "C8.1", "C9.1", "C10.1", "U1.2"], (10, 10, 10, 10)),
    ("24VDO", ["U18.20", "U18.21", "U18.22", "U18.23"], (15, 0, 15, 130)),
    ("24VDO", ["U19.20", "U19.21", "U19.22", "U19.23"], (15, 0, 15, 130)),
    ("24VDO", ["Q4.3"], (60, 60, 60, 60)),
    ("24VDO", ["C81.1"], (40, 60, 40, 60)),
    ("+5V", ["Q2.1", "Q2.2", "Q2.3"], (30, 110, 30, 0)),
]
# extra vias from those pads to the plane: net, pad, count, search radius
stitch = [("24VDO", f"{u}.{p}", 2, 150) for u in ("U18", "U19") for p in (20, 21, 22, 23)]
stitch += [
    ("24VDO", "Q4.3", 6, 170), ("24VDO", "C81.1", 4, 170), ("+5V", "L1.2", 8, 220),
    ("+5V", "C15.1", 3, 130), ("+5V", "C16.1", 3, 130), ("24VDO", "C82.1", 4, 160),
    ("24VDO", "C83.1", 4, 160), ("+5V", "Q2.1", 3, 170), ("+5V", "Q2.2", 3, 170),
    ("+5V", "Q2.3", 3, 170),
]
thermal = {"U1.9": 9, "U18.29": 9, "U19.29": 9, "U2.4": 6}  # vias inside the cooling pads
PE_GAP = 25  # distance of protective earth to everything else

# protective earth: C shaped ring on the bottom layer, open at the top edge so that it is no loop
pe_ring = dict(
    layer=2,
    net="PE",
    width=50,
    points=[(45, 3776), (45, 45), (W - 45, 45), (W - 45, H - 45), (5290, H - 45)],
)

do = [f"DO{i}" for i in range(1, 9)]
engine = dict(
    rules=dict(clearance=6, padClearance=6, edge=14, holeToHole=12, via=dict(d=24, h=12), width=8),
    layers=[
        dict(id=1, use="signal", dir="H"),
        dict(id=15, use="plane", nets=list(GROUNDS)),
        dict(id=16, use="plane", nets=["+3V3", "+3V3E", "+5V", "24VDO"]),
        dict(id=2, use="signal", dir="V"),
    ],
    classes=[
        # higher priority = routed earlier, so with a shorter path
        dict(
            name="FAST",
            nets=["ETH_TXP", "ETH_TXN", "ETH_RXP", "ETH_RXN", "ETH_RDP", "ETH_RDN"],
            width=8,
            neck=6,
            priority=70,
            viaCost=200,
        ),
        dict(
            name="CLOCK",
            nets=[
                "ETH_XI", "ETH_XO", "HSE_IN", "HSE_OUT", "HSE_X", "LSE_IN", "LSE_OUT", "USB_DP",
                "USB_DN",
            ],
            width=8,
            neck=6,
            priority=60,
            viaCost=150,
        ),
        dict(
            name="QUIET",
            nets=[
                "BUCK_FB", "BUCK_COMP", "COMP_RC", "BUCK_RT", "BST", "VREF", "ETH_EXRES",
                "ETH_TOCAP", "ETH_1V2",
            ],
            width=10,
            neck=6,
            priority=50,
        ),
        dict(
            name="POWER",
            nets=[
                "VIN_RAW", "VIN_F", "VIN_C", "VIN", "0V_IN", "SW", "24VDO_RAW", "24VDO_F",
                "+5V_SBC",
            ],
            width=80,
            neck=20,
            priority=40,
        ),
        dict(name="RELAY", nets=["RLY_A", "RLY_B"], width=100, neck=60, priority=40),
        dict(name="5V", nets=["+5V"], width=50, neck=12, priority=30),
        dict(name="DOUT", nets=do, width=50, neck=12, priority=30),
        dict(
            name="SUPPLY",
            nets=[
                "24VDO", "24VDO_L", "+5VDO", "+15VA", "24V_LOOP", "24V_CAM", "RS1_ISO", "RS2_ISO",
                "CAN_ISO", "COM_A", "COM_B", "VBUS", "+3V3A", "+3V3", "+3V3E", *GROUNDS,
            ],
            width=20,
            neck=8,
            priority=20,
        ),
    ],
    pairClasses=[
        dict(name="ETH", pairs=["ETH*"], width=7.5, gap=8),
        dict(name="USB", pairs=["*"], width=8, gap=8),
    ],
    ground=dict(pattern="/^GND/"),
    skipNets=["PE"],  # routed before, see earth() in easyeda_route.js
    debug=dict(pf=True),
)
pairs = {
    "ETH_TX": ("ETH_TXP", "ETH_TXN"),
    "ETH_RX": ("ETH_RXP", "ETH_RXN"),
    "ETH_RD": ("ETH_RDP", "ETH_RDN"),
    "USB": ("USB_DP", "USB_DN"),
}
engine["extraPairs"] = [dict(name=k, p=v[0], n=v[1]) for k, v in pairs.items()]


# terminal names printed next to every connector pin on the bottom side, in pin order
labels = {
    "J1": "+24V 0V PE",
    "J2": "+5V 0V",
    "J13": "NO COM",
    "J11": "+24V TRIG STB 0V",
    "J9": "+24V 0V",
    "J10": "DO1 DO2 DO3 DO4 DO5 DO6 DO7 DO8 0V 0V",
    "J14": "A1 B1 G1 A2 B2 G2",
    "J15": "CANH CANL G PE",
    "J12": "24V AI1 AI2 AI3 AI4 0V 0V AO1 AO2 0V",
    "J8": "DI1 DI2 DI3 DI4 COMA DI5 DI6 DI7 DI8 COMB",
    "J3": "3V3 CLK GND DIO RST SWO",
}
groups = {
    "J1": "POWER IN",
    "J2": "SBC 5V",
    "J13": "RELAY",
    "J11": "CAMERA",
    "J9": "DO SUPPLY",
    "J10": "DIGITAL OUT 24V",
    "J14": "RS485",
    "J15": "CAN",
    "J12": "ANALOG",
    "J8": "DIGITAL IN 24V",
    "J3": "SWD",
}
title = dict(x=6900, y=2250, lines=["OPENPLC CONTROLLER", "STM32F407VGT6", "REV 0.1"])


def domains():
    """Net -> domain, found by walking through every part that does not cross a barrier."""
    parent = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            x = parent[x]
        return x

    for ref, p in d.parts.items():
        nets = sorted({n for n in p["pins"].values() if n} - {"PE"})
        if ref in ISOLATORS | CONNECTORS or not nets:
            continue
        if sum(n in GROUNDS for n in nets) > 1:
            raise SystemExit(f"{ref} joins two grounds: {nets}")
        for n in nets[1:]:
            parent[find(n)] = find(nets[0])
    out = {}
    names = {find(g): dom for g, dom in GROUNDS.items()} | {find("COM_A"): "DI"}
    for p in d.parts.values():
        for n in p["pins"].values():
            if n and n != "PE":
                out[n] = "RLY" if n in ("RLY_A", "RLY_B") else names.get(find(n), LINKS.get(n))
    unknown = [n for n, v in out.items() if not v]
    if unknown:
        raise SystemExit(f"nets without a domain: {unknown}")
    return out


if __name__ == "__main__":
    dom = domains()
    known = set(dom) | {"PE"}
    used = (
        {n for c in engine["classes"] for n in c["nets"]}
        | {p["net"] for p in pours}
        | {n for q in pairs.values() for n in q}
    )
    assert used <= known, used - known
    for ref, text in labels.items():
        assert len(text.split()) == len(d.parts[ref]["pins"]), ref
    count = {}
    for v in dom.values():
        count[v] = count.get(v, 0) + 1
    print(count)
    (d.OUT / "route.json").write_text(
        json.dumps(
            dict(
                w=W,
                h=H,
                areas=areas,
                domains=dom,
                barriers=barriers,
                edge=EDGE,
                pours=pours,
                pe_ring=pe_ring,
                pe_gap=PE_GAP,
                local=local,
                labels=labels,
                groups=groups,
                title=title,
                stitch=stitch,
                thermal=thermal,
                engine=engine,
                pairs=pairs,
            ),
            separators=(",", ":"),
        )
    )
