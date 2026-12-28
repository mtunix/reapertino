"""Own line icons, drawn in an 18 x 18 box (origin top left). Used by the control bar (transport.py) and by the toolbars (menus/build.py).

  draw(d, 'mixer', x, y, colour, size=18, cut=background)   d is a kit.Pen, x/y the top left corner of the box
`cut` is the colour behind the icon, for shapes that overlap another one."""

import math
from kit import Pen, mix

LW = 1.35


def sub(d, x, y, s):
    return Pen(d.im, d.f * s, d.ox / s + x / s, d.oy / s + y / s)


def ln(d, pts, c, lw=LW, cap=True):
    """polyline with round joints and ends"""
    d.line(pts, c, lw)
    if cap:
        for x, y in pts if len(pts) > 2 else (pts[0], pts[-1]):
            dot(d, x, y, lw / 2, c)


def dot(d, x, y, r, c):
    d.oval(x - r, y - r, x + r, y + r, c)


def ring(d, x, y, r, c, lw=LW):
    d.oval(x - r, y - r, x + r, y + r, None, c, lw)


def frame(d, x0, y0, x1, y1, c, r=2, lw=LW):
    d.rect(x0, y0, x1, y1, None, r, c, lw)


def curve(f, a, b, n=28):
    return [f(a + (b - a) * i / n) for i in range(n + 1)]


def bez(p0, p1, p2, p3, n=24):
    return curve(
        lambda t: tuple(
            (1 - t) ** 3 * a + 3 * (1 - t) ** 2 * t * b + 3 * (1 - t) * t * t * e + t**3 * g
            for a, b, e, g in zip(p0, p1, p2, p3)
        ),
        0,
        1,
        n,
    )


def rot(pts, a, cx=9, cy=9):
    s, k = math.sin(math.radians(a)), math.cos(math.radians(a))
    return [(cx + (x - cx) * k - (y - cy) * s, cy + (x - cx) * s + (y - cy) * k) for x, y in pts]


def head(d, x, y, a, c, s=3):
    """solid arrow head with its tip at x,y pointing to angle a (0 = right, 90 = down)"""
    d.poly(rot([(x, y), (x - s * 1.25, y - s * 0.95), (x - s * 1.25, y + s * 0.95)], a, x, y), c)


def note(d, x, y, c, s=1.0):
    """beamed quaver pair, x,y = foot of the left note"""
    d.oval(x - 1.7 * s, y - 1.2 * s, x + 1.1 * s, y + 1.1 * s, c)
    d.oval(x + 3 * s, y - 2 * s, x + 5.8 * s, y + 0.3 * s, c)
    d.poly(
        [
            (x + 0.2 * s, y - 6.6 * s),
            (x + 5.8 * s, y - 7.8 * s),
            (x + 5.8 * s, y - 5.7 * s),
            (x + 0.2 * s, y - 4.5 * s),
        ],
        c,
    )
    d.rect(x + 0.1 * s, y - 6.4 * s, x + 1.1 * s, y, c)
    d.rect(x + 4.8 * s, y - 7.4 * s, x + 5.8 * s, y - 0.9 * s, c)


# ---------- transport ----------
def i_rew(d, c, b):
    d.poly([(9, 3), (9, 15), (-1.1, 9)], c)
    d.poly([(19.1, 3), (19.1, 15), (9, 9)], c)


def i_fwd(d, c, b):
    d.poly([(-1.1, 3), (-1.1, 15), (9, 9)], c)
    d.poly([(9, 3), (9, 15), (19.1, 9)], c)


def i_stop(d, c, b):
    d.rect(3, 3, 15, 15, c, 1)


def i_play(d, c, b):
    ln(d, [(4.5, 3.4), (4.5, 14.6), (14.4, 9), (4.5, 3.4)], c, 1.2)
    d.poly([(4.2, 3), (4.2, 15), (14.6, 9)], c)


def i_pause(d, c, b):
    d.rect(4, 3.5, 7.6, 14.5, c, 0.8)
    d.rect(10.4, 3.5, 14, 14.5, c, 0.8)


def i_rec(d, c, b):
    dot(d, 9, 9, 7.5, c)


def i_capture(d, c, b):
    frame(d, 2.2, 2.2, 15.8, 15.8, mix(b, (255, 255, 255), 0.78), 2.2, 1.2)
    dot(d, 9, 9, 2.9, c)


def i_takes(d, c, b):
    for a in range(0, 360, 60):
        d.arc(2, 2, 16, 16, a + 7, a + 53, c, 1.5)
    dot(d, 9, 9, 3.3, c)


