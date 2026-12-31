#!/usr/bin/env python3
"""Makes the toolbars and menus:  python3 menus/build.py

  toolbars.py, context_menus.py -> dist/reaper-menu.ini, dist/reaper-menu-nokeys.ini
                                   dist/toolbar_icons{,-dark13}/{,125/,150/,200/}*.png
                                   scripts/reapertino_menus.lua

To change a button or an entry, edit toolbars.py or context_menus.py and run this file.

The toolbars
  Main toolbar          above the track headers: add, duplicate, solo ...
  Floating toolbar 1    Logic's toolbar under the control bar ("Position toolbar > At top of main
                        window")
  Floating toolbar 2-6  the menus of the row above the tracks (Edit, Functions, View, Snap, Drag),
                        for "Toolbars: Show toolbar N as menu". The row itself is a part of the
                        control bar (theme/parts/transport.py)
  MIDI piano roll toolbar (the drum and score views show it too), MIDI event list toolbar, Floating
  MIDI toolbar 1-5: the same for the MIDI editor

Two menu files: REAPER shows the shortcut of an entry only when the entry runs the same command as
the key. Where the key runs a script of this project the entry does too. An installation without our
keys does not know the scripts, so it gets reaper-menu-nokeys.ini with REAPER's own actions.

The menus of the buttons: with our keys a button runs a script (L.toolbar_menu, entries in
scripts/reapertino_menus.lua), because REAPER's own menu would number the first ten entries. Without
our keys the buttons open REAPER's menu.

The menu bar: "Edit" and "Item" are REAPER's own, entry by entry, only the entries in KEYED run the
script of their key. reaper-7.86-menus.ini is what "Customize menus/toolbars > Export current menu"
writes; tests/check_menus.py compares it with the running REAPER. All other menus of the menu bar
are not touched.
"""

import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT + "/theme")
sys.path.append(HERE)

import context_menus  # noqa: E402
import toolbars  # noqa: E402
from kit import LAYOUT_SCALES, Ctx, image_path, png  # noqa: E402
from parts import icons  # noqa: E402
from parts.toolbar import (  # noqa: E402
    AMBER,
    BLUE,
    GREEN,
    GREY,
    INK,
    PLATE,
    RED,
    YELLOW,
    button,
    faces,
    plate,
)
from parts.toolbar import S as BUTTON_SIZE  # noqa: E402
from PIL import Image  # noqa: E402
from toolbars import MENUS, SECTIONS  # noqa: E402

# Scripts that are registered without our keys too, so that the control bar and the menus work.
# tests/check_menus.py has the same list
ALWAYS = {
    # panels
    "automation_view",
    "flex",
    "live_loops",
    "inspector",
    "library",
    "lists",
    "lists_marker",
    "lists_tempo",
    "loops",
    "marker_list",
    "new_tracks",
    "bounce_regions",
    "transform",
    "sampler_track",
    "drum_replace",
    "project_bay",
    "smart",
    "steps",
    # transport
    "forward",
    "lcd_divisions",
    "lcd_key",
    "play_only",
    "record",
    "replace",
    "rewind",
    "stop",
    "tuner",
    # tracks and regions
    "follow_stacks",
    "alternative_delete",
    "alternative_delete_inactive",
    "alternative_duplicate",
    "alternative_new",
    "alternative_next",
    "alternative_prev",
    "alternative_rename",
    "alternative_rename_by_region",
    "alternative_show",
    "alternatives_click",
    "alternatives_menu",
    "freeze_click",
    "freeze_off",
    "freeze_on",
    "icons_by_name",
    "icons_choose",
    "icons_selected",
    "timebase_beats",
    "timebase_time",
    "tool_pointer",
    "waveform_zoom",
    # menus of the buttons
    "menu_drag",
    "menu_edit",
    "menu_functions",
    "menu_lcd",
    "menu_snap",
    "menu_tempo",
    "menu_view",
}

# In REAPER's own menus: action -> script that does it with the key
KEYED = {
    "40035": "select_all",
    "40182": "select_all",
    "40059": "cut",
    "40057": "copy",
    "40012": "split",
    "40061": "split_locators",
}

# An invisible button that does nothing
NOOP = "65535 Right-click to customize this toolbar"

