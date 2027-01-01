#!/usr/bin/env python3
"""Pictures and colours of the panels:  python3 panels/build.py [folder [classic|dark13]]

  -> dist/panels/ (Classic), dist/panels-dark13/

  look.lua       the colours of this look, where each picture stands in the sheets, and what the
                 library is called
  sheet-100.png  all pictures for 100 % (sheet-150.png, sheet-200.png). A panel loads only the sheet
                 of its scale
  reapertino_midi_colours.jsfx-inc
                 the colours of the MIDI effects (effects/reapertino_midi_drawing.jsfx-inc). An
                 effect cannot ask REAPER for its look, so the installer puts this beside them

To change a colour, edit colours.py (all panels) or parts/<panel>.py (one panel). The pictures are
drawn in parts/<panel>.py.

Fader cap and knobs are the pictures of the mixer (theme/parts/mcp.py), and colours come from the
same place, so a strip in the inspector looks like a strip in the mixer. The instruments are those
of the track list (theme/parts/symbols.py).
"""

import importlib.util
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, ROOT + "/theme")
sys.path.append(HERE)
sys.dont_write_bytecode = True

import colours as shared  # noqa: E402
import kit  # noqa: E402
from kit import SCALES, Ctx  # noqa: E402
from parts import mcp, symbols  # noqa: E402
from PIL import Image  # noqa: E402

from installer.names import LIBRARY  # noqa: E402

SHEET_WIDTH = 1024  # at 100 %
VARIANTS = {"classic": "panels", "dark13": "panels-dark13"}  # look: folder
EFFECT_COLOURS_FILE = "reapertino_midi_colours.jsfx-inc"
# the colours of all panels that the windows of the MIDI effects use
EFFECT_COLOURS = (
    "panel card line field grid text dim faint groove knob button button_text on on_text accent"
).split()


def features():
    """the modules parts/<panel>.py. Each may have

    PRE       stands in front of its names, such as "sc_" PICTURES  {name: (width, height, function
    that draws it with a kit.Pen)}, mostly white: the panel
              gives them their colour
    COLOURS   as in colours.py more      a function (context, scale) -> {name: [frames]}, for
    pictures of another kind
    """
    modules = []
    for file in sorted(os.listdir(HERE + "/parts")):
        if file.endswith(".py"):
            name = file.removesuffix(".py")
            spec = importlib.util.spec_from_file_location("panel_" + name, f"{HERE}/parts/{file}")
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            modules.append(module)
    return modules


FEATURES = features()


# ---------------- Colours ----------------


def resolved(table, context):
    """{name: (r, g, b)} for this look. table: see colours.py"""
    theme, mixer = context.p, mcp.look(context)
    result = {}
    for name, colour in table.items():
        if isinstance(colour, tuple):
            in_dark13, in_classic = colour
            colour = in_dark13 if context.variant == "dark13" else in_classic
        if callable(colour):
            result[name] = colour(theme, mixer)
        elif colour.startswith("#"):
            result[name] = kit.rgb(colour)
        else:
            source, key = colour.split(".")
            result[name] = {"theme": theme, "mixer": mixer}[source][key]
    return result


def colours(context):
    """{name: (r, g, b)} of all panels"""
    result = {}
    for module in FEATURES:
        for name, colour in resolved(getattr(module, "COLOURS", {}), context).items():
            result[module.PRE + name] = colour
    return result | resolved(shared.COLOURS, context)


# ---------------- Pictures ----------------


def frames(picture, count):
    """a picture of stacked frames -> the frames"""
    width = picture.width
    height = picture.height // count
    return [picture.crop((0, i * height, width, (i + 1) * height)) for i in range(count)]


def longer(cap, k):
    """the fader cap of the inspector is 6 pixels longer than the one of the mixer, in Logic too:
    repeats rows above and below its line"""
    more = int(3 * k + 0.5)
    upper, lower = int(6 * k), int(22 * k)
    width, height = cap.size
    result = Image.new("RGBA", (width, height + 2 * more))
    y = 0
    for top, bottom in (
        (0, upper),
        (upper, upper + more),
        (upper, lower),
        (lower, lower + more),
        (lower, height),
    ):
        result.paste(cap.crop((0, top, width, bottom)), (0, y))
        y += bottom - top
    return result


