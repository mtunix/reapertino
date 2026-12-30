#!/usr/bin/env python3
"""Makes the key maps out of mapping.tsv:  python3 keymap/build.py

  mapping.tsv, extra-keys.tsv -> dist/KeyMaps/*.ReaperKeyMap (see VARIANTS), KEYS.md
  scripts.tsv                 -> scripts/reapertino_*.lua (a small file for each command)

To change a key, edit mapping.tsv and run this file. With --check it only says whether the files are
up to date.

Rules
- A key of the mapping replaces what REAPER had there.
- A factory shortcut on a key that has a meaning in Logic, mapped or not, is switched off (command 0),
  and so are the two in DEAD. All other factory shortcuts stay.
- The piano roll does not hand unknown keys to the arrange window by itself, so every arrange key
  without an own meaning there gets 40401 "Pass through key to main window". The event list is
  treated the same way.
- Commands that edit regions or delete and rebuild tracks are not handed on: in the piano roll they
  would change things that nobody looks at. They get a script that does nothing, because the MIDI
  editor hands every free or switched off key with Ctrl, Alt or Super to the arrange window (tested
  in 7.86).
"""

import csv
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import keys_md  # noqa: E402

# PUNCT and linux are not needed here: the tests reach them through this file
from chords import PUNCT, WHEEL, by_name, code, linux, norm, split  # noqa: E402, F401

ACTIONS = ROOT + "/keymap/reaper-7.86-actions.tsv"
# key map -> (name of its file, version of Logic that it follows). The look Classic has two of them,
# the user chooses one when installing
VARIANTS = {
    "classic": ("ReaPertinoClassic", "11.2"),
    "classic12": ("ReaPertinoClassic12", "12.3"),
    "dark13": ("ReaPertinoDark13", "13.0"),
}
# what stands in the column "variant" of mapping.tsv -> the key maps that get the row
KEY_MAPS_OF = {
    "both": ("classic", "classic12", "dark13"),
    "classic": ("classic", "classic12"),
    "classic11": ("classic",),
    "classic12": ("classic12",),
    "classic12+dark13": ("classic12", "dark13"),
    "dark13": ("dark13",),
}
FOLDER = "ReaPertino"  # under REAPER's Scripts folder

# REAPER's numbers for its lists of actions
MAIN = 0
MIDI = 32060
LIST = 32061
SECTION_NAME = {MAIN: "Main", MIDI: "MIDI Editor", LIST: "MIDI Event List Editor"}
SCRIPT_SUFFIX = {MAIN: "", MIDI: "_MIDI", LIST: "_LIST"}

OFF = "0"
PASS_TO_MAIN_WINDOW = "40401"
SELECT_PREVIOUS_NOTE = "40414"
SELECT_NEXT_NOTE = "40413"

# The mouse wheel as in Logic: scroll, Shift = sideways, Option = zoom tracks, Command = zoom time.
# (chord, action in the arrange window, action in the piano roll, what it does)
WHEELS = [
    ("wheel", "989", "40432", "scroll up and down"),
    ("shift+wheel", "977", "40660", "scroll sideways"),
    ("alt+wheel", "1000", "40430", "zoom vertically"),
    ("cmd+wheel", "990", "40431", "zoom horizontally"),
]

# (flags, code, name) of factory keys that never fire on Linux (Shift+digit arrives as a character,
# see code() in chords.py) but would stand in the menus instead of Logic's Alt+Up and Alt+Down
DEAD = [(5, 48, "Shift+0"), (5, 57, "Shift+9")]

# Pages of Logic's list of keys (logic-keys.tsv) that work in the arrange window, and those that
# only work in the editors
ARRANGE_PAGES = {
    "Global Commands",
    "Global Control Surfaces Commands",
    "Various Windows",
    "Main Windows Tracks and Various Editors",
    "Main Window Tracks",
    "Views Showing Time Ruler",
    "Views Showing Automation",
    "Windows Showing Audio Files",
}
EDITOR_PAGES = {"Tables. Various Editors", "Piano Roll", "Event Editor"}

