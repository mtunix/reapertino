#!/usr/bin/env python3
"""Installs ReaPertino, a theme with keys and panels in the style of Logic Pro, into REAPER, and takes it out again.

  python3 install.py install [--variant classic|dark13] [--dry-run]      (first time: classic; later: the variant that is installed)
  python3 install.py status
  python3 install.py uninstall [--dry-run]

Options: --resource DIR   REAPER's resource folder (default: ~/.config/REAPER, on macOS ~/Library/Application Support/REAPER, on Windows %APPDATA%\\REAPER)
         --no-mouse       leave the mouse as it is       --no-startup  do not start the helpers (control bar, track icons) with REAPER
         --no-keys        leave the keyboard as it is    --wait        wait until no REAPER uses the folder
         --without-backup (uninstall only) for a lost or damaged backup: takes out what belongs to this project, and sets the
                          preferences that still have its values to REAPER's defaults. Your older settings cannot come back then.
         Installing again keeps the variant and what was left out before; --keys, --mouse and --startup add those parts again.

Close REAPER first: it rewrites its files when it quits.

How it works: the new content of every file is worked out first, then the old files go into one dated folder under
"ReaPertino-Backups" together with manifest.json, then the files are swapped in one by one. uninstall gives back the old bytes. A file
that REAPER or you changed since the installation keeps its changes, only the entries of this project leave it. After an interruption
(power cut, full disk) simply run install or uninstall again. Installing again, or the other variant, replaces the installation.
"""

import argparse, contextlib, datetime, errno, functools, hashlib, io, json, os, re, shutil, subprocess, sys, tempfile, time, traceback, zipfile

try:
    import fcntl
# Windows
except ImportError:
    fcntl = None
HERE = os.path.dirname(os.path.abspath(__file__))
VARIANTS = {"classic": "ReaPertinoClassic", "dark13": "ReaPertinoDark13"}
# same file names, both go to Data/toolbar_icons
ICONS = {"classic": "dist/toolbar_icons", "dark13": "dist/toolbar_icons-dark13"}
# with our keys; without them REAPER does not know our scripts
MENUS = {True: "dist/reaper-menu.ini", False: "dist/reaper-menu-nokeys.ini"}
# pictures and colours of the inspector and library, go next to the scripts
PANELS = {"classic": "dist/panels", "dark13": "dist/panels-dark13"}
# parts that can be left out with --no-...
OPTIONS = {"keys": "keys", "mouse": "mouse actions", "startup": "start script"}
# under dist/ here, under Data/ there: for REAPER's own icon window
PICTURES = "track_icons/ReaPertino"
SCRIPTS = "Scripts/ReaPertino"
STARTUP = "Scripts/__startup.lua"
HELPER = "reapertino_control_bar_state.lua"
BACKUPS = "ReaPertino-Backups"


# Until 2026-12-26 this project had no name of its own. Its files, scripts and settings from that
# time are found, replaced and taken over
class Before:
    VARIANTS = ("LogicClassic", "LogicDark13")
    PICTURES = "track_icons/Logic"
    SCRIPTS = "Scripts/Logic Pro"
    HELPER = "logic_control_bar_state.lua"
    BACKUPS = "LogicPro-Backups"
    TMP = ".logic-tmp"
    DATA = ("Data/LogicLibrary", "Data/LogicSmartControls")


# of the user: favourites, folders, patterns; own pages of Smart Controls
DATA = ("Data/ReaPertino", "Data/ReaPertinoSmartControls")
ID = ("RSREAPERTINO", "RSLOGIC")
FILE = ("reapertino_", "logic_")


def renamed(t):
    """names of that time in a text of the user -> the names of today"""
    return re.sub(
        r"\blogic_(?=\w+\.(?:lua|png)\b)",
        FILE[0],
        re.sub(r"\b_RSLOGIC_(?=\w)", "_" + ID[0] + "_", t),
    )


# scripts of the control bar and the menus: registered without our keys too
ALWAYS = "ICONS_|INSPECTOR |LIBRARY |SMART |STEPS |FLEX |LISTS|LOOPS |NEW_TRACKS |AUTOMATION_VIEW |REPLACE |TUNER |FREEZE_|TOOL_POINTER |WAVEFORM_ZOOM |LCD_|TIMEBASE_|MENU_|MARKER_LIST |PROJECT_BAY |PLAY_ONLY |STOP |RECORD |REWIND |FORWARD "

# Preferences written to the section [reaper] of reaper.ini: (key, value, how, what for).
# A key of another section is written as '[section]key'. 'bits5-1': 5 is REAPER's own value, bit 1 goes.
# how: 'set' replaces the value, 'new' only when there is none yet, 'bits' only switches these bits
# on and leaves the others alone.
PREFS = [
    ("transflags", 3, "bits", 'transport: no playrate control (1), no "Stopped" text (2)'),
    ("transport_vis", 1, "set", "transport is shown"),
    ("transport_dock", 1, "set", "transport is part of the main window"),
    ("transport_dock_pos", 3, "set", "... at its top, as Logic's control bar"),
    ("projtimemode", 6, "set", "ruler in bars (new projects)"),
    ("projtimemode2", 2, "set", "control bar shows bars and beats (new projects)"),
    (
        "custommenu",
        0,
        "bits5-8",
        "the toolbar below the control bar is hidden, the button Toolbar shows it",
    ),
    ("toolbar:header", 0, "set", "main toolbar without header"),
    ("labelitems2", 1031, "set", "region name on top of the region"),
    ("itemlabel_hideheight", 14, "set", "... also on low tracks"),
    (
        "peaksedges",
        0,
        "bits7-8",
        "... without a field behind it (8): on the light title band of a selected region that would be a dark box",
    ),
    (
        "tinttcp",
        1832,
        "set",
        "regions and waveforms take the colour of the track, the region or the take, track names have no field of their own",
    ),
    ("itemicons", 4181, "set", "fewer buttons on regions"),
    ("trackitemgap", 0, "set", "regions fill the whole track height"),
    ("griddot", 0, "set", "solid grid lines"),
    ("gridinbg", 1, "set", "grid lines also run over the regions, under notes and waveforms"),
    ("leftpanewid", 408, "set", "width of the track headers"),
    ("defvzoom", 2, "set", "track height of new projects"),
    ("toppane", 50, "set", "height of the ruler"),
    (
        "rulerlayout",
        133408,
        "bits",
        "lines of markers and regions stay in the ruler (32), named regions (256) and markers (131072) show no number, no empty row for tempo changes (2048)",
    ),
    ("zoomshowarm", 0, "set", "a record enabled track keeps its height"),
    (
        "midivu",
        3,
        "bits",
        "no MIDI activity in the track meters: it cuts a step into the level line",
    ),
    (
        "help",
        65536,
        "set",
        'no text under the track headers: neither "Bass [items] 3 [FX] 2" nor "Marquee select items" (65536)',
    ),
    ("loopnewitems", 32, "set", "new regions do not repeat by themselves, key L does that"),
    ("promptendrec", 0, "set", "no question after recording"),
    ("scrubmode", 0, "set", "no scrub sound when a key moves the playhead"),
    ("undomask", 0, "set", "selecting something is no undo step"),
    ("stopprojlen", 0, "set", "playing goes on behind the last region"),
    ("itemclickmovecurs", 8, "bits3", "the playhead stays when something is pasted"),
    ("screenset_autosave", 1, "set", "screensets remember their changes"),
    (
        "[reaper_sexplorer]docked",
        1,
        "new",
        "the Media Explorer opens at the right, like Logic's browsers ...",
    ),
    ("[REAPERdockpref]explorer", "0.50000000 2", "new", "... in docker 2"),
    ("[regmgr]dock", 1, "new", "the list of markers and regions too"),
    ("[REAPERdockpref]regmgr", "0.50000000 2", "new", "... in docker 2"),
    ("[regmgr]flags", 65, "new", "... and it shows the markers, not only the regions"),
    (
        "mixrowflags",
        5,
        "bits48",
        "new projects: the mixer always has one row (1), Stereo Out stands at its right end (4)",
    ),
    (
        "vumaxvol",
        18,
        "set",
        "the meters go up to +18 dB: in the mixer the part above 0 dB holds the peak field and the space below it",
    ),
    ("dockermode1", 1, "set", "docker 1 stands at the left: the inspector"),
    ("dockermode2", 3, "set", "docker 2 stands at the right: the library"),
    (
        "midieditor",
        0,
        "bits198273-1152",
        "piano roll: only the selected region is shown and can be edited, the others do not pile up",
    ),
    ("midioctoffs", 0, "set", "middle C is C3, as in Logic"),
    ("[midiedit]uselastlen", 1, "set", "new notes are as long as the last one"),
    ("[midiedit]dock", 1, "new", "the piano roll opens at the bottom, where the mixer is"),
    (
        "[midiedit]lastvelhand",
        0,
        "new",
        "dragging a note by its middle moves it instead of changing its velocity",
    ),
    (
        "[midiedit]lane0",
        "0 -1 0",
        "set",
        "the piano roll opens without the velocity lane, the button MIDI Draw or key A shows it ...",
    ),
    ("[midiedit]numlanes", 1, "set", "... one lane"),
    (
        "[midiedit]shownotenames",
        4,
        "bits",
        "the velocity lane shows how long the notes are, as in Logic",
    ),
    (
        "[midiedit]snapflags",
        1,
        "set",
        "a dragged note lands on the grid with its start; REAPER also snaps its end (1 = off)",
    ),
    ("[midiedit]lastspac", "0.25000000", "new", "grid of the piano roll: 1/16"),
    ("dock_mini_tab_size", 2000, "set", "a docker with a single window has no tab strip"),
    ("dockheight_l", 235, "new", "width of the inspector"),
    ("dockheight_r", 300, "new", "width of the library"),
]


def place(k):
    m = re.fullmatch(r"\[(.+?)\](.+)", k)
    return [m[1], m[2]] if m else ["reaper", k]


# The mixer theme needs these factory values; status warns when they differ.
EXPECTED = {"vuminvol": -62, "sliderminv": -72, "slidermaxv": 12, "slidershex": -1}


class Stop(Exception):
    """a problem that the user has to solve"""


class Changed(Exception):
    """a file changed on the disk after it was read"""


def sha(b):
    return None if b is None else hashlib.sha256(b).hexdigest()


# ---- text helpers. Files are handled as bytes seen through latin-1, so every byte, line end and encoding survives ----
def lines(b):
    return re.findall(r"[^\r\n]*(?:\r\n|\n|\r)|[^\r\n]+$", b.decode("latin-1"))


def join(l):
    return "".join(l).encode("latin-1")


def eol(l):
    return "\r\n" if sum(x.endswith("\r\n") for x in l) * 2 > len(l) else "\n"


def closed(l):
    """the last line gets its line end, so that something can follow"""
    if l and not l[-1].endswith(("\n", "\r")):
        l[-1] += eol(l)
    return l


