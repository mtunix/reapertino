#!/usr/bin/env python3
"""Track icons: one flat symbol per instrument, dist/track_icons/ReaPertino/<key>.png (transparent, only the symbol). All drawings are original.

  python3 -B trackicons/build.py                  write the icons
  python3 -B trackicons/build.py --sheet x.png    also draw a contact sheet on tiles in track colours, at the real sizes, enlarged

CANVAS is the size of the PNG files; another size or ratio only needs that one constant: every symbol is drawn in a square of
22x22 units that is fitted into the canvas and centred. One unit is one pixel in the track header at 100% (symbol 22 px high),
so whole coordinates give crisp edges there. In the theme (theme/parts/symbols.py) there is more room at the sides: 25 units.

A drawing is a function with a Glyph g: shapes add ink, with cut=1 they take it away. House style: solid shapes, lines 1.2-2 units,
gaps 1-1.3 units, round ends. g.over() starts a part that lies in front of the rest and gets a gap around it. fit() centres the
finished symbol and shrinks it if it is larger than the square.
"""

import argparse, math, os
from contextlib import contextmanager
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), "dist", "track_icons", "ReaPertino")
CANVAS = (128, 128)
# like the sound wave of the theme (reapertino_wave.png)
INK = (20, 20, 20)
ALPHA = 215
BOX = 22


# ---- geometry
def bez(a, b, c, d, n=18):
    return [
        tuple(
            a[i] * (1 - t) ** 3
            + 3 * b[i] * t * (1 - t) ** 2
            + 3 * c[i] * t * t * (1 - t)
            + d[i] * t**3
            for i in (0, 1)
        )
        for t in (j / n for j in range(1, n + 1))
    ]


def path(s):
    """points of 'M x y  L x y  C x y x y x y' (absolute, only these)"""
    o = []
    t = s.replace(",", " ").split()
    i = 0
    c = "L"
    while i < len(t):
        if t[i] in "MLC":
            c = t[i]
            i += 1
        n = 6 if c == "C" else 2
        v = [float(x) for x in t[i : i + n]]
        i += n
        o += bez(o[-1], v[:2], v[2:4], v[4:]) if c == "C" else [tuple(v)]
    return o


def mirror(p, x=0):
    return p + [(2 * x - a, *b) for a, *b in reversed(p)]


def smooth(p, closed=False, n=10):
    """a curve through the points (Catmull-Rom); works for (x,y) and (x,y,width)"""
    m = len(p)
    o = []
    g = (lambda i: p[i % m]) if closed else (lambda i: p[min(max(i, 0), m - 1)])
    for i in range(m if closed else m - 1):
        a, b, c, d = (g(i + k) for k in (-1, 0, 1, 2))
        for j in range(n):
            t = j / n
            o.append(
                tuple(
                    0.5
                    * (
                        2 * q
                        + (r - w) * t
                        + (2 * w - 5 * q + 4 * r - s) * t * t
                        + (3 * q - w - 3 * r + s) * t**3
                    )
                    for w, q, r, s in zip(a, b, c, d)
                )
            )
    return o if closed else o + [tuple(p[-1])]


def arc(cx, cy, rx, ry, a, b, n=48):
    return [
        (
            cx + rx * math.cos(math.radians(a + (b - a) * i / n)),
            cy + ry * math.sin(math.radians(a + (b - a) * i / n)),
        )
        for i in range(n + 1)
    ]


