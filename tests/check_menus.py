#!/usr/bin/env python3
"""The toolbars, their menus and the right-click menus: files without REAPER, then every command and shortcut in a real REAPER.  check_menus.py [files] [lab]
test_context_menus.py clicks every entry of the right-click menus. REAPERTINO_MENU_OUT: folder of a private build"""

from common import *
import difflib, re

sys.path.insert(0, ROOT)
import install as I

# scripts that are registered without our keys too
FREE = {
    x[len(I.ID[0]) + 1 :].strip().lower()
    for x in open(ROOT + "/dist/KeyMaps/ReaPertinoClassic.ReaperKeyMap").read().split()
    if re.match("RSREAPERTINO_(" + I.ALWAYS.replace(" ", "$") + ")", x)
}
MAIN_MENUS = [f"Floating toolbar {i}" for i in range(2, 7)]
MIDI_MENUS = [f"Floating MIDI toolbar {i}" for i in range(1, 6)]
# menu entries that have no key in Logic's key set nor in REAPER's: every other entry has to show one
KEYLESS = {
    "Markers and Regions",
    "Heal Splits",
    "Region Settings...",
    "Region Color...",
    "Assign Track Color...",
    "Grid",
    "Region Names",
    "Navigator",
    "Zoom to Whole Project",
    "Spectral View",
    "Snap Regions to Relative Value",
    "Swing",
    "Bar",
    "1/2 Note",
    "1/4 Note",
    "1/8 Note",
    "1/16 Note",
    "1/32 Note",
    "1/64 Note",
    "1/4 Triplet",
    "1/8 Triplet",
    "1/16 Triplet",
    "Same Grid in the MIDI Editor",
    "Snap and Grid Settings...",
    "No Overlap: Cut What Lies Behind",
    "X-Fade: Crossfade Overlaps",
    "Show Overlaps Staggered",
    "Shuffle Off",
    "Shuffle: Later Regions of the Track Move Along",
    "Shuffle All Tracks",
    "Automation Moves with Regions",
    "Groups On/Off",
    "Assign Track Icon...",
    "Track Icon by Name",
    "Track Icons by Name",
}
KEYLESS_MIDI = {
    "Quantize...",
    "Humanize...",
    "Transpose...",
    "Reverse",
    "Invert",
    "Link to the Selected Region",
    "Same View as the Arrange Window",
    "Grid",
    "All Keys",
    "Used Keys Only",
    "Collapse Mode",
    "Color by Velocity",
    "Color by Pitch",
    "Color by MIDI Channel",
    "Color by Region",
    "Zoom to All Notes",
    "Velocity in Note Labels",
    "Show Other Regions",
    "Region Lane",
    "Track List",
    "Bar",
    "1/2",
    "Straight",
    "Triplet",
    "Dotted",
    "Swing",
    "Same Grid in the Arrange Window",
    "Snap Notes to Relative Value",
    "1/4 Note",
    "1/8 Note",
    "1/16 Note",
    "1/32 Note",
    "1/64 Note",
    "1/4",
    "1/8",
    "1/16",
    "1/32",
    "1/64",
    "Start and End to Grid",
    "Half Way to Grid",
}
# the same for the right-click menus, without their submenu REAPER
KEYLESS_CLICK = {
    "Copy Section",
    "Choose...",
    "Rename by Region",
    "Delete Active",
    "Marker List...",
    "Create Marker",
    "Rename Marker...",
    "Delete Marker",
    "Stereo Out at the Right",
    "Separate by Note Pitch",
    "Separate by MIDI Channel",
    "Region Color...",
    "Assign Track Color...",
    "Assign Track Icon...",
    "Track Icon by Name",
    "Read",
    "Touch",
    "Latch",
    "Write",
    "Freeze Track",
    "Unfreeze Track",
    "Create MIDI Region",
    "Show Output Track",
    "Show Plug-ins",
    "Show Sends",
    "Show Track Icons",
    "Follow Track Stacks",
    "Dock Mixer",
    "Bars",
    "Bars and Beats",
    "Minutes and Seconds",
    "SMPTE Time",
    "Samples",
    "Set Value...",
    "Create Point",
    "Linear",
    "Hold",
    "S-Curve",
    "Fast Start",
    "Fast End",
    "Bezier",
    "Delete Point",
    "Copy Selected Points",
    "Cut Selected Points",
    "Delete Selected Points",
    "Select All Points",
    "Select Points Inside Locators",
    "Bypass Automation",
    "Own Lane",
    "Hide Lane",
    "Humanize...",
}
OUT = os.environ.get("REAPERTINO_MENU_OUT")