def i_cycle(d, c, b, x0=1.6, x1=16.4):
    ln(
        d,
        [(x0, 8.8), (x0, 7.6)]
        + curve(
            lambda t: (x0 + 2.4 - 2.4 * math.cos(t), 7.6 - 2.4 * math.sin(t)), 0, math.pi / 2, 8
        )
        + [(x1 - 5, 5.2)],
        c,
        1.25,
    )
    head(d, x1 - 1.4, 5.2, 0, c, 3)
    ln(
        d,
        [(x1, 9.2), (x1, 10.4)]
        + curve(
            lambda t: (x1 - 2.4 + 2.4 * math.cos(t), 10.4 + 2.4 * math.sin(t)), 0, math.pi / 2, 8
        )
        + [(x0 + 5, 12.8)],
        c,
        1.25,
    )
    head(d, x0 + 1.4, 12.8, 180, c, 3)


# ---------- views ----------
def i_library(d, c, b):
    frame(d, -0.2, 1.5, 14.4, 13.2, c, 2.2, 1.2)
    d.rect(2.6, 4.1, 18.3, 16.5, b, 2.4)
    d.rect(3.3, 4.8, 18.3, 16.5, c, 2)
    note(d, 9.5, 14, b, 0.9)


def i_inspector(d, c, b):
    d.rect(2, 2, 16.1, 8.6, c, 3.3)
    d.rect(3.1, 3.1, 15, 7.5, b, 2.2)
    d.rect(3.7, 3.6, 9.4, 7, c, 1.7)
    d.rect(2, 10, 16.1, 16.1, c, 3.05)
    d.rect(8.8, 11.3, 14.7, 14.8, b, 1.75)


def i_help(d, c, b):
    ring(d, 9, 9, 7.45, c, 1.25)
    d.text(9, 9.1, "?", 11, c)


def i_toolbar(d, c, b):
    frame(d, 0.3, 2.2, 17.7, 15.8, c, 2.3, 1.25)
    ln(d, [(1, 5.4), (17, 5.4)], c, 1.15, False)
    ln(d, [(9, 7.4), (9, 12.4)], c, 1.2)
    ln(d, [(6.4, 10.1), (9, 12.7), (11.6, 10.1)], c, 1.2)


def i_smart(d, c, b):
    ring(d, 9, 9.9, 5.2, c, 1.3)
    ln(d, [(9, 9.6), (9, 5.4)], c, 1.3)
    for a in range(135, 406, 45):
        dot(d, 9 + 7.8 * math.cos(math.radians(a)), 9.9 + 7.8 * math.sin(math.radians(a)), 0.85, c)


def i_mixer(d, c, b):
    for x, y in ((3.4, 11.1), (9, 7.1), (14.6, 11.1)):
        ln(d, [(x, 2.9), (x, 15.3)], c, 1.2)
        d.rect(x - 1.9, y - 2.8, x + 1.9, y + 2.8, b, 1.3)
        frame(d, x - 1.9, y - 2.8, x + 1.9, y + 2.8, c, 1.3, 1.15)


def i_pencil(d, c, b):
    d.poly([(4, 12.4), (5.6, 14), (13.4, 6.2), (11.8, 4.6)], c)
    d.poly([(2.8, 15.2), (3.5, 12.7), (5.3, 14.5)], c)
    dot(d, 3.2, 14.8, 0.55, c)
    dot(d, 14.3, 3.7, 1.15, c)


def i_list(d, c, b):
    for y in (4.5, 9, 13.5):
        dot(d, 2.5, y, 1.05, c)
        ln(d, [(6.1, y), (15.9, y)], c, 1.3)


def i_notes(d, c, b):
    d.rect(1.5, 2.2, 16.5, 15.8, c, 2.2)
    d.rect(2.7, 5.7, 15.3, 14.6, b, 1.2)
    for y, x in ((7.8, 12.9), (10.1, 12.9), (12.4, 10)):
        ln(d, [(5.2, y), (x, y)], c, 1)


def i_loop(d, c, b):
    ln(
        d,
        [(1.4, 15.2), (6.4, 15.2)]
        + curve(
            lambda t: (9 + 6 * math.cos(t), 8.4 + 6 * math.sin(t)),
            math.radians(125),
            math.radians(415),
            40,
        )
        + [(11.6, 15.2), (16.6, 15.2)],
        c,
        1.4,
    )