# Commands that work in the arrange window only: the groups of mapping.tsv, without the exceptions,
# and the actions
ARRANGE_ONLY_GROUPS = {"Regions: select", "Regions: edit", "Takes"}
NOT_ARRANGE_ONLY = {
    "40072",  # show the undo history
    "@nudge_bar",
    "@nudge_beat",
    "@nudge_division",
    "@nudge_tick",
    "@nudge_frame",
    "@nudge_sample",
    "@nudge_1ms",
    "@nudge_10ms",
}
ARRANGE_ONLY_ACTIONS = {
    "@delete_tracks",
    "@create_stack",
    "40405",  # render tracks to stem tracks
    "43588",  # remove unnecessary points of envelopes
    "@flatten_stack",
    "@color_tracks",
    "@name_tracks",
    "@automation_del_visible",
    "@automation_del_all",
    "@hide_tracks",
}


# ---------------- Reading the tables ----------------


def load(name):
    """the rows of a .tsv file of this folder as [{column: text}]"""
    with open(os.path.join(HERE, name), encoding="utf-8", newline="") as f:
        rows = csv.DictReader(
            (line for line in f if not line.startswith("#")),
            delimiter="\t",
            quoting=csv.QUOTE_NONE,
            strict=True,
            lineterminator="\n",
        )
        return [
            {column: (text or "").rstrip("\r\n") for column, text in row.items()} for row in rows
        ]


def actions():
    """{(section, number): (name, [keys that REAPER gives it])}"""
    result = {}
    with open(ACTIONS, encoding="utf-8", errors="replace") as f:
        for line in f:
            fields = line.rstrip("\n").split("\t")
            if len(fields) > 3 and fields[0].isdigit():
                section, number, name, keys = fields[:4]
                result[int(section), number] = (name, [key for key in keys.split(" | ") if key])
    return result


def factory(acts):
    """REAPER's own shortcuts: {section: {chord: [numbers]}}, and those with a key that we do not
    know"""
    result = {MAIN: {}, MIDI: {}, LIST: {}}
    unknown = []
    for (section, number), (_, keys) in acts.items():
        if section not in result:
            continue
        for key in keys:
            chord = by_name(key)
            if chord:
                result[section].setdefault(chord, []).append(number)
            else:
                unknown.append((section, number, key))
    return result, unknown


def logic_rows(version):
    """the rows of logic-keys.tsv for this version of Logic. For 12.3 the file has only what differs
    from 11.2: a row without a key means that the command has none any more"""
    every_row = load("logic-keys.tsv")
    rows = [row for row in every_row if row["version"] == version]
    if version != "12.3":
        return rows
    changed = {(row["page"], row["function"]) for row in rows}
    unchanged = [
        row
        for row in every_row
        if row["version"] == "11.2" and (row["page"], row["function"]) not in changed
    ]
    return unchanged + [row for row in rows if row["chord"]]


def keys_of_logic(version):
    """{section: chords that mean something there in Logic}"""
    rows = logic_rows(version)
    arrange = {norm(row["chord"]) for row in rows if row["page"] in ARRANGE_PAGES}
    editors = {norm(row["chord"]) for row in rows if row["page"] in EDITOR_PAGES}
    return {MAIN: arrange, MIDI: arrange | editors, LIST: arrange | editors}


# ---------------- The key map ----------------


def arrange_only(row):
    """must this command not be handed on from the piano roll?"""
    if row["action"] in ARRANGE_ONLY_ACTIONS:
        return True
    return row["group"] in ARRANGE_ONLY_GROUPS and row["action"] not in NOT_ARRANGE_ONLY


def script_id(name, section):
    """the command of our script"""
    return "_RSREAPERTINO_" + name.upper() + SCRIPT_SUFFIX[section]


def command(action, section, acts):
    """what the column "action" of mapping.tsv means there, None: this list does not have it"""
    if action[0] == "@":
        return script_id(action[1:], section)
    if not action.isdigit():
        return "_" + action  # SWS
    if section == LIST and (LIST, action) not in acts:
        return None
    return action


