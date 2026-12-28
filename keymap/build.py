#!/usr/bin/env python3
"""mapping.tsv -> dist/KeyMaps/ReaPertinoClassic.ReaperKeyMap and ReaPertinoDark13.ReaperKeyMap, scripts/reapertino_*.lua, KEYS.md

  python3 keymap/build.py            writes everything
  python3 keymap/build.py --check    only says whether the files are up to date

Rules
- A key of the mapping replaces what REAPER had there.
- A factory shortcut on a key that has a meaning in Logic, mapped or not, is switched off (command 0), and so are the two in DEAD. All other factory shortcuts stay.
- The piano roll does not hand unknown keys to the arrange window by itself, so every arrange key without an own meaning there gets
  40401 "Pass through key to main window". The event list is treated the same way. Commands that edit regions or delete and rebuild
  tracks are not handed on: in the piano roll they would change things that nobody looks at. They get a script that does nothing, because
  the MIDI editor hands every free or switched off key with Ctrl, Alt or Super to the arrange window (tested in 7.86).
"""

import csv, os, sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
ACTIONS = ROOT + "/keymap/reaper-7.86-actions.tsv"
VARIANTS = {"classic": ("ReaPertinoClassic", "11.2"), "dark13": ("ReaPertinoDark13", "13.0")}
MAIN, MIDI, LIST = 0, 32060, 32061
FOLDER = "ReaPertino"  # under REAPER's Scripts folder
PASS = "40401"
# arrange commands that work in the arrange window only: these groups without the exceptions, and these actions
ONLY_GROUPS = {"Regions: select", "Regions: edit", "Takes"}
PASS_ANYWAY = {
    "40072",
    *("@nudge_" + x for x in ("bar", "beat", "division", "tick", "frame", "sample", "1ms", "10ms")),
}
ONLY_ACTIONS = {
    "@delete_tracks",
    "@create_stack",
    "40405",
    "43588",
    "@flatten_stack",
    "@color_tracks",
    "@name_tracks",
    "@automation_del_visible",
    "@automation_del_all",
    "@hide_tracks",
}


def arrange_only(row):
    return (
        row["action"] in ONLY_ACTIONS
        or row["group"] in ONLY_GROUPS
        and row["action"] not in PASS_ANYWAY
    )


# ---- key codes (Linux, tested in REAPER 7.86) ----
PUNCT = {
    "semicolon": (186, ";", ":"),
    "equal": (187, "=", "+"),
    "comma": (188, ",", "<"),
    "minus": (189, "-", "_"),
    "period": (190, ".", ">"),
    "slash": (191, "/", "?"),
    "backquote": (192, "`", "~"),
    "bracketleft": (219, "[", "{"),
    "backslash": (220, "\\", "|"),
    "bracketright": (221, "]", "}"),
    "quote": (222, "'", '"'),
}
NAMED = {
    "left": (32805, "Left"),
    "up": (32806, "Up"),
    "right": (32807, "Right"),
    "down": (32808, "Down"),
    "home": (32804, "Home"),
    "end": (32803, "End"),
    "pageup": (32801, "Page Up"),
    "pagedown": (32802, "Page Down"),
    "insert": (32813, "Insert"),
    "delete": (32814, "Delete"),
    "backspace": (8, "Backspace"),
    "enter": (13, "Enter"),
    "tab": (9, "Tab"),
    "space": (32, "Space"),
    "escape": (27, "ESC"),
    **{f"f{i}": (111 + i, f"F{i}") for i in range(1, 13)},
}
KEYPAD = {
    "0": (96, "0"),
    **{str(i): (96 + i, str(i)) for i in range(1, 10)},
    "multiply": (106, "*"),
    "plus": (107, "+"),
    "minus": (109, "-"),
    "period": (110, "."),
    "slash": (111, "/"),
    "enter": (32781, "Enter"),
}
WHEEL = {"wheel": (248, "Mousewheel"), "hwheel": (216, "HorizWheel")}
BIT = {"cmd": 8, "alt": 16, "ctrl": 32, "shift": 4}
WBIT = {"cmd": 1, "alt": 2, "shift": 4}


