#!/usr/bin/env python3
"""Writes scripts/reapertino_ui_mac_keys.lua: what Option makes of each key, in each keyboard layout
of macOS.

  python3 keymap/mac_layouts.py FOLDER

FOLDER holds the files *.xml of keyboards/osx in the Unicode CLDR, version 42 (the last one with them):
https://github.com/unicode-org/cldr/tree/release-42/keyboards/osx
"""

import pathlib
import re
import sys
import xml.etree.ElementTree as ElementTree

OUT = pathlib.Path(__file__).resolve().parent.parent / "scripts/reapertino_ui_mac_keys.lua"
HEADER = """-- What Option makes of each key, in each keyboard layout of macOS.
--
-- Written by keymap/mac_layouts.py, do not change it here. Data: Unicode CLDR 42, keyboards/osx,
-- Copyright 1991-2022 Unicode, Inc., under the Unicode License (https://www.unicode.org/license.txt)
--
-- Name of the layout -> four texts: Option, Option+Shift, and what differs with Command held too. Each
-- is a row of pairs: the character that arrives, and the one of its key without Option
return {
"""
# what is held -> the same, where Command makes no difference
HELD = (("optL",), ("optL", "shiftL"), ("optL", "cmd"), ("optL", "shiftL", "cmd"))


def character(text):
    return re.sub(r"\\u\{([0-9A-Fa-f]+)\}", lambda match: chr(int(match[1], 16)), text)


def side_held(name, held):
    """the held key that the name in a file means: "opt" is either side"""
    return next((key for key in held if name in (key, key.rstrip("L"))), None)


def matches(modifiers, held):
    """modifiers: "opt+caps? optL+shiftR?", one of them has to fit"""
    for combination in modifiers.split():
        names = combination.split("+")
        met = {side_held(name.rstrip("?"), held) for name in names}
        needed = [name for name in names if not name.endswith("?")]
        if met >= set(held) and all(side_held(name, held) for name in needed):
            return True
    return False


def read_maps(root, held):
    """{place of the key: character}"""
    for key_map in root.findall("keyMap"):
        modifiers = key_map.get("modifiers")
        if matches(modifiers, held) if modifiers else not held:
            return {key.get("iso"): character(key.get("to")) for key in key_map}
    return {}


def pairs(made, plain, shifted, known):
    """{character that arrives: character of the key}"""
    found = {}
    for place, arrives in made.items():
        key = plain.get(place, "")
        # REAPER calls a key with Shift by its letter, or by the sign that Shift makes
        if shifted and not ("a" <= key <= "z"):
            key = shifted.get(place, "")
        usable = len(key) == 1 and " " < key < "\x7f" and len(arrives) == 1 and arrives > " "
        if usable and arrives.lower() != key and known.get(arrives) != key:
            found.setdefault(arrives, key)
    return found


def read_layout(path):
    text = re.sub(r"<!DOCTYPE[^>]*>", "", path.read_text(encoding="utf-8"))
    root = ElementTree.fromstring(text.encode())
    name = re.sub(r"[^a-z0-9]", "", root.find("names/name").get("value").lower())
    plain, shift = read_maps(root, ()), read_maps(root, ("shiftL",))
    option = pairs(read_maps(root, HELD[0]), plain, None, {})
    option_shift = pairs(read_maps(root, HELD[1]), plain, shift, {})
    command = pairs(read_maps(root, HELD[2]), plain, None, option)
    command_shift = pairs(read_maps(root, HELD[3]), plain, shift, option_shift)
    return name, [option, option_shift, command, command_shift]


def quoted(table):
    row = "".join(arrives + key for arrives, key in sorted(table.items(), key=lambda pair: pair[1]))
    return '"' + row.replace("\\", "\\\\").replace('"', '\\"') + '"'


def main():
    layouts = dict(read_layout(path) for path in sorted(pathlib.Path(sys.argv[1]).glob("*.xml")))
    lines = []
    for name, tables in sorted(layouts.items()):
        texts = "".join(f"    {quoted(table)},\n" for table in tables)
        lines.append(f"  {name if name[0].isalpha() else repr(name)} = {{\n{texts}  }},\n")
    OUT.write_text(HEADER + "".join(lines) + "}\n", encoding="utf-8")
    print(len(layouts), "layouts,", OUT.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
