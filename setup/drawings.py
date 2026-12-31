"""Smooth little drawings for the setup window, as PNG files in memory.

Tk cannot draw round corners, and pictures that are made larger get blurred. So the controls are
drawn here, for the scale of the screen, on a transparent ground.

A shape is a function of x and y: how far this point is outside of it. Inside it is negative.
"""

import math
import struct
import zlib


def box(left, top, right, bottom, radius):
    """a shape: a box with round corners"""

    def distance(x, y):
        beside = abs(x - (left + right) / 2) - (right - left) / 2 + radius
        above = abs(y - (top + bottom) / 2) - (bottom - top) / 2 + radius
        outside = math.hypot(max(beside, 0), max(above, 0))
        return outside + min(max(beside, above), 0) - radius

    return distance


def stroke(points, width):
    """a shape: a line through these points, with round ends"""

    def distance(x, y):
        nearest = 1e9
        for (x1, y1), (x2, y2) in zip(points, points[1:]):
            length = (x2 - x1) ** 2 + (y2 - y1) ** 2
            # where on this piece the nearest point is, 0 at its start, 1 at its end
            along = ((x - x1) * (x2 - x1) + (y - y1) * (y2 - y1)) / length
            along = max(0, min(1, along))
            here = math.hypot(x - x1 - along * (x2 - x1), y - y1 - along * (y2 - y1))
            nearest = min(nearest, here)
        return nearest - width / 2

    return distance


def overlap(first, second):
    """a shape: where these two lie on each other"""
    return lambda x, y: max(first(x, y), second(x, y))


# ---------------- The volume slider on the second page ----------------

# A slider of a track header in Dark 13, twice as large as in REAPER, and simplified. The colours are
# those of theme/palettes/dark13.toml, the shades between them are mixed by eye
SLIDER_WIDTH, SLIDER_HEIGHT = 250, 58
SLIDER_MIDDLE = SLIDER_HEIGHT / 2
THUMB_X = 150
# the level starts here, gets lighter in two steps and ends to the right of the thumb
GREEN_FROM, LIGHT_GREEN_FROM, YELLOW_FROM, LEVEL_END = 28, 172, 180, 188
GREEN, LIGHT_GREEN, YELLOW = "#4bd964", "#9ed74a", "#f0d430"
RAIL = "#545455"  # where REAPER's meter has no level


def volume_slider(behind):
    """(layers, width, height) for drawing(): with the level behind the thumb, or with REAPER's
    meter across it"""
    header = (box(0, 0, SLIDER_WIDTH, SLIDER_HEIGHT, 6), "#262626", 1)
    groove = (slider_bar(14, SLIDER_WIDTH - 14, 17, radius=17), "#1a1a1a", 1)
    if behind:
        layers = [header, groove, *level(5, radius=5), *glass_thumb()]
    else:
        rail = (slider_bar(GREEN_FROM, SLIDER_WIDTH - GREEN_FROM, 7), RAIL, 1)
        layers = [header, groove, rail, *thumb_with_rail(), *level(7)]
    return layers, SLIDER_WIDTH, SLIDER_HEIGHT


def slider_bar(left, right, half_height, radius=0):
    """a shape: a bar in the middle of the slider"""
    return box(left, SLIDER_MIDDLE - half_height, right, SLIDER_MIDDLE + half_height, radius)


def disc(radius):
    """a shape: a disc where the thumb is"""
    return slider_bar(THUMB_X - radius, THUMB_X + radius, radius, radius)


def level(half_height, radius=0):
    """radius: of the corners at its start"""
    longer = slider_bar(GREEN_FROM, LIGHT_GREEN_FROM + 20, half_height, radius)
    green = overlap(longer, slider_bar(0, LIGHT_GREEN_FROM, half_height))
    return [
        (green, GREEN, 1),
        (slider_bar(LIGHT_GREEN_FROM, YELLOW_FROM, half_height), LIGHT_GREEN, 1),
        (slider_bar(YELLOW_FROM, LEVEL_END, half_height), YELLOW, 1),
    ]


def glass_thumb():
    """see volume_thumb in theme/parts/tcp.py"""
    return [(disc(15), "#000000", 0.35), (disc(14), "#a0a0a0", 0.4), (disc(13), "#ffffff", 0.3)]


def thumb_with_rail():
    """darker towards the middle, see volume_thumb_across in theme/parts/tcp.py"""
    layers = [(disc(15), "#8c8c8d", 1)]
    for half_height, colour in ((11, "#7a7a7b"), (9, "#676768"), (7, RAIL)):
        band = slider_bar(0, SLIDER_WIDTH, half_height)
        layers.append((overlap(disc(15), band), colour, 1))
    return layers


# ---------------- Pictures ----------------


def rgb(colour):
    """[red, green, blue] of "#rrggbb" """
    return [int(colour[i : i + 2], 16) for i in (1, 3, 5)]


def drawing(width, height, zoom, layers):
    """a PNG file. layers: [(shape, colour, opacity)], the last one is on top.
    width and height are in points, zoom is how many pixels a point has"""
    layers = [(shape, rgb(colour), opacity) for shape, colour, opacity in layers]
    columns, rows = round(width * zoom), round(height * zoom)
    pixels = bytearray()
    for row in range(rows):
        pixels.append(0)  # each row of a PNG begins with its filter, 0 is none
        for column in range(columns):
            pixels += pixel((column + 0.5) / zoom, (row + 0.5) / zoom, zoom, layers)
    return png(columns, rows, bytes(pixels))


def pixel(x, y, zoom, layers):
    """red, green, blue and opacity at this point"""
    colour, opacity = [0, 0, 0], 0
    for shape, own_colour, own_opacity in layers:
        # a pixel on the edge is covered in part, that makes the edge smooth
        cover = max(0, min(1, 0.5 - shape(x, y) * zoom)) * own_opacity
        if cover:
            both = cover + opacity * (1 - cover)
            colour = [
                (new * cover + old * opacity * (1 - cover)) / both
                for new, old in zip(own_colour, colour)
            ]
            opacity = both
    return bytes([*(round(value) for value in colour), round(opacity * 255)])


def png(columns, rows, pixels):
    def chunk(name, content):
        checksum = zlib.crc32(name + content)
        return struct.pack(">I", len(content)) + name + content + struct.pack(">I", checksum)

    # 8 bits for each of red, green, blue and opacity
    header = struct.pack(">IIBBBBB", columns, rows, 8, 6, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(pixels))
        + chunk(b"IEND", b"")
    )


def round_corners(image, radius, ground):
    """for a picture of Tk that lies on a ground of this colour"""
    width, height = image.width(), image.height()
    shape = box(0, 0, width, height, radius)
    for i in range(radius):
        for j in range(radius):
            for x in (i, width - 1 - i):
                for y in (j, height - 1 - j):
                    cover = max(0, min(1, 0.5 - shape(x + 0.5, y + 0.5)))
                    if cover < 1:
                        mixed = [
                            round(own * cover + under * (1 - cover))
                            for own, under in zip(image.get(x, y), rgb(ground))
                        ]
                        image.put("#%02x%02x%02x" % tuple(mixed), (x, y))
