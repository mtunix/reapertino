#!/usr/bin/env python3
"""The setup window and the way through ReaPack:  test_window.py pages | screens | index | reaper | look dark13 | look classic
look: the package with the look alone, in a REAPER without our scripts and settings.
reaper: a real ReaPack (from ~/.config/REAPER/UserPlugins) fetches the packages from a small server here, then the script closes REAPER, the window installs and starts REAPER again.
With REAPERTINO_SETUP=FILE the packed program (ci/setup_app.py) is used there, otherwise setup/window.py."""

from common import *
import functools, glob, http.server, re, subprocess, tempfile, threading
import xml.etree.ElementTree as E

sys.path[:0] = [ROOT + "/setup", ROOT + "/ci", ROOT]
import reapack as R

SHOTS = os.environ.get("REAPERTINO_TEST_SHOTS")


def picture(display, name):
    if SHOTS:
        subprocess.run(
            ["import", "-window", "root", f"{SHOTS}/{name}.png"],
            env=dict(os.environ, DISPLAY=display),
        )


def test_pages():
    import window as W

    T = Report("setup window pages")
    C = T.check
    d = f":{DISPLAY}"
    x = subprocess.Popen(
        ["Xvfb", d, "-screen", "0", "1160x768x24", "-nolisten", "tcp"], stderr=subprocess.DEVNULL
    )
    os.environ["DISPLAY"] = d
    wait(lambda: os.path.exists(f"/tmp/.X11-unix/X{DISPLAY}"))
    calls = []
    real = W.webbrowser.open, W.I.users, W.call
    W.webbrowser.open = calls.append
    W.I.os.fsync = lambda f: None
    from tkinter import messagebox

    messagebox.askokcancel = lambda *a, **k: (calls.append(a), True)[1]
    with tempfile.TemporaryDirectory(prefix="reapertinowindow-") as t:
        res = t + "/REAPER ü"
        os.mkdir(res)
        ini = b"[REAPER]\nundomaxmem=0\nvumaxvol=6\n[.swell]\na=1\n"
        w = W.Window(res + "/nothing", ready=t + "/ready")

        def pump(until=lambda: False, s=30):
            end = time.time() + s
            while not until() and time.time() < end:
                w.w.update()
                time.sleep(0.01)
            return until()

        def all_(p=None):
            for q in (p or w.page).winfo_children():
                yield q
                yield from all_(q)

        said = lambda: " | ".join(str(q.cget("text")) for q in all_() if "text" in q.keys())

        def press(name):
            b = [q for q in all_() if q.winfo_class() == "TButton" and q.cget("text") == name]
            C("there is a button " + name, len(b) == 1, said())
            b[0].invoke()

        def press_through(name):
            """a button of the first page that installs, and with our scripts the one on the second page"""
            press(name)
            if "track headers show the level" in said():
                press("Install now")

        off = lambda name: [
            q for q in all_() if q.winfo_class() == "TButton" and q.cget("text") == name
        ][0].instate(["disabled"])
        done = lambda: pump(lambda: not w.busy)
        try:
            pump(lambda: os.path.exists(t + "/ready"), 5)
            C("it tells that it is there", os.path.exists(t + "/ready"))
            C(
                "no settings of REAPER: it says so, and Install is off",
                "Start REAPER once" in said() and off("Install"),
                said(),
            )
            open(res + "/reaper.ini", "wb").write(ini)
            w.resource = res
            w.main()
            C(
                "a folder with settings: Install is on, nothing to remove",
                not off("Install") and "Remove" not in said(),
                said(),
            )
            pump(s=0.3)
            picture(d, "pages-main")
            for v, old in (
                (b"7.42\n", True),
                (b"7.77", True),
                (b"7.78", False),
                (b"7.86", False),
                (b"?", False),
            ):
                open(res + "/reaper-install-rev.txt", "wb").write(v)
                w.main()
                C(
                    f"REAPER {v.decode().strip()}: "
                    + (
                        "one sentence recommends the update, Install stays on"
                        if old
                        else "not a word about it"
                    ),
                    ("Help > Check for new versions" in said())
                    == ("Your REAPER " + v.decode().strip() in said())
                    == old
                    and not off("Install"),
                    said(),
                )
                w.w.update()
                C(
                    "... and the window is as small as without it",
                    w.w.winfo_reqheight() <= 690 and w.w.winfo_reqwidth() <= 1160,
                    (w.w.winfo_reqwidth(), w.w.winfo_reqheight()),
                )
                if v[:4] == b"7.42":
                    pump(s=0.3)
                    picture(d, "pages-old")
            os.remove(res + "/reaper-install-rev.txt")
            w.main()
            C(
                "Dark 13 with keys and mouse is chosen",
                (w.variant.get(), w.keys.get(), w.mouse.get()) == ("dark13", True, True),
            )
            st = W.sys.modules["tkinter.ttk"].Style(w.w)
            bad = [
                (q.winfo_class(), str(q.cget("style")), x)
                for q in all_()
                if "style" in q.keys()
                for x in ("active", "disabled")
                if str(st.lookup(q.cget("style") or q.winfo_class(), "background", [x]))
                not in (W.BACKGROUND, W.CARD, "#34343a")
            ]
            C("nothing gets a light ground under the mouse", not bad, bad)
            # the parts, and what the window says about them
            on = lambda: sorted(k for k, v in w.parts.items() if v.get())
            box_ = lambda n: [
                q for q in all_() if q.winfo_class() == "TCheckbutton" and q.cget("text") == n
            ][0]
            pick = lambda n: [
                q for q in all_() if q.winfo_class() == "TRadiobutton" and q.cget("text") == n
            ][0].invoke()
            every_ = sorted(W.I.OPTIONS.keys() - {"startup", "level"})
            C(
                "everything is chosen, the preview shows it",
                on() == every_
                and w.set.get() == "all"
                and w.shown == ("dark13", "all")
                and "like Logic" in said(),
                (on(), w.shown),
            )
            pick("Only the look")
            C(
                "only the look: nothing else, and a warning why buttons go",
                on() == []
                and w.shown == ("dark13", "look")
                and "control bar disappears" in said()
                and "need scripts" in said(),
                said(),
            )
            C(
                "... what goes is framed before it goes",
                len(w.canvas.find_withtag("frame")) == len(W.CHANGES["dark13"]["panels"]),
            )
            pump(s=0.3)
            picture(d, "pages-goes")
            C(
                "... then the picture changes",
                pump(lambda: not w.canvas.find_withtag("frame"), 5)
                and any(
                    w.canvas.itemcget(i, "image")
                    in [
                        str(q) for n, q in w.images.items() if str(n).split("@")[0] == "dark13-look"
                    ]
                    for i in w.canvas.find_all()
                ),
            )
            picture(d, "pages-look")
            box_("Key commands").invoke()
            C(
                "keys need the scripts: they come along, and it says so",
                on() == ["keys", "panels"]
                and "Also switched on: Buttons and panels" in said()
                and w.set.get() == ""
                and w.shown == ("dark13", "panels"),
                (on(), said()),
            )
            pump(s=0.3)
            picture(d, "pages-comes")
            box_("Menus and toolbars").invoke()
            C("with our menus the toolbar in the preview is ours", w.shown == ("dark13", "all"))
            box_("Buttons and panels").invoke()
            C(
                "without the scripts keys and menus go, and it says so",
                on() == [] and "Also switched off: Key commands, Menus and toolbars" in said(),
                (on(), said()),
            )
            pick("Look and panels")
            C(
                "look and panels: own things stay",
                on() == ["panels"]
                and "as you know it" in said()
                and w.shown == ("dark13", "panels"),
                said(),
            )
            pump(s=1.3)
            picture(d, "pages-panels")
            pick("Classic")
            C(
                "the other look, the same parts",
                w.shown == ("classic", "panels") and on() == ["panels"],
            )
            pick("Only the look")
            pump(s=0.3)
            picture(d, "pages-classic")
            [pick(x) for x in ("Like Logic", "Look and panels", "Only the look", "Like Logic")]
            pump(s=1.4)
            C(
                "many clicks in a row: the last one counts",
                w.shown == ("classic", "all") and not w.canvas.find_withtag("frame"),
            )
            pick("Dark 13")
            tall = set()
            [
                (pick(x), w.w.update(), tall.add(w.w.winfo_reqheight()))
                for x in ("Only the look", "Look and panels", "Like Logic")
            ]
            [
                (box_(x).invoke(), w.w.update(), tall.add(w.w.winfo_reqheight()))
                for x in ("Buttons and panels", "Key commands", "Mouse actions")
            ]
            C(
                "the window does not jump, and fits on a small screen",
                len(tall) == 1 and max(tall) <= 690 and w.w.winfo_reqwidth() <= 1160,
                (tall, w.w.winfo_reqwidth()),
            )
            pick("Like Logic")
            pump(s=1.3)
            C(
                "a frame for every look and change lies inside of the picture",
                all(
                    0 <= a < b_ <= 1000 and 0 <= t_ < u <= 640
                    for l in W.CHANGES.values()
                    for g in l.values()
                    for a, t_, b_, u in g
                ),
            )
            # the keys of Classic: Logic 11.2 or 12.3
            years = lambda: [
                q
                for q in all_()
                if q.winfo_class() == "TRadiobutton" and str(q.cget("text")).startswith("Logic 1")
            ]
            seen = lambda: [q.winfo_ismapped() for q in years()]
            about = lambda: next(
                str(q.cget("text"))
                for q in all_()
                if "text" in q.keys() and str(q.cget("text")).startswith("About 365")
            )
            w.w.update()
            C(
                "Dark 13: no choice of the year, its keys are those of Logic 13",
                seen() == [0, 0] and about().endswith("Logic 13"),
                (seen(), about()),
            )
            panels = str(w.part_texts["panels"].cget("text"))
            C("... and the library is the Browser", panels.startswith("Browser,"), panels)
            size = w.w.winfo_reqwidth(), w.w.winfo_reqheight()
            pick("Classic")
            w.w.update()
            C(
                "Classic: Logic 11.2 or 12.3, the first one is chosen",
                seen() == [1, 1]
                and [q.cget("text") for q in years()] == ["Logic 11.2", "Logic 12.3"]
                and w.logic.get() == "11.2"
                and about() == "About 365 keys",
                (seen(), about()),
            )
            panels = str(w.part_texts["panels"].cget("text"))
            C("... and the library is the Library", panels.startswith("Library,"), panels)
            C(
                "... in the same window size",
                (w.w.winfo_reqwidth(), w.w.winfo_reqheight()) == size,
                (size, w.w.winfo_reqwidth(), w.w.winfo_reqheight()),
            )
            b = years()
            C(
                "... beside the words of their row, nothing is cut off",
                all(
                    q.winfo_width() >= q.winfo_reqwidth()
                    and q.winfo_rootx() + q.winfo_width() <= w.canvas.winfo_rootx()
                    for q in b
                )
                and w.part_texts["keys"].winfo_rootx() + w.part_texts["keys"].winfo_reqwidth() + 40
                <= b[0].winfo_rootx(),
                b[0].winfo_rootx()
                - w.part_texts["keys"].winfo_rootx()
                - w.part_texts["keys"].winfo_reqwidth(),
            )
            pick("Logic 12.3")
            w.w.update()
            C(
                "12.3: it says what differs, that is no warning",
                "Keys as in Logic 12.3" in said()
                and "Only six differ from Logic 11.2" in said()
                and str(w.meaning_title.cget("foreground")) == W.TEXT
                and (w.w.winfo_reqwidth(), w.w.winfo_reqheight()) == size,
                said(),
            )
            pump(s=0.3)
            picture(d, "pages-years")
            box_("Key commands").invoke()
            C(
                "without the keys there is nothing to choose",
                all(q.instate(["disabled"]) for q in years()),
            )
            box_("Key commands").invoke()
            C(
                "... and with them again",
                not any(q.instate(["disabled"]) for q in years()) and w.logic.get() == "12.3",
            )
            pick("Dark 13")
            w.w.update()
            C(
                "back to Dark 13: the choice is gone",
                seen() == [0, 0] and about().endswith("Logic 13"),
            )
            w.logic.set("11.2")
            pump(s=0.2)
            # REAPER is open: it waits, Cancel goes back, closing REAPER goes on
            W.I.users = lambda *a: [7]
            b = [q for q in all_() if "text" in q.keys() and q.cget("text") == "Install"][0]
            b.focus_force()
            w.w.update()
            b.event_generate("<Return>")
            C("Return goes on to the level", "track headers show the level" in said(), said())
            w.w.update()
            w.w.focus_get().event_generate("<Return>")
            C("it asks to close REAPER", pump(lambda: "Please close REAPER" in said(), 5), said())
            picture(d, "pages-wait")
            press("Cancel")
            C("Cancel goes back", done() and not w.found and "Install" in said(), said())
            C("nothing was touched", os.listdir(res) == ["reaper.ini"])
            press_through("Install")
            pump(lambda: "Please close REAPER" in said(), 5)
            W.I.users = lambda *a: []
            C("it goes on by itself", done() and "ReaPertino is ready" in said(), said())
            picture(d, "pages-ready")
            C(
                "the theme is there",
                os.path.exists(res + "/ColorThemes/ReaPertinoDark13.ReaperThemeZip")
                and os.path.exists(res + "/reaper-kb.ini"),
            )
            C("it speaks of SWS", "SWS" in said())
            press("Get SWS")
            C("... and opens its page", calls.pop() == "https://www.sws-extension.org")
            box = [q for q in all_() if q.winfo_class() == "Text"]
            C(
                "it names the replaced settings",
                len(box) == 1 and "vumaxvol" in box[0].get("1.0", "end"),
            )
            w.main()
            C(
                "it knows what is installed",
                "Dark 13 is installed" in said() and w.found["variant"] == "dark13",
                said(),
            )
            w.variant.set("classic")
            w.keys.set(False)
            w.mouse.set(False)
            press_through("Install again or change")
            C("the other look, without keys and mouse", done() and "ready" in said(), said())
            o = W.I.options(W.I.active(res))
            C(
                "... is what install.py wrote down",
                o
                == {
                    "variant": "classic",
                    "logic": "11.2",
                    "panels": True,
                    "keys": False,
                    "mouse": False,
                    "menus": True,
                    "prefs": True,
                    "level": True,
                    "startup": True,
                },
                o,
            )
            C("without the keys it does not promise their list", "Shift+/" not in said(), said())
            w.main()
            C(
                "the choice is shown again",
                (w.variant.get(), w.keys.get(), w.mouse.get()) == ("classic", False, False),
            )
            # the page about the level
            w.parts["mouse"].set(True)
            press("Install again or change")
            C(
                "then it asks how to show the level",
                "track headers show the level" in said(),
                said(),
            )
            C("... as it is installed", w.level.get() == "behind", w.level.get())
            pump(s=0.3)
            picture(d, "pages-level")
            w.w.update()
            size = (w.w.winfo_reqwidth(), w.w.winfo_reqheight())
            C("... on a page that is not larger", size[0] <= 1160 and size[1] <= 690, size)
            pick("Across the round thumb")
            marked = [v for v, card in w.level_cards.items() if card.instate(["selected"])]
            C("... the chosen card is marked", marked == ["across"], marked)
            press("Back")
            C(
                "Back keeps what was chosen",
                (w.variant.get(), w.mouse.get(), w.level.get()) == ("classic", True, "across")
                and "What comes along" in said(),
                said(),
            )
            w.parts["mouse"].set(False)
            press("Install again or change")
            press("Install now")
            C("with REAPER's meters", done() and "ready" in said(), said())
            C("... that is what gets installed", not W.I.options(W.I.active(res))["level"])
            w.main()
            C("... and it is preselected the next time", w.level.get() == "across", w.level.get())
            w.level.set("behind")
            w.keys.set(True)
            w.logic.set("12.3")
            press_through("Install again or change")
            C(
                "the keys of Logic 12.3",
                done()
                and "ready" in said()
                and W.I.options(W.I.active(res))["logic"] == "12.3"
                and b"KEY 57 90 40072 0" in open(res + "/reaper-kb.ini", "rb").read(),
                said(),
            )
            w.main()
            w.w.update()
            C(
                "it names them, and the choice is shown again",
                "Classic with the keys of Logic 12.3 is installed" in said()
                and w.logic.get() == "12.3"
                and seen() == [1, 1],
                said(),
            )
            pump(s=0.3)
            picture(d, "pages-years-installed")
            w.variant.set("dark13")
            press_through("Install again or change")
            C(
                "Dark 13 after that: no word about them",
                done()
                and "ready" in said()
                and W.I.options(W.I.active(res))["variant"] == "dark13",
                said(),
            )
            w.main()
            press("Remove ReaPertino")
            C("removed", done() and "removed" in said(), said())
            C("it asked first", calls and "old REAPER back" in calls.pop()[1])
            C(
                "all is as before",
                open(res + "/reaper.ini", "rb").read() == ini
                and sorted(os.listdir(res)) == ["ReaPertino-Backups", "reaper.ini"],
                os.listdir(res),
            )
            # a lost backup
            w.main()
            press_through("Install")
            done()
            shutil.rmtree(res + "/ReaPertino-Backups")
            w.main()
            C(
                "a lost backup: it says what can be done, without words for the terminal",
                "Remove without the backup" in said()
                and "| Install |" not in f"{said()} |"
                and "install.py" not in said()
                and "--" not in said(),
                said(),
            )
            C("... and in few words", len(said()) < 520 and "reaper-kb" not in said(), len(said()))
            pump(s=0.3)
            picture(d, "pages-lost")
            press("Details")
            C(
                "the exact words come on request",
                "Found:" in said() and "install.py" not in said(),
                said(),
            )
            press("Remove without the backup")
            C("it warns", done() and "can NOT come back" in calls.pop()[1])
            C(
                "that works too",
                "removed" in said() and not glob.glob(res + "/ColorThemes/*"),
                said(),
            )
            # a full disk, or any other trouble
            W.call = lambda *a: (
                2,
                '/x/reaper.ini: No space left on device. Free some space first.\nThe install stopped in the middle. Nothing is lost: when the problem is solved, run the same command again, or "install.py uninstall" to go back.',
            )
            w.main()
            press_through("Install")
            done()
            C(
                "trouble is shown in plain words",
                "did not work" in said()
                and "No space left" in said()
                and "install.py" not in said()
                and "command" not in said(),
                said(),
            )
            press("Report a problem")
            C("... with a way to report it", calls.pop().endswith("/issues"))
            press("Back")

            def broken(*a):
                raise ZeroDivisionError

            W.call = broken
            press_through("Install")
            C(
                "a mistake in the window itself does not hang it",
                done() and "ZeroDivisionError" in said(),
                said(),
            )
            # which REAPER is started
            os.makedirs(t + "/p/REAPER.app/Contents/MacOS")
            open(t + "/p/reaper", "w").close()
            was = sys.platform
            C(
                "REAPER is found by its folder, and by its name",
                W.find_reaper(t + "/p") == W.find_reaper(t + "/p/reaper") == t + "/p/reaper",
            )
            try:
                sys.platform = "darwin"
                C(
                    "on a Mac the app counts, also from inside of it",
                    W.find_reaper(t + "/p")
                    == W.find_reaper(t + "/p/REAPER.app/Contents/MacOS")
                    == t + "/p/REAPER.app",
                    W.find_reaper(t + "/p"),
                )
            finally:
                sys.platform = was
            started = []
            popen = subprocess.Popen
            W.subprocess.Popen = lambda c, **k: started.append(c)
            try:
                W.start_reaper(t + "/p/reaper", os.path.expanduser(W.I.usual()))
                W.start_reaper(t + "/p/reaper", t + "/p")
                W.start_reaper(t + "/p/reaper", res)
            finally:
                W.subprocess.Popen = popen
            C(
                "another folder of settings is named, the usual one and a portable one are not",
                started
                == [[t + "/p/reaper"]] * 2 + [[t + "/p/reaper", "-cfgfile", res + "/reaper.ini"]],
                started,
            )
            C(
                "every sentence of install.py for the terminal is translated",
                not [
                    x
                    for x in (
                        W.plain(m)
                        for m in (
                            "run the same command again.",
                            "Start REAPER once, or name the folder with --resource.",
                            'Otherwise "install.py uninstall --without-backup" takes out',
                        )
                    )
                    if "--" in x or "command" in x
                ],
            )
        finally:
            w.w.destroy()
            W.webbrowser.open, W.I.users, W.call = real
            x.terminate()
            x.wait()
    return T.end()