def split(ch):
    m = ch.split("+")
    return frozenset(m[:-1]), m[-1]


def code(ch):
    """chord in Logic's words -> (flag, code, name as REAPER writes it)"""
    m, k = split(ch)
    mods = "".join(
        n + "+"
        for x, n in (("cmd", "Ctrl"), ("alt", "Alt"), ("shift", "Shift"), ("ctrl", "Logo"))
        if x in m
    )
    if k in WHEEL:
        c, n = WHEEL[k]
        return 255, c + sum(WBIT[x] for x in m), mods + n
    f = 1 + sum(BIT[x] for x in m)
    if k.startswith("kp:"):
        c, n = KEYPAD[k[3:]]
        return f, c, mods + "NumPad " + n
    if k in PUNCT:
        c, a, b = PUNCT[k]
        sh = "shift" in m
        n = mods.replace("Shift+", "") + b if sh else mods + a
        # REAPER stores these as characters
        if m <= {"shift"}:
            return 0, ord(b if sh else a), n
        return f, c, n
    if k in NAMED:
        return f, NAMED[k][0], mods + NAMED[k][1]
    # Shift+digit arrives as the character too (US keyboard); KEY 5 49 never fires
    if k.isdigit() and "shift" in m:
        c = ")!@#$%^&*("[int(k)]
        return f - 5, ord(c), mods.replace("Shift+", "") + c
    return f, ord(k.upper()), mods + k.upper()


_names = None


def by_name(name):
    """name in REAPER's action list -> chord"""
    global _names
    if _names is None:
        _names = {}
        keys = (
            list("abcdefghijklmnopqrstuvwxyz0123456789")
            + list(PUNCT)
            + list(NAMED)
            + ["kp:" + k for k in KEYPAD]
        )
        for i in range(16):
            mods = [x for j, x in enumerate(("ctrl", "alt", "shift", "cmd")) if i >> j & 1]
            for k in keys + (list(WHEEL) if "ctrl" not in mods else []):
                c = "+".join(mods + [k])
                _names[code(c)[2]] = c
    return _names.get(name)


def linux(ch):
    """chord -> name on this keyboard for people"""
    m, k = split(ch)
    n = {"cmd": "Ctrl", "ctrl": "Super", "alt": "Alt", "shift": "Shift"}
    p = {"pageup": "Page Up", "pagedown": "Page Down", "wheel": "wheel", "hwheel": "sideways wheel"}
    arrows = {"left": "Left", "right": "Right", "up": "Up", "down": "Down"}
    if k.startswith("kp:"):
        t = "Keypad " + KEYPAD[k[3:]][1]
    elif k in PUNCT:
        t = PUNCT[k][1]
    else:
        t = p.get(k) or arrows.get(k) or (k.capitalize() if len(k) > 1 else k.upper())
    return "+".join([n[x] for x in ("cmd", "ctrl", "alt", "shift") if x in m] + [t])


# ---- data ----
def tsv(name):
    with open(os.path.join(HERE, name), encoding="utf-8", newline="") as f:
        return list(
            csv.DictReader(
                (l for l in f if not l.startswith("#")),
                delimiter="\t",
                quoting=csv.QUOTE_NONE,
                strict=True,
                lineterminator="\n",
            )
        )


def load(name):
    out = []
    for r in tsv(name):
        out.append({k: (v or "").rstrip("\r\n") for k, v in r.items()})
    return out


def actions():
    a = {}
    with open(ACTIONS, encoding="utf-8", errors="replace") as f:
        for l in f:
            p = l.rstrip("\n").split("\t")
            if len(p) > 3 and p[0].isdigit():
                a[int(p[0]), p[1]] = (p[2], [x for x in p[3].split(" | ") if x])
    return a


def factory(acts):
    """{section: {chord: [ids]}} of REAPER's own shortcuts"""
    out = {MAIN: {}, MIDI: {}, LIST: {}}
    unknown = []
    for (s, i), (n, keys) in acts.items():
        if s not in out:
            continue
        for k in keys:
            c = by_name(k)
            if c:
                out[s].setdefault(c, []).append(i)
            else:
                unknown.append((s, i, k))
    return out, unknown