class Glyph:
    def __init__(s, w, h):
        s.f = min(w, h) / BOX
        s.im = Image.new("L", (w, h), 0)
        s.m = (s.f, 0, 0, s.f, (w - BOX * s.f) / 2, (h - BOX * s.f) / 2)
        s.px = 0

    def snap(s, v, across=0):
        """to whole pixels, when the size is known"""
        o = s.m[4] / s.f * s.px if across else 0
        return (math.floor(v * s.px + o + 0.5) - o) / s.px if s.px else v

    def xy(s, p):
        a, b, c, d, e, f = s.m
        return [(a * x + c * y + e, b * x + d * y + f) for x, y in p]

    @property
    def k(s):
        return math.hypot(s.m[0], s.m[1])

    @contextmanager
    def at(s, x, y, rot=0, k=1, flip=1):
        """draw with the origin at x,y, turned by rot degrees (clockwise) and scaled"""
        o = s.m
        a, b, c, d, e, f = o
        q = math.radians(rot)
        C, S = math.cos(q) * k, math.sin(q) * k
        s.m = (
            (a * C + c * S) * flip,
            (b * C + d * S) * flip,
            c * C - a * S,
            d * C - b * S,
            a * x + c * y + e,
            b * x + d * y + f,
        )
        yield s
        s.m = o

    @contextmanager
    def over(s, gap=1.1):
        """what is drawn inside lies in front: the ink behind it gets a gap around it"""
        back = s.im
        s.im = Image.new("L", back.size, 0)
        yield s
        r = gap * s.f / 1.5
        halo = s.im.filter(ImageFilter.GaussianBlur(r)).point(lambda v: 0 if v >= 17 else 255)
        back.paste(0, mask=halo.point(lambda v: 255 - v))
        back.paste(255, mask=s.im)
        s.im = back

    def fill(s, p, cut=0):
        ImageDraw.Draw(s.im).polygon(s.xy(p), fill=0 if cut else 255)

    def line(s, p, w=1.8, cut=0, close=False, flat=False):
        """a line with round ends; points may carry their own width: (x,y,w)"""
        d = ImageDraw.Draw(s.im)
        v = 0 if cut else 255
        if close:
            p = p + p[:1]
        q = s.xy([a[:2] for a in p])
        r = [(a[2] if len(a) > 2 else w) * s.k / 2 for a in p]
        for i, ((x, y), t) in enumerate(zip(q, r)):
            if not (flat and i in (0, len(q) - 1)):
                d.ellipse((x - t, y - t, x + t, y + t), fill=v)
        for (x, y), (X, Y), t, T in zip(q, q[1:], r, r[1:]):
            l = math.hypot(X - x, Y - y)
            if l:
                n, m = (y - Y) / l, (X - x) / l
                d.polygon(
                    [
                        (x + n * t, y + m * t),
                        (X + n * T, Y + m * T),
                        (X - n * T, Y - m * T),
                        (x - n * t, y - m * t),
                    ],
                    fill=v,
                )

    def oval(s, x, y, rx, ry=None, cut=0, rot=0):
        with s.at(x, y, rot):
            s.fill(arc(0, 0, rx, ry or rx, 0, 360, 72), cut)

    def rect(s, x0, y0, x1, y1, r=0.6, cut=0):
        """rounded box; r one radius or four (top left, top right, bottom right, bottom left)"""
        # polygons are filled up to and including the last point
        if s.px:
            x1 -= 0.9 / s.k
            y1 -= 0.9 / s.k
        r = r if isinstance(r, tuple) else (r,) * 4
        p = []
        for (x, y, a), q in zip(((x0, y0, 180), (x1, y0, 270), (x1, y1, 0), (x0, y1, 90)), r):
            p += (
                arc(x + (q if x == x0 else -q), y + (q if y == y0 else -q), q, q, a, a + 90, 10)
                if q
                else [(x, y)]
            )
        s.fill(p, cut)


# ---- the drawings, x 0..22, y 0..22
def kick(g):
    """from the front: hoop, head with the hole for the microphone, two spurs, the pedal"""
    for x in (1, -1):
        with g.at(11, 0, flip=x):
            g.line([(7, 16.6), (10.6, 20.8)], 1.7)
    with g.over(0.8):
        g.oval(11, 10.2, 9.9)
    g.oval(11, 10.2, 8.5, cut=1)
    g.oval(11, 10.2, 7.3)
    g.oval(14, 12.6, 2.3, cut=1)
    with g.over(0.8):
        g.rect(9.9, 17.6, 12.1, 21.2, 0.5)


def shell(g, x, rx, ry, top, bottom, lugs, gap=1.2):
    """a drum seen from slightly above: head, gap, shell"""
    g.fill(arc(x, top, rx, ry, 180, 360) + arc(x, bottom, rx, ry, 0, 180))
    g.line(arc(x, top + 0.1, rx + 0.4, ry, 0, 180), gap, 1, flat=True)
    for l in lugs:
        y = ry * math.sqrt(max(0, 1 - (l / rx) ** 2))
        g.line([(x + l, top + y + 2.4), (x + l, bottom + y - 1.9)], 1.2, 1)


def snare(g):
    """head and two hoops, a wide low shell with its screws"""
    drum(g, 11, 11.8, 3.5, 6.6, 15.2, (-9.2, -5.2, 0, 5.2, 9.2))


