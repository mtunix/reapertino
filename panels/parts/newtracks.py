"""Pictures and colours of the New Tracks window, see features() in panels/build.py. Measured in Apple's picture of Logic 13 (1.5 of its pixels are one point);
the classic look takes the greys of Logic 11 that the inspector and the library have."""

import math
from parts import icons

PRE = "nt_"
W = (255, 255, 255)
S = 44
KINDS = dict(inst=(0, 156, 51), pattern=(73, 71, 186), audio=(0, 108, 211), midi=(0, 136, 150))


def disc(name):
    return lambda d: (d.oval(0, 0, S, S, KINDS[name]), GLYPH[name](d))


def g_inst(d):
    for x, y in ((16.6, 30.2), (27.4, 27.6)):
        d.poly(
            icons.rot(
                [
                    (x + 3.7 * math.cos(a * math.pi / 24), y + 2.9 * math.sin(a * math.pi / 24))
                    for a in range(48)
                ],
                -20,
                x,
                y,
            ),
            W,
        )
    d.rect(18.1, 14.6, 20.1, 30, W)
    d.rect(28.9, 12, 30.9, 27.4, W)
    d.poly([(18.1, 14.2), (30.9, 11), (30.9, 15.6), (18.1, 18.8)], W)


def g_pattern(d):
    icons.frame(d, 11.6, 11.6, 32.4, 32.4, W, 4, 1.8)
    [
        d.rect(x - 1.6, y - 1.6, x + 1.6, y + 1.6, W, 0.5)
        for x in (16.9, 22, 27.1)
        for y in (16.9, 22, 27.1)
    ]


def g_audio(d):
    [
        d.rect(22 + 4 * i - 1, 22 - h, 22 + 4 * i + 1, 22 + h, W, 1)
        for i, h in zip(range(-3, 4), (2.2, 6.6, 4.2, 11, 7.4, 4.8, 2.2))
    ]


def g_midi(d):
    icons.ring(d, 22, 22, 10.6, W, 1.8)
    d.rect(20.1, 10.6, 23.9, 14.6, W, 1)
    [
        icons.dot(
            d, 22 + 6 * math.cos(math.radians(a)), 22.4 + 6 * math.sin(math.radians(a)), 1.45, W
        )
        for a in (0, 45, 90, 135, 180)
    ]


GLYPH = dict(inst=g_inst, pattern=g_pattern, audio=g_audio, midi=g_midi)


def tick(d):
    icons.ln(d, [(1.4, 4.5), (3.7, 6.9), (7.8, 1.7)], W, 1.5)


def go(d):
    icons.ring(d, 6, 6, 5.4, W, 1)
    icons.ln(d, [(3.4, 6), (8.4, 6)], W, 1)
    icons.ln(d, [(6.4, 4), (8.4, 6), (6.4, 8)], W, 1)


PICTURES = dict({n: (S, S, disc(n)) for n in GLYPH}, tick=(9, 8, tick), go=(12, 12, go))


def colours(dark, L, p):
    a = (0, 122, 255) if dark else (52, 110, 182)
    return dict(
        {"k_" + n: c for n, c in KINDS.items()},
        accent=a,
        accent_hi=tuple(min(255, round(v + (255 - v) * 0.14)) for v in a),
        back=(30, 30, 30) if dark else (62, 62, 62),
        tile=(52, 52, 52) if dark else (78, 78, 78),
        tile_edge=(68, 68, 68) if dark else (94, 94, 94),
        details=(70, 70, 70) if dark else (78, 78, 78),
        popup=(95, 95, 95) if dark else (104, 104, 104),
        check=(105, 105, 105) if dark else (112, 112, 112),
        button=(56, 56, 56) if dark else (96, 96, 96),
        field=(21, 21, 21) if dark else (46, 46, 46),
        ring=(38, 101, 144) if dark else (96, 146, 206),
        text=(228, 228, 228),
        dim=(186, 186, 186) if dark else (200, 200, 200),
        off=(128, 128, 128) if dark else (138, 138, 138),
        mark=(38, 82, 128) if dark else (52, 110, 182),
        warn=(255, 176, 84) if dark else (255, 196, 110),
    )