def i_files(d, c, b):
    ln(
        d,
        [
            (9.6, 13.6),
            (9.2, 14.9),
            (-1.2, 14.9),
            (-1.6, 14.4),
            (-1.6, 6.5),
            (-1.1, 6),
            (1, 6),
            (2.2, 7.1),
            (3.6, 7.1),
        ],
        c,
        1.15,
    )
    ln(d, [(-0.2, 8.9), (3.6, 8.9)], c, 0.9)
    ln(
        d,
        [
            (11.8, 11.5),
            (6.1, 11.5),
            (5.5, 10.9),
            (5.5, 1),
            (6.1, 0.4),
            (10.3, 0.4),
            (14.2, 4.2),
            (14.2, 6.2),
        ],
        c,
        1.15,
    )
    ln(d, [(9.9, 0.6), (9.9, 4.5), (14, 4.5)], c, 1.05)
    note(d, 12.6, 17.2, c, 1.22)


def i_replace(d, c, b):
    i_shield(d, c, b)


def i_tuner(d, c, b):
    dot(d, 2.7, 15.4, 1.3, c)
    ln(d, [(2.7, 15.4), (6.3, 11.8)], c, 1.3)
    ln(d, [(12.6, 2.2), (6.3, 8.5), (6.3, 11.8), (9.6, 11.8), (16.3, 5.1)], c, 1.3)


def i_shield(d, c, b):
    ln(
        d,
        [(3.3, 2.3), (14.7, 2.3), (15.4, 3), (15.4, 8.8)]
        + bez((15.4, 8.8), (15.4, 13.6), (12.4, 15.7), (9, 15.7), 14)
        + bez((9, 15.7), (5.6, 15.7), (2.6, 13.6), (2.6, 8.8), 14)
        + [(2.6, 3), (3.3, 2.3)],
        c,
        1.2,
    )
    ln(d, [(6.3, 5.8), (11.7, 11.2)], c, 1.2)
    ln(d, [(11.7, 5.8), (6.3, 11.2)], c, 1.2)


def i_solo(d, c, b):
    frame(d, 2.1, 2.1, 15.9, 15.9, c, 1.8, 1.2)
    d.text(9, 9.1, "S", 9.8, c)


def i_metro(d, c, b):
    frame(d, 1.3, 12.6, 16.7, 16.1, c, 1.6, 1.2)
    ln(d, [(15.2, 12.8), (10.3, 2.9), (9.3, 2.2), (8.3, 2.9), (7.1, 5.3)], c, 1.2)
    ln(d, [(4.7, 10), (3.3, 12.8)], c, 1.2)
    ln(d, [(9.3, 5.6), (9.3, 12.6)], c, 1.15)
    ln(d, [(2.5, 5.4), (9.3, 12.4)], c, 1.2)


def i_count(d, c, b):
    for x, t, z in ((-0.9, "1", 7), (3.7, "2", 9), (9.6, "3", 11), (16.3, "4", 12.6)):
        d.text(x, 13.4, t, z, c, 500, "ms")


def i_preroll(d, c, b):
    ln(d, [(3, 5.2), (9, 5.2)], c, 1.4)
    head(d, 0.6, 5.2, 180, c, 3)
    ln(d, [(10.8, 2), (10.8, 16)], c, 1.4)
    dot(d, 5, 12.4, 3, c)
    ln(d, [(13, 9), (17, 9)], c, 1.4)


def i_region(d, c, b):
    d.rect(1.4, 3, 16.6, 7.4, c, 1.2)
    frame(d, 1.4, 3, 16.6, 15, c, 1.4, 1.2)
    ln(d, [(4, 11.2), (6, 9.4), (8, 13), (10, 9.6), (12, 12.6), (14, 11)], c, 1.1)


# ---------- editing ----------
def i_rows(d, c, b):
    for y, r in (
        (2.8, ((1, 8.4), (10.2, 13), (14.8, 17))),
        (7.6, ((1, 4), (5.8, 17))),
        (12.4, ((1, 9.6), (11.4, 17))),
    ):
        for x0, x1 in r:
            d.rect(x0, y, x1, y + 2.9, c, 0.5)


def i_power(d, c, b):
    d.arc(2, 3, 16, 17, -52, 232, c, 1.5)
    ln(d, [(9, 1.4), (9, 8.4)], c, 1.5)


def i_zoomv(d, c, b):
    ln(d, [(9, 4), (9, 14)], c, 1.3)
    head(d, 9, 2.2, -90, c, 3.4)
    head(d, 9, 15.8, 90, c, 3.4)


def i_zoomh(d, c, b):
    ln(d, [(4, 9), (14, 9)], c, 1.3)
    head(d, 1.4, 9, 180, c, 3.4)
    head(d, 16.6, 9, 0, c, 3.4)


def i_minusthin(d, c, b):
    ln(d, [(4, 9), (14, 9)], c, 1.5)


def i_plusthin(d, c, b):
    ln(d, [(4, 9), (14, 9)], c, 1.5)
    ln(d, [(9, 4), (9, 14)], c, 1.5)


