#!/usr/bin/env python3
"""The setup window and the way through ReaPack:  test_window.py pages | index | reaper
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
        ["Xvfb", d, "-screen", "0", "1000x800x24", "-nolisten", "tcp"], stderr=subprocess.DEVNULL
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
                if v[:4] == b"7.42":
                    pump(s=0.3)
                    picture(d, "pages-old")
            os.remove(res + "/reaper-install-rev.txt")
            w.main()
            C(
                "Dark 13 with keys and mouse is chosen",
                (w.variant.get(), w.keys.get(), w.mouse.get()) == ("dark13", True, True),
            )
            # REAPER is open: it waits, Cancel goes back, closing REAPER goes on
            W.I.users = lambda *a: [7]
            b = [q for q in all_() if "text" in q.keys() and q.cget("text") == "Install"][0]
            b.focus_force()
            w.w.update()
            b.event_generate("<Return>")
            C("it asks to close REAPER", pump(lambda: "Please close REAPER" in said(), 5), said())
            picture(d, "pages-wait")
            press("Cancel")
            C("Cancel goes back", done() and not w.found and "Install" in said(), said())
            C("nothing was touched", os.listdir(res) == ["reaper.ini"])
            press("Install")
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
            press("Install again or change")
            C("the other look, without keys and mouse", done() and "ready" in said(), said())
            o = W.I.options(W.I.active(res))
            C(
                "... is what install.py wrote down",
                o == {"variant": "classic", "keys": False, "mouse": False, "startup": True},
                o,
            )
            C("without the keys it does not promise their list", "Shift+/" not in said(), said())
            w.main()
            C(
                "the choice is shown again",
                (w.variant.get(), w.keys.get(), w.mouse.get()) == ("classic", False, False),
            )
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
            press("Install")
            done()
            shutil.rmtree(res + "/ReaPertino-Backups")
            w.main()
            C(
                "a lost backup: it says what can be done, without words for the terminal",
                "Remove without the backup" in said()
                and off("Install")
                and "install.py" not in said()
                and "--" not in said(),
                said(),
            )
            pump(s=0.3)
            picture(d, "pages-lost")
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
            press("Install")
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
            press("Install")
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


if __name__ == "__main__":
    sys.exit({"pages": test_pages, "index": test_index, "reaper": test_reaper}[sys.argv[1]]())
