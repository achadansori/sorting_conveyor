"""Pictures of the FreeCAD models with smooth edges and without the white border."""
import FreeCAD as App
from PIL import Image, ImageChops


def hide_cube():
    """Take the navigation cube off the view.

    Call it before the first document is opened. FreeCAD does not save the setting, because the
    scripts end with os._exit.
    """
    App.ParamGet("User parameter:BaseApp/Preferences/View").SetBool("ShowNaviCube", False)


def save(view, path, size, margin=15):
    """Draw the view at twice the size, halve it and cut off the white border."""
    view.saveImage(str(path), 2 * size[0], 2 * size[1], "White")
    im = Image.open(path).convert("RGB").resize(size, Image.LANCZOS)
    x0, y0, x1, y1 = ImageChops.difference(im, Image.new("RGB", size, "white")).getbbox()
    im = im.crop(
        (
            max(0, x0 - margin), max(0, y0 - margin), min(size[0], x1 + margin),
            min(size[1], y1 + margin),
        )
    )
    im.quantize(256, dither=Image.Dither.NONE).save(path, optimize=True)