def i_plus(d, c, b):
    ln(d, [(9, 3), (9, 15)], c, 1.6)
    ln(d, [(3, 9), (15, 9)], c, 1.6)


def i_dup(d, c, b):
    frame(d, 5.4, 5.4, 16.2, 16.2, c, 2)
    ln(d, [(12.8, 3.6), (12.8, 2.2), (3.4, 2.2), (2.2, 3.4), (2.2, 12.8), (3.6, 12.8)], c)
    ln(d, [(10.8, 8), (10.8, 13.6)], c, 1.3)
    ln(d, [(8, 10.8), (13.6, 10.8)], c, 1.3)


def i_folder(d, c, b):
    ln(
        d,
        [(1.6, 14.6), (1.6, 3.8), (6.4, 3.8), (8, 5.6), (16.4, 5.6), (16.4, 14.6), (1.6, 14.6)],
        c,
    )
    ln(d, [(1.6, 8.2), (16.4, 8.2)], c, 1.1)


def i_keys(d, c, b):
    frame(d, 1.4, 3, 16.6, 15, c, 1.6)
    for x in (6.5, 11.5):
        ln(d, [(x, 10.4), (x, 14.6)], c, 1.1)
        d.rect(x - 1.5, 3.4, x + 1.5, 10.4, c, 0.5)


def i_undo(d, c, b):
    ln(
        d,
        [(3.4, 6.2), (11, 6.2)]
        + curve(
            lambda t: (11 + 4 * math.cos(t), 10.2 + 4 * math.sin(t)), -math.pi / 2, math.pi / 2, 16
        )
        + [(6, 14.2)],
        c,
        1.5,
    )
    head(d, 1, 6.2, 180, c, 3.4)


def i_redo(d, c, b):
    ln(
        d,
        [(14.6, 6.2), (7, 6.2)]
        + curve(
            lambda t: (7 - 4 * math.cos(t), 10.2 + 4 * math.sin(t)), -math.pi / 2, math.pi / 2, 16
        )
        + [(12, 14.2)],
        c,
        1.5,
    )
    head(d, 17, 6.2, 0, c, 3.4)


def i_automation(d, c, b):
    ln(d, [(0, 14), (3, 14)], c, 1.4)
    ln(d, [(15, 4), (18, 4)], c, 1.4)
    ln(d, [(5.6, 13.2)] + bez((5.6, 13.2), (9.6, 12.4), (8.4, 5.6), (12.4, 4.8), 18), c, 1.4)
    ring(d, 4.6, 13.8, 2, c, 1.3)
    ring(d, 13.4, 4.2, 2, c, 1.3)


def i_crossfade(d, c, b):
    ln(
        d,
        [(1.6, 3), (1.6, 15)]
        + bez((1.6, 15), (8, 15), (10, 3), (16.4, 3), 20)
        + [(16.4, 15)]
        + bez((16.4, 15), (10, 15), (8, 3), (1.6, 3), 20),
        c,
        1.35,
    )


def i_catch(d, c, b):
    ln(d, [(9, 5), (9, 16)], c, 1.5)
    d.poly([(5.4, 1.4), (12.6, 1.4), (12.6, 3.8), (9, 7), (5.4, 3.8)], c)
    ln(d, [(1.6, 7.4), (4.8, 10.6), (1.6, 13.8)], c, 1.5)
    ln(d, [(16.4, 7.4), (13.2, 10.6), (16.4, 13.8)], c, 1.5)


def i_grid(d, c, b):
    for y in (3.4, 7.1, 10.8, 14.5):
        for x in (2.4, 6.8, 11.2, 15.6):
            d.rect(x - 1.1, y - 1.1, x + 1.1, y + 1.1, c, 0.3)


def i_snap(d, c, b):
    p = curve(lambda t: (9 + 5 * math.cos(t), 9.4 + 5 * math.sin(t)), 0, math.pi, 24)
    ln(d, [(14, 3.4)] + p + [(4, 3.4)], c, 3.2, False)
    for x in (4, 14):
        d.rect(x - 1.7, 5.4, x + 1.7, 6.5, b)


def i_pointer(d, c, b):
    d.poly(
        [(4.6, 1.6), (4.6, 14.2), (7.7, 11.5), (9.8, 16.2), (12, 15.2), (9.9, 10.7), (14, 10.5)], c
    )


def i_split(d, c, b):
    ring(d, 4.4, 14, 2.2, c, 1.4)
    ring(d, 13.6, 14, 2.2, c, 1.4)
    ln(d, [(5.6, 12.2), (12.6, 1.8)], c, 1.5)
    ln(d, [(12.4, 12.2), (5.4, 1.8)], c, 1.5)


