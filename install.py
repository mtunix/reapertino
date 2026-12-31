#!/usr/bin/env python3
"""Installs ReaPertino, a theme with keys and panels in the style of Logic Pro, into REAPER, and
takes it out again.

  python3 install.py install [--variant classic|dark13] [--logic 11.2|12.3] [--dry-run]
                             (first time: classic; later: the variant that is installed)
  python3 install.py status
  python3 install.py uninstall [--dry-run]

Options:
  --logic 11.2|12.3  whose keys the classic variant gets (first time: 11.2). Six differ: Undo
                     History and the zoom of single tracks
  --resource DIR     REAPER's resource folder. Default: ~/.config/REAPER, on macOS
                     ~/Library/Application Support/REAPER, on Windows %APPDATA%\\REAPER
  --no-panels        only the look, no scripts at all. The control bar then has only the buttons
                     that REAPER can do itself. Keys, mouse actions and menus call our scripts, so
                     they are left out too
  --no-keys          leave the keyboard as it is
  --no-mouse         leave the mouse as it is
  --no-menus         keep your menus and toolbars
  --no-prefs         leave the settings alone that change how REAPER works
  --no-level         REAPER's own meters in the track headers. They cross the round thumb of the
                     volume, but need less processing power than ours
  --no-startup       do not start the helpers (control bar, track icons) with REAPER
  --wait             wait until no REAPER uses the folder
  --without-backup   (uninstall only) for a lost or damaged backup: takes out what belongs to this
                     project, and sets the preferences that still have its values to REAPER's
                     defaults. Your older settings cannot come back then.
  Installing again keeps the variant, the choice of --logic and what was left out before;
  --panels, --keys, --mouse, --menus, --prefs, --level and --startup add those parts again.

Close REAPER first: it rewrites its files when it quits.

How it works: the new content of every file is worked out first, then the old files go into one
dated folder under "ReaPertino-Backups" together with manifest.json, then the files are swapped in
one by one. uninstall gives back the old bytes. A file that REAPER or you changed since the
installation keeps its changes, only the entries of this project leave it. After an interruption
(power cut, full disk) simply run install or uninstall again. Installing again, or the other
variant, replaces the installation.
"""

# This file, from top to bottom:
#
#   What gets installed       the files of this project, fitted to the system and to the REAPER
#   The resource folder       reading and writing. All changes wait in a Folder until the end
#   Backups                   the dated folders and their manifest.json
#   Undoing an installation
#   Writing the changes
#   Messages
#   install
#   uninstall
#   uninstall --without-backup
#   status
#   The command line
#
# The folder installer/ holds the parts that stand on their own. The settings of REAPER that are
# changed are listed in installer/preferences.py.

import argparse
import contextlib
import datetime
import errno
import io
import json
import os
import re
import shutil
import subprocess  # noqa: F401  (the tests replace install.subprocess.run)
import sys
import time
import traceback
import zipfile

from installer.merge import (
    BEGIN,
    CALL,
    KINDS,
    OLD_BEGIN,
    OLD_CALL,
    STAYS,
    SWITCHED,
    Keys,
    Menus,
    Note,
    Startup,
    is_our_script,
    kb_parse,
    key_entries,
    same_setting,
)
from installer.messages import install_messages, text
from installer.names import (
    ALWAYS,
    BACKUPS,
    CLASSIC_KEY_MAPS,
    DATA,
    EFFECTS,
    FILE,
    HELPER,
    ID,
    INI_FILE,
    KEY_FILE,
    MENU_FILE,
    MOUSE_FILE,
    PICTURES,
    SCRIPTS,
    SHARED,
    STARTUP,
    STATE_FILE,
    THEMES,
    TMP,
    VARIANTS,
    VOICE,
    Before,
    is_our_command,
    renamed,
)
from installer.older_reaper import NEW, advice, older_keys, older_menus, version
from installer.preferences import (
    EXPECTED,
    BITS_OF_GROUPS,
    GROUPS,
    PREFS,
    bit_rule,
    place,
    scaled_value,
    screen_scale,
)
from installer.running import users, usual
from installer.text import Ini, join, lines, read_file, sha
from installer.user_menus import (
    close_menu_windows,
    count_dead,
    dead_menus,
    dead_text,
    menu_bar,
    menu_edits,
)

try:
    import fcntl
except ImportError:
    fcntl = None  # Windows

# Not needed here, but the tests reach these through this file
from installer.merge import END  # noqa: E402, F401
from installer.older_reaper import older  # noqa: E402, F401
from installer.running import elsewhere, listed  # noqa: E402, F401

HERE = os.path.dirname(os.path.abspath(__file__))

# Our files in the project, build.py makes them. The two looks have the same file names, so only one
# can be installed at a time. The names in the resource folder are in installer/names.py.
ICONS = {"classic": "dist/toolbar_icons", "dark13": "dist/toolbar_icons-dark13"}
# pictures and colours of our panels, and there too the colours of the windows of our MIDI effects
PANELS = {"classic": "dist/panels", "dark13": "dist/panels-dark13"}
EFFECT_COLOURS = "reapertino_midi_colours.jsfx-inc"
# with our keys (True) and without them: REAPER does not know most of our scripts then
MENUS = {True: "dist/reaper-menu.ini", False: "dist/reaper-menu-nokeys.ini"}

# The parts that can be left out with --no-keys and so on, and what a message calls them. "panels"
# are our scripts, all of them
OPTIONS = {
    "panels": "buttons and panels",
    "keys": "keys",
    "mouse": "mouse actions",
    "menus": "menus and toolbars",
    "prefs": "behaviour of REAPER",
    "level": "level behind the volume thumb",
    "startup": "start script",
}
# These call our scripts, so they need the part "panels"
SCRIPTED = ("keys", "mouse", "menus", "level", "startup")
# the theme shows REAPER's own meters when this script is missing
LEVEL_SCRIPT = "reapertino_header_level.lua"
# Pictures of the theme: the thumb of the volume with the level behind it, and the one for REAPER's
# own meter, which goes across it. See theme/parts/tcp.py
THUMB, THUMB_ACROSS = "tcp_volthumb.png", "reapertino_thumb_across.png"


class Stop(Exception):
    """a problem that the user has to solve"""


class Changed(Exception):
    """a file changed on the disk after it was read"""


# ---------------- What gets installed ----------------


def options(manifest):
    """the variant, the version of Logic for its keys and the parts of this installation. None:
    those of a first one"""
    if manifest is None:
        return {"variant": "classic", "logic": "11.2", **dict.fromkeys(OPTIONS, True)}
    # the records of earlier versions do not name the parts, but their files tell them
    records = {f["kind"]: f["record"] for f in manifest["files"] if f["path"] != INI_FILE}
    keys = records.get("keys") or {"mine": ()}
    not_ours = keys.get("extra", [])
    chosen = {
        "variant": manifest["variant"] if manifest["variant"] in VARIANTS else "classic",
        "logic": "11.2",
        "panels": True,
        "prefs": True,
        "menus": "menus" in records,
        "keys": any(name.startswith("KEY") and name not in not_ours for name in keys["mine"]),
        "mouse": "settings" in records,
        "startup": "startup" in records,
    }
    for name, value in manifest.get("options", {}).items():
        if name in OPTIONS or (name == "logic" and value in CLASSIC_KEY_MAPS):
            chosen[name] = value
    # the records of 1.0.7 and older do not have it. It needs the scripts
    chosen.setdefault("level", chosen["panels"])
    return chosen


def choose(args, old):
    """what the command line does not say stays as it is installed; returns whether nothing differs
    from that"""
    installed = options(old)
    for name, value in installed.items():
        asked = args.asked[name]
        setattr(args, name, value if asked is None else asked)
    choose_panels(args, had_panels=installed["panels"])
    check_logic(args)
    return all(getattr(args, name) == value for name, value in installed.items())


def choose_panels(args, had_panels):
    """without the scripts there is nothing that calls them, and a part that calls them brings them
    along"""
    needed_by = [name for name in SCRIPTED if args.asked[name]]
    if args.asked["panels"] is False and needed_by:
        raise Stop(
            f"--no-panels does not go together with --{needed_by[0]}: that part needs the scripts."
        )
    if needed_by:
        args.panels = True
    if args.panels and not had_panels:
        # they were only left out because the scripts were
        for name in ("startup", "level"):
            if args.asked[name] is None:
                setattr(args, name, True)
    if not args.panels:
        for name in SCRIPTED:
            setattr(args, name, False)


def check_logic(args):
    """--logic must have an effect"""
    if args.asked["logic"] and args.variant != "classic":
        raise Stop(
            f"--logic belongs to the classic variant, {args.variant} has the keys of Logic 13. "
            "Add --variant classic."
        )
    if args.asked["logic"] and not args.keys:
        raise Stop("--logic chooses between keys, but they are left out. Add --keys.")


def key_map(variant, logic):
    """where the key map stands in this project"""
    name = CLASSIC_KEY_MAPS[logic] if variant == "classic" else VARIANTS[variant]
    return f"dist/KeyMaps/{name}.ReaperKeyMap"