class Ini:
    def __init__(s, b):
        s.l = lines(b or b"")

    def section(s, name):
        """(first line after the header, end) or None"""
        a = None
        for i, x in enumerate(s.l):
            t = x.strip()
            if t.startswith("[") and t.endswith("]"):
                if a is not None:
                    return a, i
                if t[1:-1].lower() == name.lower():
                    a = i + 1
        return None if a is None else (a, len(s.l))

    def find(s, sec, key):
        r = s.section(sec)
        for i in range(*(r or (0, 0))):
            if "=" in s.l[i] and s.l[i].split("=", 1)[0].strip().lower() == key.lower():
                return i

    def get(s, sec, key):
        i = s.find(sec, key)
        return None if i is None else s.l[i].split("=", 1)[1].rstrip("\r\n")

    def set(s, sec, key, val):
        i = s.find(sec, key)
        e = eol(s.l)
        if val is None:
            if i is not None:
                del s.l[i]
            return
        if i is not None:
            old = s.l[i]
            s.l[i] = old.split("=", 1)[0] + "=" + val + old[len(old.rstrip("\r\n")) :]
            return
        r = s.section(sec)
        if not r:
            closed(s.l)
            s.l += [f"[{sec}]{e}", f"{key}={val}{e}"]
            return
        j = r[1]
        while j > r[0] and not s.l[j - 1].strip():
            j -= 1
        if j == len(s.l):
            closed(s.l)
        s.l.insert(j, f"{key}={val}{e}")

    def drop_empty(s, sec):
        r = s.section(sec)
        if r and not any(x.strip() for x in s.l[r[0] : r[1]]):
            del s.l[r[0] - 1 : r[1]]

    def bytes(s):
        return join(s.l)


# ---- merging. Each kind has put(old bytes, data) -> (new bytes, record, notes) and take(current
# bytes, record) -> (bytes, notes).
# take is only used when the file was changed after the installation; the record says what is ours
# and what it replaced. Taking the same
# record out twice does no harm. ids(record) names the entries that are ours.
class Note:
    """entry: what it is about; lost: something of the user is now only in the backup"""

    def __init__(s, entry, what, text, lost=False, value=None):
        s.entry, s.what, s.text, s.lost, s.value = entry, what, text, lost, value

    def __str__(s):
        return f"{s.what} {s.text}"


STAYS = "was changed after the installation and stays"
# one of our bits; uninstall has nothing to say about it, installing again sets it back
SWITCHED = "was switched after the installation"
SECT = {
    "0": "arrange",
    "32060": "piano roll",
    "32061": "event list",
    "32062": "inline editor",
    "32063": "media explorer",
}
SHIFTED = dict(
    zip((186, 187, 188, 189, 190, 191, 192, 219, 220, 221, 222), zip(";=,-./`[\\]'", ':+<_>?~{|}"'))
)


def key_id(p):
    """KEY flags code command section -> (flags, code, section); REAPER writes punctuation in two ways"""
    f, c, s = int(p[1]), int(p[2]), p[4]
    if f & 1 and c in SHIFTED:
        f, c = f & ~5, ord(SHIFTED[c][f >> 2 & 1])
    return f"{f} {c} {s}"


def kb_parse(x):
    p = x.split(None, 5)
    if len(p) >= 5 and p[0] == "KEY" and p[1].isdigit() and p[2].isdigit():
        return "KEY", key_id(p), p[3]
    if len(p) >= 5 and p[0] == "SCR":
        return "SCR", p[2] + " " + p[3], None
    return None, None, None


def key_name(x):
    m = re.search(r"#\s*[^:]*:\s*(.+?)\s*:", x)
    p = x.split()
    return (m.group(1) if m else f"key {p[1]}/{p[2]}") + f" ({SECT.get(p[4], p[4])})"


ours = lambda c: bool(c) and c.startswith(tuple("_" + x for x in ID))


class Keys:
    @staticmethod
    def ids(rec):
        return set(rec["mine"])

    @staticmethod
    def put(old, data):
        L = lines(old or b"")
        e = eol(L)
        new = [x.rstrip("\r\n") for x in lines(data) if x.strip()]
        mine = {}
        notes = []
        for x in new:
            k, i, c = kb_parse(x)
            mine[k + " " + i] = c
        gone = []
        keep = []
        for x in L:
            k, i, c = kb_parse(x)
            if k and k + " " + i in mine:
                gone.append([k + " " + i, x.rstrip("\r\n")])
                if k == "KEY" and c != mine[k + " " + i]:
                    notes.append(
                        Note(
                            k + " " + i,
                            f"your key {key_name(x)} -> {c}",
                            "is replaced (kept in the backup)",
                        )
                    )
            else:
                keep.append(x)
        return join(closed(keep) + [x + e for x in new]), {"mine": mine, "gone": gone}, notes

    @staticmethod
    def take(cur, rec):
        L = lines(cur)
        e = eol(L)
        out = []
        notes = []
        old = {}
        for n, x in rec["gone"]:
            old.setdefault(n, []).append(kb_parse(x)[2])
        for x in L:
            k, i, c = kb_parse(x)
            n = f"{k} {i}"
            if k == "SCR" and (n in rec["mine"] or i.split()[1].startswith(ID)):
                continue
            if k == "KEY":
                if c == rec["mine"].get(n, ""):
                    continue
                if ours(c):
                    notes.append(
                        Note(
                            n,
                            f"your key {key_name(x)} -> {c}",
                            "goes, because its script goes",
                            value=c,
                        )
                    )
                    continue
                if n in rec["mine"] and c not in old.get(n, []):
                    notes.append(Note(n, f"key {key_name(x)} -> {c}", STAYS, n in old))
            if x.startswith("ACT") and any("_" + n in x for n in ID):
                notes.append(
                    Note(
                        "ACT " + x,
                        "your custom action " + " ".join(x.split('"')[3:4]),
                        "uses a script of this project and will no longer work",
                    )
                )
            out.append(x)
        have = {f"{k} {i}" for k, i, _ in map(kb_parse, out) if k}
        back = [x + e for n, x in rec["gone"] if n not in have]
        return join(closed(out) + back) if back else join(out), notes


class Menus:
    @staticmethod
    def ids(rec):
        return {n.lower() for n, _ in rec["mine"]}

    @staticmethod
    def split(b):
        """[(name or None, lines)]"""
        o = [[None, []]]
        for x in lines(b or b""):
            t = x.strip()
            if t.startswith("[") and t.endswith("]"):
                o.append([t[1:-1], []])
            o[-1][1].append(x)
        return o

    @staticmethod
    def mark(l):
        return sha("\n".join(x.strip() for x in l if x.strip()).encode("latin-1"))[:16]

    @staticmethod
    def same(a, b):
        f = lambda l: [x.strip() for x in l if x.strip()]
        return f(a) == f(b)

    @staticmethod
    def word(n):
        return ("toolbar" if "toolbar" in n.lower() else "menu") + f' "{n}"'

    @staticmethod
    # what is in it, in any order
    def things(l):
        return {
            (re.sub(r"\d+", "", k), v.strip())
            for k, v in (x.split("=", 1) for x in l if "=" in x)
            if k.strip() != "default"
        }

    @staticmethod
    def put(old, data):
        S = Menus.split(old)
        new = [x for x in Menus.split(data) if x[0]]
        e = eol(lines(old or data))
        names = {x[0].lower() for x in new}
        notes = []
        gone = [[n, "".join(l)] for n, l in S if n and n.lower() in names]
        for n, l in gone:
            notes.append(
                Note(n.lower(), f'your toolbar or menu "{n}"', "is replaced (kept in the backup)")
            )
        keep = [l for n, l in S if not n or n.lower() not in names]
        flat = closed([x for l in keep for x in l])
        for n, l in new:
            if flat and flat[-1].strip():
                flat.append(e)
            flat += [x.rstrip("\r\n") + e for x in l]
        return join(flat), {"mine": [[n, "".join(l)] for n, l in new], "gone": gone}, notes

    @staticmethod
    def take(cur, rec):
        gone = {n.lower(): t for n, t in rec["gone"]}
        mine = {n.lower(): t for n, t in rec["mine"]}
        out = []
        notes = []
        seen = set()
        for n, l in Menus.split(cur):
            k = n and n.lower()
            if k in mine:
                if Menus.same(l, mine[k].splitlines()):
                    out += lines(gone[k].encode("latin-1")) if k in gone and k not in seen else []
                    seen.add(k)
                    continue
                seen.add(k)
                if k not in gone or not Menus.same(l, gone[k].splitlines()):
                    notes.append(Note(k, Menus.word(n), STAYS, k in gone))
            out += l
        for n, t in rec["gone"]:
            if n.lower() in seen:
                continue
            closed(out)
            e = eol(out)
            if out and out[-1].strip():
                out.append(e)
            out += lines(t.encode("latin-1"))
            notes.append(Note(n.lower(), Menus.word(n), "was missing, your old one is back"))
        return join(out), notes


class Settings:
    """data: [[section, key, value, how]]"""

    @staticmethod
    def ids(rec):
        return {f"{x[0]}/{x[1]}" for x in rec}

    @staticmethod
    def put(old, data):
        i = Ini(old)
        rec = []
        for sec, key, val, how in data:
            was = i.get(sec, key)
            v = str(val)
            # 'bits5-1': 5 is REAPER's own value, bit 1 goes
            m = re.fullmatch(r"bits(\d*)-?(\d*)", how)
            less = 0
            if m:
                base = (
                    int(was)
                    if was is not None and re.fullmatch(r"-?\d+", was.strip())
                    else int(m[1] or 0)
                )
                less = base & int(m[2] or 0)
                v = str((base | val) & ~less)
            if how == "new" and (was or "").strip():
                v = was
            had = i.section(sec) is not None
            i.set(sec, key, v)
            rec.append([sec, key, v, was, val if m else 0, had] + [less] * bool(less))
        return i.bytes(), rec, []

    @staticmethod
    def take(cur, rec):
        i = Ini(cur)
        notes = []
        for sec, key, v, was, bits, had, *less in rec:
            now = i.get(sec, key)
            n = f"{sec}/{key}"
            name = key if sec == "reaper" else f"[{sec}] {key}"
            # our toolbar was shown, it is gone now
            if (
                key == "custommenu"
                and re.fullmatch(r"\d+", now or "")
                and int(now) & 8
                and not (re.fullmatch(r"\d+", was or "") and int(was) & 8)
            ):
                now = str(int(now) & ~8)
                i.set(sec, key, now)
                v = str(int(v) & ~8)
            if now == was:
                continue
            if now is None:
                i.set(sec, key, was)
                notes.append(Note(n, name, f"was missing, your old value {was} is back"))
            elif now == v:
                i.set(sec, key, was)
            elif (bits or less) and re.fullmatch(r"-?\d+", now):
                i.set(
                    sec,
                    key,
                    str(
                        int(now)
                        & ~(bits & ~(int(was) if re.fullmatch(r"\s*-?\d+\s*", was or "") else 0))
                        | sum(less)
                    ),
                )
                if (int(now) ^ int(v)) & (bits | sum(less)):
                    notes.append(Note(n, f"{name}={now}", SWITCHED))
            else:
                notes.append(
                    Note(
                        n,
                        f"{name}={now}",
                        STAYS + ("" if was is None else f" (yours before it: {was})"),
                        was is not None,
                    )
                )
        for sec in {x[0] for x in rec if not x[5]}:
            i.drop_empty(sec)
        return i.bytes(), notes