# mouse wheel as in Logic: scroll, Shift = sideways, Option = zoom tracks, Command = zoom time
WHEELS = [
    ("wheel", "989", "40432", "scroll up and down"),
    ("shift+wheel", "977", "40660", "scroll sideways"),
    ("alt+wheel", "1000", "40430", "zoom vertically"),
    ("cmd+wheel", "990", "40431", "zoom horizontally"),
]
SCRIPT_IN_MIDI = None
# factory keys that never fire on Linux (Shift+digit arrives as a character, see code()) but would
# stand in the menus instead of Logic's Alt+Up and Alt+Down
DEAD = [(5, 48, "Shift+0"), (5, 57, "Shift+9")]


def script_id(name, sec):
    return "_RSREAPERTINO_" + name.upper() + {MAIN: "", MIDI: "_MIDI", LIST: "_LIST"}[sec]


def keymap(variant, acts=None):
    """returns [(chord, command, section, why)], sorted, one per key and section"""
    acts = acts or actions()
    ver = VARIANTS[variant][1]
    fac, _ = factory(acts)
    rows = [r for r in load("mapping.tsv") if r["variant"] in ("both", variant)]
    extra = {r["chord"]: r["extra"] for r in load("extra-keys.tsv")}
    # keys that mean something in Logic's arrange window or editors
    editors = {"Tables. Various Editors", "Piano Roll", "Event Editor"}
    arrange = {
        "Global Commands",
        "Global Control Surfaces Commands",
        "Various Windows",
        "Main Windows Tracks and Various Editors",
        "Main Window Tracks",
        "Views Showing Time Ruler",
        "Views Showing Automation",
        "Windows Showing Audio Files",
    }
    logic = [r for r in load("logic-keys.tsv") if r["version"] == ver]
    used = {MAIN: {split_norm(r["chord"]) for r in logic if r["page"] in arrange}}
    used[MIDI] = used[LIST] = used[MAIN] | {
        split_norm(r["chord"]) for r in logic if r["page"] in editors
    }
    out = {MAIN: {}, MIDI: {}, LIST: {}}
    only = set()

    def put(s, ch, cmd, why):
        ch = norm(ch)
        if ch in out[s]:
            raise ValueError(f"{variant}: key {ch} twice in section {s}: {out[s][ch]} and {cmd}")
        out[s][ch] = (cmd, why)

    for r in rows:
        a = r["action"]
        secs = [MAIN] if r["section"] == "main" else [MIDI, LIST]
        for s in secs:
            if a[0] == "@":
                cmd = script_id(a[1:], s)
            elif a.isdigit():
                if s == LIST and (LIST, a) not in acts:
                    continue
                cmd = a
            else:
                cmd = "_" + a
            put(s, r["chord"], cmd, r["action_name"])
            if s == MAIN and arrange_only(r):
                only |= {norm(r["chord"]), norm(extra.get(r["chord"], r["chord"]))}
            if s == MAIN and r["chord"] in extra:
                put(
                    s,
                    extra[r["chord"]],
                    cmd,
                    r["action_name"] + " (extra key, i3 owns the first one)",
                )
    # Esc must not throw the cycle range away. REAPER's own action makes an undo step, and Redo
    # would be lost
    put(MAIN, "escape", script_id("clear_marquee", MAIN), "ReaPertino: Clear marquee")
    put(
        MAIN,
        "cmd+delete",
        script_id("delete_tracks", MAIN),
        "ReaPertino: Delete track (like Ctrl+Backspace)",
    )
    only.add("cmd+delete")
    put(MIDI, "up", PASS, "track above")
    put(MIDI, "down", PASS, "track below")
    put(LIST, "up", "40414", "Navigate: Select previous note")
    put(LIST, "down", "40413", "Navigate: Select next note")
    for ch, a, b, why in WHEELS:
        put(MAIN, ch, a, why)
        put(MIDI, ch, b, why)
    put(MIDI, "alt+cmd+wheel", "0", "")
    put(MAIN, "alt+cmd+wheel", "0", "")
    for s in (MIDI, LIST):
        for ch in list(out[MAIN]):
            if split(ch)[1] in WHEEL or ch == "escape" or ch in out[s]:
                continue
            if ch in only:
                out[s][ch] = (script_id("nothing", s), "arrange window only: " + out[MAIN][ch][1])
                continue
            out[s][ch] = (PASS, "to the arrange window: " + out[MAIN][ch][1])
    for s in out:
        for ch, ids in fac[s].items():
            if ch in out[s] or split_norm(ch) not in used[s]:
                continue
            out[s][ch] = ("0", "was: " + acts[s, ids[0]][0])
    return out


