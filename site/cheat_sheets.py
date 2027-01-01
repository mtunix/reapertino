#!/usr/bin/env python3
"""Makes the cheat sheets, site/cheat-sheets/*.pdf:

  python3 site/cheat_sheets.py                 all nine
  python3 site/cheat_sheets.py Dark13-Mac      only those with this in their name
  python3 site/cheat_sheets.py --html FOLDER   the pages for the browser instead, to work on the look

What stands on them is in cheat_sheets.toml, the keys come from keymap/mapping.tsv. Needs Google
Chrome or Chromium. Nothing is written when a command does not exist or when a text does not fit.
tests/test_cheat_sheets.py says whether the PDFs are still up to date.
"""

import html
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
from concurrent.futures import ThreadPoolExecutor

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT + "/keymap")

from chords import KEYPAD, NAMED, PUNCT, norm, split  # noqa: E402

import build as keymap  # noqa: E402

DATA = HERE + "/cheat_sheets.toml"
FOLDER = HERE + "/cheat-sheets"
BROWSERS = ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome")
BROWSERS_AT_ONCE = 3

# name in the file -> (key map, name of the look, version of Logic, words for "[...]" in the data)
LOOKS = {
    "Dark13": ("dark13", "Dark 13", "13", {"dark13"}),
    "Classic12": ("classic12", "Classic", "12.3", {"classic", "classic12"}),
    "Classic": ("classic", "Classic", "11.2", {"classic", "classic11"}),
}
SYSTEMS = ("Mac", "Windows", "Linux")
CONDITIONS = {"mac", "windows", "linux", "classic"} | {"dark13", "classic12", "classic11"}

# ---------------- Names of the keys ----------------

MODIFIERS = {
    "Mac": {"ctrl": "⌃", "alt": "⌥", "shift": "⇧", "cmd": "⌘"},
    "Windows": {"cmd": "Ctrl", "ctrl": "Win", "alt": "Alt", "shift": "Shift"},
    "Linux": {"cmd": "Ctrl", "ctrl": "Super", "alt": "Alt", "shift": "Shift"},
}
ARROWS = {"left": "←", "right": "→", "up": "↑", "down": "↓"}
KEY_NAMES = {
    "pageup": "Page Up",
    "pagedown": "Page Down",
    "escape": "Esc",
    "kp:enter": "Enter",
}
KEY_NAMES_MAC = {"backspace": "Delete", "delete": "⌦", "enter": "Return"}
KEY_OF_SIGN = {plain: name for name, (_, plain, _) in PUNCT.items()}
WORDS_BETWEEN = ("or", "to")

# ---------------- The picture of the keyboard ----------------

# (chord or None, text when it is not the name of the key, width in keys)
NUMBER_ROW = [("backquote", 1), *((digit, 1) for digit in "1234567890"), ("minus", 1), ("equal", 1)]
NUMBER_ROW += [("backspace", 2)]
LETTER_ROWS = [
    [("tab", 1.5), *((key, 1) for key in "qwertyuiop"), ("bracketleft", 1), ("bracketright", 1)]
    + [("backslash", 1.5)],
    [("Caps", 1.75), *((key, 1) for key in "asdfghjkl"), ("semicolon", 1), ("quote", 1)]
    + [("enter", 2.25)],
    [("Shift", 2.25), *((key, 1) for key in "zxcvbnm"), ("comma", 1), ("period", 1), ("slash", 1)]
    + [("Shift", 2.75)],
]
SPACE_ROW = {
    "Mac": [("Control", 1.5), ("Option", 1.5), ("Command", 1.8), ("space", 6.9)]
    + [("Command", 1.8), ("Option", 1.5)],
    "Windows": [("Ctrl", 1.5), ("Win", 1.25), ("Alt", 1.25), ("space", 7)]
    + [("Alt", 1), ("Win", 1), ("Menu", 1), ("Ctrl", 1)],
    "Linux": [("Ctrl", 1.5), ("Super", 1.25), ("Alt", 1.25), ("space", 7)]
    + [("Alt", 1), ("Super", 1), ("Menu", 1), ("Ctrl", 1)],
}

# ---------------- Sizes in CSS pixels, a page is 1123 x 794 ----------------