def keys_title(variant, logic):
    """what a message calls the keys: only classic has a choice"""
    return f"keys of Logic {logic}" if variant == "classic" else OPTIONS["keys"]


def chosen_parts(args):
    """a sentence about the parts that are installed and those that are left out"""
    titles = {**OPTIONS, "keys": keys_title(args.variant, args.logic)}
    parts = ["look"] + [title for name, title in titles.items() if getattr(args, name)]
    left_out = [
        f"{title} (--{name} adds them)"
        for name, title in OPTIONS.items()
        if not getattr(args, name)
    ]
    sentence = f"Parts: {', '.join(parts)}."
    if left_out:
        sentence += f" Left out: {', '.join(left_out)}."
    return sentence


def source(rel, look=False, alone=False, across=False):
    """a file of this project as this system needs it, None when it does not exist.
    look: the theme for a REAPER without our scripts. alone: also without our preferences, as
    ReaPack installs it. across: the theme for REAPER's own meters in the track headers, which go
    across the thumb of the volume"""
    content = read_file(os.path.join(HERE, rel))
    if content is not None and (look or alone):
        content = theme_without_scripts(rel, content, alone)
    if content is not None and (look or alone or across):
        content = theme_with_meter_across(content)
    return None if content is None else fitted(rel, content)


def theme_without_scripts(rel, theme, alone):
    """None when a file is missing. theme/build.py makes the layout for it, and the pictures and
    colours that are others when our preferences are missing too"""
    layout = source(rel.replace(".ReaperThemeZip", ".look.txt"))
    others = source(rel.replace(".ReaperThemeZip", ".alone.zip")) if alone else None
    if layout is None or (alone and others is None):
        return None
    new_files = {}
    if alone:
        with zipfile.ZipFile(io.BytesIO(others)) as z:
            new_files = {name: z.read(name) for name in z.namelist()}

    def changed(name, content):
        if name in new_files:
            return new_files[name]
        return layout if name.endswith("rtconfig.txt") else content

    return with_changed_files(theme, changed)


def theme_with_meter_across(theme):
    """the thumb that fits to a meter on top of it, from the same folder of the theme"""
    with zipfile.ZipFile(io.BytesIO(theme)) as z:
        thumbs = {
            name.replace(THUMB_ACROSS, THUMB): z.read(name)
            for name in z.namelist()
            if name.endswith(THUMB_ACROSS)
        }
    return with_changed_files(theme, lambda name, content: thumbs.get(name) or content)


def with_changed_files(archive, changed):
    """a zip file again. changed: name, content -> new content"""
    old = zipfile.ZipFile(io.BytesIO(archive))
    result = io.BytesIO()
    with zipfile.ZipFile(result, "w") as new:
        for entry in old.infolist():
            new.writestr(entry, changed(entry.filename, old.read(entry)))
    return result.getvalue()


# The display of the control bar needs a font whose digits all have one width. These systems have no
# Noto Mono, but these fonts, and they are as wide
DIGITS = {"darwin": "Menlo", "win32": "Lucida Console"}


def fitted(rel, content):
    """a file of dist/ for this system. They are made for Linux"""
    if sys.platform not in DIGITS:
        return content
    if rel.endswith(".ReaperKeyMap") and sys.platform == "win32":
        return keys_for_windows(content)
    if rel.endswith(".ReaperThemeZip"):
        return theme_for_system(content)
    return content


def keys_for_windows(keymap):
    """On Windows there are no keys for ! # @ together with Ctrl+Win. There it is the number key and
    Shift"""
    number_keys = {33: 49, 35: 51, 64: 50}

    def with_number(match):
        # 5: a key code follows, and Shift
        return b"KEY %d %d " % (int(match[1]) | 5, number_keys[int(match[2])])

    return re.sub(rb"(?m)^KEY (40|56) (33|35|64) ", with_number, keymap)


def theme_for_system(theme):
    def font_name(name):
        """as it stands in the theme: 32 bytes, in hexadecimal digits"""
        return name.encode().ljust(32, b"\0").hex().upper()

    def with_our_font(match):
        digits = match[1].decode().replace(font_name("Noto Mono"), font_name(DIGITS[sys.platform]))
        font = bytearray.fromhex(digits)
        # the last byte is a checksum
        font[-1] = sum(font[:-1]) & 255
        return b"trans_font=" + font.hex().upper().encode()

    def changed(name, content):
        if name.endswith(".ReaperTheme"):
            return re.sub(rb"(?m)^trans_font=([0-9A-F]+)", with_our_font, content)
        # Lucida Console has less room above the digits
        if name.endswith("rtconfig.txt") and sys.platform == "win32":
            tall_digits = rb"(?m)^(define_parameter lgTallDigits '[^']*') 0 "
            return re.sub(tall_digits, rb"\1 1 ", content)
        return content

    return with_changed_files(theme, changed)


def mouse():
    """[[section, key, action, "set"]] for reaper-mouse.ini: the table MOUSE of
    scripts/reapertino_core_setup.lua"""
    script = source("scripts/reapertino_core_setup.lua")
    if script is None:
        raise Stop(
            f"{HERE}/scripts/reapertino_core_setup.lua is missing: "
            "install.py needs the whole project folder around it."
        )
    _, _, table = script.decode().partition("local MOUSE = {")
    table = table.partition("\n}")[0]
    rows = re.findall(r'\{\s*"(MM_CTX_\w+)",\s*(\d+),\s*"([^"]+)"', table)
    return [[context, "mm_" + number, action, "set"] for context, number, action in rows]


class Parts:
    """collects what gets installed"""

    def __init__(self, resource):
        self.resource = resource
        # unknown: as new as it can be
        self.reaper = version(resource) or (99, 0)
        self.files = []  # (path in the resource folder, kind, data). kind: "file", or one of KINDS
        self.missing = []  # messages about files that were not built

    def add(self, target, kind, data):
        self.files.append((target, kind, data))

    def skip(self, rel, what="skipped"):
        self.missing.append(f"{rel} does not exist, {what}")

    def copy(self, rel, target, **which):
        """which: for source(). Returns the content, None when the file does not exist"""
        content = source(rel, **which)
        if content is None:
            self.skip(rel)
            return None
        if rel.endswith(".ReaperKeyMap"):
            content = older_keys(content, self.reaper)
        self.add(target, "file", content)
        return content

    def copy_pictures(self, rel, target):
        root = os.path.join(HERE, rel)
        found = False
        for folder, _, names in sorted(os.walk(root)):
            for name in sorted(names):
                if name.endswith(".png"):
                    picture = os.path.relpath(os.path.join(folder, name), root)
                    self.copy(f"{rel}/{picture}", f"{target}/{picture}")
                    found = True
        if not found:
            self.skip(rel)


def wanted(args, resource):
    """([(path in the resource folder, kind, data)], messages about parts that do not exist)"""
    parts = Parts(resource)
    name = VARIANTS[args.variant]
    theme = f"ColorThemes/{name}.ReaperThemeZip"

    # stops here when the project folder is not complete
    mouse()
    # the start script starts the helper that tells the levels. Without it REAPER's own meters show
    across = not (args.level and args.startup)
    has_theme = parts.copy("dist/" + theme, theme, look=not args.panels, across=across) is not None
    # the colours of REAPER's own windows; on macOS and Windows the system draws them
    if sys.platform not in DIGITS:
        parts.copy(f"dist/libSwell-{args.variant}.colortheme", "libSwell-user.colortheme")
    if args.menus:
        parts.copy_pictures(ICONS[args.variant], "Data/toolbar_icons")
    if args.panels:
        parts.copy_pictures("dist/" + PICTURES, "Data/" + PICTURES)
    has_menus = args.menus and add_menus(parts, args)
    if args.panels:
        add_scripts(parts, args)
        add_keys(parts, args)
    if args.mouse:
        parts.add(MOUSE_FILE, "settings", mouse())
    settings = preferences(args, resource, theme if has_theme else None)
    if args.menus and not has_menus:
        settings = [setting for setting in settings if setting[1] not in GROUPS["menus"]]
    parts.add(INI_FILE, "settings", settings)
    return parts.files, parts.missing


def preferences(args, resource, theme):
    """[[section, key, value, how]] for reaper.ini"""
    scale = screen_scale(Ini(read_file(os.path.join(resource, INI_FILE))))
    left_out = {key for part, keys in GROUPS.items() if not getattr(args, part) for key in keys}
    bits_left_out = {}
    for part, bits in BITS_OF_GROUPS.items():
        if not getattr(args, part):
            bits_left_out.update(bits)
    settings = [
        [*place(key), scaled_value(key, value, scale) & ~bits_left_out[key], how]
        if key in bits_left_out
        else [*place(key), scaled_value(key, value, scale), how]
        for key, value, how, _ in PREFS
        if key not in left_out
    ]
    if theme:
        path = os.path.join(os.path.realpath(resource), theme)
        # the bytes of the path, see installer/text.py
        settings.append(["reaper", "lastthemefn5", os.fsencode(path).decode("latin-1"), "set"])
    return settings


