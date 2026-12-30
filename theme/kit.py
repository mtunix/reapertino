"""The tools for drawing the theme: colours, a pen, and the collection of finished pictures. theme/build.py calls build(c) in every
file of theme/parts, and these draw with what is explained here.

To find the drawing of a picture, look at build() near the top of these files. It names the pictures beside the functions that draw them.
"mcp_mute_*" stands for mcp_mute_on.png, mcp_mute_off.png and so on.

How a picture is made
---------------------
REAPER wants a picture three times: for screens at 100 %, 150 % and 200 %, and what is in a layout (tracks, mixer, control bar) also
for 125 %. So a part does not make pictures. It has functions that draw, and the kit calls them once for each size:

    def build(c):

        def draw_lamp(pen, scale):
            pen.rect(0, 0, 20, 20, c.p["button"], r=4)
            pen.oval(6, 6, 14, 14, c.p["rec"])

        c.img("my_lamp.png", 20, 20, draw_lamp)

Units       All places and sizes are in pixels of a screen at 100 %, from the top left corner. Fractions are welcome.
Edges       The pen draws six times larger, then the picture is made small (supersampling, SS). So edges are smooth, and an edge
            between two pixels gives a soft pixel. That is why many numbers here are fine tuned, like 0.6 or 12.3.
scale       1, 1.25, 1.5 or 2. Only a few drawings need it, to end on a whole pixel of the screen.
            At 125 % hardly any size is whole. There the pen moves the edges of a box that are whole numbers to whole pixels.
Colours     (red, green, blue) or (red, green, blue, opacity), 0 to 255. A shape replaces what is below it, also when it is
            translucent: painting with CLEAR cuts a hole.

A button    has three pictures side by side in one file: normal, mouse over, pressed. The drawing gets the number as `state`,
            0, 1 or 2. shade() makes the three colours from one:

        def draw_button(pen, scale, state):
            pen.rect(0, 0, 18, 17, shade(c.p["mute"], state), r=4)
            pen.text(9, 8.8, "M", 10.5, WHITE)

        c.states("my_button.png", 18, 17, draw_button)

A knob      has many states, one below the other: c.vstack("my_knob.png", 22, 22, draw_knob, 49).

Stretching  When REAPER has to make a picture larger, `nine=(left, top, right, bottom)` says how many pixels at each side keep
            their size. The kit adds a border of one pixel, and there REAPER reads these numbers as pink lines. The middle is
            stretched, so it must look good that way. A picture without `nine` is stretched as a whole.

What is in c (class Ctx)
------------------------
    c.p["mute"]                     a colour of the section [colors] of the palette, theme/palettes/<look>.toml
    c.track["fx"], c.mixer["fx"]    a colour of the sections [track] and [mixer]
    c.variant                       "classic" (Logic 11 and 12) or "dark13" (Logic 13)

    c.img(name, width, height, draw, nine)                 one picture:  draw(pen, scale)
    c.states(name, width, height, draw, count, ...)        states side by side:  draw(pen, scale, state)
    c.vstack(name, width, height, draw, count)             states one below the other
    c.hidpi_states(name, width, height, draw)              the buttons on regions, they have other names
    c.empty(name, width, height, count)                    a picture with nothing in it. REAPER would take its own if it were missing
    c.files["150/my_lamp.png"]                             the finished pictures

    c.color("col_cursor", (188, 188, 188))                 a colour of the .ReaperTheme file, REAPER draws with it
    c.raw("playcursor_drawmode", number)                   any other number there, see draw_mode()
    c.font("tl_font", 11)                                  a font there. user_font(n-1) is number n in theme/rtconfig, the sizes
                                                           are listed in theme/rtconfig/1-settings.txt"""

import colorsys
import difflib
import io
import os
import re
import tomllib

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
FONTS = os.path.join(os.path.dirname(HERE), "fonts")
FONT_FILES = {400: "Inter-Regular.ttf", 500: "Inter-Medium.ttf"}  # by weight

SCALES = (1, 1.5, 2)  # build.py --fast leaves only the first
LAYOUT_SCALES = (
    1,
    1.25,
    1.5,
    2,
)  # of pictures in layouts (theme/rtconfig/9-layouts.txt) and in toolbars
SS = 6  # so much larger is a picture while it is drawn

WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
CLEAR = (0, 0, 0, 0)
PINK = (255, 0, 255, 255)  # REAPER's colour for the marks in the border of a picture

# Which corners of a box are round, for Pen.rect(corners=...): top left, top right, bottom right, bottom left.
# The left button of a pair has round corners at the left, its neighbour at the right.
ROUND_LEFT = (True, False, False, True)
ROUND_RIGHT = (False, True, True, False)