TOP = 76  # of the boxes
BOTTOM = 748
HEAD = 18.5
GAP = 11.2  # between two boxes
ROW = 26.9  # the highest
ROW_BELOW_KEYBOARD = 22.2
TEXT_SIZE = 9.73
KEY_TEXT_SIZE = {10.53: 8.66, 10.66: 8.93}  # with larger text, otherwise 8.13

LIGHT_COLORS = ("orange", "yellow", "green")  # with dark text


class Trouble(Exception):
    """something in the data is wrong"""


# ---------------- The commands ----------------


class Sheet:
    """one of the nine: looks up the commands and decides what belongs on it"""

    def __init__(self, look, system, data):
        self.variant, self.look_name, self.logic, words = LOOKS[look]
        self.system = system
        self.data = data
        self.name = f"{look}-{system}"
        self.words = words | {system.lower()}
        rows = [
            r
            for r in keymap.load("mapping.tsv")
            if self.variant in keymap.KEY_MAPS_OF[r["variant"]]
        ]
        self.rows = {
            section: [r for r in rows if r["section"] == section] for section in ("main", "midi")
        }
        self.extra = {norm(r["chord"]): r["extra"] for r in keymap.load("extra-keys.tsv")}
        self.key_map = keymap.keymap(self.variant)
        self.taken = {chord_of(key) for key in data["by_hand"]["taken"][system.lower()]}

    @property
    def title(self):
        result = f"ReaPertino cheat sheet: {self.look_name} for {self.system}"
        return result if self.variant == "dark13" else f"{result}, keys as in Logic {self.logic}"

    def wanted(self, text):
        """the text without its conditions in brackets, None: it is not for this sheet"""
        while found := re.match(r"\[([\w ]+)\] *", text):
            words = set(found[1].split())
            if not words <= CONDITIONS:
                raise Trouble(f"unknown condition in {text!r}")
            if not words & self.words:
                return None
            text = text[found.end() :]
        return text

    def chords(self, command, section="main", second=False):
        """the keys of a command. second: also show the key that the desktop may keep"""
        if command.startswith("hand: "):
            return [self.data["by_hand"][command.removeprefix("hand: ")]]
        found = [
            norm(row["chord"])
            for row in self.rows[section]
            if command in (row["logic_function"], row["action"])
        ]
        if not found:
            raise Trouble(
                f"{self.name}: no command {command!r} in section {section} of mapping.tsv"
            )
        if self.system != "Mac" and section == "main" and not second:
            found = [norm(self.extra.get(chord, chord)) for chord in found]
        return found

    def boxes(self, page):
        """the columns of a page: [[box]]"""
        by_hand = self.data["by_hand"]["boxes"]
        result = []
        for names in page["columns"]:
            column = []
            for name in names:
                mapped = name in self.data["box"]
                box = self.data["box"][name] if mapped else by_hand[name]
                title = self.wanted(box["title"])
                if title is not None:
                    column.append(self.box(box, title, mapped, page.get("first_key_only", False)))
            result.append(column)
        return result

    def box(self, box, title, mapped, first_key_only):
        rows = []
        for label, *commands in box.get("rows", []):
            label = self.wanted(label)
            if label is None:
                continue
            keys = []
            for command in commands:
                if command in WORDS_BETWEEN:
                    keys.append(command)
                elif not mapped:
                    keys.append(chord_of(command))
                else:
                    section, second = box.get("keys", "main"), box.get("second", False)
                    chords = self.chords(command, section, second)
                    for chord in chords[:1] if first_key_only else chords:
                        keys += ["or", chord] if chord is not chords[0] else [chord]
            if "reaper" in box and not self.reaper_has(box["reaper"], keys):
                continue
            rows.append((label, keys))
        texts = [text for text in map(self.wanted, box.get("text", [])) if text is not None]
        return {"title": title, "color": box["color"], "rows": rows, "texts": texts, "box": box}

    def reaper_has(self, section, keys):
        """does REAPER keep these keys of its own beside our key map?"""
        used = self.key_map[{"main": keymap.MAIN, "midi": keymap.MIDI}[section]]
        return not any(key in used for key in keys if key not in WORDS_BETWEEN)

    def on_key(self, key):
        """what the picture of the keyboard says about a key: (color, text, text with Command, text
        with Shift). color is None when it does nothing alone"""
        tables = self.data["keyboard"]
        no_color = ("with_command_or_shift", "also_in_the_piano_roll", "from_reaper")
        colors = {name: table for name, table in tables.items() if name not in no_color}
        color, text = self.keyboard_text(key, colors)
        for command, more in tables["also_in_the_piano_roll"].items():
            if key in self.chords(command, "midi"):
                text += f"\n{more}*"
        if key in tables["from_reaper"] and self.reaper_has("main", [key]):
            color, text = "grey", tables["from_reaper"][key]
        with_modifier = {"": tables["with_command_or_shift"]}
        with_command = self.keyboard_text(norm("cmd+" + key), with_modifier)[1]
        with_shift = self.keyboard_text(norm("shift+" + key), with_modifier)[1]
        return color, text, with_command, with_shift

    def keyboard_text(self, chord, tables):
        """(name of the table, text) for what the key does. A star: only in the piano roll"""
        for section, star in (("main", ""), ("midi", "*")):
            for row in self.rows[section]:
                if norm(row["chord"]) != chord:
                    continue
                for name, table in tables.items():
                    for command in (row["logic_function"], row["action"]):
                        if command in table:
                            return name, table[command] + star if table[command] else ""
                raise Trouble(f"{self.name}: no text on the keyboard for {row['logic_function']!r}")
        return None, ""