def add_menus(parts, args):
    """returns whether they exist"""
    menu_file = MENUS[args.keys and source(key_map(args.variant, args.logic)) is not None]
    menus = source(menu_file)
    if menus is None:
        parts.skip(menu_file, "toolbars skipped")
        return False
    parts.add(MENU_FILE, "menus", older_menus(menus, parts.reaper))
    return True


def add_scripts(parts, args):
    for name in names_ending(".lua", "scripts"):
        if name != LEVEL_SCRIPT or args.level:
            parts.copy("scripts/" + name, f"{SCRIPTS}/{name}")
    # when the folder is missing, the message should name the file
    for name in names_ending(".jsfx", "effects") or [VOICE]:
        parts.copy("effects/" + name, f"{EFFECTS}/{name}")
    # what the MIDI effects share, and the colours of their windows
    for name in names_ending(".jsfx-inc", "effects"):
        parts.copy("effects/" + name, f"{EFFECTS}/{name}")
    parts.copy(f"{PANELS[args.variant]}/{EFFECT_COLOURS}", f"{EFFECTS}/{EFFECT_COLOURS}")
    for name in ("look.lua", "sheet-100.png", "sheet-150.png", "sheet-200.png"):
        parts.copy(f"{PANELS[args.variant]}/{name}", f"{SCRIPTS}/panels/{name}")
    helper = parts.copy("menus/" + HELPER, f"{SCRIPTS}/{HELPER}")
    if helper is not None and args.startup:
        parts.add(STARTUP, "startup", None)


def names_ending(ending, folder):
    """the sorted names of these files in a folder of this project, none when it does not exist"""
    path = os.path.join(HERE, folder)
    if not os.path.isdir(path):
        return []
    return sorted(name for name in os.listdir(path) if name.endswith(ending))


def add_keys(parts, args):
    keymap = key_map(args.variant, args.logic)
    if args.keys:
        entries = parts.copy(keymap, f"KeyMaps/{VARIANTS[args.variant]}.ReaperKeyMap")
    else:
        entries = scripts_without_keys(source(keymap) or b"", args.mouse)
    if entries:
        parts.add(KEY_FILE, "keys", entries)


def scripts_without_keys(keymap, with_mouse):
    """the lines of a key map that make scripts known to REAPER: those in our menus and those of the
    mouse actions"""
    names = [ALWAYS]
    if with_mouse:
        prefix = f"_{ID[0]}_"
        actions = [action for _, _, action, _ in mouse()]
        names += [a.removeprefix(prefix) + " " for a in actions if a.startswith(prefix)]
    needed = re.compile(rf"SCR .* {ID[0]}_({'|'.join(names)})")
    return join([line for line in lines(keymap) if needed.match(line)])


# ---------------- The resource folder ----------------

# The access rights of a new file are what the system would give it
UMASK = os.umask(0o77)
os.umask(UMASK)
ENOUGH_SPACE = 2_000_000


class Folder:
    """The resource folder with all changes that are planned. Nothing is written here, see
    commit()"""

    def __init__(self, root):
        self.root = root
        self.new = {}  # path -> new content, None: the file goes
        self.seen = {}  # path -> content when it was read first

    def path(self, rel):
        return os.path.join(self.root, rel)

    def disk(self, rel):
        """the content as it was when it was read first"""
        if rel not in self.seen:
            self.seen[rel] = read_file(self.path(rel))
        return self.seen[rel]

    def read(self, rel):
        """the content with the planned changes"""
        return self.new[rel] if rel in self.new else self.disk(rel)

    def write(self, rel, content):
        self.new[rel] = content

    def changes(self):
        return {rel: content for rel, content in self.new.items() if content != self.disk(rel)}

    def unchanged(self, rel):
        """raises Changed when another program wrote this file since it was read"""
        if read_file(self.path(rel)) != self.disk(rel):
            raise Changed(rel)

    def mode(self, rel):
        """the access rights of a file, None when there is none"""
        try:
            return os.stat(self.path(rel)).st_mode & 0o7777
        except OSError:
            return None

    def names(self, rel):
        """the sorted names in one of its folders, none when that does not exist"""
        path = self.path(rel)
        return sorted(os.listdir(path)) if os.path.isdir(path) else []


def write_file(path, content, mode=None):
    """swaps the whole file at once. A link stays a link, the access rights stay (mode: those of a
    new file)"""
    path = os.path.realpath(path)
    temporary = path + TMP
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(temporary, "wb", opener=lambda p, flags: os.open(p, flags, 0o600)) as f:
            f.write(content)
            f.flush()
            os.fsync(f.fileno())
        if os.path.exists(path):
            mode = os.stat(path).st_mode & 0o7777
        elif mode is None:
            mode = 0o666 & ~UMASK
        os.chmod(temporary, mode)
        os.replace(temporary, path)
    except OSError as e:
        try:
            os.remove(temporary)
        except OSError:
            pass
        # the message should name the file itself
        raise OSError(e.errno, e.strerror, path) from e


def parents(rel):
    """a/b/c -> [a/b, a]"""
    result = []
    folder = os.path.dirname(rel)
    while folder:
        result.append(folder)
        folder = os.path.dirname(folder)
    return result


def possible(folder):
    """finds before the first change what would stop it in the middle"""
    size = 0
    for rel in [*folder.changes(), BACKUPS + "/x"]:
        # each file is written twice: into the backup and into its place
        size += 2 * len(folder.new.get(rel) or b"")
        check_place(folder, rel)
    free = shutil.disk_usage(folder.root).free
    if free < size + ENOUGH_SPACE:
        raise Stop(
            f"The disk with {folder.root} is full: {free // 1000} kB are free, about "
            f"{(size + ENOUGH_SPACE) // 1000} kB are needed."
        )


def check_place(folder, rel):
    """can this file be written?"""
    path = folder.path(rel)
    target = os.path.realpath(path)
    parent = os.path.dirname(target)
    for link in (path, *map(folder.path, parents(rel))):
        needed = parent if link == path else link
        if os.path.islink(link) and not os.path.isdir(needed):
            raise Stop(
                f"{link} is a link to {os.path.realpath(link)}, and that folder does not exist. "
                "Repair or remove the link first."
            )
    if os.path.isdir(target):
        raise Stop(f"{target} is a folder, but a file belongs there. Move it away first.")
    while not os.path.lexists(parent):
        parent = os.path.dirname(parent)
    if not os.path.isdir(parent):
        raise Stop(f"{parent} is a file, but a folder belongs there. Move it away first.")
    if not os.access(parent, os.W_OK | os.X_OK):
        raise Stop(f"The folder {parent} is write-protected. Allow writing first (chmod u+w).")


# ---------------- Backups ----------------
# ReaPertino-Backups/2027-01-31_120000/before/...        the old files
# ReaPertino-Backups/2027-01-31_120000/manifest.json     what was done:
#
#   state     one of STATES
#   number    1, 2, 3 ... gives the order of installations. Clocks can be wrong
#   time, variant, options
#   files     [{path, kind, before, after, disk, record}]. kind: "file", or one of KINDS with its
#             record. The others are checksums. before: the file without us, after: the new one,
#             disk: what was there. before and disk differ when another installation is replaced
#   folders   those that did not exist before
#   kept      [[message, path]] of versions of the user that are only in an older backup
#   edited    what menu_edits() returned
#   left      after uninstall: files of ours that the user changed, and that stayed

# "preparing": nothing was touched yet. "replaced": by a later installation. "removed": with
# --without-backup
STATES = (
    "preparing",
    "installing",
    "installed",
    "uninstalling",
    "uninstalled",
    "replaced",
    "removed",
)
# As long as a manifest has one of these states, its changes are in the resource folder
ACTIVE_STATES = ("installing", "installed", "uninstalling")


def backups(root):
    """all backup folders, also those from before the project had its name"""
    result = []
    for name in (Before.BACKUPS, BACKUPS):
        folder = os.path.join(root, name)
        if os.path.isdir(folder):
            result += [os.path.join(folder, backup) for backup in sorted(os.listdir(folder))]
    return result


def check_manifest(manifest):
    """raises one of DAMAGED when something in it is not as it should be"""
    if manifest["state"] not in STATES:
        raise ValueError
    if not all(isinstance(manifest[key], str) for key in ("variant", "time")):
        raise ValueError
    if not all(isinstance(manifest.get(key, {}), dict) for key in ("options", "edited")):
        raise ValueError
    for f in manifest["files"]:
        if not {"path", "kind", "before", "after", "disk", "record"} <= f.keys():
            raise KeyError
        path = f["path"]
        if os.path.isabs(path) or ".." in path.split("/"):
            raise ValueError
        if f["kind"] == "file":
            continue
        if f["kind"] not in KINDS:
            raise ValueError
        KINDS[f["kind"]].ids(f["record"])


DAMAGED = (ValueError, KeyError, TypeError, AttributeError, IndexError)


