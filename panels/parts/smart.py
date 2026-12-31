"""Pictures and colours of the Smart Controls, see features() in panels/build.py

  knob_l, knob_m, knob_s   the knob in three sizes, one picture for each place of the pointer. The
                           light comes from above and stays there while the knob turns
  ticks_..., lit_...       the scale around it, dark and lit; the panel copies single lines out of
                           the lit one (sc_tick in reapertino_panel_smart.lua counts the same way)
  shadow_..., glow_...     below the knob, and around the control that is chosen

A sheet to look at (theme/ must be found):  PYTHONPATH=theme python3 panels/parts/smart.py out.png
"""

import math
import sys

from parts.icons import frame, ln
from PIL import Image, ImageChops, ImageDraw, ImageFilter

PRE = "sc_"  # in front of the names
WHITE = (255, 255, 255)
HOLE = (0, 0, 0, 0)  # takes away what is there

SIZES = {"l": (66, 121), "m": (48, 91), "s": (34, 61)}  # diameter, number of pictures
LARGEST = 66
TURN = 150  # degrees to both sides of the top
TICKS = 21
BIG_TICK = 5  # each 5th one is longer
SMOOTH = 3  # the knob is drawn so many times larger
GLOW = (92, 170, 255)

# Colours of the knob, (at the top, at the bottom) where there are two
DARK_KNOB = {
    "rim": ((96, 97, 99), (10, 10, 11)),
    "body": ((52, 53, 55), (20, 20, 21)),
    "grip": ((66, 67, 70), (34, 34, 36)),
    "groove": (9, 9, 10),
    "light": (150, 152, 156),
}
CLASSIC_KNOB = {
    "rim": ((150, 150, 150), (40, 40, 40)),
    "body": ((78, 78, 79), (36, 36, 37)),
    "grip": ((104, 104, 105), (58, 58, 59)),
    "groove": (24, 24, 25),
    "light": (190, 190, 190),
}
POINTER = (244, 245, 247, 255)


# ---------------- The knob ----------------


class KnobCanvas:
    """scale: pixels of the canvas for one of the panel at 100 %. angle: of the pointer, in degrees
    from the top, clockwise"""

    def __init__(self, size, k, angle):
        self.pixels = round(size * k)
        self.side = self.pixels * SMOOTH
        self.scale = self.side / size
        self.centre = self.side / 2
        self.radius = self.side / 2 - 1.2 * self.scale
        t = math.radians(angle)
        self.dx, self.dy = math.sin(t), -math.cos(t)
        self.image = Image.new("RGBA", (self.side, self.side), (0, 0, 0, 0))

    def at(self, along, across):
        """a point, measured from the centre along the pointer and to its side"""
        x = self.centre + self.dx * along - self.dy * across
        y = self.centre + self.dy * along + self.dx * across
        return x, y

    def empty_mask(self):
        return Image.new("L", (self.side, self.side), 0)

    def disc(self, radius):
        """a mask"""
        mask = self.empty_mask()
        a, b = self.centre - radius, self.centre + radius
        ImageDraw.Draw(mask).ellipse((a, a, b, b), fill=255)
        return mask

    def across_knob(self, start, end, strength=255):
        """a mask: a stripe beside the pointer, from one side of the knob to the other"""
        mask = self.empty_mask()
        far = 2 * self.radius
        corners = [self.at(-far, start), self.at(far, start), self.at(far, end), self.at(-far, end)]
        ImageDraw.Draw(mask).polygon(corners, fill=strength)
        return ImageChops.multiply(mask, self.disc(self.radius - 1 * self.scale))

    def gradient(self, top, bottom, start=0, end=1):
        """start, end: parts of the height"""
        column = Image.new("RGB", (1, self.side))
        for y in range(self.side):
            part = min(1, max(0, (y / self.side - start) / (end - start)))
            colour = tuple(round(a + (b - a) * part) for a, b in zip(top, bottom))
            column.putpixel((0, y), colour)
        return column.resize((self.side, self.side))

    def plain(self, colour):
        return Image.new("RGB", (self.side, self.side), colour)

    def paste(self, picture, mask):
        self.image.paste(picture, (0, 0), mask)


