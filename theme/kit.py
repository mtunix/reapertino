"""Shared build kit. A part module (theme/parts/<name>.py) defines:

  def build(c): ...        c is a Ctx. Called once per variant.

Ctx:
  c.p['key']                    colour as (r,g,b) from the section [colors] of palettes/<variant>.toml
  c.track, c.mixer              the same for the sections [track] and [mixer]
  c.variant                     'classic' (Logic 11/12 look) or 'dark13' (Logic 13 look)
  c.color(key, rgb)             write a colour into the .ReaperTheme [color theme] section
  c.raw(key, value)             write any other value there (draw modes, ints)
  c.font(key, px, face, weight) write a font (user_font1..16, lb_font, lb_font2)
                                Fonts are shared and set by arrange.py: number n in rtconfig is the key user_font(n-1).
                                See theme/rtconfig/1-settings.txt for the sizes. 16 is free.
  c.img(name, w, h, draw, nine=None)  draw(d, u) paints in 100% units with d (a Pen) and is rendered at 100/150/200%.
                                nine=(left,top,right,bottom) adds the 1px pink 9-slice border REAPER expects.
  c.states(name, w, h, draw3, n=3)    a strip of n button states side by side (normal, hover, pressed);
                                draw3(d, u, i) paints state i. No border.
  c.vstack(name, w, h, draw3, n=3)    the same, stacked vertically (FX and send list images).
"""

import difflib
import re
import io, os, tomllib
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
SCALES = (1, 1.5, 2)
SS = 6
PINK = (255, 0, 255, 255)
YELLOW = (255, 255, 0, 255)
INTER = {400: "Inter-Regular.ttf", 500: "Inter-Medium.ttf"}
FONTS = os.path.join(os.path.dirname(HERE), "fonts")


def font(weight=500):
    return f"{FONTS}/{INTER[weight]}"


def rgb(h):
    """ "#RRGGBB" -> (r, g, b), "#RRGGBBAA" -> (r, g, b, opacity)"""
    h = h.lstrip("#")
    return tuple(int(h[i : i + 2], 16) for i in range(0, len(h), 2))


PALETTE_SECTIONS = ("colors", "track", "mixer")


def read_palette(variant, own_colours):
    """The colours of a look as {section: {name: (r, g, b)}}. own_colours has the same form, with texts such as "#FF8800",
    and needs only the colours that shall be different."""
    with open(f"{HERE}/palettes/{variant}.toml", "rb") as f:
        texts = tomllib.load(f)
    palette = {
        section: {k: rgb(v) for k, v in texts[section].items()} for section in PALETTE_SECTIONS
    }
    for section, colours in own_colours.items():
        if section not in palette:
            raise ValueError(f"there is no section [{section}], only [{'], ['.join(palette)}]")
        for name, text in colours.items():
            if name not in palette[section]:
                near = difflib.get_close_matches(name, palette[section], 1)
                hint = (
                    f'. Do you mean "{near[0]}"?'
                    if near
                    else f", see theme/palettes/{variant}.toml"
                )
                raise ValueError(f'there is no colour "{name}" in [{section}]{hint}')
            digits = len(texts[section][name]) - 1
            if not re.fullmatch(rf"#[0-9A-Fa-f]{{{digits}}}", str(text)):
                raise ValueError(f'{name} = "{text}": a colour looks like "{texts[section][name]}"')
            palette[section][name] = rgb(text)
    return palette


def native(c):
    return c[0] | c[1] << 8 | c[2] << 16


def mix(a, b, t):
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def lighten(c, t):
    return mix(c, (255, 255, 255), t)


def darken(c, t):
    return mix(c, (0, 0, 0), t)


class Scale:
    def __init__(s, f):
        s.f = f

    def __call__(s, v):
        return int(v * s.f + 0.5) if v >= 0 else -int(-v * s.f + 0.5)

    def __str__(s):
        return f"{round(s.f * 100)}"