def releases(files, **k):
    """what GitHub says about a release with these files {name: bytes}"""
    return [
        {
            "tag_name": "v9.8",
            "draft": False,
            "published_at": "2026-12-27T10:00:00Z",
            "body": "## New\n\n**Bold** and [a link](https://x.y) & <more>\n",
            "assets": [
                {
                    "name": n,
                    "digest": "sha256:0",
                    "browser_download_url": f"https://github.com/mtunix/reapertino/releases/download/v9.8/{n}",
                }
                for n, b in files.items()
            ],
            **k,
        }
    ]


def every(b=b"x"):
    return {
        n: b + n.encode()
        for n in [f for _, f, _ in R.SETUP] + [R.theme(k, s) for s in R.SYSTEMS for k in R.LOOKS]
    }


def test_index():
    T = Report("setup window index")
    C = T.check
    f = every()
    one = releases(f)
    root, n = R.index(one)
    C(
        "both packages, one version",
        n == 1
        and [p.get("name") for p in root.iter("reapack")]
        == ["ReaPertino Setup.lua", "ReaPertino Look"]
        and [v.get("name") for v in root.iter("version")] == ["9.8"] * 2,
    )
    s = [x for x in root.iter("source")]
    C(
        "a script and four programs, six themes",
        len(s) == 11 and [x.get("main") for x in s] == ["main"] + [None] * 10,
        len(s),
    )
    C(
        "no checksums, ReaPack on Linux would refuse every file",
        not any("hash" in x.keys() for x in s),
    )
    C(
        "the script comes from the same version",
        "/v9.8/setup/reapertino_setup.lua" in s[0].text
        and os.path.exists(ROOT + "/setup/reapertino_setup.lua"),
    )
    plats = {
        "windows": ("windows",),
        "darwin-arm64": ("darwin",),
        "darwin64": ("darwin",),
        "linux64": ("linux",),
    }
    for p, more in plats.items():
        l = [x.get("file") for x in s[1:] if x.get("platform") in (p, *more)]
        C(f"{p}: one program and two themes, no name twice", len(l) == len(set(l)) == 3, l)
    lua = open(ROOT + "/setup/reapertino_setup.lua").read()
    C(
        "the script looks for the files under these names",
        all(x in lua for x in {x for *_, x in R.SETUP}),
    )
    log = root.find(".//changelog").text
    C("the text of the release is plain", log == "New\n\nBold and a link & <more>", repr(log))
    C("it can be read back", len(list(E.fromstring(E.tostring(root)).iter("source"))) == 11)
    old = releases({"reapertino-v1.0.zip": b""}, tag_name="v1.0")
    C(
        "releases without the programs, drafts and other tags are left out",
        R.index(
            old + one + releases(f, draft=True, tag_name="v9.9") + releases(f, tag_name="test")
        )[1]
        == 1,
    )
    C("nothing to offer yet: an empty list", not list(R.index(old)[0].iter("reapack")))
    C(
        "versions stand in their order",
        [
            v.get("name")
            for v in R.index(releases(f, tag_name="v1.10") + releases(f, tag_name="v1.9"))[0].iter(
                "version"
            )
        ]
        == ["1.9", "1.10"] * 2,
    )
    return T.end()


