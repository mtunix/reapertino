"""The line icons, all drawn here. The control bar (transport.py), the toolbars (toolbar.py and menus/build.py) and the panels
(panels/build.py) use them.

    draw(pen, "mixer", x, y, ink)               18 x 18 units, x, y is the upper left corner
    draw(pen, "mixer", x, y, ink, 13, back)     smaller, on a background with the colour `back`

Each icon is a function i_<name>(pen, ink, back) that draws into a box of 18 x 18 units: 0, 0 is the upper left corner and 9, 9 the
middle. `ink` is the colour of the lines. `back` is the colour behind the icon, for shapes that lie over others.
A new function with such a name is a new icon: ICONS at the end finds it."""

import math

from kit import CLEAR, WHITE, mix

BOX = 18
LINE_WIDTH = 1.35


# ---------------- Shapes ----------------
# The small helpers that nearly all icons are made of. The panels and menus/build.py use them, too.


def ln(pen, points, ink, lw=LINE_WIDTH, round_ends=True):
    """a line through the points, with round corners and ends"""
    pen.line(points, ink, lw)
    if round_ends:
        for x, y in points:
            dot(pen, x, y, lw / 2, ink)


def dot(pen, x, y, r, ink):
    pen.oval(x - r, y - r, x + r, y + r, ink)


def ring(pen, x, y, r, ink, lw=LINE_WIDTH):
    pen.oval(x - r, y - r, x + r, y + r, None, ink, lw)


def frame(pen, x0, y0, x1, y1, ink, r=2, lw=LINE_WIDTH):
    """the outline of a box with round corners"""
    pen.rect(x0, y0, x1, y1, None, r, ink, lw)


def head(pen, x, y, angle, ink, size=3):
    """a solid arrow head with its tip at x, y. angle: 0 points to the right, 90 down"""
    back = x - size * 1.25
    half = size * 0.95
    pen.poly(rot([(x, y), (back, y - half), (back, y + half)], angle, x, y), ink)


def note(pen, x, y, ink, size=1.0):
    """two quavers with a beam. x, y: the foot of the left one"""

    def at(dx, dy):
        return x + dx * size, y + dy * size

    pen.oval(*at(-1.7, -1.2), *at(1.1, 1.1), ink)
    pen.oval(*at(3, -2), *at(5.8, 0.3), ink)
    pen.poly([at(0.2, -6.6), at(5.8, -7.8), at(5.8, -5.7), at(0.2, -4.5)], ink)
    pen.rect(*at(0.1, -6.4), *at(1.1, 0), ink)
    pen.rect(*at(4.8, -7.4), *at(5.8, -0.9), ink)


# ---- lists of points for ln()


def curve(point, start, end, n=28):
    """n + 1 points of a curve: point(t) for t from start to end"""
    return [point(start + (end - start) * i / n) for i in range(n + 1)]


def bez(p0, p1, p2, p3, n=24):
    """a Bezier curve from p0 to p3, pulled towards p1 and p2"""

    def point(t):
        return tuple(
            (1 - t) ** 3 * a + 3 * (1 - t) ** 2 * t * b + 3 * (1 - t) * t * t * c + t**3 * d
            for a, b, c, d in zip(p0, p1, p2, p3)
        )

    return curve(point, 0, 1, n)


def on_circle(x, y, r, angle):
    """the point at this angle. As in Pen.arc: 0 is at the right, 90 at the bottom"""
    angle = math.radians(angle)
    return x + r * math.cos(angle), y + r * math.sin(angle)


def arc_points(x, y, r, start, end, n):
    """a part of a circle as n + 1 points, from one angle to the other"""
    return curve(lambda angle: on_circle(x, y, r, angle), start, end, n)


def rot(points, angle, cx=9, cy=9):
    """the points turned clockwise around cx, cy"""
    sin, cos = math.sin(math.radians(angle)), math.cos(math.radians(angle))
    return [
        (cx + (x - cx) * cos - (y - cy) * sin, cy + (x - cx) * sin + (y - cy) * cos)
        for x, y in points
    ]


# ---------------- Transport ----------------


def i_rew(pen, ink, back):
    pen.poly([(9, 3), (9, 15), (-1.1, 9)], ink)
    pen.poly([(19.1, 3), (19.1, 15), (9, 9)], ink)


def i_fwd(pen, ink, back):
    pen.poly([(-1.1, 3), (-1.1, 15), (9, 9)], ink)
    pen.poly([(9, 3), (9, 15), (19.1, 9)], ink)


def i_stop(pen, ink, back):
    pen.rect(3, 3, 15, 15, ink, 1)


def i_play(pen, ink, back):
    ln(pen, [(4.5, 3.4), (4.5, 14.6), (14.4, 9), (4.5, 3.4)], ink, 1.2)
    pen.poly([(4.2, 3), (4.2, 15), (14.6, 9)], ink)