class Pen:
    """Drawing in 100% units on a supersampled canvas; colours are (r,g,b) or (r,g,b,a)."""

    def __init__(s, im, f, ox=0, oy=0):
        s.im, s.f, s.ox, s.oy, s.d = im, f, ox, oy, ImageDraw.Draw(im)

    def q(s, *v):
        return [(x + (s.ox if i % 2 == 0 else s.oy)) * s.f for i, x in enumerate(v)]

    @staticmethod
    def col(c):
        return None if c is None else tuple(c) if len(c) == 4 else tuple(c) + (255,)

    def box(s, x0, y0, x1, y1):
        a = s.q(x0, y0, x1, y1)
        return [a[0], a[1], max(a[0], a[2] - 1), max(a[1], a[3] - 1)]

    def rect(s, x0, y0, x1, y1, fill=None, r=0, line=None, lw=1, corners=None):
        s.d.rounded_rectangle(
            s.box(x0, y0, x1, y1),
            r * s.f,
            fill=s.col(fill),
            outline=s.col(line),
            width=max(1, round(lw * s.f)) if line else 0,
            corners=corners,
        )

    def oval(s, x0, y0, x1, y1, fill=None, line=None, lw=1):
        s.d.ellipse(
            s.box(x0, y0, x1, y1),
            fill=s.col(fill),
            outline=s.col(line),
            width=max(1, round(lw * s.f)) if line else 0,
        )

    def poly(s, pts, fill):
        s.d.polygon([tuple(s.q(*p)) for p in pts], fill=s.col(fill))

    def line(s, pts, fill, lw=1):
        s.d.line(
            [tuple(s.q(*p)) for p in pts],
            fill=s.col(fill),
            width=max(1, round(lw * s.f)),
            joint="curve",
        )

    def arc(s, x0, y0, x1, y1, a, b, fill, lw=1):
        s.d.arc(s.box(x0, y0, x1, y1), a, b, fill=s.col(fill), width=max(1, round(lw * s.f)))

    def vgrad(s, x0, y0, x1, y1, top, bottom, r=0):
        """vertical gradient, clipped to a rounded box"""
        b = [int(v) for v in s.q(x0, y0, x1, y1)]
        w, h = b[2] - b[0], b[3] - b[1]
        t, m = s.col(top), s.col(bottom)
        g = Image.new("RGBA", (1, h))
        [g.putpixel((0, y), mix(t, m, y / max(1, h - 1))) for y in range(h)]
        k = Image.new("L", (w, h), 0)
        ImageDraw.Draw(k).rounded_rectangle((0, 0, w - 1, h - 1), r * s.f, fill=255)
        s.im.paste(g.resize((w, h)), (b[0], b[1]), k)

    def text(s, x, y, t, size, fill, weight=500, anchor="mm"):
        s.d.text(
            tuple(s.q(x, y)),
            t,
            font=ImageFont.truetype(font(weight), size * s.f),
            fill=s.col(fill),
            anchor=anchor,
        )


def border(im, n, k):
    """1px frame: pink marks the parts that must not stretch (left,top on the first row/column, right,bottom on the last)."""
    w, h = im.size
    l, t, r, b = (round(v * k) for v in n)
    o = Image.new("RGBA", (w + 2, h + 2), (0, 0, 0, 0))
    o.paste(im, (1, 1))
    if l + r > w or t + b > h:
        raise ValueError(f"9-slice margins {n} do not fit {w}x{h}")
    for x in range(l + 1):
        o.putpixel((x, 0), PINK)
    for y in range(t + 1):
        o.putpixel((0, y), PINK)
    for x in range(w + 1 - r, w + 2):
        o.putpixel((x, h + 1), PINK)
    for y in range(h + 1 - b, h + 2):
        o.putpixel((w + 1, y), PINK)
    return o


class Ctx:
    def __init__(s, variant, own_colours=None):
        s.variant = variant
        palette = read_palette(variant, own_colours or {})
        s.p, s.track, s.mixer = (palette[section] for section in PALETTE_SECTIONS)
        s.files = {}
        s.colors = {}
        s.fonts = {}

    def color(s, k, c):
        s.colors[k] = native(rgb(c) if isinstance(c, str) else c)

    def raw(s, k, v):
        s.colors[k] = int(v)

    def font(s, k, px, face="Inter Medium", weight=500):
        b = (
            (-px).to_bytes(4, "little", signed=True)
            + bytes(12)
            + weight.to_bytes(4, "little")
            + bytes([0, 0, 0, 0, 3, 2, 1, 2])
            + face.encode().ljust(32, b"\0")[:32]
        )
        s.fonts[k] = (b + bytes([sum(b) & 255])).hex().upper()

    def _put(s, name, k, im):
        s.files[("" if k == 1 else f"{round(k * 100)}/") + name] = im

    def _render(s, w, h, k, paint):
        im = Image.new("RGBA", (round(w * k) * SS, round(h * k) * SS), (0, 0, 0, 0))
        paint(im, k * SS)
        return im.resize((round(w * k), round(h * k)), Image.BOX)

    def img(s, name, w, h, draw, nine=None):
        for k in SCALES:
            im = s._render(w, h, k, lambda c, f: draw(Pen(c, f), k))
            s._put(name, k, border(im, nine, k) if nine else im)

    def states(s, name, w, h, draw3, n=3, vertical=False):
        for k in SCALES:
            one = [s._render(w, h, k, lambda c, f: draw3(Pen(c, f), k, i)) for i in range(n)]
            a, b = one[0].size
            o = Image.new("RGBA", (a, b * n) if vertical else (a * n, b))
            for i, x in enumerate(one):
                o.paste(x, (0, b * i) if vertical else (a * i, 0))
            s._put(name, k, o)

    def vstack(s, name, w, h, draw3, n=3):
        s.states(name, w, h, draw3, n, True)


def png(im):
    b = io.BytesIO()
    im.save(b, "PNG", optimize=True)
    return b.getvalue()