def chord_of(key):
    """a key as it is written by hand -> in the words of chords.py. The mouse stays as it is"""
    found = re.fullmatch(r"((?:(?:cmd|alt|ctrl|shift)\+)*)(.+)", key)
    modifiers, name = found[1], KEY_OF_SIGN.get(found[2], found[2])
    return norm(modifiers + name) if is_key(name) else modifiers + name


def is_key(name):
    """or is it something to do with the mouse?"""
    if name.startswith("kp:"):
        return name.removeprefix("kp:") in KEYPAD
    return name in NAMED or name in PUNCT or re.fullmatch(r"[a-z0-9]", name) is not None


# ---------------- Drawing: keys and texts ----------------


def key_name(name, system):
    if system == "Mac" and name in KEY_NAMES_MAC:
        return KEY_NAMES_MAC[name]
    if name in KEY_NAMES:
        return KEY_NAMES[name]
    if name in ARROWS:
        return ARROWS[name]
    if name in PUNCT:
        return PUNCT[name][1]
    if name.startswith("kp:"):
        return KEYPAD[name.removeprefix("kp:")][1]
    return name.capitalize()


def modifier_caps(modifiers, system):
    names = MODIFIERS[system]
    kind = "sign" if system == "Mac" else "mod"
    return "".join(f'<kbd class="{kind}">{names[m]}</kbd>' for m in names if m in modifiers)


def key_cap(chord, sheet):
    """the last key of a chord"""
    _, name = split(chord)
    text = key_name(name, sheet.system)
    kinds = []
    if len(text) == 1 and not text.isalnum() and name != "delete":  # ⌦ is large enough
        kinds.append("arrow" if name in ARROWS else "punctuation")
    if name in ("quote", "backquote"):
        kinds.append("high")  # the signs stand so high that they would touch the edge
    if name.startswith("kp:"):
        kinds.append("pad")
    elif chord in sheet.taken:
        kinds.append("taken")
    return f'<kbd class="{" ".join(kinds)}">{html.escape(text)}</kbd>'


def draw_keys(keys, sheet):
    """Keys side by side. Modifiers that stay the same are said once: ⌘ X / C / V"""
    result = []
    before = None  # the modifiers of the key before
    between = ""
    for key in keys:
        if key in WORDS_BETWEEN:
            between = key
            before = before if key == "to" else None
            continue
        if result:
            result.append(f"<i>{between or '/'}</i>")
        between = ""
        *names, name = key.split("+") if key[-1] != "+" else [key]
        if is_key(name):
            modifiers, _ = split(key)
            shown = modifiers if modifiers != before else ()
            result.append(modifier_caps(shown, sheet.system) + key_cap(key, sheet))
        else:
            modifiers = frozenset(names)
            result.append(modifier_caps(modifiers, sheet.system) + f"<u>{html.escape(name)}</u>")
        before = modifiers
    return "".join(result)


def draw_label(text):
    """a text with the sign for what is new, and with the star for the piano roll"""
    text = html.escape(text, quote=False).replace("*", "<em>*</em>").replace("\n", "<br>")
    return re.sub(r" ?\(1\.1\)", '<b class="new">1.1</b>', text)


