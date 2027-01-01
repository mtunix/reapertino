"""Pictures and colours of the Step Sequencer, see features() in panels/build.py"""

import math

from parts.icons import curve, dot, frame, head, ln, ring, rot

PRE = "sq_"  # in front of the names
WHITE = (255, 255, 255)
HOLE = (0, 0, 0, 0)  # takes away what is there


# ---------------- Pictures ----------------


def tip(pen, x, y, angle, size=2.6):
    """the open head of an arrow"""
    ln(pen, rot([(x - size, y - size), (x, y), (x - size, y + size)], angle, x, y), WHITE, 1.15)


def fwd(pen):
    pen.rect(0.5, 4, 11.5, 5, WHITE)
    tip(pen, 11.2, 4.5, 0, 3.2)


def rev(pen):
    pen.rect(1.5, 4, 12.5, 5, WHITE)
    tip(pen, 1.8, 4.5, 180, 3.2)


def ping(pen):
    ln(pen, [(1.6, 2.6), (11.4, 2.6)], WHITE, 1.1)
    tip(pen, 11.6, 2.6, 0, 2)
    ln(pen, [(1.6, 7.4), (11.4, 7.4)], WHITE, 1.1)
    tip(pen, 1.4, 7.4, 180, 2)


def pend(pen):
    ln(
        pen,
        curve(lambda t: (6.5 + 5.2 * math.sin(t), 1.2 + 5.6 * math.cos(t)), -0.95, 0.95),
        WHITE,
        1.15,
    )
    head(pen, 1, 2.2, 247, WHITE, 2.6)
    head(pen, 12, 2.2, -67, WHITE, 2.6)


def wander(pen):
    ln(pen, [(0.8, 6.8), (3.2, 2.4), (5.8, 6.8), (7.6, 4.5), (11, 4.5)], WHITE, 1.1)
    tip(pen, 12, 4.5, 0, 2.2)


def shuffle(pen):
    for a, b in ((2.2, 7.8), (7.8, 2.2)):
        ln(
            pen,
            [(0.8, a), (3.4, a)]
            + curve(
                lambda t: (3.4 + (1 - math.cos(t)) * 2.3, a + (b - a) * (1 - math.cos(t)) / 2),
                0,
                math.pi,
                14,
            )
            + [(8, b), (11.4, b)],
            WHITE,
            1.1,
        )
        tip(pen, 11.9, b, 0, 1.9)


def random(pen):
    for x, y in ((2, 7.6), (4.4, 2.4), (6.9, 5.6), (9, 1.8), (11, 7.2)):
        dot(pen, x, y, 1.05, WHITE)


def left(pen):
    pen.poly([(0, 5), (4, 2), (4, 8)], WHITE)
    frame(pen, 6, 0, 12, 10, WHITE, 1.4, 1)


def right(pen):
    pen.poly([(12, 5), (8, 2), (8, 8)], WHITE)
    frame(pen, 0, 0, 6, 10, WHITE, 1.4, 1)


def down(pen):
    ln(pen, [(1, 1), (5, 4.9), (9, 1)], WHITE, 1.15)


def up(pen):
    ln(pen, [(1, 4.9), (5, 1), (9, 4.9)], WHITE, 1.15)


def dice(pen):
    frame(pen, 0, 0, 12, 12, WHITE, 2.4, 1)
    for x, y in ((3.5, 3.5), (8.5, 3.5), (6, 6), (3.5, 8.5), (8.5, 8.5)):
        dot(pen, x, y, 1, WHITE)


def clear(pen):
    frame(pen, 0, 0, 12, 12, WHITE, 2.4, 1)
    ln(pen, [(3.8, 3.8), (8.2, 8.2)], WHITE, 1.1)
    ln(pen, [(8.2, 3.8), (3.8, 8.2)], WHITE, 1.1)


def browser(pen):
    pen.rect(0, 0, 11, 1, WHITE)
    pen.rect(0, 0, 1, 9, WHITE)
    frame(pen, 3, 3, 14, 13, WHITE, 1.6, 1)
    for x in (5, 8, 11):
        for y in (6, 9):
            pen.rect(x, y, x + 2, y + 1, WHITE)


