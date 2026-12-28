#!/usr/bin/env python3
"""Toolbars in the style of Logic:  python3 menus/build.py  ->  dist/reaper-menu.ini, dist/reaper-menu-nokeys.ini, dist/toolbar_icons{,-dark13}/{,150/,200/}*.png

  Main toolbar          above the track headers: add, duplicate, solo ...
  Floating toolbar 1    Logic's toolbar under the control bar ("Position toolbar > At top of main window"), hidden until the button Toolbar shows it
  Floating toolbar 2-6  the menus of the row above the tracks (Edit, Functions, View, Snap, Drag) for "Toolbars: Show toolbar N as menu". The row itself is
                        a part of the control bar (theme/parts/transport.py), its buttons run the scripts below
  MIDI piano roll toolbar (also shown by the drum and score views), MIDI event list toolbar, Floating MIDI toolbar 1-5: the same for the MIDI editor

REAPER centres a row that is narrower than the window. BLANK, repeated at the end of floating toolbar 1, is invisible and does nothing; it makes the row
longer than any window, and then REAPER starts it at the left edge as Logic does. The row itself fits a window of 800 px.
INDENT, equally invisible, moves the first button of a row to the left edge of the control bar's first button.

Menus: REAPER shows the shortcut of an entry only when the entry runs the same command as the key. Where the key runs a script of this project the entry
does too: "@cut/40059 Cut" is scripts/reapertino_cut.lua. An installation without our keys does not know the scripts, so it gets reaper-menu-nokeys.ini with the
number behind the slash ("-": the entry is left out; ALWAYS: these scripts are registered without the keys too). The same goes for buttons. Their
buttons run a script (L.toolbar_menu, entries in scripts/reapertino_menus.lua), because REAPER's own menu would number the first ten entries. Without our keys the
buttons open REAPER's menu, so there a group always ends with the tenth entry.

The colour of a button that is switched on differs between the two looks, so each has its own set of icons with the same file names.

Menu bar: "Edit" and "Item" are REAPER's own, entry by entry (reaper-7.86-menus.ini is what "Customize menus/toolbars > Export current menu" writes; tests/check_menus.py
compares it with the running REAPER), only the entries in KEYED run the script of their key. The right-click menus are in context_menus.py. All other menus are not touched. Every action number is checked against evidence/reaper-7.86-actions.tsv."""

import math, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT + "/theme")
sys.path.append(HERE)
from PIL import Image
from kit import Ctx, png, SCALES
import context_menus as context
from parts import icons
from parts.toolbar import (
    S,
    INK,
    BLUE,
    GREEN,
    AMBER,
    YELLOW,
    PURPLE,
    RED,
    GREY,
    plate,
    button,
    faces,
    PLATE,
)

DOT = (255, 255, 255, 190)


class B:
    """one toolbar button: icon, action, tooltip, colour while on. menu: text button with a small arrow"""

    def __init__(s, icon, act, tip, on=BLUE, menu=None, w=S):
        s.icon, s.act, s.tip, s.on, s.menu, s.w = icon, act, tip, on, menu, w


def M(label, act, tip, w):
    return B("menu_" + re.sub(r"\W+", "", label.lower()), act, tip, GREY, label, w)


