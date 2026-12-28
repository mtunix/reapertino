"""The track icons in track headers and mixer strips: as in Logic, a drawing in the track colour on the plain header.

A theme cannot tint pictures. So every picture is a mask in the colour of the background with the drawing cut out of it, and behind it lies a box in the track colour.
There is one set for each background. The pictures come from trackicons/build.py, drawn at the real size for 100, 150 and 200%.
Which track gets which one is found by scripts/reapertino_track_icons.lua. It writes the numbers of the symbols (their place in M.SYMBOLS of
scripts/reapertino_track_names.lua, 0 = none) into theme parameters: three tracks of eight bits in each, six for the symbol, one for "first track of a stack", one for "frozen".
trackidx, the number of the track, is known in WALTER, so decode() can look the number up. Tracks after the 264th show the sound wave."""

import importlib.util, os, re
from PIL import Image, ImageOps

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TRACKS, PER, BITS, KEYBITS = 264, 3, 8, 6
W, H = 28, 22  # size of a picture


def _load():
    s = importlib.util.spec_from_file_location("trackicons", ROOT + "/trackicons/build.py")
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


_draw = _load()
_art = {f.__name__: f for f in _draw.KEYS}
_t = open(ROOT + "/scripts/reapertino_track_names.lua", encoding="utf-8").read()
KEYS = re.findall(
    r'\{\s*"(\w+)",\s*"[^"]+",?\s*\}', _t[_t.index("M.SYMBOLS") : _t.index("M.GROUPS")]
)
assert set(KEYS) == set(_art) and len(KEYS) < (1 << KEYBITS) - 1, (
    "reapertino_track_names.lua and trackicons/build.py have different symbols"
)
ART = KEYS + ["stack"]  # one more: the tile of a stack without a symbol of its own
MIXER = _draw.MIXER  # these three have a larger tile in the mixer
_seen = {}


def ink(key, k, mixer=False):
    """the drawing alone, as a mask (L) of W x H at the scale k"""
    a, b = round(W * k), round(H * k)
    f = mixer and _draw.MIXER.get(key) or _art.get(key) or _draw.stack
    if (f, a) not in _seen:
        _seen[f, a] = _draw.mask(f, (a, b), k)
    return _seen[f, a]


def picture(key, bg, k, mixer=False):
    """the background colour with the drawing cut out"""
    m = ink(key, k, mixer)
    im = Image.new("RGBA", m.size, tuple(bg) + (255,))
    im.putalpha(ImageOps.invert(m))
    return im


def white(key, k, mixer=False):
    """the drawing in white, for the panels (tinted there)"""
    m = ink(key, k, mixer)
    im = Image.new("RGBA", m.size, (255, 255, 255, 0))
    im.putalpha(m)
    return im


def flat(key, k):
    """the drawing without a tile, a little smaller, black: for lists and for symbols on a tile of a panel"""
    a, b = round(W * k), round(H * k)
    im = Image.new("RGBA", (a, b), _draw.INK + (0,))
    if key in MIXER:
        r = round(3 * k)
        m = ImageOps.invert(ink(key, k, True)).crop((r, r, a - r, b - r - round(k)))
        m = m.point(lambda v: round(v * _draw.ALPHA / 255))
        im.putalpha(ImageOps.expand(m, (r, r, r, r + round(k))))
        return im
    s = round(18 * k)
    n = round(s * W / H)
    n -= (a - n) % 2
    im.paste(_draw.icon(_art[key], (n, s)), ((a - n) // 2, (b - s) // 2))
    return im


# Logic draws icons brighter than the regions: about this bright (0-255), measured on 32 tracks in
# Apple's pictures
MIN = 148