def i_pause(pen, ink, back):
    pen.rect(4, 3.5, 7.6, 14.5, ink, 0.8)
    pen.rect(10.4, 3.5, 14, 14.5, ink, 0.8)


def i_rec(pen, ink, back):
    dot(pen, 9, 9, 7.5, ink)


def i_capture(pen, ink, back):
    """Logic 13: a frame around the dot"""
    frame(pen, 2.2, 2.2, 15.8, 15.8, mix(back, WHITE, 0.78), 2.2, 1.2)
    dot(pen, 9, 9, 2.9, ink)


def i_takes(pen, ink, back):
    """a dashed circle around the dot, the same button in Logic 11"""
    for a in range(0, 360, 60):
        pen.arc(2, 2, 16, 16, a + 7, a + 53, ink, 1.5)
    dot(pen, 9, 9, 3.3, ink)


def i_cycle(pen, ink, back):
    """two arrows that run after each other"""
    left, right = 1.6, 16.4
    ln(
        pen,
        [(left, 8.8), (left, 7.6)]
        + arc_points(left + 2.4, 7.6, 2.4, 180, 270, 8)
        + [(right - 5, 5.2)],
        ink,
        1.25,
    )
    head(pen, right - 1.4, 5.2, 0, ink, 3)
    ln(
        pen,
        [(right, 9.2), (right, 10.4)]
        + arc_points(right - 2.4, 10.4, 2.4, 0, 90, 8)
        + [(left + 5, 12.8)],
        ink,
        1.25,
    )
    head(pen, left + 1.4, 12.8, 180, ink, 3)


def i_skip(pen, ink, back):
    """an arrow that jumps over a gap in the line"""
    ln(pen, arc_points(9, 11.2, 6, 200, 335, 14), ink, 1.4)
    head(pen, 15.2, 10.6, 70, ink, 3.2)
    for left, right in ((0.8, 5.2), (12.8, 17.2)):
        pen.rect(left, 13.2, right, 15.4, ink, 0.6)


# ---------------- Views ----------------


def i_library(pen, ink, back):
    """two windows, one with a note"""
    frame(pen, -0.2, 1.5, 14.4, 13.2, ink, 2.2, 1.2)
    pen.rect(2.6, 4.1, 18.3, 16.5, back, 2.4)
    pen.rect(3.3, 4.8, 18.3, 16.5, ink, 2)
    note(pen, 9.5, 14, back, 0.9)


def i_inspector(pen, ink, back):
    """two switches"""
    pen.rect(2, 2, 16.1, 8.6, ink, 3.3)
    pen.rect(3.1, 3.1, 15, 7.5, back, 2.2)
    pen.rect(3.7, 3.6, 9.4, 7, ink, 1.7)
    pen.rect(2, 10, 16.1, 16.1, ink, 3.05)
    pen.rect(8.8, 11.3, 14.7, 14.8, back, 1.75)


def i_help(pen, ink, back):
    ring(pen, 9, 9, 7.45, ink, 1.25)
    pen.text(9, 9.1, "?", 11, ink)


def i_toolbar(pen, ink, back):
    """a window with an arrow that points down"""
    frame(pen, 0.3, 2.2, 17.7, 15.8, ink, 2.3, 1.25)
    ln(pen, [(1, 5.4), (17, 5.4)], ink, 1.15, False)
    ln(pen, [(9, 7.4), (9, 12.4)], ink, 1.2)
    ln(pen, [(6.4, 10.1), (9, 12.7), (11.6, 10.1)], ink, 1.2)


def i_smart(pen, ink, back):
    """a knob with dots around it"""
    ring(pen, 9, 9.9, 5.2, ink, 1.3)
    ln(pen, [(9, 9.6), (9, 5.4)], ink, 1.3)
    for angle in range(135, 406, 45):
        dot(pen, *on_circle(9, 9.9, 7.8, angle), 0.85, ink)


def i_mixer(pen, ink, back):
    for x, cap_y in ((3.4, 11.1), (9, 7.1), (14.6, 11.1)):
        ln(pen, [(x, 2.9), (x, 15.3)], ink, 1.2)
        pen.rect(x - 1.9, cap_y - 2.8, x + 1.9, cap_y + 2.8, back, 1.3)
        frame(pen, x - 1.9, cap_y - 2.8, x + 1.9, cap_y + 2.8, ink, 1.3, 1.15)


def i_pencil(pen, ink, back):
    pen.poly([(4, 12.4), (5.6, 14), (13.4, 6.2), (11.8, 4.6)], ink)
    pen.poly([(2.8, 15.2), (3.5, 12.7), (5.3, 14.5)], ink)
    dot(pen, 3.2, 14.8, 0.55, ink)
    dot(pen, 14.3, 3.7, 1.15, ink)


def i_list(pen, ink, back):
    for y in (4.5, 9, 13.5):
        dot(pen, 2.5, y, 1.05, ink)
        ln(pen, [(6.1, y), (15.9, y)], ink, 1.3)