def draw_on_key(text):
    """the same on the picture of a key: no new line beside a slash"""
    return draw_label(text.replace(" / ", "\N{NO-BREAK SPACE}/\N{NO-BREAK SPACE}"))


def draw_names(text, sheet):
    """{cmd}: the sign or name of the modifier. {command}, {control}: in words"""
    names = dict(MODIFIERS[sheet.system])
    mac = sheet.system == "Mac"
    names["command"] = "Command" if mac else names["cmd"]
    names["control"] = "⌃ Control" if mac else names["ctrl"]
    return re.sub(r"\{(\w+)\}", lambda found: names[found[1]], text)


def draw_paragraph(text, sheet):
    """**bold** and {keys}, also a modifier alone: {alt}"""

    def keys(found):
        if found[1] == "logic":
            return sheet.logic
        if found[1] in MODIFIERS[sheet.system]:
            return modifier_caps({found[1]}, sheet.system)
        if found[1] == "fn":
            return "<kbd>Fn</kbd>"
        return f"<span>{draw_keys([chord_of(found[1])], sheet)}</span>"

    text = re.sub(r"\*\*(.*?)\*\*", r"<b>\1</b>", html.escape(text, quote=False))
    text = re.sub(r"(\{[^{}]*\}) / (\{[^{}]*\})", r"<span>\1<i>/</i>\2</span>", text)
    return "<p>" + re.sub(r"\{(.*?)\}", keys, text) + "</p>"


# ---------------- Drawing: boxes and pages ----------------


def notes(title):
    """the small notes of a region on the right of a head, for each title always the same"""
    dice = random.Random(title)
    x, y = 0, dice.uniform(3, 8)
    result = []
    while x < 97:
        width = dice.choice((5.4, 5.4, 9.5, 14.8))
        if dice.random() > 0.15:
            shown = min(width, 97 - x)
            result.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{shown:.1f}" height="1.6"/>')
        x += width + 1.4
        y = min(max(y + dice.choice((-2.7, -1.4, 0, 1.4, 2.7)), 1), 11)
    return f'<svg class="notes" width="97" height="14">{"".join(result)}</svg>'


def draw_box(box, sheet):
    dark_text = " dark" if box["color"] in LIGHT_COLORS else ""
    head = draw_label(draw_names(box["title"], sheet))
    plain = '<svg class="notes"></svg>' if box["texts"] else notes(box["title"])
    result = [f'<section><h2 class="{box["color"]}{dark_text}"><span>{head}</span>{plain}</h2>']
    for label, keys in box["rows"]:
        result.append(f"<div><span>{draw_label(label)}</span><s>{draw_keys(keys, sheet)}</s></div>")
    if box["texts"]:
        texts = "".join(draw_paragraph(text, sheet) for text in box["texts"])
        result.append(f"<article>{texts}</article>")
    return "".join(result) + "</section>"


def draw_keyboard(sheet):
    result = []
    for row in (NUMBER_ROW, *LETTER_ROWS, SPACE_ROW[sheet.system]):
        result.append('<div class="line">')
        for key, width in row:
            result.append(draw_picture_of_key(key, width, sheet))
        result.append("</div>")
    return '<div class="keyboard">' + "".join(result) + "</div>"


def draw_picture_of_key(key, width, sheet):
    if not is_key(key):  # Shift and the like, or a key without a function
        return f'<div class="key" style="--w:{width}"><header><b>{key}</b></header></div>'
    color, text, with_command, with_shift = sheet.on_key(key)
    dark_text = " dark" if color in LIGHT_COLORS else ""
    name = html.escape(key_name(key, sheet.system))
    sign = ' class="sign"' if key in PUNCT else ""
    lines = []
    for modifier, label in (("cmd", with_command), ("shift", with_shift)):
        if label:
            caps = modifier_caps({modifier}, sheet.system)
            lines.append(f'<p class="{modifier}">{caps}<span>{draw_on_key(label)}</span></p>')
    return (
        f'<div class="key" style="--w:{width}"><header class="{color or ""}{dark_text}">'
        f"<b{sign}>{name}</b><span>{draw_on_key(text)}</span></header>{''.join(lines)}</div>"
    )