def mixer_pictures(context, k):
    """the fader cap and the knobs"""
    folder = "" if k == 1 else f"{round(k * 100)}/"
    # its last column is empty, for the mixer only
    cap = context.files[folder + "mcp_volthumb.png"]
    cap = cap.crop((0, 0, cap.width - 1, cap.height))
    if context.variant == "dark13":
        cap = longer(cap, k)
    result = {"cap": [cap]}
    for name, file in (("knob", "mcp_pan_knob_stack.png"), ("sendknob", "mcp_send_knob_stack.png")):
        stack = context.files[folder + file]
        result[name] = frames(stack, stack.height // stack.width)
    return result


def whitened(picture):
    result = Image.new("RGBA", picture.size, (255, 255, 255, 0))
    result.putalpha(picture.getchannel("A"))
    return result


def instrument_pictures(context, k):
    """the symbols of the track headers in several forms. "wave" is a second name of "audio" """
    result = {}
    for key in symbols.KEYS:
        dark = symbols.flat(key, k)
        result["s_" + key] = [dark]  # for a tile in the colour of the track
        result["l_" + key] = [whitened(dark)]  # for lists
    # exactly the drawing of the track headers: the panel gives it the colour of the track
    for key in symbols.ART:
        result["g_" + key] = [symbols.white(key, k)]
    kinds = ["s_", "l_", "g_"]
    if context.variant == "classic":  # the large picture above the list
        for key in symbols.ART:
            result["h_" + key] = [symbols.white(key, 3 * k)]
        kinds.append("h_")
    for kind in kinds:
        result[kind + "wave"] = result[kind + "audio"]
    return result


def draw(context, k, width, height, drawing):
    return context._render(width, height, k, lambda image, scale: drawing(kit.Pen(image, scale)))


def pictures(context, k):
    """{name: [frames]} for one scale"""
    result = mixer_pictures(context, k) | instrument_pictures(context, k)
    for module in FEATURES:
        own = {
            name: [draw(context, k, width, height, drawing)]
            for name, (width, height, drawing) in getattr(module, "PICTURES", {}).items()
        }
        if hasattr(module, "other_pictures"):
            own |= module.other_pictures(context, k)
        for name, its_frames in own.items():
            if module.PRE + name in result:
                raise ValueError(f"two pictures have the name {module.PRE + name}")
            result[module.PRE + name] = its_frames
    return result


# ---------------- The sheet ----------------


def sheet(context, k):
    """packs the pictures in rows, highest first. Returns the sheet and
    {name: (x, y, width, height, number of frames, frames in one row)}"""
    sheet_width = round(SHEET_WIDTH * k)
    x = y = row_height = 0
    places = {}
    to_paste = []
    in_order = sorted(pictures(context, k).items(), key=lambda item: (-item[1][0].height, item[0]))
    for name, its_frames in in_order:
        width, height = its_frames[0].size
        count = len(its_frames)
        if count > 1:  # a knob starts on its own row, and may need several
            if x:
                y += row_height
                x = row_height = 0
            in_row = sheet_width // width
            places[name] = (0, y, width, height, count, in_row)
            for i, frame in enumerate(its_frames):
                to_paste.append((frame, i % in_row * width, y + i // in_row * height))
            rows = (count + in_row - 1) // in_row
            y += rows * height
            continue
        if x + width > sheet_width:
            y += row_height
            x = row_height = 0
        places[name] = (x, y, width, height, 1, 1)
        to_paste.append((its_frames[0], x, y))
        x += width + 1
        row_height = max(row_height, height + 1)
    result = Image.new("RGBA", (sheet_width, y + row_height), (255, 255, 255, 0))
    for picture, left, top in to_paste:
        result.paste(picture, (left, top))
    return result, places


# ---------------- Writing the files ----------------


def lua_table(rows):
    """{name: numbers} -> name={1,2,3},..."""
    return ",".join(f"{name}={{{','.join(map(str, numbers))}}}" for name, numbers in rows.items())


def effect_colours(rgb):
    """the text of the file with the colours of the MIDI effects"""
    lines = [
        "// Colours of the MIDI effects. Written by panels/build.py, do not edit.",
        "@init",
        *("look_%s = 0x%02X%02X%02X;" % (name, *rgb[name]) for name in EFFECT_COLOURS),
    ]
    return "\n".join(lines) + "\n"


def build(variant, folder):
    context = Ctx(variant)
    mcp.build(context)
    os.makedirs(folder, exist_ok=True)
    rgb = {name: colour[:3] for name, colour in colours(context).items()}
    look = [
        "-- Colours and pictures of the panels. Written by panels/build.py, do not edit.",
        f'return {{variant="{variant}",library="{LIBRARY[variant]}",',
        f"colour={{{lua_table(rgb)}}},",
        "art={",
    ]
    for k in SCALES:
        percent = round(k * 100)
        picture, places = sheet(context, k)
        with open(f"{folder}/sheet-{percent}.png", "wb") as f:
            f.write(kit.png(picture))
        look.append(f"[{percent}]={{{lua_table(dict(sorted(places.items())))}}},")
    look.append("}}")
    with open(folder + "/look.lua", "w") as f:
        f.write("\n".join(look) + "\n")
    with open(f"{folder}/{EFFECT_COLOURS_FILE}", "w") as f:
        f.write(effect_colours(rgb))
    print(f"{folder}: sheets of {picture.width}x{picture.height} at 200%, {len(places)} pictures")


def main(out=ROOT + "/dist", only=None):
    for variant, folder in VARIANTS.items():
        if only in (None, variant):
            build(variant, f"{out}/{folder}")


if __name__ == "__main__":
    main(*sys.argv[1:3])