BLANK = ("reapertino_blank.png", 400, 14)  # file, width, how often: wide enough for 5120 px
# file, pixels that REAPER leaves free itself, the same at every scale
INDENT = {
    "Main toolbar": ("reapertino_indent_main.png", 6),
    "Floating toolbar 1": ("reapertino_indent_tools.png", 0),
}
ALWAYS = {
    "smart",
    "steps",
    "flex",
    "lists",
    "lists_tempo",
    "lists_marker",
    "loops",
    "new_tracks",
    "icons_by_name",
    "icons_selected",
    "icons_choose",
    "inspector",
    "library",
    "automation_view",
    "replace",
    "tuner",
    "freeze_on",
    "freeze_off",
    "freeze_click",
    "tool_pointer",
    "waveform_zoom",
    "lcd_key",
    "lcd_divisions",
    "timebase_beats",
    "timebase_time",
    "marker_list",
    "project_bay",
    "play_only",
    "stop",
    "record",
    "rewind",
    "forward",
    "menu_edit",
    "menu_functions",
    "menu_view",
    "menu_snap",
    "menu_drag",
    "menu_lcd",
    "menu_tempo",
}
# REAPER's command -> script that does it with the key
KEYED = {
    "40035": "select_all",
    "40182": "select_all",
    "40059": "cut",
    "40057": "copy",
    "40012": "split",
    "40061": "split_locators",
}
NOOP = "65535 Right-click to customize this toolbar"
# groups are drawn as one connected control, like Logic's segmented buttons
MAIN = [
    [
        B("plus", "@new_audio/40001", "New audio track", GREY),
        B("keys", "@new_inst/40701", "New software instrument track", GREY),
    ],
    [B("dup", 40062, "Duplicate track", GREY)],
    [B("folder", "@create_stack/42785", "Track stack: move selected tracks to a new folder", GREY)],
    [B("sletter", 40340, "Clear all solos", YELLOW), B("mletter", 40339, "Clear all mutes", GREY)],
]
# Logic's toolbar: hidden at first, the button Toolbar in the control bar shows it. The row with the
# menus above the tracks is a part of the control bar, see theme/parts/transport.py
TOP = [
    [B("undo", 40029, "Undo", GREY), B("redo", 40030, "Redo", GREY)],
    [
        B("split", "@split/40012", "Split regions at the playhead", GREY),
        B("join", "@join/40362", "Join regions", GREY),
    ],
    [B("dup", "@repeat_region/41295", "Repeat regions once", GREY)],
    [
        B("marquee", 42616, "Marquee tool: drag in the arrange view selects", BLUE),
        B("razor", 42618, "Razor tool: drag in the arrange view marks a range", BLUE),
    ],
    [B("group", 1156, "Use region and track groups"), B("lock", 1135, "Lock")],
    [B("wave", 42073, "Spectral view of audio regions")],
    [
        B("fitv", 40110, "Tracks as low as possible, again: back", GREY),
        B("fith", 40295, "Show the whole project", GREY),
    ],
    [B("zoomout", 1011, "Zoom out", GREY), B("zoomin", 1012, "Zoom in", GREY)],
]
# the four views follow the menus in both MIDI toolbars, so they stay in place when you switch
MODES = [
    B("region", 40042, "Piano roll"),
    B("drum", 40043, "Drum editor: named notes"),
    B("events", 40056, "Event list"),
    B("score", 40954, "Score"),
]
MIDI = [
    [
        M("Edit", "@midi_menu_edit/43433", "Edit menu", 54),
        M("Functions", "@midi_menu_functions/43434", "Functions menu", 88),
        M("View", "@midi_menu_view/43435", "View menu", 62),
    ],
    MODES,
    [B("collapse", "@midi_collapse/40454", "Collapse Mode: only the keys that have notes")],
    [B("automation", "@midi_draw/40237", "MIDI Draw: velocity and controllers below the notes")],
    [
        B("midiin", 40481, "MIDI In: step input from the keyboard", RED),
        B("midiout", 40041, "MIDI Out: hear notes while editing", GREEN),
    ],
    [B("catch", 40750, "Catch playhead: the view follows during playback")],
    [B("link", 40826, "Link: the editor follows the selected region", AMBER)],
    [
        M("Quantize", "@midi_menu_quantize/43436", "Quantize the selected notes to a value", 84),
        B("quant", 40728, "Quantize to the grid", GREY),
    ],
    [
        B("power", 1014, "Snap on or off"),
        M("Snap", "@midi_menu_snap/43437", "Grid and snap value", 62),
    ],
    [B("fith", 40466, "Show all notes", GREY)],
]
EVENTS = [
    MIDI[0],
    MODES,
    [B("catch", 40750, "Catch playhead: the view follows during playback")],
    [B("filter", 40471, "Filter events")],
    [
        B("midiin", 40481, "MIDI In: step input from the keyboard", RED),
        B("midiout", 40041, "MIDI Out: hear notes while editing", GREEN),
    ],
    [
        M("Quantize", "@midi_menu_quantize/43436", "Quantize the selected notes to a value", 84),
        B("quant", 40728, "Quantize to the grid", GREY),
    ],
    [
        B("textadd", 40458, "Insert a text event", GREY),
        B("trash", 40667, "Delete the selected events", GREY),
    ],
]
EDIT = """40029 Undo|40030 Redo|40072 Undo History...|-|@cut/40059 Cut|@copy/40057 Copy|42398 Paste|@delete/40697 Delete|-|@select_all/40035 Select All|40769 Deselect All|@select_invert/41115 Invert Selection|-
@select_following/- Select All Following|@select_inside/40717 Select All Inside Locators|@select_overlapped/- Select Overlapped Regions|@select_muted/- Select Muted Regions|@select_color/- Select Same-Colored Regions|-
@split/40012 Split at Playhead|@split_locators/40061 Split at Locators or Marquee|@join/40362 Join Regions|40548 Heal Splits|-|@repeat_region/41295 Repeat|@loop_region/40636 Loop On/Off|40175 Mute On/Off|-|40009 Region Settings..."""
FUNCTIONS = """@transpose_up/40204 Transpose +1|@transpose_down/40205 Transpose -1|@transpose_octave_up/40515 Transpose +12|@transpose_octave_down/40516 Transpose -12|-|@quantize/40316 Quantize Regions|42460 Normalize Region Gain...|41051 Reverse On/Off|40315 Remove Silence...|@remove_overlaps/40930 Remove Overlaps|41059 Crossfade Overlaps|-
@stretch_to_locators/41206 Fit Regions to Locators|@start_to_playhead/41305 Region Start to Playhead|@end_to_playhead/41311 Region End to Playhead|-|41999 Bounce Regions in Place|@piano_roll_open/40153 Open in Piano Roll|-|40704 Region Color...|40357 Assign Track Color...|@icons_choose/- Assign Track Icon...|@icons_selected/- Track Icon by Name"""
VIEW = """@inspector/- Inspector|@library/- Library|@loops/- Loops|@lists/- List Editors|-|40078 Mixer|@smart/- Smart Controls|@steps/- Step Sequencer|@flex/- Flex|-|40036 Catch Playhead|40145 Grid|-|40651 Region Names|@automation_view/40926 Automation|41046 Tempo Track|40075 Master Track|@icons_by_name/- Track Icons by Name|-|@marker_list/40326 Markers and Regions|@project_bay/41157 Project Files|40268 Navigator|40346 Full Screen|-
@zoom_toggle/41622 Zoom to Selection, Again: Back|40295 Zoom to Whole Project|-|42073 Spectral View|40155 Waveform Zoom In|40156 Waveform Zoom Out"""
SNAP = """1157 Snap to Grid|41054 Snap Regions to Relative Value|42304 Swing|-|40725 Bar|40780 1/2 Note|40779 1/4 Note|40778 1/8 Note|40776 1/16 Note|40775 1/32 Note|40774 1/64 Note|-|41214 1/4 Triplet|40777 1/8 Triplet|41213 1/16 Triplet|-
42010 Same Grid in the MIDI Editor|40071 Snap and Grid Settings..."""
DRAG = """41117 No Overlap: Cut What Lies Behind|40041 X-Fade: Crossfade Overlaps|40507 Show Overlaps Staggered|-|40309 Shuffle Off|40310 Shuffle: Later Regions of the Track Move Along|40311 Shuffle All Tracks|-|40070 Automation Moves with Regions|1156 Groups On/Off"""
LCD = """40411 Beats|@lcd_divisions/- Show Divisions|40410 Time|40412 Seconds|40413 Samples|40414 SMPTE|-|42366 Only This Unit|42367 Also Show Time|-|40378 Open Giant Display|-|41819 Pre-roll Before Recording|41818 Pre-roll Before Playing|@autopunch/40076 Autopunch|40363 Metronome Settings...|-|40021 Project Settings..."""
TEMPO = """1134 Tap Tempo|41597 Detect Tempo of the Time Selection|40256 Insert Tempo Change...|41046 Tempo Track|-|@timebase_beats/- Regions Follow the Tempo|@timebase_time/- Regions Keep Their Time"""
M_EDIT = """40013 Undo|40014 Redo|-|40012 Cut|40010 Copy|@midi_paste/40011 Paste|40667 Delete|-|40006 Select All|40214 Deselect All|40501 Invert Selection|@select_inside/40746 Select Notes Inside Locators|-
@midi_following/- Select All Following|@midi_highest/- Select Highest Notes|@midi_lowest/- Select Lowest Notes|40803 Select Muted Notes|-|@midi_repeat/40882 Repeat Notes|40046 Split Notes at Playhead|40456 Join Notes|40055 Mute On/Off|-|40004 Event Settings..."""
M_FUNCTIONS = """40469 Quantize to Grid|40009 Quantize...|40402 Undo Quantization|40457 Humanize...|-|40765 Force Legato|40659 Note Overlap Correction|40902 Reverse|40906 Invert|40463 Velocity +10|40465 Velocity -10|-
40404 Delete Duplicates|-|40177 Transpose +1|40178 Transpose -1|40179 Transpose +12|40180 Transpose -12|40759 Transpose..."""
M_VIEW = """40750 Catch Playhead|40826 Link to the Selected Region|40640 Same View as the Arrange Window|1017 Grid|-|@midi_collapse/40454 Collapse Mode|40453 Used Keys Only|40452 All Keys|-|40040 Velocity on Notes|40045 Note Labels|40632 Velocity in Note Labels|-
@midi_draw/- MIDI Draw|40819 Region Lane|40818 Track List|-|40466 Zoom to All Notes|@zoom_toggle/40725 Zoom to Selection, Again: All|-|40769 Color by Region|40738 Color by Velocity|40739 Color by MIDI Channel|40740 Color by Pitch"""
M_QUANTIZE = """41773 1/4 Note|41772 1/8 Note|41771 1/16 Note|41770 1/32 Note|41769 1/64 Note|-|40469 Quantize to Grid|40729 Start and End to Grid|@midi_quantize_half/- Half Way to Grid|40009 Quantize...|40402 Undo Quantization"""
M_SNAP = """1014 Snap to Grid|40829 Snap Notes to Relative Value|1017 Grid|-|41015 Bar|41014 1/2|41013 1/4|41012 1/8|41011 1/16|41010 1/32|41009 1/64|-|41003 Straight|41004 Triplet|41005 Dotted|41006 Swing|-
41022 Same Grid in the Arrange Window"""
SECTIONS = [
    ("Main toolbar", "ReaPertino: tracks", 0, MAIN),
    ("Floating toolbar 1", "ReaPertino: tools", 0, TOP),
    ("Floating toolbar 2", "Edit", 0, EDIT),
    ("Floating toolbar 3", "Functions", 0, FUNCTIONS),
    ("Floating toolbar 4", "View", 0, VIEW),
    ("Floating toolbar 5", "Snap", 0, SNAP),
    ("Floating toolbar 6", "Drag", 0, DRAG),
    ("MIDI piano roll toolbar", "ReaPertino: Piano Roll", 32060, MIDI),
    ("MIDI event list toolbar", "ReaPertino: Event List", 32060, EVENTS),
    ("Floating MIDI toolbar 1", "Edit", 32060, M_EDIT),
    ("Floating MIDI toolbar 2", "Functions", 32060, M_FUNCTIONS),
    ("Floating MIDI toolbar 3", "View", 32060, M_VIEW),
    ("Floating MIDI toolbar 4", "Quantize", 32060, M_QUANTIZE),
    ("Floating MIDI toolbar 5", "Snap", 32060, M_SNAP),
    # else REAPER draws a round plus there. Double-click still makes a track
    ("Empty TCP area toolbar", "ReaPertino: nothing below the tracks", 0, ""),
]


