"""Pictures and colours of the loops in the library, see features() in panels/build.py"""

import math

from parts.icons import curve, ln

PRE = "lo_"  # in front of the names
WHITE = (255, 255, 255)
BLUE, GREEN = (42, 98, 173), (73, 162, 50)


# ---------------- Pictures ----------------


def tile(pen, colour):
    pen.rect(0, 0, 13, 13, colour, 3)


def audio(pen):
    """a loop: a ring that is open below, its ends run out to both sides"""
    tile(pen, BLUE)
    x, y = 6.5, 6.15
    ln(
        pen,
        [(2.7, 9.85), (5.5, 9.85)]
        + curve(
            lambda t: (x + 3.65 * math.sin(t), y - 3.55 * math.cos(t)),
            -math.pi * 0.9,
            math.pi * 0.9,
            40,
        )
        + [(7.5, 9.85), (10.3, 9.85)],
        WHITE,
        0.8,
    )


def shot(pen):
    """a hit that dies away"""
    tile(pen, BLUE)
    for i, h in enumerate((4, 2.9, 1.9, 1.15, 0.65, 0.4)):
        pen.rect(2.7 + i * 1.5, 6.5 - h, 3.4 + i * 1.5, 6.5 + h, WHITE, 0.3)


def midi(pen):
    tile(pen, GREEN)
    ln(pen, [(5.1, 9.5), (5.1, 3.9), (9.9, 2.9), (9.9, 8.6)], WHITE, 0.85)
    pen.poly([(4.7, 3.7), (10.3, 2.5), (10.3, 4.4), (4.7, 5.6)], WHITE)
    for x, y in ((3.95, 9.55), (8.75, 8.65)):
        pen.oval(x - 1.5, y - 1.2, x + 1.5, y + 1.2, WHITE)


def cone(pen, y):
    """of a loudspeaker"""
    pen.poly(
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
        WHITE,
    )


def waves(pen, count, y):
    """what comes out of it"""
    for x, h in ((8.3, 1.7), (10.2, 3), (12.1, 4.3))[:count]:
        ln(
            pen,
            curve(
                lambda t: (x + (math.cos(t) - 1) * 0.45 * h, y + h * math.sin(t) / 0.94),
                -1.22,
                1.22,
                14,
            ),
            WHITE,
            0.95,
        )


def speaker(pen):
    cone(pen, 5.5)
    waves(pen, 2, 5.5)


def loud(pen):
    cone(pen, 5.5)
    waves(pen, 3, 5.5)


def quiet(pen):
    cone(pen, 5.5)


def chord(pen):
    pen.rect(3, 0, 3.7, 8.6, WHITE)
    for y in (3.7, 6.1, 8.5):
        pen.oval(0.1, y - 1, 3.5, y + 1, WHITE)


def play(pen):
    pen.poly([(0.6, 0.2), (8.8, 4.5), (0.6, 8.8)], WHITE)


def stop(pen):
    pen.rect(0, 0, 9, 9, WHITE, 1)


def up(pen):
    pen.poly([(3, 0.2), (5.8, 3.8), (0.2, 3.8)], WHITE)


def down(pen):
    pen.poly([(0.2, 0.2), (5.8, 0.2), (3, 3.8)], WHITE)


# name: (width, height, drawing)
PICTURES = {
    "up": (6, 4, up),
    "down": (6, 4, down),
    "audio": (13, 13, audio),
    "shot": (13, 13, shot),
    "midi": (13, 13, midi),
    "speaker": (11, 11, speaker),
    "loud": (13, 11, loud),
    "quiet": (7, 11, quiet),
    "chord": (4, 10, chord),
    "play": (9, 9, play),
    "stop": (9, 9, stop),
}

# ---------------- Colours ----------------

# name: (Dark 13, Classic), see panels/colours.py
COLOURS = {
    # The preview, measured in Apple's pictures of the browser. audio, midi: the box of the wave,
    # lit: what was played, dim: what comes
    "audio": "#306CBE",
    "audio_lit": "#CEE2FF",
    "audio_dim": "#7FA7DE",
    "midi": "#4DA042",
    "midi_lit": "#CDFECD",
    "midi_dim": "#8DD087",
    "line": "#FFFFFF",
    # seg: behind the two words above the list
    "seg": ("#2E2E2E", "#3D3D3D"),
    "head": ("#212121", "#383838"),
    "head_text": ("#9F9F9F", "#C8C8C8"),
    "rule": ("#363636", "#2C2C2C"),
    "small": ("#999999", "#C4C4C4"),
    "groove": ("#484C4A", "#343434"),
    "slider": "#3E82F7",
}
