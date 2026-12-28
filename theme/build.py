#!/usr/bin/env python3
"""Builds the themes into dist/ColorThemes/*.ReaperThemeZip:

    python3 theme/build.py                  both looks
    python3 theme/build.py dark13           only one (classic or dark13)
    python3 theme/build.py my-theme.toml    your own theme, see theme/my-theme.example.toml
    python3 theme/build.py dark13 --fast    without the pictures for 150 % and 200 %, to try something out

A theme consists of three things:

    colours and fonts   parts/*.py write them into the .ReaperTheme file
    pictures            parts/*.py draw them. Nothing is taken from REAPER's own theme
    layout              rtconfig/*.txt, written by hand in WALTER, REAPER's language for layouts

The colours of both looks are in palettes/*.toml."""

import glob
import importlib
import os
import re
import sys
import tomllib
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import kit

NAMES = {"classic": "ReaPertinoClassic", "dark13": "ReaPertinoDark13"}
LOOKS = {"classic": "Classic", "dark13": "Dark 13"}
PARTS = ["arrange", "tcp", "envcp", "mcp", "transport", "toolbar", "rest"]


def layout_files(variant):
    """the files of theme/rtconfig in the order of their numbers, without those of the other look"""
    others = tuple(f"-{v}.txt" for v in NAMES if v != variant)
    return [f for f in sorted(glob.glob(f"{HERE}/rtconfig/*.txt")) if not f.endswith(others)]


def layout_values(c):
    """what stands for the @names in theme/rtconfig: @header is a colour of the section [colors] in the
    palette, @track.line one of [track], and @mixer.strip one of [mixer]"""
    colours = dict(c.p)
    colours.update({f"track.{name}": colour for name, colour in c.track.items()})
    colours.update({f"mixer.{name}": colour for name, colour in c.mixer.items()})
    values = {name: " ".join(map(str, colour)) for name, colour in colours.items()}
    values["look"] = LOOKS[c.variant]
    return values


def rtconfig(c):
    """the layout: joins the files and fills in the @names"""
    texts = []
    for path in layout_files(c.variant):
        with open(path, encoding="utf-8") as f:
            texts.append(f.read())
    values = layout_values(c)
    return re.sub(r"@([a-z][a-z0-9_.]*)", lambda m: values[m[1]], "\n".join(texts))


def reaper_theme(c, name):
    """the .ReaperTheme file: colours, draw modes and fonts"""
    lines = ["[color theme]"]
    lines += [f"{key}={value}" for key, value in c.colors.items()]
    lines += ["[REAPER]"]
    lines += [f"{key}={value}" for key, value in c.fonts.items()]
    lines += [f"ui_img={name}", ""]
    return "\n".join(lines)


def build(variant, out=None, name=None, own_colours=None):
    """builds one look and returns the path of its file. name and own_colours: for a theme of a user"""
    c = kit.Ctx(variant, own_colours)
    for part in PARTS:
        importlib.import_module("parts." + part).build(c)

    name = name or NAMES[variant]
    folder = out or f"{ROOT}/dist/ColorThemes"
    os.makedirs(folder, exist_ok=True)
    path = f"{folder}/{name}.ReaperThemeZip"
    pictures = {file: image for file, image in c.files.items() if image is not None}
    with zipfile.ZipFile(path + ".tmp", "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(f"{name}.ReaperTheme", reaper_theme(c, name))
        z.writestr(f"{name}/rtconfig.txt", rtconfig(c))
        for file in sorted(pictures):
            z.writestr(f"{name}/{file}", kit.png(pictures[file]))
    os.replace(path + ".tmp", path)
    print(f"{path}: {len(pictures)} images")
    return path


def build_own(path):
    """builds a theme from a file such as my-theme.example.toml"""
    with open(path, "rb") as f:
        own = tomllib.load(f)
    name = own.pop("name", "")
    look = own.pop("look", "")
    if not re.fullmatch(r"[\w .()+-]+", name) or name in NAMES.values():
        raise ValueError('name = "..." must be a name of its own, with letters, digits and blanks')
    if look not in NAMES:
        raise ValueError(f'look = "..." must be one of: {", ".join(NAMES)}')
    return build(look, name=name, own_colours=own)


def main():
    wanted = [a for a in sys.argv[1:] if not a.startswith("-")]
    if "--fast" in sys.argv:
        kit.SCALES = (1,)
    for look in wanted or NAMES:
        if look in NAMES:
            build(look)
            continue
        try:
            build_own(look)
        except (OSError, ValueError) as e:  # a mistake in TOML is a ValueError, too
            sys.exit(f"{look}: {e}")


if __name__ == "__main__":
    main()