def drum(g, x, rx, ry, top, bottom, lugs):
    """a drum seen from slightly above: a ring with the head in it, the shell with screws, the lower hoop"""
    g.fill(arc(x, top + 1.6, rx, ry, 180, 360) + arc(x, bottom + 1.8, rx, ry, 0, 180))
    g.oval(x, top + 0.4, rx - 1.1, ry - 1, cut=1)
    g.oval(x, top + 0.4, rx - 2, ry - 1.8)
    for y in (top + 3.1, bottom):
        g.line(arc(x, y, rx + 0.4, ry, 0, 180), 0.9, 1, flat=True)
    for l in lugs:
        y = ry * math.sqrt(max(0, 1 - (l / rx) ** 2))
        g.line([(x + l, top + y + 5), (x + l, bottom + y - 1.7)], 1, 1)


def tom(g):
    drum(g, 11, 8.4, 2.9, 2.4, 16.6, (-5.2, 0, 5.2))


def drums(g):
    """the whole kit from the front"""
    for x in (1, -1):
        with g.at(11, 0, flip=x):
            g.line([(10, 2.6), (10, 20.4)], 1)
            g.line([(8.2, 21), (10, 18.4), (11.8, 21)], 1)
            g.line([(5.4, 2.4), (12.6, 1.2)], 1.3)
            with g.over(0.8):
                g.rect(6.6, 10.4, 12.4, 15.6, 0.8)
            g.line([(6, 12), (13, 12)], 0.8, 1)
            with g.over(0.8):
                with g.at(3.7, 6, -6):
                    g.rect(-3.1, -2.7, 3.1, 2.6, 0.8)
                    g.line([(-4, -1), (4, -1)], 0.8, 1)
    with g.over(0.9):
        g.oval(11, 14.9, 6.3)
    g.line(arc(11, 14.9, 4.6, 4.6, 0, 360), 0.9, 1)


def hihat(g):
    """two cymbals on their stand"""
    g.rect(10, 0.4, 12, 20, 0.6)
    g.line([(5.4, 21), (11, 17.6), (16.6, 21)], 1.5)
    p = mirror(path("M 0 -4.6 C 1.6 -4.6 2.4 -4 2.8 -3 C 6 -2.6 10 -1.5 12.4 -.5 L 12.4 .1"), 0)
    with g.over(0.8):
        with g.at(11, 8):
            g.fill(p)
    with g.over(0.8):
        with g.at(11, 9.8):
            g.fill([(x, -y * 0.72) for x, y in p])


def cymbal(g):
    """a crash cymbal, tilted, with its bell"""
    g.line([(11.6, 10), (11.6, 21.2)], 1.4)
    with g.over(0.9):
        with g.at(11, 9.6, -18):
            g.oval(0, 0, 12.4, 4.6)
            g.line(arc(0, -1.2, 4.6, 2.1, -30, 210), 1, 1)
            g.line([(0, -3), (0, -5.6)], 1.6)
            g.fill(arc(0, -1.3, 3.4, 2.6, 180, 360) + arc(0, -1.3, 3.4, 1.2, 0, 180))


def hand(g):
    """a flat hand, fingers up, thumb at the right"""
    for x, y in ((-3.6, -4.8), (-1.2, -6.6), (1.2, -6.4), (3.6, -4.4)):
        g.line([(x, 2), (x, y)], 1.75)
    g.rect(-4.5, -0.4, 4.5, 6, (0.5, 0.5, 3, 3))
    g.line([(3.6, 3.6), (6.2, -0.2)], 2)


def clap(g):
    with g.at(9, 11.5, -38):
        hand(g)
    with g.over(1):
        with g.at(13, 13.6, -22):
            hand(g)
    for a, b in (((12.6, 4), (12.2, 1)), ((16.2, 4.2), (17.6, 1.4)), ((19, 6.4), (21.2, 4.6))):
        g.line([a, b], 1.5)


def percussion(g):
    for x, r, b in ((6.3, 5.4, 17.5), (16.6, 4.6, 16)):
        t = 6
        g.fill(arc(x, t, r, 2, 180, 360) + arc(x, b, r * 0.72, 1.4, 0, 180))
        g.line(arc(x, t, r + 0.4, 2, 0, 180), 1.1, 1, flat=True)
    g.rect(10.6, 10, 13, 13, 0)


