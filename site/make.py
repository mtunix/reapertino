#!/usr/bin/env python3
"""Makes the pictures and the data of the website:

  python3 site/make.py                                       the data and the track icons
  python3 lab/pictures.py RAW && python3 site/make.py RAW    also pictures and films

Needs magick and ffmpeg. site/data.js comes from KEYS.md and from the real table of track names, so
the page cannot promise a key that does not exist.
"""

import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
IMAGES = HERE + "/img/"

# ---------------- Pictures and films ----------------

# parts of the raw pictures: width x height + left + top
LOW_PANEL = "3369x745+471+1344"
RIGHT_PANEL = "599x1950+3241+170"

# name: raw picture, part of it, widths. index.html names width and height of each
PICTURES = {
    "hero": ("hero", None, (2560, 1280)),
    "stock": ("stock", None, (2560, 1280)),
    "dark": ("hero", None, (2560, 1280)),
    "classic": ("classic", None, (2560, 1280)),
    "steps": ("steps", LOW_PANEL, (2400, 1200)),
    "flex": ("flex", LOW_PANEL, (2400, 1200)),
    "live": ("live-loops", "3369x567+471+1524", (2400, 1200)),
    "smart": ("smart", LOW_PANEL, (2400, 1200)),
    "piano": ("piano", LOW_PANEL, (2400, 1200)),
    "mixer": ("mixer", "2330x792+471+1330", (2330, 1165)),
    "library": ("library", RIGHT_PANEL, (599,)),
    "loops": ("loops", RIGHT_PANEL, (599,)),
    "lists": ("lists", RIGHT_PANEL, (599,)),
    "inspector": ("smart", "466x1950+0+170", (466,)),
    "newtracks": ("newtracks", "1276x746+1282+673", (1284,)),
    "transform": ("transform", "1276x804+1602+845", (1276,)),
}

# name: filter of ffmpeg
FILMS = {
    "hero": "scale=1920:-2",
    "steps": "crop=3368:744:471:1344,scale=1680:-2",
}


def run(*command):
    subprocess.run(command, check=True)


def pictures(raw):
    """the second width is the small picture, its name ends with -s"""
    for name, (source, crop, widths) in PICTURES.items():
        # the same file as hero
        if name == "dark":
            continue
        for width in widths:
            ending = "" if width == widths[0] else "-s"
            command = ["magick", f"{raw}/{source}.png"]
            if crop:
                command += ["-crop", crop, "+repage"]
            command += ["-resize", f"{width}x", "-quality", "84"]
            command += ["-define", "webp:method=6", "-define", "webp:use-sharp-yuv=1"]
            run(*command, f"{IMAGES}{name}{ending}.webp")


def films(raw):
    """each film as AV1 and, for older browsers, as H.264"""
    for name, picture in FILMS.items():
        source = ["ffmpeg", "-y", "-loglevel", "error", "-i", f"{raw}/{name}.mkv", "-an"]
        source += ["-vf", picture + ":flags=lanczos,fps=30"]
        av1 = ["-c:v", "libsvtav1", "-crf", "34", "-preset", "4"]
        av1 += ["-pix_fmt", "yuv420p10le", "-g", "300"]
        h264 = ["-c:v", "libx264", "-crf", "24", "-preset", "veryslow"]
        h264 += ["-pix_fmt", "yuv420p", "-movflags", "+faststart"]
        run(*source, *av1, f"{IMAGES}{name}.webm")
        run(*source, *h264, f"{IMAGES}{name}.mp4")


def icons(names):
    """all track icons in one picture, eight in a row"""
    folder = ROOT + "/dist/track_icons/ReaPertino/"
    command = ["magick", "montage", *[f"{folder}{name}.png" for name in names]]
    command += ["-background", "none", "-tile", "8x", "-geometry", "96x96+0+0"]
    run(*command, "-quality", "90", IMAGES + "icons.webp")


# ---------------- Data ----------------


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def track_names():
    """what reapertino_track_names.lua knows, for the field where one can type a name:
    symbols [(icon, title)], rules [[(icon, words)], ...] with the strongest first, glue and endings
    [word]"""
    lua = read(ROOT + "/scripts/reapertino_track_names.lua")

    def pairs(table):
        """the rows { "a", "b" } of a table"""
        text = lua.split(table + " = {")[1].split("\n}")[0]
        return re.findall(r'\{\s*"(\w+)",\s*"([^"]*)",?\s*\}', text)

    def words(name):
        text = re.search(rf'local {name} =\s*"([^"]*)"', lua)[1]
        return [word.strip() for word in text.split(",")]

    rules = [pairs("local " + table) for table in ("EFFECTS", "WORDS", "WEAK")]
    return pairs("M.SYMBOLS"), rules, words("GLUE"), words("ENDINGS")


def keys():
    """{modifier: {key: what it does in the main window}} for one key of Dark 13 each: plain, with
    Command, with Shift"""
    text = read(ROOT + "/KEYS.md").split("## Play and record")[1].split("## Piano roll")[0]
    found = {"": {}, "Ctrl": {}, "Shift": {}}
    for chord, action in re.findall(r"^\| (.+?) \| (.+?) \|", text, re.M):
        parts = re.fullmatch(r"(?:(Ctrl|Shift)\+)?([A-Z,.;/\'0-9]|Space|Enter)", chord)
        if not parts or "*(Classic)*" in action:
            continue
        action = re.sub(r"\s*\*\(.*?\)\*", "", action)
        found[parts[1] or ""].setdefault(parts[2], action)
    return found


def data():
    symbols, rules, glue, endings = track_names()
    icons([icon for icon, _ in symbols])
    constants = [
        f"{name}=" + json.dumps(value, ensure_ascii=False)
        for name, value in (
            ("SYMBOLS", symbols),
            ("RULES", rules),
            ("GLUE", glue),
            ("ENDINGS", endings),
        )
    ]
    key_text = json.dumps(keys(), ensure_ascii=False, separators=(",", ":"))
    constants.append("KEYS=" + key_text.replace("},", "},\n"))
    with open(HERE + "/data.js", "w", encoding="utf-8") as f:
        f.write("// Written by site/make.py, do not edit.\nconst " + ",\n".join(constants) + "\n")


def main():
    os.makedirs(IMAGES, exist_ok=True)
    data()
    if len(sys.argv) > 1:
        pictures(sys.argv[1])
        films(sys.argv[1])


if __name__ == "__main__":
    main()
