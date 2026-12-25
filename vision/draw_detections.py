#!/usr/bin/env python3
"""Detections of the trained model on eight test pictures -> detection_example.jpg.

detections.json holds [x0, y0, x1, y1, confidence] in pixels, read off the notebook output.
Green = there is a screw, red = there is none according to the labels of the dataset.
Run: python3 vision/draw_detections.py
"""
import json
import pathlib

import cv2
import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
SCALE, COLUMNS, GAP = 0.5, 4, 6
GREEN, RED = (90, 190, 40), (40, 40, 230)


def screws(name, w, h):
    """Centres of the labelled screws in pixels."""
    lines = (HERE / f"dataset/labels/test/{name}.txt").read_text().splitlines()
    return [(float(x) * w, float(y) * h) for _, x, y, *_ in map(str.split, lines)]


def draw(name, boxes):
    picture = cv2.imread(str(HERE / f"dataset/images/test/{name}.jpg"))
    h, w = picture.shape[:2]
    real = screws(name, w, h)
    out = cv2.resize(picture, None, fx=SCALE, fy=SCALE, interpolation=cv2.INTER_AREA)
    for *box, confidence in boxes:
        found = any(box[0] < x < box[2] and box[1] < y < box[3] for x, y in real)
        colour = GREEN if found else RED
        x0, y0, x1, y1 = (round(v * SCALE) for v in box)
        cv2.rectangle(out, (x0, y0), (x1, y1), colour, 2)
        text = f"screw {confidence:.2f}"
        (tw, th), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 0.42, 1)
        x = min(x0, out.shape[1] - tw - 4)
        cv2.rectangle(out, (x - 1, y0 - th - 6), (x + tw + 3, y0), colour, -1)
        cv2.putText(
            out, text, (x + 1, y0 - 4), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (255, 255, 255), 1,
            cv2.LINE_AA,
        )
    return cv2.copyMakeBorder(out, 0, GAP, 0, GAP, cv2.BORDER_CONSTANT, value=(255, 255, 255))


cells = [draw(*q) for q in json.loads((HERE / "detections.json").read_text()).items()]
rows = [np.hstack(cells[i:i + COLUMNS]) for i in range(0, len(cells), COLUMNS)]
sheet = np.vstack(rows)[:-GAP, :-GAP]
cv2.imwrite(str(HERE / "detection_example.jpg"), sheet, [cv2.IMWRITE_JPEG_QUALITY, 88])
print(f"{len(cells)} pictures, {sheet.shape[1]} x {sheet.shape[0]}")