# REAPER centres a row that is narrower than the window. BLANK is invisible and stands so often at
# the end of floating toolbar 1 that the row is longer than any window (5120 px). Then REAPER starts
# it at the left edge as Logic does. The row itself fits a window of 800 px
BLANK = "reapertino_blank.png"
BLANK_WIDTH = 400
BLANKS = 14

# Invisible too: moves the first button of a row to the left edge of the control bar's first button.
# toolbar -> (file, pixels that REAPER leaves free itself, the same at every scale)
INDENT = {
    "Main toolbar": ("reapertino_indent_main.png", 6),
    "Floating toolbar 1": ("reapertino_indent_tools.png", 0),
}
INDENT_WIDTH = 9

# Colour of a button that is switched on -> (colour, end of the file name). Blue is another one in
# each look, so each look has its own set of icons with the same file names
COLOURS = {
    toolbars.BLUE: (BLUE, ""),
    toolbars.GREY: (GREY, "_n"),
    toolbars.YELLOW: (YELLOW, "_y"),
    toolbars.GREEN: (GREEN, "_g"),
    toolbars.AMBER: (AMBER, "_a"),
    toolbars.RED: (RED, "_r"),
}
ARROW_CLASSIC = (255, 255, 255, 190)

# How the menu file marks a line between groups, the begin and the end of a submenu
SEPARATOR = "-1"
SUBMENU = "-2"
SUBMENU_END = "-3"

NUMBERED_ENTRIES = 10


# ---------------- Commands ----------------


def actions():
    """{(section, number): name} of REAPER's actions"""
    known = {}
    path = ROOT + "/keymap/reaper-7.86-actions.tsv"
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            fields = line.rstrip("\n").split("\t")
            if len(fields) > 2:
                known[(fields[0], fields[1])] = fields[2]
    return known


def scripts():
    """the names of our scripts, as keymap/build.py registers them for the arrange window and, with
    _MIDI, for the piano roll"""
    with open(ROOT + "/keymap/scripts.tsv", encoding="utf-8") as f:
        names = {line.split("\t")[0] for line in f if line.strip() and line[0] != "#"}
    return names - {"name"}


def command_of_script(name, section=0):
    return "_RSREAPERTINO_" + name.upper() + ("_MIDI" if section else "")


def command(action, section, known, own, keys):
    """'40012' or '@split/40012' -> what goes into the file; '-': nothing.
    known: see actions(). own: see scripts(). keys: is it for an installation with our keys?"""
    script, _, number = str(action).rpartition("/")
    if number != "-" and (str(section), number) not in known:
        raise ValueError(f"action {number} does not exist in section {section}")
    if not script:
        return number
    name = script[1:]
    if script[0] != "@" or name not in own:
        raise ValueError(f"script {script} does not exist")
    if keys or name in ALWAYS:
        return command_of_script(name, section)
    return number


def menu_lines(menu):
    """the lines of a menu in toolbars.py or context_menus.py, without the empty ones"""
    return [line.strip() for line in menu.split("\n") if line.strip()]


def check_groups(items):
    """REAPER's menu numbers the first entries: the numbers must not end inside a group"""
    count = 0
    for i, item in enumerate(items):
        if item is None:
            continue
        count += 1
        if count == NUMBERED_ENTRIES and i + 1 < len(items) and items[i + 1] is not None:
            raise ValueError(f"the numbers of the menu end inside a group: {item[1]}")


def entries(menu, section, known, own, keys=True, both=False):
    """[(command, text)] of a menu, None between two groups.
    both: [(command, text, command without our keys)], for our own scripts"""
    items = []
    for line in menu_lines(menu):
        if line == "-":
            if items and items[-1] is not None:
                items.append(None)
            continue
        action, text = line.split(None, 1)
        code = command(action, section, known, own, keys)
        if code == "-":
            continue
        if both:
            items.append((code, text, command(action, section, known, own, False)))
        else:
            items.append((code, text))
    # without our keys nothing may be left of the last group
    while items and items[-1] is None:
        items.pop()
    if not both:
        check_groups(items)
    return items


# ---------------- Icons ----------------


def position(index, group):
    """s: a button of its own. l, m, r: left, middle, right part of a group"""
    if len(group) == 1:
        return "s"
    if index == 0:
        return "l"
    return "r" if index == len(group) - 1 else "m"


def icon_file(b, pos):
    return f"reapertino_{b.icon}_{pos}{COLOURS[b.colour_on][1]}.png"


