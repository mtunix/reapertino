"""Pictures and colours of the loops in the library, see features() in panels/build.py"""

import math
from parts import icons

PRE = "lo_"
W = (255, 255, 255)
BLUE, GREEN = (42, 98, 173), (73, 162, 50)
ln, dot, bez, curve = icons.ln, icons.dot, icons.bez, icons.curve


def tile(d, c):
    d.rect(0, 0, 13, 13, c, 3)


# a loop: a ring that is open below, its ends run out to both sides
def audio(d):
    tile(d, BLUE)
    x, y = 6.5, 6.15
    ln(
        d,
        [(2.7, 9.85), (5.5, 9.85)]
        + curve(
            lambda t: (x + 3.65 * math.sin(t), y - 3.55 * math.cos(t)),
            -math.pi * 0.9,
            math.pi * 0.9,
            40,
        )
        + [(7.5, 9.85), (10.3, 9.85)],
        W,
        0.8,
    )


# a hit that dies away
def shot(d):
    tile(d, BLUE)
    [
        d.rect(2.7 + i * 1.5, 6.5 - h, 3.4 + i * 1.5, 6.5 + h, W, 0.3)
        for i, h in enumerate((4, 2.9, 1.9, 1.15, 0.65, 0.4))
    ]


def midi(d):
    tile(d, GREEN)
    ln(d, [(5.1, 9.5), (5.1, 3.9), (9.9, 2.9), (9.9, 8.6)], W, 0.85)
    d.poly([(4.7, 3.7), (10.3, 2.5), (10.3, 4.4), (4.7, 5.6)], W)
    for x, y in ((3.95, 9.55), (8.75, 8.65)):
        d.oval(x - 1.5, y - 1.2, x + 1.5, y + 1.2, W)


def cone(d, y):
    d.poly(
        [
            (0, y - 1.9),
            (2.4, y - 1.9),
            (5.6, y - 4.6),
            (6.6, y - 4.6),
            (6.6, y + 4.6),
            (5.6, y + 4.6),
            (2.4, y + 1.9),
            (0, y + 1.9),
        ],
        W,
    )


def waves(d, n, y):
    for x, h in ((8.3, 1.7), (10.2, 3), (12.1, 4.3))[:n]:
        ln(
            d,
            curve(
                lambda t: (x + (math.cos(t) - 1) * 0.45 * h, y + h * math.sin(t) / 0.94),
                -1.22,
                1.22,
                14,
            ),
            W,
            0.95,
        )


def speaker(d):
    cone(d, 5.5)
    waves(d, 2, 5.5)


def loud(d):
    cone(d, 5.5)
    waves(d, 3, 5.5)


def quiet(d):
    cone(d, 5.5)


def chord(d):
    d.rect(3, 0, 3.7, 8.6, W)
    [d.oval(0.1, y - 1, 3.5, y + 1, W) for y in (3.7, 6.1, 8.5)]


def play(d):
    d.poly([(0.6, 0.2), (8.8, 4.5), (0.6, 8.8)], W)


def stop(d):
    d.rect(0, 0, 9, 9, W, 1)


def up(d):
    d.poly([(3, 0.2), (5.8, 3.8), (0.2, 3.8)], W)


def down(d):
    d.poly([(0.2, 0.2), (5.8, 0.2), (3, 3.8)], W)


PICTURES = dict(
    up=(6, 4, up),
    down=(6, 4, down),
    audio=(13, 13, audio),
    shot=(13, 13, shot),
    midi=(13, 13, midi),
    speaker=(11, 11, speaker),
    loud=(13, 11, loud),
    quiet=(7, 11, quiet),
    chord=(4, 10, chord),
    play=(9, 9, play),
    stop=(9, 9, stop),
)


def colours(dark, L, p):
    # measured in Apple's pictures of the browser: wave: the box of the preview, lit: what was
    # played, dimmed: what comes. seg: behind the two words above the list
    return dict(
        audio=(48, 108, 190),
        audio_lit=(206, 226, 255),
        audio_dim=(127, 167, 222),
        midi=(77, 160, 66),
        midi_lit=(205, 254, 205),
        midi_dim=(141, 208, 135),
        line=W,
        seg=(46, 46, 46) if dark else (61, 61, 61),
        head=(33, 33, 33) if dark else (56, 56, 56),
        head_text=(159, 159, 159) if dark else (200, 200, 200),
        rule=(54, 54, 54) if dark else (44, 44, 44),
        small=(153, 153, 153) if dark else (196, 196, 196),
        groove=(72, 76, 74) if dark else (52, 52, 52),
        slider=(62, 130, 247),
    )