# a private build of menus/build.py
def built(rel):
    return OUT + rel[4:] if OUT and rel.startswith("dist/") else ROOT + "/" + rel


def sections(rel, v=(99, 0)):
    """v: as install.py writes them for this version of REAPER"""
    o = {}
    for n, l in I.Menus.split(I.older_menus(open(built(rel), "rb").read(), v)):
        if n:
            d = dict(x.rstrip("\n").split("=", 1) for x in l if "=" in x)
            o[n] = [
                [*d[f"item_{i}"].split(" ", 1), ""][:2] + [d.get(f"icon_{i}")]
                for i in range(sum(k.startswith("item_") for k in d))
            ]
    return o


# the two menus of the menu bar, and REAPER's own content of them
BAR = ["Main edit", "Main item"]
NATIVE = "menus/reaper-7.86-menus.ini"
# right-click menus: place in REAPER's list, negative: from its end
CLICK = {
    "Media item context": 14,
    "Track control panel context": 10,
    "Ruler/arrange context": 9,
    "Empty TCP context": 13,
    "Mixer context": 18,
    "Envelope point context": 16,
    "Envelope context": 15,
    "MIDI piano roll context": -12,
}
NATIVE_CLICK = "menus/reaper-7.86-context.ini"


def sec_of(n):
    return B.MIDI if "MIDI" in n else B.MAIN


def shortcuts(v, sec, cmd, acts, fac, km):
    """chords that run the command: those of the key map, and REAPER's own on keys that the map leaves alone"""
    return [c for c, (x, _) in km[v][sec].items() if x == cmd] + [
        c for c, ids in fac[sec].items() if cmd in ids and c not in km[v][sec]
    ]


