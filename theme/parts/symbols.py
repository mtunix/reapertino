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
KEYS = re.findall(r'\{\s*"(\w+)",\s*"[^"]+",?\s*\}', _t[_t.index("M.SYMBOLS") : _t.index("M.GROUPS")])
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


def parameters():
    return "\n".join(
        f"define_parameter lgIcon{j} 'lgIcon{j}' 0 0 {(1 << PER * BITS) - 1}"
        for j in range(TRACKS // PER)
    )


def decode(master=False):
    """WALTER code: lg_key{0} = number of the picture of this track in ART, from 1; lg_first{0} = 1 for the first track in a stack; lg_frozen{0} = 1 for a frozen track"""
    if master:
        return f"set lg_key {ART.index('audio') + 1}"
    B = 8 * PER  # tracks in one list of eight parameters
    blocks = range(TRACKS // B)
    pick = lambda f: " ".join(f"trackidx<{B * (b + 1) + 1} {f(b)}" for b in blocks)
    bits = lambda s: " ".join(
        ("+ " if q < KEYBITS - 1 else "") + f"lg_kp{{0}}&{1 << BITS * s + q} {1 << q} 0"
        for q in range(KEYBITS)
    )
    slot = lambda f: " ".join(f"lg_ks{{0}}=={s} {f(s)}" for s in range(PER - 1)) + " " + f(PER - 1)
    return "\n".join(
        [
            "set lg_kl "
            + pick(lambda b: f"[{' '.join(f'lgIcon{8 * b + j}' for j in range(8))}]")
            + " [0]",
            "set lg_ko - trackidx " + pick(lambda b: B * b + 1) + " 0",
            "set lg_kp "
            + " ".join(f"lg_ko{{0}}<{PER * (j + 1)} lg_kl{{{j}}}" for j in range(8))
            + " 0",
            "set lg_ks - lg_ko "
            + " ".join(f"lg_ko{{0}}<{PER * (j + 1)} {PER * j}" for j in range(8))
            + " 0",
            "set lg_key " + slot(bits),
            *(
                f"set {n} " + slot(lambda s: f"lg_kp{{0}}&{1 << BITS * s + KEYBITS + i} 1 0")
                for i, n in enumerate(("lg_first", "lg_frozen"))
            ),
            f"set lg_key ?lg_key{{0}} . folderstate==1 {ART.index('stack') + 1} {ART.index('audio') + 1}",
        ]
    )


# Logic draws icons brighter than the regions: about this bright (0-255), measured on 32 tracks in
# Apple's pictures
MIN = 148


def tile_color(grey):
    """WALTER code: lg_tile = colour of the icon. A dark track colour is made stronger, four times at most and up to full strength, so it keeps its hue; only then
    white is mixed in"""
    rgb = "trackcolor_r trackcolor_g trackcolor_b"
    return f"""set lg_lum + + + * 0.299 trackcolor_r * 0.587 trackcolor_g * 0.114 trackcolor_b 0.01
set lg_max trackcolor_r>trackcolor_g trackcolor_r trackcolor_g
set lg_max lg_max{{0}}>trackcolor_b + lg_max 0.01 + trackcolor_b 0.01
set lg_gain / {MIN} lg_lum
set lg_max / 255 lg_max
set lg_gain lg_gain{{0}}>lg_max{{0}} lg_max .
set lg_gain lg_gain{{0}}>4 4 lg_gain{{0}}<1 1 .
set lg_lum * lg_gain lg_lum
set lg_mix lg_lum{{0}}<{MIN} / - {MIN} lg_lum - 255 lg_lum 0
set lg_tile ?trackcolor_valid + * - 1 lg_mix + * lg_gain [0 0 0 0 {rgb}] [0 0 0 0 0 0 0 255] * lg_mix [0 0 0 0 255 255 255 0] [0 0 0 0 {grey}]
set lg_tile + * lg_tile [1 1 1 1 1 1 1 0] [0 0 0 0 0 0 0 255]"""
