"""The inspection against camera pictures from the simulation.

The file name says what is wrong with the item.
"""
from pathlib import Path

import cv2
import numpy as np
import pytest

from openplc_control.inspector import inspect

PICTURES = Path(__file__).parent / "pictures"
EXPECTED = {
    "ok": [],
    "missing_screw": ["missing screw"],
    "wrong_label": ["wrong label"],
    "tilted_label": ["tilted label"],
    "scratch": ["scratch"],
    "empty_belt": ["no item found"],
}
LIGHT = {"normal": 1.0, "dark": 0.55, "bright": 1.25}


def picture(name):
    image = cv2.imread(str(PICTURES / f"{name}.png"))
    assert image is not None, name
    return image


@pytest.mark.parametrize("light", LIGHT)
@pytest.mark.parametrize("name", EXPECTED)
def test_findings(name, light):
    result = inspect(np.clip(picture(name) * LIGHT[light], 0, 255).astype(np.uint8))
    assert list(result.defects) == EXPECTED[name]
    assert result.ok == (name == "ok")


def test_missing_label():
    image = picture("ok")
    blue = image[:, :, 0].astype(int) - image[:, :, 2] > 40
    body_colour = np.median(image[image.min(axis=2) > 180], axis=0)
    image[cv2.dilate(blue.astype(np.uint8), np.ones((5, 5))) > 0] = body_colour
    assert "missing label" in inspect(image).defects


def test_input_picture_is_not_changed():
    image = picture("scratch")
    before = image.copy()
    inspect(image)
    assert (image == before).all()