def manifests(root):
    """(readable manifests, oldest first; backup folders with a damaged one)"""
    good = []
    bad = []
    for backup in backups(root):
        content = read_file(os.path.join(backup, "manifest.json"))
        if content is None:
            continue
        try:
            manifest = json.loads(content.decode("utf-8"))
            check_manifest(manifest)
            manifest["dir"] = backup
            good.append(manifest)
        except DAMAGED:
            bad.append(backup)
    good.sort(key=lambda manifest: (manifest.get("number", 0), manifest["dir"]))
    return good, sorted(bad)


def actives(root):
    return [manifest for manifest in manifests(root)[0] if manifest["state"] in ACTIVE_STATES]


def active(root):
    """the manifest of what is installed, None when nothing is"""
    return (actives(root) or [None])[-1]


def retire(root, but, state="replaced"):
    """no installation is active any more except this one"""
    for manifest in actives(root):
        if manifest["dir"] != but["dir"]:
            manifest["state"] = state
            save(manifest)


def save(manifest):
    content = {key: value for key, value in manifest.items() if key != "dir"}
    path = os.path.join(manifest["dir"], "manifest.json")
    write_file(path, json.dumps(content, indent=1).encode(), 0o600)


def file_entry(rel, kind, before, after, on_disk, record=None):
    """a file as the manifest describes it. The contents become checksums"""
    return {
        "path": rel,
        "kind": kind,
        "before": sha(before),
        "after": sha(after),
        "disk": sha(on_disk),
        "record": record,
    }


def new_backup(folder, before, **fields):
    """makes a new dated folder with the old files (path -> content) and returns its manifest"""
    root = os.path.join(folder.root, BACKUPS)
    os.makedirs(root, mode=0o700, exist_ok=True)
    os.chmod(root, 0o700)
    now = datetime.datetime.now()
    first_choice = path = os.path.join(root, now.strftime("%Y-%m-%d_%H%M%S"))
    count = 1
    while os.path.exists(path):
        count += 1
        path = f"{first_choice}_{count}"
    os.mkdir(path, 0o700)
    numbers = [manifest.get("number", 0) for manifest in manifests(folder.root)[0]]
    manifest = {
        "dir": path,
        "state": "preparing",
        "number": max(numbers, default=0) + 1,
        "time": now.isoformat(" ", "seconds"),
        **fields,
    }
    try:
        save(manifest)
        for rel, content in before.items():
            if content is not None:
                write_file(os.path.join(path, "before", rel), content, folder.mode(rel) or 0o600)
    except BaseException:
        shutil.rmtree(path, ignore_errors=True)
        raise
    return manifest


def count_our_keys(content):
    """how many keys and scripts of this project are in a reaper-kb.ini"""
    count = 0
    for kind, name, command in map(kb_parse, lines(content)):
        if kind == "SCR" and is_our_script(name) or kind == "KEY" and is_our_command(command):
            count += 1
    return count


def traces(root, good):
    """what belongs to this project in the folder, without looking at an active manifest. good: all
    readable ones"""
    folder = Folder(root)
    found = []
    left_there = {rel for manifest in good for rel in manifest.get("left", [])}
    start_script = (folder.disk(STARTUP) or b"").decode("latin-1")
    if any(x in start_script for x in ("-- BEGIN ReaPertino", OLD_BEGIN, CALL, OLD_CALL)):
        found.append(f"the start block in {STARTUP}")
    for place_of_scripts in (SCRIPTS, Before.SCRIPTS):
        scripts = [
            name
            for name in folder.names(place_of_scripts)
            if name.startswith(FILE)
            and name.endswith(".lua")
            and f"{place_of_scripts}/{name}" not in left_there
        ]
        if scripts:
            found.append(f"{len(scripts)} scripts in {place_of_scripts}")
    entries = count_our_keys(folder.disk(KEY_FILE) or b"")
    if entries:
        found.append(f"{entries} entries in {KEY_FILE}")
    # the theme alone is no sign of an installation: it can be chosen by hand
    theme = Ini(folder.disk(INI_FILE)).get("reaper", "lastthemefn5") or ""
    if found and os.path.basename(theme) in THEMES:
        found.append(f"the theme in {INI_FILE}")
    return found


def installation(root):
    """(the manifests that have to be undone, newest first; damaged ones that do not matter). Stops
    when something is installed and its backup is not usable"""
    good, bad = manifests(root)
    to_undo = [manifest for manifest in good if manifest["state"] in ACTIVE_STATES][::-1]
    # a damaged one that is newer may have been the active one
    newer_bad = [backup for backup in bad if not to_undo or backup > to_undo[0]["dir"]]
    found = [] if to_undo else traces(root, good)
    if found or to_undo and newer_bad:
        raise Stop(no_backup_message(root, newer_bad, found))
    return to_undo, bad


def no_backup_message(root, damaged, found):
    if damaged:
        reason = f"{damaged[-1]}/manifest.json is damaged"
    else:
        reason = f"there is no record of it in {os.path.join(root, BACKUPS)}"
    message = (
        f"ReaPertino is installed here, but {reason}, so your old settings cannot be put back "
        "exactly.\n"
    )
    if found:
        message += f"Found: {', '.join(found)}.\n"
    message += (
        "If you have a copy of the backup folder, put it back and try again. "
        'Otherwise "install.py uninstall --without-backup" takes out everything that\n'
        "belongs to this project and sets the preferences that still have its values to REAPER's "
        "defaults. After that you can install again."
    )
    copies = [os.path.join(backup, "before") for backup in backups(root)]
    copies = [path for path in copies if os.path.isdir(path)]
    if copies:
        message += f"\nOlder copies of your files are still in: {', '.join(copies)}"
    return message


# ---------------- Undoing an installation ----------------


def old_file(manifest, f):
    """the content of a file before the installation, from the backup. None: there was no file"""
    if not f["before"]:
        return None
    path = os.path.join(manifest["dir"], "before", f["path"])
    content = read_file(path)
    if sha(content) != f["before"]:
        problem = "missing" if content is None else "damaged"
        raise Stop(
            f"The backup file {path} is {problem}. Put a good copy there, or use "
            '"install.py uninstall --without-backup", which works without it.'
        )
    return content


def undo_file(folder, manifest, f):
    """puts the state before the installation into folder; returns notes"""
    rel = f["path"]
    current = folder.read(rel)
    checksum = sha(current)
    if checksum == f["before"]:
        return []
    if checksum == f["after"] or checksum == f["disk"]:
        folder.write(rel, old_file(manifest, f))
        return []
    # from here on: somebody changed the file after the installation
    if current is None:
        if f["kind"] == "startup":
            return [Note("", rel, "was deleted after the installation", lost=True)]
        folder.write(rel, old_file(manifest, f))
        return [Note("", rel, "was missing, your old file is back")]
    if f["kind"] == "file":
        return [Note("", rel, STAYS, lost=bool(f["before"]))]
    content, notes = KINDS[f["kind"]].take(current, f["record"])
    nothing_left = not content.strip() and not f["before"]
    folder.write(rel, None if nothing_left else content)
    return notes


def undo(folder, manifest):
    """puts the state before this installation into folder; returns {(file, entry): (note,
    manifest)}"""
    notes = {}
    for f in manifest["files"]:
        for note in undo_file(folder, manifest, f):
            notes[f["path"], note.entry] = note, manifest
    return notes


def undo_all(folder, olds):
    """undo() for these manifests, newest first. An interrupted change of the variant leaves two
    installations: both have to go"""
    our_keys = set()
    for manifest in olds:
        for f in manifest["files"]:
            if f["kind"] == "keys":
                our_keys |= set(f["record"]["mine"].items())
    notes = {}
    for manifest in olds:
        for place_of_note, (note, _) in undo(folder, manifest).items():
            if note.text.startswith(STAYS):
                continue
            # what looks changed to one of the manifests can come from the other one
            if (place_of_note[1], note.value) in our_keys:
                continue
            if note.text == SWITCHED and len(olds) > 1:
                continue
            notes.setdefault(place_of_note, (note, manifest))
    # what really stays is only clear at the end; this second pass changes nothing
    for manifest in olds:
        for place_of_note, (note, _) in undo(folder, manifest).items():
            if note.text.startswith(STAYS):
                notes.setdefault(place_of_note, (note, manifest))
    undo_mistaken_values(folder, olds)
    return notes


def undo_mistaken_values(folder, olds):
    """Up to 1.0.7 a value of ours that REAPER had written in its own form, see same_setting(), was
    taken for one of the user, so an update recorded it as the value before. The records of the
    installations before that update still have the real one"""
    corrected = set()  # (path, section)
    for earlier in updated_ones(folder.root, olds):
        for f in earlier["files"]:
            if f["kind"] != "settings":
                continue
            ini = Ini(folder.read(f["path"]))
            for section, key, ours, before, *_ in f["record"]:
                now = ini.get(section, key)
                if now not in (None, ours, before) and same_setting(key, now, ours):
                    ini.set(section, key, before)
                    corrected.add((f["path"], section))
                    name = key if section == "reaper" else f"[{section}] {key}"
                    forget_message(olds, f"{f['path']}: {name}={now} ")
            for section, _, _, _, _, had_section, *_ in f["record"]:
                if not had_section and (f["path"], section) in corrected:
                    ini.drop_empty(section)
            content = ini.bytes()
            if content != (folder.read(f["path"]) or b""):
                folder.write(f["path"], content if content.strip() or f["before"] else None)


