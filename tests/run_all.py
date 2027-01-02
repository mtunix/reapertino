#!/usr/bin/env python3
"""Runs all tests, at most two REAPERs at once. A failed part is repeated once alone, because key tests depend on a responsive machine.

  python3 tests/run_all.py [-j N] [--display N] [part of a name ...]

Uses the displays N to N+9 for the first and N+10 to N+19 for the second REAPER (default 160 to 179), your own display and REAPER stay untouched."""

import argparse, concurrent.futures as F, os, queue, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
PARTS = [
    ("mapping", "check_mapping.py"),
    ("cheat sheets", "test_cheat_sheets.py"),
    ("layout", "check_layout.py"),
    *((f"layout 125 {v}", f"test_layout_125.py {v}") for v in ("classic", "dark13")),
    *((f"strip icons {v}", f"test_strip_icons.py {v}") for v in ("classic", "dark13")),
    ("theme files", "test_theme.py"),
    *((f"layout warnings {v}", f"test_layout_warnings.py {v}") for v in ("classic", "dark13")),
    ("tools", "test_tools.py"),
    ("panels", "test_panels.py"),
    *((f"panels again {v}", f"test_panels.py again {v}") for v in ("dark13", "classic")),
    ("older REAPER", "test_old.py"),
    ("saved files", "test_files.py"),
    ("event text", "test_event_text.py"),
    ("menus files", "check_menus.py files"),
    ("menus lab", "check_menus.py lab"),
    ("installer files", "test_install.py files"),
    ("installer systems", "test_install.py systems"),
    ("installer lab", "test_install.py lab"),
    *((f"installer parts {n}", f"test_install.py parts {n}/4") for n in (1, 2, 3, 4)),
    ("installer Logic versions", "test_install.py logic"),
    ("installer trouble", "test_install.py trouble"),
    ("installer upgrade", "test_install.py upgrade"),
    ("installer new name", "test_install.py named"),
    ("installer again", "test_install.py again"),
    ("installer rewritten", "test_install.py rewritten"),
    ("installer menu bar", "test_install.py menubar"),
    ("installer toolbars", "test_install.py toolbars"),
    ("installer older", "test_install.py older"),
    ("installer startup", "test_install.py startup"),
    *(
        (f"inspector {n}", f"test_inspector.py {n}")
        for n in (
            "start",
            "mouse",
            "slots",
            "places",
            "odd",
            "quantize",
            "values",
            "pieces",
            "settings",
            "menu",
            "loading",
            "parts",
            "look",
            "look classic",
        )
    ),
    *(
        (f"plug-in categories {n}", f"test_plugin_categories.py {n}")
        for n in ("rules", "names", "browse", "library")
    ),
    *(
        (f"skip cycle {n}", f"test_skip_cycle.py {n}")
        for n in ("sound", "ways", "project", "alternatives", "signs", "signs classic")
    ),
    *(
        (f"alternatives {n}", f"test_alternatives.py {n}")
        for n in (
            "engine",
            "random 1",
            "random 2",
            "random 3",
            "safe",
            "act",
            "regions",
            "together",
            "piano",
            "look dark13",
            "look classic",
        )
    ),
    *((f"freeze {n}", f"test_freeze.py {n}") for n in ("act", "look", "look classic")),
    *(
        (f"new tracks {n}", f"test_newtracks.py {n}")
        for n in (
            "engine",
            "load",
            "meanwhile",
            "busy",
            "sounds",
            "library",
            "window",
            "modal",
            "handover",
            "look",
            "look classic",
            "wm",
            "bare",
        )
    ),
    *(
        (f"bounce {n}", f"test_bounce.py {n}")
        for n in (
            *(f"heard {i}/6" for i in range(1, 7)),
            "options",
            "marquee",
            "places",
            "files",
            "safe",
            *(f"odd {i}/8" for i in range(1, 9)),
            "window 1",
            "window 2",
            "window 3",
            "window 3 classic",
            "modal",
            "look",
            "look classic",
            "wm",
            "bare",
        )
    ),
    *(
        (f"search {n}", f"test_search.py {n}")
        for n in ("loops", "windows", "sounds", "panel", "classic")
    ),
    *(
        (f"library {n}", f"test_library.py {n}")
        for n in (
            "files",
            "name",
            "lab",
            "save",
            "settings",
            "look",
            "look classic",
            "dexed",
            "plugins",
        )
    ),
    *(
        (f"live {n}", f"test_live.py {n}")
        for n in (
            "sound",
            "gone",
            "engine",
            "making",
            "moves",
            "tempo",
            "times",
            "taken",
            "grid",
            "render",
            "numbers",
            "missing",
            "doubts",
            "alternatives",
            "window",
        )
    ),
    *(
        (f"loops {n}", f"test_loops.py {n}")
        for n in (
            "files",
            "many",
            "place",
            "tempo",
            "sound",
            "heard",
            "saved",
            "panel",
            "hands",
            "drag",
            "edges",
            "look",
            "look classic",
        )
    ),
    *(
        (f"midi fx {n}", f"test_midi_fx.py {n}")
        for n in (
            "files",
            "arp",
            "model",
            "model 2",
            "blocks",
            "live",
            "small",
            "held",
            "bypass",
            "window",
            "window classic",
        )
    ),
    *(
        (f"smart {n}", f"test_smart.py {n}")
        for n in (
            "engine",
            "records",
            "panel",
            "more",
            "fine",
            "hold",
            "edges",
            "look",
            "look dark13 1.5",
            "look dark13 2",
            "look classic",
            "look classic 1.5",
            "samplers",
            "plugins",
            "late Surge",
            "late Six Vital",
            "heard Diva",
            "heard Hive",
            "heard Dexed",
            "heard Odin2",
            "heard ReaSynth",
            "heard TAL",
            "heard Surge",
            "heard Vital",
            "heard Six",
        )
    ),
    ("convert drums", "test_convert.py drums"),
    ("convert sampler", "test_convert.py sampler"),
    ("convert windows dark13", "test_convert.py windows dark13"),
    ("convert windows classic", "test_convert.py windows classic"),
    *(
        (f"transform {n}", f"test_transform.py {n}")
        for n in (
            "sets",
            "conditions",
            "operations",
            "random",
            "regions",
            "safe",
            "panel",
            "around",
            "wm",
            "look",
            "look classic",
        )
    ),
    *(
        (f"analyzer mixer {n}", f"test_analyzer_mixer.py {n}")
        for n in ("move", "slots", "names", "names 1.25", "names classic 2", "midi", "stacks")
    ),
    *(
        (f"analyzer {n}", f"test_analyzer.py {n}")
        for n in (
            "chain",
            "playing",
            "sound",
            "hear",
            "panel",
            "paint",
            "paint classic 2",
            "lists",
            "without",
            "look",
            "look dark13 2",
            "look classic",
            "look classic 2",
        )
    ),
    *(
        (f"lists {n}", f"test_lists.py {n}")
        for n in (
            "own",
            "events",
            "meanwhile",
            "order",
            "places",
            "tempo",
            "dialog",
            "panel",
            "hands",
            "follow",
            "big",
            "look",
            "look classic",
            "ink",
            "ink dark13 1.5",
            "ink classic",
            "ink classic 1.5",
            "ink classic 2",
        )
    ),
    *(
        (f"steps {n}", f"test_steps.py {n}")
        for n in (
            "engine",
            "regions",
            "modes",
            "life",
            "convert",
            "panel",
            "panel classic",
            "buttons",
            "buttons classic",
            "sound",
            "sound classic",
            "edges",
            "keys",
            "keys dark13 odd",
            "delete",
            "waits",
            "live",
            "lanes",
            "losses",
            "view",
            "menus",
            "menus all",
            "render",
            "big",
        )
    ),
    *(
        (f"flex ear {n}", f"test_flex_ear.py {n}")
        for n in ("drums", "tones", "files", "sections", "steps", "wave", "rules")
    ),
    *((f"pitch {n}", f"test_pitch.py {n}") for n in ("notes", "curve", "line")),
    *(
        (f"pitch ear {n}", f"test_pitch_ear.py {n}")
        for n in ("voices", "notes", "hard", "players", "several", "drums", "files", "steps")
    ),
    *(
        (f"pitch voice {n}", f"test_pitch_voice.py {n}")
        for n in ("pass", "pitch", "notes", "clear", "vibrato", "formants", "rates", "odd", "play")
    ),
    *(
        (f"pitch region {n}", f"test_pitch_region.py {n}")
        for n in ("write", "later", "turned", "sound", "looped", "pulled")
    ),
    *(
        (f"pitch panel {n}", f"test_pitch_panel.py {n}")
        for n in (
            "hands",
            "keys",
            "settings",
            "regions",
            "echo",
            "tabs",
            "look",
            "look classic",
            "look dark13 1.5",
            "look classic 2",
        )
    ),
    *(
        (f"flex {n}", f"test_flex.py {n}")
        for n in (
            "places",
            "plan",
            "rules",
            "heard",
            "members",
            "life",
            "write",
            "sets",
            "changes",
            "fit",
            "random1",
            "random2",
            "takes",
            "feel",
            "kits",
            "shift",
            "tempo",
        )
    ),
    *(
        (f"flex panel {n}", f"test_flex_panel.py {n}")
        for n in (
            "hands",
            "hands classic",
            "settings",
            "settings classic",
            "keys",
            "menus",
            "regions",
            "others",
            "clicks",
            "long",
            "several",
            "several classic",
            "along",
            "along classic",
            "fits",
            "fits classic",
            "tabs",
            "feel",
            "players",
            "notes",
            "playing",
            "cost",
            "look",
            "look classic",
            "look dark13 1.5",
            "look dark13 2",
        )
    ),
    *((f"together {n}", f"test_together.py {n}") for n in ("covered", "redo", "stall")),
    *((f"shortcuts {v}", f"test_keys.py {v} names") for v in ("classic", "classic12", "dark13")),
    ("press classic12 main", "test_keys.py classic12 main"),
    *(
        (f"press {v} {s}", f"test_keys.py {v} {s}")
        for v in ("classic", "dark13")
        for s in ("main", "midi", "list")
    ),
    *(
        (f"behaviour {n}", f"test_behaviour.py {n}")
        for n in (
            "main",
            "midi",
            "docked",
            "dark13",
            "wheel",
            "safety",
            "details",
            "piano",
            "area",
            "flow",
            "record",
            "harm",
            "logic",
            "session",
        )
    ),
    *(
        (f"scripts {n}", f"test_scripts.py {n}")
        for n in ("arrange", "tracks", "regions", "midi", "marquee", "edit", "notes", "review")
    ),
    *(
        (f"results regions {n}", f"test_results_regions.py {n}")
        for n in (
            "delete",
            "cut",
            "overwrite",
            "flatten",
            "trim",
            "nudge",
            "move",
            "repeat",
            "select",
            "rotate",
            "section",
            "rest",
            "held",
        )
    ),
    *(
        (f"results tracks {n}", f"test_results_tracks.py {n}")
        for n in (
            "cut",
            "move",
            "auto",
            "lines",
            "tracks",
            "cycle",
            "playhead",
            "notes",
            "pick",
            "views",
            "dialogs",
            "undo",
            "screensets",
            "export",
            "bare",
        )
    ),
    *(
        (f"sweep {n}", f"test_sweep.py {c}")
        for n, c in (
            ("regions 1", "regions 1/3"),
            ("regions 2", "regions 2/3"),
            ("regions 3", "regions 3/3"),
            ("transport", "transport"),
            ("tracks 1", "tracks 1/2"),
            ("tracks 2", "tracks 2/2"),
            ("views", "views settings"),
            ("notes", "notes"),
        )
    ),
    *(
        (f"sessions {n}", f"test_sessions.py {n}")
        for n in ("song", "takes", "regions", "piano", "mix", "library", "newtracks", "regression")
    ),
    *((f"region colours {v}", f"test_region_colors.py {v}") for v in ("classic", "dark13")),
    *(
        (f"right-click {n} {v}", f"test_context_menus.py {v} {menus}")
        for v in ("dark13", "classic")
        for n, menus in (
            ("regions", "Media"),
            ("tracks", "Track|TCP|Mixer"),
            ("arrange", "Ruler|Envelope"),
            ("notes", "MIDI"),
        )
    ),
    ("windows dark13", "test_windows.py dark13"),
    ("windows classic", "test_windows.py classic"),
    ("mixer dark13", "test_mixer.py dark13"),
    ("mixer classic", "test_mixer.py classic"),
    *(
        (f"mixer slots {n}", f"test_mixer_slots.py {n}")
        for n in ("move", "sort", "live", "click", "look", "old")
    ),
    ("mixer slots look classic 1.5", "test_mixer_slots.py look classic 1.5"),
    ("mixer slots look 1.25", "test_mixer_slots.py look 1.25"),
    ("mixer slots look 2", "test_mixer_slots.py look 2"),
    ("mixer slots click classic", "test_mixer_slots.py click classic"),
    ("mixer slots click without keys", "test_mixer_slots.py click without-keys"),
    *((f"theme only {v}", f"test_theme_only.py {v}") for v in ("classic", "dark13")),
    ("piano dark13", "test_piano.py dark13"),
    ("piano classic", "test_piano.py classic"),
    *(
        (f"other regions {n}", f"test_other_regions.py {n}")
        for n in (
            "switch",
            "restarted",
            "mouse",
            "commands",
            "tracks",
            "views",
            "score",
            "tabs",
            "pooled",
            "at_random",
            "many",
            "look",
            "mouse classic",
            "look classic",
        )
    ),
    ("piano keys undo", "test_piano_keys.py undo"),
    ("piano keys soon", "test_piano_keys.py soon"),
    ("piano keys same", "test_piano_keys.py same"),
    ("piano keys nudge", "test_piano_keys.py nudge"),
    ("piano keys quick", "test_piano_keys.py quick"),
    ("piano keys unquantize", "test_piano_keys.py unquantize"),
    ("piano keys transpose", "test_piano_keys.py transpose"),
    ("piano keys follow", "test_piano_keys.py follow"),
    ("floating wm", "test_floating.py wm"),
    ("floating plain", "test_floating.py plain"),
    ("piano keys others", "test_piano_keys.py others"),
    ("arrange dark13", "test_arrange.py dark13"),
    ("arrange classic", "test_arrange.py classic"),
    *((f"bars {n}", f"test_bars.py {n}") for n in ("look", "click", "narrow")),
    ("headers dark13", "test_headers.py dark13"),
    ("headers classic", "test_headers.py classic"),
    *((f"headers level {v}", f"test_header_level.py {v}") for v in ("dark13", "classic")),
    *(
        (f"headers thumb {v} {s}", f"test_level_behind_thumb.py {v} {s}")
        for v in ("dark13", "classic")
        for s in ("1", "1.25", "1.5", "2")
    ),
    ("speed", "test_speed.py"),
    ("theme parameters", "test_theme_parameters.py"),
    *(
        (f"pairs {part} {share}", f"test_pairs.py {part} {share}")
        for part in ("audio", "notes")
        for share in ("1/2", "2/2")
    ),
    *((f"headers slots {v}", f"test_header_slots.py {v}") for v in ("dark13", "classic")),
    *(
        (f"look corners {v}", f"test_look_corners.py {v}")
        for v in ("dark13", "classic", "dark13 1.25", "classic 1.5", "dark13 2")
    ),
    ("setup", "test_setup.py"),
    *(
        (f"setup window {n}", f"test_window.py {n}")
        for n in ("pages", "screens", "index", "reaper", "look dark13", "look classic")
    ),
    ("icons names", "test_track_icons.py names"),
    ("icons lab", "test_track_icons.py lab"),
    *(
        (f"stacks {n}", f"test_track_stacks.py {n}")
        for n in ("clicks", "undo", "projects", "harmless", "heard", "switch load", "behind bare")
    ),
]
# what older REAPERs do differently (scripts/reapertino_compat.lua): CI runs these with some of them
OLD = (
    "older REAPER",
    "mixer slots old",
    "lists own",
    "installer files",
    "menus lab",
    "freeze act",
    "alternatives safe",
    "alternatives act",
    "other regions views",
    "other regions score",
    "lists events",
    "lists places",
    "lists tempo",
    "lists panel",
    "transform operations",
    "transform regions",
    "transform safe",
    "transform panel",
    "smart engine",
    "steps modes",
    "inspector mouse",
    "stacks clicks",
    "stacks undo",
    "results tracks auto",
    "results tracks lines",
    "behaviour main",
)


