"""The drawings of the track icons, one function each. All of them are original.

Every symbol is drawn in a square of 22 x 22 units, x to the right, y down. One unit is one pixel in
the track header at 100 % (symbol 22 px high), so whole coordinates give crisp edges there. In the
theme (theme/parts/symbols.py) there is more room at the sides: 25 units.

g is the pen, a Glyph of glyph.py: its shapes add ink, with cut=True they take it away. House style:
solid shapes, lines 1.2 to 2 units, gaps 1 to 1.3 units, round ends. g.over() starts a part that
lies in front of the rest and gets a gap around it.

A new icon needs a function here, its name in KEYS below and a row in
scripts/reapertino_track_names.lua. Look at it with  python3 trackicons/build.py --sheet x.png
"""

import math
from contextlib import contextmanager

from glyph import arc, bezier, mirror, path, smooth

# ---------------- Drums ----------------


def kick(g):
    """from the front: hoop, head with the hole for the microphone, two spurs, the pedal"""
    for side in (1, -1):
        with g.at(11, 0, flip=side):
            g.line([(7, 16.6), (10.6, 20.8)], 1.7)
    with g.over(0.8):
        g.oval(11, 10.2, 9.9)
    g.oval(11, 10.2, 8.5, cut=True)
    g.oval(11, 10.2, 7.3)
    g.oval(14, 12.6, 2.3, cut=True)
    with g.over(0.8):
        g.rect(9.9, 17.6, 12.1, 21.2, 0.5)


def drum(g, middle, radius, height, top, bottom, screws):
    """a drum seen from slightly above: a ring with the head in it, the shell with screws, the lower
    hoop. height: half of the height of the ring. screws: their places from the middle"""

    def front(y):
        """the front half of a ring"""
        return arc(middle, y, radius + 0.4, height, 0, 180)

    back = arc(middle, top + 1.6, radius, height, 180, 360)
    g.fill(back + arc(middle, bottom + 1.8, radius, height, 0, 180))
    g.oval(middle, top + 0.4, radius - 1.1, height - 1, cut=True)
    g.oval(middle, top + 0.4, radius - 2, height - 1.8)
    for y in (top + 3.1, bottom):
        g.line(front(y), 0.9, cut=True, flat=True)
    for screw in screws:
        x = middle + screw
        y = height * math.sqrt(max(0, 1 - (screw / radius) ** 2))
        g.line([(x, top + y + 5), (x, bottom + y - 1.7)], 1, cut=True)


def snare(g):
    """head and two hoops, a wide low shell with its screws"""
    drum(g, 11, 11.8, 3.5, 6.6, 15.2, (-9.2, -5.2, 0, 5.2, 9.2))


def tom(g):
    drum(g, 11, 8.4, 2.9, 2.4, 16.6, (-5.2, 0, 5.2))


def drums(g):
    """the whole kit from the front"""
    for side in (1, -1):
        with g.at(11, 0, flip=side):
            g.line([(10, 2.6), (10, 20.4)], 1)
            g.line([(8.2, 21), (10, 18.4), (11.8, 21)], 1)
            g.line([(5.4, 2.4), (12.6, 1.2)], 1.3)
            with g.over(0.8):
                g.rect(6.6, 10.4, 12.4, 15.6, 0.8)
            g.line([(6, 12), (13, 12)], 0.8, cut=True)
            with g.over(0.8):
                with g.at(3.7, 6, -6):
                    g.rect(-3.1, -2.7, 3.1, 2.6, 0.8)
                    g.line([(-4, -1), (4, -1)], 0.8, cut=True)
    with g.over(0.9):
        g.oval(11, 14.9, 6.3)
    g.line(arc(11, 14.9, 4.6, 4.6, 0, 360), 0.9, cut=True)


