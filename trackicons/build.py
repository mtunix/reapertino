#!/usr/bin/env python3
"""Track icons: one flat symbol for each instrument, dist/track_icons/ReaPertino/<key>.png
(transparent, only the symbol). The drawings are in drawings.py, the pen is in glyph.py.

  python3 -B trackicons/build.py                  write the icons
  python3 -B trackicons/build.py --sheet x.png    also draw a contact sheet on tiles in track
                                                  colours, at the real sizes, enlarged

theme/parts/symbols.py draws the same symbols into the pictures of the theme, with mask().
"""

import argparse
import math
import os
import sys

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from drawings import KEYS, MIXER, stack  # noqa: E402, F401  MIXER and stack are for the theme
from glyph import BOX, Glyph  # noqa: E402

OUT = os.path.join(os.path.dirname(HERE), "dist", "track_icons", "ReaPertino")

# The size of the PNG files. For another size or ratio only this has to change: every symbol is
# drawn in a square that is fitted into the canvas and centred
CANVAS = (128, 128)
# like the sound wave of the theme (reapertino_wave.png)
INK = (20, 20, 20)
ALPHA = 215

# Everything is drawn larger and made smaller, so that the edges are smooth
OVERSAMPLING = 8
LEAST_DRAWING_SIZE = 640  # of a PNG file, before it is made smaller

# ---------------- One symbol ----------------


def fit(draw, width=25, height=21.6):
    """(scale, x, y) that keep a symbol inside its square and centred; whole units if it is not
    scaled, so that crisp edges stay crisp"""
    if hasattr(draw, "fills_square"):
        return 1, 0, 0
    # a trial with room around the square
    unit, margin = 10, 50
    trial = Glyph(BOX * unit + 2 * margin, BOX * unit + 2 * margin, unit)
    draw(trial)
    left, top, right, bottom = ((edge - margin) / unit for edge in trial.image.getbbox())
    middle = BOX // 2
    scale = min(1, width / (right - left), height / (bottom - top))
    if scale < 0.98:
        x = middle - (left + right) / 2 * scale
        y = middle - (top + bottom) / 2 * scale
        return scale, x, y
    x = middle - (left + right) / 2
    y = middle - (top + bottom) / 2
    # three quarters of the way to the middle
    return 1, round(x * 0.75), round(y * 0.75)


def mask(draw, size, scale):
    """the drawing as it stands in track headers and mixer strips, at the scale: 255 where it has
    colour"""
    n = OVERSAMPLING
    glyph = Glyph(size[0] * n, size[1] * n, unit=scale * n, real_unit=scale)
    fitted, x, y = fit(draw)
    with glyph.at(x, y, 0, fitted):
        draw(glyph)
    return glyph.image.resize(size, Image.BOX)


def icon(draw, size=CANVAS):
    """a picture with a transparent ground"""
    n = max(1, math.ceil(LEAST_DRAWING_SIZE / min(size)))
    glyph = Glyph(size[0] * n, size[1] * n)
    fitted, x, y = fit(draw, 21.9, 21.9)
    with glyph.at(x, y, 0, fitted):
        draw(glyph)
    alpha = glyph.image.resize(size, Image.BOX).point(lambda v: round(v * ALPHA / 255))
    picture = Image.new("RGBA", size, INK + (0,))
    picture.putalpha(alpha)
    return picture


# ---------------- The contact sheet ----------------

TRACK_COLOURS = ("#F29A38", "#E8C93C", "#4FC25B", "#4A90E8", "#A878E6", "#8E2A24")
SHEET_GROUND = (40, 40, 40)
SHEET_COLUMNS = 4
CELL_WIDTH, CELL_HEIGHT = 510, 146

# width, height, radius of the tile, size of the symbol, which colour, how much enlarged
SAMPLES = [
    (32, 26, 5, 22, 0, 4),  # track header at 100 %
    (64, 52, 10, 44, 2, 2),  # track header at 200 %
    (31, 22, 5, 18, 4, 4),  # mixer
    (24, 16, 4, 14, 3, 4),  # low row
]


def sample(symbol, width, height, radius, symbol_size, colour):
    """the symbol on a tile in the colour of a track, at the real size"""
    n = 8
    shape = Image.new("L", (width * n, height * n), 0)
    ImageDraw.Draw(shape).rounded_rectangle(
        (0, 0, width * n - 1, height * n - 1), radius * n, fill=255
    )
    tile = Image.new("RGBA", (width, height), SHEET_GROUND + (255,))
    tile.paste(colour, mask=shape.resize((width, height), Image.BOX))
    symbol_width = round(symbol_size * symbol.width / symbol.height)
    small = symbol.resize((symbol_width, symbol_size), Image.LANCZOS)
    tile.alpha_composite(small, ((width - symbol_width) // 2, (height - symbol_size) // 2))
    return tile


def sheet(path):
    font = ImageFont.load_default(20)
    rows = math.ceil(len(KEYS) / SHEET_COLUMNS)
    picture = Image.new("RGB", (CELL_WIDTH * SHEET_COLUMNS, CELL_HEIGHT * rows), SHEET_GROUND)
    for i, draw in enumerate(KEYS):
        left = i % SHEET_COLUMNS * CELL_WIDTH + 10
        top = i // SHEET_COLUMNS * CELL_HEIGHT
        symbol = icon(draw)
        x = left
        for width, height, radius, symbol_size, colour_step, zoom in SAMPLES:
            colour = TRACK_COLOURS[(i + colour_step) % len(TRACK_COLOURS)]
            tile = sample(symbol, width, height, radius, symbol_size, colour)
            tile = tile.resize((width * zoom, height * zoom), Image.NEAREST)
            picture.paste(tile, (x, top + 8 + (104 - tile.height) // 2), tile)
            x += tile.width + 8
        text = ImageDraw.Draw(picture)
        text.text((left, top + 116), draw.__name__, font=font, fill=(200, 200, 200))
    picture.save(path)


# ---------------- Start ----------------


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default=OUT)
    parser.add_argument("--sheet")
    options = parser.parse_args()
    os.makedirs(options.out, exist_ok=True)
    for draw in KEYS:
        icon(draw).save(f"{options.out}/{draw.__name__}.png", optimize=True)
    if options.sheet:
        sheet(options.sheet)
    print(f"{len(KEYS)} icons {CANVAS[0]}x{CANVAS[1]} -> {options.out}")


if __name__ == "__main__":
    main()