def maraca(g):
    g.line([(0, 3, 2.4), (0, 13.6, 2)])
    g.fill(
        smooth(
            [
                (0, -5.6),
                (3.6, -4.2),
                (4.6, -0.6),
                (3, 3.2),
                (1.2, 5.4),
                (-1.2, 5.4),
                (-3, 3.2),
                (-4.6, -0.6),
                (-3.6, -4.2),
            ],
            True,
        )
    )
    g.line([(-5, 1), (0, 1.9), (5, 1)], 1.1, 1)


def shaker(g):
    """one maraca, and what it does"""
    with g.at(12.4, 8.6, 45, 1.16):
        maraca(g)
    for r in (8.6, 11.6):
        g.line(arc(12.4, 8.6, r, r, 196, 236), 1.2)


def tambourine(g):
    with g.at(11, 11, -14, 0.96):
        g.fill(arc(0, -3.6, 10.4, 4.4, 180, 360) + arc(0, 3, 10.4, 4.8, 0, 180))
        g.oval(0, -3.6, 8.6, 2.8, cut=1)
        for x in (-6.2, 0, 6.2):
            y = 3.7 - (x != 0) * 1.1
            g.rect(x - 2.3, y - 2, x + 2.3, y + 2, 0.6, 1)
            g.oval(x, y, 1.2, 2.2)


def loop(g):
    for r in (0, 180):
        with g.at(11, 11, r):
            g.line(arc(0, 0, 9, 9, 200, 322), 1.9)
            g.fill([(9.9, -2.2), (9.6, -8.6), (4, -4.4)])
    for x, h in ((-3.6, 1.6), (0, 3.8), (3.6, 2.4)):
        g.line([(11 + x, 11 - h), (11 + x, 11 + h)], 1.9)


@contextmanager
def tilted(g, k=1, flip=1, x=11, y=11, rot=45):
    with g.at(x, y, rot * flip, k, flip):
        yield


def pegs(g, ys, xs, w=1.3):
    for y in ys:
        for x in xs:
            g.line([(0, y), (x, y)], w)


def bass(g):
    with tilted(g, 1, -1):
        g.line([(0, 2), (0, -11)], 2.1)
        g.fill(
            [(-1.05, -9.4), (-1.6, -10.4), (-1.6, -14.4), (1.9, -14.4), (1.9, -10.4), (1.05, -9.4)]
        )
        pegs(g, (-13.6, -11.2), (3.4,), 1.4)
        g.fill(
            smooth(
                [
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
                ],
                True,
            )
        )
        g.line([(-1.9, 7.2), (1.9, 7.2)], 1.5, 1)


def guitar(g):
    with tilted(g):
        g.line([(0, 2), (0, -11)], 1.8)
        g.fill(
            path(
                "M -.9 -10.5 L -1.5 -11.6 L -1.2 -15.4 C 0 -16 1.4 -15.6 1.9 -14.4 C 1.8 -12.5 1 -12 .9 -10.5"
            )
        )
        g.fill(
            smooth(
                [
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
                ],
                True,
            )
        )
        for y in (4.2, 7):
            g.line([(-1.9, y), (1.9, y)], 1.2, 1)


def acoustic_guitar(g):
    with tilted(g):
        g.line([(0, 0), (0, -11)], 1.8)
        g.rect(-1.7, -15.4, 1.7, -10.6, 0.6)
        g.fill(
            smooth(
                mirror(
                    [
                        (0, -2),
                        (3.2, -1.5),
                        (4.3, 0.6),
                        (3.7, 3.1),
                        (5.6, 6),
                        (5.4, 9.4),
                        (3, 11.8),
                        (0, 12.2),
                    ]
                ),
                True,
            )
        )
        g.oval(0, 2.9, 1.8, cut=1)
        g.line([(-2, 8.6), (2, 8.6)], 1.2, 1)


def fiddle(g, sh=0):
    """body of the violin family, about 11 wide and 15 high around 0,0; sh: sloping shoulders (double bass)"""
    r = path("M .8 -9 C .9 -6 4.6 -6 4.5 -2.4" if sh else "M 0 -7.2 C 3 -7.2 4.5 -5.6 4.4 -2.4")
    r += path("M 4.5 -2.2 C 3 -1.4 3 .8 4.7 1.6 C 6.2 3.4 6 7.6 0 7.6")
    g.fill(mirror(r))