BEGIN = '-- BEGIN ReaPertino (added by install.py, "install.py uninstall" removes it)'
END = "-- END ReaPertino"
CALL, OLD_CALL = (
    f'pcall(function() dofile(reaper.GetResourcePath() .. "/{x}") end);'
    for x in (SCRIPTS + "/" + HELPER, Before.SCRIPTS + "/" + Before.HELPER)
)
OLD_BEGIN, OLD_END = "-- BEGIN Logic look", "-- END Logic look"


class Startup:
    """The block stands at the top: a file may end with "return" in many ways, and nothing may follow that."""

    BOM = "\xef\xbb\xbf"

    @staticmethod
    def ids(rec):
        return {"block"}

    @staticmethod
    def put(old, data):
        t, notes = Startup.cut(lines(old or b""))
        e = eol(t)
        bom = ""
        if t and t[0].startswith(Startup.BOM):
            bom = Startup.BOM
            t[0] = t[0][3:]
        skip = 1 if t and t[0].startswith("#") else 0
        return join([bom] + closed(t[:skip]) + [BEGIN + e, CALL + e, END + e] + t[skip:]), {}, notes

    @staticmethod
    def cut(L):
        """takes out exactly our three lines, wherever they are; everything else stays"""
        L = L[:]
        bom = ""
        out = []
        notes = []
        inner = []
        inside = begin = end = False
        if L and L[0].startswith(Startup.BOM):
            bom = Startup.BOM
            L[0] = L[0][3:]
        for x in L:
            t = x.strip()
            if t.startswith(("-- BEGIN ReaPertino", OLD_BEGIN)):
                inside = begin = True
                continue
            if t.startswith((END, OLD_END)):
                inside = False
                end = True
                continue
            if CALL in x or OLD_CALL in x:
                x = x.replace(CALL, "").replace(OLD_CALL, "")
                if not x.strip(" \t\r\n-"):
                    continue
            elif inside and (HELPER in x or Before.HELPER in x):
                notes.append(Note("call", "your changed start line", "goes: " + t))
                continue
            if inside and x.strip():
                inner.append(x.strip())
            out.append(x)
        if begin != end:
            notes.append(
                Note(
                    "marks",
                    "the " + ("END" if begin else "BEGIN") + " line of the start block",
                    "was missing. All other lines stay, please look at the file",
                )
            )
        elif inner:
            notes.append(
                Note(
                    "inner",
                    "your lines inside the start block",
                    "stay in the file: " + " | ".join(inner)[:300],
                )
            )
        if bom:
            out[:1] = [bom + (out[0] if out else "")]
        return out, notes

    @staticmethod
    def take(cur, rec):
        l, n = Startup.cut(lines(cur))
        return join(l), n


# toolbars of earlier versions of this project, as Menus.mark sees them: "uninstall
# --without-backup" has to know them too
OLD_MENUS = """ac57baaceea66864 44ffbec153cb0b41 124b1ad16cb88379 82d213e4a23dd321 36db99d30b9887fe 8581da3f99ad620b 18de65eb67b6c609 44bb257bb46e5504
ee13681bd9cf671c 01583184c099babc 202180ae10f17d9a
22168909a34fa55d a7801ae719523731 0af22a3cf50827d7 db463b63fd591f41 74aef98c18c11829 a079f4b832dcd641
e5c4c515f63168a3 50a47ca3c297dea3 f1c723c86ea8e066 7b04f9a6620e9203 db3bed231a73d04f 1ac887320a0bf788 7a51442dfc89163e
bd2a79691baa764c 0b6f8fdf9e4a69d3 ac2e0c3377ca761f 9d2758039c890305 2466ecbe61e25bb8 bdf3da2ddbe8e793 a59301fd9210c542 3f2b00138afbdf3e
af277fd1051324ab 3edb2c3faee241b0 d586892284643af7
bb819040ada2186d d492e9c7b44d6893 fb37c5f45db957c4 7a4bbdbbb107c3d8 670cffd8ccee4a32 f488df5e94e78d3e abeb1c5897fa5004 776bf7e765791be8
ad79b302abe3ce06 40729072d497c718 3f6bf9f5ab421ebf c4c0cbfdd3cef677 66f9e9dcd7109708 c3cc748119460a17 7081a1a0b7eb928d 0770b6b710c81113
5d251a4745cdb3c2 d49260bdda5d8df5 0e1fe0b64a95311c 1deca21ebf096b20 c13f28e7617599bb 308fdedbbabc1ca3 3b402fbd9aebf041 e38b551b609bb11a
3b221520115fce2e f77f450677a8ed60 1f01562254a38070 40f6cc5c156004da 37bf6efc29877f4d 01bdfb8df0d09ac9 d0d855c4b9311fcb b96c87a942695dfe
a139e525b5c47e35 1a57d3d7be0d4326 888b6881761fc6b4 e9372e7e20d4ce90 a6aa720ec37154ea 84e29a02ef1178ad
9fedb87ea6d96b6d 6d99057a2759eace""".split()
KINDS = {"keys": Keys, "menus": Menus, "settings": Settings, "startup": Startup}

# ---- older versions of REAPER ----
# The menus and keys are made for the present REAPER. The commands in them that came after 7.02: the
# version that brought them, with "=" what did the same before.
# "m": of the piano roll, "e": only in the menu of an automation line, where the shapes were grey
# before. From https://www.reaper.fm/whatsnew.txt; tests/check_menus.py lab compares it with the
# commands and the menus of the REAPER it runs on.
NEW = {
    c: ((7, int(v)), old)
    for v, *l in map(
        str.split,
        """83 43356 43357 43358 43359 43360 43361 43362
81 40709=_RSREAPERTINO_COLOR 43818=40704 43819=41331 43820=40357
80 43795
75 40147 42803 43778
73 43734
72 42291 43725
70 41668
67 43720 43723
63 43716
62 42323=43489 43542 43696
56 43204=40365 43705
54 43699
48 43651 43654 43655 43656
46 40000 e40191 e40192 e40423 e40426 e40427 e40682
43 43588
40 43466
37 43093
36 43485 43487 43489
26 m43433 m43434 m43435 m43436 m43437
23 43345 43346 43347 43348
19 43205
17 40229 43157 43158 43161 43165 43166 43167 43168 43170 43171 43173 43181 43182 43183 43184
""".strip().split("\n"),
    )
    for c, _, old in (x.partition("=") for x in l)
}
# from the first on REAPER needs no help of scripts/reapertino_compat.lua, below the second some
# things are missing
ADVISED, WORKS = (7, 78), (7, 61)


def version(root):
    """of the REAPER that ran last with this folder, None: not known, then it counts as the present one"""
    m = re.match(
        rb"\s*(\d+)\.(\d+)", read_file(os.path.join(root, "reaper-install-rev.txt")) or b""
    )
    return (int(m[1]), int(m[2])) if m else None


def advice(root):
    v = version(root)
    if v is None or v >= ADVISED:
        return ""
    return (
        f"Your REAPER {v[0]}.{v[1]:02} is fine for "
        + ("everything important" if v >= WORKS else "most things")
        + ", but an update is recommended (in REAPER: Help > Check for new versions), and after it install ReaPertino once more for the complete menus."
    )


def older(c, v, where=""):
    """what a REAPER of the version v has for this command of ours, '' when it has nothing"""
    while (k := where + c if where == "m" or where + c in NEW else c) in NEW and v < NEW[k][0]:
        c = NEW[k][1]
    return c


# 0: else REAPER's own meaning of the key would come back
def older_keys(b, v):
    return re.sub(
        rb"(?m)^(KEY \d+ \d+ )(\d+)(?= 0\b)",
        lambda m: m[1] + (older(m[2].decode(), v) or "0").encode(),
        b,
    )


@functools.lru_cache(99)
def older_menus(b, v):
    """our menus without the entries that this version does not know, and without lines and submenus that have nothing left to hold"""

    def fit(l, where):
        o = []
        there = {x[0].split(" ", 1)[0] for x, _ in l}
        for (x, icon), sub in l:
            c, _, t = x.partition(" ")
            if c == "-1":
                if not o or o[-1][0][0] == "-1":
                    continue
            elif c == "-2":
                sub = fit(sub, where)
                if not sub:
                    continue
            else:
                n = older(c, v, where)
                if not n or n != c and n in there:
                    continue
                x = n + x[len(c) :]
            o.append(((x, icon), sub))
        while o and o[-1][0][0] == "-1":
            o.pop()
        return o

    out = []
    for name, l in Menus.split(b):
        d = dict(x.rstrip("\r\n").split("=", 1) for x in l if "=" in x)
        n = sum(k.startswith("item_") for k in d)
        top = []
        st = [top]
        for i in range(n):
            x = (d[f"item_{i}"], d.get(f"icon_{i}"))
            if x[0] == "-3":
                st.pop()
                continue
            st[-1].append((x, []))
            if x[0][:3] == "-2 ":
                st.append(st[-1][-1][1])
        flat = []

        def lay(l):
            for x, sub in l:
                flat.append(x)
                if x[0][:3] == "-2 ":
                    lay(sub)
                    flat.append(("-3", None))

        lay(fit(top, "e" if name == "Envelope context" else "m" if name and "MIDI" in name else ""))
        if len(flat) == n:
            out += [re.sub(r"^(item_(\d+)=).*", lambda m: m[1] + flat[int(m[2])][0], x) for x in l]
            continue
        # [name], title, empty lines
        rest = [x for x in l if not re.match(r"(item|icon)_\d+=", x)]
        e = eol(l)
        out += (
            rest[:1]
            + [f"icon_{i}={x[1]}{e}" for i, x in enumerate(flat) if x[1] is not None]
            + [f"item_{i}={x[0]}{e}" for i, x in enumerate(flat)]
            + rest[1:]
        )
    return join(out)


# ---- what gets installed ----
def options(m):
    """variant and options of the installation m, or those of a first one. The records of earlier versions do not name the options, but their files tell them"""
    if m is None:
        return {"variant": "classic", **dict.fromkeys(OPTIONS, True)}
    kinds = {f["kind"]: f["record"] for f in m["files"] if f["path"] != "reaper.ini"}
    k = kinds.get("keys") or {"mine": ()}
    o = {
        "keys": any(n.startswith("KEY") and n not in k.get("extra", []) for n in k["mine"]),
        "mouse": "settings" in kinds,
        "startup": "startup" in kinds,
    }
    return {
        "variant": m["variant"] if m["variant"] in VARIANTS else "classic",
        **o,
        **{x: v for x, v in m.get("options", {}).items() if x in OPTIONS},
    }


def choose(a, old):
    """what the command line does not say stays as it is installed; returns whether nothing differs from that"""
    was = options(old)
    for k, v in was.items():
        setattr(a, k, v if a.asked[k] is None else a.asked[k])
    return all(getattr(a, k) == v for k, v in was.items())


def parts(a):
    off = [k for k in OPTIONS if not getattr(a, k)]
    return f"Parts: {', '.join(['look', *(t for k, t in OPTIONS.items() if k not in off)])}." + (
        f" Left out: {', '.join(f'{OPTIONS[k]} (--{k} adds them)' for k in off)}." if off else ""
    )


