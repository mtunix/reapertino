"""Puts our keys, menus, settings and start line into the files of the user, and takes them out
again.

There is a class for each kind of file: Keys, Menus, Settings and Startup. Each has

    put(old content, data)          -> (new content, record, notes)
    take(content now, record)       -> (content without our part, notes)
    difference(content now, record) -> what is no longer as we put it there, for status. Empty when
                                       only the user's part changed
    ids(record)                     -> the names of the entries that are ours

The record goes into manifest.json of the backup. It says what is ours and what it replaced. Its form
is known only here: all others keep it, hand it back and ask the class about it. Backups of earlier
versions hold the same records, so their form must not change.

take is only used when the file was changed after the installation, otherwise the old file comes back
as a whole. Taking the same record out twice does no harm.
"""

import re

from installer.names import HELPER, ID, SCRIPTS, Before, is_our_command
from installer.preferences import bit_rule
from installer.text import Ini, closed, eol, join, lines, section_name, sha

STAYS = "was changed after the installation and stays"
# About one of our bits. uninstall has nothing to say about it, installing again sets it back
SWITCHED = "was switched after the installation"


class Note:
    """Something the user should know about one entry of a file"""

    def __init__(self, entry, what, text, lost=False, value=None):
        self.entry = entry  # as in ids()
        self.what = what
        self.text = text
        self.lost = lost  # something of the user is now only in the backup
        self.value = value  # the command of a key that had to go

    def __str__(self):
        return f"{self.what} {self.text}"


# ---------------- Keys: reaper-kb.ini ----------------
# KEY flags code command section       a shortcut
# SCR flags section name ...           a script that REAPER knows
# ACT ...                              a custom action

KEY_SECTIONS = {
    "0": "arrange",
    "32060": "piano roll",
    "32061": "event list",
    "32062": "inline editor",
    "32063": "media explorer",
}

# Key code of a punctuation mark -> the marks on that key without and with Shift
PUNCTUATION = {
    186: ";:",
    187: "=+",
    188: ",<",
    189: "-_",
    190: ".>",
    191: "/?",
    192: "`~",
    219: "[{",
    220: "\\|",
    221: "]}",
    222: "'\"",
}
# In the flags of a key: a key code follows (1), Shift (4). Without the first one the letter itself
# follows
IS_KEY_CODE = 1
SHIFT = 4


def key_id(words):
    """ "flags code section" of a KEY line. REAPER writes punctuation in two ways, both get the same
    id"""
    flags, code, section = int(words[1]), int(words[2]), words[4]
    if flags & IS_KEY_CODE and code in PUNCTUATION:
        shifted = 1 if flags & SHIFT else 0
        code = ord(PUNCTUATION[code][shifted])
        flags &= ~(IS_KEY_CODE | SHIFT)
    return f"{flags} {code} {section}"


def kb_parse(line):
    """(kind, id, command) of a line of reaper-kb.ini: KEY with its command, SCR with None. (None,
    None, None) for others"""
    words = line.split(None, 5)
    if len(words) >= 5 and words[0] == "KEY" and words[1].isdigit() and words[2].isdigit():
        return "KEY", key_id(words), words[3]
    if len(words) >= 5 and words[0] == "SCR":
        return "SCR", words[2] + " " + words[3], None
    return None, None, None


def key_name(line):
    """the key as the comment behind a KEY line calls it, and where it works"""
    words = line.split()
    comment = re.search(r"#\s*[^:]*:\s*(.+?)\s*:", line)
    name = comment.group(1) if comment else f"key {words[1]}/{words[2]}"
    return f"{name} ({KEY_SECTIONS.get(words[4], words[4])})"


def key_entries(content):
    """{"KEY id" or "SCR id": command} of a key map"""
    parsed = map(kb_parse, lines(content))
    return {f"{kind} {name}": command for kind, name, command in parsed if kind}


def is_our_script(script_id):
    """script_id: "section name" of an SCR line"""
    return script_id.split()[1].startswith(ID)