class KeyMap:
    """keys: {section: {chord: (command, what it does)}}. arrange_only: chords that are not handed
    on from the piano roll"""

    def __init__(self, variant):
        self.variant = variant
        self.keys = {MAIN: {}, MIDI: {}, LIST: {}}
        self.arrange_only = set()

    def put(self, section, chord, cmd, why):
        chord = norm(chord)
        there = self.keys[section]
        if chord in there:
            raise ValueError(
                f"{self.variant}: key {chord} twice in section {section}: {there[chord]} and {cmd}"
            )
        there[chord] = (cmd, why)

    def add_mapping(self, acts):
        """the keys of mapping.tsv and extra-keys.tsv"""
        extra_key = {row["chord"]: row["extra"] for row in load("extra-keys.tsv")}
        for row in load("mapping.tsv"):
            if self.variant not in KEY_MAPS_OF[row["variant"]]:
                continue
            chord, name = row["chord"], row["action_name"]
            if row["section"] != "main":
                for section in (MIDI, LIST):
                    cmd = command(row["action"], section, acts)
                    if cmd:
                        self.put(section, chord, cmd, name)
                continue
            cmd = command(row["action"], MAIN, acts)
            self.put(MAIN, chord, cmd, name)
            extra = extra_key.get(chord)
            if extra:
                self.put(MAIN, extra, cmd, name + " (extra key, i3 owns the first one)")
            if arrange_only(row):
                self.arrange_only |= {norm(chord), norm(extra or chord)}

    def add_fixed(self):
        """the keys that are not in the tables"""
        # Esc must not throw the cycle range away. REAPER's own action makes an undo step, and Redo
        # would be lost
        clear_marquee = script_id("clear_marquee", MAIN)
        self.put(MAIN, "escape", clear_marquee, "ReaPertino: Clear marquee")
        delete_tracks = script_id("delete_tracks", MAIN)
        why = "ReaPertino: Delete track (like Ctrl+Backspace)"
        self.put(MAIN, "cmd+delete", delete_tracks, why)
        self.arrange_only.add("cmd+delete")

        self.put(MIDI, "up", PASS_TO_MAIN_WINDOW, "track above")
        self.put(MIDI, "down", PASS_TO_MAIN_WINDOW, "track below")
        self.put(LIST, "up", SELECT_PREVIOUS_NOTE, "Navigate: Select previous note")
        self.put(LIST, "down", SELECT_NEXT_NOTE, "Navigate: Select next note")

        for chord, in_arrange, in_piano_roll, why in WHEELS:
            self.put(MAIN, chord, in_arrange, why)
            self.put(MIDI, chord, in_piano_roll, why)
        self.put(MIDI, "alt+cmd+wheel", OFF, "")
        self.put(MAIN, "alt+cmd+wheel", OFF, "")

    def hand_on(self):
        """the MIDI editor hands the keys that it does not use to the arrange window"""
        for section in (MIDI, LIST):
            there = self.keys[section]
            for chord, (_, why) in self.keys[MAIN].items():
                if split(chord)[1] in WHEEL or chord == "escape" or chord in there:
                    continue
                if chord in self.arrange_only:
                    there[chord] = (script_id("nothing", section), f"arrange window only: {why}")
                else:
                    there[chord] = (PASS_TO_MAIN_WINDOW, f"to the arrange window: {why}")

    def switch_off(self, acts):
        """factory shortcuts on keys that mean something else in Logic"""
        used_in_logic = keys_of_logic(VARIANTS[self.variant][1])
        shortcuts, _ = factory(acts)
        for section, there in self.keys.items():
            for chord, numbers in shortcuts[section].items():
                if chord not in there and norm(chord) in used_in_logic[section]:
                    there[chord] = (OFF, "was: " + acts[section, numbers[0]][0])


def keymap(variant, acts=None):
    """{section: {chord: (command, what it does)}}"""
    acts = acts or actions()
    result = KeyMap(variant)
    result.add_mapping(acts)
    result.add_fixed()
    result.hand_on()
    result.switch_off(acts)
    return result.keys


# ---------------- As a file of REAPER ----------------