THEMES = {f"{x}.ReaperThemeZip" for x in (*VARIANTS.values(), *Before.VARIANTS)}


def scale(ini):
    """widths of docked windows are screen pixels"""
    m = re.match(r"\s*(\d+(?:\.\d+)?)", ini.get(".swell", "ui_scale") or "")
    return min(4, max(1, float(m[1]))) if m else 1


def source(rel):
    p = os.path.join(HERE, rel)
    if os.path.isfile(p):
        with open(p, "rb") as f:
            return fitted(rel, f.read())


# the display needs a font whose digits all have one width; Noto Mono is not there, these are as
# wide
DIGITS = {"darwin": "Menlo", "win32": "Lucida Console"}


def fitted(rel, b):
    """a file of dist/ for this system"""
    if sys.platform not in DIGITS:
        return b
    # Ctrl+Win+!: on Windows a sign has no more keys beside it. There: the number key and Shift
    if rel.endswith(".ReaperKeyMap"):
        return (
            b
            if sys.platform != "win32"
            else re.sub(
                rb"(?m)^KEY (40|56) (33|35|64) ",
                lambda m: b"KEY %d %d " % (int(m[1]) | 5, {33: 49, 35: 51, 64: 50}[int(m[2])]),
                b,
            )
        )
    if not rel.endswith(".ReaperThemeZip"):
        return b
    old, new = (
        n.encode().ljust(32, b"\0").hex().upper().encode()
        for n in ("Noto Mono", DIGITS[sys.platform])
    )
    z = zipfile.ZipFile(io.BytesIO(b))
    o = io.BytesIO()

    def font(m):
        f = bytearray.fromhex(m[1].decode().replace(old.decode(), new.decode()))
        f[-1] = sum(f[:-1]) & 255
        return b"trans_font=" + f.hex().upper().encode()

    with zipfile.ZipFile(o, "w") as w:
        for i in z.infolist():
            d = z.read(i)
            if i.filename.endswith(".ReaperTheme"):
                d = re.sub(rb"(?m)^trans_font=([0-9A-F]+)", font, d)
            if i.filename.endswith("rtconfig.txt") and sys.platform == "win32":
                d = re.sub(rb"(?m)^(define_parameter lgTallDigits '[^']*') 0 ", rb"\1 1 ", d)
            w.writestr(i, d)
    return o.getvalue()


def wanted(a, resource):
    """[(target, kind, data)] and messages about parts that do not exist"""
    n = VARIANTS[a.variant]
    out = []
    miss = []
    v = version(resource) or (99, 0)

    def copy(src, dst):
        b = source(src)
        if b is not None and src.endswith(".ReaperKeyMap"):
            b = older_keys(b, v)
        if b is None:
            miss.append(f"{src} does not exist, skipped")
        else:
            out.append((dst, "file", b))
        return b

    def old(f):
        p = os.path.join(resource, f)
        if os.path.isfile(p):
            with open(p, "rb") as h:
                return h.read()

    zoom = scale(Ini(old("reaper.ini")))
    theme = f"ColorThemes/{n}.ReaperThemeZip"
    prefs = [
        [*place(k), round(v * zoom) if k.startswith("dockheight") else v, how]
        for k, v, how, _ in PREFS
    ]
    # the bytes of the path, see lines()
    if copy("dist/" + theme, theme) is not None:
        prefs.append(
            [
                "reaper",
                "lastthemefn5",
                os.fsencode(os.path.join(os.path.realpath(resource), theme)).decode("latin-1"),
                "set",
            ]
        )
    if sys.platform not in DIGITS:
        copy(f"dist/libSwell-{a.variant}.colortheme", "libSwell-user.colortheme")
    for src, dst in (
        (ICONS[a.variant], "Data/toolbar_icons"),
        ("dist/" + PICTURES, "Data/" + PICTURES),
    ):
        icons = os.path.join(HERE, src)
        found = False
        for d, _, fs in sorted(os.walk(icons)):
            for f in sorted(fs):
                if f.endswith(".png"):
                    rel = os.path.relpath(os.path.join(d, f), icons)
                    copy(f"{src}/{rel}", f"{dst}/{rel}")
                    found = True
        if not found:
            miss.append(f"{src} does not exist, skipped")
    keymap = f"KeyMaps/{n}.ReaperKeyMap"
    menu = MENUS[a.keys and source("dist/" + keymap) is not None]
    b = source(menu)
    if b is None:
        miss.append(f"{menu} does not exist, toolbars skipped")
        prefs = [p for p in prefs if p[1] != "custommenu"]
    else:
        out.append(("reaper-menu.ini", "menus", older_menus(b, v)))
    # stops when the project folder is not complete
    mouse()
    for f in sorted(os.listdir(HERE + "/scripts")):
        if f.endswith(".lua"):
            copy("scripts/" + f, f"{SCRIPTS}/{f}")
    for f in ("look.lua", "sheet-100.png", "sheet-150.png", "sheet-200.png"):
        copy(f"{PANELS[a.variant]}/{f}", f"{SCRIPTS}/panels/{f}")
    helper = copy("menus/" + HELPER, f"{SCRIPTS}/{HELPER}")
    if helper is not None and a.startup:
        out.append((STARTUP, "startup", None))
    km = (
        copy("dist/" + keymap, keymap)
        if a.keys
        else join(
            [
                x
                for x in lines(source("dist/" + keymap) or b"")
                if re.match(
                    r"SCR .* RSREAPERTINO_("
                    + "|".join(
                        [ALWAYS]
                        + [
                            v[len(ID[0]) + 2 :] + " "
                            for *_, v, _ in (mouse() if a.mouse else [])
                            if v.startswith("_" + ID[0] + "_")
                        ]
                    )
                    + ")",
                    x,
                )
            ]
        )
    )
    # without the keys: only the names of the scripts that stand in our menus or belong to the mouse
    if km:
        out.append(("reaper-kb.ini", "keys", km))
    if a.mouse:
        out.append(("reaper-mouse.ini", "settings", mouse()))
    out.append(("reaper.ini", "settings", prefs))
    return out, miss


MENU = "reaper-menu.ini"


def menu_edits(fo, olds):
    """after undo_all: {name: [our text, your older text or None]} of the menus and toolbars that came from this project and were changed by the user"""
    o = {}
    low = lambda l: {n.lower(): t for n, t in l}
    recs = [
        (low(f["record"]["mine"]), low(f["record"]["gone"]), m.get("edited", {}))
        for m in olds
        for f in m["files"]
        if f["kind"] == "menus"
    ]
    for n, l in Menus.split(fo.read(MENU)):
        for mine, gone, before in recs:
            k = (n or "").lower()
            ours, old = before.get(k) or ("", gone.get(k))
            ours = renamed(ours)
            if (k in before or k in mine) and not (old and Menus.same(l, old.splitlines())):
                o[k] = [
                    "".join(dict.fromkeys((*o.get(k, [""])[:1], ours, renamed(mine.get(k, ""))))),
                    old,
                ]
    return o


def menu_bar(fo, want, edits):
    """our Edit and Item menus are REAPER's own with the commands of our keys, so "Include default menu as submenu" (bit 1 of custommenu) is not needed.
    Who has menus of his own, or a translated REAPER, keeps all of that: then only the toolbars come. A menu of ours that the user changed (edits) stays, the others come"""
    bar = lambda x: x[0] and "toolbar" not in x[0].lower()
    have = [x[0] for x in Menus.split(fo.read(MENU)) if bar(x)]
    own = [n for n in have if n.lower() not in edits]
    lang = (
        (Ini(fo.read("reaper.ini")).get("reaper", "langpack") or "")
        .strip()
        .lower()
        .endswith(".reaperlangpack")
    )
    o = []
    come = False
    notes = [
        Note(
            n.lower(),
            Menus.word(n),
            "was changed by you and stays, so it does not get the new version",
        )
        for n in have
        if n.lower() in edits
    ]
    for rel, kind, b in want:
        if kind == "menus":
            S = Menus.split(b)
            come = any(map(bar, S)) and not own and not lang
            skip = {n.lower() for n in have} if come else {x[0].lower() for x in S if bar(x)}
            out = [x[0] for x in S if bar(x) and x[0].lower() in skip and x[0] not in have]
            if skip:
                b = join([x for s in S if (s[0] or "").lower() not in skip for x in s[1]])
            if out:
                notes.append(
                    Note(
                        "left out",
                        f"{len(out)} menus of this project",
                        "are left out, because "
                        + (
                            "REAPER is translated"
                            if lang
                            else f"you have menus of your own: {', '.join(own)}"
                        ),
                    )
                )
        elif rel == "reaper.ini" and come:
            b = [[*x[:3], "bits5-9"] if x[1] == "custommenu" else x for x in b]
        o.append((rel, kind, b))
    return o, notes


def dead(fo, l):
    """how many entries of a menu or toolbar need a script or a picture of this project that is gone"""
    o = set()
    for x in l:
        m = re.match(
            r"(?:item_(\d+)=_(?:RSREAPERTINO|RSLOGIC)|icon_(\d+)=((?:reapertino|logic)_.*?)\s*$)", x
        )
        if m and (m[1] or fo.read("Data/toolbar_icons/" + m[3]) is None):
            o.add(m[1] or m[2])
    return len(o)


DEAD = lambda n: f"has {n} entries of this project that no longer work or have no picture"


def dead_menus(fo, olds, undone):
    """uninstall: a menu or toolbar of ours in which the user only removed or moved something goes too. One with own things stays and is named. Returns the names of the first kind"""
    edits = menu_edits(fo, olds)
    out = []
    went = []
    for n, l in Menus.split(fo.read(MENU)):
        k = (n or "").lower()
        x = dead(fo, l)
        ours, old = edits.get(k, ("", None))
        if x and ours and Menus.things(map(renamed, l)) <= Menus.things(ours.splitlines()):
            l = closed(lines(old.encode("latin-1"))) if old else []
            went.append(n)
            undone.pop((MENU, k), None)
            undone[MENU, k] = (
                Note(
                    k,
                    Menus.word(n),
                    "goes. You had only removed or moved entries of this project"
                    + (", your older one is back" if old else ""),
                ),
                olds[0],
            )
        elif x:
            lost = (MENU, k) in undone and undone[MENU, k][0].lost
            undone[MENU, k] = (
                Note(k, "your " + Menus.word(n), "stays and " + DEAD(x), lost),
                undone.get((MENU, k), (0, olds[0]))[1],
            )
        out += l
    if went:
        b = join(out)
        fo.write(MENU, b if b.strip() else None)
    return went


def mouse():
    b = source("scripts/reapertino_core.lua")
    if b is None:
        raise Stop(
            f"{HERE}/scripts/reapertino_core.lua is missing: install.py needs the whole project folder around it."
        )
    t = b.decode()
    t = t[t.index("local MOUSE = {") :]
    return [
        [c, "mm_" + f, v, "set"]
        for c, f, v in re.findall(r'\{"(MM_CTX_\w+)", (\d+), "([^"]+)"', t[: t.index("\n}")])
    ]


# ---- the resource folder with pending changes ----
TMP = ".reapertino-tmp"


def read_file(path):
    try:
        with open(path, "rb") as f:
            return f.read()
    except (FileNotFoundError, NotADirectoryError):
        return None