class Keys:
    """record: {"mine": {entry: command}, "gone": [[entry, line of the user that we replaced]],
    "extra": [entry]}. extra: those of "mine" that are the user's own shortcuts. Older records may
    not have it"""

    @staticmethod
    def ids(record):
        return set(record["mine"])

    @staticmethod
    def of_project(records):
        """the entries that came from this project, without the user's own shortcuts to its
        scripts"""
        ours = {entry for record in records for entry in record["mine"]}
        return ours - {entry for record in records for entry in record.get("extra", [])}

    @staticmethod
    def has_put(record, note):
        """is the key that this note of take() is about one that we put there?"""
        return (note.entry, note.value) in record["mine"].items()

    @staticmethod
    def assumed_record(keymap):
        """for take() when no backup holds a record: ours are the entries of this key map"""
        return {"mine": key_entries(keymap), "gone": []}

    @staticmethod
    def put(old, data, own=b""):
        """own: shortcuts of the user to our scripts, as lines of a key map. They come along"""
        old_lines = lines(old or b"")
        line_end = eol(old_lines)
        new = [line.rstrip("\r\n") for line in lines(data + own) if line.strip()]
        mine = {}
        for line in new:
            kind, name, command = kb_parse(line)
            mine[kind + " " + name] = command
        kept = []
        gone = []
        notes = []
        for line in old_lines:
            kind, name, command = kb_parse(line)
            entry = f"{kind} {name}"
            if not kind or entry not in mine:
                kept.append(line)
                continue
            gone.append([entry, line.rstrip("\r\n")])
            if kind == "KEY" and command != mine[entry]:
                what = f"your key {key_name(line)} -> {command}"
                notes.append(Note(entry, what, "is replaced (kept in the backup)"))
        content = join(closed(kept) + [line + line_end for line in new])
        extra = [f"KEY {kb_parse(line)[1]}" for line in lines(own)]
        return content, {"mine": mine, "gone": gone, "extra": extra}, notes

    @staticmethod
    def take(current, record):
        mine = record["mine"]
        old_commands = {}
        for entry, line in record["gone"]:
            old_commands.setdefault(entry, []).append(kb_parse(line)[2])

        now = lines(current)
        line_end = eol(now)
        kept = []
        notes = []
        for line in now:
            kind, name, command = kb_parse(line)
            entry = f"{kind} {name}"
            if kind == "SCR" and (entry in mine or is_our_script(name)):
                continue
            if kind == "KEY":
                if command == mine.get(entry, ""):
                    continue
                what = f"key {key_name(line)} -> {command}"
                if is_our_command(command):
                    text = "goes, because its script goes"
                    notes.append(Note(entry, "your " + what, text, value=command))
                    continue
                if entry in mine and command not in old_commands.get(entry, []):
                    notes.append(Note(entry, what, STAYS, lost=entry in old_commands))
            if line.startswith("ACT") and any("_" + prefix in line for prefix in ID):
                what = "your custom action " + " ".join(line.split('"')[3:4])
                text = "uses a script of this project and will no longer work"
                notes.append(Note("ACT " + line, what, text))
            kept.append(line)

        there = key_entries(join(kept))
        back = [line + line_end for entry, line in record["gone"] if entry not in there]
        if back:
            closed(kept)
        return join(kept + back), notes

    @staticmethod
    def difference(current, record):
        present = key_entries(current)
        # "-": not there. The command of a script is None
        count = sum(present.get(entry, "-") != command for entry, command in record["mine"].items())
        return f"{count} entries were changed or removed" if count else ""


# ---------------- Menus and toolbars: reaper-menu.ini ----------------