def actions():
    known = {}
    for l in open(ROOT + "/keymap/reaper-7.86-actions.tsv", encoding="utf-8", errors="replace"):
        a = l.rstrip("\n").split("\t")
        if len(a) > 2:
            known[(a[0], a[1])] = a[2]
    return known


def scripts():
    """names of our scripts, as keymap/build.py registers them for the arrange window and, with _MIDI, for the piano roll"""
    return {
        l.split("\t")[0]
        for l in open(ROOT + "/keymap/scripts.tsv", encoding="utf-8")
        if l.strip() and l[0] != "#"
    } - {"name"}


def command(a, sec, known, own, keys):
    """'40012' or '@split/40012' -> what goes into the file; '-': nothing"""
    s, _, n = str(a).rpartition("/")
    assert n == "-" or (str(sec), n) in known, f"action {n} does not exist in section {sec}"
    assert not s or s[0] == "@" and s[1:] in own, f"script {s} does not exist"
    return (
        "_RSREAPERTINO_" + s[1:].upper() + ("_MIDI" if sec else "")
        if s and (keys or s[1:] in ALWAYS)
        else n
    )


def entries(body, sec, known, own, keys=True, both=False):
    """[(command, text)] of a menu, None between two groups. both: for our own scripts, [(command, text, what replaces it without our keys)]"""
    o = []
    for e in body.replace("\n", "|").split("|"):
        e = e.strip()
        if not e or e == "-":
            o += [None] if e and o and o[-1] else []
            continue
        a, t = e.split(" ", 1)
        n = command(a, sec, known, own, keys)
        if n != "-":
            o.append((n, t, command(a, sec, known, own, False)) if both else (n, t))
    # a last group with scripts only, and no scripts
    while o and o[-1] is None:
        o.pop()
    first = 0
    for i, x in enumerate(o):
        first += x is not None
        if x and first == 10 and not both:
            assert i + 1 == len(o) or o[i + 1] is None, (
                f"the numbers of the menu end inside a group: {x[1]}"
            )
    return o