def i_notes(pen, ink, back):
    """the notepad"""
    pen.rect(1.5, 2.2, 16.5, 15.8, ink, 2.2)
    pen.rect(2.7, 5.7, 15.3, 14.6, back, 1.2)
    for y, line_end in ((7.8, 12.9), (10.1, 12.9), (12.4, 10)):
        ln(pen, [(5.2, y), (line_end, y)], ink, 1)


def i_loop(pen, ink, back):
    ln(
        pen,
        [(1.4, 15.2), (6.4, 15.2)]
        + arc_points(9, 8.4, 6, 125, 415, 40)
        + [(11.6, 15.2), (16.6, 15.2)],
        ink,
        1.4,
    )


def i_files(pen, ink, back):
    """a folder, a page and a note"""
    ln(
        pen,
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
        ink,
        1.15,
    )
    ln(pen, [(-0.2, 8.9), (3.6, 8.9)], ink, 0.9)
    ln(
        pen,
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
        ink,
        1.15,
    )
    ln(pen, [(9.9, 0.6), (9.9, 4.5), (14, 4.5)], ink, 1.05)
    note(pen, 12.6, 17.2, ink, 1.22)


def i_replace(pen, ink, back):
    i_shield(pen, ink, back)


def i_tuner(pen, ink, back):
    """a tuning fork"""
    dot(pen, 2.7, 15.4, 1.3, ink)
    ln(pen, [(2.7, 15.4), (6.3, 11.8)], ink, 1.3)
    ln(pen, [(12.6, 2.2), (6.3, 8.5), (6.3, 11.8), (9.6, 11.8), (16.3, 5.1)], ink, 1.3)


def i_shield(pen, ink, back):
    """a shield with a cross: replace"""
    ln(
        pen,
        [(3.3, 2.3), (14.7, 2.3), (15.4, 3), (15.4, 8.8)]
        + bez((15.4, 8.8), (15.4, 13.6), (12.4, 15.7), (9, 15.7), 14)
        + bez((9, 15.7), (5.6, 15.7), (2.6, 13.6), (2.6, 8.8), 14)
        + [(2.6, 3), (3.3, 2.3)],
        ink,
        1.2,
    )
    ln(pen, [(6.3, 5.8), (11.7, 11.2)], ink, 1.2)
    ln(pen, [(11.7, 5.8), (6.3, 11.2)], ink, 1.2)


def i_solo(pen, ink, back):
    frame(pen, 2.1, 2.1, 15.9, 15.9, ink, 1.8, 1.2)
    pen.text(9, 9.1, "S", 9.8, ink)


def i_metro(pen, ink, back):
    """a metronome"""
    frame(pen, 1.3, 12.6, 16.7, 16.1, ink, 1.6, 1.2)
    ln(pen, [(15.2, 12.8), (10.3, 2.9), (9.3, 2.2), (8.3, 2.9), (7.1, 5.3)], ink, 1.2)
    ln(pen, [(4.7, 10), (3.3, 12.8)], ink, 1.2)
    ln(pen, [(9.3, 5.6), (9.3, 12.6)], ink, 1.15)
    ln(pen, [(2.5, 5.4), (9.3, 12.4)], ink, 1.2)


def i_count(pen, ink, back):
    for x, digit, size in ((-0.9, "1", 7), (3.7, "2", 9), (9.6, "3", 11), (16.3, "4", 12.6)):
        pen.text(x, 13.4, digit, size, ink, 500, "ms")


def i_preroll(pen, ink, back):
    """an arrow back to a line"""
    ln(pen, [(3, 5.2), (9, 5.2)], ink, 1.4)
    head(pen, 0.6, 5.2, 180, ink, 3)
    ln(pen, [(10.8, 2), (10.8, 16)], ink, 1.4)
    dot(pen, 5, 12.4, 3, ink)
    ln(pen, [(13, 9), (17, 9)], ink, 1.4)


def i_region(pen, ink, back):
    pen.rect(1.4, 3, 16.6, 7.4, ink, 1.2)
    frame(pen, 1.4, 3, 16.6, 15, ink, 1.4, 1.2)
    ln(pen, [(4, 11.2), (6, 9.4), (8, 13), (10, 9.6), (12, 12.6), (14, 11)], ink, 1.1)


# ---------------- Editing ----------------


def i_rows(pen, ink, back):
    rows = (
        (2.8, ((1, 8.4), (10.2, 13), (14.8, 17))),
        (7.6, ((1, 4), (5.8, 17))),
        (12.4, ((1, 9.6), (11.4, 17))),
    )
    for y, regions in rows:
        for x0, x1 in regions:
            pen.rect(x0, y, x1, y + 2.9, ink, 0.5)


def i_power(pen, ink, back):
    pen.arc(2, 3, 16, 17, -52, 232, ink, 1.5)
    ln(pen, [(9, 1.4), (9, 8.4)], ink, 1.5)


