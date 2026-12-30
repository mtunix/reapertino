"""The track icons in track headers and mixer strips: as in Logic, a drawing in the track colour on the plain header.

A theme cannot tint pictures. So every picture is a mask in the colour of the background with the drawing cut out of it, and behind it
lies a box in the track colour (theme/rtconfig/4-track-icons.txt). There is one set of pictures for each background: track_icons()
in tcp.py writes them.

The drawings themselves are in trackicons/build.py, and they are drawn at the real size for 100, 125, 150 and 200 %. Which track gets which
one is found by scripts/reapertino_track_icons.lua. It gives the theme the number of the icon, its place in M.SYMBOLS of
scripts/reapertino_track_names.lua (0 = none). So the order there and the order here must be the same."""

import importlib.util
import os
import re

from kit import pixels
from PIL import Image, ImageOps

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
W, H = 28, 22  # size of a picture at 100 %
NUMBER_BITS = 6  # so many bits has the number of an icon in the theme's parameters

# Logic draws icons brighter than the regions: about this bright (0-255), measured on 32 tracks in Apple's pictures.
# The layout has the same number, the tests compare it with what is on the screen
MIN = 148


# ---------------- Which icons there are ----------------


def load_drawings():
    """trackicons/build.py as a module. There are several files with the name build.py, so a plain import could get a wrong one"""
    spec = importlib.util.spec_from_file_location("trackicons", ROOT + "/trackicons/build.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def names_in_script():
    """the names of the icons in the order of the script"""
    with open(ROOT + "/scripts/reapertino_track_names.lua", encoding="utf-8") as f:
        text = f.read()
    symbols = text[text.index("M.SYMBOLS") : text.index("M.GROUPS")]
    return re.findall(r'\{\s*"(\w+)",\s*"[^"]+",?\s*\}', symbols)


drawings = load_drawings()
draw_functions = {function.__name__: function for function in drawings.KEYS}
KEYS = names_in_script()
assert set(KEYS) == set(draw_functions) and len(KEYS) < (1 << NUMBER_BITS) - 1, (
    "reapertino_track_names.lua and trackicons/build.py have different symbols"
)
ART = KEYS + ["stack"]  # one more: the tile of a stack without a symbol of its own
MIXER = drawings.MIXER  # these three have a larger tile in the mixer


# ---------------- Pictures ----------------

masks = {}  # finished masks. Every background needs the same ones


def ink(key, scale, mixer=False):
    """the drawing alone, as a mask (mode L) of W x H units"""
    function = draw_functions.get(key) or drawings.stack
    if mixer:
        function = MIXER.get(key) or function
    size = pixels(W, scale), pixels(H, scale)
    if (function, size) not in masks:
        masks[function, size] = drawings.mask(function, size, scale)
    return masks[function, size]


def picture(key, background, scale, mixer=False):
    """for the theme: the colour of the background with the drawing cut out"""
    mask = ink(key, scale, mixer)
    image = Image.new("RGBA", mask.size, (*background, 255))
    image.putalpha(ImageOps.invert(mask))
    return image


def white(key, scale, mixer=False):
    """for the panels: the drawing in white, they tint it"""
    mask = ink(key, scale, mixer)
    image = Image.new("RGBA", mask.size, (255, 255, 255, 0))
    image.putalpha(mask)
    return image


def flat(key, scale):
    """for lists, and for symbols on a tile of a panel: the drawing without a tile, a little smaller, black"""
    if key in MIXER:
        return flat_from_tile(key, scale)
    width, height = round(W * scale), round(H * scale)
    icon_height = round(18 * scale)
    icon_width = round(icon_height * W / H)
    icon_width -= (width - icon_width) % 2  # so that it stands in the middle
    image = Image.new("RGBA", (width, height), (*drawings.INK, 0))
    image.paste(
        drawings.icon(draw_functions[key], (icon_width, icon_height)),
        ((width - icon_width) // 2, (height - icon_height) // 2),
    )
    return image


def flat_from_tile(key, scale):
    """The mixer has these icons only as a tile with the drawing cut out. Within its margin (3 units, 4 at the bottom) the tile is
    turned around, so the drawing remains"""
    width, height = round(W * scale), round(H * scale)
    margin = round(3 * scale)
    below = margin + round(scale)
    drawing = ImageOps.invert(ink(key, scale, mixer=True))
    drawing = drawing.crop((margin, margin, width - margin, height - below))
    drawing = drawing.point(lambda value: round(value * drawings.ALPHA / 255))
    image = Image.new("RGBA", (width, height), (*drawings.INK, 0))
    image.putalpha(ImageOps.expand(drawing, (margin, margin, margin, below)))
    return image