def hihat(g):
    """two cymbals on their stand"""
    g.rect(10, 0.4, 12, 20, 0.6)
    g.line([(5.4, 21), (11, 17.6), (16.6, 21)], 1.5)
    upper = mirror(path("M 0 -4.6 C 1.6 -4.6 2.4 -4 2.8 -3 C 6 -2.6 10 -1.5 12.4 -.5 L 12.4 .1"))
    with g.over(0.8):
        with g.at(11, 8):
            g.fill(upper)
    with g.over(0.8):
        with g.at(11, 9.8):
            g.fill([(x, -y * 0.72) for x, y in upper])


def cymbal(g):
    """a crash cymbal, tilted, with its bell"""
    g.line([(11.6, 10), (11.6, 21.2)], 1.4)
    with g.over(0.9):
        with g.at(11, 9.6, -18):
            g.oval(0, 0, 12.4, 4.6)
            g.line(arc(0, -1.2, 4.6, 2.1, -30, 210), 1, cut=True)
            g.line([(0, -3), (0, -5.6)], 1.6)
            g.fill(arc(0, -1.3, 3.4, 2.6, 180, 360) + arc(0, -1.3, 3.4, 1.2, 0, 180))


def hand(g):
    """a flat hand, fingers up, thumb at the right"""
    for x, y in ((-3.6, -4.8), (-1.2, -6.6), (1.2, -6.4), (3.6, -4.4)):
        g.line([(x, 2), (x, y)], 1.75)
    g.rect(-4.5, -0.4, 4.5, 6, (0.5, 0.5, 3, 3))
    g.line([(3.6, 3.6), (6.2, -0.2)], 2)


def clap(g):
    """two hands and the sound"""
    with g.at(9, 11.5, -38):
        hand(g)
    with g.over(1):
        with g.at(13, 13.6, -22):
            hand(g)
    g.line([(12.6, 4), (12.2, 1)], 1.5)
    g.line([(16.2, 4.2), (17.6, 1.4)], 1.5)
    g.line([(19, 6.4), (21.2, 4.6)], 1.5)


def percussion(g):
    """a pair of bongos"""
    top = 6
    for x, radius, bottom in ((6.3, 5.4, 17.5), (16.6, 4.6, 16)):
        g.fill(arc(x, top, radius, 2, 180, 360) + arc(x, bottom, radius * 0.72, 1.4, 0, 180))
        g.line(arc(x, top, radius + 0.4, 2, 0, 180), 1.1, cut=True, flat=True)
    g.rect(10.6, 10, 13, 13, 0)


def maraca(g):
    g.line([(0, 3, 2.4), (0, 13.6, 2)])
    outline = [
        (0, -5.6),
        (3.6, -4.2),
        (4.6, -0.6),
        (3, 3.2),
        (1.2, 5.4),
        (-1.2, 5.4),
        (-3, 3.2),
        (-4.6, -0.6),
        (-3.6, -4.2),
    ]
    g.fill(smooth(outline, closed=True))
    g.line([(-5, 1), (0, 1.9), (5, 1)], 1.1, cut=True)


def shaker(g):
    """one maraca, and what it does"""
    with g.at(12.4, 8.6, 45, 1.16):
        maraca(g)
    for radius in (8.6, 11.6):
        g.line(arc(12.4, 8.6, radius, radius, 196, 236), 1.2)


def tambourine(g):
    """a ring with three pairs of jingles"""
    with g.at(11, 11, -14, 0.96):
        g.fill(arc(0, -3.6, 10.4, 4.4, 180, 360) + arc(0, 3, 10.4, 4.8, 0, 180))
        g.oval(0, -3.6, 8.6, 2.8, cut=True)
        for x in (-6.2, 0, 6.2):
            y = 3.7 if x == 0 else 2.6
            g.rect(x - 2.3, y - 2, x + 2.3, y + 2, 0.6, cut=True)
            g.oval(x, y, 1.2, 2.2)


# ---------------- Rhythm ----------------


