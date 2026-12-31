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


def both(first, second):
    """a shape: where these two lie on each other"""
    return lambda x, y: max(first(x, y), second(x, y))


def volume_slider(behind):
    """(layers, width, height) for drawing(): the volume slider of a track header in twice its size,
    with the level behind the thumb or across it"""
    WIDTH, HEIGHT, MIDDLE = 250, 58, 29
    THUMB_X = 150
    header = (box(0, 0, WIDTH, HEIGHT, 6), "#262626", 1)
    groove = (box(14, MIDDLE - 17, WIDTH - 14, MIDDLE + 17, 17), "#1a1a1a", 1)
    disc = lambda radius: box(
        THUMB_X - radius, MIDDLE - radius, THUMB_X + radius, MIDDLE + radius, radius
    )
    if behind:
        height, start = 5, both(box(28, MIDDLE - 5, 400, MIDDLE + 5, 5), box(0, 0, 100, HEIGHT, 0))
        thumb = [
            (disc(15), "#000000", 0.35),
            (disc(14), "#a0a0a0", 0.4),
            (disc(13), "#ffffff", 0.3),
        ]
    else:
        height, start = 7, box(28, MIDDLE - 7, 100, MIDDLE + 7, 0)
        # darker towards the middle
        thumb = [(disc(15), "#8c8c8d", 1)]
        for half, colour in ((11, "#7a7a7b"), (9, "#676768"), (7, "#545455")):
            band = box(0, MIDDLE - half, WIDTH, MIDDLE + half, 0)
            thumb.append((both(disc(15), band), colour, 1))
    line = lambda left, right, colour: (
        box(left, MIDDLE - height, right, MIDDLE + height, 0),
        colour,
        1,
    )
    level = [
        (start, "#4bd964", 1),
        line(98, 172, "#4bd964"),
        line(172, 180, "#9ed74a"),
        line(180, 188, "#f0d430"),
    ]
    if behind:
        layers = [header, groove, *level, *thumb]
    else:
        layers = [header, groove, line(28, WIDTH - 28, "#545455"), *thumb, *level]
    return layers, WIDTH, HEIGHT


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