def draw_menu_button(pen, state, width, b, pos, face):
    """a text and a small arrow. state: 0 normal, 1 mouse over, 2 on or pressed"""
    colour_on, _ = COLOURS[b.colour_on]
    plate(pen, state, width, pos, colour_on, face=face)
    pen.text(10, BUTTON_SIZE / 2 + 0.2, b.label, 12, INK, 500, "lm")
    x = width - (15 if pos == "r" else 14)
    arrow = [(x - 3.4, 13.4), (x, 16.8), (x + 3.4, 13.4)]
    icons.ln(pen, arrow, ARROW_CLASSIC if face is PLATE else INK, 1.3)


def draw_button(context, b, pos, face):
    """context: the kit.Ctx that collects the files"""
    colour_on, _ = COLOURS[b.colour_on]
    if b.colour_on == toolbars.BLUE:
        colour_on = context.p["tb_on"]

    def draw(pen, state, width):
        if b.label:
            draw_menu_button(pen, state, width, b, pos, face)
        else:
            button(pen, state, b.icon, pos, colour_on, width, face=face)

    context.toolbar_states(icon_file(b, pos), b.width or BUTTON_SIZE, BUTTON_SIZE, draw)


def images(variant):
    """{file: picture}"""
    context = Ctx(variant)
    context.scales = LAYOUT_SCALES
    face = faces(variant)
    context.toolbar_states(BLANK, BLANK_WIDTH, BUTTON_SIZE, lambda pen, state, width: None)
    for file, free in INDENT.values():
        for scale in context.scales:
            # three states side by side, as high as the buttons
            width = 3 * math.ceil(INDENT_WIDTH * scale - free)
            height = context.files[image_path(BLANK, scale)].height
            empty = Image.new("RGBA", (width, height), (0, 0, 0, 0))
            context._put(file, scale, empty)
    for _, _, _, content in SECTIONS:
        if isinstance(content, str):
            continue
        for group in content:
            for i, b in enumerate(group):
                pos = position(i, group)
                if icon_file(b, pos) not in context.files:
                    draw_button(context, b, pos, face)
    return context.files


# ---------------- Toolbars ----------------


def toolbar_items(name, groups, section, known, own, keys):
    """(items, {number of the item: icon})"""
    items = []
    icon_of = {}

    def add(icon, text):
        icon_of[len(items)] = icon
        items.append(text)

    if name in INDENT:
        add(INDENT[name][0], NOOP)
    for number, group in enumerate(groups):
        if number:
            items.append(SEPARATOR)
        for i, b in enumerate(group):
            code = command(b.action, section, known, own, keys)
            add(icon_file(b, position(i, group)), f"{code} {b.tooltip}")
    if groups is toolbars.TOOLS:
        items.append(SEPARATOR)
        for _ in range(BLANKS):
            add(BLANK, NOOP)
    return items, icon_of


def menu_file(known, own, keys):
    """all toolbars as they stand in reaper-menu.ini"""
    result = []
    for name, title, section, content in SECTIONS:
        if isinstance(content, str):
            menu = entries(content, section, known, own, keys)
            items = [" ".join(item) if item else SEPARATOR for item in menu]
            icon_of = {}
        else:
            items, icon_of = toolbar_items(name, content, section, known, own, keys)
        result.append(f"[{name}]")
        result += [f"icon_{i}={icon}" for i, icon in icon_of.items()]
        if not items:
            result.append("customized=1")  # empty on purpose
        result += [f"item_{i}={item}" for i, item in enumerate(items)]
        result += [f"title={title}", ""]
    return "\n".join(result)


def menu_table(known, own):
    """scripts/reapertino_menus.lua: the entries for the scripts that show these menus, see
    L.toolbar_menu"""

    def quoted(text):
        return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'

    def lua(item):
        if item is None:
            return "false"
        code, text, without_keys = item
        fields = [quoted(code), quoted(text)]
        if without_keys not in ("-", code):
            fields.append(without_keys)
        return "{" + ", ".join(fields) + "}"

    result = [
        "-- The drop-down menus of the toolbars. Made by menus/build.py, do not edit.",
        "return {",
    ]
    for name, (section, menu) in MENUS.items():
        items = entries(menu, section, known, own, both=True)
        result.append(f"  {name} = {{" + ", ".join(map(lua, items)) + "},")
    return "\n".join([*result, "}"]) + "\n"


