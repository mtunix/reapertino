#!/usr/bin/env python3
"""Checks mapping.tsv, scripts.tsv and the built files without REAPER."""

from common import *
import glob, re, subprocess


def i3_keys():
    """chords in our words that i3 takes for itself"""
    f = os.path.expanduser("~/.config/i3/config")
    o = set()
    if not os.path.exists(f):
        return None
    names = {v.lower(): k for k, v in XK.items() if not k.startswith("kp:")}
    names.update({"return": "enter", "grave": "backquote"})
    mode = False
    for l in open(f, errors="replace"):
        if re.match(r'\s*mode\s+".*{', l):
            mode = True
        elif mode and l.strip() == "}":
            mode = False
        m = re.match(r"\s*bind(sym|code)\s+((?:--\S+\s+)*)(\S+)", l)
        if not m or mode or m.group(1) == "code":
            continue
        p = m.group(3).split("+")
        mods = {
            {
                "$mod": "ctrl",
                "mod4": "ctrl",
                "mod1": "alt",
                "control": "cmd",
                "ctrl": "cmd",
                "shift": "shift",
            }.get(x.lower(), "?")
            for x in p[:-1]
        }
        k = p[-1].lower()
        if "?" in mods:
            continue
        o.add(B.norm("+".join([*mods, names.get(k, k)])))
    return o


def check_logic_versions(T, rows):
    """what differs between the two key maps of Classic, Logic 11.2 and 12.3"""
    every_row = B.load("logic-keys.tsv")
    old, new = (
        {(r["page"], r["function"]): r["chord"] for r in every_row if r["version"] == version}
        for version in ("11.2", "12.3")
    )
    T(
        "12.3 is written down as what differs from 11.2",
        new and all(command in old and old[command] != chord for command, chord in new.items()),
        [command for command, chord in new.items() if old.get(command, chord) == chord],
    )
    old, new = (
        {
            (r["section"], r["logic_function"]): r["chord"]
            for r in rows
            if key_map in B.KEY_MAPS_OF[r["variant"]]
        }
        for key_map in ("classic", "classic12")
    )
    differ = sorted(k[1] for k in old.keys() | new.keys() if old.get(k) != new.get(k))
    T(
        "six keys differ between the two versions of classic, the setup window says so",
        differ
        == [
            "Individual Track Zoom In",
            "Individual Track Zoom Out",
            "Individual Track Zoom Reset for All Tracks",
            "Reset Individual Track Zoom",
            "Toggle Individual Track Zoom",
            "Undo History",
        ],
        differ,
    )


def check_numbers_in_texts(T, rows):
    """what README, website and setup window say about how much there is. A key that does the same in
    the piano roll counts once"""

    def text(name):
        with open(f"{ROOT}/{name}", encoding="utf-8") as f:
            return f.read()

    page = text("site/index.html")
    for key_map in ("dark13", "classic", "classic12"):
        chords = {B.norm(r["chord"]) for r in rows if key_map in B.KEY_MAPS_OF[r["variant"]]}
        for name in ("README.md", "site/index.html", "setup/choices.py", "ci/reapack.py"):
            said = [int(n) for n in re.findall(r"[Aa]bout (\d+) key", text(name))]
            T(
                f"{name}: about so many keys as {key_map} has",
                said and all(abs(n - len(chords)) <= 15 for n in said),
                (said, len(chords)),
            )
    big = {what: int(n) for n, what in re.findall(r"<p><b>(\d+)</b>([^<,]+)", page)}
    icons = len(glob.glob(ROOT + "/dist/track_icons/ReaPertino/*.png"))
    T("website: the track icons", big.get("original track icons") == icons, (big, icons))
    # the tests become more all the time: not more than there are, and not far behind
    import run_all

    parts, said = len(run_all.PARTS), big.get("groups of automated tests", 0)
    T("website: the groups of tests", parts * 0.75 <= said <= parts, (said, parts))
    # one article for each, and two for the windows of REAPER: piano roll and mixer
    articles = page.split('id="panels"')[1].split("</section>")[0].count("<article")
    T("website: the panels", big.get("working panels") == articles - 2, (big, articles))


# what only one script may know: (what, how it looks in the code, the script)
ONE_PLACE = (
    (
        "whether a region is there or heard",
        r"""["']C_LANEPLAYS["']""",
        "reapertino_hidden_regions.lua",
    ),
    (
        "how to read the event text of a MIDI region",
        r"""unpack\(["']<?i4B|CCBZ|\\15NOTE""",
        "reapertino_event_text.lua",
    ),
    (
        "where the parameters of the theme are",
        r"ThemeLayout_[GS]etParameter",
        "reapertino_theme_parameters.lua",
    ),
)


def check_one_place(T):
    files = glob.glob(ROOT + "/scripts/*.lua") + glob.glob(ROOT + "/menus/*.lua")
    for what, pattern, home in ONE_PLACE:
        found = {os.path.basename(f) for f in files if re.search(pattern, open(f).read())}
        T(f"{what}: only {home} knows it", found == {home}, sorted(found))


def check_library_name(T):
    """Browser in the look of Logic 13, else Library: no script writes it by itself. The panel has a
    head of its own for each look, the menus get it while they are shown"""
    for file in glob.glob(ROOT + "/scripts/*.lua"):
        name = os.path.basename(file)
        if name in ("reapertino_panel_library_bars.lua", "reapertino_menus.lua"):
            continue
        code = re.sub(r"(?m)^\s*--.*|\s--\s.*", "", open(file, encoding="utf-8").read())
        found = [
            text
            for text in re.findall(r'"([^"\n]*)"', code)
            if "/Library/" not in text
            and re.search(r"^Library$|(?i:\blibrary\b.* |.* \blibrary\b)", text)
        ]
        T(f"{name}: the name of the library comes from panels/look.lua", not found, found)