def violin(g):
    with tilted(g):
        with g.at(0, 5, 0, 1.06):
            fiddle(g)
        with g.over(0.8):
            g.line([(0, 4), (0, -13.4)], 1.7)
        pegs(g, (-12.8, -10.6), (-2.3, 2.3), 1.3)
        g.oval(0, -14, 1.5)
        g.line([(-2, 7.4), (2, 7.4)], 1.2, 1)


def strings(g):
    g.line([(2, 2), (20, 20)], 1.6)
    with g.over(1):
        with tilted(g):
            with g.at(0, 5.4, 0, 0.98):
                fiddle(g)
            g.line([(0, 4), (0, -13)], 1.8)
            pegs(g, (-12,), (-2.4, 2.4), 1.4)
            g.oval(0, -13.8, 1.5)
            g.line([(-2, 7.6), (2, 7.6)], 1.2, 1)


def cello(g):
    g.line([(9, 16), (9, 21.3)], 1.5)
    with g.at(9, 11.6, 0, 1.08):
        fiddle(g)
    with g.over(0.8):
        g.line([(9, 12.6), (9, 1.6)], 1.8)
    g.line([(7, 2.8), (11, 2.8)], 1.3)
    g.line([(7.2, 15.6), (10.8, 15.6)], 1.2, 1)
    g.line([(18.4, 1.6), (18.4, 20.4)], 1.6)
    g.line([(18.4, 18), (19.4, 18)], 1.8)


def upright_bass(g):
    g.line([(11, 16), (11, 21.4)], 1.5)
    with g.at(11, 12.2, 0, 1.12):
        fiddle(g, 1)
    with g.over(0.8):
        g.line([(11, 13), (11, 1.2)], 1.8)
    g.line([(9, 2), (13, 2)], 1.2)
    g.line([(9, 4.2), (13, 4.2)], 1.2)
    g.line([(9, 16.4), (13, 16.4)], 1.2, 1)


def piano(g):
    g.fill(path("M 4.6 9.6 L 6.4 1.4 C 11.5 1.2 11 5 15 5.6 C 18.6 6 20.2 7.6 20.8 9.6"))
    g.rect(1, 11, 21, 14.6, (0.6, 0.6, 1.6, 0.6))
    g.rect(0, 10.2, 3.6, 12.4, 0, 1)
    g.rect(1, 12.4, 5, 14.6, 0.5)
    for x in (4, 18.2):
        g.line([(x, 14), (x, 20.6)], 1.7)
    g.rect(10, 14, 12, 19, 0.4)


def keybed(g, x0, y0, x1, y1, n, bl, w=1.5):
    """keyboard: frame, gaps between the white keys, black keys; n white keys, black keys after those in bl"""
    g.rect(x0, y0, x1, y1, 1.4)
    g.rect(x0 + w, y0 + w, x1 - w, y1 - w, 0.3, 1)
    p = (x1 - x0 - w) / n
    for i in range(1, n):
        x = x0 + w / 2 + p * i
        g.rect(x - 0.5, y0 + w, x + 0.5, y1 - w, 0)
        if i in bl:
            g.rect(x - 1.3, y0 + w, x + 1.3, y0 + (y1 - y0) * 0.6, 0.4)


def keys(g):
    """electric piano on its legs"""
    for x in (1, -1):
        with g.at(11.5, 0, flip=x):
            g.line([(8.8, 12), (10.6, 21)], 1.4)
    g.rect(2, 16, 21, 17, 0)
    with g.over(0.8):
        g.rect(-1, 1, 24, 13, 1.4)
    g.rect(1, 3, 7, 4, 0, 1)
    g.rect(17, 3, 19, 4, 0, 1)
    g.rect(20, 3, 22, 4, 0, 1)
    whites(g, 5, 12)


def whites(g, y0, y1):
    """five white keys in a hole of the case, black ones between them. Whole pixels"""
    g.rect(1, y0, 22, y1, 0, 1)
    for x in (2, 6, 10, 14, 18):
        g.rect(x, y0, x + 3, y1 - 1, 0)
    for x in (4, 8, 16):
        g.rect(x, y0, x + 3, y0 + round((y1 - y0) * 0.55), 0, 1)