class Menus:
    """Each section of the file is one menu or toolbar. record: {"mine": [[name, text]], "gone":
    [[name, text]]}"""

    @staticmethod
    def ids(record):
        return {name.lower() for name, _ in record["mine"]}

    @staticmethod
    def texts(record):
        """({name: our text}, {name: text of the user that we replaced}), names in small letters"""
        mine = {name.lower(): text for name, text in record["mine"]}
        gone = {name.lower(): text for name, text in record["gone"]}
        return mine, gone

    @staticmethod
    def assumed_record(sections):
        """for take() when no backup holds a record: ours are these sections, as split() returns
        them"""
        return {"mine": [[name, "".join(menu)] for name, menu in sections if name], "gone": []}

    @staticmethod
    def split(content):
        """[[name, lines]] of each section, header included. What stands before the first one has
        the name None"""
        sections = [[None, []]]
        for line in lines(content or b""):
            name = section_name(line)
            if name is not None:
                sections.append([name, []])
            sections[-1][1].append(line)
        return sections

    @staticmethod
    def _filled(some_lines):
        return [line.strip() for line in some_lines if line.strip()]

    @staticmethod
    def mark(some_lines):
        """a short checksum, for OLD_MENUS in install.py"""
        return sha("\n".join(Menus._filled(some_lines)).encode("latin-1"))[:16]

    @staticmethod
    def same(some_lines, others):
        return Menus._filled(some_lines) == Menus._filled(others)

    @staticmethod
    def word(name):
        """what a message calls it"""
        kind = "toolbar" if "toolbar" in name.lower() else "menu"
        return f'{kind} "{name}"'

    @staticmethod
    def things(some_lines):
        """what is in it, in any order"""
        found = set()
        for line in some_lines:
            key, equals, value = line.partition("=")
            if equals and key.strip() != "default":
                found.add((re.sub(r"\d+", "", key), value.strip()))
        return found

    @staticmethod
    def put(old, data):
        new = [(name, menu) for name, menu in Menus.split(data) if name]
        new_names = {name.lower() for name, _ in new}
        line_end = eol(lines(old or data))
        result = []
        gone = []
        notes = []
        for name, menu in Menus.split(old):
            if not name or name.lower() not in new_names:
                result += menu
                continue
            gone.append([name, "".join(menu)])
            what = f'your toolbar or menu "{name}"'
            notes.append(Note(name.lower(), what, "is replaced (kept in the backup)"))
        closed(result)
        for _, menu in new:
            if result and result[-1].strip():
                result.append(line_end)
            result += [line.rstrip("\r\n") + line_end for line in menu]
        mine = [[name, "".join(menu)] for name, menu in new]
        return join(result), {"mine": mine, "gone": gone}, notes

    @staticmethod
    def take(current, record):
        mine, gone = Menus.texts(record)
        result = []
        notes = []
        seen = set()
        for name, menu in Menus.split(current):
            key = name and name.lower()
            if key in mine:
                if Menus.same(menu, mine[key].splitlines()):
                    if key in gone and key not in seen:
                        result += lines(gone[key].encode("latin-1"))
                    seen.add(key)
                    continue
                seen.add(key)
                if key not in gone or not Menus.same(menu, gone[key].splitlines()):
                    notes.append(Note(key, Menus.word(name), STAYS, lost=key in gone))
            result += menu
        for name, text in record["gone"]:
            if name.lower() in seen:
                continue
            closed(result)
            if result and result[-1].strip():
                result.append(eol(result))
            result += lines(text.encode("latin-1"))
            notes.append(Note(name.lower(), Menus.word(name), "was missing, your old one is back"))
        return join(result), notes

    @staticmethod
    def difference(current, record):
        present = {name.lower(): menu for name, menu in Menus.split(current) if name}
        changed = [
            name
            for name, ours in record["mine"]
            if not Menus.same(present.get(name.lower(), []), ours.splitlines())
        ]
        return f"changed: {', '.join(changed)}" if changed else ""


# ---------------- Settings: reaper.ini and reaper-mouse.ini ----------------

# In custommenu: the toolbar below the control bar is shown
TOOLBAR_IS_SHOWN = 8


def is_number(text):
    return re.fullmatch(r"\d+", text or "") is not None


def is_signed_number(text):
    return re.fullmatch(r"-?\d+", text or "") is not None


# A lane of the piano roll that is this low is closed, see HIGHEST_CLOSED_LANE in
# scripts/reapertino_core_notes.lua
HIGHEST_CLOSED_LANE = 20

# REAPER writes this into reaper-mouse.ini at its first start, so it is nobody's own mouse action:
# [(section, key, value)]
WRITTEN_BY_REAPER = [("MM_CTX_MIDI_NOTE_CLK", "mm_4", "2 m")]


def same_setting(key, value, other):
    """do these two values of a key mean the same? REAPER writes two of ours in a form of its own,
    although nobody changed them: the mouse action 0 (nothing) becomes "0 m", and the closed lane of
    the piano roll "0 -1 0" gets the height 9 when the piano roll was open once"""
    return _in_one_form(key, value) == _in_one_form(key, other)


def _in_one_form(key, value):
    if value is None:
        return None
    if key.startswith("mm_") and value.strip() == "0":
        return "0 m"
    height, space, rest = value.partition(" ")
    if key == "lane0" and is_number(height) and int(height) <= HIGHEST_CLOSED_LANE:
        return "0" + space + rest
    return value