# ---------------- Colours ----------------


def rgb(text):
    """ "#RRGGBB" -> (r, g, b), "#RRGGBBAA" -> (r, g, b, opacity)"""
    text = text.lstrip("#")
    return tuple(int(text[i : i + 2], 16) for i in range(0, len(text), 2))


def native(colour):
    """the colour as the number that is in a .ReaperTheme file"""
    red, green, blue = colour[:3]
    return red | green << 8 | blue << 16


def mix(a, b, amount):
    """a colour between a (amount 0) and b (amount 1)"""
    return tuple(round(x + (y - x) * amount) for x, y in zip(a, b))


def lighten(colour, amount):
    return mix(colour, WHITE, amount)


def darken(colour, amount):
    return mix(colour, BLACK, amount)


def hsv(hue, saturation, value):
    """a colour from its hue (0 to 360 degrees: red, yellow, green, blue), saturation and value (0 to 1)"""
    return tuple(round(x * 255) for x in colorsys.hsv_to_rgb(hue % 360 / 360, saturation, value))


def shade(colour, state, lighter=0.14, darker=0.18):
    """the colour of a button in its three states: as it is, lighter under the mouse, darker while pressed"""
    if state == 1:
        return lighten(colour, lighter)
    if state == 2:
        return darken(colour, darker)
    return colour


# How REAPER mixes a colour with what is below it, the last number of draw_mode()
ADD = 1
MULTIPLY = 3
OVERLAY = 4
HUE_SATURATION_VALUE = 5  # the "colour" changes these three, 128 = as it is


def draw_mode(opacity, blend=0):
    """for the keys of the .ReaperTheme file that end with "mode" or "dm". opacity: 0 to 1"""
    return 0x20000 | round(opacity * 256) << 8 | blend


# ---------------- Palettes ----------------

PALETTE_SECTIONS = ("colors", "track", "mixer")