def loop(g):
    """two arrows in a circle, a sound wave in it"""
    for turn in (0, 180):
        with g.at(11, 11, turn):
            g.line(arc(0, 0, 9, 9, 200, 322), 1.9)
            g.fill([(9.9, -2.2), (9.6, -8.6), (4, -4.4)])
    for x, half in ((7.4, 1.6), (11, 3.8), (14.6, 2.4)):
        g.line([(x, 11 - half), (x, 11 + half)], 1.9)


# ---------------- Guitars and strings ----------------


@contextmanager
def tilted(g, flip=1):
    """the neck of an instrument points to the upper right corner, with flip=-1 to the left one"""
    with g.at(11, 11, 45 * flip, 1, flip):
        yield


def pegs(g, ys, xs, width=1.3):
    """pegs of a neck at the heights ys, from the middle to each of xs"""
    for y in ys:
        for x in xs:
            g.line([(0, y), (x, y)], width)


def bass(g):
    with tilted(g, flip=-1):
        g.line([(0, 2), (0, -11)], 2.1)
        g.fill(
            [(-1.05, -9.4), (-1.6, -10.4), (-1.6, -14.4), (1.9, -14.4), (1.9, -10.4), (1.05, -9.4)]
        )
        pegs(g, (-13.6, -11.2), (3.4,), 1.4)
        body = [
            (-1, 3),
            (-2.8, -1.4),
            (-4.9, -1.2),
            (-4.1, 4),
            (-5.4, 8.4),
            (-2.9, 11.8),
            (1.6, 12),
            (5, 9.2),
            (3.9, 5.6),
            (5, 2.8),
            (3.7, 1.4),
            (1.1, 3.6),
        ]
        g.fill(smooth(body, closed=True))
        g.line([(-1.9, 7.2), (1.9, 7.2)], 1.5, cut=True)


def guitar(g):
    with tilted(g):
        g.line([(0, 2), (0, -11)], 1.8)
        g.fill(
            path(
                "M -.9 -10.5 L -1.5 -11.6 L -1.2 -15.4 "
                "C 0 -16 1.4 -15.6 1.9 -14.4 C 1.8 -12.5 1 -12 .9 -10.5"
            )
        )
        body = [
            (-1, 0.6),
            (-3.6, -2),
            (-5.2, -1.6),
            (-4.1, 3),
            (-5.8, 7.4),
            (-3.4, 11),
            (0, 11.8),
            (3.8, 11),
            (5.8, 7.6),
            (4, 3.6),
            (4.8, 0.2),
            (3.6, -0.6),
            (1.2, 1.6),
        ]
        g.fill(smooth(body, closed=True))
        for y in (4.2, 7):
            g.line([(-1.9, y), (1.9, y)], 1.2, cut=True)


def acoustic_guitar(g):
    with tilted(g):
        g.line([(0, 0), (0, -11)], 1.8)
        g.rect(-1.7, -15.4, 1.7, -10.6, 0.6)
        right_half = [
            (0, -2),
            (3.2, -1.5),
            (4.3, 0.6),
            (3.7, 3.1),
            (5.6, 6),
            (5.4, 9.4),
            (3, 11.8),
            (0, 12.2),
        ]
        g.fill(smooth(mirror(right_half), closed=True))
        g.oval(0, 2.9, 1.8, cut=True)
        g.line([(-2, 8.6), (2, 8.6)], 1.2, cut=True)


def fiddle(g, sloping=False):
    """body of the violin family, about 11 wide and 15 high around 0, 0. sloping: the shoulders of a
    double bass"""
    if sloping:
        right_half = path("M .8 -9 C .9 -6 4.6 -6 4.5 -2.4")
    else:
        right_half = path("M 0 -7.2 C 3 -7.2 4.5 -5.6 4.4 -2.4")
    right_half += path("M 4.5 -2.2 C 3 -1.4 3 .8 4.7 1.6 C 6.2 3.4 6 7.6 0 7.6")
    g.fill(mirror(right_half))