class Folder:
    def __init__(s, root):
        s.root = root
        s.new = {}
        s.seen = {}

    def path(s, rel):
        return os.path.join(s.root, rel)

    def disk(s, rel):
        """the content as it was when it was read first"""
        if rel not in s.seen:
            s.seen[rel] = read_file(s.path(rel))
        return s.seen[rel]

    def read(s, rel):
        return s.new[rel] if rel in s.new else s.disk(rel)

    def write(s, rel, b):
        s.new[rel] = b

    def changes(s):
        return {k: v for k, v in s.new.items() if v != s.disk(k)}

    def unchanged(s, rel):
        if read_file(s.path(rel)) != s.disk(rel):
            raise Changed(rel)

    def mode(s, rel):
        try:
            return os.stat(s.path(rel)).st_mode & 0o7777
        except OSError:
            return None


os.umask(UMASK := os.umask(0o77))


def write_file(path, b, mode=None):
    """swaps the whole file at once; a link stays a link, the access rights stay (mode: those of a new file)"""
    path = os.path.realpath(path)
    tmp = path + TMP
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(tmp, "wb", opener=lambda p, f: os.open(p, f, 0o600)) as f:
            f.write(b)
            f.flush()
            os.fsync(f.fileno())
        os.chmod(
            tmp,
            os.stat(path).st_mode & 0o7777
            if os.path.exists(path)
            else 0o666 & ~UMASK
            if mode is None
            else mode,
        )
        os.replace(tmp, path)
    except OSError as e:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise OSError(e.errno, e.strerror, path) from e


def possible(fo, extra=()):
    """finds before the first change what would stop it in the middle"""
    size = 0
    for rel in [*fo.changes(), BACKUPS + "/x", *extra]:
        p = fo.path(rel)
        t = os.path.realpath(p)
        d = os.path.dirname(t)
        size += 2 * len(fo.new.get(rel) or b"")
        for q in (p, *map(fo.path, parents(rel))):
            if os.path.islink(q) and not os.path.isdir(d if q == p else q):
                raise Stop(
                    f"{q} is a link to {os.path.realpath(q)}, and that folder does not exist. Repair or remove the link first."
                )
        if os.path.isdir(t):
            raise Stop(f"{t} is a folder, but a file belongs there. Move it away first.")
        while not os.path.lexists(d):
            d = os.path.dirname(d)
        if not os.path.isdir(d):
            raise Stop(f"{d} is a file, but a folder belongs there. Move it away first.")
        if not os.access(d, os.W_OK | os.X_OK):
            raise Stop(f"The folder {d} is write-protected. Allow writing first (chmod u+w).")
    free = shutil.disk_usage(fo.root).free
    if free < size + 2_000_000:
        raise Stop(
            f"The disk with {fo.root} is full: {free // 1000} kB are free, about {size // 1000 + 2000} kB are needed."
        )


# ---- backups ----
STATES = (
    "preparing",
    "installing",
    "installed",
    "uninstalling",
    "uninstalled",
    "replaced",
    "removed",
)


def backups(root):
    """all backup folders, also those from before the project had its name"""
    return [
        os.path.join(d, n)
        for d in (os.path.join(root, x) for x in (Before.BACKUPS, BACKUPS))
        if os.path.isdir(d)
        for n in sorted(os.listdir(d))
    ]


def manifests(root):
    """(readable manifests, oldest first; folders with a damaged one)"""
    good = []
    bad = []
    for q in backups(root):
        b = read_file(os.path.join(q, "manifest.json"))
        if b is None:
            continue
        try:
            m = json.loads(b.decode("utf-8"))
            if (
                m["state"] not in STATES
                or not all(isinstance(m[k], str) for k in ("variant", "time"))
                or not all(isinstance(m.get(k, {}), dict) for k in ("options", "edited"))
            ):
                raise ValueError
            for f in m["files"]:
                p = f["path"]
                f["before"], f["after"], f["record"], f["disk"]
                if f["kind"] not in (*KINDS, "file") or os.path.isabs(p) or ".." in p.split("/"):
                    raise ValueError
                if f["kind"] != "file":
                    KINDS[f["kind"]].ids(f["record"])
            m["dir"] = q
            good.append(m)
        except (ValueError, KeyError, TypeError, AttributeError, IndexError):
            bad.append(q)
    good.sort(key=lambda m: (m.get("number", 0), m["dir"]))
    return good, sorted(bad)


def actives(root):
    return [
        m for m in manifests(root)[0] if m["state"] in ("installing", "installed", "uninstalling")
    ]


def active(root):
    return (actives(root) or [None])[-1]


def retire(root, but, state="replaced"):
    for m in actives(root):
        if m["dir"] != but["dir"]:
            m["state"] = state
            save(m)


def save(m):
    write_file(
        os.path.join(m["dir"], "manifest.json"),
        json.dumps({k: v for k, v in m.items() if k != "dir"}, indent=1).encode(),
        0o600,
    )


def new_backup(fo, before, **k):
    """a new dated folder with the files in before; the state 'preparing' means: nothing was touched yet"""
    root = os.path.join(fo.root, BACKUPS)
    os.makedirs(root, mode=0o700, exist_ok=True)
    os.chmod(root, 0o700)
    now = datetime.datetime.now()
    base = d = os.path.join(root, now.strftime("%Y-%m-%d_%H%M%S"))
    i = 1
    while os.path.exists(d):
        i += 1
        d = f"{base}_{i}"
    os.mkdir(d, 0o700)
    m = {
        "dir": d,
        "state": "preparing",
        "number": max([x.get("number", 0) for x in manifests(fo.root)[0]], default=0) + 1,
        "time": now.isoformat(" ", "seconds"),
        **k,
    }
    try:
        save(m)
        for rel, b in before.items():
            if b is not None:
                write_file(os.path.join(d, "before", rel), b, fo.mode(rel) or 0o600)
    except BaseException:
        shutil.rmtree(d, ignore_errors=True)
        raise
    return m


def traces(root, good):
    """what belongs to this project in the folder, without looking at a manifest"""
    fo = Folder(root)
    o = []
    left = {p for m in good for p in m.get("left", [])}
    t = (fo.disk(STARTUP) or b"").decode("latin-1")
    if any(x in t for x in ("-- BEGIN ReaPertino", OLD_BEGIN, CALL, OLD_CALL)):
        o.append(f"the start block in {STARTUP}")
    for s in (SCRIPTS, Before.SCRIPTS):
        d = fo.path(s)
        n = [
            f
            for f in (os.listdir(d) if os.path.isdir(d) else [])
            if f.startswith(FILE) and f.endswith(".lua") and f"{s}/{f}" not in left
        ]
        if n:
            o.append(f"{len(n)} scripts in {s}")
    n = sum(
        k == "SCR" and i.split()[1].startswith(ID) or k == "KEY" and ours(c)
        for k, i, c in map(kb_parse, lines(fo.disk("reaper-kb.ini") or b""))
    )
    if n:
        o.append(f"{n} entries in reaper-kb.ini")
    # the theme alone is no sign of an installation: it can be chosen by hand
    v = Ini(fo.disk("reaper.ini")).get("reaper", "lastthemefn5") or ""
    if o and os.path.basename(v) in THEMES:
        o.append("the theme in reaper.ini")
    return o


def installation(root):
    """the manifests that have to be undone, newest first, and damaged ones that do not matter. Stops when the backup is not usable"""
    good, bad = manifests(root)
    act = [m for m in good if m["state"] in ("installing", "installed", "uninstalling")][::-1]
    late = [d for d in bad if not act or d > act[0]["dir"]]
    t = [] if act else traces(root, good)
    if t or act and late:
        why = (
            f"{late[-1]}/manifest.json is damaged"
            if late
            else f"there is no record of it in {os.path.join(root, BACKUPS)}"
        )
        old = [
            os.path.join(q, "before")
            for q in backups(root)
            if os.path.isdir(os.path.join(q, "before"))
        ]
        raise Stop(
            f"ReaPertino is installed here, but {why}, so your old settings cannot be put back exactly.\n"
            + (f"Found: {', '.join(t)}.\n" if t else "")
            + 'If you have a copy of the backup folder, put it back and try again. Otherwise "install.py uninstall --without-backup" takes out everything that\n'
            "belongs to this project and sets the preferences that still have its values to REAPER's defaults. After that you can install again."
            + (f"\nOlder copies of your files are still in: {', '.join(old)}" if old else "")
        )
    return act, bad


def undo(fo, m):
    """puts the state before the installation m into fo; returns {(file, entry): (note, m)}"""
    o = {}
    for f in m["files"]:
        rel = f["path"]
        cur = fo.read(rel)
        h = sha(cur)
        note = lambda *a: o.__setitem__((rel, a[0]), (Note(*a), m))

        def old():
            if not f["before"]:
                return None
            p = os.path.join(m["dir"], "before", rel)
            b = read_file(p)
            if sha(b) != f["before"]:
                raise Stop(
                    f"The backup file {p} is "
                    + ("missing" if b is None else "damaged")
                    + '. Put a good copy there, or use "install.py uninstall --without-backup", which works without it.'
                )
            return b

        if h == f["before"]:
            continue
        if h == f["after"] or h == f["disk"]:
            fo.write(rel, old())
            continue
        if cur is None:
            if f["kind"] == "startup":
                note("", rel, "was deleted after the installation", True)
            else:
                fo.write(rel, old())
                note("", rel, "was missing, your old file is back")
        elif f["kind"] == "file":
            note("", rel, STAYS, bool(f["before"]))
        else:
            b, n = KINDS[f["kind"]].take(cur, f["record"])
            fo.write(rel, None if not b.strip() and not f["before"] else b)
            for x in n:
                o[rel, x.entry] = x, m
    return o


def undo_all(fo, ms):
    """an interrupted change of the variant leaves two installations: both have to go, the newest first"""
    o = {}
    known = {
        (n, c)
        for m in ms
        for f in m["files"]
        if f["kind"] == "keys"
        for n, c in f["record"]["mine"].items()
    }
    for m in ms:
        for k, v in undo(fo, m).items():
            if (
                not v[0].text.startswith(STAYS)
                and (k[1], v[0].value) not in known
                and (len(ms) == 1 or v[0].text != SWITCHED)
            ):
                o.setdefault(k, v)
    # what really stays is only clear at the end; this second pass changes nothing
    for m in ms:
        for k, v in undo(fo, m).items():
            if v[0].text.startswith(STAYS):
                o.setdefault(k, v)
    return o


def text(rel, n):
    return str(n) if n.what == rel else f"{rel}: {n}"


def commit(fo, a, settings_first):
    """swaps the files in. Those that REAPER writes too come together, directly after a look at the processes and at the disk"""
    ch = fo.changes()
    own = [r for r in ch if r not in SHARED]
    shared = [r for r in ch if r in SHARED]

    def swap(l):
        for rel in l:
            fo.unchanged(rel)
            p = os.path.realpath(fo.path(rel))
            a.touched = True
            if ch[rel] is not None:
                write_file(p, ch[rel], a.modes.get(rel))
            else:
                os.remove(p)

    def last():
        ready(a)
        for rel in SHARED:
            if rel in fo.seen:
                fo.unchanged(rel)
        swap(shared)

    if settings_first:
        last()
        swap(own)
    else:
        swap(own)
        last()