def updated_ones(root, olds):
    """the manifests of the installations that were updated to these, newest first. An uninstall ends
    the row: what was there after it is the user's own"""
    good, _ = manifests(root)
    installed = {manifest["dir"] for manifest in olds}
    result = []
    for manifest in good[::-1]:
        if manifest["state"] == "replaced":
            result.append(manifest)
        elif manifest["dir"] not in installed and manifest["state"] != "preparing":
            break
    return result


def forget_message(olds, beginning):
    """about a version of the user that is only in a backup: it is back"""
    for manifest in olds:
        kept = manifest.get("kept", [])
        manifest["kept"] = [entry for entry in kept if not entry[0].startswith(beginning)]


# ---------------- Writing the changes ----------------

# --wait: no REAPER for so many seconds in a row, and how long it waits for that
QUIET = 3
LIMIT = 1800


def process_list(pids):
    return f"(process {', '.join(map(str, pids))})"


def check_closed(root):
    pids = users(root)
    if pids:
        raise Stop(
            f"REAPER is running with this folder {process_list(pids)}. Close it first, or add "
            "--wait: it would overwrite the changes when it quits."
        )


def ready(args):
    """no REAPER uses the folder; with --wait: for some seconds in a row"""
    if not args.wait:
        check_closed(args.resource)
        return
    quiet_since = None
    end = time.monotonic() + LIMIT
    told = False
    while True:
        now = time.monotonic()
        if users(args.resource):
            quiet_since = None
            if not told:
                print(
                    "Waiting until no REAPER uses the folder (Ctrl+C stops waiting) ...", flush=True
                )
                told = True
        elif quiet_since is None:
            quiet_since = now
        elif now - quiet_since >= QUIET:
            return
        if now > end:
            raise Stop(
                f"REAPER was not closed for {QUIET} seconds in a row during the last "
                f"{LIMIT // 60} minutes. Stop the program that starts it, then try again."
            )
        time.sleep(0.2)


def swap_in(folder, args, manifest, state, settings_first):
    """the last look before the first change, then the changes"""
    try:
        ready(args)
        for rel in folder.seen:
            folder.unchanged(rel)
    except BaseException:
        if manifest["state"] == "preparing":
            shutil.rmtree(manifest["dir"], ignore_errors=True)
        raise
    manifest["state"] = state
    save(manifest)
    args.touched = True
    commit(folder, args, settings_first)


def commit(folder, args, settings_first):
    """swaps the files in. Those that REAPER writes too come together, directly after a look at the
    processes and the disk"""
    changes = folder.changes()

    def swap(rel):
        folder.unchanged(rel)
        path = os.path.realpath(folder.path(rel))
        args.touched = True
        if changes[rel] is None:
            os.remove(path)
        else:
            write_file(path, changes[rel], args.modes.get(rel))

    def swap_shared():
        ready(args)
        for rel in SHARED:
            if rel in folder.seen:
                folder.unchanged(rel)
        for rel in changes:
            if rel in SHARED:
                swap(rel)

    if settings_first:
        swap_shared()
    for rel in changes:
        if rel not in SHARED:
            swap(rel)
    if not settings_first:
        swap_shared()


def verify(folder, args):
    """after the last write: did another program get in between? Returns the exit code"""
    pids = users(folder.root)
    bad = [
        rel for rel, content in folder.changes().items() if read_file(folder.path(rel)) != content
    ]
    if bad:
        print(f"Warning: another program changed {', '.join(bad)} at the same time.")
    if pids:
        print(f"Warning: REAPER was started meanwhile {process_list(pids)}.")
    if bad or pids:
        what_then = (
            "." if args.command == "uninstall" else " and install again if it names changes."
        )
        print(f'When REAPER is closed, look at "install.py status"{what_then}')
    return 1 if bad else 0


def clean(root, manifest):
    """takes out what interrupted runs left behind, and the folders that the installation made, when
    they are empty"""
    good, _ = manifests(root)
    endings = (TMP, Before.TMP)
    unfinished = set()
    for some_manifest in [*good, manifest]:
        for f in some_manifest["files"]:
            path = os.path.realpath(os.path.join(root, f["path"]))
            unfinished |= {path + ending for ending in endings}
    for backup in backups(root):
        for parent, _, names in os.walk(backup):
            unfinished |= {os.path.join(parent, name) for name in names if name.endswith(endings)}
    for path in unfinished:
        if os.path.lexists(path):
            os.remove(path)

    for some_manifest in good:
        if some_manifest["state"] == "preparing":
            shutil.rmtree(some_manifest["dir"], ignore_errors=True)
    for backup in backups(root):
        if os.path.isdir(backup) and not os.listdir(backup):
            os.rmdir(backup)
    # the longest first: a folder in a folder goes before it
    for name in sorted(manifest.get("folders", []), key=len, reverse=True):
        try:
            os.rmdir(os.path.join(root, name))
        except OSError:
            pass


# ---------------- Messages ----------------


def report(title, messages):
    """a title and a list, each line once. Nothing when the list is empty"""
    if messages:
        print(title)
        for message in dict.fromkeys(messages):
            print("  -", message)


def report_damaged(backup_folders):
    title = "Damaged records of older installations, not needed any more:"
    report(title, [folder + "/manifest.json" for folder in backup_folders])


def show(folder):
    """the files that change; for those in subfolders only how many"""
    groups = {}
    for rel in folder.changes():
        group = os.path.dirname(rel) + "/" if "/" in rel else rel
        groups.setdefault(group, []).append(rel)
    for group, files in sorted(groups.items()):
        count = f"  {len(files)} files" if group.endswith("/") else ""
        print(f"  {group}{count}")


def end_of_dry_run(args, backup=True):
    if backup:
        path = os.path.join(args.resource, BACKUPS)
        print(f"The old files would go to a new folder in {path}.")
    pids = users(args.resource)
    if pids:
        print(f"REAPER is running with this folder now {process_list(pids)}: ", end="")
        if args.wait:
            print("the real run would wait for its end.")
        else:
            print("the real run would stop here. Close it first, or add --wait.")
    print("Nothing was changed (--dry-run).")
    return 0


# ---------------- install ----------------


class Merged:
    """The files of an installation, put together with those of the user. Nothing is written yet"""

    def __init__(self, folder):
        self.folder = folder
        self.files = []  # see file_entry()
        self.before = {}  # path -> the content that the backup keeps
        self.notes = {}  # (path, entry) -> Note
        self.ours = set()  # (path, entry) of everything that is ours

    def add(self, rel, kind, data, extra_keys):
        """extra_keys: what own_keys() returned"""
        old = self.folder.read(rel)
        record = None
        if kind == "file":
            new = data
            self.ours.add((rel, ""))
        else:
            if kind == "keys":
                data += extra_keys
            new, record, notes = KINDS[kind].put(old, data)
            self.notes.update({(rel, note.entry): note for note in notes})
            self.ours |= {(rel, entry) for entry in KINDS[kind].ids(record)}
            if kind == "keys":
                record["extra"] = [f"KEY {kb_parse(line)[1]}" for line in lines(extra_keys)]
        self.before[rel] = old
        self.folder.write(rel, new)
        self.files.append(file_entry(rel, kind, old, new, self.folder.disk(rel), record))

    def add_leftovers(self):
        """files of the replaced installation that the new one no longer has. For the manifest: they
        become what they were before it"""
        for rel, content in self.folder.new.items():
            if rel not in self.before:
                self.before[rel] = content
                on_disk = self.folder.disk(rel)
                self.files.append(file_entry(rel, "file", content, content, on_disk))


def install(args):
    if not os.path.isdir(HERE + "/dist"):
        raise Stop(
            "The theme is not built yet. Run this first, it takes about 2 minutes: python3 build.py"
        )
    root = args.resource
    check_resource_folder(root)
    if not args.dry_run:
        ready(args)

    # what is there, and what should be there
    folder = Folder(root)
    olds, damaged = installation(root)
    old = olds[0] if olds else None
    same_options = choose(args, old)
    want, missing = wanted(args, root)
    extra_keys = own_keys(folder, olds, want)

    # out with the old installation, in with the new one
    undone = undo_all(folder, olds)
    take_over(folder)
    edits = menu_edits(folder, olds)
    want, menu_notes = menu_bar(folder, want, edits)
    want = close_menu_windows(folder, want)
    merged = Merged(folder)
    merged.notes = {(MENU_FILE, note.entry): note for note in menu_notes}
    for rel, kind, data in want:
        merged.add(rel, kind, data, extra_keys)
    merged.add_leftovers()
    take_over_state(folder)
    messages, kept = install_messages(folder, merged, undone, extra_keys, olds)

    if not folder.changes() and same_options and len(olds) == 1 and old["state"] == "installed":
        if not args.dry_run:
            clean(root, old)
            move_data(root)
        up_to_date = f"Everything is up to date already: {args.variant} variant in {root}."
        print(" ".join(filter(None, [up_to_date, chosen_parts(args), advice(root)])))
        return 0

    possible(folder)
    announce(args, old)
    show(folder)
    report("Skipped:", missing)
    report("Please note:", messages)
    report_damaged(damaged)
    if args.dry_run:
        return end_of_dry_run(args)

    manifest = new_backup(
        folder,
        merged.before,
        variant=args.variant,
        options={name: getattr(args, name) for name in ("logic", *OPTIONS)},
        folders=new_folders(root, merged.files, olds),
        files=merged.files,
        kept=kept,
        edited=edits,
    )
    swap_in(folder, args, manifest, "installing", settings_first=False)
    manifest["state"] = "installed"
    save(manifest)
    retire(root, manifest)
    clean(root, manifest)
    move_data(root)
    args.touched = False
    code = verify(folder, args)
    print(f"Done. The old files are in {manifest['dir']}")
    has_sws = any(name.startswith("reaper_sws") for name in folder.names("UserPlugins"))
    if args.panels and not has_sws:
        print(
            "The SWS extension is missing: a few keys (count-in, notes, channel strip copy) "
            "need it."
        )
    where_keys_are = " The keys are listed in KEYS.md." if args.keys else ""
    print(
        "Projects you already have keep their own ruler units and track heights." + where_keys_are
    )
    return code