def synth(g):
    """synthesizer: knobs, two faders and a display above the keys"""
    g.rect(-1, 2, 24, 20, 1.6)
    for x in (2, 5, 8):
        for y in (5, 8):
            g.oval(x, y, 1.05, cut=1)
    for x in (11, 13):
        g.rect(x, 4, x + 1, 9, 0, 1)
    g.rect(16, 4, 22, 9, 0.4, 1)
    whites(g, 11, 19)


def organ(g):
    for i, h in enumerate((5, 3, 1, 3, 5)):
        x = 2 + i * 4
        g.rect(x, h, x + 3, 13, (0.7, 0.7, 0, 0))
        g.rect(x, 10, x + 2, 11, 0, 1)
    g.rect(1, 14, 22, 21, (0.4, 0.4, 1.4, 1.4))
    for x in (5, 8, 11, 14, 17):
        g.rect(x, 16, x + 1, 19, 0, 1)


def pad(g):
    for y in (4.6, 11, 17.4):
        g.line(
            [(x / 4, y - 2.3 * math.sin((x / 4 - 1.4) / 19.2 * 3 * math.pi)) for x in range(6, 83)],
            2.4,
        )


def arp(g):
    for x, y in ((0.4, 16.4), (5.6, 11.1), (10.8, 5.8), (16, 0.5)):
        g.rect(x, y, x + 5.6, y + 5, 1.2)


def harp(g):
    g.line([(4, 3), (5.4, 19.6)], 2)
    g.line([(5.4, 19.6), (18.6, 6)], 2.4)
    g.line(path("M 4 3 C 7 .6 9 2 10.5 4.4 C 12.5 7.6 16 7.8 18.6 6"), 2)
    g.line([(3.6, 20.4), (8, 20.4)], 1.9)
    for x, a, b in ((7.4, 3, 16.4), (10.2, 5, 13.6), (13, 7.4, 10.8)):
        g.line([(x, a), (x, b)], 1)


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
        g.rect(-5, -6, 5, 0, 0, 1)
        g.line([(-3.2, 0.4), (3.2, 0.4)], 1.6)
    for y in (7.6, 10.8, 14):
        g.line([(5.6, y), (7, y)], 1.7)


def flute(g):
    with tilted(g):
        g.rect(-1.7, -15, 1.7, 15, 1.2)
        g.rect(-2.9, -11.4, 2.9, -7, 1.7)
        g.oval(0, -9.2, 1.1, cut=1)
        g.rect(-3, -4.8, 3, -3.6, 0, 1)
        for y in (-0.6, 3, 6.6, 10.2):
            g.oval(0, y, 0.95, cut=1)


def person(g, x, y, k=1):
    with g.at(x, y, 0, k):
        g.fill(path("M -5.6 11 C -5.6 6.6 -3 4.8 0 4.8 C 3 4.8 5.6 6.6 5.6 11"))
        g.oval(0, 0, 3.7)
        g.oval(0, 1, 1.4, 1.7, cut=1)


def choir(g):
    person(g, 4.2, 6.6, 0.74)
    person(g, 17.8, 6.6, 0.74)
    with g.over(1):
        person(g, 11, 8.8, 1.04)


def vocal(g):
    g.rect(7.4, 1, 14.6, 13.4, 3.6)
    g.line([(4.2, 9.6)] + arc(11, 9.6, 6.8, 6.8, 180, 0) + [(17.8, 9.6)], 1.7)
    g.line([(11, 16.4), (11, 20.6)], 1.7)
    g.line([(7.4, 20.8), (14.6, 20.8)], 1.7)


def voice(g):
    g.rect(1, 2, 21, 16.4, 4.4)
    g.fill([(4.6, 14.6), (4.2, 21.4), (11.4, 15.8)])
    for x, h in ((5, 1.6), (9, 4), (13, 2.4), (17, 1.6)):
        g.line([(x, 9.2 - h), (x, 9.2 + h)], 1.7, 1)


def bells(g):
    for i in range(5):
        x = 1 + i * 4
        h = 7 - i * 0.9
        g.rect(x, 8 - h, x + 3, 8 + h, 1)
    with g.over(1):
        for x in (1, -1):
            with g.at(11, 0, flip=x):
                g.line([(-8.6, 21), (4.4, 14.4)], 1.5)
                g.oval(4.6, 14.4, 2)