def i_zoomv(pen, ink, back):
    ln(pen, [(9, 4), (9, 14)], ink, 1.3)
    head(pen, 9, 2.2, -90, ink, 3.4)
    head(pen, 9, 15.8, 90, ink, 3.4)


def i_zoomh(pen, ink, back):
    ln(pen, [(4, 9), (14, 9)], ink, 1.3)
    head(pen, 1.4, 9, 180, ink, 3.4)
    head(pen, 16.6, 9, 0, ink, 3.4)


def i_minusthin(pen, ink, back):
    ln(pen, [(4, 9), (14, 9)], ink, 1.5)


def i_plusthin(pen, ink, back):
    ln(pen, [(4, 9), (14, 9)], ink, 1.5)
    ln(pen, [(9, 4), (9, 14)], ink, 1.5)


def i_plus(pen, ink, back):
    ln(pen, [(9, 3), (9, 15)], ink, 1.6)
    ln(pen, [(3, 9), (15, 9)], ink, 1.6)


def i_dup(pen, ink, back):
    """duplicate: two sheets and a plus"""
    frame(pen, 5.4, 5.4, 16.2, 16.2, ink, 2)
    ln(pen, [(12.8, 3.6), (12.8, 2.2), (3.4, 2.2), (2.2, 3.4), (2.2, 12.8), (3.6, 12.8)], ink)
    ln(pen, [(10.8, 8), (10.8, 13.6)], ink, 1.3)
    ln(pen, [(8, 10.8), (13.6, 10.8)], ink, 1.3)


def i_folder(pen, ink, back):
    ln(
        pen,
        [(1.6, 14.6), (1.6, 3.8), (6.4, 3.8), (8, 5.6), (16.4, 5.6), (16.4, 14.6), (1.6, 14.6)],
        ink,
    )
    ln(pen, [(1.6, 8.2), (16.4, 8.2)], ink, 1.1)


def i_keys(pen, ink, back):
    frame(pen, 1.4, 3, 16.6, 15, ink, 1.6)
    for x in (6.5, 11.5):
        ln(pen, [(x, 10.4), (x, 14.6)], ink, 1.1)
        pen.rect(x - 1.5, 3.4, x + 1.5, 10.4, ink, 0.5)


def i_undo(pen, ink, back):
    ln(
        pen,
        [(3.4, 6.2), (11, 6.2)] + arc_points(11, 10.2, 4, -90, 90, 16) + [(6, 14.2)],
        ink,
        1.5,
    )
    head(pen, 1, 6.2, 180, ink, 3.4)


def i_redo(pen, ink, back):
    ln(
        pen,
        [(14.6, 6.2), (7, 6.2)] + arc_points(7, 10.2, 4, 270, 90, 16) + [(12, 14.2)],
        ink,
        1.5,
    )
    head(pen, 17, 6.2, 0, ink, 3.4)


def i_automation(pen, ink, back):
    ln(pen, [(0, 14), (3, 14)], ink, 1.4)
    ln(pen, [(15, 4), (18, 4)], ink, 1.4)
    ln(pen, [(5.6, 13.2)] + bez((5.6, 13.2), (9.6, 12.4), (8.4, 5.6), (12.4, 4.8), 18), ink, 1.4)
    ring(pen, 4.6, 13.8, 2, ink, 1.3)
    ring(pen, 13.4, 4.2, 2, ink, 1.3)


def i_crossfade(pen, ink, back):
    """two fades that cross"""
    ln(
        pen,
        [(1.6, 3), (1.6, 15)]
        + bez((1.6, 15), (8, 15), (10, 3), (16.4, 3), 20)
        + [(16.4, 15)]
        + bez((16.4, 15), (10, 15), (8, 3), (1.6, 3), 20),
        ink,
        1.35,
    )


def i_catch(pen, ink, back):
    """the playhead between two arrows"""
    ln(pen, [(9, 5), (9, 16)], ink, 1.5)
    pen.poly([(5.4, 1.4), (12.6, 1.4), (12.6, 3.8), (9, 7), (5.4, 3.8)], ink)
    ln(pen, [(1.6, 7.4), (4.8, 10.6), (1.6, 13.8)], ink, 1.5)
    ln(pen, [(16.4, 7.4), (13.2, 10.6), (16.4, 13.8)], ink, 1.5)


def i_grid(pen, ink, back):
    for y in (3.4, 7.1, 10.8, 14.5):
        for x in (2.4, 6.8, 11.2, 15.6):
            pen.rect(x - 1.1, y - 1.1, x + 1.1, y + 1.1, ink, 0.3)


def i_snap(pen, ink, back):
    """a magnet"""
    ln(
        pen,
        [(14, 3.4)] + arc_points(9, 9.4, 5, 0, 180, 24) + [(4, 3.4)],
        ink,
        3.2,
        False,
    )
    for x in (4, 14):
        pen.rect(x - 1.7, 5.4, x + 1.7, 6.5, back)