def i_join(d, c, b):
    d.rect(0.8, 5, 7, 13, c, 1.2)
    d.rect(11, 5, 17.2, 13, c, 1.2)
    d.rect(6.4, 7.8, 11.6, 10.2, c)


def i_loopitem(d, c, b):
    ln(
        d,
        curve(
            lambda t: (9 + 7.4 * math.sin(t), 9 + 4.4 * math.sin(2 * t) * 0.95), 0, 2 * math.pi, 60
        ),
        c,
        1.5,
    )


def i_ripple(d, c, b):
    d.rect(1, 3.4, 5.6, 14.6, c, 1)
    frame(d, 8, 3.4, 12, 14.6, c, 1, 1.2)
    ln(d, [(12.6, 9), (15.4, 9)], c, 1.5)
    head(d, 17.6, 9, 0, c, 3)


def i_trim(d, c, b):
    d.rect(1.4, 4, 8, 14, c, 1)
    frame(d, 8.6, 4, 16.6, 14, c, 1, 1.2)
    ln(d, [(8.3, 1.6), (8.3, 16.4)], c, 1.3)


def i_group(d, c, b):
    ln(
        d,
        [(7.4, 6.2), (4.8, 6.2)]
        + curve(lambda t: (4.8 - 3.2 * math.sin(t), 9.4 - 3.2 * math.cos(t)), 0, math.pi, 14)
        + [(7.4, 12.6)],
        c,
        1.5,
    )
    ln(
        d,
        [(10.6, 6.2), (13.2, 6.2)]
        + curve(lambda t: (13.2 + 3.2 * math.sin(t), 9.4 - 3.2 * math.cos(t)), 0, math.pi, 14)
        + [(10.6, 12.6)],
        c,
        1.5,
    )
    ln(d, [(6, 9.4), (12, 9.4)], c, 1.5)


def i_lock(d, c, b):
    d.rect(3, 8, 15, 16, c, 1.6)
    ln(
        d,
        [(5.6, 8), (5.6, 5.4)]
        + curve(lambda t: (9 - 3.4 * math.cos(t), 5.4 - 3.4 * math.sin(t)), 0, math.pi, 14)
        + [(12.4, 8)],
        c,
        1.6,
    )
    dot(d, 9, 11.6, 1.3, b)