def star(g, x, y, r, q=0.2):
    p = []
    for i in range(4):
        a, b = math.radians(i * 90), math.radians(i * 90 + 90)
        P = (x + r * math.cos(a), y + r * math.sin(a))
        Q = (x + r * math.cos(b), y + r * math.sin(b))
        m = (x + q * r * math.cos((a + b) / 2) * 0.7, y + q * r * math.sin((a + b) / 2) * 0.7)
        p += [P] + bez(P, m, m, Q)
    g.fill(p)
    g.line(p, 0.7, close=True)


def fx(g):
    star(g, 8.6, 12.4, 8.2)
    star(g, 17.4, 5, 4)
    star(g, 17.8, 18, 2.6)


def noise(g):
    a = (1.5, 2.4, 3.4, 4.6, 6, 7.6, 9.4)
    p = [(1, 11)]
    for i, h in enumerate(a):
        p.append((3 + i * 2.7, 11 - h * (-1 if i % 2 else 1)))
    g.line(p, 1.8)


def bus(g):
    for y in (3.4, 18.6):
        g.line(path(f"M 1.4 {y} C 9 {y} 6.5 11 13 11"), 1.9)
    g.line([(1.4, 11), (18, 11)], 1.9)
    g.line([(14.6, 5.8), (20, 11), (14.6, 16.2)], 2.1)


def reverb(g):
    g.oval(4, 11, 2.8)
    for r, w, a in ((7, 2, 46), (11.4, 1.8, 43), (15.8, 1.6, 38)):
        g.line(arc(4, 11, r, r, -a, a), w)


def delay(g):
    g.oval(17.6, 11, 3.6)
    with g.over(1.2):
        g.oval(12.8, 11, 5)
    with g.over(1.2):
        g.oval(7.2, 11, 6.4)


def click(g):
    g.fill([(7.6, 1.4), (14.4, 1.4), (18.6, 20.8), (3.4, 20.8)])
    g.line([(7.6, 1.8), (14.4, 1.8), (18.2, 20), (3.8, 20)], 1.4, close=True)
    g.line([(6, 15.2), (16, 15.2)], 1.3, 1)
    g.line([(11, 13), (15.4, 4)], 1.4, 1)


def reference(g):
    g.rect(4, 0.6, 18, 21.4, 2)
    g.oval(11, 14.2, 4.8, cut=1)
    g.oval(11, 14.2, 3)
    g.oval(11, 5.4, 2, cut=1)


def tiled(x0, y0, x1, y1, bars):
    """the three general pictures are tiles with the drawing cut out: sound wave, notes, and the knob of a stack. Whole pixels, so that they are crisp at 100%"""
    n = len(bars) // 2
    x, y = (x0 + x1) / 2, (y0 + y1) / 2
    z = (y1 - y0) / 17

    def back(g):
        g.rect(g.snap(x0, 1), g.snap(y0), g.snap(x1, 1), g.snap(y1), 3)

    def audio(g):
        back(g)
        for i, h in enumerate(bars):
            j = i - n
            q = x + (-1 if j == 0 else 2 * j - 1 if j < 0 else 2 * j)
            g.rect(
                g.snap(q, 1),
                g.snap(y - h / 2),
                g.snap(q + (2 if j == 0 else 1), 1),
                g.snap(y + h / 2),
                0.4,
                1,
            )

    def midi(g):
        back(g)
        with g.at(x, y, 0, z):
            g.fill([(-2.6, -4.4), (4.4, -5.8), (4.4, -3.2), (-2.6, -1.8)], 1)
            g.line([(-2, -3.4), (-2, 3.4)], 1.3, 1)
            g.line([(3.8, -4.8), (3.8, 2.2)], 1.3, 1)
            g.oval(-3.4, 3.7, 2.2, 1.7, 1, -20)
            g.oval(2.4, 2.5, 2.2, 1.7, 1, -20)

    def stack(g):
        back(g)
        g.oval(x, y, 6 * z, cut=1)
        g.rect(g.snap(x - 1, 1), y - 4.8 * z, g.snap(x + 1, 1), y - 1.4 * z, 0.6)

    for f in (audio, midi, stack):
        f.fixed = 1
    return audio, midi, stack


audio, midi, stack = tiled(0, 2, 22, 19, (3, 9, 5, 11, 7, 9, 3))
# the mixer has room for a larger tile, as in Logic
MIXER = dict(zip(("audio", "midi", "stack"), tiled(-3, 0, 25, 21, (3, 7, 11, 5, 15, 9, 13, 7, 3))))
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