def draw_legend(page, drawn, sheet):
    """explains what is on the page"""
    system = {"Mac": "macOS"}.get(sheet.system, sheet.system)
    last_page = len(sheet.data["page"])
    entries = []
    if "keyboard" in page:
        names = MODIFIERS[sheet.system]
        order = ("cmd", "alt", "shift", "ctrl") if system == "macOS" else ("cmd", "ctrl", "alt")
        caps = "".join(modifier_caps({name}, sheet.system) for name in order)
        text = "Command, Option, Shift and Control"
        if system != "macOS":
            text = "Command, Control and Option in Logic"
        if system == "Linux":
            text += f". {names['ctrl']} is the key with the logo"
        entries.append(f"{caps}{text}")
    if re.search(r'<kbd class="[^"]*\bpad\b', drawn):
        text = "number pad" if system == "macOS" else "number pad, with Num Lock on"
        entries.append(f'<kbd class="pad">5</kbd>{text}')
    if re.search(r'<kbd class="[^"]*\btaken\b', drawn):
        text = f"orange edge: {system} keeps this key for itself"
        if system == "Windows" and page is not sheet.data["page"][-1]:
            text += f", see page {last_page}"
        entries.append(f'<kbd class="taken">X</kbd>{text}')
    if "<em>*</em>" in drawn:
        entries.append("<em>*</em>in the piano roll")
    if 'class="new"' in drawn:
        entries.append('<b class="new">1.1</b>new in ReaPertino 1.1')
    if "⌦" in drawn:
        entries.append("<kbd>⌦</kbd>on a small keyboard: Fn Delete")
    if "From REAPER" in drawn and system != "Linux":
        where = "a Mac" if system == "macOS" else system
        entries.append(f"REAPER's own keys were checked on Linux, a few may differ on {where}.")
    if "keyboard" in page:
        entries.append(
            "The picture shows a US keyboard. On others, signs like [ ] \\ ; ' sit elsewhere."
        )
    return "<footer>" + "".join(f"<span>{entry}</span>" for entry in entries) + "</footer>"


def row_height(columns):
    """as high as the fullest column allows"""
    heights = [ROW]
    for column in columns:
        if any(box["texts"] for box in column):
            continue  # the browser says whether it fits
        rows = sum(len(box["rows"]) for box in column)
        free = BOTTOM - TOP - len(column) * HEAD - (len(column) - 1) * GAP
        heights.append(free / max(rows, 1))
    return min(heights)


def draw_page(number, page, sheet):
    with open(HERE + "/img/icon.svg", encoding="utf-8") as f:
        logo = re.sub(r'<rect width="512".*?/>', "", f.read())
    columns = sheet.boxes(page)
    drawn = "".join(
        '<div class="column">' + "".join(draw_box(box, sheet) for box in column) + "</div>"
        for column in columns
    )
    keyboard = draw_keyboard(sheet) if "keyboard" in page else ""
    height = ROW_BELOW_KEYBOARD if keyboard else row_height(columns)
    text_size = 10.13 if keyboard else page.get("text_size", TEXT_SIZE)
    key_size = KEY_TEXT_SIZE.get(text_size, 8.13)
    count = len(sheet.data["page"])
    kind = "page with_keyboard" if keyboard else "page"
    return f"""<div class="{kind}" style="--row:{height:.2f}px;--text:{text_size}px;--cap:{key_size}px">
<div class="bar">{logo}<strong>ReaPertino</strong>
<div class="lcd"><div><q>00</q>{number}.{count}<small>PAGE&nbsp; OF</small></div>
<div><h1>{page["title"]}</h1><h3>{draw_names(page["about"], sheet)}</h3></div></div>
<div class="which"><b>{sheet.look_name} for {sheet.system}</b>Keys as in Logic {sheet.logic}</div>
</div>{keyboard}<div class="columns">{drawn}</div>{draw_legend(page, keyboard + drawn, sheet)}</div>
"""


def draw(sheet):
    """the whole sheet as HTML"""
    pages = [draw_page(number, page, sheet) for number, page in enumerate(sheet.data["page"], 1)]
    return (
        f'<!doctype html><html lang="en"><meta charset="utf-8"><title>{sheet.title}</title>'
        f"<style>{STYLE.replace('SITE', 'file://' + HERE)}</style>"
        f"<body>{''.join(pages)}<script>{MEASURE}</script></body></html>"
    )