def check_resource_folder(root):
    if not os.path.isdir(root):
        raise Stop(f"{root} does not exist. Start REAPER once, or name the folder with --resource.")
    if not os.path.isfile(os.path.join(root, INI_FILE)):
        raise Stop(
            f"{root} is not a resource folder of REAPER, there is no reaper.ini. Start REAPER "
            "once, or name the right folder with --resource (in REAPER: Options, Show REAPER "
            "resource path)."
        )


def own_keys(folder, olds, want):
    """the user's own shortcuts to scripts of this project, as lines of a key map. They stay when it
    is installed again"""
    new_map = next((data for _, kind, data in want if kind == "keys"), None)
    if new_map is None or not olds:
        return b""
    new = key_entries(new_map)
    records = [f["record"] for m in olds for f in m["files"] if f["kind"] == "keys"]
    ours = {entry for record in records for entry in record["mine"]}
    ours -= {entry for record in records for entry in record.get("extra", [])}
    result = []
    for line in lines(folder.disk(KEY_FILE) or b""):
        kind, name, command = kb_parse(line)
        if kind != "KEY" or not is_our_command(command):
            continue
        entry = f"{kind} {name}"
        section = name.split()[2]
        script = f"SCR {section} {renamed(command)[1:]}"
        if entry not in new and entry not in ours and script in new:
            result.append(renamed(line).rstrip("\r\n") + "\n")
    return join(result)


def take_over(folder):
    """what stays in the files of the user, own toolbars, custom actions, places of windows, gets
    the names of today"""
    for rel in (MENU_FILE, KEY_FILE, MOUSE_FILE, INI_FILE):
        content = folder.read(rel)
        if content is None:
            continue
        new = renamed(content.decode("latin-1")).encode("latin-1")
        if new != content:
            folder.write(rel, new)


def take_over_state(folder):
    """what the panels remember between two starts of REAPER, from before the project had its
    name"""
    content = folder.read(STATE_FILE)
    if content is None or re.search(rb"(?mi)^\[ReaPertino\]", content):
        return
    new = re.sub(rb"(?m)^\[LogicKeys\]", b"[ReaPertino]", content, count=1)
    if new != content:
        folder.write(STATE_FILE, new)


def move_data(root):
    """favourites, own folders, patterns and pages move to the folder with the new name. What is
    there already stays"""
    for old_name, new_name in zip(Before.DATA, DATA):
        old, new = os.path.join(root, old_name), os.path.join(root, new_name)
        if not os.path.isdir(old) or os.path.islink(old):
            continue
        os.makedirs(new, exist_ok=True)
        for name in os.listdir(old):
            if not os.path.lexists(os.path.join(new, name)):
                os.rename(os.path.join(old, name), os.path.join(new, name))
        if not os.listdir(old):
            os.rmdir(old)


def new_folders(root, files, olds):
    """the folders that this installation or one that it replaces has made"""
    needed = {folder for f in files for folder in parents(f["path"])}
    made = {folder for folder in needed if not os.path.isdir(os.path.join(root, folder))}
    made |= {folder for manifest in olds for folder in manifest.get("folders", [])}
    return sorted(made)


def announce(args, old):
    doing = "Would install" if args.dry_run else "Installing"
    line = f"{doing} the {args.variant} variant in {args.resource}"
    if old:
        line += f" (replaces the {old['variant']} installation of {old['time']})"
    print(f"{line}. {chosen_parts(args)}")
    if advice(args.resource):
        print(advice(args.resource))


# ---------------- uninstall ----------------


def uninstall(args):
    if args.without_backup:
        return uninstall_without_backup(args)
    root = args.resource
    olds, damaged = installation(root) if os.path.isdir(root) else ([], [])
    if not olds:
        print(f"Nothing is installed in {root}.")
        report_damaged(damaged)
        return 0
    if not args.dry_run:
        ready(args)
        # it may have changed during --wait
        olds, damaged = installation(root)
    newest = olds[0]
    folder = Folder(root)
    undone = {
        place: (note, manifest)
        for place, (note, manifest) in undo_all(folder, olds).items()
        if note.text != SWITCHED
    }
    menus_that_went = dead_menus(folder, olds, undone)
    possible(folder)
    args.modes = old_modes(olds)
    doing = "Would remove" if args.dry_run else "Removing"
    print(
        f"{doing} the {newest['variant']} installation of {newest['time']}: "
        f"{len(folder.changes())} files go back"
    )
    kept = still_kept(olds, menus_that_went)
    report("Please note:", uninstall_messages(folder, undone, kept))
    report_damaged(damaged)
    if args.dry_run:
        return end_of_dry_run(args, backup=False)

    needed_backups = {manifest["dir"] for note, manifest in undone.values() if note.lost}
    needed_backups |= {path.split("/before/")[0] for path in kept.values()}
    swap_in(folder, args, newest, "uninstalling", settings_first=True)
    clean(root, newest)
    retire(root, newest)
    newest["state"] = "uninstalled"
    newest["left"] = [
        rel for (rel, _), (note, _) in undone.items() if note.what == rel and note.text == STAYS
    ]
    save(newest)
    args.touched = False
    code = verify(folder, args)
    if needed_backups:
        names = ", ".join(sorted(needed_backups))
        print(f"Done. Keep the backup, it has the only copy of what is named above: {names}")
    else:
        print(f"Done. The backup stays in {newest['dir']}, you can delete that folder.")
    return code


def old_modes(olds):
    """{path: access rights} of the files in the backups. The oldest installation comes first, a
    later one counts more"""
    modes = {}
    for manifest in olds[::-1]:
        backup = Folder(os.path.join(manifest["dir"], "before"))
        for f in manifest["files"]:
            modes[f["path"]] = backup.mode(f["path"])
    return modes


def still_kept(olds, menus_that_went):
    """{message: path} of versions of the user that are only in the backup of an earlier
    installation"""
    done = tuple(f"{MENU_FILE}: {Menus.word(name)} " for name in menus_that_went)
    kept = {}
    for manifest in olds:
        for message, path in manifest.get("kept", []):
            if not message.startswith(done):
                kept[message] = path
    return kept


def uninstall_messages(folder, undone, kept):
    messages = []
    for (rel, _), (note, _) in undone.items():
        lost = ". Your older version is only in the backup" if note.lost else ""
        messages.append(text(rel, note) + lost)
    start_script = (folder.read(STARTUP) or b"").decode("latin-1")
    for helper in (HELPER, Before.HELPER):
        if helper in start_script:
            messages.append(
                f"{STARTUP} still names {helper} in a line of yours. That script goes, so take "
                "the line out"
            )
    for message, path in kept.items():
        messages.append(
            f"{message} (from an earlier installation). The older version is only in {path}"
        )
    return messages


# ---------------- uninstall --without-backup ----------------