def read_palette(variant, own_colours):
    """The colours of a look as {section: {name: (r, g, b)}}. own_colours has the same form, with texts such as "#FF8800",
    and needs only the colours that shall be different."""
    with open(f"{HERE}/palettes/{variant}.toml", "rb") as f:
        texts = tomllib.load(f)
    palette = {
        section: {name: rgb(text) for name, text in texts[section].items()}
        for section in PALETTE_SECTIONS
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


# ---------------- Sizes ----------------


def pixels(units, scale):
    """the size of a picture in whole pixels of the screen. At 125 % as REAPER rounds the place of an element, so that no picture is
    stretched by a pixel. round() goes to the even number at a half, and the pictures for 150 % have always been made with it"""
    if scale == 1.25:
        return Scale(scale)(units)
    return round(units * scale)


# ---------------- Pen ----------------


def font_file(weight=500):
    return f"{FONTS}/{FONT_FILES[weight]}"


class Pen:
    """Draws into an image that is `factor` times as large as the units. left and top move everything that is drawn."""

    def __init__(self, image, factor, left=0, top=0, scale=None):
        """scale: that of the screen, when boxes shall have sharp edges at 125 %"""
        self.image = image
        self.factor = factor
        self.left = left
        self.top = top
        self.scale = scale
        self.canvas = ImageDraw.Draw(image)

    def smaller(self, x, y, factor):
        """a pen for a drawing within this one: its corner is at x, y, and its units are `factor` as large"""
        return Pen(
            self.image,
            self.factor * factor,
            self.left / factor + x / factor,
            self.top / factor + y / factor,
        )

    # ---- from units to pixels of the image

    def _point(self, x, y):
        return (x + self.left) * self.factor, (y + self.top) * self.factor

    def _box(self, x0, y0, x1, y1):
        """Pillow counts the last pixel, too, and a box must not be inside out"""
        left, top = self._point(x0, y0)
        right, bottom = self._point(x1, y1)
        return [left, top, max(left, right - 1), max(top, bottom - 1)]

    def _sharp(self, start, end):
        """At 125 %: the two edges of a box on whole pixels, and a line of one unit is one pixel. Only for whole numbers. A fraction
        says that the edge shall be soft"""
        if self.scale != 1.25 or start != int(start) or end != int(end):
            return start, end
        last = pixels(end, self.scale)
        first = last - pixels(end - start, self.scale)
        return first / self.scale, last / self.scale

    def _width(self, lw):
        return max(1, round(lw * self.factor))

    @staticmethod
    def _colour(colour):
        if colour is None:
            return None
        return tuple(colour) if len(colour) == 4 else (*colour, 255)

    # ---- shapes. x0, y0 is the upper left corner and x1, y1 the lower right one, lw the width of a line

    def rect(self, x0, y0, x1, y1, fill=None, r=0, line=None, lw=1, corners=None):
        """a box. r: radius of its corners, corners: which ones are round, such as ROUND_LEFT. line: colour of the outline"""
        x0, x1 = self._sharp(x0, x1)
        y0, y1 = self._sharp(y0, y1)
        self.canvas.rounded_rectangle(
            self._box(x0, y0, x1, y1),
            r * self.factor,
            fill=self._colour(fill),
            outline=self._colour(line),
            width=self._width(lw) if line else 0,
            corners=corners,
        )

    def oval(self, x0, y0, x1, y1, fill=None, line=None, lw=1):
        self.canvas.ellipse(
            self._box(x0, y0, x1, y1),
            fill=self._colour(fill),
            outline=self._colour(line),
            width=self._width(lw) if line else 0,
        )

    def poly(self, points, fill):
        self.canvas.polygon([self._point(*point) for point in points], fill=self._colour(fill))

    def line(self, points, fill, lw=1):
        """a line through the points. icons.ln() draws one with round ends"""
        self.canvas.line(
            [self._point(*point) for point in points],
            fill=self._colour(fill),
            width=self._width(lw),
            joint="curve",
        )

    def arc(self, x0, y0, x1, y1, start, end, fill, lw=1):
        """a part of an oval, clockwise. Angles in degrees: 0 is at the right, 90 at the bottom, -90 at the top"""
        self.canvas.arc(
            self._box(x0, y0, x1, y1), start, end, fill=self._colour(fill), width=self._width(lw)
        )

    def vgrad(self, x0, y0, x1, y1, top, bottom, r=0):
        """a box whose colour goes from top to bottom"""
        left, upper = (int(v) for v in self._point(x0, y0))
        right, lower = (int(v) for v in self._point(x1, y1))
        width = right - left
        height = lower - upper
        column = Image.new("RGBA", (1, height))
        for y in range(height):
            colour = mix(self._colour(top), self._colour(bottom), y / max(1, height - 1))
            column.putpixel((0, y), colour)
        shape = Image.new("L", (width, height), 0)
        ImageDraw.Draw(shape).rounded_rectangle(
            (0, 0, width - 1, height - 1), r * self.factor, fill=255
        )
        self.image.paste(column.resize((width, height)), (left, upper), shape)

    def text(self, x, y, text, size, fill, weight=500, anchor="mm", font=None):
        """x, y is the middle of the text, or what else anchor says (as in Pillow). font: another font file"""
        self.canvas.text(
            self._point(x, y),
            text,
            font=ImageFont.truetype(font or font_file(weight), size * self.factor),
            fill=self._colour(fill),
            anchor=anchor,
        )


# ---------------- Pictures ----------------


class Scale:
    """turns units into whole pixels of a screen: Scale(1.5)(5) is 8"""

    def __init__(self, factor):
        self.factor = factor

    def __call__(self, units):
        pixels = int(abs(units) * self.factor + 0.5)
        return pixels if units >= 0 else -pixels

    def __str__(self):
        return f"{round(self.factor * 100)}"


def image_path(name, scale, folder=""):
    """where REAPER looks for a picture: "a.png", "150/a.png", and "wide/a.png", "wide150/a.png" for a layout with its own folder"""
    if scale != 1:
        folder += f"{round(scale * 100)}"
    return f"{folder}/{name}" if folder else name


def join(images, vertical=False):
    """one picture from several of the same size, side by side or one below the other"""
    width, height = images[0].size
    count = len(images)
    size = (width, height * count) if vertical else (width * count, height)
    joined = Image.new("RGBA", size)
    for i, image in enumerate(images):
        joined.paste(image, (0, height * i) if vertical else (width * i, 0))
    return joined


def border(image, nine, scale):
    """Adds the border of one pixel that tells REAPER what must not be stretched. The pink lines begin in two corners: at the top left
    for the parts at the left and at the top, at the bottom right for those at the right and at the bottom."""
    width, height = image.size
    left, top, right, bottom = (pixels(margin, scale) for margin in nine)
    if left + right > width or top + bottom > height:
        raise ValueError(f"9-slice margins {nine} do not fit {width}x{height}")
    framed = Image.new("RGBA", (width + 2, height + 2), CLEAR)
    framed.paste(image, (1, 1))
    for x in range(left + 1):
        framed.putpixel((x, 0), PINK)
    for y in range(top + 1):
        framed.putpixel((0, y), PINK)
    for x in range(width + 1 - right, width + 2):
        framed.putpixel((x, height + 1), PINK)
    for y in range(height + 1 - bottom, height + 2):
        framed.putpixel((width + 1, y), PINK)
    return framed


def png(image):
    data = io.BytesIO()
    image.save(data, "PNG", optimize=True)
    return data.getvalue()


# ---------------- Ctx: one look while it is built ----------------


class Ctx:
    """the colours of a look and everything that is made with them. The text at the top explains how it is used"""

    def __init__(self, variant, own_colours=None):
        self.variant = variant
        palette = read_palette(variant, own_colours or {})
        self.p, self.track, self.mixer = (palette[section] for section in PALETTE_SECTIONS)
        self.scales = SCALES  # of the pictures that are made now
        self.files = {}  # path in the theme -> picture. None: missing on purpose
        self.colors = {}
        self.fonts = {}
        # What differs in the theme for ReaPack. There install.py has not changed REAPER's settings
        self.alone_files = {}
        self.alone_colors = {}

    # ---- the .ReaperTheme file

    def color(self, key, colour):
        self.colors[key] = native(rgb(colour) if isinstance(colour, str) else colour)

    def raw(self, key, number):
        self.colors[key] = int(number)

    def font(self, key, px, face="Inter Medium", weight=500):
        """REAPER keeps a font as Windows does (LOGFONT): the height as a negative number, ..., the weight, eight bytes for style and
        quality, 32 for the name. The last byte is the sum of all."""
        data = (
            (-px).to_bytes(4, "little", signed=True)
            + bytes(12)
            + weight.to_bytes(4, "little")
            + bytes([0, 0, 0, 0, 3, 2, 1, 2])
            + face.encode().ljust(32, b"\0")[:32]
        )
        self.fonts[key] = (data + bytes([sum(data) & 255])).hex().upper()

    # ---- pictures

    def _put(self, name, scale, image, folder=""):
        self.files[image_path(name, scale, folder)] = image

    def _render(self, width, height, scale, paint):
        """one picture for one scale. paint(image, factor) draws into the large image"""
        size = pixels(width, scale), pixels(height, scale)
        large = Image.new("RGBA", (size[0] * SS, size[1] * SS), CLEAR)
        paint(large, scale * SS)
        return large.resize(size, Image.BOX)

    def img(self, name, width, height, draw, nine=None, folder=""):
        """one picture: draw(pen, scale)"""
        for scale in self.scales:
            image = self._render(
                width, height, scale, lambda im, f: draw(Pen(im, f, scale=scale), scale)
            )
            if nine:
                image = border(image, nine, scale)
            self._put(name, scale, image, folder)

    def states(self, name, width, height, draw, count=3, vertical=False, nine=None, folder=""):
        """several states in one file: draw(pen, scale, state). nine counts from the edges of the whole file"""
        for scale in self.scales:
            image = self._render_states(width, height, scale, draw, count, vertical)
            if nine:
                image = border(image, nine, scale)
            self._put(name, scale, image, folder)

    def toolbar_states(self, name, width, height, draw):
        """the three states of a button in a toolbar: draw(pen, state, width)

        REAPER takes the size of the picture, computes the one at 100 % from it and from that the one on the screen, and cuts off the
        fraction both times. At 125 % a button of 38 pixels becomes 37 and blurred. Only multiples of 5 pixels, or 4 units, stay."""
        for scale in self.scales:
            drawn = width // 4 * 4 if scale == 1.25 else width
            image = self._render_states(
                drawn, height, scale, lambda pen, scale, state: draw(pen, state, drawn), 3
            )
            if scale == 1.25:
                spare = image.height % 5
                top = spare // 2
                image = image.crop((0, top, image.width, top + image.height - spare))
            self._put(name, scale, image)

    def _render_states(self, width, height, scale, draw, count, vertical=False):
        images = [
            self._render(
                width, height, scale, lambda im, f: draw(Pen(im, f, scale=scale), scale, state)
            )
            for state in range(count)
        ]
        return join(images, vertical)

    def hidpi_states(self, name, width, height, draw, count=3):
        """For the pictures that REAPER shows on regions. It wants them in two sizes: item_lock_on.png and item_lock_on_hidpi.png"""
        stem = name.removesuffix(".png")
        self.files[name] = self._render_states(width, height, 1, draw, count)
        self.files[stem + "_hidpi.png"] = self._render_states(width, height, 2, draw, count)

    def vstack(self, name, width, height, draw, count=3):
        """the same, one below the other"""
        self.states(name, width, height, draw, count, vertical=True)

    def empty(self, name, width, height, count=1, nine=None, folder=""):
        """a transparent picture"""
        self.states(
            name, width, height, lambda pen, scale, state: None, count, nine=nine, folder=folder
        )