def violin(g):
    with tilted(g):
        with g.at(0, 5, 0, 1.06):
            fiddle(g)
        with g.over(0.8):
            g.line([(0, 4), (0, -13.4)], 1.7)
        pegs(g, (-12.8, -10.6), (-2.3, 2.3), 1.3)
        g.oval(0, -14, 1.5)
        g.line([(-2, 7.4), (2, 7.4)], 1.2, cut=True)


def strings(g):
    g.line([(2, 2), (20, 20)], 1.6)
    with g.over(1):
        with tilted(g):
            with g.at(0, 5.4, 0, 0.98):
                fiddle(g)
            g.line([(0, 4), (0, -13)], 1.8)
            pegs(g, (-12,), (-2.4, 2.4), 1.4)
            g.oval(0, -13.8, 1.5)
            g.line([(-2, 7.6), (2, 7.6)], 1.2, cut=True)


def cello(g):
    g.line([(9, 16), (9, 21.3)], 1.5)
    with g.at(9, 11.6, 0, 1.08):
        fiddle(g)
    with g.over(0.8):
        g.line([(9, 12.6), (9, 1.6)], 1.8)
    g.line([(7, 2.8), (11, 2.8)], 1.3)
    g.line([(7.2, 15.6), (10.8, 15.6)], 1.2, cut=True)
    g.line([(18.4, 1.6), (18.4, 20.4)], 1.6)
    g.line([(18.4, 18), (19.4, 18)], 1.8)


def upright_bass(g):
    g.line([(11, 16), (11, 21.4)], 1.5)
    with g.at(11, 12.2, 0, 1.12):
        fiddle(g, sloping=True)
    with g.over(0.8):
        g.line([(11, 13), (11, 1.2)], 1.8)
    g.line([(9, 2), (13, 2)], 1.2)
    g.line([(9, 4.2), (13, 4.2)], 1.2)
    g.line([(9, 16.4), (13, 16.4)], 1.2, cut=True)


# ---------------- Keys ----------------


def piano(g):
    g.fill(path("M 4.6 9.6 L 6.4 1.4 C 11.5 1.2 11 5 15 5.6 C 18.6 6 20.2 7.6 20.8 9.6"))
    g.rect(1, 11, 21, 14.6, (0.6, 0.6, 1.6, 0.6))
    g.rect(0, 10.2, 3.6, 12.4, 0, cut=True)
    g.rect(1, 12.4, 5, 14.6, 0.5)
    for x in (4, 18.2):
        g.line([(x, 14), (x, 20.6)], 1.7)
    g.rect(10, 14, 12, 19, 0.4)


def keys(g):
    """electric piano on its legs"""
    for side in (1, -1):
        with g.at(11.5, 0, flip=side):
            g.line([(8.8, 12), (10.6, 21)], 1.4)
    g.rect(2, 16, 21, 17, 0)
    with g.over(0.8):
        g.rect(-1, 1, 24, 13, 1.4)
    g.rect(1, 3, 7, 4, 0, cut=True)
    g.rect(17, 3, 19, 4, 0, cut=True)
    g.rect(20, 3, 22, 4, 0, cut=True)
    keyboard(g, 5, 12)


def keyboard(g, top, bottom):
    """five white keys in a hole of the case, black ones between them. Whole pixels"""
    g.rect(1, top, 22, bottom, 0, cut=True)
    for x in (2, 6, 10, 14, 18):
        g.rect(x, top, x + 3, bottom - 1, 0)
    black = top + round((bottom - top) * 0.55)
    for x in (4, 8, 16):
        g.rect(x, top, x + 3, black, 0, cut=True)


def synth(g):
    """synthesizer: knobs, two faders and a display above the keys"""
    g.rect(-1, 2, 24, 20, 1.6)
    for x in (2, 5, 8):
        for y in (5, 8):
            g.oval(x, y, 1.05, cut=True)
    for x in (11, 13):
        g.rect(x, 4, x + 1, 9, 0, cut=True)
    g.rect(16, 4, 22, 9, 0.4, cut=True)
    keyboard(g, 11, 19)


