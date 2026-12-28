"""Older versions of REAPER.

The menus and keys in dist/ are made for the present REAPER. An older one does not know some of the
commands in them. They are replaced by what did the same before, or left out.
"""

import functools
import os
import re

from installer.merge import Menus
from installer.text import eol, join, read_file

# Below ADVISED scripts/reapertino_compat.lua has to help out, below WORKS some things are missing
ADVISED = (7, 78)
WORKS = (7, 61)

# Our commands that came after 7.02: "7.x: commands that this version brought". "=" names what did
# the same before. "m": a command of the piano roll. "e": only in the menu of an automation line,
# where the shapes were grey before. From https://www.reaper.fm/whatsnew.txt; tests/check_menus.py
# lab compares it with the commands and the menus of the REAPER it runs on.
WHAT_CAME = """
7.83: 43356 43357 43358 43359 43360 43361 43362
7.81: 40709=_RSREAPERTINO_COLOR 43818=40704 43819=41331 43820=40357
7.80: 43795
7.75: 40147 42803 43778
7.73: 43734
7.72: 42291 43725
7.70: 41668
7.67: 43720 43723
7.63: 43716
7.62: 42323=43489 43542 43696
7.56: 43204=40365 43705
7.54: 43699
7.48: 43651 43654 43655 43656
7.46: 40000 e40191 e40192 e40423 e40426 e40427 e40682
7.43: 43588
7.40: 43466
7.37: 43093
7.36: 43485 43487 43489
7.26: m43433 m43434 m43435 m43436 m43437
7.23: 43345 43346 43347 43348
7.19: 43205
7.17: 40229 43157 43158 43161 43165 43166 43167 43168 43170 43171 43173 43181 43182 43183 43184
"""


def parse_version(text):
    major, minor = text.split(".")
    return int(major), int(minor)


def read_table(table):
    """{command: (version that brought it, what did the same before or '')}"""
    commands = {}
    for row in table.strip().split("\n"):
        version_text, entries = row.split(":")
        for entry in entries.split():
            command, _, before = entry.partition("=")
            commands[command] = (parse_version(version_text), before)
    return commands


NEW = read_table(WHAT_CAME)


def version(root):
    """(major, minor) of the REAPER that ran last with this resource folder. None: not known, it
    counts as the present one"""
    text = read_file(os.path.join(root, "reaper-install-rev.txt")) or b""
    match = re.match(rb"\s*(\d+)\.(\d+)", text)
    return (int(match[1]), int(match[2])) if match else None


def advice(root):
    """what an owner of an older REAPER should know, '' for all others"""
    installed = version(root)
    if installed is None or installed >= ADVISED:
        return ""
    major, minor = installed
    fine_for = "everything important" if installed >= WORKS else "most things"
    return (
        f"Your REAPER {major}.{minor:02} is fine for {fine_for}, but an update is recommended (in "
        "REAPER: Help > Check for new versions), and after it install ReaPertino once more for the "
        "complete menus."
    )


def older(command, reaper, where=""):
    """what a REAPER of this version has for a command of ours, '' when it has nothing.
    where: "m" in the piano roll, "e" in the menu of an automation line"""
    while True:
        # the same number means something else in the piano roll
        entry = where + command if where == "m" or where + command in NEW else command
        if entry not in NEW:
            return command
        came_with, before = NEW[entry]
        if reaper >= came_with:
            return command
        command = before


def older_keys(keymap, reaper):
    """the key map for a REAPER of this version"""

    def fit(line):
        # 0 is a key without a command. Without the line REAPER's own meaning of the key would come
        # back
        command = older(line[2].decode(), reaper) or "0"
        return line[1] + command.encode()

    return re.sub(rb"(?m)^(KEY \d+ \d+ )(\d+)(?= 0\b)", fit, keymap)


# ---------------- Menus ----------------
# item_3=40012 Split            an entry: a command and its text. icon_3 is its picture in a toolbar
# item_4=-1                     a line
# item_5=-2 Name ... item_9=-3  a submenu and its end

SEPARATOR = "-1"
SUBMENU = "-2"
SUBMENU_END = "-3"


class Entry:
    def __init__(self, text, icon):
        self.text = text
        self.icon = icon
        self.children = []

    @property
    def command(self):
        return self.text.partition(" ")[0]

    @property
    def is_submenu(self):
        return self.text.startswith(SUBMENU + " ")


def read_entries(menu):
    """(number of entries in the file, the entries of the first level with their children)"""
    values = dict(line.rstrip("\r\n").split("=", 1) for line in menu if "=" in line)
    count = sum(key.startswith("item_") for key in values)
    levels = [[]]
    for number in range(count):
        entry = Entry(values[f"item_{number}"], values.get(f"icon_{number}"))
        if entry.text == SUBMENU_END:
            levels.pop()
            continue
        levels[-1].append(entry)
        if entry.is_submenu:
            levels.append(entry.children)
    return count, levels[0]


def fit_entries(entries, reaper, where):
    """the entries that a REAPER of this version knows. Lines and submenus that have nothing left to
    hold go too"""
    fitting = []
    commands_here = {entry.command for entry in entries}
    for entry in entries:
        command = entry.command
        fitted = Entry(entry.text, entry.icon)
        if command == SEPARATOR:
            if not fitting or fitting[-1].command == SEPARATOR:
                continue
        elif command == SUBMENU:
            fitted.children = fit_entries(entry.children, reaper, where)
            if not fitted.children:
                continue
        else:
            known = older(command, reaper, where)
            if not known or known != command and known in commands_here:
                continue
            fitted.text = known + entry.text[len(command) :]
        fitting.append(fitted)
    while fitting and fitting[-1].command == SEPARATOR:
        fitting.pop()
    return fitting


def flat(entries):
    """[(text, icon)] in the order of the file, with the ends of the submenus"""
    result = []
    for entry in entries:
        result.append((entry.text, entry.icon))
        if entry.is_submenu:
            result += flat(entry.children) + [(SUBMENU_END, None)]
    return result


def write_entries(menu, entries, count):
    """the lines of the menu with these entries in place of its own ones. count: how many it had"""
    if len(entries) == count:

        def put_text(match):
            return match[1] + entries[int(match[2])][0]

        return [re.sub(r"^(item_(\d+)=).*", put_text, line) for line in menu]
    # [name], title, empty lines
    rest = [line for line in menu if not re.match(r"(item|icon)_\d+=", line)]
    line_end = eol(menu)
    icons = [
        f"icon_{n}={icon}{line_end}" for n, (_, icon) in enumerate(entries) if icon is not None
    ]
    items = [f"item_{n}={text}{line_end}" for n, (text, _) in enumerate(entries)]
    return rest[:1] + icons + items + rest[1:]


@functools.lru_cache(99)
def older_menus(content, reaper):
    """our menus for a REAPER of this version"""
    result = []
    for name, menu in Menus.split(content):
        where = ""
        if name == "Envelope context":
            where = "e"
        elif name and "MIDI" in name:
            where = "m"
        count, entries = read_entries(menu)
        result += write_entries(menu, flat(fit_entries(entries, reaper, where)), count)
    return join(result)