def i_pointer(pen, ink, back):
    pen.poly(
        [(4.6, 1.6), (4.6, 14.2), (7.7, 11.5), (9.8, 16.2), (12, 15.2), (9.9, 10.7), (14, 10.5)],
        ink,
    )


def i_split(pen, ink, back):
    """scissors"""
    ring(pen, 4.4, 14, 2.2, ink, 1.4)
    ring(pen, 13.6, 14, 2.2, ink, 1.4)
    ln(pen, [(5.6, 12.2), (12.6, 1.8)], ink, 1.5)
    ln(pen, [(12.4, 12.2), (5.4, 1.8)], ink, 1.5)


def i_join(pen, ink, back):
    pen.rect(0.8, 5, 7, 13, ink, 1.2)
    pen.rect(11, 5, 17.2, 13, ink, 1.2)
    pen.rect(6.4, 7.8, 11.6, 10.2, ink)


def i_loopitem(pen, ink, back):
    """the sign for infinity"""
    points = curve(
        lambda t: (9 + 7.4 * math.sin(t), 9 + 4.4 * math.sin(2 * t) * 0.95), 0, 2 * math.pi, 60
    )
    ln(pen, points, ink, 1.5)


def i_ripple(pen, ink, back):
    pen.rect(1, 3.4, 5.6, 14.6, ink, 1)
    frame(pen, 8, 3.4, 12, 14.6, ink, 1, 1.2)
    ln(pen, [(12.6, 9), (15.4, 9)], ink, 1.5)
    head(pen, 17.6, 9, 0, ink, 3)


def i_trim(pen, ink, back):
    pen.rect(1.4, 4, 8, 14, ink, 1)
    frame(pen, 8.6, 4, 16.6, 14, ink, 1, 1.2)
    ln(pen, [(8.3, 1.6), (8.3, 16.4)], ink, 1.3)


def i_group(pen, ink, back):
    """two links of a chain"""
    left = [(7.4, 6.2), (4.8, 6.2)] + arc_points(4.8, 9.4, 3.2, 270, 90, 14) + [(7.4, 12.6)]
    right = [(10.6, 6.2), (13.2, 6.2)] + arc_points(13.2, 9.4, 3.2, -90, 90, 14) + [(10.6, 12.6)]
    ln(pen, left, ink, 1.5)
    ln(pen, right, ink, 1.5)
    ln(pen, [(6, 9.4), (12, 9.4)], ink, 1.5)


def i_lock(pen, ink, back):
    pen.rect(3, 8, 15, 16, ink, 1.6)
    ln(
        pen,
        [(5.6, 8), (5.6, 5.4)] + arc_points(9, 5.4, 3.4, 180, 360, 14) + [(12.4, 8)],
        ink,
        1.6,
    )
    dot(pen, 9, 11.6, 1.3, back)


