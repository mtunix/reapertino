"""Pictures and colours of the Step Sequencer, see features() in panels/build.py"""

import math
from parts import icons

PRE = "sq_"
W = (255, 255, 255)
HOLE = (0, 0, 0, 0)
ln, ring, dot, frame, curve = icons.ln, icons.ring, icons.dot, icons.frame, icons.curve


def tip(d, x, y, a, s=2.6):
    ln(d, icons.rot([(x - s, y - s), (x, y), (x - s, y + s)], a, x, y), W, 1.15)


def fwd(d):
    d.rect(0.5, 4, 11.5, 5, W)
    tip(d, 11.2, 4.5, 0, 3.2)


def rev(d):
    d.rect(1.5, 4, 12.5, 5, W)
    tip(d, 1.8, 4.5, 180, 3.2)


def ping(d):
    ln(d, [(1.6, 2.6), (11.4, 2.6)], W, 1.1)
    tip(d, 11.6, 2.6, 0, 2)
    ln(d, [(1.6, 7.4), (11.4, 7.4)], W, 1.1)
    tip(d, 1.4, 7.4, 180, 2)


def pend(d):
    ln(d, curve(lambda t: (6.5 + 5.2 * math.sin(t), 1.2 + 5.6 * math.cos(t)), -0.95, 0.95), W, 1.15)
    icons.head(d, 1, 2.2, 247, W, 2.6)
    icons.head(d, 12, 2.2, -67, W, 2.6)


def wander(d):
    ln(d, [(0.8, 6.8), (3.2, 2.4), (5.8, 6.8), (7.6, 4.5), (11, 4.5)], W, 1.1)
    tip(d, 12, 4.5, 0, 2.2)


def shuffle(d):
    for a, b in ((2.2, 7.8), (7.8, 2.2)):
        ln(
            d,
            [(0.8, a), (3.4, a)]
            + curve(
                lambda t: (3.4 + (1 - math.cos(t)) * 2.3, a + (b - a) * (1 - math.cos(t)) / 2),
                0,
                math.pi,
                14,
            )
            + [(8, b), (11.4, b)],
            W,
            1.1,
        )
        tip(d, 11.9, b, 0, 1.9)


def random(d):
    [dot(d, x, y, 1.05, W) for x, y in ((2, 7.6), (4.4, 2.4), (6.9, 5.6), (9, 1.8), (11, 7.2))]


def left(d):
    d.poly([(0, 5), (4, 2), (4, 8)], W)
    frame(d, 6, 0, 12, 10, W, 1.4, 1)


def right(d):
    d.poly([(12, 5), (8, 2), (8, 8)], W)
    frame(d, 0, 0, 6, 10, W, 1.4, 1)


def down(d):
    ln(d, [(1, 1), (5, 4.9), (9, 1)], W, 1.15)


def up(d):
    ln(d, [(1, 4.9), (5, 1), (9, 4.9)], W, 1.15)


def dice(d):
    frame(d, 0, 0, 12, 12, W, 2.4, 1)
    [dot(d, x, y, 1, W) for x, y in ((3.5, 3.5), (8.5, 3.5), (6, 6), (3.5, 8.5), (8.5, 8.5))]


def clear(d):
    frame(d, 0, 0, 12, 12, W, 2.4, 1)
    ln(d, [(3.8, 3.8), (8.2, 8.2)], W, 1.1)
    ln(d, [(8.2, 3.8), (3.8, 8.2)], W, 1.1)


def browser(d):
    d.rect(0, 0, 11, 1, W)
    d.rect(0, 0, 1, 9, W)
    frame(d, 3, 3, 14, 13, W, 1.6, 1)
    [d.rect(x, y, x + 2, y + 1, W) for x in (5, 8, 11) for y in (6, 9)]


def settings(d):
    [
        (d.rect(0, y, 12, y + 4.6, W, 2.3), dot(d, x, y + 2.3, 1.35, HOLE))
        for x, y in ((9.6, 0.4), (2.4, 6.6))
    ]


def _pal(d, x):
    d.oval(x, 0.7, x + 11.4, 11.6, None, W, 1.1)
    [
        dot(d, x + 5.7 + 3 * math.cos(a), 6 + 3 * math.sin(a), 0.8, W)
        for a in (math.pi * k / 4 for k in (4, 5, 6, 7, 8))
    ]
    d.rect(x + 4.4, 9.6, x + 7, 12.2, HOLE)


def midiin(d):
    _pal(d, 6.4)
    ln(d, [(1, 3.4), (3.8, 6.2), (1, 9)], W, 1.25)


def midiout(d):
    _pal(d, 0.4)
    ln(d, [(14.2, 3.4), (17, 6.2), (14.2, 9)], W, 1.25)


def mono(d):
    ln(d, [(1.2, 0.9), (5.8, 5.1)], W, 1.1)
    ln(d, [(5.8, 0.9), (1.2, 5.1)], W, 1.1)
    frame(d, 1, 7, 6, 13, W, 1.3, 1)


def live(d):
    ln(d, [(1, 4), (3.6, 6.5), (1, 9)], W, 1.25)
    ring(d, 11.6, 6.5, 5.6, W, 1.05)
    d.poly([(9.6, 3.4), (9.6, 9.6), (10.7, 9.6), (10.7, 3.4)], W)
    ln(
        d,
        [(10.2, 3.95), (12, 3.95)]
        + curve(lambda t: (12 + 1.35 * math.sin(t), 5.3 - 1.35 * math.cos(t)), 0, math.pi, 8)
        + [(10.2, 6.65)],
        W,
        1.05,
    )
    ln(d, [(12, 6.7), (13.5, 9.3)], W, 1.05)


