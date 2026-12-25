"""Inspection of one item in a camera picture. Only OpenCV, no ROS.

Good item: light housing 80 x 60 mm, four dark screws in the corners and a straight blue label in
the middle. The item may lie anywhere in the picture and at any angle: it is cut out and turned
straight first, then measured in mm.
"""
from dataclasses import dataclass

import cv2
import numpy as np

ITEM = (80, 60)                 # mm
SCREWS = [(x, y) for x in (8, 72) for y in (8, 52)]  # mm from the corner of the item
LABEL_AREA = 36 * 20            # mm2
LABEL_HUE = (100, 125)          # blue, OpenCV scale 0 - 179
MAX_TILT = 6.0                  # degrees between label and housing
MAX_SCRATCH = 8.0               # mm2 of dark spots on the housing
PX = 6                          # pixels per mm in the straightened picture

GREEN, RED = (80, 220, 60), (50, 50, 240)


@dataclass
class Inspection:
    ok: bool
    defects: list
    picture: np.ndarray         # copy of the camera picture with the findings drawn on it


def find_item(bgr):
    """Corners of the item, or None.

    Order: top left, top right, bottom right, bottom left, with a long side on top.
    """
    grey = cv2.GaussianBlur(cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY), (5, 5), 0)
    _, mask = cv2.threshold(grey, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    h, w = grey.shape
    best = None
    for c in cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0]:
        x, y, bw, bh = cv2.boundingRect(c)
        if x <= 0 or y <= 0 or x + bw >= w or y + bh >= h:
            continue  # belt frame, or an item that is only partly in the picture
        rect = cv2.minAreaRect(c)
        long_, short = max(rect[1]), min(rect[1])
        if (
            short < 0.1 * h
            or not 1.2 < long_ / short < 1.5
            or cv2.contourArea(c) < 0.9 * long_ * short
        ):
            continue
        if best is None or long_ > max(best[1]):
            best = rect
    if best is None:
        return None
    p = cv2.boxPoints(best)
    if np.linalg.norm(p[1] - p[0]) < np.linalg.norm(p[2] - p[1]):
        p = np.roll(p, -1, axis=0)  # start with a long side
    if p[0][0] > p[1][0]:
        p = np.roll(p, 2, axis=0)   # left to right
    return p.astype(np.float32)


def inspect(bgr):
    out = bgr.copy()
    k = bgr.shape[1] / 800      # size of lines and letters

    def write(text, size, y, colour):
        for c, thick in (((0, 0, 0), 6), (colour, 2)):
            cv2.putText(
                out, text, (round(20 * k), round(y * k)), cv2.FONT_HERSHEY_DUPLEX, size * k, c,
                round(thick * k), cv2.LINE_AA,
            )

    corners = find_item(bgr)
    if corners is None:
        write("NG", 1.8, 80, RED)
        return Inspection(False, ["no item found"], out)

    w, h = ITEM[0] * PX, ITEM[1] * PX
    # corner order of boxPoints is clockwise on the screen, so this never mirrors the item
    to_flat = cv2.getPerspectiveTransform(corners, np.float32([[0, 0], [w, 0], [w, h], [0, h]]))
    to_picture = np.linalg.inv(to_flat)
    flat = cv2.warpPerspective(bgr, to_flat, (w, h))
    grey = cv2.cvtColor(flat, cv2.COLOR_BGR2GRAY)
    hue, sat, _ = cv2.split(cv2.cvtColor(flat, cv2.COLOR_BGR2HSV))
    dark = (grey < 0.6 * np.median(grey)).astype(np.uint8)
    defects, marks = [], []

    def draw(points, colour):
        q = cv2.perspectiveTransform(np.float32(points).reshape(-1, 1, 2), to_picture)
        marks.append((np.int32(np.round(q)), colour))

    # four screws
    rest = dark.copy()
    missing = 0
    for x, y in SCREWS:
        spot = np.zeros_like(dark)
        cv2.circle(spot, (x * PX, y * PX), 3 * PX, 1, -1)
        there = dark[spot == 1].mean() > 0.6
        missing += not there
        cv2.circle(rest, (x * PX, y * PX), 7 * PX, 0, -1)
        draw(
            [
                (x * PX + 6 * PX * np.cos(a), y * PX + 6 * PX * np.sin(a))
                for a in np.linspace(0, 6.28, 24)
            ],
            GREEN if there else RED,
        )
    if missing:
        defects.append("missing screw")

    # label: there, blue, straight
    coloured = (sat > 90).astype(np.uint8)
    contours = cv2.findContours(coloured, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0]
    label = max(contours, key=cv2.contourArea, default=None)
    if label is None or cv2.contourArea(label) < 0.5 * LABEL_AREA * PX * PX:
        defects.append("missing label")
    else:
        inside = np.zeros_like(dark)
        cv2.drawContours(inside, [label], -1, 1, -1)
        cv2.drawContours(rest, [label], -1, 0, 2 * PX)  # the edge of the label is not a scratch
        rest[inside == 1] = 0
        box = cv2.boxPoints(cv2.minAreaRect(label))
        sides = [box[1] - box[0], box[2] - box[1]]
        dx, dy = max(sides, key=np.linalg.norm)
        tilt = (np.degrees(np.arctan2(dy, dx)) + 90) % 180 - 90
        right_colour = LABEL_HUE[0] <= np.median(hue[inside == 1]) <= LABEL_HUE[1]
        if not right_colour:
            defects.append("wrong label")
        if abs(tilt) > MAX_TILT:
            defects.append("tilted label")
        draw(box, GREEN if right_colour and abs(tilt) <= MAX_TILT else RED)

    # anything else that is dark, apart from the rim of the housing
    rim = int(2.5 * PX)
    rest[:rim], rest[-rim:], rest[:, :rim], rest[:, -rim:] = 0, 0, 0, 0
    if rest.sum() / PX ** 2 > MAX_SCRATCH:
        defects.append("scratch")
        for c in cv2.findContours(
            cv2.dilate(rest, np.ones((9, 9), np.uint8)), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
        )[0]:
            draw(cv2.boxPoints(cv2.minAreaRect(c)), RED)

    colour = RED if defects else GREEN
    cv2.polylines(out, [np.int32(np.round(corners))], True, colour, round(3 * k), cv2.LINE_AA)
    for q, c in marks:
        cv2.polylines(out, [q], True, c, round(2 * k), cv2.LINE_AA)
    write("NG" if defects else "OK", 1.8, 80, colour)
    write(", ".join(defects), 0.9, 120, colour)
    return Inspection(not defects, defects, out)