def i_colors(pen, ink, back):
    """six swatches in two rows. The only icon with colours of its own"""
    swatches = (
        (214, 68, 62),
        (224, 150, 38),
        (206, 196, 48),
        (66, 176, 82),
        (52, 132, 214),
        (150, 82, 200),
    )
    for i, colour in enumerate(swatches):
        x = 1.6 + 5.2 * (i % 3)
        y = 3.8 + 5.4 * (i // 3)
        pen.rect(x, y, x + 4.4, y + 4.6, colour, 1)


def i_wave(pen, ink, back):
    heights = ((1.8, 1.6), (4.2, 4), (6.6, 6.6), (9, 3.2), (11.4, 7), (13.8, 4.2), (16.2, 1.8))
    for x, height in heights:
        ln(pen, [(x, 9 - height), (x, 9 + height)], ink, 1.3)


def i_fitv(pen, ink, back):
    ln(pen, [(4, 2), (14, 2)], ink, 1.4)
    ln(pen, [(4, 16), (14, 16)], ink, 1.4)
    ln(pen, [(9, 5.6), (9, 12.4)], ink, 1.3)
    head(pen, 9, 3.4, -90, ink, 2.6)
    head(pen, 9, 14.6, 90, ink, 2.6)


def i_fith(pen, ink, back):
    ln(pen, [(2, 4), (2, 14)], ink, 1.4)
    ln(pen, [(16, 4), (16, 14)], ink, 1.4)
    ln(pen, [(5.6, 9), (12.4, 9)], ink, 1.3)
    head(pen, 3.4, 9, 180, ink, 2.6)
    head(pen, 14.6, 9, 0, ink, 2.6)


def _lens(pen, ink):
    ring(pen, 7.6, 7.6, 5.4, ink, 1.5)
    ln(pen, [(11.7, 11.7), (16, 16)], ink, 2)


def i_zoomin(pen, ink, back):
    _lens(pen, ink)
    ln(pen, [(5.2, 7.6), (10, 7.6)], ink, 1.3)
    ln(pen, [(7.6, 5.2), (7.6, 10)], ink, 1.3)


def i_zoomout(pen, ink, back):
    _lens(pen, ink)
    ln(pen, [(5.2, 7.6), (10, 7.6)], ink, 1.3)


def i_marker(pen, ink, back):
    ln(pen, [(4, 2), (4, 16)], ink, 1.5)
    pen.poly([(4, 2.2), (15, 2.2), (12, 5.9), (15, 9.6), (4, 9.6)], ink)


def i_sletter(pen, ink, back):
    pen.text(9, 9.1, "S", 13.4, ink)


def i_mletter(pen, ink, back):
    pen.text(9, 9.1, "M", 12.6, ink)


def i_quant(pen, ink, back):
    pen.text(9, 9.1, "Q", 12, ink)


def i_mute(pen, ink, back):
    frame(pen, 1.8, 2, 16.2, 16, ink, 2.4)
    pen.text(9, 9.1, "M", 9.2, ink)


def i_fx(pen, ink, back):
    pen.text(9, 9.1, "fx", 12, ink)


def _midi_socket(pen, x, y, radius, pins, pin_size, ink, lw):
    """x, y: its middle. pins: how far the pins are from there"""
    ring(pen, x, y, radius, ink, lw)
    for angle in (0, 45, 90, 135, 180):
        dot(pen, *on_circle(x, 8.4, pins, angle), pin_size, ink)


def i_midiin(pen, ink, back):
    _midi_socket(pen, 10.6, 9, 6.4, 3.5, 0.9, ink, 1.35)
    ln(pen, [(0.8, 6.6), (3, 9), (0.8, 11.4)], ink, 1.4)


def i_midiout(pen, ink, back):
    _midi_socket(pen, 7.4, 9, 6.4, 3.5, 0.9, ink, 1.35)
    ln(pen, [(15, 6.6), (17.2, 9), (15, 11.4)], ink, 1.4)


def i_link(pen, ink, back):
    half = [(8, 6.4), (11, 3.4)] + arc_points(12.9, 5.1, 2.6, -135, 45, 12) + [(11.6, 10)]
    ln(pen, half, ink, 1.6)
    ln(pen, rot(half, 180), ink, 1.6)
    ln(pen, [(7, 11), (11, 7)], ink, 1.6)


def i_velocity(pen, ink, back):
    for x, height in ((2.6, 11), (6.9, 6.6), (11.2, 9), (15.5, 4)):
        ln(pen, [(x, 15.4), (x, 15.4 - height)], ink, 1.4)
        dot(pen, x, 15.4 - height, 1.6, ink)


def i_legato(pen, ink, back):
    """two notes, the first ends where the second begins"""
    pen.rect(1, 3.6, 8.6, 7.6, ink, 0.8)
    pen.rect(9.4, 10.4, 17, 14.4, ink, 0.8)
    ln(pen, [(9, 2), (9, 16)], ink, 1)


def i_human(pen, ink, back):
    """notes beside the grid"""
    pen.rect(1, 4, 7, 7.2, ink, 0.8)
    pen.rect(5.6, 8.4, 12, 11.6, ink, 0.8)
    pen.rect(11, 12.4, 17, 15.6, ink, 0.8)
    ln(pen, [(10.4, 4.6)] + bez((10.4, 4.6), (12.4, 1.4), (14, 7.6), (16.8, 4.2)), ink, 1.2)


def i_drum(pen, ink, back):
    pen.oval(1.6, 3, 16.4, 8.4, None, ink, 1.35)
    ln(
        pen,
        [(1.6, 5.7), (1.6, 12.4)]
        + bez((1.6, 12.4), (2.4, 16.6), (15.6, 16.6), (16.4, 12.4))
        + [(16.4, 5.7)],
        ink,
    )


def i_events(pen, ink, back):
    frame(pen, 1.4, 2.6, 16.6, 15.4, ink, 1.6, 1.25)
    for y in (6.8, 11.1):
        ln(pen, [(1.8, y), (16.2, y)], ink, 1)
    ln(pen, [(6.8, 3), (6.8, 15)], ink, 1)


def i_score(pen, ink, back):
    for y in (4, 6.6, 9.2, 11.8, 14.4):
        ln(pen, [(1, y), (17, y)], ink, 0.8)
    pen.oval(5, 9.6, 9.4, 13.2, ink)
    ln(pen, [(9, 11), (9, 2.4)], ink, 1.3)
    ln(pen, [(9, 2.4), (12.4, 5.4)], ink, 1.3)


def i_step(pen, ink, back):
    """four steps, the first and the third are on"""
    for x in (1.2, 9.8):
        pen.rect(x, 6, x + 3, 12.4, ink, 0.8)
    for x in (5.5, 14.1):
        frame(pen, x, 6, x + 3, 12.4, ink, 0.8, 1.1)


def i_collapse(pen, ink, back):
    ln(pen, [(2, 9), (16, 9)], ink, 1.4)
    ln(pen, [(9, 1), (9, 4)], ink, 1.3)
    head(pen, 9, 6.6, 90, ink, 3)
    ln(pen, [(9, 17), (9, 14)], ink, 1.3)
    head(pen, 9, 11.4, -90, ink, 3)


def i_razor(pen, ink, back):
    """a dashed frame around a block"""
    for x in (2, 6.5, 11, 15.2):
        for y in (2.4, 15.6):
            ln(pen, [(x, y), (min(16, x + 2), y)], ink, 1.3)
    for y in (5.4, 10):
        for x in (2, 16):
            ln(pen, [(x, y), (x, y + 2.4)], ink, 1.3)
    pen.rect(5, 5.4, 13, 12.6, ink, 1)


def i_marquee(pen, ink, back):
    ln(pen, [(9, 2), (9, 6.6)], ink, 1.4)
    ln(pen, [(9, 11.4), (9, 16)], ink, 1.4)
    ln(pen, [(2, 9), (6.6, 9)], ink, 1.4)
    ln(pen, [(11.4, 9), (16, 9)], ink, 1.4)


def i_new(pen, ink, back):
    ln(pen, [(10.4, 1.8), (3.6, 1.8), (3.6, 16.2), (14.4, 16.2), (14.4, 5.8), (10.4, 1.8)], ink)
    ln(pen, [(10.4, 2), (10.4, 5.8), (14.2, 5.8)], ink, 1.2)


def i_info(pen, ink, back):
    ring(pen, 9, 9, 7.4, ink)
    dot(pen, 9, 5.4, 1.1, ink)
    ln(pen, [(9, 8.4), (9, 13)], ink, 1.6)


def i_relsnap(pen, ink, back):
    i_snap(pen, ink, back)
    ln(pen, [(6.4, 1.4), (11.6, 1.4)], ink, 1.3)


def i_dock(pen, ink, back):
    frame(pen, 1.4, 2.6, 16.6, 15.4, ink, 1.8)
    pen.rect(1.8, 10, 16.2, 15, ink, 1)


def i_left(pen, ink, back):
    ln(pen, [(15, 9), (4, 9)], ink, 1.7)
    ln(pen, [(8, 4.4), (3.4, 9), (8, 13.6)], ink, 1.7)


def i_right(pen, ink, back):
    ln(pen, [(3, 9), (14, 9)], ink, 1.7)
    ln(pen, [(10, 4.4), (14.6, 9), (10, 13.6)], ink, 1.7)


def i_up(pen, ink, back):
    ln(pen, [(9, 15), (9, 4)], ink, 1.7)
    ln(pen, [(4.4, 8), (9, 3.4), (13.6, 8)], ink, 1.7)


def i_down(pen, ink, back):
    ln(pen, [(9, 3), (9, 14)], ink, 1.7)
    ln(pen, [(4.4, 10), (9, 14.6), (13.6, 10)], ink, 1.7)


def i_refresh(pen, ink, back):
    pen.arc(3, 3, 15, 15, -30, 250, ink, 1.7)
    head(pen, 15.4, 3.4, -60, ink, 3.6)


def i_mono(pen, ink, back):
    ring(pen, 9, 9, 5.6, ink, 1.7)


def i_stereo(pen, ink, back):
    ring(pen, 6.4, 9, 5, ink, 1.6)
    ring(pen, 11.6, 9, 5, ink, 1.6)


def i_phase(pen, ink, back):
    ring(pen, 9, 9, 5.2, ink, 1.6)
    ln(pen, [(3.4, 14.6), (14.6, 3.4)], ink, 1.6)


def i_route(pen, ink, back):
    ln(pen, [(2.4, 5.4), (14, 5.4)], ink, 1.6)
    ln(pen, [(10.8, 2.4), (14.4, 5.4), (10.8, 8.4)], ink, 1.6)
    ln(pen, [(15.6, 12.6), (4, 12.6)], ink, 1.6)
    ln(pen, [(7.2, 9.6), (3.6, 12.6), (7.2, 15.6)], ink, 1.6)


def i_midi(pen, ink, back):
    _midi_socket(pen, 9, 9, 7, 4, 1.1, ink, 1.5)


def i_textadd(pen, ink, back):
    ln(pen, [(2.4, 4.4), (9.6, 4.4)], ink, 1.7)
    ln(pen, [(6, 4.4), (6, 14.4)], ink, 1.7)
    ln(pen, [(10.4, 11), (16.4, 11)], ink, 1.6)
    ln(pen, [(13.4, 8), (13.4, 14)], ink, 1.6)


def i_trash(pen, ink, back):
    ln(pen, [(3, 5), (15, 5)], ink, 1.6)
    ln(pen, [(7, 5), (7, 3), (11, 3), (11, 5)], ink, 1.4)
    ln(pen, [(4.4, 5), (5.2, 15.2), (12.8, 15.2), (13.6, 5)], ink, 1.5)
    ln(pen, [(7.6, 7.8), (7.8, 12.6)], ink, 1.2)
    ln(pen, [(10.4, 7.8), (10.2, 12.6)], ink, 1.2)


def i_filter(pen, ink, back):
    pen.poly([(1.6, 2.6), (16.4, 2.6), (10.8, 9.2), (10.8, 15.6), (7.2, 13), (7.2, 9.2)], ink)


def i_speaker(pen, ink, back):
    pen.poly([(1.6, 6.6), (4.8, 6.6), (9, 3), (9, 15), (4.8, 11.4), (1.6, 11.4)], ink)
    pen.arc(6.4, 5.4, 13.6, 12.6, -50, 50, ink, 1.4)
    pen.arc(4.4, 2.4, 16.6, 15.6, -48, 48, ink, 1.4)


def i_save(pen, ink, back):
    ln(pen, [(9, 2), (9, 9.6)], ink, 1.5)
    ln(pen, [(5.8, 6.8), (9, 10), (12.2, 6.8)], ink, 1.5)
    ln(pen, [(2, 11), (2, 15.4), (16, 15.4), (16, 11)], ink, 1.5)


def i_bounce(pen, ink, back):
    ln(pen, [(9, 11), (9, 3)], ink, 1.5)
    ln(pen, [(5.8, 5.4), (9, 2.2), (12.2, 5.4)], ink, 1.5)
    ln(pen, [(5, 7.6), (2, 7.6), (2, 15.8), (16, 15.8), (16, 7.6), (13, 7.6)], ink, 1.5)


# ---------------- Media explorer ----------------


def i_insert(pen, ink, back):
    ln(pen, [(9, 1.6), (9, 6.4)], ink, 1.5)
    head(pen, 9, 9.4, 90, ink, 3.4)
    pen.rect(1.4, 11, 16.6, 16, ink, 1.2)


def i_autoplay(pen, ink, back):
    pen.arc(1.4, 1.4, 16.6, 16.6, -50, 250, ink, 1.5)
    head(pen, 15.4, 1.9, -50, ink, 3.2)
    pen.poly([(6.6, 5.2), (6.6, 12.8), (13, 9)], ink)


def i_onbar(pen, ink, back):
    ln(pen, [(3, 2), (3, 16)], ink, 1.6)
    pen.poly([(6.6, 3.6), (6.6, 14.4), (16, 9)], ink)


def _fork(pen, ink, x=9):
    """a tuning fork, x: its middle"""
    prongs = (
        [(x - 3.2, 1.6), (x - 3.2, 6.4)] + arc_points(x, 6.4, 3.2, 180, 0, 16) + [(x + 3.2, 1.6)]
    )
    ln(pen, prongs, ink, 1.7)
    ln(pen, [(x, 9.6), (x, 16.2)], ink, 1.7)


def i_pitch(pen, ink, back):
    _fork(pen, ink)


def i_pitchlock(pen, ink, back):
    _fork(pen, ink, 5.2)
    # a small lock in front of it
    pen.rect(9.4, 9.4, 18, 18, back)
    pen.rect(10, 11.4, 16.8, 16.6, ink, 1)
    shackle = curve(lambda t: (13.4 - 2 * math.cos(t), 10.6 - 2.2 * math.sin(t)), 0, math.pi, 12)
    ln(pen, shackle, ink, 1.3)
    ln(pen, [(11.4, 10.6), (11.4, 11.6)], ink, 1.3)
    ln(pen, [(15.4, 10.6), (15.4, 11.6)], ink, 1.3)


def i_double(pen, ink, back):
    pen.text(9, 9.1, "\u00d72", 12, ink)


def i_half(pen, ink, back):
    pen.text(9, 9.1, "\u00f72", 12, ink)


# ---------------- Track list of the piano roll ----------------


def i_eye(pen, ink, back):
    ln(
        pen,
        bez((1, 9), (5, 2.6), (13, 2.6), (17, 9), 20)
        + bez((17, 9), (13, 15.4), (5, 15.4), (1, 9), 20),
        ink,
        1.7,
    )
    dot(pen, 9, 9, 2.9, ink)


def i_unlock(pen, ink, back):
    pen.rect(3, 8, 15, 16, ink, 1.6)
    ln(pen, [(5.6, 8), (5.6, 5)] + arc_points(9, 5, 3.4, 180, 334.8, 14), ink, 1.8)
    dot(pen, 9, 11.6, 1.3, back)


def i_target(pen, ink, back):
    ln(pen, [(9, 1.8), (9, 7)], ink, 2)
    head(pen, 9, 11.4, 90, ink, 4.2)
    ln(pen, [(3, 15.2), (15, 15.2)], ink, 2.2)


def i_cross(pen, ink, back):
    ln(pen, [(4, 4), (14, 14)], ink, 1.9)
    ln(pen, [(14, 4), (4, 14)], ink, 1.9)


# ---------------- All icons by name ----------------

ICONS = {
    name[2:]: draw_icon for name, draw_icon in list(globals().items()) if name.startswith("i_")
}


def draw(pen, name, x, y, ink, size=BOX, back=CLEAR):
    ICONS[name](pen.smaller(x, y, size / BOX), ink, back)