def script_lines(keys):
    """the lines that register our scripts"""
    needed = {
        (cmd, section)
        for section, there in keys.items()
        for cmd, _ in there.values()
        if cmd.startswith("_RSREAPERTINO_")
    }
    result = []
    registered = set()
    for row in load("scripts.tsv"):
        name, title = row["name"], row["title"]
        for section in (MAIN, MIDI, LIST):
            cmd = script_id(name, section)
            always = section == MAIN or (section == MIDI and name.startswith("midi_"))
            if always or (cmd, section) in needed:
                result.append(
                    f'SCR 4 {section} {cmd[1:]} "ReaPertino: {title}" '
                    f'"{FOLDER}/reapertino_{name}.lua"'
                )
                registered.add((cmd, section))
    missing = sorted(needed - registered)
    if missing:
        raise ValueError(f"no script for {missing[0]}")
    return result


def key_lines(section, there):
    result = []
    for chord, (cmd, why) in there.items():
        flags, number, name = code(chord)
        if cmd == OFF:
            why = "DISABLED DEFAULT, " + why
        why = why.replace("\n", " ")
        line = (
            f"KEY {flags} {number} {cmd} {section}\t\t # {SECTION_NAME[section]} : {name} : {why}"
        )
        result.append((number, flags, line))
    result.sort(key=lambda entry: entry[:2])
    return [line for _, _, line in result]


def keymap_text(variant, acts=None):
    keys = keymap(variant, acts)
    result = script_lines(keys)
    for section, there in keys.items():
        result += key_lines(section, there)
    for flags, number, name in DEAD:
        result.append(
            f"KEY {flags} {number} {OFF} {MAIN}\t\t # Main : {name} : "
            "DISABLED DEFAULT, never fires on Linux"
        )
    return "\n".join(result) + "\n"


# ---------------- Writing the files ----------------

# Only scripts with this line are ever deleted, the others are not made by this file
WRITTEN = "Written by keymap/build.py, do not edit."


def wrapper(name, call, title):
    """a small script that calls a function of reapertino_core.lua. S: the section in which the key
    was pressed"""
    return f"""-- ReaPertino: {title}. {WRITTEN}
local _, file, S = reaper.get_action_context()
local L = dofile(file:match("^(.*[/\\\\])") .. "reapertino_core.lua"); L.begin()
L.{call}
"""


def outputs():
    """{file: text}"""
    acts = actions()
    result = {}
    for variant, (name, _) in VARIANTS.items():
        result[f"dist/KeyMaps/{name}.ReaperKeyMap"] = keymap_text(variant, acts)
    for row in load("scripts.tsv"):
        name = row["name"]
        result[f"scripts/reapertino_{name}.lua"] = wrapper(name, row["call"], row["title"])
    result["KEYS.md"] = keys_md.text(load("mapping.tsv"), load("extra-keys.tsv"))
    return result


def old_scripts(files):
    """those that an earlier run has written and that are not needed any more"""
    result = []
    for name in os.listdir(ROOT + "/scripts"):
        path = "scripts/" + name
        if name.startswith("reapertino_") and path not in files:
            with open(f"{ROOT}/{path}", encoding="utf-8") as f:
                if WRITTEN in f.readline():
                    result.append(path)
    return result


def check(files):
    """whether something is out of date"""
    wrong = []
    for path, text in files.items():
        full_path = os.path.join(ROOT, path)
        there = None
        if os.path.exists(full_path):
            with open(full_path, encoding="utf-8") as f:
                there = f.read()
        if there != text:
            wrong.append(path)
    wrong += old_scripts(files)
    print("out of date: " + ", ".join(wrong) if wrong else "up to date")
    return bool(wrong)


def write(files):
    for path, text in files.items():
        full_path = os.path.join(ROOT, path)
        os.makedirs(os.path.dirname(full_path), exist_ok=True)
        with open(full_path, "w", encoding="utf-8") as f:
            f.write(text)
    for path in old_scripts(files):
        os.remove(f"{ROOT}/{path}")
    print(f"{len(files)} files written")


def main():
    files = outputs()
    if "--check" in sys.argv:
        return check(files)
    write(files)


if __name__ == "__main__":
    sys.exit(main())