def draw_menu(d, i, b, pos, face=PLATE):
    plate(d, i, b.w, pos, b.on, face=face)
    d.text(10, S / 2 + 0.2, b.menu, 12, INK, 500, "lm")
    x = b.w - (14 if pos != "r" else 15)
    icons.ln(
        d, [(x - 3.4, 13.4), (x, 16.8), (x + 3.4, 13.4)], INK if face is not PLATE else DOT, 1.3
    )


def place(j, g):
    return "s" if len(g) == 1 else "l" if j == 0 else "r" if j == len(g) - 1 else "m"


def file(b, pos):
    return f"reapertino_{b.icon}_{pos}{'' if b.on == BLUE else '_' + {GREY: 'n', YELLOW: 'y', GREEN: 'g', AMBER: 'a', RED: 'r'}[b.on]}.png"


def images(variant):
    c = Ctx(variant)
    blue = c.p["tb_on"]
    face = faces(variant)
    c.states(*BLANK[:2], S, lambda d, u, i: None)
    for f, own in INDENT.values():
        for k in SCALES:
            c._put(
                f, k, Image.new("RGBA", (3 * math.ceil(9 * k - own), round(S * k)), (0, 0, 0, 0))
            )
    for _, _, _, body in SECTIONS:
        for g in body if isinstance(body, list) else []:
            for j, b in enumerate(g):
                pos = place(j, g)
                on = blue if b.on == BLUE else b.on
                if file(b, pos) not in c.files:
                    c.states(
                        file(b, pos),
                        b.w,
                        S,
                        (lambda d, u, i: draw_menu(d, i, b, pos, face))
                        if b.menu
                        else (lambda d, u, i: button(d, i, b.icon, pos, on, face=face)),
                    )
    return c.files


