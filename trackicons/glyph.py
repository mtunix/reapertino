"""The pen for the track icons: curves, and the class Glyph that draws shapes into a mask."""

import math
from contextlib import contextmanager

from PIL import Image, ImageDraw, ImageFilter

BOX = 22  # units: the side of the square in which every symbol is drawn

INKED = 255
EMPTY = 0
PATH_NUMBERS = {"M": 2, "L": 2, "C": 6}  # letter -> how many numbers follow

# ---------------- Curves ----------------
# A point is (x, y). A point of a line may also carry the width of the line there: (x, y, width)


def bezier(start, control, control2, end, steps=18):
    """a cubic curve without its first point"""
    points = []
    for j in range(1, steps + 1):
        t = j / steps
        points.append(
            tuple(
                start[i] * (1 - t) ** 3
                + 3 * control[i] * t * (1 - t) ** 2
                + 3 * control2[i] * t * t * (1 - t)
                + end[i] * t**3
                for i in (0, 1)
            )
        )
    return points


def path(text):
    """points of 'M x y  L x y  C x y x y x y' as in SVG (absolute, only these letters)"""
    points = []
    words = text.replace(",", " ").split()
    letter = "L"
    i = 0
    while i < len(words):
        if words[i] in PATH_NUMBERS:
            letter = words[i]
            i += 1
        count = PATH_NUMBERS[letter]
        numbers = [float(word) for word in words[i : i + count]]
        i += count
        if letter == "C":
            points += bezier(points[-1], numbers[:2], numbers[2:4], numbers[4:])
        else:
            points.append(tuple(numbers))
    return points


def mirror(points, x=0):
    """the points and their mirror image at the vertical line x, as one outline"""
    return points + [(2 * x - left, *rest) for left, *rest in reversed(points)]


def smooth(points, closed=False, steps=10):
    """a curve through the points (Catmull-Rom); works for (x, y) and (x, y, width)"""
    count = len(points)

    def point(i):
        return points[i % count] if closed else points[min(max(i, 0), count - 1)]

    curve = []
    for i in range(count if closed else count - 1):
        neighbours = [point(i + step) for step in (-1, 0, 1, 2)]
        for j in range(steps):
            t = j / steps
            curve.append(
                tuple(
                    0.5
                    * (
                        2 * p1
                        + (p2 - p0) * t
                        + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                        + (3 * p1 - p0 - 3 * p2 + p3) * t**3
                    )
                    for p0, p1, p2, p3 in zip(*neighbours)
                )
            )
    return curve if closed else curve + [tuple(points[-1])]


def arc(x, y, radius_x, radius_y, start, end, steps=48):
    """part of an ellipse around (x, y). Degrees: 0 is at the right, 90 below"""
    points = []
    for i in range(steps + 1):
        angle = math.radians(start + (end - start) * i / steps)
        points.append((x + radius_x * math.cos(angle), y + radius_y * math.sin(angle)))
    return points


# ---------------- The pen ----------------