# ---------------- REAPER's own menus ----------------


def keyed(item):
    """an entry of REAPER's own menus, with the script of its key"""
    number = item.split(" ", 1)[0]
    if number not in KEYED:
        return item
    return command_of_script(KEYED[number]) + item[len(number) :]


def menu_bar(own):
    """the menus "Edit" and "Item" of the menu bar"""
    unknown = set(KEYED.values()) - own
    if unknown:
        raise ValueError(f"scripts that do not exist: {unknown}")
    with open(HERE + "/reaper-7.86-menus.ini") as f:
        menus = f.read()
    return re.sub(r"^(item_\d+=)(.*)", lambda m: m[1] + keyed(m[2]), menus, flags=re.M)


def exported_menus(path):
    """{menu: its entries} of a file that REAPER has exported"""
    menus = {}
    with open(path) as f:
        for line in f:
            if line[0] == "[":
                menu = menus[line.strip()[1:-1]] = []
            elif line.startswith("item_"):
                menu.append(line.rstrip("\n").split("=", 1)[1])
    return menus


# ---------------- Right-click menus ----------------


def context_items(menu, section, native, known, own, keys):
    """the entries as they stand in the file. native: those of REAPER's menu"""
    only_there = {item.split(" ", 1)[0] for item in native}
    items = []
    for line in menu_lines(menu):
        if line == "-":
            if items and items[-1] != SEPARATOR and not items[-1].startswith(SUBMENU):
                items.append(SEPARATOR)
        elif line == "<":
            while items[-1] == SEPARATOR:
                items.pop()
            if items[-1].startswith(SUBMENU):
                items.pop()  # without our keys nothing is left in it
            else:
                items.append(SUBMENU_END)
        elif line[0] == ">":
            items.append(f"{SUBMENU} {line[1:]}")
        else:
            action, text = line.split(None, 1)
            if action in only_there or action.startswith("_S"):
                code = action  # "_S": an action of SWS
            else:
                code = command(action, section, known, own, keys)
            if code != "-":
                items.append(f"{code} {text}")
    while items[-1] == SEPARATOR:
        items.pop()
    return items


def right_click(known, own, keys):
    """all right-click menus as they stand in reaper-menu.ini"""
    exported = exported_menus(HERE + "/reaper-7.86-context.ini")
    result = []
    for name, section, menu in context_menus.MENUS:
        native = exported[name]
        items = context_items(menu, section, native, known, own, keys)
        if keys and not section:
            native = [keyed(item) for item in native]
        items += [SEPARATOR, f"{SUBMENU} REAPER", *native, SUBMENU_END]
        numbered = [f"item_{i}={item}\n" for i, item in enumerate(items)]
        result.append(f"[{name}]\n" + "".join(numbered))
    return "\n".join(result)


# ---------------- Writing the files ----------------


def write_text(path, text):
    with open(path, "w") as f:
        f.write(text)


def write_icons(folder, variant):
    for path, _, files in os.walk(folder):
        for file in files:
            if file.startswith("reapertino_"):
                os.remove(os.path.join(path, file))
    pictures = images(variant)
    for file, picture in pictures.items():
        path = f"{folder}/{file}"
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(png(picture))
    print(f"{folder}: {sum('/' not in file for file in pictures)} icons in 3 sizes")


def main(out=ROOT + "/dist"):
    known = actions()
    own = scripts()
    os.makedirs(out, exist_ok=True)
    with_keys = [
        menu_file(known, own, True),
        menu_bar(own).rstrip("\n") + "\n",
        right_click(known, own, True),
    ]
    without_keys = [menu_file(known, own, False), right_click(known, own, False)]
    write_text(f"{out}/reaper-menu.ini", "\n".join(with_keys))
    write_text(f"{out}/reaper-menu-nokeys.ini", "\n".join(without_keys))
    write_text(ROOT + "/scripts/reapertino_menus.lua", menu_table(known, own))
    write_icons(f"{out}/toolbar_icons", "classic")
    write_icons(f"{out}/toolbar_icons-dark13", "dark13")
    print(
        f"{out}/reaper-menu.ini, reaper-menu-nokeys.ini: {len(SECTIONS)} toolbars, 2 menus, "
        f"{len(context_menus.MENUS)} right-click menus"
    )


if __name__ == "__main__":
    main(*sys.argv[1:2])