def organ(g):
    """pipes over a row of stops"""
    for i, top in enumerate((5, 3, 1, 3, 5)):
        x = 2 + i * 4
        g.rect(x, top, x + 3, 13, (0.7, 0.7, 0, 0))
        g.rect(x, 10, x + 2, 11, 0, cut=True)
    g.rect(1, 14, 22, 21, (0.4, 0.4, 1.4, 1.4))
    for x in (5, 8, 11, 14, 17):
        g.rect(x, 16, x + 1, 19, 0, cut=True)


def pad(g):
    """three slow waves"""
    for y in (4.6, 11, 17.4):
        wave = []
        for quarter in range(6, 83):
            x = quarter / 4
            wave.append((x, y - 2.3 * math.sin((x - 1.4) / 19.2 * 3 * math.pi)))
        g.line(wave, 2.4)


def arp(g):
    """notes that go up"""
    for x, y in ((0.4, 16.4), (5.6, 11.1), (10.8, 5.8), (16, 0.5)):
        g.rect(x, y, x + 5.6, y + 5, 1.2)


# ---------------- Harp, winds ----------------


def harp(g):
    g.line([(4, 3), (5.4, 19.6)], 2)
    g.line([(5.4, 19.6), (18.6, 6)], 2.4)
    g.line(path("M 4 3 C 7 .6 9 2 10.5 4.4 C 12.5 7.6 16 7.8 18.6 6"), 2)
    g.line([(3.6, 20.4), (8, 20.4)], 1.9)
    for x, top, bottom in ((7.4, 3, 16.4), (10.2, 5, 13.6), (13, 7.4, 10.8)):
        g.line([(x, top), (x, bottom)], 1)


def brass(g):
    g.line([(1.8, 8), (15, 8)], 2)
    g.line([(1.8, 6.6), (1.8, 9.4)], 1.6)
    g.fill(path("M 13 7 C 17.4 7 19 5.6 20 2 L 21.4 2 L 21.4 14 L 20 14 C 19 10.4 17.4 9 13 9"))
    g.line(path("M 15 8 C 18 8 18 15 15 15 L 6.4 15 C 3.4 15 3.4 8 6.4 8"), 1.9)
    for x in (7.2, 10.7, 14.2):
        g.line([(x, 4), (x, 17)], 1.9)


def sax(g):
    g.line(
        smooth(
            [
                (1.6, 5, 1.6),
                (4, 2.6, 1.7),
                (7, 2.3, 1.9),
                (8.4, 5, 2.3),
                (8.6, 10, 3),
                (9, 15, 3.8),
                (12, 18.6, 4.4),
                (15.4, 16.4, 4.6),
                (16.6, 12, 4.6),
                (17.2, 9, 5.6),
            ]
        )
    )
    with g.at(17.4, 7.8, 12):
        g.rect(-5, -6, 5, 0, 0, cut=True)
        g.line([(-3.2, 0.4), (3.2, 0.4)], 1.6)
    for y in (7.6, 10.8, 14):
        g.line([(5.6, y), (7, y)], 1.7)


def flute(g):
    with tilted(g):
        g.rect(-1.7, -15, 1.7, 15, 1.2)
        g.rect(-2.9, -11.4, 2.9, -7, 1.7)
        g.oval(0, -9.2, 1.1, cut=True)
        g.rect(-3, -4.8, 3, -3.6, 0, cut=True)
        for y in (-0.6, 3, 6.6, 10.2):
            g.oval(0, y, 0.95, cut=True)


# ---------------- Voices, bells ----------------


def person(g, x, y, scale=1):
    """head with an open mouth, and shoulders"""
    with g.at(x, y, 0, scale):
        g.fill(path("M -5.6 11 C -5.6 6.6 -3 4.8 0 4.8 C 3 4.8 5.6 6.6 5.6 11"))
        g.oval(0, 0, 3.7)
        g.oval(0, 1, 1.4, 1.7, cut=True)


