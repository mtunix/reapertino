"""Pictures of the library, after those of Logic's browser, see features() in panels/build.py. Its
colours are in panels/colours.py."""

import math

from parts.icons import bez, curve, dot, frame, ln, ring, rot

PRE = "b_"  # in front of the names
WHITE = (255, 255, 255)
HOLE = (0, 0, 0, 0)  # takes away what is there
# The tiles
TILE = (50, 50, 50)
GREEN = (100, 216, 77)
BLUE = (58, 132, 250)
ORANGE = (236, 176, 64)


def grid(pen):
    for x in (0, 5):
        for y in (0, 5):
            frame(pen, x, y, x + 4, y + 4, WHITE, 1, 1)


def wave(pen):
    for i, h in enumerate((1.5, 3.5, 5.5, 2.5, 4.5, 1.5)):
        pen.rect(2 * i, 5.5 - h, 2 * i + 1, 5.5 + h, WHITE, 0.5)


def keys(pen):
    pen.rect(0, 0, 11, 10, WHITE, 1.7)
    for x in (2, 5, 8):
        pen.rect(x, 0, x + 1, 6, HOLE)
        pen.rect(x + 0.25, 6, x + 0.75, 10, HOLE)


def knob(pen):
    pen.oval(0.2, 0.2, 10.8, 10.8, WHITE)
    pen.rect(4.95, 1.1, 6.05, 4.6, HOLE, 0.5)


def folder(pen):
    ln(
        pen,
        [
            (0.8, 8.5),
            (0.5, 8.2),
            (0.5, 0.8),
            (0.8, 0.5),
            (4, 0.5),
            (5.2, 1.5),
            (10.9, 1.5),
            (11.5, 2.1),
            (11.5, 8.2),
            (11.2, 8.5),
            (0.8, 8.5),
        ],
        WHITE,
        1,
    )
    pen.rect(2, 3, 10, 4, WHITE)


def link(pen):
    """two rings of a chain, each a long round box turned by 45 degrees, open where the other one
    goes over it"""
    for x, y, gap_start, gap_end in ((8.5, 4.5, 100, 175), (4.5, 8.5, -80, -5)):
        points = []
        for angle in range(gap_end, gap_start + 361, 5):
            t = math.radians(angle)
            side = 1.5 * math.copysign(1, math.cos(t))
            points.append((x + side + 2.7 * math.cos(t), y + 2.7 * math.sin(t)))
        ln(pen, rot(points, -45, x, y), WHITE, 1.15)


def replace(pen):
    ln(
        pen,
        [(11.6, 2.7), (12.4, 3.4), (12.4, 9.6), (11.7, 10.4), (4, 10.4), (3.3, 9.7), (3.3, 9.2)],
        WHITE,
        1.1,
    )
    pen.rect(0, 0, 10.4, 8.2, WHITE, 1.6)
    ln(pen, [(2.6, 4.1), (7.4, 4.1)], HOLE, 1.05)
    ln(pen, [(5.6, 2.2), (7.6, 4.1), (5.6, 6)], HOLE, 1.05)


def filter(pen):
    for a, y in ((0, 0), (1.5, 3), (3, 6)):
        pen.rect(a, y, 11 - a, y + 1, WHITE, 0.5)


def heart(pen):
    pen.poly(
        bez((5.5, 9.8), (1.2, 6.6), (-1.2, 3.4), (1.1, 1.2))
        + bez((1.1, 1.2), (2.6, -0.2), (4.6, 0.4), (5.5, 2.1))
        + bez((5.5, 2.1), (6.4, 0.4), (8.4, -0.2), (9.9, 1.2))
        + bez((9.9, 1.2), (12.2, 3.4), (9.8, 6.6), (5.5, 9.8)),
        WHITE,
    )


def hollow(pen):
    ln(
        pen,
        bez((5.5, 9.2), (1.6, 6.3), (-0.4, 3.5), (1.4, 1.6))
        + bez((1.4, 1.6), (2.8, 0.3), (4.6, 0.8), (5.5, 2.6))
        + bez((5.5, 2.6), (6.4, 0.8), (8.2, 0.3), (9.6, 1.6))
        + bez((9.6, 1.6), (11.4, 3.5), (9.4, 6.3), (5.5, 9.2)),
        WHITE,
        1,
    )


def person(pen):
    dot(pen, 4.5, 2.3, 2.2, WHITE)
    pen.poly(
        bez((0, 9), (0, 6), (2, 5.1), (4.5, 5.1)) + bez((4.5, 5.1), (7, 5.1), (9, 6), (9, 9)), WHITE
    )


