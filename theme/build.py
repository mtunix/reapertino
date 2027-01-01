#!/usr/bin/env python3
"""Builds the themes into dist/ColorThemes/*.ReaperThemeZip:

    python3 theme/build.py                  both looks
    python3 theme/build.py dark13           only one (classic or dark13)
    python3 theme/build.py my-theme.toml    your own theme, see theme/my-theme.example.toml
    python3 theme/build.py dark13 --fast    only the pictures for 100 %, to try something out

A theme consists of three things:

    colours and fonts   parts/*.py write them into the .ReaperTheme file
    pictures            parts/*.py draw them. Nothing is taken from REAPER's own theme
    layout              rtconfig/*.txt in WALTER, REAPER's language for layouts

The colours of both looks are in palettes/*.toml.

Beside each theme stand two more files, for people who do not install everything: NAME.look.txt is the layout without the buttons that need
our scripts, NAME.alone.zip has what differs when somebody gets only the theme from ReaPack."""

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
sys.path.insert(1, ROOT)
import kit

from installer.names import LIBRARY  # noqa: E402

NAMES = {"classic": "ReaPertinoClassic", "dark13": "ReaPertinoDark13"}
LOOKS = {"classic": "Classic", "dark13": "Dark 13"}
PARTS = ["arrange", "tcp", "envcp", "mcp", "transport", "toolbar", "rest"]
# REAPER shows the pictures of these also at 125 %: layouts and toolbars. The others grow at 150 % only
LAYOUT_PARTS = ("tcp", "envcp", "mcp", "transport", "toolbar")


def layout_files(variant, scripts=True, alone=False):
    """the files of theme/rtconfig in the order of their numbers, without those of the other look. scripts: whether our scripts are
    installed, or only the theme. alone: see Ctx.alone_files"""
    others = [f"-{v}.txt" for v in NAMES if v != variant]
    others.append(f"-meter-{variant}.txt" if alone else "-alone.txt")
    others.append("-without-scripts.txt" if scripts else "-with-scripts.txt")
    files = sorted(glob.glob(f"{HERE}/rtconfig/*.txt"))
    return [f for f in files if not f.endswith(tuple(others))]


def layout_values(c):
    """what stands for the @names in theme/rtconfig: @header is a colour of the section [colors] in the
    palette, @track.line one of [track], and @mixer.strip one of [mixer]. @look and @library are
    names"""
    colours = dict(c.p)
    colours.update({f"track.{name}": colour for name, colour in c.track.items()})
    colours.update({f"mixer.{name}": colour for name, colour in c.mixer.items()})
    values = {name: " ".join(map(str, colour)) for name, colour in colours.items()}
    values["look"] = LOOKS[c.variant]
    values["library"] = LIBRARY[c.variant]
    return values


def rtconfig(c, scripts=True, alone=False):
    """the layout: joins the files and fills in the @names"""
    texts = []
    for path in layout_files(c.variant, scripts, alone):
        with open(path, encoding="utf-8") as f:
            texts.append(f.read())
    values = layout_values(c)
    return re.sub(r"@([a-z][a-z0-9_.]*)", lambda m: values[m[1]], "\n".join(texts))


def reaper_theme(c, name, alone=False):
    """the .ReaperTheme file: colours, draw modes and fonts. alone: see Ctx.alone_files"""
    colours = {**c.colors, **c.alone_colors} if alone else c.colors
    lines = ["[color theme]"]
    lines += [f"{key}={value}" for key, value in colours.items()]
    lines += ["[REAPER]"]
    lines += [f"{key}={value}" for key, value in c.fonts.items()]
    lines += [f"ui_img={name}", ""]
    return "\n".join(lines)


def write_zip(path, files):
    """files: {path in it: content}"""
    with zipfile.ZipFile(path + ".tmp", "w", zipfile.ZIP_DEFLATED) as z:
        for file, content in files.items():
            z.writestr(file, content)
    os.replace(path + ".tmp", path)


def in_folder(name, pictures):
    return {f"{name}/{file}": kit.png(pictures[file]) for file in sorted(pictures)}


def build(variant, out=None, name=None, own_colours=None):
    """builds one look and returns the path of its file. name and own_colours: for a theme of a user"""
    c = kit.Ctx(variant, own_colours)
    for part in PARTS:
        c.scales = kit.LAYOUT_SCALES if part in LAYOUT_PARTS else kit.SCALES
        importlib.import_module("parts." + part).build(c)

    name = name or NAMES[variant]
    folder = out or f"{ROOT}/dist/ColorThemes"
    os.makedirs(folder, exist_ok=True)
    path = f"{folder}/{name}.ReaperThemeZip"
    pictures = {file: image for file, image in c.files.items() if image is not None}
    theme = {f"{name}.ReaperTheme": reaper_theme(c, name), f"{name}/rtconfig.txt": rtconfig(c)}
    write_zip(path, theme | in_folder(name, pictures))
    # install.py puts this layout into the theme for people who want no scripts
    with open(f"{folder}/{name}.look.txt", "w", encoding="utf-8", newline="\n") as f:
        f.write(rtconfig(c, scripts=False))
    # what differs in the theme for ReaPack, whose people keep REAPER's own settings
    alone = {
        f"{name}.ReaperTheme": reaper_theme(c, name, alone=True),
        f"{name}/rtconfig.txt": rtconfig(c, scripts=False, alone=True),
    }
    write_zip(f"{folder}/{name}.alone.zip", alone | in_folder(name, c.alone_files))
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
        kit.SCALES = kit.LAYOUT_SCALES = (1,)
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
