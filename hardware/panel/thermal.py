"""Steady temperatures in the closed box. Estimate: the heat transfer values carry about +-30 %.

Run: python3 thermal.py

Two sheets (mounting plate, rear wall) on a 5 mm grid, one node for the air in the box.
"""
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import splu

N = 0.005
NX, NY = 60, 80  # rear wall 300 x 400 mm; the plate is 250 x 350 mm in its middle
# x, y, side of the aluminium block, from the corner of the box
SPOT = (0.0709 + 0.025, 0.2534 + 0.025, 0.025)
R_BLOCK = 0.015 / (200 * 0.025 ** 2) + 0.05   # bar and paste
R_PAD = 0.0013 / (3.0 * 0.023 ** 2)           # 1.5 mm pad, 3 W/mK, on the 23 x 23 mm chip
R_CASE = 0.3                                  # junction to the top of the chip, assumed
BARS = [
    (0.025 + a, 0.025 + b, 0.025 + c, 0.025 + d)
    for a, b, c, d in ((0.005, 0.215, 0.135, 0.235), (0.005, 0.265, 0.135, 0.285))
]


def spread(painted=False, bars=False, fan=False, t=0.003, k=138.0):
    front = (7.0 if painted else 3.5) + (6.0 if fan else 0)  # plate to air: convection + radiation
    gap = 6.5 if painted else 2.8  # plate to rear wall through 15 mm of air
    inner = 5.5 if not fan else 7.5  # air to outside through the painted steel, 0.40 m2

    def n(i, j):
        return i * NY + j

    air, size = 2 * NX * NY, 2 * NX * NY + 1
    r, c, v = [], [], []

    def link(p, q, g):
        r.extend((p, p, q, q))
        c.extend((p, q, q, p))
        v.extend((g, -g, g, -g))

    def out(p, g):
        r.append(p)
        c.append(p)
        v.append(g)

    def on(i, j):
        return 5 <= i < 55 and 5 <= j < 75

    a, W, spot = N * N, NX * NY, []
    for i in range(NX):
        for j in range(NY):
            x, y = (i + .5) * N, (j + .5) * N
            for p, q in ((i + 1, j), (i, j + 1)):
                if p < NX and q < NY:
                    link(W + n(i, j), W + n(p, q), 50 * 0.0015)
                    if on(i, j) and on(p, q):
                        link(n(i, j), n(p, q), k * t)
            out(W + n(i, j), 5.0 * a)  # rear wall to outside, box on its lugs
            if not on(i, j):
                link(W + n(i, j), air, 5.0 * a)
                r.append(n(i, j))
                c.append(n(i, j))
                v.append(1.0)
                continue
            touch = bars and any(x0 < x < x1 and y0 < y < y1 for x0, y0, x1, y1 in BARS)
            # bars: 3 mm pad with 3 W/mK, paste
            link(
                n(i, j),
                W + n(i, j),
                (1 / (0.012 / 200 + 0.003 / 3.0 + 0.0003) if touch else gap) * a,
            )
            link(n(i, j), air, front * a)
            if abs(x - SPOT[0]) <= SPOT[2] / 2 and abs(y - SPOT[1]) <= SPOT[2] / 2:
                spot.append(n(i, j))
    out(air, 0.40 * inner)
    # the air node touches every other node, so it is eliminated by hand: that keeps the matrix
    # sparse and fast
    m = coo_matrix((v, (r, c)), (size, size)).tocsc()
    lu, col = splu(m[:air, :air]), m[:air, air].toarray().ravel()
    hot = np.zeros(air)
    hot[spot] = 1 / len(spot)
    x_hot, x_col = lu.solve(hot), lu.solve(col)
    s = m[air, air] - col @ x_col
    res = []
    for q_chip, q_air in ((1, 0), (0, 1)):  # rise per watt in the chip and per watt in the air
        ta = (q_air - q_chip * (col @ x_hot)) / s
        res.append((ta, (q_chip * x_hot - ta * x_col)[spot].mean()))
    return res


def solve(soc, rest, amb, **o):
    (a1, p1), (a2, p2) = spread(**o)
    air, peak = amb + soc * a1 + rest * a2, amb + soc * p1 + rest * p2
    return air, peak, peak + soc * (R_BLOCK + R_PAD + R_CASE)


if __name__ == "__main__":
    print("at 40 C outside; full load = 11 W chip + 12 W elsewhere, vision load = 6 + 9 W")
    for name, o in (
        ("bare plate", {}),
        ("painted plate", dict(painted=True)),
        ("painted + 2 bars", dict(painted=True, bars=True)),
        ("painted + 2 bars, 5 mm", dict(painted=True, bars=True, t=0.005)),
        ("painted + fan", dict(painted=True, fan=True)),
        ("painted + 2 bars + fan", dict(painted=True, bars=True, fan=True)),
        ("steel plate, painted", dict(painted=True, t=0.0015, k=50)),
    ):
        for load, soc, rest in (("full", 11, 12), ("vision", 6, 9)):
            air, block, chip = solve(soc, rest, 40, **o)
            print(
                f"{name:24} {load:6} air {air:.0f} C, under the block {block:.0f} C,"
                f" chip {chip:.0f} C -> 85 C reached at {40 + 85 - chip:.0f} C outside"
            )