def verify(fo, a):
    """after the last write: did another program get in between?"""
    u = users(fo.root)
    bad = [r for r, b in fo.changes().items() if read_file(fo.path(r)) != b]
    if bad:
        print(f"Warning: another program changed {', '.join(bad)} at the same time.")
    if u:
        print(f"Warning: REAPER was started meanwhile (process {', '.join(map(str, u))}).")
    if bad or u:
        print(
            f'When REAPER is closed, look at "install.py status"'
            + ("." if a.command == "uninstall" else " and install again if it names changes.")
        )
    return 1 if bad else 0


def clean(root, m):
    """leftovers of interrupted runs, and folders that the installation made"""
    good, _ = manifests(root)
    T = (TMP, Before.TMP)
    for p in {
        os.path.realpath(os.path.join(root, f["path"])) + t
        for x in [*good, m]
        for f in x["files"]
        for t in T
    } | {
        os.path.join(d, f)
        for q in backups(root)
        for d, _, fs in os.walk(q)
        for f in fs
        if f.endswith(T)
    }:
        if os.path.lexists(p):
            os.remove(p)
    for x in good:
        if x["state"] == "preparing":
            shutil.rmtree(x["dir"], ignore_errors=True)
    for q in backups(root):
        if os.path.isdir(q) and not os.listdir(q):
            os.rmdir(q)
    for d in sorted(m.get("folders", []), key=len, reverse=True):
        try:
            os.rmdir(os.path.join(root, d))
        except OSError:
            pass


# ---- running REAPER ----
def usual():
    """REAPER's resource folder when nobody names another one"""
    if sys.platform == "darwin":
        return "~/Library/Application Support/REAPER"
    if sys.platform == "win32":
        return os.path.join(os.environ.get("APPDATA") or "~", "REAPER")
    return "~/.config/REAPER"


def listed():
    """(process number, command line) of each REAPER on macOS and Windows. The command line comes as one text there"""
    if sys.platform == "darwin":
        cmd = ["ps", "-axww", "-o", "pid=,command="]
    else:
        cmd = [
            "powershell",
            "-NoProfile",
            "-Command",
            '[Console]::OutputEncoding=[Text.Encoding]::UTF8; Get-CimInstance Win32_Process -Filter "Name=\'reaper.exe\'" | ForEach-Object { "$($_.ProcessId) $($_.CommandLine)" }',
        ]
    # no black window over setup/window.py
    try:
        t = subprocess.run(
            cmd,
            capture_output=True,
            timeout=60,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        ).stdout.decode("utf-8", "replace")
    except (OSError, subprocess.TimeoutExpired):
        return
    for l in t.splitlines():
        m = re.match(r"\s*(\d+) (.*)", l)
        if m and (sys.platform != "darwin" or re.search(r"/Contents/MacOS/REAPER( |$)", m[2])):
            yield int(m[1]), m[2]


def elsewhere(root, procs=None):
    """users() for macOS and Windows"""
    o = []
    for pid, line in listed() if procs is None else procs:
        m = re.search(r'-cfgfile\s+(?:"([^"]+)"|(.+?\.ini)(?=\s|$))', line)
        cfg = (m[1] or m[2]) if m else ""
        here = os.path.dirname(cfg) if re.search(r"[/\\]", cfg) else os.path.expanduser(usual())
        if os.path.normcase(os.path.realpath(here)) == os.path.normcase(os.path.realpath(root)):
            o.append(pid)
    return o


def processes():
    for p in os.listdir("/proc"):
        if not p.isdigit():
            continue
        try:
            with open(f"/proc/{p}/cmdline", "rb") as f:
                a = [x.decode("utf-8", "surrogateescape") for x in f.read().split(b"\0")[:-1]]
            if not a:
                continue
            exe = os.path.basename(os.readlink(f"/proc/{p}/exe").removesuffix(" (deleted)"))
            if exe != "reaper" and os.path.basename(a[0]) != "reaper":
                continue
            with open(f"/proc/{p}/environ", "rb") as f:
                env = dict(x.split(b"=", 1) for x in f.read().split(b"\0") if b"=" in x)
            yield (
                int(p),
                a,
                os.readlink(f"/proc/{p}/cwd"),
                os.path.dirname(os.readlink(f"/proc/{p}/exe")),
                env.get(b"HOME", b"").decode("utf-8", "surrogateescape"),
                env.get(b"XDG_CONFIG_HOME", b"").decode("utf-8", "surrogateescape"),
            )
        except OSError:
            continue


def users(root, procs=None):
    """process numbers of the REAPERs that use this resource folder"""
    if procs is None and sys.platform != "linux":
        return elsewhere(root)
    o = []
    for pid, a, cwd, exe, home, xdg in processes() if procs is None else procs:
        cfg = a[a.index("-cfgfile") + 1] if "-cfgfile" in a[:-1] else ""
        if "/" in cfg:
            dirs = [os.path.dirname(os.path.join(cwd, cfg))]
        # also for a bare file name
        else:
            dirs = [os.path.join(home, ".config/REAPER"), exe] + (
                [os.path.join(xdg, "REAPER")] if xdg else []
            )
        if os.path.realpath(root) in map(os.path.realpath, dirs):
            o.append(pid)
    return o


def check_closed(root):
    u = users(root)
    if u:
        raise Stop(
            f"REAPER is running with this folder (process {', '.join(map(str, u))}). Close it first, or add --wait: it would overwrite the changes when it quits."
        )


QUIET = 3
LIMIT = 1800


def ready(a):
    """no REAPER uses the folder; with --wait: for some seconds in a row"""
    if not a.wait:
        check_closed(a.resource)
        return
    since = None
    end = time.monotonic() + LIMIT
    told = False
    while True:
        now = time.monotonic()
        if users(a.resource):
            since = None
            if not told:
                print(
                    "Waiting until no REAPER uses the folder (Ctrl+C stops waiting) ...", flush=True
                )
                told = True
        elif since is None:
            since = now
        elif now - since >= QUIET:
            return
        if now > end:
            raise Stop(
                f"REAPER was not closed for {QUIET} seconds in a row during the last {LIMIT // 60} minutes. Stop the program that starts it, then try again."
            )
        time.sleep(0.2)


# ---- commands ----
STATE = "reaper-extstate.ini"
SHARED = ("reaper-kb.ini", "reaper-menu.ini", "reaper-mouse.ini", STATE, STARTUP, "reaper.ini")


def report(title, l):
    if l:
        print(title)
        [print("  -", x) for x in dict.fromkeys(l)]


def show(fo):
    groups = {}
    for rel in fo.changes():
        groups.setdefault(rel if "/" not in rel else os.path.dirname(rel) + "/", []).append(rel)
    for g, r in sorted(groups.items()):
        print(f"  {g}" + (f"  {len(r)} files" if g.endswith("/") else ""))


def dry(a, backup=True):
    if backup:
        print(f"The old files would go to a new folder in {os.path.join(a.resource, BACKUPS)}.")
    u = users(a.resource)
    if u:
        print(
            f"REAPER is running with this folder now (process {', '.join(map(str, u))}): the real run would "
            + ("wait for its end." if a.wait else "stop here. Close it first, or add --wait.")
        )
    print("Nothing was changed (--dry-run).")
    return 0


def is_resource(root):
    if not os.path.isdir(root):
        raise Stop(f"{root} does not exist. Start REAPER once, or name the folder with --resource.")
    if not os.path.isfile(os.path.join(root, "reaper.ini")):
        raise Stop(
            f"{root} is not a resource folder of REAPER, there is no reaper.ini. Start REAPER once, or name the right folder with --resource (in REAPER: Options, Show REAPER resource path)."
        )


def ignored(bad):
    report(
        "Damaged records of older installations, not needed any more:",
        [d + "/manifest.json" for d in bad],
    )


def install(a):
    if not os.path.isdir(HERE + "/dist"):
        raise Stop(
            "The theme is not built yet. Run this first, it takes about 2 minutes: python3 build.py"
        )
    root = a.resource
    is_resource(root)
    if not a.dry_run:
        ready(a)
    fo = Folder(root)
    olds, bad = installation(root)
    old = olds[0] if olds else None
    same = choose(a, old)
    want, miss = wanted(a, root)
    extra = own_keys(fo, olds, want)
    undone = undo_all(fo, olds)
    take_over(fo)
    edits = menu_edits(fo, olds)
    want, told = menu_bar(fo, want, edits)
    files = []
    before = {}
    put = {(MENU, x.entry): x for x in told}
    mine = set()
    a.modes = {}
    for rel, kind, data in want:
        b = fo.read(rel)
        before[rel] = b
        if kind == "file":
            new, rec = data, None
            mine.add((rel, ""))
        else:
            new, rec, n = KINDS[kind].put(b, data + extra if kind == "keys" else data)
            put.update({(rel, x.entry): x for x in n})
            mine |= {(rel, x) for x in KINDS[kind].ids(rec)}
            if kind == "keys":
                rec["extra"] = [f"KEY {kb_parse(x)[1]}" for x in lines(extra)]
        fo.write(rel, new)
        files.append(
            {
                "path": rel,
                "kind": kind,
                "before": sha(b),
                "after": sha(new),
                "disk": sha(fo.disk(rel)),
                "record": rec,
            }
        )
    # files of the replaced installation that the new one no longer has
    names = {f["path"] for f in files}
    for rel in fo.new:
        if rel not in names:
            before[rel] = fo.new[rel]
            files.append(
                {
                    "path": rel,
                    "kind": "file",
                    "before": sha(fo.new[rel]),
                    "after": sha(fo.new[rel]),
                    "disk": sha(fo.disk(rel)),
                    "record": None,
                }
            )
    old_state(fo)
    # one line for each entry: what happens to it in the end
    say = {k: text(k[0], n) for k, n in put.items()}
    kept = [x for m in olds for x in m.get("kept", [])]
    again = {f"KEY {kb_parse(x)[1]}" for x in lines(extra)}
    for (rel, e), (n, m) in undone.items():
        if (
            rel == "reaper-kb.ini"
            and (e in again or e.startswith("ACT "))
            or n.text == SWITCHED
            and (rel, e) not in mine
        ):
            continue
        # nothing happens to it
        same_value = (
            "/" in e
            and rel in ("reaper.ini", "reaper-mouse.ini")
            and Ini(fo.disk(rel)).get(*e.split("/", 1)) == Ini(fo.read(rel)).get(*e.split("/", 1))
        )
        if not same_value and ((rel, e) not in say or n.value):
            if n.text == SWITCHED:
                n1 = Note(
                    e,
                    n.what,
                    f"(your change) is set back to {Ini(fo.read(rel)).get(*e.split('/', 1))}",
                )
            elif (rel, e) in mine and n.text.startswith(STAYS):
                n1 = Note(e, n.what, "(your change) is replaced, uninstall brings it back")
            elif (rel, e) in mine and n.value:
                n1 = Note(e, n.what, "is replaced")
            else:
                n1 = n
            say[rel, e] = text(rel, n1)
        if n.lost:
            kept.append([text(rel, n), os.path.join(m["dir"], "before", rel)])
            if (rel, e) in say:
                say[rel, e] += (
                    f". Your version from before the first installation is only in {kept[-1][1]}"
                )
    # preferences of the user that are replaced: one line for all
    for f in files:
        l = (
            [
                x
                for x in f["record"]
                if x[3] is not None
                and x[3].strip() not in ("", x[2])
                and not x[4]
                and len(x) == 6
                and x[1] != "lastthemefn5"
                and (f["path"], f"{x[0]}/{x[1]}") not in say
            ]
            if f["kind"] == "settings"
            else []
        )
        names = [(k if s == "reaper" else f"[{s}] {k}") + f"={w} -> {v}" for s, k, v, w, *_ in l]
        one = len(l) == 1
        if l:
            say[f["path"], "*"] = text(
                f["path"],
                Note(
                    "*",
                    f"{len(l)} of your "
                    + ("settings" if f["path"] == "reaper.ini" else "mouse actions"),
                    ("is" if one else "are")
                    + " replaced (kept in the backup): "
                    + ", ".join(names[:12])
                    + (" ..." if names[12:] else ""),
                ),
            )
    say.update({("reaper.ini", x.entry): text("reaper.ini", x) for x in docked(fo)})
    ch = fo.changes()
    if not ch and same and len(olds) == 1 and old["state"] == "installed":
        if not a.dry_run:
            clean(root, old)
            move_data(root)
        print(
            f"Everything is up to date already: {a.variant} variant in {root}. {parts(a)}"
            + (" " + t if (t := advice(root)) else "")
        )
        return 0
    possible(fo)
    print(
        f"{'Would install' if a.dry_run else 'Installing'} the {a.variant} variant in {root}"
        + (f" (replaces the {old['variant']} installation of {old['time']})" if old else "")
        + ". "
        + parts(a)
    )
    if t := advice(root):
        print(t)
    show(fo)
    report("Skipped:", miss)
    report("Please note:", say.values())
    ignored(bad)
    if a.dry_run:
        return dry(a)
    folders = sorted(
        {d for f in files for d in parents(f["path"]) if not os.path.isdir(os.path.join(root, d))}
        | {d for m in olds for d in m.get("folders", [])}
    )
    m = new_backup(
        fo,
        before,
        variant=a.variant,
        options={k: getattr(a, k) for k in OPTIONS},
        folders=folders,
        files=files,
        kept=kept,
        edited=edits,
    )
    swap_in(fo, a, m, "installing", False)
    m["state"] = "installed"
    save(m)
    retire(root, m)
    clean(root, m)
    move_data(root)
    a.touched = False
    code = verify(fo, a)
    print(f"Done. The old files are in {m['dir']}")
    if not any(
        f.startswith("reaper_sws")
        for f in (
            os.listdir(os.path.join(root, "UserPlugins"))
            if os.path.isdir(os.path.join(root, "UserPlugins"))
            else []
        )
    ):
        print(
            "The SWS extension is missing: a few keys (count-in, notes, channel strip copy) need it."
        )
    print(
        "Projects you already have keep their own ruler units and track heights. The keys are listed in KEYS.md."
    )
    return code