def choir(g):
    person(g, 4.2, 6.6, 0.74)
    person(g, 17.8, 6.6, 0.74)
    with g.over(1):
        person(g, 11, 8.8, 1.04)


def vocal(g):
    """a microphone on its stand"""
    g.rect(7.4, 1, 14.6, 13.4, 3.6)
    g.line([(4.2, 9.6)] + arc(11, 9.6, 6.8, 6.8, 180, 0) + [(17.8, 9.6)], 1.7)
    g.line([(11, 16.4), (11, 20.6)], 1.7)
    g.line([(7.4, 20.8), (14.6, 20.8)], 1.7)


def voice(g):
    """a speech bubble with a sound wave"""
    g.rect(1, 2, 21, 16.4, 4.4)
    g.fill([(4.6, 14.6), (4.2, 21.4), (11.4, 15.8)])
    for x, half in ((5, 1.6), (9, 4), (13, 2.4), (17, 1.6)):
        g.line([(x, 9.2 - half), (x, 9.2 + half)], 1.7, cut=True)


def bells(g):
    """five bars of a glockenspiel, two mallets"""
    for i in range(5):
        x = 1 + i * 4
        half = 7 - i * 0.9
        g.rect(x, 8 - half, x + 3, 8 + half, 1)
    with g.over(1):
        for side in (1, -1):
            with g.at(11, 0, flip=side):
                g.line([(-8.6, 21), (4.4, 14.4)], 1.5)
                g.oval(4.6, 14.4, 2)


# ---------------- Effects and buses ----------------


def star(g, x, y, radius, waist=0.2):
    """four points. waist: how far the sides are from the middle, part of the radius"""
    outline = []
    for i in range(4):
        angle, next_angle = math.radians(i * 90), math.radians(i * 90 + 90)
        middle = (angle + next_angle) / 2
        point = (x + radius * math.cos(angle), y + radius * math.sin(angle))
        next_point = (x + radius * math.cos(next_angle), y + radius * math.sin(next_angle))
        inside = (
            x + waist * radius * math.cos(middle) * 0.7,
            y + waist * radius * math.sin(middle) * 0.7,
        )
        outline += [point] + bezier(point, inside, inside, next_point)
    g.fill(outline)
    g.line(outline, 0.7, close=True)


def fx(g):
    star(g, 8.6, 12.4, 8.2)
    star(g, 17.4, 5, 4)
    star(g, 17.8, 18, 2.6)


def noise(g):
    """a zigzag that grows"""
    points = [(1, 11)]
    for i, height in enumerate((1.5, 2.4, 3.4, 4.6, 6, 7.6, 9.4)):
        points.append((3 + i * 2.7, 11 + height if i % 2 else 11 - height))
    g.line(points, 1.8)


def bus(g):
    """three lines become one"""
    for y in (3.4, 18.6):
        g.line(path(f"M 1.4 {y} C 9 {y} 6.5 11 13 11"), 1.9)
    g.line([(1.4, 11), (18, 11)], 1.9)
    g.line([(14.6, 5.8), (20, 11), (14.6, 16.2)], 2.1)


def reverb(g):
    """a source and its waves"""
    g.oval(4, 11, 2.8)
    for radius, width, angle in ((7, 2, 46), (11.4, 1.8, 43), (15.8, 1.6, 38)):
        g.line(arc(4, 11, radius, radius, -angle, angle), width)


def delay(g):
    """a ball and its smaller echoes"""
    g.oval(17.6, 11, 3.6)
    with g.over(1.2):
        g.oval(12.8, 11, 5)
    with g.over(1.2):
        g.oval(7.2, 11, 6.4)


