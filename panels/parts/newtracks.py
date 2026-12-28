"""Pictures and colours of the New Tracks window, see features() in panels/build.py. Measured in
Apple's picture of Logic 13 (1.5 of its pixels are one point); the classic look takes the greys of
Logic 11 that the inspector and the library have."""

import math

from parts.icons import dot, frame, ln, ring, rot

PRE = "nt_"  # in front of the names
WHITE = (255, 255, 255)
DISC = 44  # diameter

# The colours of the four discs
INSTRUMENT = (0, 156, 51)
PATTERN = (73, 71, 186)
AUDIO = (0, 108, 211)
MIDI = (0, 136, 150)


# ---------------- Pictures: the kinds of tracks ----------------


def disc(pen, colour):
    pen.oval(0, 0, DISC, DISC, colour)


def instrument(pen):
    disc(pen, INSTRUMENT)
    for x, y in ((16.6, 30.2), (27.4, 27.6)):
        angles = [i * math.pi / 24 for i in range(48)]
        head = [(x + 3.7 * math.cos(a), y + 2.9 * math.sin(a)) for a in angles]
        pen.poly(rot(head, -20, x, y), WHITE)
    pen.rect(18.1, 14.6, 20.1, 30, WHITE)
    pen.rect(28.9, 12, 30.9, 27.4, WHITE)
    pen.poly([(18.1, 14.2), (30.9, 11), (30.9, 15.6), (18.1, 18.8)], WHITE)


def pattern(pen):
    disc(pen, PATTERN)
    frame(pen, 11.6, 11.6, 32.4, 32.4, WHITE, 4, 1.8)
    for x in (16.9, 22, 27.1):
        for y in (16.9, 22, 27.1):
            pen.rect(x - 1.6, y - 1.6, x + 1.6, y + 1.6, WHITE, 0.5)


def audio(pen):
    disc(pen, AUDIO)
    for i, height in enumerate((2.2, 6.6, 4.2, 11, 7.4, 4.8, 2.2)):
        x = 22 + 4 * (i - 3)
        pen.rect(x - 1, 22 - height, x + 1, 22 + height, WHITE, 1)


def midi(pen):
    disc(pen, MIDI)
    ring(pen, 22, 22, 10.6, WHITE, 1.8)
    pen.rect(20.1, 10.6, 23.9, 14.6, WHITE, 1)
    for angle in (0, 45, 90, 135, 180):
        t = math.radians(angle)
        dot(pen, 22 + 6 * math.cos(t), 22.4 + 6 * math.sin(t), 1.45, WHITE)


# ---------------- Other pictures ----------------


def tick(pen):
    ln(pen, [(1.4, 4.5), (3.7, 6.9), (7.8, 1.7)], WHITE, 1.5)


def go(pen):
    ring(pen, 6, 6, 5.4, WHITE, 1)
    ln(pen, [(3.4, 6), (8.4, 6)], WHITE, 1)
    ln(pen, [(6.4, 4), (8.4, 6), (6.4, 8)], WHITE, 1)


# name: (width, height, drawing)
PICTURES = {
    "inst": (DISC, DISC, instrument),
    "pattern": (DISC, DISC, pattern),
    "audio": (DISC, DISC, audio),
    "midi": (DISC, DISC, midi),
    "tick": (9, 8, tick),
    "go": (12, 12, go),
}

# ---------------- Colours ----------------

# name: (Dark 13, Classic), see panels/colours.py
COLOURS = {
    # The four kinds of tracks, as the discs above
    "k_inst": "#009C33",
    "k_pattern": "#4947BA",
    "k_audio": "#006CD3",
    "k_midi": "#008896",
    # accent_hi: under the mouse, 14 % lighter
    "accent": ("#007AFF", "#346EB6"),
    "accent_hi": ("#248DFF", "#5082C0"),
    "back": ("#1E1E1E", "#3E3E3E"),
    "tile": ("#343434", "#4E4E4E"),
    "tile_edge": ("#444444", "#5E5E5E"),
    "details": ("#464646", "#4E4E4E"),
    "popup": ("#5F5F5F", "#686868"),
    "check": ("#696969", "#707070"),
    "button": ("#383838", "#606060"),
    "field": ("#151515", "#2E2E2E"),
    "ring": ("#266590", "#6092CE"),
    "text": "#E4E4E4",
    "dim": ("#BABABA", "#C8C8C8"),
    "off": ("#808080", "#8A8A8A"),
    "mark": ("#265280", "#346EB6"),
    "warn": ("#FFB054", "#FFC46E"),
}