STYLE = """
@font-face{font-family:Inter;src:url("SITE/inter.woff2") format("woff2");font-weight:100 900}
@font-face{font-family:Signs;src:url("SITE/../fonts/Inter-Medium.ttf");font-weight:500}
@page{size:A4 landscape;margin:0}
*{box-sizing:border-box;margin:0;padding:0;font-style:normal;text-decoration:none}
html{-webkit-print-color-adjust:exact;print-color-adjust:exact}
body{font-family:Inter,Signs;width:1123px;background:#141415;color:#d9d9de}
.page{position:relative;width:1123px;height:793.6px;overflow:hidden;background:#141415;break-after:page}
.page:last-of-type{break-after:auto}
.bar{height:57px;background:#2b2b2d;border-bottom:1px solid #000;position:relative}
.bar>svg{position:absolute;left:30px;top:13px;width:28.7px;height:28.7px}
.bar strong{position:absolute;left:68px;top:16.5px;font-size:16px;line-height:20px;font-weight:600;color:#fff;letter-spacing:-.01em}
.lcd{position:absolute;left:50%;transform:translateX(-50%);top:7px;height:42px;padding:0 15px;border:1px solid #3a3a3e;border-radius:7px;background:#0c0c0d;display:flex;gap:18px;white-space:nowrap}
.lcd>div:first-child{font-size:20px;line-height:24px;font-weight:300;color:#e4eef8;padding-top:2.8px;letter-spacing:.02em;text-align:center;font-variant-numeric:tabular-nums}
.lcd q{quotes:none;color:#4b5058}
.lcd small{display:block;font-size:6.13px;line-height:7.4px;font-weight:600;letter-spacing:.06em;color:#7f8791;text-align:center}
.lcd h1{font-size:14px;line-height:17px;font-weight:600;color:#fff;margin-top:5px}
.lcd h3{font-size:8px;line-height:10px;font-weight:500;color:#7f8791;margin-top:2px;letter-spacing:.008em}
.which{position:absolute;right:31px;top:12px;text-align:right;font-size:8.8px;line-height:11px;font-weight:500;color:#a3a3aa}
.which b{display:block;font-size:12px;line-height:15px;font-weight:600;color:#fff;margin-bottom:3.5px;letter-spacing:.008em}
.columns{position:absolute;left:30px;right:31px;top:76px;display:flex;gap:18.8px}
.column{flex:1 1 0;min-width:0;display:flex;flex-direction:column;gap:11.2px}
section{border-radius:4px;overflow:hidden;background:#1c1c1e}
h2{height:18.5px;padding:0 6px 0 7px;display:flex;align-items:center;justify-content:space-between;gap:8px;font-size:9.86px;font-weight:600;color:#fff;white-space:nowrap;overflow:hidden}
h2.dark,header.dark{color:#1a1405}
.notes{flex:0 1 97px;min-width:0;height:14px;opacity:.5;fill:#fff}
h2.dark .notes{opacity:.38;fill:#000}
section>div{height:var(--row);padding:0 4px 0 7px;display:flex;align-items:center;justify-content:space-between;white-space:nowrap}
section>div:nth-of-type(even){background:#222225}
section>div>span{font-size:var(--text);font-weight:500}
s{display:flex;align-items:center;margin-left:6px}
s i,article i{font-size:8.13px;color:#8a8a92;padding:0 2.2px;position:relative;top:-.6px}
u{font-size:8.93px;font-weight:500;color:#e6e6ea;padding-left:3px}
i+u{padding-left:1px}
kbd{display:inline-flex;align-items:center;justify-content:center;min-width:14px;height:13.5px;padding:0 3.7px;margin-left:1.9px;border-radius:3px;background:#46464b;border-top:.6px solid #66666c;color:#fff;font:600 var(--cap)/1 Inter,Signs;white-space:nowrap}
kbd:first-child,i+kbd{margin-left:0}
kbd.mod,kbd.sign{background:#303034;border-top-color:#48484e;color:#c3c3ca;font-weight:500}
kbd.sign{font-size:9.33px;padding:0 1.5px}
kbd.sign,kbd.arrow{font-weight:700}
kbd.punctuation{font-size:11.2px;padding:0 2px}
kbd.arrow{font-size:9.33px;padding:0 1.5px}
kbd.pad,kbd.taken{border:1.2px solid #2fb45c;padding-top:.7px}
kbd.taken{border-color:#e8a420}
kbd.high{padding-top:2.4px}
em{color:#e8a420;font-weight:700}
b.new{display:inline-block;font-size:6.66px;line-height:10px;height:9.8px;font-weight:700;color:#04201b;background:#1cb096;border-radius:5px;padding:0 4px;margin-left:4px;vertical-align:.9px}
h2 b.new,header b.new{background:#fff;color:#111}
article{padding:6.5px 7px 5px;font-size:var(--text);font-weight:500;line-height:15.6px;color:#c9c9cf}
article p{margin-bottom:3.6px}
article b{color:#d9d9de;font-weight:600}
article kbd{height:12.2px;min-width:12.6px;padding:0 3.3px;vertical-align:middle;position:relative;top:-.8px;margin:0}
article span{white-space:nowrap}
article span kbd+kbd{margin-left:1.7px}
article kbd.punctuation{padding:0 2px}
footer{position:absolute;left:30px;right:31px;bottom:8px;display:flex;flex-wrap:wrap;gap:2px 27px;font-size:8.39px;font-weight:500;line-height:13px;color:#a3a3aa}
footer span{display:flex;align-items:center;white-space:nowrap}
footer kbd{min-width:12px;height:11.2px;font-size:7.46px;margin:0 1.6px 0 0;padding:0 3px;border-radius:2.6px}
footer kbd:first-child{margin-left:0}
footer kbd:last-of-type,footer b.new,footer em{margin-right:6px}
footer kbd.sign{font-size:7.46px}
footer b.new{margin-left:0}
.with_keyboard .columns{top:497px;gap:14.6px}
.with_keyboard footer{font-size:9.06px;bottom:11px;line-height:15.5px}
.keyboard{position:absolute;left:30px;top:72px;width:1066px}
.line{display:flex;height:94.1px}
.line:last-child{height:36px}
.key{flex:var(--w) 1 0;min-width:0;height:91px;margin-right:2.7px;border-radius:4px;background:#1c1c1e;overflow:hidden}
.line:last-child .key{height:36px}
header{height:36px;padding:3.4px 2px 0 4px;display:flex;gap:3.7px;color:#77777f}
header[class]:not([class=""]){color:#fff}
header b{font-size:14.13px;line-height:17px;font-weight:700}
header b.sign{font-size:16px}
header b.new{font-size:6.66px;line-height:8.8px;height:8.6px;padding:0 3.6px;vertical-align:.6px;margin-left:2.5px}
header span{font-size:8.66px;line-height:10px;font-weight:600;padding-top:.6px;letter-spacing:-.01em}
header em{color:inherit;font-weight:600}
header.dark{color:#1a1405!important}
.key p{display:flex;gap:2.9px;height:26px;padding:3.6px 2px 0 3px}
.key p.shift:nth-child(2){margin-top:0}
.key p span{font-size:8.53px;line-height:10px;font-weight:500;color:#e2e2e7;letter-spacing:-.022em}
.key p b.new{line-height:8.8px;height:8.6px;margin-left:2px}
.key kbd{height:10.4px;min-width:13px;padding:0 1.4px;font-size:7.46px;flex:none;border-radius:2.4px}
.key kbd.mod{min-width:17.4px}
.key .shift kbd{background:#4a3a14;border-top-color:#6d5722;color:#f3c969}
.orange{background:#e8a420}.yellow{background:#d9bd22}.green{background:#78be34}.grass{background:#2fb45c}
.teal{background:#1cb096}.cyan{background:#1fa3cc}.blue{background:#3e7ce8}.violet{background:#6f5fe0}
.purple{background:#a054d6}.pink{background:#d64696}.grey{background:#6c6c74}
"""