def main():
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    p.add_argument("-j", type=int, default=2)
    p.add_argument("--display", type=int, default=160)
    p.add_argument(
        "--shard",
        default="1/1",
        help="2/16: only the second of 16 shares, for tests on several machines",
    )
    p.add_argument("--old", action="store_true", help="only the parts for an older REAPER")
    p.add_argument("names", nargs="*")
    a = p.parse_args()
    i, n = map(int, a.shard.split("/"))
    parts = [
        x
        for x in PARTS
        if (not a.old or x[0] in OLD) and (not a.names or any(w in x[0] for w in a.names))
    ][i - 1 :: n]
    slots = queue.Queue()
    [slots.put(i) for i in range(a.j)]
    t0 = time.time()

    def run(part):
        n, cmd = part
        s = slots.get()
        t = time.time()
        try:
            try:
                r = subprocess.run(
                    [sys.executable, "-B", *cmd.split()],
                    cwd=HERE,
                    capture_output=True,
                    text=True,
                    timeout=900,
                    env=dict(os.environ, REAPERTINO_TEST_DISPLAY=str(a.display + 10 * s)),
                )
                ok, out = r.returncode == 0, r.stdout + r.stderr
            except subprocess.TimeoutExpired as e:
                ok, out = False, "took longer than 900 s\n" + (e.stdout or b"").decode()
        finally:
            slots.put(s)
        last = [l for l in out.strip().split("\n") if " ok, " in l][-1:] or out.strip().split("\n")[
            -1:
        ]
        print(
            f"{'ok  ' if ok else 'FAIL'} {n:22} {time.time() - t:5.0f} s  {last[0] if last else ''}",
            flush=True,
        )
        for line in dict.fromkeys(l for l in out.split("\n") if l.startswith("  skipped: ")):
            print("       " + line.strip(), flush=True)
        if not ok:
            print("\n".join("       " + l for l in out.strip().split("\n")[-15:]), flush=True)
        return ok

    with F.ThreadPoolExecutor(a.j) as ex:
        res = list(ex.map(run, parts))
    bad = [x for x, ok in zip(parts, res) if not ok]
    if bad:
        print("Once more, one at a time:")
        bad = [x for x in bad if not run(x)]
    print(
        f"{len(parts) - len(bad)} of {len(parts)} parts passed in {time.time() - t0:.0f} s"
        + (": failed: " + ", ".join(x[0] for x in bad) if bad else "")
    )
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