def settings(pen):
    for x, y in ((9.6, 0.4), (2.4, 6.6)):
        pen.rect(0, y, 12, y + 4.6, WHITE, 2.3)
        dot(pen, x, y + 2.3, 1.35, HOLE)


def _socket(pen, x):
    """of a MIDI cable"""
    pen.oval(x, 0.7, x + 11.4, 11.6, None, WHITE, 1.1)
    for a in (math.pi * k / 4 for k in (4, 5, 6, 7, 8)):
        dot(pen, x + 5.7 + 3 * math.cos(a), 6 + 3 * math.sin(a), 0.8, WHITE)
    pen.rect(x + 4.4, 9.6, x + 7, 12.2, HOLE)


def midiin(pen):
    _socket(pen, 6.4)
    ln(pen, [(1, 3.4), (3.8, 6.2), (1, 9)], WHITE, 1.25)


def midiout(pen):
    _socket(pen, 0.4)
    ln(pen, [(14.2, 3.4), (17, 6.2), (14.2, 9)], WHITE, 1.25)


def mono(pen):
    ln(pen, [(1.2, 0.9), (5.8, 5.1)], WHITE, 1.1)
    ln(pen, [(5.8, 0.9), (1.2, 5.1)], WHITE, 1.1)
    frame(pen, 1, 7, 6, 13, WHITE, 1.3, 1)


def live(pen):
    ln(pen, [(1, 4), (3.6, 6.5), (1, 9)], WHITE, 1.25)
    ring(pen, 11.6, 6.5, 5.6, WHITE, 1.05)
    pen.poly([(9.6, 3.4), (9.6, 9.6), (10.7, 9.6), (10.7, 3.4)], WHITE)
    ln(
        pen,
        [(10.2, 3.95), (12, 3.95)]
        + curve(lambda t: (12 + 1.35 * math.sin(t), 5.3 - 1.35 * math.cos(t)), 0, math.pi, 8)
        + [(10.2, 6.65)],
        WHITE,
        1.05,
    )
    ln(pen, [(12, 6.7), (13.5, 9.3)], WHITE, 1.05)


def fit(pen):
    pen.rect(0, 0, 11, 1, WHITE)
    pen.rect(0, 12, 11, 13, WHITE)
    pen.rect(5, 3, 6, 10, WHITE)
    tip(pen, 5.5, 2.8, -90, 2)
    tip(pen, 5.5, 10.2, 90, 2)


def tall(pen):
    pen.rect(3, 1, 4, 12, WHITE)
    tip(pen, 3.5, 1, -90, 2.3)
    tip(pen, 3.5, 12, 90, 2.3)


def broad(pen):
    pen.rect(1, 3, 12, 4, WHITE)
    tip(pen, 1, 3.5, 180, 2.3)
    tip(pen, 12, 3.5, 0, 2.3)


def narrow(pen):
    frame(pen, 0, 0, 9, 13, WHITE, 1.8, 1)


def wide(pen):
    frame(pen, 0, 0, 15, 13, WHITE, 1.8, 1)


def note(pen):
    pen.oval(0, 0, 20, 20, WHITE)
    pen.oval(6, 11.2, 10.6, 15, HOLE)
    pen.rect(9.6, 4.6, 10.7, 13.4, HOLE)
    pen.poly([(9.6, 4.6), (10.7, 4.6), (13.6, 8), (13.4, 9.8), (10.7, 7.6)], HOLE)


def auto(pen):
    pen.oval(0, 0, 20, 20, WHITE)
    ln(pen, [(4.6, 13.4), (8.2, 7.2), (12, 11.6), (15.4, 6.6)], HOLE, 1.4)
    for x, y in ((4.6, 13.4), (8.2, 7.2), (12, 11.6), (15.4, 6.6)):
        dot(pen, x, y, 1.5, HOLE)


def tie(pen):
    pen.poly([(0, 0), (5, 4.5), (0, 9)], WHITE)