def knob(size, k, dark, angle):
    """one picture. k: the scale of the screen"""
    colours = DARK_KNOB if dark else CLASSIC_KNOB
    canvas = KnobCanvas(size, k, angle)
    radius, scale = canvas.radius, canvas.scale
    canvas.paste(canvas.gradient(*colours["rim"]), canvas.disc(radius))
    canvas.paste(canvas.gradient(*colours["body"], 0.05, 0.95), canvas.disc(radius - 1 * scale))

    # the grip: a bar across the knob with rounded flanks
    half = radius * 0.40
    flank = 3.0 * scale * size / LARGEST
    # the flank that looks up catches light, the other one lies in shadow. The outer normal of a
    # flank is (-dy, dx) * side; it looks up when dx * side < 0
    for side in (-1, 1):
        shadow_here = max(0, canvas.dx * side)
        mask = canvas.across_knob(
            side * half * 0.92, side * (half + flank), round(120 + 135 * shadow_here)
        )
        canvas.paste(canvas.plain(colours["groove"]), mask)
    canvas.paste(canvas.gradient(*colours["grip"], 0.0, 1), canvas.across_knob(-half, half))
    for side in (-1, 1):
        light = max(0, -canvas.dx * side)
        if light > 0.05:
            draw_edge(canvas, side * (half - 0.5 * scale), light, colours["light"])
    draw_pointer(canvas, max(1.6, size / LARGEST * 2.4) * scale)
    return canvas.image.resize((canvas.pixels, canvas.pixels), Image.BOX)


def draw_edge(canvas, across, light, colour):
    """the light on an edge of the grip"""
    mask = canvas.empty_mask()
    far = 2 * canvas.radius
    ends = [canvas.at(-far, across), canvas.at(far, across)]
    width = max(1, round(1 * canvas.scale))
    ImageDraw.Draw(mask).line(ends, fill=round(110 * light), width=width)
    inside = canvas.disc(canvas.radius - 1.6 * canvas.scale)
    canvas.paste(canvas.plain(colour), ImageChops.multiply(mask, inside))


def draw_pointer(canvas, width):
    draw = ImageDraw.Draw(canvas.image)
    ends = [canvas.at(canvas.radius * 0.44, 0), canvas.at(canvas.radius * 0.93, 0)]
    draw.line(ends, fill=POINTER, width=round(width))
    for x, y in ends:
        box = (x - width / 2, y - width / 2, x + width / 2, y + width / 2)
        draw.ellipse(box, fill=POINTER)


# ---------------- Around the knob ----------------


def ring(size):
    """width of the pictures around the knob"""
    return size + 2 * round(size * 0.17 + 2)


def ticks(size, k, color, dim):
    """the scale. dim: how strong it is, 0 to 1"""
    width = round(ring(size) * k)
    side = width * 4
    scale = side / (ring(size))
    centre = side / 2
    image = Image.new("RGBA", (side, side), color + (0,))
    draw = ImageDraw.Draw(image)
    for i in range(TICKS):
        angle = math.radians(-TURN + 2 * TURN * i / (TICKS - 1))
        x, y = math.sin(angle), -math.cos(angle)
        big = i % BIG_TICK == 0
        inner = size / 2 + max(2.2, size * 0.05)
        outer = inner + size * (0.105 if big else 0.075)
        # at 100% two whole pixels, or the one at the top falls between them
        if big and k == 1:
            thick = 2
        else:
            thick = (1.5 if big else 1.2) * max(0.85, size / LARGEST)
        draw.line(
            [(centre + x * r * scale, centre + y * r * scale) for r in (inner, outer)],
            fill=color + (round(255 * dim),),
            width=round(thick * scale),
        )
    return image.resize((width, width), Image.BOX)


def blurred(width, box, strength, radius, colour):
    """a soft ellipse. box: at double size"""
    mask = Image.new("L", (width * 2, width * 2), 0)
    ImageDraw.Draw(mask).ellipse(box, fill=strength)
    mask = mask.filter(ImageFilter.GaussianBlur(radius)).resize((width, width), Image.BOX)
    result = Image.new("RGBA", (width, width), colour + (0,))
    result.putalpha(mask)
    return result