class Settings:
    """data: [[section, key, value, how]], see preferences.py. record: a list of [section, key, our
    value, value before or None, the bits we turned on, whether the section was there]. When we
    turned bits off, they follow as a seventh value"""

    @staticmethod
    def ids(record):
        return {f"{section}/{key}" for section, key, *_ in record}

    @staticmethod
    def title(section, key):
        """what a message calls it"""
        return key if section == "reaper" else f"[{section}] {key}"

    @staticmethod
    def replaced(record):
        """[(entry, "name=value of the user -> ours")] of the values that the user had chosen and
        that we replaced. Without the theme: that one is meant to be another"""
        result = []
        for section, key, ours, before, bits_on, _, *bits_off in record:
            if not (before or "").strip() or key == "lastthemefn5":
                continue
            if same_setting(key, before.strip(), ours):
                continue
            if (section, key, before.strip()) in WRITTEN_BY_REAPER:
                continue
            # switching single bits is no replacement
            if bits_on or bits_off:
                continue
            change = f"{Settings.title(section, key)}={before} -> {ours}"
            result.append((f"{section}/{key}", change))
        return result

    @staticmethod
    def put(old, data):
        ini = Ini(old)
        record = []
        for section, key, value, how in data:
            before = ini.get(section, key)
            ours = str(value)
            bits_on = bits_off = 0
            rule = bit_rule(how)
            if rule:
                factory_value, unwanted = rule
                base = factory_value
                if before is not None and is_signed_number(before.strip()):
                    base = int(before)
                bits_on = value
                bits_off = base & unwanted
                ours = str((base | bits_on) & ~bits_off)
            if how == "new" and (before or "").strip():
                ours = before
            had_section = ini.section(section) is not None
            ini.set(section, key, ours)
            entry = [section, key, ours, before, bits_on, had_section]
            if bits_off:
                entry.append(bits_off)
            record.append(entry)
        return ini.bytes(), record, []

    @staticmethod
    def take(current, record):
        ini = Ini(current)
        notes = []
        for section, key, ours, before, bits_on, _, *rest in record:
            bits_off = sum(rest)
            entry = f"{section}/{key}"
            name = Settings.title(section, key)
            now = ini.get(section, key)
            if key == "custommenu" and Settings._our_toolbar_is_shown(now, before):
                # that toolbar is gone now
                now = str(int(now) & ~TOOLBAR_IS_SHOWN)
                ini.set(section, key, now)
                ours = str(int(ours) & ~TOOLBAR_IS_SHOWN)
            if now == before:
                continue
            if now is None:
                ini.set(section, key, before)
                notes.append(Note(entry, name, f"was missing, your old value {before} is back"))
            elif same_setting(key, now, ours):
                ini.set(section, key, before)
            elif (bits_on or bits_off) and is_signed_number(now):
                ini.set(section, key, Settings._bits_back(now, before, bits_on, bits_off))
                if (int(now) ^ int(ours)) & (bits_on | bits_off):
                    notes.append(Note(entry, f"{name}={now}", SWITCHED))
            else:
                text = STAYS if before is None else f"{STAYS} (yours before it: {before})"
                notes.append(Note(entry, f"{name}={now}", text, lost=before is not None))
        for section in {
            section for section, _, _, _, _, had_section, *_ in record if not had_section
        }:
            ini.drop_empty(section)
        return ini.bytes(), notes

    @staticmethod
    def take_mistaken(current, record, corrected):
        """Up to 1.0.7 a value of ours that REAPER had written in its own form, see same_setting(),
        was taken for one of the user, so an update recorded it as the value before. record: of an
        installation before that update, it still has the real one.

        Returns (content with the real values, ["name=mistaken value"]). corrected: a set that
        collects the sections where that happened, the same one for all records of a file"""
        ini = Ini(current)
        mistaken = []
        for section, key, ours, before, *_ in record:
            now = ini.get(section, key)
            if now not in (None, ours, before) and same_setting(key, now, ours):
                ini.set(section, key, before)
                corrected.add(section)
                mistaken.append(f"{Settings.title(section, key)}={now}")
        for section, _, _, _, _, had_section, *_ in record:
            if not had_section and section in corrected:
                ini.drop_empty(section)
        return ini.bytes(), mistaken

    @staticmethod
    def difference(current, record):
        ini = Ini(current)
        changed = []
        for section, key, ours, *_ in record:
            value = ini.get(section, key)
            if not same_setting(key, value, ours):
                changed.append(f"{key}={value} (installed: {ours})")
        return ", ".join(changed)

    @staticmethod
    def _our_toolbar_is_shown(now, before):
        shown_now = is_number(now) and int(now) & TOOLBAR_IS_SHOWN
        shown_before = is_number(before) and int(before) & TOOLBAR_IS_SHOWN
        return shown_now and not shown_before

    @staticmethod
    def _bits_back(now, before, bits_on, bits_off):
        """only our bits go back to what they were, all others stay as they are now"""
        bits_before = int(before) if is_signed_number((before or "").strip()) else 0
        return str(int(now) & ~(bits_on & ~bits_before) | bits_off)