def i_colors(d, c, b):
    for i, k in enumerate(
        (
            (214, 68, 62),
            (224, 150, 38),
            (206, 196, 48),
            (66, 176, 82),
            (52, 132, 214),
            (150, 82, 200),
        )
    ):
        x, y = 1.6 + 5.2 * (i % 3), 3.8 + 5.4 * (i // 3)
        d.rect(x, y, x + 4.4, y + 4.6, k, 1)


def i_wave(d, c, b):
    for x, h in ((1.8, 1.6), (4.2, 4), (6.6, 6.6), (9, 3.2), (11.4, 7), (13.8, 4.2), (16.2, 1.8)):
        ln(d, [(x, 9 - h), (x, 9 + h)], c, 1.3)


def i_fitv(d, c, b):
    ln(d, [(4, 2), (14, 2)], c, 1.4)
    ln(d, [(4, 16), (14, 16)], c, 1.4)
    ln(d, [(9, 5.6), (9, 12.4)], c, 1.3)
    head(d, 9, 3.4, -90, c, 2.6)
    head(d, 9, 14.6, 90, c, 2.6)


def i_fith(d, c, b):
    ln(d, [(2, 4), (2, 14)], c, 1.4)
    ln(d, [(16, 4), (16, 14)], c, 1.4)
    ln(d, [(5.6, 9), (12.4, 9)], c, 1.3)
    head(d, 3.4, 9, 180, c, 2.6)
    head(d, 14.6, 9, 0, c, 2.6)


def _lens(d, c):
    ring(d, 7.6, 7.6, 5.4, c, 1.5)
    ln(d, [(11.7, 11.7), (16, 16)], c, 2)


def i_zoomin(d, c, b):
    _lens(d, c)
    ln(d, [(5.2, 7.6), (10, 7.6)], c, 1.3)
    ln(d, [(7.6, 5.2), (7.6, 10)], c, 1.3)


def i_zoomout(d, c, b):
    _lens(d, c)
    ln(d, [(5.2, 7.6), (10, 7.6)], c, 1.3)


def i_marker(d, c, b):
    ln(d, [(4, 2), (4, 16)], c, 1.5)
    d.poly([(4, 2.2), (15, 2.2), (12, 5.9), (15, 9.6), (4, 9.6)], c)


def i_sletter(d, c, b):
    d.text(9, 9.1, "S", 13.4, c)


def i_mletter(d, c, b):
    d.text(9, 9.1, "M", 12.6, c)


def i_quant(d, c, b):
    d.text(9, 9.1, "Q", 12, c)


def i_mute(d, c, b):
    frame(d, 1.8, 2, 16.2, 16, c, 2.4)
    d.text(9, 9.1, "M", 9.2, c)


def i_fx(d, c, b):
    d.text(9, 9.1, "fx", 12, c)


def i_midiin(d, c, b):
    ring(d, 10.6, 9, 6.4, c, 1.35)
    for a in (0, 45, 90, 135, 180):
        dot(
            d, 10.6 + 3.5 * math.cos(math.radians(a)), 8.4 + 3.5 * math.sin(math.radians(a)), 0.9, c
        )
    ln(d, [(0.8, 6.6), (3, 9), (0.8, 11.4)], c, 1.4)


def i_midiout(d, c, b):
    ring(d, 7.4, 9, 6.4, c, 1.35)
    for a in (0, 45, 90, 135, 180):
        dot(d, 7.4 + 3.5 * math.cos(math.radians(a)), 8.4 + 3.5 * math.sin(math.radians(a)), 0.9, c)
    ln(d, [(15, 6.6), (17.2, 9), (15, 11.4)], c, 1.4)


def i_link(d, c, b):
    for s in (0, 180):
        p = (
            [(8, 6.4), (11, 3.4)]
            + curve(
                lambda t: (12.9 + 2.6 * math.cos(t), 5.1 + 2.6 * math.sin(t)),
                -math.radians(135),
                math.radians(45),
                12,
            )
            + [(11.6, 10)]
        )
        ln(d, rot(p, s), c, 1.6)
    ln(d, [(7, 11), (11, 7)], c, 1.6)


def i_velocity(d, c, b):
    for x, h in ((2.6, 11), (6.9, 6.6), (11.2, 9), (15.5, 4)):
        ln(d, [(x, 15.4), (x, 15.4 - h)], c, 1.4)
        dot(d, x, 15.4 - h, 1.6, c)


def i_legato(d, c, b):
    d.rect(1, 3.6, 8.6, 7.6, c, 0.8)
    d.rect(9.4, 10.4, 17, 14.4, c, 0.8)
    ln(d, [(9, 2), (9, 16)], c, 1)


def i_human(d, c, b):
    d.rect(1, 4, 7, 7.2, c, 0.8)
    d.rect(5.6, 8.4, 12, 11.6, c, 0.8)
    d.rect(11, 12.4, 17, 15.6, c, 0.8)
    ln(d, [(10.4, 4.6)] + bez((10.4, 4.6), (12.4, 1.4), (14, 7.6), (16.8, 4.2)), c, 1.2)


def i_drum(d, c, b):
    d.oval(1.6, 3, 16.4, 8.4, None, c, 1.35)
    ln(
        d,
        [(1.6, 5.7), (1.6, 12.4)]
        + bez((1.6, 12.4), (2.4, 16.6), (15.6, 16.6), (16.4, 12.4))
        + [(16.4, 5.7)],
        c,
    )


def i_events(d, c, b):
    frame(d, 1.4, 2.6, 16.6, 15.4, c, 1.6, 1.25)
    for y in (6.8, 11.1):
        ln(d, [(1.8, y), (16.2, y)], c, 1)
    ln(d, [(6.8, 3), (6.8, 15)], c, 1)


def i_score(d, c, b):
    for y in (4, 6.6, 9.2, 11.8, 14.4):
        ln(d, [(1, y), (17, y)], c, 0.8)
    d.oval(5, 9.6, 9.4, 13.2, c)
    ln(d, [(9, 11), (9, 2.4)], c, 1.3)
    ln(d, [(9, 2.4), (12.4, 5.4)], c, 1.3)


def i_step(d, c, b):
    for i, x in enumerate((1.2, 5.5, 9.8, 14.1)):
        (
            d.rect(x, 6, x + 3, 12.4, c, 0.8)
            if i % 2 == 0
            else frame(d, x, 6, x + 3, 12.4, c, 0.8, 1.1)
        )


def i_collapse(d, c, b):
    ln(d, [(2, 9), (16, 9)], c, 1.4)
    ln(d, [(9, 1), (9, 4)], c, 1.3)
    head(d, 9, 6.6, 90, c, 3)
    ln(d, [(9, 17), (9, 14)], c, 1.3)
    head(d, 9, 11.4, -90, c, 3)


def i_razor(d, c, b):
    for a in ((2, 2), (6.5, 2), (11, 2), (15.2, 2)):
        x, y = a
        ln(d, [(x, 2.4), (min(16, x + 2), 2.4)], c, 1.3)
        ln(d, [(x, 15.6), (min(16, x + 2), 15.6)], c, 1.3)
    for y in (5.4, 10):
        ln(d, [(2, y), (2, y + 2.4)], c, 1.3)
        ln(d, [(16, y), (16, y + 2.4)], c, 1.3)
    d.rect(5, 5.4, 13, 12.6, c, 1)


def i_marquee(d, c, b):
    ln(d, [(9, 2), (9, 6.6)], c, 1.4)
    ln(d, [(9, 11.4), (9, 16)], c, 1.4)
    ln(d, [(2, 9), (6.6, 9)], c, 1.4)
    ln(d, [(11.4, 9), (16, 9)], c, 1.4)


def i_new(d, c, b):
    ln(d, [(10.4, 1.8), (3.6, 1.8), (3.6, 16.2), (14.4, 16.2), (14.4, 5.8), (10.4, 1.8)], c)
    ln(d, [(10.4, 2), (10.4, 5.8), (14.2, 5.8)], c, 1.2)


def i_info(d, c, b):
    ring(d, 9, 9, 7.4, c)
    dot(d, 9, 5.4, 1.1, c)
    ln(d, [(9, 8.4), (9, 13)], c, 1.6)


def i_relsnap(d, c, b):
    i_snap(d, c, b)
    ln(d, [(6.4, 1.4), (11.6, 1.4)], c, 1.3)


def i_dock(d, c, b):
    frame(d, 1.4, 2.6, 16.6, 15.4, c, 1.8)
    d.rect(1.8, 10, 16.2, 15, c, 1)


def i_left(d, c, b):
    ln(d, [(15, 9), (4, 9)], c, 1.7)
    ln(d, [(8, 4.4), (3.4, 9), (8, 13.6)], c, 1.7)


def i_right(d, c, b):
    ln(d, [(3, 9), (14, 9)], c, 1.7)
    ln(d, [(10, 4.4), (14.6, 9), (10, 13.6)], c, 1.7)


def i_up(d, c, b):
    ln(d, [(9, 15), (9, 4)], c, 1.7)
    ln(d, [(4.4, 8), (9, 3.4), (13.6, 8)], c, 1.7)


def i_down(d, c, b):
    ln(d, [(9, 3), (9, 14)], c, 1.7)
    ln(d, [(4.4, 10), (9, 14.6), (13.6, 10)], c, 1.7)


def i_refresh(d, c, b):
    d.arc(3, 3, 15, 15, -30, 250, c, 1.7)
    head(d, 15.4, 3.4, -60, c, 3.6)


def i_mono(d, c, b):
    ring(d, 9, 9, 5.6, c, 1.7)


def i_stereo(d, c, b):
    ring(d, 6.4, 9, 5, c, 1.6)
    ring(d, 11.6, 9, 5, c, 1.6)


def i_phase(d, c, b):
    ring(d, 9, 9, 5.2, c, 1.6)
    ln(d, [(3.4, 14.6), (14.6, 3.4)], c, 1.6)


def i_route(d, c, b):
    ln(d, [(2.4, 5.4), (14, 5.4)], c, 1.6)
    ln(d, [(10.8, 2.4), (14.4, 5.4), (10.8, 8.4)], c, 1.6)
    ln(d, [(15.6, 12.6), (4, 12.6)], c, 1.6)
    ln(d, [(7.2, 9.6), (3.6, 12.6), (7.2, 15.6)], c, 1.6)


def i_midi(d, c, b):
    ring(d, 9, 9, 7, c, 1.5)
    for a in (0, 45, 90, 135, 180):
        dot(d, 9 + 4 * math.cos(math.radians(a)), 8.4 + 4 * math.sin(math.radians(a)), 1.1, c)


def i_textadd(d, c, b):
    ln(d, [(2.4, 4.4), (9.6, 4.4)], c, 1.7)
    ln(d, [(6, 4.4), (6, 14.4)], c, 1.7)
    ln(d, [(10.4, 11), (16.4, 11)], c, 1.6)
    ln(d, [(13.4, 8), (13.4, 14)], c, 1.6)


def i_trash(d, c, b):
    ln(d, [(3, 5), (15, 5)], c, 1.6)
    ln(d, [(7, 5), (7, 3), (11, 3), (11, 5)], c, 1.4)
    ln(d, [(4.4, 5), (5.2, 15.2), (12.8, 15.2), (13.6, 5)], c, 1.5)
    ln(d, [(7.6, 7.8), (7.8, 12.6)], c, 1.2)
    ln(d, [(10.4, 7.8), (10.2, 12.6)], c, 1.2)


def i_filter(d, c, b):
    d.poly([(1.6, 2.6), (16.4, 2.6), (10.8, 9.2), (10.8, 15.6), (7.2, 13), (7.2, 9.2)], c)


def i_speaker(d, c, b):
    d.poly([(1.6, 6.6), (4.8, 6.6), (9, 3), (9, 15), (4.8, 11.4), (1.6, 11.4)], c)
    d.arc(6.4, 5.4, 13.6, 12.6, -50, 50, c, 1.4)
    d.arc(4.4, 2.4, 16.6, 15.6, -48, 48, c, 1.4)


def i_save(d, c, b):
    ln(d, [(9, 2), (9, 9.6)], c, 1.5)
    ln(d, [(5.8, 6.8), (9, 10), (12.2, 6.8)], c, 1.5)
    ln(d, [(2, 11), (2, 15.4), (16, 15.4), (16, 11)], c, 1.5)


def i_bounce(d, c, b):
    ln(d, [(9, 11), (9, 3)], c, 1.5)
    ln(d, [(5.8, 5.4), (9, 2.2), (12.2, 5.4)], c, 1.5)
    ln(d, [(5, 7.6), (2, 7.6), (2, 15.8), (16, 15.8), (16, 7.6), (13, 7.6)], c, 1.5)


# ---------- media explorer ----------
def i_insert(d, c, b):
    ln(d, [(9, 1.6), (9, 6.4)], c, 1.5)
    head(d, 9, 9.4, 90, c, 3.4)
    d.rect(1.4, 11, 16.6, 16, c, 1.2)


def i_autoplay(d, c, b):
    d.arc(1.4, 1.4, 16.6, 16.6, -50, 250, c, 1.5)
    head(d, 15.4, 1.9, -50, c, 3.2)
    d.poly([(6.6, 5.2), (6.6, 12.8), (13, 9)], c)


def i_onbar(d, c, b):
    ln(d, [(3, 2), (3, 16)], c, 1.6)
    d.poly([(6.6, 3.6), (6.6, 14.4), (16, 9)], c)


def _fork(d, c, x=9, y=0):
    ln(
        d,
        [(x - 3.2, 1.6 + y), (x - 3.2, 6.4 + y)]
        + curve(lambda t: (x - 3.2 * math.cos(t), 6.4 + y + 3.2 * math.sin(t)), 0, math.pi, 16)
        + [(x + 3.2, 1.6 + y)],
        c,
        1.7,
    )
    ln(d, [(x, 9.6 + y), (x, 16.2)], c, 1.7)


def i_pitch(d, c, b):
    _fork(d, c)


def i_pitchlock(d, c, b):
    _fork(d, c, 5.2)
    d.rect(9.4, 9.4, 18, 18, b)
    d.rect(10, 11.4, 16.8, 16.6, c, 1)
    ln(
        d,
        curve(lambda t: (13.4 - 2 * math.cos(t), 10.6 - 2.2 * math.sin(t)), 0, math.pi, 12),
        c,
        1.3,
    )
    ln(d, [(11.4, 10.6), (11.4, 11.6)], c, 1.3)
    ln(d, [(15.4, 10.6), (15.4, 11.6)], c, 1.3)


def i_double(d, c, b):
    d.text(9, 9.1, "\u00d72", 12, c)


def i_half(d, c, b):
    d.text(9, 9.1, "\u00f72", 12, c)


# ---------- track list of the piano roll ----------
def i_eye(d, c, b):
    ln(
        d,
        bez((1, 9), (5, 2.6), (13, 2.6), (17, 9), 20)
        + bez((17, 9), (13, 15.4), (5, 15.4), (1, 9), 20),
        c,
        1.7,
    )
    dot(d, 9, 9, 2.9, c)


def i_unlock(d, c, b):
    d.rect(3, 8, 15, 16, c, 1.6)
    ln(
        d,
        [(5.6, 8), (5.6, 5)]
        + curve(lambda t: (9 - 3.4 * math.cos(t), 5 - 3.4 * math.sin(t)), 0, math.pi * 0.86, 14),
        c,
        1.8,
    )
    dot(d, 9, 11.6, 1.3, b)


def i_target(d, c, b):
    ln(d, [(9, 1.8), (9, 7)], c, 2)
    head(d, 9, 11.4, 90, c, 4.2)
    ln(d, [(3, 15.2), (15, 15.2)], c, 2.2)


def i_cross(d, c, b):
    ln(d, [(4, 4), (14, 14)], c, 1.9)
    ln(d, [(14, 4), (4, 14)], c, 1.9)


ICONS = {k[2:]: v for k, v in list(globals().items()) if k.startswith("i_")}


def draw(d, name, x, y, c, size=18, cut=(0, 0, 0, 0)):
    ICONS[name](sub(d, x, y, size / 18), c, cut)
