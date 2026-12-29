"""Pictures and colours of the Flex panel, see features() in panels/build.py. Bars and buttons are
those of the Step Sequencer (parts/steps.py)."""

from kit import rgb
from parts.icons import head, ln

PRE = "fx_"  # in front of the names
WHITE = (255, 255, 255)
EDGE = (12, 12, 12)
PULLED = (160, 214, 198)
SQUEEZED = (96, 168, 250)


# ---------------- Pictures ----------------


def fit(pen):
    pen.rect(0, 1, 1, 10, WHITE, 0.5)
    pen.rect(16, 1, 17, 10, WHITE, 0.5)
    ln(pen, [(4, 5.5), (13, 5.5)], WHITE, 1.1)
    head(pen, 2.4, 5.5, 180, WHITE, 2.7)
    head(pen, 14.6, 5.5, 0, WHITE, 2.7)


def catch(pen):
    pen.rect(6.5, 2.6, 7.5, 13, WHITE, 0.5)
    pen.poly([(4.2, 0), (9.8, 0), (9.8, 1.6), (7, 4.6), (4.2, 1.6)], WHITE)
    ln(pen, [(10.2, 8.6), (14, 8.6)], WHITE, 1.1)
    head(pen, 15.6, 8.6, 0, WHITE, 2.5)
    ln(pen, [(0.8, 8.6), (3.8, 8.6)], WHITE, 1.1)


def quantize(pen):
    """hits that jump to their line"""
    pen.rect(3, 0, 4, 13, WHITE, 0.5)
    pen.rect(13, 0, 14, 13, WHITE, 0.5)
    ln(pen, [(10, 3.5), (7.4, 3.5)], WHITE, 1.1)
    head(pen, 5.4, 3.5, 180, WHITE, 2.4)
    ln(pen, [(7, 9.5), (9.6, 9.5)], WHITE, 1.1)
    head(pen, 11.6, 9.5, 0, WHITE, 2.4)


def small(pen):
    for i, h in enumerate((1.5, 3.4, 2, 4, 1.4)):
        pen.rect(2 * i, 4.5 - h, 2 * i + 1, 4.5 + h, WHITE, 0.5)


def large(pen):
    for i, h in enumerate((2, 4.5, 3)):
        pen.rect(4 * i, 4.5 - h, 4 * i + 1.4, 4.5 + h, WHITE, 0.5)


def _grip(pen, colour, edge):
    """the handle of a marker"""
    pen.poly([(0, 1.2), (1.2, 0), (7.8, 0), (9, 1.2), (9, 5.6), (4.5, 10), (0, 5.6)], edge)
    pen.poly([(1, 1.6), (1.6, 1), (7.4, 1), (8, 1.6), (8, 5.2), (4.5, 8.6), (1, 5.2)], colour)


def grip(pen):
    _grip(pen, (172, 172, 174), EDGE)


def grip_hand(pen):
    _grip(pen, (255, 176, 32), EDGE)


def grip_on(pen):
    _grip(pen, WHITE, (0, 122, 214))


def wave(pen):
    for i, h in enumerate((2, 5, 11, 7, 14, 9, 4, 8, 3, 1.6)):
        pen.rect(4 * i, 15 - h, 4 * i + 2, 15 + h, WHITE, 1)


def notes(pen):
    """four bars of different height, as in the Pitch view"""
    for x, y, width in ((0, 19, 10), (11, 11, 8), (20, 4, 13), (34, 13, 6)):
        pen.rect(x, y, x + width, y + 5, WHITE, 1)


def pulled(pen):
    ln(pen, [(3, 3.5), (5.4, 3.5)], PULLED, 1.2)
    ln(pen, [(9.6, 3.5), (12, 3.5)], PULLED, 1.2)
    head(pen, 1, 3.5, 180, PULLED, 2.6)
    head(pen, 14, 3.5, 0, PULLED, 2.6)


def squeezed(pen):
    ln(pen, [(0, 3.5), (3.4, 3.5)], SQUEEZED, 1.2)
    ln(pen, [(11.6, 3.5), (15, 3.5)], SQUEEZED, 1.2)
    head(pen, 5.8, 3.5, 0, SQUEEZED, 2.6)
    head(pen, 9.2, 3.5, 180, SQUEEZED, 2.6)


def before(pen):
    ln(pen, [(5, 1), (1.5, 5), (5, 9)], WHITE, 1.4)


def after(pen):
    ln(pen, [(1, 1), (4.5, 5), (1, 9)], WHITE, 1.4)


# name: (width, height, drawing)
PICTURES = {
    "notes": (40, 28, notes),
    "before": (6, 10, before),
    "next": (6, 10, after),
    "pulled": (15, 7, pulled),
    "squeezed": (15, 7, squeezed),
    "fit": (17, 11, fit),
    "catch": (16, 13, catch),
    "quantize": (17, 13, quantize),
    "small": (9, 9, small),
    "large": (10, 9, large),
    "grip": (9, 10, grip),
    "grip_hand": (9, 10, grip_hand),
    "grip_on": (9, 10, grip_on),
    "wave": (38, 30, wave),
}

# ---------------- Colours ----------------

# name: (Dark 13, Classic), see panels/colours.py
COLOURS = {
    "back": ("#141414", "#222222"),
    "lane": ("#1E1E1F", "#303030"),
    "ruler": ("#262626", "#3E3E3E"),
    "rail": ("#19191A", "#2A2A2A"),
    "foot": ("#19191A", "#2A2A2A"),
    "edge": ("#080808", "#161616"),
    # Lines of the grid: bar, beat, division
    "bar": ("#68686A", "#7C7C7C"),
    "beat": ("#464648", "#5A5A5A"),
    "div": ("#2F2F30", "#424242"),
    "number": ("#B2B2B4", "#CECECE"),
    # How far a hit is off: good, off, bad. hand: moved by hand
    "good": ("#969699", "#B8B8B8"),
    "off": "#FFB82E",
    "bad": "#FF5C48",
    "hand": "#FFB020",
    # A part that is pulled or squeezed: not the colours of the numbers, and different for
    # colour-blind eyes too
    "slow": "#A0D6C6",
    "quick": "#348CF0",
    # The rest
    "line": "#E2E2E4",
    "ghost": "#96969B",
    "pic": ("#1A1A1B", "#343434"),
    "pic_line": ("#5C5C5E", "#767676"),
}


def colours(dark, *_):
    """{name: (r, g, b)}, for tests/test_flex_panel.py"""
    pairs = {n: c if isinstance(c, tuple) else (c, c) for n, c in COLOURS.items()}
    return {
        name: rgb(in_dark if dark else in_classic) for name, (in_dark, in_classic) in pairs.items()
    }
