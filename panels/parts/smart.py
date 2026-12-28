"""Pictures and colours of the Smart Controls, see features() in panels/build.py

knob_l, knob_m, knob_s   the knob in three sizes, one picture per place of the pointer. The light comes from above and stays there while the knob turns
ticks_* / lit_*          the scale around it, dark and lit; the panel copies single lines out of the lit one (sc_tick in reapertino_panel_smart.lua counts the same way)"""

import math
from PIL import Image, ImageChops, ImageDraw, ImageFilter

PRE = "sc_"
SIZES = dict(l=(66, 121), m=(48, 91), s=(34, 61))  # diameter, number of pictures
TURN = 150  # degrees to both sides of the top
TICKS = 21
SS = 3


# width of the picture with the scale
def ring(size):
    return size + 2 * round(size * 0.17 + 2)


def knob(size, k, dark, angle):
    """one picture; angle in degrees from the top, clockwise"""
    n = round(size * k)
    N = n * SS
    f = N / size
    c = N / 2
    R = N / 2 - 1.2 * f

    def disc(r):
        m = Image.new("L", (N, N), 0)
        ImageDraw.Draw(m).ellipse((c - r, c - r, c + r, c + r), fill=255)
        return m

    def fade(top, bottom, h0=0, h1=1):
        g = Image.new("RGB", (1, N))
        [
            g.putpixel(
                (0, y),
                tuple(
                    round(a + (b - a) * min(1, max(0, (y / N - h0) / (h1 - h0))))
                    for a, b in zip(top, bottom)
                ),
            )
            for y in range(N)
        ]
        return g.resize((N, N))

    # where the pointer looks
    a = math.radians(angle)
    dx, dy = math.sin(a), -math.cos(a)
    im = Image.new("RGBA", (N, N), (0, 0, 0, 0))
    rim = ((96, 97, 99), (10, 10, 11)) if dark else ((150, 150, 150), (40, 40, 40))
    body = ((52, 53, 55), (20, 20, 21)) if dark else ((78, 78, 79), (36, 36, 37))
    im.paste(fade(*rim), (0, 0), disc(R))
    im.paste(fade(*body, 0.05, 0.95), (0, 0), disc(R - 1 * f))
    # the grip: a bar across the knob with rounded flanks
    w = R * 0.40
    q = lambda s, t: (c + dx * s - dy * t, c + dy * s + dx * t)

    def bar(half):
        m = Image.new("L", (N, N), 0)
        ImageDraw.Draw(m).polygon(
            [q(-2 * R, -half), q(2 * R, -half), q(2 * R, half), q(-2 * R, half)], fill=255
        )
        return ImageChops.multiply(m, disc(R - 1 * f))

    groove = Image.new("RGB", (N, N), (9, 9, 10) if dark else (24, 24, 25))
    # the flank that looks up catches light, the other one lies in shadow
    for side in (-1, 1):
        # its outer normal is (-dy,dx)*side; up means dx*side<0
        lit = max(0, dx * side)
        m = Image.new("L", (N, N), 0)
        ImageDraw.Draw(m).polygon(
            [
                q(-2 * R, side * w * 0.92),
                q(2 * R, side * w * 0.92),
                q(2 * R, side * (w + 3.0 * f * size / 66)),
                q(-2 * R, side * (w + 3.0 * f * size / 66)),
            ],
            fill=round(120 + 135 * lit),
        )
        im.paste(groove, (0, 0), ImageChops.multiply(m, disc(R - 1 * f)))
    top = ((66, 67, 70), (34, 34, 36)) if dark else ((104, 104, 105), (58, 58, 59))
    im.paste(fade(*top, 0.0, 1), (0, 0), bar(w))
    for side in (-1, 1):
        up = max(0, -dx * side)
        if up > 0.05:
            m = Image.new("L", (N, N), 0)
            ImageDraw.Draw(m).line(
                [q(-2 * R, side * (w - 0.5 * f)), q(2 * R, side * (w - 0.5 * f))],
                fill=round(110 * up),
                width=max(1, round(1 * f)),
            )
            im.paste(
                Image.new("RGB", (N, N), (150, 152, 156) if dark else (190, 190, 190)),
                (0, 0),
                ImageChops.multiply(m, disc(R - 1.6 * f)),
            )
    lw = max(1.6, size / 66 * 2.4) * f
    L = ImageDraw.Draw(im)
    s0, s1 = R * 0.44, R * 0.93
    L.line([q(s0, 0), q(s1, 0)], fill=(244, 245, 247, 255), width=round(lw))
    for s in (s0, s1):
        x, y = q(s, 0)
        L.ellipse((x - lw / 2, y - lw / 2, x + lw / 2, y + lw / 2), fill=(244, 245, 247, 255))
    return im.resize((n, n), Image.BOX)


