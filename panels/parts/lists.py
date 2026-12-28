"""Pictures and colours of the list editors, see features() in panels/build.py"""

import math

from parts.icons import curve, ln

PRE = "le_"  # in front of the names
WHITE = (255, 255, 255)


# ---------------- Pictures ----------------


def up(pen):  # one level up: an arrow that comes from the right
    ln(
        pen,
        [(5.5, 1.2), (5.5, 9)]
        + curve(lambda t: (7.5 + 2 * math.cos(t), 9 + 2 * math.sin(t)), math.pi, math.pi / 2, 10)
        + [(9.6, 11)],
        WHITE,
        1.15,
    )
    ln(pen, [(2.2, 4.4), (5.5, 1.1), (8.8, 4.4)], WHITE, 1.15)


def catch(pen):  # the list follows the playhead
    pen.poly([(5, 0), (10, 0), (10, 2.6), (7.9, 4.6), (7.1, 4.6), (5, 2.6)], WHITE)
    pen.rect(7, 4, 8, 12, WHITE)
    ln(pen, [(1, 5), (3.6, 7.6), (1, 10.2)], WHITE, 1.1)
    ln(pen, [(14, 5), (11.4, 7.6), (14, 10.2)], WHITE, 1.1)


def note(pen):
    pen.rect(5.9, 0, 6.9, 8.6, WHITE)
    pen.oval(1.7, 6.6, 6.9, 10.6, WHITE)


def ctrl(pen):
    pen.rect(4.5, 0, 5.5, 11, WHITE)
    pen.rect(1.5, 5.6, 8.5, 8.4, WHITE, 1)


def bend(pen):
    ln(
        pen,
        curve(lambda t: (1 + 8 * t, 5.5 - 3.6 * math.sin(2 * math.pi * t)), 0, 1, 24),
        WHITE,
        1.15,
    )


def prog(pen):
    pen.rect(1, 1, 9, 4.6, WHITE, 1)
    pen.rect(1, 6.4, 9, 10, WHITE, 1)


def touch(pen):
    ln(pen, [(5, 0.6), (5, 6.4)], WHITE, 1.15)
    ln(pen, [(2.4, 4), (5, 6.6), (7.6, 4)], WHITE, 1.15)
    pen.rect(1, 9, 9, 10.1, WHITE)


def poly(pen):
    for x in (2.6, 7.4):
        ln(pen, [(x, 0.6), (x, 6.2)], WHITE, 1)
        ln(pen, [(x - 1.6, 4.7), (x, 6.4), (x + 1.6, 4.7)], WHITE, 1)
    pen.rect(0.5, 9, 9.5, 10.1, WHITE)


def sysex(pen):
    for a, b in ((3.4, 1), (6.6, 9)):
        ln(pen, [(a, 1), (b, 1), (b, 10), (a, 10)], WHITE, 1.1)
    pen.rect(3.4, 5, 6.6, 6, WHITE)


def text(pen):
    ln(pen, [(1.4, 1.4), (8.6, 1.4)], WHITE, 1.15)
    ln(pen, [(5, 1.4), (5, 10)], WHITE, 1.15)


def go(pen):
    ln(pen, [(0.6, 4), (8, 4)], WHITE, 1.1)
    ln(pen, [(5.2, 1), (8.2, 4), (5.2, 7)], WHITE, 1.1)


def ramp(pen):
    ln(pen, [(0.8, 8.4), (11.2, 1.6)], WHITE, 1.15)


def step(pen):
    ln(pen, [(0.8, 7.6), (6, 7.6), (6, 2.4), (11.2, 2.4)], WHITE, 1.15)


# name: (width, height, drawing)
PICTURES = {
    "up": (12, 12, up),
    "catch": (15, 12, catch),
    "note": (9, 11, note),
    "ctrl": (10, 11, ctrl),
    "bend": (10, 11, bend),
    "prog": (10, 11, prog),
    "touch": (10, 11, touch),
    "poly": (10, 11, poly),
    "sysex": (10, 11, sysex),
    "text": (10, 11, text),
    "go": (9, 8, go),
    "ramp": (12, 10, ramp),
    "step": (12, 10, step),
}

# ---------------- Colours ----------------

# name: (Dark 13, Classic), see panels/colours.py
COLOURS = {
    # band: behind the filters, edge: the line around it, sep: between the titles
    "band": ("#1E1E1E", "#393939"),
    "edge": ("#000000", "#282828"),
    "sep": ("#404040", "#5C5C5C"),
    "under": ("#343434", "#545454"),
    "title": ("#9D9D9D", "#B8B8B8"),
    # pick, pick2: chosen lines, with and without the keys
    "pick": ("#003C64", "#2C5C96"),
    "pick2": ("#393939", "#585858"),
    "value": ("#F0F0F0", "#E6E6E6"),
    # quiet: what the region does not play, places that cannot be changed
    "quiet": ("#767676", "#969696"),
    "tab": ("#363636", "#4A4A4A"),
    "split": ("#4A4A4A", "#686868"),
}