def menu_file(known, own, keys):
    o = []
    for head, title, sec, body in SECTIONS:
        items = []
        ico = []

        def add(icon, text):
            ico.append(f"icon_{len(items)}={icon}")
            items.append(text)

        if isinstance(body, str):
            items = [" ".join(x) if x else "-1" for x in entries(body, sec, known, own, keys)]
        else:
            if head in INDENT:
                add(INDENT[head][0], NOOP)
            for n, g in enumerate(body):
                if n:
                    items.append("-1")
                for j, b in enumerate(g):
                    add(file(b, place(j, g)), f"{command(b.act, sec, known, own, keys)} {b.tip}")
        if body is TOP:
            items.append("-1")
            for _ in range(BLANK[2]):
                add(BLANK[0], NOOP)
        # empty on purpose
        if not items:
            ico = ["customized=1"]
        o += (
            [f"[{head}]"]
            + ico
            + [f"item_{i}={x}" for i, x in enumerate(items)]
            + [f"title={title}", ""]
        )
    return "\n".join(o)


def keyed(x):
    """an entry of REAPER's own menus, with the script of its key"""
    n = x.split(" ", 1)[0]
    return "_RSREAPERTINO_" + KEYED[n].upper() + x[len(n) :] if n in KEYED else x


def menu_bar(own):
    assert set(KEYED.values()) <= own
    return re.sub(
        r"^(item_\d+=)(.*)",
        lambda m: m[1] + keyed(m[2]),
        open(HERE + "/reaper-7.86-menus.ini").read(),
        flags=re.M,
    )