# Runs in the browser and writes into the page what does not fit
MEASURE = """
document.fonts.ready.then(() => {
  const trouble = [];
  const edge = (e) => e.getBoundingClientRect();
  const say = (page, text, element) => trouble.push(`page ${page}: ${text}: ${element.textContent}`);
  document.querySelectorAll('.page').forEach((page, i) => {
    const number = i + 1;
    const legend = edge(page.querySelector('footer'));
    if (legend.height > 0 && legend.bottom > edge(page).bottom) say(number, 'legend', page);
    for (const box of page.querySelectorAll('section')) {
      if (edge(box).bottom > legend.top - 4) say(number, 'box too long', box.querySelector('h2'));
      const head = box.querySelector('h2 span');
      if (edge(head).right > edge(box).right - 6) say(number, 'title too wide', head);
      for (const row of box.querySelectorAll(':scope > div')) {
        const [label, keys] = row.children;
        const text = document.createRange();
        text.selectNodeContents(label);
        if (edge(text).right > edge(keys).left - 3) say(number, 'row too wide', row);
        if (edge(keys).right > edge(row).right - 4) say(number, 'keys too wide', row);
      }
    }
    for (const key of page.querySelectorAll('.key')) {
      for (const part of key.querySelectorAll('header, p')) {
        const text = document.createRange();
        text.selectNodeContents(part);
        const room = edge(part);
        const used = edge(text);
        if (used.right > edge(key).right - 2) say(number, 'key too narrow', part);
        if (used.bottom > room.bottom + 1.5) say(number, 'key too low', part);
      }
    }
    for (const entry of page.querySelectorAll('footer span')) {
      if (edge(entry).right > edge(page).right - 20) say(number, 'legend too wide', entry);
    }
  });
  document.body.dataset.trouble = JSON.stringify(trouble);
});
"""