def chev(pen):
    ln(pen, [(0.6, 0.6), (4, 3.9), (7.4, 0.6)], WHITE, 1.1)


def more(pen):
    ln(pen, [(0.8, 0.8), (4.2, 4), (0.8, 7.2)], WHITE, 1.1)


def lens(pen):
    ring(pen, 4.2, 4.2, 3.7, WHITE, 1)
    ln(pen, [(7, 7), (10, 10)], WHITE, 1.15)


def plus(pen):
    pen.rect(4, 0, 5, 9, WHITE, 0.5)
    pen.rect(0, 4, 9, 5, WHITE, 0.5)


def dots(pen):
    for x in (1.5, 5.5, 9.5):
        dot(pen, x, 1.5, 1.2, WHITE)


def options(pen):
    ring(pen, 6, 6, 5.2, WHITE, 1)
    for x in (3.5, 6, 8.5):
        dot(pen, x, 6, 0.85, WHITE)


def revert(pen):
    ln(
        pen,
        [(2.2, 3.6), (7.4, 3.6)]
        + curve(
            lambda t: (7.4 + 3.1 * math.cos(t), 6.7 + 3.1 * math.sin(t)),
            -math.pi / 2,
            math.pi / 2,
            16,
        )
        + [(3.6, 9.8)],
        WHITE,
        1.15,
    )
    ln(pen, [(3.7, 0.9), (1, 3.6), (3.7, 6.3)], WHITE, 1.15)


def save(pen):
    ln(
        pen,
        [
            (3.4, 4.4),
            (1.4, 4.4),
            (0.8, 5),
            (0.8, 10.4),
            (1.4, 11),
            (9.6, 11),
            (10.2, 10.4),
            (10.2, 5),
            (9.6, 4.4),
            (7.6, 4.4),
        ],
        WHITE,
        1.1,
    )
    ln(pen, [(5.5, 0.8), (5.5, 7.6)], WHITE, 1.1)
    ln(pen, [(3.4, 5.6), (5.5, 7.7), (7.6, 5.6)], WHITE, 1.1)


def cross(pen):
    pen.oval(0, 0, 11, 11, WHITE)
    ln(pen, [(3.6, 3.6), (7.4, 7.4)], HOLE, 1.1)
    ln(pen, [(7.4, 3.6), (3.6, 7.4)], HOLE, 1.1)


def close(pen):
    ln(pen, [(0.8, 0.8), (7.2, 7.2)], WHITE, 1.15)
    ln(pen, [(7.2, 0.8), (0.8, 7.2)], WHITE, 1.15)


def _tile(pen):
    pen.rect(0, 0, 13, 13, TILE, 3.4)


def tile_sound(pen):
    _tile(pen)
    pen.rect(3, 3, 10, 10, GREEN, 1)
    for x in (4, 6, 8):
        pen.rect(x, 3, x + 1, 7.4, TILE)
        pen.rect(x + 0.4, 7, x + 0.6, 10, TILE)


def tile_fx(pen):
    _tile(pen)
    pen.oval(2.3, 2.3, 10.7, 10.7, BLUE)
    pen.rect(6, 2.6, 7, 6, (50, 60, 78))


def tile_set(pen):
    _tile(pen)
    for x, y in ((8, 3), (5, 6), (8, 9)):
        pen.rect(3, y, 10, y + 1, ORANGE, 0.5)
        dot(pen, x, y + 0.5, 1.5, ORANGE)
        dot(pen, x, y + 0.5, 0.6, TILE)


# name: (width, height, drawing)
PICTURES = {
    "grid": (9, 9, grid),
    "wave": (11, 11, wave),
    "keys": (11, 10, keys),
    "knob": (11, 11, knob),
    "folder": (12, 9, folder),
    "link": (13, 13, link),
    "replace": (13, 11, replace),
    "filter": (11, 7, filter),
    "heart": (11, 10, heart),
    "hollow": (11, 10, hollow),
    "person": (9, 9, person),
    "chev": (8, 5, chev),
    "more": (5, 8, more),
    "lens": (11, 11, lens),
    "plus": (9, 9, plus),
    "dots": (11, 3, dots),
    "options": (12, 12, options),
    "revert": (11, 11, revert),
    "save": (11, 12, save),
    "cross": (11, 11, cross),
    "close": (8, 8, close),
    "tile_sound": (13, 13, tile_sound),
    "tile_fx": (13, 13, tile_fx),
    "tile_set": (13, 13, tile_set),
}