def click(g):
    """a metronome"""
    g.fill([(7.6, 1.4), (14.4, 1.4), (18.6, 20.8), (3.4, 20.8)])
    g.line([(7.6, 1.8), (14.4, 1.8), (18.2, 20), (3.8, 20)], 1.4, close=True)
    g.line([(6, 15.2), (16, 15.2)], 1.3, cut=True)
    g.line([(11, 13), (15.4, 4)], 1.4, cut=True)


def reference(g):
    """a loudspeaker"""
    g.rect(4, 0.6, 18, 21.4, 2)
    g.oval(11, 14.2, 4.8, cut=True)
    g.oval(11, 14.2, 3)
    g.oval(11, 5.4, 2, cut=True)


# ---------------- Tiles ----------------
# The three general pictures are tiles with the drawing cut out: sound wave, notes, and the knob of
# a stack. Whole pixels, so that they are crisp at 100 %. The mixer has room for a larger tile, as
# in Logic


def tile_set(left, top, right, bottom, bars):
    """the three drawings. bars: heights of the sound wave"""
    middle_x, middle_y = (left + right) / 2, (top + bottom) / 2
    scale = (bottom - top) / 17

    def tile(g):
        g.rect(g.snap(left, True), g.snap(top), g.snap(right, True), g.snap(bottom), 3)

    def audio(g):
        tile(g)
        for i, height in enumerate(bars):
            place = i - len(bars) // 2  # the bar in the middle is 0 and twice as wide
            if place == 0:
                x, width = middle_x - 1, 2
            elif place < 0:
                x, width = middle_x + 2 * place - 1, 1
            else:
                x, width = middle_x + 2 * place, 1
            g.rect(
                g.snap(x, True),
                g.snap(middle_y - height / 2),
                g.snap(x + width, True),
                g.snap(middle_y + height / 2),
                0.4,
                cut=True,
            )

    def midi(g):
        tile(g)
        with g.at(middle_x, middle_y, 0, scale):
            g.fill([(-2.6, -4.4), (4.4, -5.8), (4.4, -3.2), (-2.6, -1.8)], cut=True)
            g.line([(-2, -3.4), (-2, 3.4)], 1.3, cut=True)
            g.line([(3.8, -4.8), (3.8, 2.2)], 1.3, cut=True)
            g.oval(-3.4, 3.7, 2.2, 1.7, cut=True, turn=-20)
            g.oval(2.4, 2.5, 2.2, 1.7, cut=True, turn=-20)

    def stack(g):
        tile(g)
        g.oval(middle_x, middle_y, 6 * scale, cut=True)
        x0, x1 = g.snap(middle_x - 1, True), g.snap(middle_x + 1, True)
        g.rect(x0, middle_y - 4.8 * scale, x1, middle_y - 1.4 * scale, 0.6)

    for draw in (audio, midi, stack):
        draw.fills_square = True
    return audio, midi, stack


audio, midi, stack = tile_set(0, 2, 22, 19, (3, 9, 5, 11, 7, 9, 3))
mixer_audio, mixer_midi, mixer_stack = tile_set(-3, 0, 25, 21, (3, 7, 11, 5, 15, 9, 13, 7, 3))
MIXER = {"audio": mixer_audio, "midi": mixer_midi, "stack": mixer_stack}

# ---------------- All of them ----------------
# The name of a function is the name of its icon. The titles and the order in the menu are in
# scripts/reapertino_track_names.lua

KEYS = [
    kick,
    snare,
    tom,
    drums,
    percussion,
    clap,
    hihat,
    cymbal,
    shaker,
    tambourine,
    loop,
    click,
    bass,
    guitar,
    acoustic_guitar,
    upright_bass,
    cello,
    violin,
    strings,
    harp,
    piano,
    keys,
    organ,
    synth,
    pad,
    arp,
    bells,
    midi,
    brass,
    sax,
    flute,
    choir,
    vocal,
    voice,
    audio,
    reference,
    fx,
    noise,
    bus,
    reverb,
    delay,
]