def right_click(known, own, keys):
    return context.text(
        HERE + "/reaper-7.86-context.ini",
        lambda a, sec: command(a, sec, known, own, keys),
        keyed if keys else str,
    )


MENUS = {
    "menu_edit": (0, EDIT),
    "menu_functions": (0, FUNCTIONS),
    "menu_view": (0, VIEW),
    "menu_snap": (0, SNAP),
    "menu_drag": (0, DRAG),
    "menu_lcd": (0, LCD),
    "menu_tempo": (0, TEMPO),
    "midi_menu_edit": (32060, M_EDIT),
    "midi_menu_functions": (32060, M_FUNCTIONS),
    "midi_menu_view": (32060, M_VIEW),
    "midi_menu_quantize": (32060, M_QUANTIZE),
    "midi_menu_snap": (32060, M_SNAP),
}


def menu_table(known, own):
    """the entries for the scripts that show these menus, see L.toolbar_menu"""
    q = lambda s: '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'
    return (
        "-- The drop-down menus of the toolbars. Made by menus/build.py, do not edit.\nreturn {\n"
        + "".join(
            f"  {n} = {{"
            + ", ".join(
                f"{{{q(x[0])}, {q(x[1])}" + (f", {x[2]}" if x[2] not in ("-", x[0]) else "") + "}"
                if x
                else "false"
                for x in entries(body, sec, known, own, both=True)
            )
            + "},\n"
            for n, (sec, body) in MENUS.items()
        )
        + "}\n"
    )


def main(out=ROOT + "/dist"):
    known = actions()
    own = scripts()
    os.makedirs(out, exist_ok=True)
    for n, keys in (("", True), ("-nokeys", False)):
        open(f"{out}/reaper-menu{n}.ini", "w").write(
            menu_file(known, own, keys)
            + ("\n" + menu_bar(own).rstrip("\n") + "\n" if keys else "")
            + "\n"
            + right_click(known, own, keys)
        )
    open(ROOT + "/scripts/reapertino_menus.lua", "w").write(menu_table(known, own))
    for v, n in (("classic", ""), ("dark13", "-dark13")):
        d = f"{out}/toolbar_icons{n}"
        for r, _, fs in os.walk(d):
            for f in fs:
                if f.startswith("reapertino_"):
                    os.remove(os.path.join(r, f))
        ims = images(v)
        for f, im in ims.items():
            p = f"{d}/{f}"
            os.makedirs(os.path.dirname(p), exist_ok=True)
            open(p, "wb").write(png(im))
        print(f"{d}: {sum('/' not in f for f in ims)} icons in 3 sizes")
    print(
        f"{out}/reaper-menu.ini, reaper-menu-nokeys.ini: {len(SECTIONS)} toolbars, 2 menus, {len(context.MENUS)} right-click menus"
    )


if __name__ == "__main__":
    main(*sys.argv[1:2])