# ----
def fit(fn, w=25, h=21.6):
    """scale and shift that keep a symbol inside its square and centred; whole units if it is not scaled, so that crisp edges stay crisp"""
    if hasattr(fn, "fixed"):
        return 1, 0, 0
    g = Glyph(320, 320)
    g.f, g.m = 10, (10, 0, 0, 10, 50, 50)
    fn(g)
    a, b, c, d = ((v - 50) / 10 for v in g.im.getbbox())
    k = min(1, w / (c - a), h / (d - b))
    return (
        (k, 11 - (a + c) / 2 * k, 11 - (b + d) / 2 * k)
        if k < 0.98
        else (1, round((11 - (a + c) / 2) * 0.75), round((11 - (b + d) / 2) * 0.75))
    )


def mask(fn, size, k):
    """the drawing as it stands in track headers and mixer strips, at the scale k: 1 where it has colour"""
    n = 8
    g = Glyph(size[0] * n, size[1] * n)
    g.f = k * n
    g.px = k
    g.m = (g.f, 0, 0, g.f, (g.im.width - BOX * g.f) / 2, (g.im.height - BOX * g.f) / 2)
    q, x, y = fit(fn)
    with g.at(x, y, 0, q):
        fn(g)
    return g.im.resize(size, Image.BOX)


def icon(fn, size=CANVAS):
    n = max(1, math.ceil(640 / min(size)))
    g = Glyph(size[0] * n, size[1] * n)
    k, x, y = fit(fn, 21.9, 21.9)
    with g.at(x, y, 0, k):
        fn(g)
    o = Image.new("RGBA", size, INK + (0,))
    o.putalpha(g.im.resize(size, Image.BOX).point(lambda v: round(v * ALPHA / 255)))
    return o


def sheet(name):
    """every icon in the track header (32x26), a low row (24x16) and the mixer (31x22) at 100%, enlarged 4x, and in the header at 200%, enlarged 2x"""
    cols = [
        tuple(bytes.fromhex(c))
        for c in ("F29A38", "E8C93C", "4FC25B", "4A90E8", "A878E6", "8E2A24")
    ]
    bg = (40, 40, 40)
    font = ImageFont.load_default(20)
    W, H = 510, 146
    n = 4
    im = Image.new("RGB", (W * n, H * math.ceil(len(KEYS) / n)), bg)

    def tile(w, h, r, c, ic, s):
        t = Image.new("L", (w * 8, h * 8), 0)
        ImageDraw.Draw(t).rounded_rectangle((0, 0, w * 8 - 1, h * 8 - 1), r * 8, fill=255)
        o = Image.new("RGBA", (w, h), bg + (255,))
        o.paste(c, mask=t.resize((w, h), Image.BOX))
        q = ic.resize((round(s * ic.width / ic.height), s), Image.LANCZOS)
        o.alpha_composite(q, ((w - q.width) // 2, (h - s) // 2))
        return o

    for i, fn in enumerate(KEYS):
        x, y = i % n * W, i // n * H
        ic = icon(fn)
        X = x + 10
        for j, (w, h, r, s, k, z) in enumerate(
            (
                (32, 26, 5, 22, 0, 4),
                (64, 52, 10, 44, 2, 2),
                (31, 22, 5, 18, 4, 4),
                (24, 16, 4, 14, 3, 4),
            )
        ):
            t = tile(w, h, r, cols[(i + k) % 6], ic, s).resize((w * z, h * z), Image.NEAREST)
            im.paste(t, (X, y + 8 + (104 - t.height) // 2), t)
            X += t.width + 8
        ImageDraw.Draw(im).text((x + 10, y + 116), fn.__name__, font=font, fill=(200, 200, 200))
    im.save(name)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--out", default=OUT)
    a.add_argument("--sheet")
    a = a.parse_args()
    os.makedirs(a.out, exist_ok=True)
    for fn in KEYS:
        icon(fn).save(f"{a.out}/{fn.__name__}.png", optimize=True)
    if a.sheet:
        sheet(a.sheet)
    print(f"{len(KEYS)} icons {CANVAS[0]}x{CANVAS[1]} -> {a.out}")


if __name__ == "__main__":
    main()