# Toolbars and menus of earlier versions of this project, as Menus.mark sees them.
# tests/test_install.py says when some are missing here
OLD_MENUS = """
ac57baaceea66864 44ffbec153cb0b41 124b1ad16cb88379 82d213e4a23dd321 36db99d30b9887fe
8581da3f99ad620b 18de65eb67b6c609 44bb257bb46e5504 ee13681bd9cf671c 01583184c099babc
202180ae10f17d9a 22168909a34fa55d a7801ae719523731 0af22a3cf50827d7 db463b63fd591f41
74aef98c18c11829 a079f4b832dcd641 e5c4c515f63168a3 50a47ca3c297dea3 f1c723c86ea8e066
7b04f9a6620e9203 db3bed231a73d04f 1ac887320a0bf788 7a51442dfc89163e bd2a79691baa764c
0b6f8fdf9e4a69d3 ac2e0c3377ca761f 9d2758039c890305 2466ecbe61e25bb8 bdf3da2ddbe8e793
a59301fd9210c542 3f2b00138afbdf3e af277fd1051324ab 3edb2c3faee241b0 d586892284643af7
bb819040ada2186d d492e9c7b44d6893 fb37c5f45db957c4 7a4bbdbbb107c3d8 670cffd8ccee4a32
f488df5e94e78d3e abeb1c5897fa5004 776bf7e765791be8 ad79b302abe3ce06 40729072d497c718
3f6bf9f5ab421ebf c4c0cbfdd3cef677 66f9e9dcd7109708 c3cc748119460a17 7081a1a0b7eb928d
0770b6b710c81113 5d251a4745cdb3c2 d49260bdda5d8df5 0e1fe0b64a95311c 1deca21ebf096b20
c13f28e7617599bb 308fdedbbabc1ca3 3b402fbd9aebf041 e38b551b609bb11a 3b221520115fce2e
f77f450677a8ed60 1f01562254a38070 40f6cc5c156004da 37bf6efc29877f4d 01bdfb8df0d09ac9
d0d855c4b9311fcb b96c87a942695dfe a139e525b5c47e35 1a57d3d7be0d4326 888b6881761fc6b4
e9372e7e20d4ce90 a6aa720ec37154ea 84e29a02ef1178ad 9fedb87ea6d96b6d 6d99057a2759eace
0ed827af7b1d6401 a97e2465e372f7c8 0fee7489704a6239 579551bde95de824 007cc96cebc30cda
624d69d2091462e4 727fc4532c0cc792 4d853247c341f5b5 b5595428321d9c27 cdcb664331ab95cf
69b50458a3588cfb 1f919ab41874d489 6b79f3c88d971d53 b03c76462a77b29c f683a95b73ce7e94
b4ce13cebb6715fc 179e3662b7ed6fdc deabee2ad0acaa3c 108c781ca8566cf9 29a1e382c1c6ca1a
69fc342113bc9c79 f2db6effda6004e4 bfcd6c296be3d7b2 29471c5ddfe608ed a5c106b3c07c89d7
eca36ffc1511e347 5813ffb4775f978f e3c6ca2d5f9b15b9 c7ad779cef0c67aa 77c88676a1372b98
ff4a44d0c9c166fe 18cfd2e5f835312b 2db012e94b9059e6
""".split()


def uninstall_without_backup(args):
    root = args.resource
    good, _ = manifests(root) if os.path.isdir(root) else ([], [])
    found = traces(root, good) if os.path.isdir(root) else []
    if not found:
        print(f"Nothing of this project was found in {root}.")
        return 0
    if not args.dry_run:
        ready(args)
    folder = Folder(root)
    cleaner = Cleaner(folder)
    cleaner.run()
    possible(folder)
    doing = "Would take" if args.dry_run else "Taking"
    print(f"{doing} out without the old backup: {', '.join(found)}")
    show(folder)
    print(
        "Preferences that have the values of this project get REAPER's defaults. Keys, toolbars "
        "and settings that you had before the installation do not come back."
    )
    report("Please note:", cleaner.messages)
    if args.dry_run:
        return end_of_dry_run(args)

    changes = folder.changes()
    manifest = new_backup(
        folder,
        {rel: folder.disk(rel) for rel in changes},
        variant="none",
        files=[
            file_entry(rel, "file", folder.disk(rel), content, folder.disk(rel))
            for rel, content in changes.items()
        ],
        folders=[
            SCRIPTS,
            SCRIPTS + "/panels",
            Before.SCRIPTS,
            Before.SCRIPTS + "/panels",
            EFFECTS,
            "Data/toolbar_icons/125",
            "Data/toolbar_icons/150",
            "Data/toolbar_icons/200",
            "Data/" + PICTURES,
            "Data/" + Before.PICTURES,
        ],
    )
    swap_in(folder, args, manifest, "removed", settings_first=True)
    clean(root, manifest)
    retire(root, manifest, "removed")
    args.touched = False
    code = verify(folder, args)
    print(f"Done. The files as they were just now are in {manifest['dir']}")
    return code


class Cleaner:
    """Finds what belongs to this project by its look, because no record says it, and takes it out
    of folder"""

    def __init__(self, folder):
        self.folder = folder
        self.messages = []

    def run(self):
        self.merge(STARTUP, self.without_start_block)
        self.merge(KEY_FILE, self.without_our_keys)
        self.merge(MENU_FILE, self.without_our_menus)
        self.merge(INI_FILE, self.without_our_settings)
        self.merge(MOUSE_FILE, self.without_our_mouse_actions)
        self.remove_look()
        self.remove_pictures()
        # the scripts last: as long as they are there, an interrupted run can be repeated
        self.remove_scripts()
        self.name_dead_menus()

    def merge(self, rel, take_out):
        """take_out: content -> (content without our part, notes)"""
        current = self.folder.disk(rel)
        if current is None:
            return
        content, notes = take_out(current)
        if content != current:
            self.folder.write(rel, content if content.strip() else None)
        self.messages += [text(rel, note) for note in notes]

    def remove(self, rel):
        if self.folder.disk(rel) is not None:
            self.folder.write(rel, None)

    def stays(self, rel):
        self.messages.append(f"{rel} is not from this project and stays")

    def without_start_block(self, content):
        return Startup.take(content, {})

    def without_our_keys(self, content):
        """ours are those of the key map that fits best"""
        if not count_our_keys(content):
            return content, []
        present = key_entries(content).items()
        maps = []
        for name in (*VARIANTS.values(), *Before.VARIANTS):
            shipped = CLASSIC_KEY_MAPS.values() if name == VARIANTS["classic"] else [name]
            for some_map in (
                self.folder.disk(f"KeyMaps/{name}.ReaperKeyMap"),
                *(source(f"dist/KeyMaps/{keymap}.ReaperKeyMap") for keymap in shipped),
            ):
                if some_map:
                    maps.append(key_entries(some_map))
        best = max(maps, key=lambda entries: len(present & entries.items()), default={})
        return Keys.take(content, {"mine": best, "gone": []})

    def without_our_menus(self, content):
        """ours are those that look like one of ours, from this version or an earlier one. Others
        are named"""
        shipped = [source(rel) for rel in MENUS.values()]
        reapers = {(99, 0)}
        for (major, minor), _ in NEW.values():
            reapers.add((major, minor - 1))
        marks = set(OLD_MENUS)
        for menus in shipped:
            for reaper in reapers:
                for name, menu in Menus.split(older_menus(menus, reaper)):
                    if name:
                        marks.add(Menus.mark(menu))
        ours = [
            [name, "".join(menu)] for menus in shipped for name, menu in Menus.split(menus) if name
        ]
        ours += [
            [name, "".join(menu)]
            for name, menu in Menus.split(content)
            if name and Menus.mark(menu) in marks
        ]
        return Menus.take(content, {"mine": ours, "gone": []})

    def without_our_settings(self, content):
        ini = Ini(content)
        scale = screen_scale(ini)
        for full_key, value, how, _ in PREFS:
            section, key = place(full_key)
            now = ini.get(section, key)
            rule = bit_rule(how)
            if rule is None:
                ours = (str(value), str(scaled_value(key, value, scale)))
                if now is None or any(same_setting(key, now, x) for x in ours):
                    ini.set(section, key, None)
                    ini.drop_empty(section)
                continue
            factory_value, bits_off = rule
            if not re.fullmatch(r"\d+", now or ""):
                continue
            if key == "custommenu":
                # 8: our toolbar, which is gone. 1: "Include default menu as submenu", which REAPER
                # has turned on
                new = int(now) & ~8 | 1
            elif int(now) & bits_off:
                # not our value
                continue
            else:
                # other bits stay, REAPER's own ones that we took away come back
                new = int(now) & ~value | factory_value & bits_off
            ini.set(section, key, None if new == factory_value else str(new))
        if os.path.basename(ini.get("reaper", "lastthemefn5") or "") in THEMES:
            ini.set("reaper", "lastthemefn5", None)
        return ini.bytes(), []

    def without_our_mouse_actions(self, content):
        """only when most of them are still there: single ones can be the user's own choice"""
        ini = Ini(content)
        actions = mouse()
        present = [
            (section, key)
            for section, key, action, _ in actions
            if same_setting(key, renamed(ini.get(section, key) or ""), action)
        ]
        if 2 * len(present) >= len(actions):
            for section, key in present:
                ini.set(section, key, None)
            for section in {section for section, _ in present}:
                ini.drop_empty(section)
        return ini.bytes(), []

    def remove_look(self):
        for name in (*VARIANTS.values(), *Before.VARIANTS):
            self.remove(f"ColorThemes/{name}.ReaperThemeZip")
            self.remove(f"KeyMaps/{name}.ReaperKeyMap")
        colours = "libSwell-user.colortheme"
        header = (self.folder.disk(colours) or b"")[:200]
        if b"ReaPertino for REAPER" in header or b"Logic look for REAPER" in header:
            self.remove(colours)

    def remove_pictures(self):
        built = f"{HERE}/dist/{PICTURES}"
        ours = os.listdir(built) if os.path.isdir(built) else []
        for folder in ("Data/" + PICTURES, "Data/" + Before.PICTURES):
            for name in self.folder.names(folder):
                if name in ours:
                    self.remove(f"{folder}/{name}")
                else:
                    self.stays(f"{folder}/{name}")
        for folder in (SCRIPTS + "/panels", Before.SCRIPTS + "/panels"):
            for name in self.folder.names(folder):
                if name == "look.lua" or re.fullmatch(r"sheet-\d+\.png", name):
                    self.remove(f"{folder}/{name}")
                else:
                    self.stays(f"{folder}/{name}")

    def remove_scripts(self):
        # the user has other pictures there, they are not worth a message
        for folder in (
            "Data/toolbar_icons",
            "Data/toolbar_icons/125",
            "Data/toolbar_icons/150",
            "Data/toolbar_icons/200",
        ):
            for name in self.folder.names(folder):
                if self.is_our_file(name):
                    self.remove(f"{folder}/{name}")
        for folder in (EFFECTS, SCRIPTS, Before.SCRIPTS):
            for name in self.folder.names(folder):
                if self.is_our_file(name):
                    self.remove(f"{folder}/{name}")
                elif name != "panels":
                    self.stays(f"{folder}/{name}")

    @staticmethod
    def is_our_file(name):
        return name.startswith(FILE) and name.endswith((".lua", ".png", ".jsfx", ".jsfx-inc"))

    def name_dead_menus(self):
        """one message for each menu that keeps entries which no longer work"""
        for name, menu in Menus.split(self.folder.read(MENU_FILE)):
            dead = count_dead(self.folder, menu)
            if dead:
                title = Menus.word(name)
                self.messages = [
                    m for m in self.messages if not m.startswith(f"{MENU_FILE}: {title} ")
                ]
                self.messages.append(f"{MENU_FILE}: your {title} stays and {dead_text(dead)}")