def click_main(r):
    """the blue button, at the bottom right"""
    o = subprocess.run(
        ["xwininfo", "-name", "ReaPertino Setup"], env=r.env, capture_output=True, text=True
    ).stdout
    x, y, w, h = (
        int(re.search(k + r":\s+(-?\d+)", o)[1])
        for k in ("Absolute upper-left X", "Absolute upper-left Y", "Width", "Height")
    )
    r.xkey("focus:ReaPertino Setup", f"click:{x + w - 75},{y + h - 43}")


def test_reaper():
    import install as I

    T = Report("setup window reaper")
    C = T.check
    so = os.path.expanduser("~/.config/REAPER/UserPlugins/reaper_reapack-x86_64.so")
    if not os.path.exists(so):
        C("ReaPack is there", False, so)
        return T.end()
    program = os.environ.get("REAPERTINO_SETUP")
    with tempfile.TemporaryDirectory(prefix="reapertinoserver-") as web:
        f = every()
        f["ReaPertino-Setup-Linux-x86_64"] = (
            open(program, "rb").read()
            if program
            else f'#!/bin/sh\nexec {sys.executable} -B "{ROOT}/setup/window.py" "$@"\n'.encode()
        )
        for k in R.LOOKS:
            f[R.theme(k, "linux")] = I.source(f"dist/ColorThemes/ReaPertino{k}.ReaperThemeZip")
        for n, b in f.items():
            open(f"{web}/{n}", "wb").write(b)
        shutil.copy(ROOT + "/setup/reapertino_setup.lua", web)

        class Quiet(http.server.SimpleHTTPRequestHandler):
            def log_message(s, *a):
                pass

        srv = http.server.ThreadingHTTPServer(
            ("127.0.0.1", 0), functools.partial(Quiet, directory=web)
        )
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        here = f"http://127.0.0.1:{srv.server_port}/"
        root, _ = R.index(releases(f))
        for x in root.iter("source"):
            x.text = here + x.text.rsplit("/", 1)[1]
        E.ElementTree(root).write(web + "/index.xml", encoding="utf-8", xml_declaration=True)
        ini = f"[general]\nversion=4\n[install]\nautoinstall=0\nprereleases=0\npromptobsolete=0\n[network]\nproxy=\nstalethreshold=0\nverifypeer=1\n[remotes]\nsize=1\nremote0=mtunix|{here}index.xml|1|1\n"
        r = lab(sws=True, ini={"mixwnd_vis": 1, "dockheight": 285})
        r.put("UserPlugins/reaper_reapack-x86_64.so", so)
        r.put("reapack.ini", ini.encode())
        again = []
        try:
            with r:
                r.close_about()
                at = lambda p: os.path.join(r.dir, p)
                S = "Scripts/mtunix/ReaPertino/"
                r.lua(
                    'reaper.Main_OnCommand(reaper.NamedCommandLookup("_REAPACK_SYNC"),0) return 1'
                )
                C(
                    "ReaPack fetches the script and the program",
                    wait(
                        lambda: (
                            os.path.exists(at(S + "ReaPertino Setup.lua"))
                            and os.path.exists(at(S + "ReaPertino Setup"))
                        ),
                        40,
                    ),
                    [r.windows(), glob.glob(r.dir + "/Scripts/**", recursive=True)],
                )
                wait(lambda: len(glob.glob(r.dir + "/ColorThemes/ReaPertino Look*")) == 2, 10)
                time.sleep(1)
                picture(r.d, "reaper-reapack")
                C(
                    "... and the two themes, unchanged",
                    all(
                        os.path.exists(at("ColorThemes/" + n))
                        and open(at("ColorThemes/" + n), "rb").read() == f[R.theme(k, "linux")]
                        for k, n in R.LOOKS.items()
                    ),
                )
                # as long as its report is open, REAPER does not close
                for _ in range(8):
                    if "Transaction report" not in r.windows():
                        break
                    r.xkey("focus:Transaction report", "Escape")
                    time.sleep(0.4)
                C(
                    "the report of ReaPack is closed",
                    "Transaction report" not in r.windows(),
                    r.windows(),
                )
                # the look alone
                p = at("ColorThemes/" + R.LOOKS["Dark13"])
                r.lua(f"reaper.OpenColorThemeFile([[{p}]]) return 1")
                time.sleep(1.5)
                C(
                    "the look alone can be loaded",
                    r.lua("return reaper.GetLastColorThemeFile()") == p,
                    r.lua("return reaper.GetLastColorThemeFile()"),
                )
                r.scene()
                picture(r.d, "reaper-look")
                r.lua(
                    'reaper.Main_SaveProjectEx(0,os.getenv("RP_OUT").."/song.rpp",0) reaper.Main_openProject("noprompt:"..os.getenv("RP_OUT").."/song.rpp") return 1'
                )
                # the action
                n = r.lua(
                    'for i=0,99999 do local c,t=reaper.kbd_enumerateActions(0,i) if c==0 then return "" end if t:find("ReaPertino Setup",1,true) then return c.."|"..t end end'
                )
                C("the action is in the list", n, n)
                act = n.split("|")[0]
                r.lua(f"reaper.defer(function() reaper.Main_OnCommand({act},0) end) return 1")
                C(
                    "it asks first",
                    wait(lambda: "'ReaPertino Setup'" in r.windows(), 5),
                    r.windows(),
                )
                picture(r.d, "reaper-asks")
                r.xkey("focus:ReaPertino Setup", "Escape")
                time.sleep(1)
                C(
                    "Cancel: REAPER stays",
                    r.lua("return 1") == "1"
                    and not os.path.exists(at("reapertino-setup-ready.txt")),
                )
                r.lua(f"reaper.defer(function() reaper.Main_OnCommand({act},0) end) return 1")
                wait(lambda: "'ReaPertino Setup'" in r.windows(), 5)
                r.xkey("focus:ReaPertino Setup", "Return")
                try:
                    r.p.wait(25)
                    ok = True
                except subprocess.TimeoutExpired:
                    ok = False
                C("REAPER closes when the window is there", ok, r.windows())
                wait(lambda: "'ReaPertino Setup'" in r.windows(), 10)
                time.sleep(1)
                C("the window stays", "'ReaPertino Setup'" in r.windows(), r.windows())
                picture(r.d, "reaper-window")
                C(
                    "the sign between the two is gone",
                    not os.path.exists(at("reapertino-setup-ready.txt")),
                )
                click_main(r)
                time.sleep(1)
                picture(r.d, "reaper-level")
                click_main(r)  # the page about the level
                C(
                    "Install installs",
                    wait(lambda: (I.active(r.dir) or {}).get("state") == "installed", 20),
                )
                time.sleep(1.5)
                picture(r.d, "reaper-done")
                click_main(r)
                again = wait(lambda: I.users(r.dir), 15)
                C("Start REAPER starts it again with the same settings", again)

                def ask(code):
                    p = r.dir + "/res.txt"
                    if os.path.exists(p):
                        os.remove(p)
                    open(r.dir + "/cmd.tmp", "w").write(code)
                    os.rename(r.dir + "/cmd.tmp", r.dir + "/cmd.lua")
                    return wait(lambda: os.path.exists(p) and open(p).read(), 30)

                v = (
                    ask(
                        'return reaper.GetLastColorThemeFile().." "..reaper.NamedCommandLookup("_RSREAPERTINO_STOP")'
                    )
                    or ""
                )
                C(
                    "ReaPertino is loaded, its commands are known",
                    v.startswith("OK")
                    and "ReaPertinoDark13.ReaperThemeZip" in v
                    and not v.endswith(" 0"),
                    v,
                )
                time.sleep(2)
                r.close_about()
                time.sleep(1)
                picture(r.d, "reaper-again")
                n = (
                    ask(
                        'for i=0,99999 do local c,t=reaper.kbd_enumerateActions(0,i) if c==0 then return "" end if t:find("ReaPertino Setup",1,true) then return t end end'
                    )
                    or ""
                )
                C(
                    "the setup is still in the list, to change or remove it",
                    "ReaPertino Setup" in n,
                    n,
                )
        finally:
            for p in I.users(r.dir) or []:
                os.kill(p, signal.SIGTERM)
            for p in glob.glob("/proc/[0-9]*/cmdline"):  # a window that is still open
                try:
                    if r.dir.encode() in open(p, "rb").read():
                        os.kill(int(p.split("/")[2]), signal.SIGTERM)
                except OSError:
                    pass
            srv.shutdown()
            r.stop()
    return T.end()