def test_files():
    rep = Report("menus files")
    T = rep.check
    acts = B.actions()
    fac, _ = B.factory(acts)
    km = {v: B.keymap(v, acts) for v in B.VARIANTS}
    BARS = set(
        re.findall(
            r"\b_RSREAPERTINO_\w+", open(ROOT + "/theme/rtconfig/8b-with-scripts.txt").read()
        )
    )
    menu = sections(I.MENUS[True])
    plain = sections(I.MENUS[False])
    bar = {n: menu.pop(n) for n in BAR}
    click = {n: (menu.pop(n), plain.pop(n)) for n in CLICK}
    T(
        "both files have the same toolbars, the menu bar is only in the one with keys",
        list(menu) == list(plain) and set(MAIN_MENUS + MIDI_MENUS) < set(menu),
        (list(menu), list(plain)),
    )
    own = {
        v: {
            x.split()[3]
            for x in open(f"{ROOT}/dist/KeyMaps/{n}.ReaperKeyMap")
            if x.startswith("SCR")
        }
        for v, n in I.VARIANTS.items()
    }
    # what the scripts wrap: such a REAPER command must not stand in a menu, because the key runs the script
    wrapped = {m for r in B.load("scripts.tsv") for m in re.findall(r"\b4\d{4}\b", r["call"])} | {
        "40697",
        "40035",
        "41115",
        "40717",
        "40012",
        "41295",
        "40636",
    }
    T(
        "nothing stands below the tracks",
        menu.pop("Empty TCP area toolbar") == plain.pop("Empty TCP area toolbar") == [],
    )
    for n, items in menu.items():
        s = sec_of(n)
        T(
            n + ": no two separators in a row, none at the ends",
            all(not (a[0] == b[0] == "-1") for a, b in zip(items, items[1:]))
            and items[0][0] != "-1" != items[-1][0],
        )
        for a, t, _ in items:
            if a == "-1":
                continue
            T(f"{n}: {t}: has a text", bool(t))
            if a.startswith("_"):
                T(
                    f"{n}: {t}: the script is registered in both key maps",
                    all(a[1:] in own[v] for v in own),
                    a,
                )
            else:
                T(f"{n}: {t}: the action exists", (s, a) in acts, a)
        if n not in MAIN_MENUS + MIDI_MENUS:
            continue
        for a, t, _ in items:
            if a == "-1":
                continue
            if s == B.MAIN:
                T(f"{n}: {t}: runs the script of the key, not what it wraps", a not in wrapped, a)
            none_ = t in (KEYLESS_MIDI if s else KEYLESS)
            for v in km:
                none = none_ or (v, t) == ("dark13", "Loops")
                k = shortcuts(v, s, a, acts, fac, km)
                T(
                    f"{n}: {t}: {v}: shows a key"
                    if not none
                    else f"{n}: {t}: {v}: has no key, take it off the list",
                    bool(k) != none,
                    k,
                )
        nr = 0
        for i, x in enumerate(items):
            nr += x[0] != "-1"
            if nr == 10 and x[0] != "-1":
                T(
                    n + ": a group ends with the tenth entry, the last one that REAPER numbers",
                    i + 1 == len(items) or items[i + 1][0] == "-1",
                    x,
                )
    for n, items in plain.items():
        for a, t, _ in items:
            T(
                f"without keys: {n}: {t}: an action of REAPER, or a script that is registered without keys too",
                a == "-1"
                or (sec_of(n), a) in acts
                or a[14:].lower() in FREE
                and a[1:] in own["classic"],
                a,
            )
    # menu bar: REAPER's own menus, entry by entry
    import importlib.util as U

    x = U.spec_from_file_location("menus_build", ROOT + "/menus/build.py")
    MB = U.module_from_spec(x)
    x.loader.exec_module(MB)
    native = sections(NATIVE)
    T(
        "menu bar: the two menus",
        list(native) == BAR and len(native["Main edit"]) == 19 and len(native["Main item"]) == 232,
    )
    for n in BAR:
        T(n + ": as many entries as REAPER has", len(bar[n]) == len(native[n]))
        for i, ((a, t, _), (x, y, _)) in enumerate(zip(bar[n], native[n])):
            k = MB.KEYED.get(x)
            T(
                f"{n}: entry {i} {y}: the same" + (", but with the script of the key" if k else ""),
                t == y and a == ("_RSREAPERTINO_" + k.upper() if k else x),
                (a, t),
            )
            if k:
                T(
                    f"{n}: {t}: every look shows a key, REAPER's number has none",
                    all(
                        shortcuts(v, B.MAIN, a, acts, fac, km)
                        and not shortcuts(v, B.MAIN, x, acts, fac, km)
                        for v in km
                    ),
                    a,
                )
    # right-click menus: known commands, submenus closed, REAPER's complete menu at the end
    native = sections(NATIVE_CLICK)
    T(
        "right-click menus: those that REAPER was asked for",
        list(native) == list(CLICK),
        list(native),
    )
    for n, two in click.items():
        s = sec_of(n)
        for m, items in zip(("with keys", "without keys"), two):
            codes = [a for a, *_ in items]
            i = next(i for i, x in enumerate(items) if x[:2] == ["-2", "REAPER"])
            k = m == "with keys" and not s
            T(
                f"{n}, {m}: ends with REAPER's menu, entry by entry",
                [x[:2] for x in items[i + 1 : -1]]
                == [
                    ["_RSREAPERTINO_" + MB.KEYED[a].upper() if k and a in MB.KEYED else a, t]
                    for a, t, _ in native[n]
                ]
                and codes[-1] == "-3",
            )
            level = 0
            for a in codes:
                level += (a == "-2") - (a == "-3")
                assert level >= 0
            T(
                f"{n}, {m}: every submenu ends, none is empty",
                level == 0
                and not any(a == "-2" and b in ("-1", "-3") for a, b in zip(codes, codes[1:])),
            )
            T(
                f"{n}, {m}: no two lines in a row, none at an end",
                not any(a == "-1" and b in ("-1", "-3") for a, b in zip(codes, codes[1:]))
                and codes[0] != "-1",
            )
            for a, t, _ in items[:i]:
                if a in ("-1", "-2", "-3"):
                    continue
                T(
                    f"{n}, {m}: {t}: the command exists",
                    (s, a) in acts
                    or a in [x[0] for x in native[n]]
                    or a[:5] == "_S&M_"
                    or a[1:] in own["classic"]
                    and a[1:] in own["dark13"]
                    and (m == "with keys" or a[14:].lower() in FREE),
                    a,
                )
                if m == "with keys":
                    if not s:
                        T(
                            f"{n}: {t}: runs the script of the key, not what it wraps",
                            a not in wrapped or t.startswith("Region S"),
                            a,
                        )
                    none = t in KEYLESS_CLICK and (n, t) != (
                        "Empty TCP context",
                        "Show Output Track",
                    )
                    for v in km:
                        q = shortcuts(
                            v, s, a if a[:5] != "_S&M_" else a[1:], acts, fac, km
                        ) or shortcuts(v, s, a, acts, fac, km)
                        T(
                            f"{n}: {t}: {v}: "
                            + ("has no key, take it off the list" if none else "shows a key"),
                            bool(q) != none,
                            q,
                        )
    T(
        "right-click on a region: Delete takes regions only",
        [
            (a, b)
            for (a, t, _) in click["Media item context"][0][:5]
            for (b, u, _) in click["Media item context"][1][:5]
            if t == u == "Delete"
        ]
        == [("_RSREAPERTINO_DELETE", "40006")],
    )
    T(
        "Automation: button, menu and key run the same",
        [a for l in menu.values() for a, t, _ in l if t == "Automation"]
        == ["_RSREAPERTINO_AUTOMATION_VIEW"]
        and "_RSREAPERTINO_AUTOMATION_VIEW" in BARS
        and all(km[v][B.MAIN]["a"][0] == "_RSREAPERTINO_AUTOMATION_VIEW" for v in km),
    )
    # the menus that our buttons show: the entries of the toolbars above, all commands registered
    x = U.spec_from_file_location("mb2", ROOT + "/menus/build.py")
    M2 = U.module_from_spec(x)
    x.loader.exec_module(M2)
    T(
        "reapertino_menus.lua is up to date",
        open(ROOT + "/scripts/reapertino_menus.lua").read()
        == M2.menu_table(M2.actions(), M2.scripts()),
    )
    for n, b in M2.MENUS.items():
        q = "_RSREAPERTINO_" + n.upper() + ("_MIDI" if b[0] else "")
        T(
            f"{n}: stands behind a button and is registered",
            (any(a == q for l in menu.values() for a, *_ in l) or q in BARS)
            and all(q[1:] in own[v] for v in own),
            q,
        )
    T(
        "menus and scripts of the control bar are registered without our keys too",
        all(a[14:].lower() in FREE for a in BARS) and M2.ALWAYS == FREE,
        (sorted(FREE ^ M2.ALWAYS), sorted(BARS)),
    )
    for n in ("menu_lcd", "menu_tempo"):
        for x in M2.entries(M2.MENUS[n][1], 0, M2.actions(), M2.scripts(), both=True):
            T(
                f"{n}: {x and x[1]}: the action exists",
                x is None
                or (0, x[0]) in acts
                or (str(0), x[0]) in M2.actions()
                or x[0][1:] in own["classic"],
                x,
            )
    T(
        "without our keys every script in a menu is there itself, has a command of REAPER instead, or is left out",
        all(
            x[0][14:].lower() in FREE or x[2] != x[0]
            for n, b in M2.MENUS.items()
            for x in M2.entries(b[1], b[0], M2.actions(), M2.scripts(), both=True)
            if x and x[0][0] == "_"
        ),
    )
    e = [t for a, t, _ in menu["Floating toolbar 2"] if a != "-1"]
    T(
        "the Edit menu starts as in Logic",
        e[:10]
        == [
            "Undo",
            "Redo",
            "Undo History...",
            "Cut",
            "Copy",
            "Paste",
            "Delete",
            "Select All",
            "Deselect All",
            "Invert Selection",
        ],
        e,
    )
    b = [a for a, t, _ in menu["Floating toolbar 1"] if t.startswith("Split")]
    T(
        "the button Split does the same as its key",
        b == [km[v][B.MAIN]["cmd+t"][0] for v in ("classic",)]
        and "40012" in [a for a, *_ in plain["Floating toolbar 1"]],
        b,
    )
    # older versions of REAPER: install.py leaves out what they do not know
    raw = [open(built(x), "rb").read() for x in I.MENUS.values()]
    maps = [open(f"{ROOT}/dist/KeyMaps/{n}.ReaperKeyMap", "rb").read() for n in I.VARIANTS.values()]
    T(
        "for the present REAPER nothing changes",
        all(I.older_menus(b, (99, 0)) == b for b in raw)
        and all(I.older_keys(b, (99, 0)) == b for b in maps),
    )
    where = lambda n: "e" if n == "Envelope context" else "m" if "MIDI" in n else ""
    used = (
        {
            x
            for b in raw
            for n, l in I.Menus.split(b)
            if n
            for y in l
            for c in re.findall(r"^item_\d+=(4\d{4}) ", y)
            for x in (where(n) + c, *[c] * ("MIDI" not in n))
        }
        | {c.decode() for b in maps for c in re.findall(rb"(?m)^KEY \d+ \d+ (4\d{4}) 0\b", b)}
        | {o for _, o in I.NEW.values()}
    )
    T(
        "the table NEW of install.py has only commands that we use",
        set(I.NEW) <= used,
        set(I.NEW) - used,
    )
    T(
        "... with an older one that exists, or a script of ours",
        all(not o or (B.MAIN, o) in acts or o[1:] in own["classic"] for _, o in I.NEW.values()),
    )
    for v in sorted({(7, x[0][1] - 1) for x in I.NEW.values()}):
        gone = {c for c, x in I.NEW.items() if x[0] > v}
        for f in I.MENUS.values():
            for n, l in sections(f, v).items():
                c = [x[0] for x in l]
                bad = [x for x in l if where(n) + x[0] in gone or where(n) != "m" and x[0] in gone]
                T(
                    f"REAPER 7.{v[1]}: {f}: {n}: nothing that it does not know, no empty submenu, no two lines in a row",
                    not bad
                    and c.count("-2") == c.count("-3")
                    and not any(a in ("-1", "-2") and b in ("-1", "-3") for a, b in zip(c, c[1:]))
                    and c[:1] != ["-1"]
                    and c[-1:] != ["-1"],
                    bad,
                )
        for b in maps:
            k = I.older_keys(b, v)
            T(
                f"REAPER 7.{v[1]}: as many keys as before, none runs something that is not there",
                k.count(b"\nKEY ") == b.count(b"\nKEY ")
                and not {x.decode() for x in re.findall(rb"(?m)^KEY \d+ \d+ (\d+) 0\b", k)} & gone,
            )
    # icons: the same names and sizes for both looks, nothing missing, nothing too much
    from PIL import Image

    used = {x[2] for l in menu.values() for x in l if x[2]}
    T("both files use the same icons", used == {x[2] for l in plain.values() for x in l if x[2]})
    sets = {}
    for v, d in I.ICONS.items():
        d = built(d)
        sets[v] = {os.path.relpath(os.path.join(p, f), d) for p, _, fs in os.walk(d) for f in fs}
        T(
            v + ": every icon in four sizes and no other files",
            sets[v] == {q + f for f in used for q in ("", "125/", "150/", "200/")},
            sets[v] ^ {q + f for f in used for q in ("", "125/", "150/", "200/")},
        )
        for f in sorted(used):
            w = [Image.open(f"{d}/{q}{f}").size for q in ("", "150/", "200/")]
            T(
                f"{v}: {f}: sizes",
                w[0][1] == 30
                and w[0][0] % 3 == 0
                and (
                    "indent" in f
                    or all(
                        y == (3 * round(w[0][0] // 3 * k), 30 * k) for y, k in zip(w[1:], (1.5, 2))
                    )
                ),
                w,
            )
    im = [
        Image.open(built(d) + "/reapertino_catch_s.png").convert("RGB").getpixel((75, 5))
        for d in I.ICONS.values()
    ]
    T("the two looks have their own blue", im == [(39, 110, 184), (0, 104, 181)], im)
    return rep.end()


def export(r, row):
    """what REAPER has in its menu bar, through "Customize menus/toolbars > Import/Export > Export current menu". row: place in the list of menus"""
    name = f"m{row}".replace("-", "e")
    f = f"{r.dir}/MenuSets/{name}.ReaperMenu"
    os.path.exists(f) and os.remove(f)
    r.lua("reaper.defer(function() reaper.Main_OnCommand(1528,0) end)")
    wait(lambda: "Customize menus" in r.windows())
    time.sleep(0.5)
    r.xkey(
        "click:150,22",
        "sleep:0.8",
        *(["Home", *["Down"] * row] if row >= 0 else ["End", *["Up"] * (-row - 1)]),
        "Return",
        "sleep:0.8",
        "click:690,22",
        "sleep:0.8",
        "click:800,95",
    )
    wait(lambda: "Save single menu" in r.windows())
    time.sleep(0.5)
    r.xkey("click:300,324", "sleep:0.3", "ctrl+a", *name, "sleep:0.3", "click:516,383")
    wait(lambda: os.path.exists(f))
    time.sleep(0.5)
    r.xkey("click:618,537")
    wait(lambda: "Customize menus" not in r.windows())
    return open(f).read() if os.path.exists(f) else ""


def export_named(r, row, name):
    """the menu of this name: on other computers the list has a few entries more or less"""
    # without the Media Explorer's five at the end. Twice: on a busy machine a click comes too early
    for i in (0, 5, 1, -1, 2, -2, 3, -3, 4, -4, -5) * 2:
        if (row < 0) != (row + i < 0):
            continue
        t = export(r, row + i)
        if t.lstrip().startswith(f"[{name}]"):
            return t
    return ""


def older_ones(T, r, v, names):
    """an older REAPER, whose own menus are other ones: ours keep of the present menus exactly what it knows, in its menus or in its list of actions"""
    acts = {
        tuple(x.split())
        for x in r.lua(
            'local o={} for _,s in ipairs{0,32060} do local i=0 while true do local id=reaper.kbd_enumerateActions(s,i) if not id or id==0 then break end o[#o+1]=s.." "..id i=i+1 end end return table.concat(o,"\\n")'
        ).split("\n")
    }
    for rel, l in names.items():
        now, fit = sections(rel), sections(rel, v)
        theirs = {
            n: {
                x.split("=", 1)[1].split(" ")[0]
                for x in export_named(r, i, n).split("\n")
                if x.startswith("item_")
            }
            for n, i in l.items()
        }
        every = set().union(*theirs.values())
        for n in l:
            s = str(sec_of(n))
            a, b = {x[0] for x in now[n]}, {x[0] for x in fit[n]}
            knows = lambda c: c in theirs[n] or (s, c) in acts
            T(f'"{n}" was read from this REAPER', len(theirs[n]) > 8)
            # 42323 had another meaning before 7.36
            T(
                f'"{n}": this REAPER knows every entry',
                all(map(knows, b)),
                [x[:2] for x in fit[n] if not knows(x[0])],
            )
            T(
                f'"{n}": what is left out it does not know',
                not any(map(knows, a - b - {"-1", "-2", "-3", "42323"})),
                {x for x in a - b if knows(x)},
            )
            T(
                f'"{n}": what only the older menu had stays in the list of actions',
                all((s, c) in acts for c in theirs[n] - b if c.isdigit()),
                {c for c in theirs[n] - b if (s, c) not in acts},
            )


def test_lab():
    v = reaper_version() or (99, 0)
    rep = Report("menus lab")
    T = rep.check
    menu = sections(I.MENUS[True], v)
    present = v >= max(x[0] for x in I.NEW.values())
    if not present:
        for more, names in (
            ({}, {NATIVE: {"Main edit": 1, "Main item": 4}}),
            ({"sws": True}, {NATIVE_CLICK: CLICK}),
        ):
            with lab(2, **more) as r:
                r.close_about()
                T(
                    "the version is known",
                    r.lua("return reaper.GetAppVersion()").startswith("%d.%02d" % v),
                    v,
                )
                older_ones(T, r, v, names)
    else:
        with lab(2) as r:
            r.close_about()
            g = "".join(export(r, i).rstrip("\n") + "\n\n" for i in (1, 4))
            T(
                "the Edit and Item menus are still those of this REAPER",
                [x for x in g.split("\n") if x]
                == [x for x in open(ROOT + "/" + NATIVE).read().split("\n") if x],
                g[:600],
            )
        with lab(2, sws=True) as r:
            r.close_about()
            own = open(ROOT + "/" + NATIVE_CLICK).read().split("\n\n\n")
            for (n, i), x in zip(CLICK.items(), own):
                q = export_named(r, i, n).strip("\n")
                T(
                    f'the right-click menu "{n}" is still that of this REAPER',
                    q == x.strip("\n"),
                    [
                        l
                        for l in difflib.unified_diff(
                            x.strip("\n").split("\n"), q.split("\n"), lineterm="", n=0
                        )
                    ][:12],
                )
    version = v
    for off, (v, name) in enumerate(I.VARIANTS.items()):
        with lab(
            off,
            files={
                **files(v),
                "reaper-menu.ini": I.older_menus(open(built(I.MENUS[True]), "rb").read(), version),
                "Data/toolbar_icons": built(I.ICONS[v]),
            },
            sws=True,
            ini={"custommenu": 13, "undomaxmem": 256},
        ) as r:
            r.scene(mixer=False)
            code = 'local o={} local function f(s,n,c) local id=n:sub(1,1)=="_" and reaper.NamedCommandLookup(n) or tonumber(n) o[#o+1]=(id>0 and reaper.CountActionShortcuts(s,id) or -1) end '
            l = [
                (n, a, t)
                for n in MAIN_MENUS + MIDI_MENUS + BAR
                for a, t, _ in menu[n]
                if a != "-1" and (n not in BAR or a[0] == "_")
            ]
            got = [
                int(x)
                for x in r.lua(
                    code
                    + " ".join(f'f({sec_of(n)},"{a}")' for n, a, _ in l)
                    + ' return table.concat(o," ")'
                ).split()
            ]
            # Logic 13 has no key of its own for the loops, O shows the project files
            for (n, a, t), k in zip(l, got):
                none = t in (KEYLESS_MIDI if sec_of(n) else KEYLESS) or (v, t) == (
                    "dark13",
                    "Loops",
                )
                T(
                    f"{v}: {n}: {t}: REAPER knows the command" + ("" if none else " and its key"),
                    k >= (0 if none else 1),
                    (a, k),
                )
            # a menu entry does what the key does: open the menu, press the number
            keys = Keys(r.d)
            state = lambda: r.lua(
                'return reaper.CountSelectedMediaItems(0).." "..reaper.CountMediaItems(0)'
            )

            def choose(menu_action, *press):
                r.lua(f"reaper.defer(function() reaper.Main_OnCommand({menu_action},0) end)")
                T(f"{v}: the menu opens", wait(lambda: "'menu'" in r.windows()), r.windows())
                [keys.press(k) for k in press]
                wait(lambda: "'menu'" not in r.windows())
                time.sleep(0.3)

            keys.move(900, 300)
            r.keys()
            n = int(state().split()[1])
            # before that REAPER cannot show a toolbar as a menu, there only our own menu below is
            # tried
            if version >= (7, 26):
                choose(43402, "8")
                T(f"{v}: Select All", state() == f"{n} {n}", state())
                choose(43402, "9")
                T(f"{v}: Deselect All", state() == f"0 {n}", state())
                choose(43402, "8")
                choose(43402, "7")
                T(
                    f"{v}: Delete takes the regions, not the tracks",
                    state() == "0 0" and r.lua("return reaper.CountTracks(0)") == "12",
                    state(),
                )
                choose(43402, "down", "enter")
                T(f"{v}: Undo", state().endswith(f" {n}"), state())
            # the same menu as our button shows it, chosen with the arrow keys from the end
            e = [t for a, t, _ in menu["Floating toolbar 2"] if a != "-1"]
            mine = 'reaper.NamedCommandLookup("_RSREAPERTINO_MENU_EDIT")'
            up = lambda x: ["up"] * (len(e) - e.index(x)) + ["enter"]
            choose(mine, *up("Select All"))
            T(f"{v}: our menu: Select All", state() == f"{n} {n}", state())
            u = r.lua("return reaper.Undo_CanUndo2(0)")
            choose(mine, "escape")
            T(
                f"{v}: our menu: Escape leaves no undo step",
                r.lua("return reaper.Undo_CanUndo2(0)") == u,
            )
            choose(mine, *up("Mute On/Off"))
            T(
                f"{v}: our menu: Mute",
                r.lua('return reaper.GetMediaItemInfo_Value(reaper.GetMediaItem(0,0),"B_MUTE")')
                == "1.0",
            )
            choose(mine, "down", "enter")
            T(
                f"{v}: our menu: Undo",
                r.lua('return reaper.GetMediaItemInfo_Value(reaper.GetMediaItem(0,0),"B_MUTE")')
                == "0.0",
            )
    return rep.end()


if __name__ == "__main__":
    sys.exit(
        max({"files": test_files, "lab": test_lab}[x]() for x in (sys.argv[1:] or ["files", "lab"]))
    )
