"""Pictures and colours of the list editors, see features() in panels/build.py"""

from parts import icons

PRE = "le_"
W = (255, 255, 255)
ln, dot, curve = icons.ln, icons.dot, icons.curve
import math


def up(d):  # one level up: an arrow that comes from the right
    ln(
        d,
        [(5.5, 1.2), (5.5, 9)]
        + curve(lambda t: (7.5 + 2 * math.cos(t), 9 + 2 * math.sin(t)), math.pi, math.pi / 2, 10)
        + [(9.6, 11)],
        W,
        1.15,
    )
    ln(d, [(2.2, 4.4), (5.5, 1.1), (8.8, 4.4)], W, 1.15)


def catch(d):  # the list follows the playhead
    d.poly([(5, 0), (10, 0), (10, 2.6), (7.9, 4.6), (7.1, 4.6), (5, 2.6)], W)
    d.rect(7, 4, 8, 12, W)
    ln(d, [(1, 5), (3.6, 7.6), (1, 10.2)], W, 1.1)
    ln(d, [(14, 5), (11.4, 7.6), (14, 10.2)], W, 1.1)


def note(d):
    d.rect(5.9, 0, 6.9, 8.6, W)
    d.oval(1.7, 6.6, 6.9, 10.6, W)


def ctrl(d):
    d.rect(4.5, 0, 5.5, 11, W)
    d.rect(1.5, 5.6, 8.5, 8.4, W, 1)


def bend(d):
    ln(d, curve(lambda t: (1 + 8 * t, 5.5 - 3.6 * math.sin(2 * math.pi * t)), 0, 1, 24), W, 1.15)


def prog(d):
    d.rect(1, 1, 9, 4.6, W, 1)
    d.rect(1, 6.4, 9, 10, W, 1)


def touch(d):
    ln(d, [(5, 0.6), (5, 6.4)], W, 1.15)
    ln(d, [(2.4, 4), (5, 6.6), (7.6, 4)], W, 1.15)
    d.rect(1, 9, 9, 10.1, W)


def poly(d):
    [
        (ln(d, [(x, 0.6), (x, 6.2)], W, 1), ln(d, [(x - 1.6, 4.7), (x, 6.4), (x + 1.6, 4.7)], W, 1))
        for x in (2.6, 7.4)
    ]
    d.rect(0.5, 9, 9.5, 10.1, W)


def sysex(d):
    [ln(d, [(a, 1), (b, 1), (b, 10), (a, 10)], W, 1.1) for a, b in ((3.4, 1), (6.6, 9))]
    d.rect(3.4, 5, 6.6, 6, W)


def text(d):
    ln(d, [(1.4, 1.4), (8.6, 1.4)], W, 1.15)
    ln(d, [(5, 1.4), (5, 10)], W, 1.15)


def go(d):
    ln(d, [(0.6, 4), (8, 4)], W, 1.1)
    ln(d, [(5.2, 1), (8.2, 4), (5.2, 7)], W, 1.1)


def ramp(d):
    ln(d, [(0.8, 8.4), (11.2, 1.6)], W, 1.15)


def step(d):
    ln(d, [(0.8, 7.6), (6, 7.6), (6, 2.4), (11.2, 2.4)], W, 1.15)


PICTURES = dict(
    up=(12, 12, up),
    catch=(15, 12, catch),
    note=(9, 11, note),
    ctrl=(10, 11, ctrl),
    bend=(10, 11, bend),
    prog=(10, 11, prog),
    touch=(10, 11, touch),
    poly=(10, 11, poly),
    sysex=(10, 11, sysex),
    text=(10, 11, text),
    go=(9, 8, go),
    ramp=(12, 10, ramp),
    step=(12, 10, step),
)


# band: behind the filters. edge: the line around it. sep: between the titles. pick: chosen lines.
# quiet: what the region does not play, places that cannot be changed
def colours(dark, L, p):
    return dict(
        band=(30, 30, 30) if dark else (57, 57, 57),
        edge=(0, 0, 0) if dark else (40, 40, 40),
        sep=(64, 64, 64) if dark else (92, 92, 92),
        under=(52, 52, 52) if dark else (84, 84, 84),
        title=(157, 157, 157) if dark else (184, 184, 184),
        pick=(0, 60, 100) if dark else (44, 92, 150),
        pick2=(57, 57, 57) if dark else (88, 88, 88),
        value=(240, 240, 240) if dark else (230, 230, 230),
        quiet=(118, 118, 118) if dark else (150, 150, 150),
        tab=(54, 54, 54) if dark else (74, 74, 74),
        split=(74, 74, 74) if dark else (104, 104, 104),
    )