def shadow(size, k):
    width = round(ring(size) * k)
    radius = size * k
    lower = size * 0.12 * k * 1.4
    box = (width - radius, width - radius + lower, width + radius, width + radius + lower)
    return blurred(width, box, 190, size * 0.05 * k * 2, (0, 0, 0))


def glow(size, k, color=GLOW):
    width = round(ring(size) * k)
    radius = (size / 2 + 2.2) * k * 2
    box = (width - radius, width - radius, width + radius, width + radius)
    return blurred(width, box, 255, size * 0.045 * k * 2, color)


def other_pictures(context, k):
    """{name: [frames]}, all pictures of the knob for this scale"""
    dark = context.variant == "dark13"
    result = {}
    for name, (size, count) in SIZES.items():
        angles = [-TURN + 2 * TURN * i / (count - 1) for i in range(count)]
        result["knob_" + name] = [knob(size, k, dark, angle) for angle in angles]
        result["ticks_" + name] = [ticks(size, k, WHITE, 0.34 if dark else 0.42)]
        result["lit_" + name] = [ticks(size, k, WHITE, 1)]
        result["shadow_" + name] = [shadow(size, k)]
        result["glow_" + name] = [glow(size, k)]
    return result


# ---------------- Icons ----------------


def inspector(pen):
    """two switches, one off, one on"""
    frame(pen, 0.6, 0.6, 13.4, 5.4, WHITE, 1.1, 2.4)
    pen.oval(1.7, 1.7, 4.3, 4.3, WHITE)
    pen.rect(0, 7, 14, 13, WHITE, 3)
    pen.oval(8.9, 8.2, 12.5, 11.8, HOLE)


def window(pen):
    """three sliders: the plug-in's window"""
    for y, x in ((1.5, 8.5), (5.5, 3.5), (9.5, 7)):
        ln(pen, [(0.6, y), (11.4, y)], WHITE, 1)
        pen.oval(x - 1.5, y - 1.5, x + 1.5, y + 1.5, WHITE)


def chain(pen):
    """slots below each other"""
    for y in (0, 4.2, 8.4):
        pen.rect(0, y, 12, y + 2.6, WHITE, 1.2)


def automation_line(pen):
    ln(pen, [(0.7, 6.3), (3, 2), (5.4, 4.6), (8.3, 0.9)], WHITE, 1.2)


# name: (width, height, drawing)
PICTURES = {
    "inspector": (14, 13, inspector),
    "window": (12, 11, window),
    "chain": (12, 11, chain),
    "line": (9, 7, automation_line),
}

# ---------------- Colours ----------------

# name: (Dark 13, Classic), see panels/colours.py
COLOURS = {
    # behind the knobs, from the top to the bottom, when the track has no colour
    "back1": ("#3E6288", "#5C7086"),
    "back2": ("#1B2C3F", "#343F4C"),
    # around a group
    "frame": "#E8EEF4",
    "label": "#F0F3F6",
    "value": ("#C4CED8", "#D6DCE2"),
    "title": "#DEE6EE",
    "well": ("#13161A", "#282B2F"),
    # the live spectrum behind the curve of the equalizer
    "analyzer": ("#A9BED2", "#CAD6E2"),
    # the control that is chosen
    "glow": "#5CAAFF",
}


# ---------------- A sheet to look at ----------------


def sheet(path):
    result = Image.new("RGBA", (980, 620), (30, 31, 33, 255))
    y = 10
    for k, places, height in ((1, (0, 0.33, 0.5, 0.8), 105), (2, (0.2, 0.7), 195)):
        for dark in (True, False):
            if not dark:
                result.paste((74, 74, 74, 255), (0, y - 5, 980, y + height - 5))
            x = 10
            for size, _ in SIZES.values():
                for place in places:
                    lines = ticks(size, k, WHITE, 0.34)
                    result.alpha_composite(shadow(size, k), (x, y))
                    result.alpha_composite(lines, (x, y))
                    edge = (lines.width - round(size * k)) // 2
                    picture = knob(size, k, dark, -TURN + 2 * TURN * place)
                    result.alpha_composite(picture, (x + edge, y + edge))
                    x += lines.width + 16
            y += height
    result.save(path)


if __name__ == "__main__":
    sheet(sys.argv[1])