def ticks(size, k, color, dim):
    W = round(ring(size) * k)
    N = W * 4
    f = N / (ring(size))
    c = N / 2
    im = Image.new("RGBA", (N, N), color + (0,))
    d = ImageDraw.Draw(im)
    for i in range(TICKS):
        a = math.radians(-TURN + 2 * TURN * i / (TICKS - 1))
        big = i % 5 == 0
        r0 = size / 2 + max(2.2, size * 0.05)
        r1 = r0 + size * (0.105 if big else 0.075)
        w = 2 if big and k == 1 else (1.5 if big else 1.2) * max(0.85, size / 66)
        # at 100% two whole pixels, or the one at the top falls between them
        x, y = math.sin(a), -math.cos(a)
        d.line(
            [(c + x * r0 * f, c + y * r0 * f), (c + x * r1 * f, c + y * r1 * f)],
            fill=color + (round(255 * dim),),
            width=round(w * f),
        )
    return im.resize((W, W), Image.BOX)


def shadow(size, k):
    W = round(ring(size) * k)
    im = Image.new("L", (W * 2, W * 2), 0)
    r = size * k
    c = W
    ImageDraw.Draw(im).ellipse(
        (c - r, c - r + size * 0.12 * k * 1.4, c + r, c + r + size * 0.12 * k * 1.4), fill=190
    )
    im = im.filter(ImageFilter.GaussianBlur(size * 0.05 * k * 2)).resize((W, W), Image.BOX)
    o = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    o.putalpha(im)
    return o


def glow(size, k, color=(92, 170, 255)):  # around the control that is chosen
    W = round(ring(size) * k)
    im = Image.new("L", (W * 2, W * 2), 0)
    r = (size / 2 + 2.2) * k * 2
    c = W
    ImageDraw.Draw(im).ellipse((c - r, c - r, c + r, c + r), fill=255)
    a = im.filter(ImageFilter.GaussianBlur(size * 0.045 * k * 2)).resize((W, W), Image.BOX)
    o = Image.new("RGBA", (W, W), color + (0,))
    o.putalpha(a)
    return o


def more(c, k):
    dark = c.variant == "dark13"
    o = {}
    for n, (size, count) in SIZES.items():
        o["knob_" + n] = [
            knob(size, k, dark, -TURN + 2 * TURN * i / (count - 1)) for i in range(count)
        ]
        o["ticks_" + n] = [ticks(size, k, (255, 255, 255), 0.34 if dark else 0.42)]
        o["lit_" + n] = [ticks(size, k, (255, 255, 255), 1)]
        o["shadow_" + n] = [shadow(size, k)]
        o["glow_" + n] = [glow(size, k)]
    return o


W = (255, 255, 255)
HOLE = (0, 0, 0, 0)


def line(d, q, w=1.1):
    from parts import icons

    icons.ln(d, q, W, w)


def inspector(d):  # two switches, one off, one on
    from parts import icons

    icons.frame(d, 0.6, 0.6, 13.4, 5.4, W, 1.1, 2.4)
    d.oval(1.7, 1.7, 4.3, 4.3, W)
    d.rect(0, 7, 14, 13, W, 3)
    d.oval(8.9, 8.2, 12.5, 11.8, HOLE)


def window(d):  # three sliders: the plug-in's window
    for y, x in ((1.5, 8.5), (5.5, 3.5), (9.5, 7)):
        line(d, [(0.6, y), (11.4, y)], 1)
        d.oval(x - 1.5, y - 1.5, x + 1.5, y + 1.5, W)


def chain(d):  # slots below each other
    [d.rect(0, y, 12, y + 2.6, W, 1.2) for y in (0, 4.2, 8.4)]


# an automation line
def line_sign(d):
    line(d, [(0.7, 6.3), (3, 2), (5.4, 4.6), (8.3, 0.9)], 1.2)


PICTURES = dict(
    inspector=(14, 13, inspector),
    window=(12, 11, window),
    chain=(12, 11, chain),
    line=(9, 7, line_sign),
)


def colours(dark, L, p):
    # back1, back2: behind the knobs, from the top to the bottom, when the track has no colour.
    # frame: around a group. glow: the control that is chosen
    return dict(
        back1=(62, 98, 136) if dark else (92, 112, 134),
        back2=(27, 44, 63) if dark else (52, 63, 76),
        frame=(232, 238, 244),
        label=(240, 243, 246),
        value=(196, 206, 216) if dark else (214, 220, 226),
        title=(222, 230, 238),
        well=(19, 22, 26) if dark else (40, 43, 47),
        glow=(92, 170, 255),
    )


if __name__ == "__main__":  # a sheet to look at:  python3 smart.py out.png
    import sys

    o = Image.new("RGBA", (980, 620), (30, 31, 33, 255))
    y = 10
    for k in (1, 2):
        for dark in (True, False):
            x = 10
            if not dark:
                o.paste((74, 74, 74, 255), (0, y - 5, 980, y + (100 if k == 1 else 190)))
            for n, (size, count) in SIZES.items():
                for v in (0, 0.33, 0.5, 0.8) if k == 1 else (0.2, 0.7):
                    t = ticks(size, k, (255, 255, 255), 0.34)
                    b = ticks(size, k, (255, 255, 255), 1)
                    W = t.size[0]
                    s = shadow(size, k)
                    o.alpha_composite(s, (x, y))
                    o.alpha_composite(t, (x, y))
                    e = (W - round(size * k)) // 2
                    o.alpha_composite(knob(size, k, dark, -TURN + 2 * TURN * v), (x + e, y + e))
                    x += W + 16
            y += 105 if k == 1 else 195
    o.save(sys.argv[1])