# ---------------- The start line: Scripts/__startup.lua ----------------

BEGIN = '-- BEGIN ReaPertino (added by install.py, "install.py uninstall" removes it)'
END = "-- END ReaPertino"
BEGIN_OF_ANY_VERSION = "-- BEGIN ReaPertino"
OLD_BEGIN = "-- BEGIN Logic look"
OLD_END = "-- END Logic look"


def start_line(script):
    return f'pcall(function() dofile(reaper.GetResourcePath() .. "/{script}") end);'


CALL = start_line(SCRIPTS + "/" + HELPER)
OLD_CALL = start_line(Before.SCRIPTS + "/" + Before.HELPER)

# The mark that some editors put at the beginning of a UTF-8 file, seen through latin-1
BOM = "\xef\xbb\xbf"


def cut_bom(some_lines):
    """takes the mark out of the first line and returns it, or an empty text"""
    if some_lines and some_lines[0].startswith(BOM):
        some_lines[0] = some_lines[0][len(BOM) :]
        return BOM
    return ""


class Startup:
    """The block stands at the top: a file may end with "return" in many ways, and nothing may
    follow that. record: {}, the block looks the same everywhere"""

    @staticmethod
    def ids(record):
        return {"block"}

    @staticmethod
    def put(old, data):
        rest, notes = Startup.cut(lines(old or b""))
        line_end = eol(rest)
        bom = cut_bom(rest)
        # a line like #!/usr/bin/lua has to stay the first one
        first = rest[:1] if rest and rest[0].startswith("#") else []
        rest = rest[len(first) :]
        block = [BEGIN + line_end, CALL + line_end, END + line_end]
        return join([bom] + closed(first) + block + rest), {}, notes

    @staticmethod
    def take(current, record):
        rest, notes = Startup.cut(lines(current))
        return join(rest), notes

    @staticmethod
    def difference(current, record):
        is_there = BEGIN.encode() in current or OLD_BEGIN.encode() in current
        return "" if is_there else "the start block is gone"

    @staticmethod
    def cut(some_lines):
        """takes out exactly our three lines, wherever they are; everything else stays"""
        some_lines = some_lines[:]
        bom = cut_bom(some_lines)
        result = []
        notes = []
        lines_of_user_inside = []
        inside = saw_begin = saw_end = False
        for line in some_lines:
            words = line.strip()
            if words.startswith((BEGIN_OF_ANY_VERSION, OLD_BEGIN)):
                inside = saw_begin = True
                continue
            if words.startswith((END, OLD_END)):
                inside = False
                saw_end = True
                continue
            if CALL in line or OLD_CALL in line:
                line = line.replace(CALL, "").replace(OLD_CALL, "")
                if not line.strip(" \t\r\n-"):
                    continue
            elif inside and (HELPER in line or Before.HELPER in line):
                notes.append(Note("call", "your changed start line", "goes: " + words))
                continue
            if inside and line.strip():
                lines_of_user_inside.append(line.strip())
            result.append(line)
        if saw_begin != saw_end:
            missing = "END" if saw_begin else "BEGIN"
            text = "was missing. All other lines stay, please look at the file"
            notes.append(Note("marks", f"the {missing} line of the start block", text))
        elif lines_of_user_inside:
            text = "stay in the file: " + " | ".join(lines_of_user_inside)[:300]
            notes.append(Note("inner", "your lines inside the start block", text))
        if bom:
            result[:1] = [bom + (result[0] if result else "")]
        return result, notes


KINDS = {"keys": Keys, "menus": Menus, "settings": Settings, "startup": Startup}