def fit(d):
    d.rect(0, 0, 11, 1, W)
    d.rect(0, 12, 11, 13, W)
    d.rect(5, 3, 6, 10, W)
    tip(d, 5.5, 2.8, -90, 2)
    tip(d, 5.5, 10.2, 90, 2)


def tall(d):
    d.rect(3, 1, 4, 12, W)
    tip(d, 3.5, 1, -90, 2.3)
    tip(d, 3.5, 12, 90, 2.3)


def broad(d):
    d.rect(1, 3, 12, 4, W)
    tip(d, 1, 3.5, 180, 2.3)
    tip(d, 12, 3.5, 0, 2.3)


def narrow(d):
    frame(d, 0, 0, 9, 13, W, 1.8, 1)


def wide(d):
    frame(d, 0, 0, 15, 13, W, 1.8, 1)


def note(d):
    d.oval(0, 0, 20, 20, W)
    d.oval(6, 11.2, 10.6, 15, HOLE)
    d.rect(9.6, 4.6, 10.7, 13.4, HOLE)
    d.poly([(9.6, 4.6), (10.7, 4.6), (13.6, 8), (13.4, 9.8), (10.7, 7.6)], HOLE)


def auto(d):
    d.oval(0, 0, 20, 20, W)
    ln(d, [(4.6, 13.4), (8.2, 7.2), (12, 11.6), (15.4, 6.6)], HOLE, 1.4)
    [dot(d, x, y, 1.5, HOLE) for x, y in ((4.6, 13.4), (8.2, 7.2), (12, 11.6), (15.4, 6.6))]


def tie(d):
    d.poly([(0, 0), (5, 4.5), (0, 9)], W)


def tied(d):
    d.poly([(0, 5), (5, 0), (10, 5), (5, 10)], W)


def adds(d):
    ring(d, 6.5, 6.5, 5.8, W, 1.1)
    ln(d, [(3.8, 6.5), (9.2, 6.5)], W, 1.1)
    ln(d, [(6.5, 3.8), (6.5, 9.2)], W, 1.1)


def takes(d):
    d.oval(0.5, 0.5, 12.5, 12.5, W)
    ln(d, [(4.4, 4.4), (8.6, 8.6)], (38, 38, 38), 1.1)
    ln(d, [(8.6, 4.4), (4.4, 8.6)], (38, 38, 38), 1.1)


PICTURES = dict(
    fwd=(13, 9, fwd),
    rev=(13, 9, rev),
    ping=(13, 10, ping),
    pend=(13, 9, pend),
    wander=(13, 9, wander),
    shuffle=(13, 10, shuffle),
    random=(13, 9, random),
    left=(12, 10, left),
    right=(12, 10, right),
    down=(10, 6, down),
    up=(10, 6, up),
    dice=(12, 12, dice),
    clear=(12, 12, clear),
    browser=(14, 13, browser),
    settings=(12, 12, settings),
    midiin=(18, 12, midiin),
    midiout=(18, 12, midiout),
    mono=(7, 13, mono),
    live=(18, 13, live),
    fit=(11, 13, fit),
    tall=(7, 13, tall),
    broad=(13, 7, broad),
    narrow=(9, 13, narrow),
    wide=(15, 13, wide),
    note=(20, 20, note),
    auto=(20, 20, auto),
    tie=(5, 9, tie),
    tied=(10, 10, tied),
    add=(13, 13, adds),
    take=(13, 13, takes),
)


def colours(dark, L, p):
    """measured in Apple's pictures of Logic 13, and in a press picture of Logic 10.5 for the older look. r1 ...: colours of the rows"""
    rows = (
        [
            (219, 0, 169),
            (214, 119, 0),
            (0, 205, 203),
            (0, 205, 0),
            (121, 60, 214),
            (62, 118, 230),
            (188, 152, 0),
            (226, 62, 72),
        ]
        if dark
        else [
            (190, 13, 189),
            (188, 116, 18),
            (25, 187, 189),
            (32, 170, 62),
            (122, 84, 210),
            (58, 112, 200),
            (176, 150, 24),
            (206, 70, 70),
        ]
    )
    o = {f"r{i + 1}": c for i, c in enumerate(rows)}
    o.update(
        bar=(38, 38, 38) if dark else (66, 66, 66),
        line=(31, 31, 31) if dark else (42, 42, 42),
        btn=(54, 54, 54) if dark else (53, 53, 53),
        btn_line=(80, 80, 80) if dark else (80, 80, 80),
        btn2=(73, 73, 73) if dark else (62, 62, 62),
        dead=(46, 46, 46) if dark else (60, 60, 60),
        head=(38, 38, 38) if dark else (59, 59, 59),
        head_on=(64, 64, 64) if dark else (76, 76, 76),
        rowline=(54, 54, 54) if dark else (33, 33, 33),
        grid=(20, 20, 20) if dark else (18, 18, 18),
        grid_on=(32, 32, 32) if dark else (24, 24, 24),
        out=(28, 28, 28) if dark else (30, 30, 30),
        blue=(0, 104, 181) if dark else (63, 104, 150),
        green=(0, 126, 46) if dark else (44, 128, 66),
        red=(190, 40, 36) if dark else (180, 48, 42),
        amber=(200, 130, 0) if dark else (184, 122, 20),
        field=(28, 28, 28) if dark else (46, 46, 46),
        text=(228, 228, 228),
        dim=(150, 150, 150) if dark else (176, 176, 176),
        side=(38, 38, 38) if dark else (72, 72, 72),
        side_box=(58, 58, 58) if dark else (61, 61, 61),
        side_edge=(12, 12, 12) if dark else (40, 40, 40),
    )
    return o