def take_over(fo):
    """what stays in the files of the user, own toolbars, custom actions, places of windows, gets the names of today"""
    for rel in (MENU, "reaper-kb.ini", "reaper-mouse.ini", "reaper.ini"):
        b = fo.read(rel)
        if b is not None and (n := renamed(b.decode("latin-1")).encode("latin-1")) != b:
            fo.write(rel, n)


def old_state(fo):
    """what the panels remember between two starts of REAPER"""
    b = fo.read(STATE)
    if (
        b is not None
        and not re.search(rb"(?mi)^\[ReaPertino\]", b)
        and (n := re.sub(rb"(?m)^\[LogicKeys\]", b"[ReaPertino]", b, count=1)) != b
    ):
        fo.write(STATE, n)


def move_data(root):
    """favourites, own folders, patterns and pages move to the folder with the new name. What is there already stays"""
    for x, y in zip(Before.DATA, DATA):
        a, b = os.path.join(root, x), os.path.join(root, y)
        if not os.path.isdir(a) or os.path.islink(a):
            continue
        os.makedirs(b, exist_ok=True)
        for n in os.listdir(a):
            if not os.path.lexists(os.path.join(b, n)):
                os.rename(os.path.join(a, n), os.path.join(b, n))
        if not os.listdir(a):
            os.rmdir(a)


def docked(fo):
    """a note when the user has windows of his own in the dockers that become the inspector and the library"""
    now, new = Ini(fo.disk("reaper.ini")), Ini(fo.read("reaper.ini"))
    r = now.section("REAPERdockpref")
    o = []
    for n, side in ((1, "left"), (2, "right")):
        k = f"dockermode{n}"
        if r and now.get("reaper", k) != new.get("reaper", k):
            l = [
                x.split("=", 1)[0]
                for x in now.l[r[0] : r[1]]
                if re.search(rf"=\s*\S+\s+{n}\s*$", x) and not x.startswith(FILE)
            ]
            if l:
                o.append(
                    Note(
                        f"docker{n}",
                        f"docker {n} moves to the {side}",
                        "for "
                        + ("the inspector" if n == 1 else "the library")
                        + f", and your windows in it move along: {', '.join(l)}. Uninstall puts them back",
                    )
                )
    return o


def swap_in(fo, a, m, state, settings_first):
    """the last look before the first change, then the changes"""
    try:
        ready(a)
        for rel in fo.seen:
            fo.unchanged(rel)
    except BaseException:
        if m["state"] == "preparing":
            shutil.rmtree(m["dir"], ignore_errors=True)
        raise
    m["state"] = state
    save(m)
    a.touched = True
    commit(fo, a, settings_first)


def own_keys(fo, olds, want):
    """the user's own shortcuts to scripts of this project: they stay when it is installed again"""
    new = next((d for r, k, d in want if k == "keys"), None)
    if new is None or not olds:
        return b""
    new = {f"{k} {i}" for k, i, _ in map(kb_parse, lines(new)) if k}
    recs = [f["record"] for m in olds for f in m["files"] if f["kind"] == "keys"]
    mine = {n for r in recs for n in r["mine"]} - {n for r in recs for n in r.get("extra", [])}
    o = []
    for x in lines(fo.disk("reaper-kb.ini") or b""):
        k, i, c = kb_parse(x)
        n = f"{k} {i}"
        if (
            k == "KEY"
            and ours(c)
            and n not in new
            and n not in mine
            and f"SCR {i.split()[2]} {renamed(c)[1:]}" in new
        ):
            o.append(renamed(x).rstrip("\r\n") + "\n")
    return join(o)


def parents(rel):
    o = []
    d = os.path.dirname(rel)
    while d:
        o.append(d)
        d = os.path.dirname(d)
    return o


def uninstall(a):
    root = a.resource
    a.modes = {}
    if a.without_backup:
        return strip(a)
    olds, bad = installation(root) if os.path.isdir(root) else ([], [])
    if not olds:
        print(f"Nothing is installed in {root}.")
        ignored(bad)
        return 0
    if not a.dry_run:
        ready(a)
        olds, bad = installation(root)
    m = olds[0]
    fo = Folder(root)
    undone = {k: v for k, v in undo_all(fo, olds).items() if v[0].text != SWITCHED}
    went = dead_menus(fo, olds, undone)
    possible(fo)
    for x in olds[::-1]:
        for f in x["files"]:
            a.modes[f["path"]] = Folder(os.path.join(x["dir"], "before")).mode(f["path"])
    print(
        f"{'Would remove' if a.dry_run else 'Removing'} the {m['variant']} installation of {m['time']}: {len(fo.changes())} files go back"
    )
    say = [
        text(k[0], n) + (". Your older version is only in the backup" if n.lost else "")
        for k, (n, _) in undone.items()
    ]
    for h in (HELPER, Before.HELPER):
        if h in (fo.read(STARTUP) or b"").decode("latin-1"):
            say.append(
                f"{STARTUP} still names {h} in a line of yours. That script goes, so take the line out"
            )
    kept = {
        x[0]: x[1]
        for y in olds
        for x in y.get("kept", [])
        if not any(x[0].startswith(f"{MENU}: {Menus.word(n)} ") for n in went)
    }
    say += [
        f"{t} (from an earlier installation). The older version is only in {p}"
        for t, p in kept.items()
    ]
    report("Please note:", say)
    ignored(bad)
    if a.dry_run:
        return dry(a, False)
    keep = sorted(
        {x["dir"] for n, x in undone.values() if n.lost}
        | {p.split("/before/")[0] for p in kept.values()}
    )
    swap_in(fo, a, m, "uninstalling", True)
    clean(root, m)
    retire(root, m)
    m["state"] = "uninstalled"
    m["left"] = [k[0] for k, (n, _) in undone.items() if n.what == k[0] and n.text == STAYS]
    save(m)
    a.touched = False
    code = verify(fo, a)
    print(
        "Done. "
        + (
            f"Keep the backup, it has the only copy of what is named above: {', '.join(keep)}"
            if keep
            else f"The backup stays in {m['dir']}, you can delete that folder."
        )
    )
    return code