class Glyph:
    """A mask with one symbol. Shapes add ink, with cut=True they take it away"""

    def __init__(self, width, height, unit=None, real_unit=0):
        """unit: pixels of the mask for one unit, else the square fills the mask. real_unit: pixels
        of the finished picture for one unit, when it is known"""
        self.unit = unit or min(width, height) / BOX
        self.real_unit = real_unit
        self.image = Image.new("L", (width, height), EMPTY)
        left = (width - BOX * self.unit) / 2
        top = (height - BOX * self.unit) / 2
        # units -> pixels: x' = a * x + c * y + e, y' = b * x + d * y + f
        self.matrix = (self.unit, 0, 0, self.unit, left, top)

    def snap(self, value, across=False):
        """to whole pixels, when the size is known. across: value is an x"""
        real = self.real_unit
        if not real:
            return value
        offset = self.matrix[4] / self.unit * real if across else 0
        return (math.floor(value * real + offset + 0.5) - offset) / real

    def to_pixels(self, points):
        a, b, c, d, e, f = self.matrix
        return [(a * x + c * y + e, b * x + d * y + f) for x, y in points]

    @property
    def scale(self):
        """pixels of the mask for one unit, here"""
        return math.hypot(self.matrix[0], self.matrix[1])

    # ---------------- Where the next shapes stand ----------------

    @contextmanager
    def at(self, x, y, turn=0, scale=1, flip=1):
        """what is drawn inside has its origin at x, y, is turned by so many degrees (clockwise) and
        scaled. flip=-1: mirrored"""
        before = self.matrix
        a, b, c, d, e, f = before
        cos = math.cos(math.radians(turn)) * scale
        sin = math.sin(math.radians(turn)) * scale
        self.matrix = (
            (a * cos + c * sin) * flip,
            (b * cos + d * sin) * flip,
            c * cos - a * sin,
            d * cos - b * sin,
            a * x + c * y + e,
            b * x + d * y + f,
        )
        yield self
        self.matrix = before

    @contextmanager
    def over(self, gap=1.1):
        """what is drawn inside lies in front: the ink behind it gets a gap around it"""
        back = self.image
        self.image = Image.new("L", back.size, EMPTY)
        yield self
        # a blurred copy of the front reaches as far as the gap: there the ink goes away
        blurred = self.image.filter(ImageFilter.GaussianBlur(gap * self.unit / 1.5))
        back.paste(EMPTY, mask=blurred.point(lambda level: 255 if level >= 17 else 0))
        back.paste(INKED, mask=self.image)
        self.image = back

    # ---------------- Shapes ----------------

    def fill(self, points, cut=False):
        pixels = self.to_pixels(points)
        ImageDraw.Draw(self.image).polygon(pixels, fill=EMPTY if cut else INKED)

    def line(self, points, width=1.8, cut=False, close=False, flat=False):
        """a line with round ends; points may carry their own width: (x, y, width). flat: the ends
        are not round"""
        draw = ImageDraw.Draw(self.image)
        ink = EMPTY if cut else INKED
        if close:
            points = points + points[:1]
        pixels = self.to_pixels([point[:2] for point in points])
        radii = [(point[2] if len(point) > 2 else width) * self.scale / 2 for point in points]
        for i, ((x, y), r) in enumerate(zip(pixels, radii)):
            is_end = i in (0, len(pixels) - 1)
            if not (flat and is_end):
                draw.ellipse((x - r, y - r, x + r, y + r), fill=ink)
        for (x, y), (x2, y2), r, r2 in zip(pixels, pixels[1:], radii, radii[1:]):
            length = math.hypot(x2 - x, y2 - y)
            if length:
                # across the line
                dx, dy = (y - y2) / length, (x2 - x) / length
                draw.polygon(
                    [
                        (x + dx * r, y + dy * r),
                        (x2 + dx * r2, y2 + dy * r2),
                        (x2 - dx * r2, y2 - dy * r2),
                        (x - dx * r, y - dy * r),
                    ],
                    fill=ink,
                )

    def oval(self, x, y, radius_x, radius_y=None, cut=False, turn=0):
        with self.at(x, y, turn):
            self.fill(arc(0, 0, radius_x, radius_y or radius_x, 0, 360, 72), cut)

    def rect(self, x0, y0, x1, y1, radius=0.6, cut=False):
        """rounded box; radius: one or four (top left, top right, bottom right, bottom left)"""
        # polygons are filled up to and including the last point
        if self.real_unit:
            x1 -= 0.9 / self.scale
            y1 -= 0.9 / self.scale
        radii = radius if isinstance(radius, tuple) else (radius,) * 4
        corners = ((x0, y0, 180), (x1, y0, 270), (x1, y1, 0), (x0, y1, 90))
        points = []
        for (x, y, angle), r in zip(corners, radii):
            if r:
                middle_x = x + (r if x == x0 else -r)
                middle_y = y + (r if y == y0 else -r)
                points += arc(middle_x, middle_y, r, r, angle, angle + 90, 10)
            else:
                points.append((x, y))
        self.fill(points, cut)