def test_look(variant):
    """what somebody has who installs the theme from ReaPack (issue 2): the transport buttons work, regions have the colour of their track, notes do not stick out at the left"""
    import install as I
    from PIL import Image

    T = Report("look alone " + variant)
    C = T.check
    name = "ReaPertino" + {"dark13": "Dark13", "classic": "Classic"}[variant]
    full = I.source(f"dist/ColorThemes/{name}.ReaperThemeZip")
    with tempfile.TemporaryDirectory(prefix="reapertinolook-") as t:
        path = f"{t}/{name}.ReaperThemeZip"
        open(path, "wb").write(I.source(f"dist/ColorThemes/{name}.ReaperThemeZip", alone=True))
        for scale in (1, 1.5, 2):
            with lab(
                size=(1920, 1080) if scale == 1 else (3200, 1800),
                scale=scale if scale > 1 else None,
            ) as r:
                r.install_theme(path)
                r.scene()
                # ---- the buttons
                at = dict(
                    x.split("=")
                    for x in r.lua(
                        """local o,seen={},{}
                    for y=100,%d,5 do for x=0,%d,5 do local _,i=reaper.GetThingFromPoint(x,y) if i:find("^trans%%.") then local q=seen[i] or {x,y,x,y} seen[i]={math.min(q[1],x),math.min(q[2],y),math.max(q[3],x),math.max(q[4],y)} end end end
                    for i,q in pairs(seen) do o[#o+1]=i.."="..(q[1]+q[3])//2 ..","..(q[2]+q[4])//2 end return table.concat(o," ")"""
                        % (r.size[1] - 5, r.size[0] - 5)
                    ).split()
                )
                C(
                    f"{scale}: REAPER finds its own buttons",
                    all(
                        "trans." + n in at
                        for n in ("rew", "fwd", "stop", "play", "pause", "rec", "repeat")
                    ),
                    at,
                )
                state = lambda: r.lua(
                    'return reaper.GetPlayState().." "..reaper.GetSetRepeat(-1).." "..string.format("%.2f",reaper.GetCursorPosition())'
                ).split()

                def press(n, before=""):
                    r.lua(
                        "reaper.OnStopButton() reaper.SetEditCurPos(4,false,false) "
                        + before
                        + " return 1"
                    )
                    time.sleep(0.2)
                    a = state()
                    r.xkey("click:" + at.get("trans." + n, "1,1"))
                    wait(lambda: state() != a, 3)
                    return a, state()

                run = "reaper.OnPlayButton()"
                for n, before, good in (
                    ("play", "", lambda a, b: b[0] == "1"),
                    ("stop", run, lambda a, b: b[0] == "0"),
                    ("pause", run, lambda a, b: b[0] == "2"),
                    ("rew", "", lambda a, b: float(b[2]) < 4),
                    ("fwd", "", lambda a, b: float(b[2]) > 4),
                    ("repeat", "", lambda a, b: a[1] != b[1]),
                    ("rec", "", lambda a, b: int(b[0]) & 4),
                ):
                    a, b = press(n, before)
                    C(f"{scale}: a click on {n} works", good(a, b), (a, b))
                r.lua("reaper.OnStopButton() return 1")
                r.keys("escape")
                # ---- the regions
                x0, y0, x1, y1 = (
                    int(v)
                    for v in r.lua(
                        """local it=reaper.GetTrackMediaItem(reaper.GetTrack(0,0),0) local a,b,c,d for y=100,%d,2 do for x=0,%d,2 do if reaper.GetItemFromPoint(x,y,true)==it then a=math.min(a or x,x) b=math.min(b or y,y) c=math.max(c or x,x) d=math.max(d or y,y) end end end return a.." "..b.." "..c.." "..d"""
                        % (r.size[1] // 3, r.size[0] - 5)
                    ).split()
                )
                f = r.dir + "/look.png"
                r.shot(f)
                px = Image.open(f).convert("RGB")
                far = lambda a, b: max(abs(i - j) for i, j in zip(a, b))
                mid = px.getpixel(((x0 + x1) // 2, y1 - round(8 * scale)))
                C(
                    f"{scale}: a region has the colour of its track",
                    far(mid, (204, 167, 25)) < 30,
                    mid,
                )
                lane = px.getpixel((x0 - round(12 * scale), (y0 + y1) // 2))
                rows = range(y0 + round(26 * scale), y1 - round(6 * scale))
                first = [
                    next(
                        x
                        for x in range(x0 - round(8 * scale), x1)
                        if far(px.getpixel((x, y)), lane) > 45
                    )
                    for y in rows
                ]
                C(
                    f"{scale}: notes begin where the region begins",
                    len(set(first)) == 1,
                    sorted(set(first)),
                )
                if SHOTS:
                    shutil.copy(f, f"{SHOTS}/look-{variant}-{scale}.png")
    return T.end()


SCREENS = (
    (1024, 768, 96),
    (1366, 768, 96),
    (1366, 768, 120),
    (1280, 720, 120),
    (1920, 1080, 96),
    (1920, 1080, 144),
    (1920, 1080, 168),
    (1920, 1080, 192),
    (2880, 1800, 192),
    (3840, 2160, 240),
)


def test_screens():
    """all of the window is on the screen and above a taskbar, also on a small one or with everything enlarged, with and without the hint to update an older REAPER"""
    T = Report("setup window screens")
    code = """import sys,os;sys.path[:0]=[sys.argv[1]+'/setup',sys.argv[1]];import window as W
os.mkdir(sys.argv[2]+'/R');open(sys.argv[2]+'/R/reaper.ini','w').write('[REAPER]\\n');w=W.Window(sys.argv[2]+'/R');q=w.w;b=[]
def all_(p):
    for c in p.winfo_children(): yield c;yield from all_(c)
for old,look,x in((o,l,x) for o in('','7.18','7.42') for l in W.LOOKS for x in W.SETS):          # an older REAPER: with the hint to update
        if old and not os.path.exists(sys.argv[2]+'/R/'+old): [open(sys.argv[2]+'/R/'+f,'w').write(old) for f in('reaper-install-rev.txt',old)];w.main();assert 'Your REAPER '+old in str([c.cget('text') for c in all_(w.page) if 'text' in c.keys()])
        w.variant.set(look);w.set.set(x[0]);w.set_clicked();q.update();l=list(all_(w.page));b.append((q.winfo_rootx(),q.winfo_rooty(),max(c.winfo_rootx()+c.winfo_width() for c in l),max(c.winfo_rooty()+c.winfo_height() for c in l),q.winfo_reqwidth(),q.winfo_reqheight(),w.canvas.winfo_width(),w.canvas.winfo_reqwidth()))
print(b)"""

    def one(n):
        W_, H, dpi = SCREENS[n]
        d = DISPLAY + n
        x = subprocess.Popen(
            ["Xvfb", f":{d}", "-screen", "0", f"{W_}x{H}x24", "-dpi", str(dpi), "-nolisten", "tcp"],
            stderr=subprocess.DEVNULL,
        )
        try:
            wait(lambda: os.path.exists(f"/tmp/.X11-unix/X{d}"))
            with tempfile.TemporaryDirectory(prefix="reapertinowindow-") as t:
                r = subprocess.run(
                    [sys.executable, "-B", "-c", code, ROOT, t],
                    env=dict(os.environ, DISPLAY=f":{d}"),
                    capture_output=True,
                    text=True,
                    timeout=60,
                )
            return eval(r.stdout) if not r.returncode else r.stderr[-600:]
        finally:
            x.terminate()
            x.wait()

    from concurrent.futures import ThreadPoolExecutor

    with ThreadPoolExecutor(3) as e:
        got = list(e.map(one, range(len(SCREENS))))
    for (w, h, dpi), l in zip(SCREENS, got):
        n = f"{w}x{h} at {round(dpi / 0.96)}%"
        bar = round(80 * dpi / 96)
        if not T.check(n + ": the window opens", isinstance(l, list) and len(l) == 18, l):
            continue
        T.check(
            n + ": nothing is outside of the screen",
            all(x >= 0 and y >= 0 and r <= w and b <= h for x, y, r, b, *_ in l),
            l,
        )
        T.check(
            n + ": room for the title bar and the taskbar",
            all(q[4] <= w and q[5] <= h - bar for q in l),
            l,
        )
        T.check(n + ": the preview is not cut off", all(q[6] == q[7] for q in l), l)
    return T.end()


if __name__ == "__main__":
    sys.exit(
        test_look(sys.argv[2])
        if sys.argv[1] == "look"
        else {
            "pages": test_pages,
            "screens": test_screens,
            "index": test_index,
            "reaper": test_reaper,
        }[sys.argv[1]]()
    )