def strip(a):
    """uninstall without a backup"""
    root = a.resource
    good, _ = manifests(root) if os.path.isdir(root) else ([], [])
    found = traces(root, good) if os.path.isdir(root) else []
    if not found:
        print(f"Nothing of this project was found in {root}.")
        return 0
    if not a.dry_run:
        ready(a)
    fo = Folder(root)
    notes = []
    files = {}

    def merge(rel, f):
        cur = fo.disk(rel)
        if cur is None:
            return
        b, n = f(cur)
        files[rel] = cur
        if b != cur:
            fo.write(rel, b if b.strip() else None)
        notes.extend(text(rel, x) for x in n)

    def gone(rel):
        if fo.disk(rel) is not None:
            files[rel] = fo.disk(rel)
            fo.write(rel, None)

    merge(STARTUP, lambda c: Startup.take(c, {}))

    # keys: ours are those of the map that fits best
    def keys(cur):
        have = {(f"{k} {i}", c) for k, i, c in map(kb_parse, lines(cur)) if k}
        maps = []
        for n in (*VARIANTS.values(), *Before.VARIANTS):
            for b in (
                fo.disk(f"KeyMaps/{n}.ReaperKeyMap"),
                source(f"dist/KeyMaps/{n}.ReaperKeyMap"),
            ):
                if b:
                    maps.append({f"{k} {i}": c for k, i, c in map(kb_parse, lines(b)) if k})
        return Keys.take(
            cur,
            {"mine": max(maps, key=lambda m: len(have & set(m.items())), default={}), "gone": []},
        )

    if any("reaper-kb.ini" in x for x in found):
        merge("reaper-kb.ini", keys)
    # toolbars: ours are those that look like one of ours, from this version or an earlier one; take names the others
    ship = [(n, l) for f in MENUS.values() for n, l in Menus.split(source(f)) if n]
    known = {
        *OLD_MENUS,
        *(
            Menus.mark(l)
            for f in MENUS.values()
            for v in {(99, 0), *((7, x[0][1] - 1) for x in NEW.values())}
            for n, l in Menus.split(older_menus(source(f), v))
            if n
        ),
    }
    merge(
        "reaper-menu.ini",
        lambda c: Menus.take(
            c,
            {
                "mine": [
                    [n, "".join(l)]
                    for n, l in ship
                    + [x for x in Menus.split(c) if x[0] and Menus.mark(x[1]) in known]
                ],
                "gone": [],
            },
        ),
    )

    def settings(cur):
        i = Ini(cur)
        n = []
        zoom = scale(i)
        for k, v, how, _ in PREFS:
            sec, k = place(k)
            now = i.get(sec, k)
            m = re.fullmatch(r"bits(\d*)-?(\d*)", how)
            if how in ("set", "new") and now in (
                str(v),
                str(round(v * zoom)) if k.startswith("dockheight") else None,
            ):
                i.set(sec, k, None)
                i.drop_empty(sec)
            # REAPER's own value is 5
            elif k == "custommenu" and re.fullmatch(r"\d+", now or ""):
                x = int(now) & ~8 | 1
                i.set(sec, k, None if x == 5 else str(x))
            # later bits stay, REAPER's own ones that we took away come back
            elif m and re.fullmatch(r"\d+", now or "") and not int(now) & int(m[2] or 0):
                base = int(m[1] or 0)
                x = int(now) & ~v | base & int(m[2] or 0)
                i.set(sec, k, None if x == base else str(x))
        if os.path.basename(i.get("reaper", "lastthemefn5") or "") in THEMES:
            i.set("reaper", "lastthemefn5", None)
        return i.bytes(), n

    merge("reaper.ini", settings)

    def clicks(cur):
        i = Ini(cur)
        m = mouse()
        same = [x for x in m if renamed(i.get(x[0], x[1]) or "") == x[2]]
        if 2 * len(same) >= len(m):
            for x in same:
                i.set(x[0], x[1], None)
            for x in {x[0] for x in same}:
                i.drop_empty(x)
        return i.bytes(), []

    merge("reaper-mouse.ini", clicks)
    for n in (*VARIANTS.values(), *Before.VARIANTS):
        gone(f"ColorThemes/{n}.ReaperThemeZip")
        gone(f"KeyMaps/{n}.ReaperKeyMap")
    if any(
        x in (fo.disk("libSwell-user.colortheme") or b"")[:200]
        for x in (b"ReaPertino for REAPER", b"Logic look for REAPER")
    ):
        gone("libSwell-user.colortheme")
    own = (
        set(os.listdir(f"{HERE}/dist/{PICTURES}"))
        if os.path.isdir(f"{HERE}/dist/{PICTURES}")
        else set()
    )
    there = lambda d: sorted(os.listdir(fo.path(d))) if os.path.isdir(fo.path(d)) else []
    for p in ("Data/" + PICTURES, "Data/" + Before.PICTURES):
        for f in there(p):
            if f in own:
                gone(f"{p}/{f}")
            else:
                notes.append(f"{p}/{f} is not from this project and stays")
    for d in (SCRIPTS + "/panels", Before.SCRIPTS + "/panels"):
        for f in there(d):
            if f == "look.lua" or re.fullmatch(r"sheet-\d+\.png", f):
                gone(f"{d}/{f}")
            else:
                notes.append(f"{d}/{f} is not from this project and stays")
    # the scripts last: as long as they are there, an interrupted run can be repeated
    for d in (*("Data/toolbar_icons" + x for x in ("", "/150", "/200")), SCRIPTS, Before.SCRIPTS):
        for f in there(d):
            if f.startswith(FILE) and f.endswith((".lua", ".png")):
                gone(f"{d}/{f}")
            elif d in (SCRIPTS, Before.SCRIPTS) and f != "panels":
                notes.append(f"{d}/{f} is not from this project and stays")
    for n, l in Menus.split(fo.read(MENU)):
        if x := dead(fo, l):
            notes[:] = [y for y in notes if not y.startswith(f"{MENU}: {Menus.word(n)} ")] + [
                f"{MENU}: your {Menus.word(n)} stays and {DEAD(x)}"
            ]
    possible(fo)
    print(
        f"{'Would take' if a.dry_run else 'Taking'} out without the old backup: {', '.join(found)}"
    )
    show(fo)
    print(
        "Preferences that have the values of this project get REAPER's defaults. Keys, toolbars and settings that you had before the installation do not come back."
    )
    report("Please note:", notes)
    if a.dry_run:
        return dry(a)
    ch = fo.changes()
    rec = [
        {
            "path": r,
            "kind": "file",
            "before": sha(files[r]),
            "after": sha(b),
            "disk": sha(files[r]),
            "record": None,
        }
        for r, b in ch.items()
    ]
    m = new_backup(
        fo,
        {r: files[r] for r in ch},
        variant="none",
        files=rec,
        folders=[
            *(x + y for x in (SCRIPTS, Before.SCRIPTS) for y in ("", "/panels")),
            "Data/toolbar_icons/150",
            "Data/toolbar_icons/200",
            "Data/" + PICTURES,
            "Data/" + Before.PICTURES,
        ],
    )
    swap_in(fo, a, m, "removed", True)
    clean(root, m)
    retire(root, m, "removed")
    a.touched = False
    code = verify(fo, a)
    print(f"Done. The files as they were just now are in {m['dir']}")
    return code


def status(a):
    root = a.resource
    print("Resource folder:", root)
    u = users(root)
    print("REAPER is running with it." if u else "REAPER is not running with it.")
    if not os.path.isfile(os.path.join(root, "reaper.ini")):
        print("There is no reaper.ini: this is not a resource folder of REAPER.")
    if t := advice(root):
        print(t)
    try:
        olds, bad = installation(root) if os.path.isdir(root) else ([], [])
    except Stop as e:
        print(e)
        return 0
    ignored(bad)
    m = olds[0] if olds else None
    if not m:
        print("Not installed.")
    else:
        out = [t for k, t in OPTIONS.items() if not options(m)[k]]
        print(
            f"Installed: {m['variant']}, {m['time']}"
            + (f", without {', '.join(out)}" if out else "")
            + (
                ""
                if m["state"] == "installed" and len(olds) == 1
                else ". INTERRUPTED: run install or uninstall again"
            )
        )
        fo = Folder(root)
        bad = []
        for f in m["files"]:
            cur = fo.disk(f["path"])
            h = sha(cur)
            if h == f["after"]:
                continue
            if cur is None:
                bad.append(f["path"] + " is missing")
            elif f["kind"] == "file":
                bad.append(f["path"] + " was changed")
            elif f["kind"] == "settings":
                i = Ini(cur)
                d = [
                    f"{k}={i.get(s, k)} (installed: {v})"
                    for s, k, v, *_ in f["record"]
                    if i.get(s, k) != v
                ]
                if d:
                    bad.append(f["path"] + ": " + ", ".join(d))
            elif f["kind"] == "keys":
                have = {f"{k} {i}": c for k, i, c in map(kb_parse, lines(cur)) if k}
                d = sum(have.get(n, "-") != c for n, c in f["record"]["mine"].items())
                if d:
                    bad.append(f"{f['path']}: {d} entries were changed or removed")
            elif (
                f["kind"] == "startup"
                and BEGIN.encode() not in cur
                and OLD_BEGIN.encode() not in cur
            ):
                bad.append(f["path"] + ": the start block is gone")
            elif f["kind"] == "menus":
                s = {n.lower(): l for n, l in Menus.split(cur) if n}
                d = [
                    n
                    for n, t in f["record"]["mine"]
                    if not Menus.same(s.get(n.lower(), []), t.splitlines())
                ]
                if d:
                    bad.append(f"{f['path']}: changed: " + ", ".join(d))
        report("Changed since then:", bad)
        if not bad:
            print("All parts are in place.")
        print("Backup:", m["dir"])
    i = Ini(Folder(root).disk("reaper.ini"))
    d = [
        f"{k}={i.get('reaper', k)}, the mixer is drawn for {v}"
        for k, v in EXPECTED.items()
        if i.get("reaper", k) not in (None, str(v))
    ]
    report("Mixer preferences that differ from the factory values:", d)
    return 0


@contextlib.contextmanager
def alone(a):
    """one installer at a time: a lock on the folder itself. Nothing is created for it, and it ends with this program, however that ends"""
    fd = None
    if a.command != "status" and not a.dry_run and fcntl:
        try:
            fd = os.open(a.resource, os.O_RDONLY | os.O_DIRECTORY)
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            os.close(fd)
            raise Stop(
                "Another install.py is working in this folder. Wait until it has finished, then try again."
            ) from None
        # no such folder: said later; a disk without locks: the look at the files before each change
        # has to do
        except OSError:
            pass
    try:
        yield
    finally:
        if fd is not None:
            os.close(fd)


def main(argv=None):
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    p.add_argument("command", choices=["install", "status", "uninstall"])
    p.add_argument("--variant", choices=list(VARIANTS))
    p.add_argument("--resource", default=usual())
    p.add_argument("--dry-run", action="store_true")
    # None: as installed
    for n in OPTIONS:
        p.add_argument("--no-" + n, dest=n, action="store_false", default=None)
        p.add_argument("--" + n, dest=n, action="store_true", default=None)
    p.add_argument("--wait", action="store_true")
    p.add_argument("--without-backup", action="store_true")
    a = p.parse_args(argv)
    a.resource = os.path.abspath(os.path.expanduser(a.resource))
    a.touched = False
    a.asked = {k: getattr(a, k) for k in ("variant", *OPTIONS)}
    if a.without_backup and a.command != "uninstall":
        p.error("--without-backup belongs to uninstall")
    try:
        with alone(a):
            for _ in range(8):
                try:
                    return {"install": install, "status": status, "uninstall": uninstall}[
                        a.command
                    ](a)
                except Changed as e:
                    print(
                        f"Another program changed {e} in this moment, starting over with the new content."
                    )
        raise Stop("Another program changes the files again and again. Close it first.")
    except Stop as e:
        t = str(e)
    except OSError as e:
        n = e.filename2 or e.filename or "a file"
        t = (
            f"{n}: {e.strerror}."
            if e.errno != errno.EISDIR
            else f"{n} is a folder, but a file belongs there. Move it away first."
        )
        t += {
            errno.ENOSPC: " Free some space first.",
            errno.EDQUOT: " Free some space first.",
            errno.EROFS: " The disk is mounted read-only.",
        }.get(
            e.errno,
            " Correct the access rights first (ls -l shows them)."
            if e.errno in (errno.EACCES, errno.EPERM)
            else "",
        )
    except KeyboardInterrupt:
        t = "Interrupted."
    except Exception as e:
        t = f"A mistake in install.py, please report it: {type(e).__name__}: {e} (line {traceback.extract_tb(e.__traceback__)[-1].lineno})."
    if a.command != "status":
        t += "\n" + (
            f"The {a.command} stopped in the middle. Nothing is lost: when the problem is solved, run the same command again"
            + (', or "install.py uninstall" to go back.' if a.command == "install" else ".")
            if a.touched
            else "Nothing was changed."
        )
    print(t, file=sys.stderr)
    return 2


if __name__ == "__main__":
    # a strange path must not stop the installation at a message
    sys.stdout.reconfigure(errors="backslashreplace")
    sys.exit(main())