def tied(pen):
    pen.poly([(0, 5), (5, 0), (10, 5), (5, 10)], WHITE)


def adds(pen):
    ring(pen, 6.5, 6.5, 5.8, WHITE, 1.1)
    ln(pen, [(3.8, 6.5), (9.2, 6.5)], WHITE, 1.1)
    ln(pen, [(6.5, 3.8), (6.5, 9.2)], WHITE, 1.1)


def takes(pen):
    pen.oval(0.5, 0.5, 12.5, 12.5, WHITE)
    ln(pen, [(4.4, 4.4), (8.6, 8.6)], (38, 38, 38), 1.1)
    ln(pen, [(8.6, 4.4), (4.4, 8.6)], (38, 38, 38), 1.1)


# name: (width, height, drawing)
PICTURES = {
    "fwd": (13, 9, fwd),
    "rev": (13, 9, rev),
    "ping": (13, 10, ping),
    "pend": (13, 9, pend),
    "wander": (13, 9, wander),
    "shuffle": (13, 10, shuffle),
    "random": (13, 9, random),
    "left": (12, 10, left),
    "right": (12, 10, right),
    "down": (10, 6, down),
    "up": (10, 6, up),
    "dice": (12, 12, dice),
    "clear": (12, 12, clear),
    "browser": (14, 13, browser),
    "settings": (12, 12, settings),
    "midiin": (18, 12, midiin),
    "midiout": (18, 12, midiout),
    "mono": (7, 13, mono),
    "live": (18, 13, live),
    "fit": (11, 13, fit),
    "tall": (7, 13, tall),
    "broad": (13, 7, broad),
    "narrow": (9, 13, narrow),
    "wide": (15, 13, wide),
    "note": (20, 20, note),
    "auto": (20, 20, auto),
    "tie": (5, 9, tie),
    "tied": (10, 10, tied),
    "add": (13, 13, adds),
    "take": (13, 13, takes),
}

# ---------------- Colours ----------------

# name: (Dark 13, Classic), see panels/colours.py
COLOURS = {
    # Measured in Apple's pictures of Logic 13, and in a press picture of Logic 10.5 for the older
    # look The rows of the pattern
    "r1": ("#DB00A9", "#BE0DBD"),
    "r2": ("#D67700", "#BC7412"),
    "r3": ("#00CDCB", "#19BBBD"),
    "r4": ("#00CD00", "#20AA3E"),
    "r5": ("#793CD6", "#7A54D2"),
    "r6": ("#3E76E6", "#3A70C8"),
    "r7": ("#BC9800", "#B09618"),
    "r8": ("#E23E48", "#CE4646"),
    # The bar above, its buttons (btn2: switched on or pressed, dead: does nothing now)
    "bar": ("#262626", "#424242"),
    "line": ("#1F1F1F", "#2A2A2A"),
    "btn": ("#363636", "#353535"),
    "btn_line": "#505050",
    "btn2": ("#494949", "#3E3E3E"),
    "dead": ("#2E2E2E", "#3C3C3C"),
    # The rows. grid: behind the steps
    "head": ("#262626", "#3B3B3B"),
    "head_on": ("#404040", "#4C4C4C"),
    "rowline": ("#363636", "#212121"),
    "grid": ("#141414", "#121212"),
    "grid_on": ("#202020", "#181818"),
    "out": ("#1C1C1C", "#1E1E1E"),
    # Buttons that are switched on
    "blue": ("#0068B5", "#346EB6"),
    "green": ("#007E2E", "#2C8042"),
    "red": ("#BE2824", "#B4302A"),
    "amber": ("#C88200", "#B87A14"),
    "field": ("#1C1C1C", "#2E2E2E"),
    "text": "#E4E4E4",
    "dim": ("#969696", "#B0B0B0"),
    # The part at the side
    "side": ("#262626", "#484848"),
    "side_box": ("#3A3A3A", "#3D3D3D"),
    "side_edge": ("#0C0C0C", "#282828"),
}