def main():
    rep = Report("mapping")
    T = rep.check
    rows = B.load("mapping.tsv")
    acts = B.actions()
    S = {r["name"]: r for r in B.load("scripts.tsv")}
    versions = [version for _, version in B.VARIANTS.values()]
    logic = [{**row, "version": version} for version in versions for row in B.logic_rows(version)]
    # only read
    so = os.path.expanduser("~/.config/REAPER/UserPlugins/reaper_sws-x86_64.so")
    sws = open(so, "rb").read() if os.path.exists(so) else None
    # the parts of reapertino_core.lua hold the functions
    core = "".join(
        open(f).read() for f in sorted(glob.glob(ROOT + "/scripts/reapertino_core_*.lua"))
    )
    keys = {(r["version"], r["page"], B.norm(r["chord"])) for r in logic}
    for n, r in enumerate(rows):
        w = f"{r['variant']} {r['section']} {r['chord']} {r['logic_function'][:40]}"
        a = r["action"]
        s = B.MAIN if r["section"] == "main" else B.MIDI
        T(
            w + ": fields",
            r["variant"] in B.KEY_MAPS_OF
            and r["section"] in ("main", "midi")
            and r["grade"] in ("same", "close", "partial")
            and all(r[k] for k in ("group", "logic_function", "chord", "action", "action_name")),
            r,
        )
        if a[0] == "@":
            T(
                w + ": script",
                a[1:] in S and r["action_name"] == "ReaPertino: " + S[a[1:]]["title"],
                a,
            )
        elif a.isdigit():
            T(
                w + ": action",
                (s, a) in acts and acts[s, a][0] == r["action_name"],
                (a, acts.get((s, a))),
            )
        else:
            T(w + ": SWS action", sws is None or a.encode() in sws, a)
        if r["grade"] != "same":
            T(
                w + ": a weak match is explained",
                bool(r["note"]) or "Velocity" in r["action_name"] or "velocity" in r["action_name"],
            )
        if r["logic_page"] != "-":
            for v in [B.VARIANTS[key_map][1] for key_map in B.KEY_MAPS_OF[r["variant"]]]:
                k = B.norm(r["chord"])
                T(
                    f"{w}: Logic {v} has this key",
                    (v, r["logic_page"], k) in keys
                    or "Screenset" in r["logic_function"]
                    and (v, r["logic_page"], "kp:" + k) in keys,
                )
    for r in S.values():
        T(
            f"script {r['name']}: function exists",
            re.search(r"function L\." + r["call"].split("(")[0] + r"\(", core),
            r["call"],
        )
    used = (
        {r["action"][1:] for r in rows if r["action"][0] == "@"}
        | {"setup", "setup_undo", "mouse", "mouse_undo", "nothing", "clear_marquee"}
        # Logic has no key for them, they are only in the action list
        | {"plugin_up", "plugin_down", "plugins_sort"}
        | set(
            re.findall(
                r"@(\w+)/",
                open(ROOT + "/menus/toolbars.py").read()
                + open(ROOT + "/menus/context_menus.py").read(),
            )
        )
        | {x.removeprefix("_RSREAPERTINO_").lower() for x in commands_of_the_theme()}
        | {x.lower() for x in re.findall(r'"_RSREAPERTINO_(\w+)",\s*"', core)}
        | {
            x.lower()
            for x in re.findall(
                r"=_RSREAPERTINO_(\w+)", open(ROOT + "/installer/older_reaper.py").read()
            )
        }
    )
    T("every script is used", set(S) == used, set(S) ^ used)
    check_logic_versions(T, rows)
    check_numbers_in_texts(T, rows)
    check_one_place(T)
    check_library_name(T)
    i3 = i3_keys()
    extra = {r["chord"]: r["extra"] for r in B.load("extra-keys.tsv")}
    for v in B.VARIANTS:
        try:
            km = B.keymap(v, acts)
        except ValueError as e:
            T(v + ": no key twice", False, e)
            continue
        for s in km:
            seen = {}
            for ch, (cmd, _) in km[s].items():
                c = B.code(ch)[:2]
                T(f"{v} {s} {ch}: one entry per key code", c not in seen, seen.get(c))
                seen[c] = ch
        if i3 is not None:
            T("the i3 configuration was understood", len(i3) > 20, len(i3))
            for ch, (cmd, _) in km[B.MAIN].items():
                if cmd != "0" and ch in i3:
                    T(
                        f"{v} {ch}: i3 owns it, there is an extra key",
                        ch in extra
                        and B.norm(extra[ch]) not in i3
                        and km[B.MAIN][B.norm(extra[ch])][0] == cmd,
                        ch,
                    )
        T(
            v + ": Esc, Space and Enter do something",
            all(
                km[B.MAIN][k][0] != "0" for k in ("escape", "space", "enter", "backspace", "delete")
            ),
        )
    c = subprocess.run(
        [sys.executable, "-B", ROOT + "/keymap/build.py", "--check"], capture_output=True, text=True
    )
    T("built files", c.returncode == 0, c.stdout + c.stderr)
    return rep.end()


if __name__ == "__main__":
    sys.exit(main())