def norm(ch):
    m, k = split(ch)
    return "+".join([x for x in ("ctrl", "alt", "shift", "cmd") if x in m] + [k])


split_norm = norm


def scripts_used(km):
    return sorted({(c, s) for s in km for c, _ in km[s].values() if c.startswith("_RSREAPERTINO_")})


SEC_NAME = {MAIN: "Main", MIDI: "MIDI Editor", LIST: "MIDI Event List Editor"}


def keymap_text(variant, acts=None):
    acts = acts or actions()
    km = keymap(variant, acts)
    L = []
    have = set()
    S = {r["name"]: r for r in load("scripts.tsv")}
    for n, r in S.items():
        for s in (MAIN, MIDI, LIST):
            i = script_id(n, s)
            if s == MAIN or s == MIDI and n.startswith("midi_") or (i, s) in set(scripts_used(km)):
                L.append(
                    f'SCR 4 {s} {i[1:]} "ReaPertino: {r["title"]}" "{FOLDER}/reapertino_{n}.lua"'
                )
                have.add((i, s))
    for x in scripts_used(km):
        if x not in have:
            raise ValueError(f"no script for {x}")
    for s in km:
        for ch, (cmd, why) in sorted(km[s].items(), key=lambda x: (code(x[0])[1], code(x[0])[0])):
            f, c, n = code(ch)
            L.append(
                f"KEY {f} {c} {cmd} {s}\t\t # {SEC_NAME[s]} : {n} : "
                + ("DISABLED DEFAULT, " if cmd == "0" else "")
                + why.replace("\n", " ")
            )
    L += [
        f"KEY {f} {c} 0 {MAIN}\t\t # Main : {n} : DISABLED DEFAULT, never fires on Linux"
        for f, c, n in DEAD
    ]
    return "\n".join(L) + "\n"


def wrapper(name, call, title):
    return f"""-- ReaPertino: {title}. Written by keymap/build.py, do not edit.
local _, file, S = reaper.get_action_context()
local L = dofile(file:match("^(.*[/\\\\])") .. "reapertino_core.lua"); L.begin()
L.{call}
"""


def outputs():
    acts = actions()
    o = {}
    for v, (n, _) in VARIANTS.items():
        o[f"dist/KeyMaps/{n}.ReaperKeyMap"] = keymap_text(v, acts)
    for r in load("scripts.tsv"):
        o[f"scripts/reapertino_{r['name']}.lua"] = wrapper(r["name"], r["call"], r["title"])
    import keys_md

    o["KEYS.md"] = keys_md.text()
    return o


# only files with this line are ever deleted, all others are written by hand
WRITTEN = "Written by keymap/build.py, do not edit."


def written(f):
    with open(ROOT + "/scripts/" + f, encoding="utf-8") as h:
        return WRITTEN in h.readline()


def main():
    sys.path.insert(0, HERE)
    o = outputs()
    bad = []
    for p, t in o.items():
        f = os.path.join(ROOT, p)
        if "--check" in sys.argv:
            if not os.path.exists(f) or open(f, encoding="utf-8").read() != t:
                bad.append(p)
        else:
            os.makedirs(os.path.dirname(f), exist_ok=True)
            open(f, "w", encoding="utf-8").write(t)
    old = [
        f
        for f in os.listdir(ROOT + "/scripts")
        if f.startswith("reapertino_") and "scripts/" + f not in o and written(f)
    ]
    if "--check" in sys.argv:
        print("out of date: " + ", ".join(bad + old) if bad + old else "up to date")
        return bool(bad + old)
    for f in old:
        os.remove(ROOT + "/scripts/" + f)
    print(f"{len(o)} files written")


if __name__ == "__main__":
    sys.exit(main())