# ---------------- The browser ----------------


def browser():
    """the path of Chrome, None when there is none"""
    return next((path for path in map(shutil.which, BROWSERS) if path), None)


def run_browser(page, *arguments):
    """opens the HTML in a browser without a window and with an empty profile"""
    with tempfile.TemporaryDirectory(prefix="cheat-sheets-") as folder:
        source = folder + "/sheet.html"
        with open(source, "w", encoding="utf-8") as f:
            f.write(page)
        return subprocess.run(
            [browser(), "--headless", "--disable-gpu", f"--user-data-dir={folder}/profile"]
            + ["--no-first-run", "--allow-file-access-from-files", "--virtual-time-budget=10000"]
            + [*arguments, "file://" + source],
            check=True,
            capture_output=True,
            text=True,
            timeout=120,
        ).stdout


def measure(page):
    """[what does not fit], from the browser"""
    answer = re.search(r'data-trouble="(.*?)"', run_browser(page, "--dump-dom"))
    if not answer:
        raise Trouble("the browser did not measure the pages")
    return tomllib.loads("trouble = " + html.unescape(answer[1]))["trouble"]


def write(sheet):
    """makes the PDF. Returns its path and [what does not fit]: then the old PDF stays"""
    page = draw(sheet)
    trouble = [f"{sheet.name}, {line}" for line in measure(page)]
    if trouble:
        return None, trouble
    target = f"{FOLDER}/ReaPertino-Cheat-Sheet-{sheet.name}.pdf"
    run_browser(page, "--no-pdf-header-footer", "--print-to-pdf=" + target)
    return target, []


# ---------------- All of them ----------------


def sheets():
    with open(DATA, "rb") as f:
        data = tomllib.load(f)
    result = [Sheet(look, system, data) for look in LOOKS for system in SYSTEMS]
    rows = [row for sheet in result for section in sheet.rows.values() for row in section]
    known = {name for row in rows for name in (row["logic_function"], row["action"])}
    for name, table in data["keyboard"].items():
        unknown = [] if name == "from_reaper" else sorted(set(table) - known)
        if unknown:
            raise Trouble(f"[keyboard.{name}]: no command {unknown[0]!r} in mapping.tsv")
    return result


def main(arguments):
    folder = None
    if "--html" in arguments:
        at = arguments.index("--html")
        folder = arguments[at + 1]
        arguments = arguments[:at] + arguments[at + 2 :]
    chosen = [s for s in sheets() if not arguments or any(word in s.name for word in arguments)]
    if folder:
        for sheet in chosen:
            with open(f"{folder}/{sheet.name}.html", "w", encoding="utf-8") as f:
                f.write(draw(sheet))
        return
    if not browser():
        sys.exit("Google Chrome or Chromium is needed to make the PDFs")
    missing = []
    with ThreadPoolExecutor(BROWSERS_AT_ONCE) as pool:
        for target, trouble in pool.map(write, chosen):
            missing += trouble
            if target:
                print(os.path.relpath(target, ROOT))
    if missing:
        raise Trouble("\n".join(missing))


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except Trouble as trouble:
        sys.exit(str(trouble))