# ---------------- status ----------------


def status(args):
    root = args.resource
    print("Resource folder:", root)
    print("REAPER is running with it." if users(root) else "REAPER is not running with it.")
    if not os.path.isfile(os.path.join(root, INI_FILE)):
        print("There is no reaper.ini: this is not a resource folder of REAPER.")
    if advice(root):
        print(advice(root))
    try:
        olds, damaged = installation(root) if os.path.isdir(root) else ([], [])
    except Stop as e:
        print(e)
        return 0
    report_damaged(damaged)
    if olds:
        print_status(root, olds[0], interrupted=olds[0]["state"] != "installed" or len(olds) > 1)
    else:
        print("Not installed.")
    ini = Ini(read_file(os.path.join(root, INI_FILE)))
    different = []
    for key, expected in EXPECTED.items():
        value = ini.get("reaper", key)
        if value not in (None, str(expected)):
            different.append(f"{key}={value}, the mixer is drawn for {expected}")
    report("Mixer preferences that differ from the factory values:", different)
    return 0


def print_status(root, manifest, interrupted):
    installed = options(manifest)
    left_out = [title for name, title in OPTIONS.items() if not installed[name]]
    line = f"Installed: {manifest['variant']}, {manifest['time']}"
    if installed["variant"] == "classic" and installed["keys"]:
        line += f", {keys_title('classic', installed['logic'])}"
    if left_out:
        line += f", without {', '.join(left_out)}"
    if interrupted:
        line += ". INTERRUPTED: run install or uninstall again"
    print(line)
    changes = [difference(root, f) for f in manifest["files"]]
    changes = [change for change in changes if change]
    report("Changed since then:", changes)
    if not changes:
        print("All parts are in place.")
    print("Backup:", manifest["dir"])


def difference(root, f):
    """what is different in this file since the installation, '' when our part of it is as it was"""
    rel, kind, record = f["path"], f["kind"], f["record"]
    current = read_file(os.path.join(root, rel))
    if sha(current) == f["after"]:
        return ""
    if current is None:
        return f"{rel} is missing"
    if kind == "file":
        return f"{rel} was changed"
    if kind == "settings":
        ini = Ini(current)
        changed = []
        for section, key, ours, *_ in record:
            value = ini.get(section, key)
            if not same_setting(key, value, ours):
                changed.append(f"{key}={value} (installed: {ours})")
        return f"{rel}: {', '.join(changed)}" if changed else ""
    if kind == "keys":
        present = key_entries(current)
        # "-": not there. The command of a script is None
        count = sum(present.get(entry, "-") != command for entry, command in record["mine"].items())
        return f"{rel}: {count} entries were changed or removed" if count else ""
    if kind == "menus":
        present = {name.lower(): menu for name, menu in Menus.split(current) if name}
        changed = [
            name
            for name, ours in record["mine"]
            if not Menus.same(present.get(name.lower(), []), ours.splitlines())
        ]
        return f"{rel}: changed: {', '.join(changed)}" if changed else ""
    if kind == "startup" and BEGIN.encode() not in current and OLD_BEGIN.encode() not in current:
        return f"{rel}: the start block is gone"
    return ""


# ---------------- The command line ----------------

COMMANDS = {"install": install, "status": status, "uninstall": uninstall}


def parse_arguments(argv):
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("command", choices=["install", "status", "uninstall"])
    parser.add_argument("--variant", choices=list(VARIANTS))
    parser.add_argument("--logic", choices=list(CLASSIC_KEY_MAPS))
    parser.add_argument("--resource", default=usual())
    parser.add_argument("--dry-run", action="store_true")
    # None: as installed
    for name in OPTIONS:
        parser.add_argument("--no-" + name, dest=name, action="store_false", default=None)
        parser.add_argument("--" + name, dest=name, action="store_true", default=None)
    parser.add_argument("--wait", action="store_true")
    parser.add_argument("--without-backup", action="store_true")
    args = parser.parse_args(argv)
    if args.without_backup and args.command != "uninstall":
        parser.error("--without-backup belongs to uninstall")
    args.resource = os.path.abspath(os.path.expanduser(args.resource))
    # what the user said; choose() fills in the rest from the installation
    args.asked = {name: getattr(args, name) for name in ("variant", "logic", *OPTIONS)}
    # What the commands note down while they work.
    args.touched = False  # files of the user were changed, and the work is not finished
    args.modes = {}  # path -> access rights for files that come back from the backup
    return args


@contextlib.contextmanager
def alone(args):
    """one installer at a time: a lock on the folder itself. Nothing is created for it, and it ends
    with this program, however that ends"""
    descriptor = None
    if args.command != "status" and not args.dry_run and fcntl:
        try:
            descriptor = os.open(args.resource, os.O_RDONLY | os.O_DIRECTORY)
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            os.close(descriptor)
            raise Stop(
                "Another install.py is working in this folder. Wait until it has finished, "
                "then try again."
            ) from None
        except OSError:
            # No such folder: the command will say it. A disk without locks: the look at the files
            # before each change has to do
            pass
    try:
        yield
    finally:
        if descriptor is not None:
            os.close(descriptor)


def explain(error):
    """an error of the disk in words, and what to do about it"""
    name = error.filename2 or error.filename or "a file"
    if error.errno == errno.EISDIR:
        return f"{name} is a folder, but a file belongs there. Move it away first."
    advice_for = {
        errno.ENOSPC: " Free some space first.",
        errno.EDQUOT: " Free some space first.",
        errno.EROFS: " The disk is mounted read-only.",
        errno.EACCES: " Correct the access rights first (ls -l shows them).",
        errno.EPERM: " Correct the access rights first (ls -l shows them).",
    }
    return f"{name}: {error.strerror}.{advice_for.get(error.errno, '')}"


def run(args):
    """runs the command, and starts over when another program writes into the files at the same
    time"""
    with alone(args):
        for _ in range(8):
            try:
                return COMMANDS[args.command](args)
            except Changed as e:
                print(
                    f"Another program changed {e} in this moment, "
                    "starting over with the new content."
                )
    raise Stop("Another program changes the files again and again. Close it first.")


def main(argv=None):
    """returns 0 when all is well, 1 when another program wrote at the same time, 2 when the command
    failed"""
    args = parse_arguments(argv)
    try:
        return run(args)
    except Stop as e:
        message = str(e)
    except OSError as e:
        message = explain(e)
    except KeyboardInterrupt:
        message = "Interrupted."
    except Exception as e:
        place_in_code = traceback.extract_tb(e.__traceback__)[-1]
        file_name = os.path.basename(place_in_code.filename)
        message = (
            f"A mistake in install.py, please report it: {type(e).__name__}: {e} "
            f"({file_name}, line {place_in_code.lineno})."
        )
    if args.command != "status":
        message += "\n" + what_now(args)
    print(message, file=sys.stderr)
    return 2


def what_now(args):
    if not args.touched:
        return "Nothing was changed."
    way_out = ', or "install.py uninstall" to go back.' if args.command == "install" else "."
    return (
        f"The {args.command} stopped in the middle. Nothing is lost: when the problem is solved, "
        f"run the same command again{way_out}"
    )


if __name__ == "__main__":
    # a strange path must not stop the installation at a message
    sys.stdout.reconfigure(errors="backslashreplace")
    sys.exit(main())
