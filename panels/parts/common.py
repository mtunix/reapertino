"""Pictures that more than one panel uses, see features() in panels/build.py. The colours for all
panels are in panels/colours.py."""

import math

from parts import icons
from parts.icons import dot, ln, ring

PRE = ""  # in front of the names
WHITE = (255, 255, 255)

# Icons of the control bar and the toolbars (theme/parts/icons.py), with the size that they have
# here. They get "i_" in front of their names
ICONS = {
    "stereo": 15,
    "mono": 15,
    "plus": 10,
    "trash": 13,
    "filter": 13,
    "speaker": 13,
    "wave": 13,
    "midiin": 13,
    "keys": 13,
    "fx": 13,
    "files": 13,
    "folder": 13,
    "lock": 11,
    "bounce": 12,
    "library": 14,
    "inspector": 14,
    "eye": 13,
    "info": 13,
}


def icon(name, size):
    return lambda pen: icons.draw(pen, name, 0, 0, WHITE, size)


def updown(pen):
    """a menu opens"""
    ln(pen, [(1.6, 5), (4.5, 2), (7.4, 5)], WHITE, 1.2)
    ln(pen, [(1.6, 8), (4.5, 11), (7.4, 8)], WHITE, 1.2)


def right(pen):
    """a section is closed"""
    ln(pen, [(1.3, 1.7), (5.7, 6), (1.3, 10.3)], WHITE, 1.7)


def down(pen):
    """a section is open"""
    ln(pen, [(1.7, 1.3), (6, 5.7), (10.3, 1.3)], WHITE, 1.7)


def check(pen):
    ln(pen, [(2.6, 6.4), (5, 8.8), (9.6, 3.2)], WHITE, 1.7)


def power(pen):
    pen.arc(2, 2.4, 11, 11.4, -60, 240, WHITE, 1.4)
    ln(pen, [(6.5, 1.4), (6.5, 6.2)], WHITE, 1.4)


def cross(pen):
    pen.oval(0, 0, 12, 12, (255, 255, 255, 90))
    ln(pen, [(3.7, 3.7), (8.3, 8.3)], (20, 20, 20), 1.4)
    ln(pen, [(8.3, 3.7), (3.7, 8.3)], (20, 20, 20), 1.4)


def lens(pen):
    ring(pen, 5, 5, 3.6, WHITE, 1.4)
    ln(pen, [(7.7, 7.7), (10.8, 10.8)], WHITE, 1.5)


def star(pen):
    points = []
    for i in range(10):
        radius = 5.9 if i % 2 == 0 else 2.6
        angle = i * math.pi / 5
        points.append((6.5 + radius * math.sin(angle), 6.9 - radius * math.cos(angle)))
    pen.poly(points, WHITE)


def dots(pen):
    for x in (2.5, 6.5, 10.5):
        dot(pen, x, 2.5, 1.25, WHITE)


# name: (width, height, drawing)
PICTURES = {
    **{"i_" + name: (size, size, icon(name, size)) for name, size in ICONS.items()},
    "updown": (9, 13, updown),
    "right": (7, 12, right),
    "down": (12, 7, down),
    "check": (12, 12, check),
    "power": (13, 13, power),
    "cross": (12, 12, cross),
    "lens": (12, 12, lens),
    "star": (13, 13, star),
    "dots": (13, 5, dots),
}
