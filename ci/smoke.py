#!/usr/bin/env python3
"""Smoke test for any system:  python3 ci/smoke.py FOLDER [variant]      FOLDER comes from ci/get_reaper.py
Installs the theme into a fresh resource folder, starts the real REAPER with it, opens every panel, looks for errors of the scripts, takes pictures (FOLDER/shots), and uninstalls again.
The tests in tests/ go much further, but they need Linux."""

import glob, os, re, shutil, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.abspath(sys.argv[1])
VARIANT = (sys.argv[2:] or ["dark13"])[0]
NAME = {"classic": "ReaPertinoClassic", "dark13": "ReaPertinoDark13"}[VARIANT]
EXE = (
    OUT
    + {
        "linux": "/reaper/reaper",
        "darwin": "/reaper/REAPER.app/Contents/MacOS/REAPER",
        "win32": "/reaper/reaper.exe",
    }[sys.platform]
)
# a space in the name, as in "Application Support"
RES = f"{OUT}/resource {VARIANT}"
SHOTS = OUT + "/shots"
BAD = []
OK = 0
BRIDGE = re.search(
    r'BRIDGE = r"""(.*?)"""', open(ROOT + "/lab/lab.py", encoding="utf-8").read(), re.S
)[1].replace("os.rename(", 'os.remove(out.."/res.txt") os.rename(')
PANELS = dict(
    library="_RSREAPERTINO_LIBRARY",
    loops="_RSREAPERTINO_LOOPS",
    smart="_RSREAPERTINO_SMART",
    steps="_RSREAPERTINO_STEPS",
    flex="_RSREAPERTINO_FLEX",
    lists="_RSREAPERTINO_LISTS",
    newtracks="_RSREAPERTINO_NEW_TRACKS",
)


def check(what, good, info=""):
    global OK
    if good:
        OK += 1
        print("  ok  ", what, flush=True)
    else:
        BAD.append(what)
        print("  FAIL", what, str(info)[:1500], flush=True)
    return good


def write(p, b):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "wb").write(b)


def read(p):
    try:
        return open(p, "rb").read()
    except OSError:
        return b""


class Reaper:
    def start(s):
        env = dict(os.environ, RP_OUT=RES, REAPERTINO_FAULTS=RES + "/faults.txt")
        s.p = subprocess.Popen(
            [EXE, "-newinst", "-cfgfile", os.path.join(RES, "reaper.ini"), "-nosplash"],
            cwd=RES,
            env=env,
            stdout=open(OUT + "/log.txt", "ab"),
            stderr=subprocess.STDOUT,
        )

    def lua(s, code, timeout=40, first=False):
        ask = time.time() + 5
        r = RES + "/res.txt"
        if os.path.exists(r):
            os.remove(r)
        write(RES + "/cmd.tmp", code.encode())
        os.replace(RES + "/cmd.tmp", RES + "/cmd.lua")
        end = time.time() + timeout
        while time.time() < end:
            if os.path.exists(r):
                time.sleep(0.05)
                a, _, b = read(r).decode("utf-8", "replace").replace("\r", "").partition("\n")
                if a != "OK":
                    raise RuntimeError(b)
                return b
            if s.p.poll() is not None:
                raise RuntimeError(
                    f"REAPER has ended ({s.p.returncode}): "
                    + read(OUT + "/log.txt").decode("utf-8", "replace")[-1500:]
                )
            if first and time.time() > ask:
                ask = time.time() + 3
                if answer_no():
                    print("  answered No to a question of REAPER", flush=True)
            time.sleep(0.05)
        raise TimeoutError("no answer from REAPER")

    def stop(s):
        if s.p.poll() is None:
            s.p.terminate()
            try:
                s.p.wait(10)
            except subprocess.TimeoutExpired:
                s.p.kill()
                s.p.wait()


def shot(name):
    os.makedirs(SHOTS, exist_ok=True)
    p = f"{SHOTS}/{sys.platform}-{VARIANT}-{name}.png"
    try:
        if sys.platform == "darwin":
            subprocess.run(["screencapture", "-x", p], timeout=30, check=True)
        elif sys.platform == "win32":
            from PIL import ImageGrab

            ImageGrab.grab().save(p)
        else:
            subprocess.run(["import", "-window", "root", p], timeout=30, check=True)
    except Exception as e:
        print("  no picture:", name, e)


def windows():
    """the titles and texts of what is open, to see which question REAPER is waiting with"""
    try:
        if sys.platform == "darwin":
            c = [
                "osascript",
                "-e",
                'tell application "System Events" to get {name, name of windows, value of static texts of windows, name of buttons of windows} of (processes whose background only is false)',
            ]
        elif sys.platform == "win32":
            c = [
                "powershell",
                "-NoProfile",
                "-Command",
                'Get-Process | Where-Object MainWindowTitle | ForEach-Object { $_.ProcessName + ": " + $_.MainWindowTitle }',
            ]
        else:
            c = ["xwininfo", "-root", "-tree"]
        q = subprocess.run(c, capture_output=True, text=True, errors="replace", timeout=30)
        return (q.stdout + q.stderr)[:1500]
    except Exception as e:
        return repr(e)


def screen(w=1920, h=1080):
    """the machines at GitHub start with a very small screen"""
    import ctypes as C

    try:
        if sys.platform == "win32":

            class M(C.Structure):
                _fields_ = [
                    ("a", C.c_ubyte * 68),
                    ("size", C.c_ushort),
                    ("b", C.c_ubyte * 2),
                    ("fields", C.c_ulong),
                    ("c", C.c_ubyte * 92),
                    ("bits", C.c_ulong),
                    ("w", C.c_ulong),
                    ("h", C.c_ulong),
                    ("d", C.c_ulong * 10),
                ]

            m = M()
            m.size = C.sizeof(M)
            u = C.windll.user32
            u.EnumDisplaySettingsW(None, -1, C.byref(m))
            m.w, m.h, m.fields = w, h, 0x180000
            print(
                "  screen:",
                C.sizeof(M),
                u.ChangeDisplaySettingsW(C.byref(m), 0),
                u.GetSystemMetrics(0),
                u.GetSystemMetrics(1),
            )
        elif sys.platform == "darwin":
            g = C.CDLL("/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics")
            f = C.CDLL("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")
            P = C.c_void_p
            g.CGDisplayCopyAllDisplayModes.restype = P
            g.CGDisplayCopyAllDisplayModes.argtypes = [C.c_uint32, P]
            f.CFArrayGetCount.argtypes = [P]
            f.CFArrayGetValueAtIndex.restype = P
            f.CFArrayGetValueAtIndex.argtypes = [P, C.c_long]
            for n in ("Width", "Height"):
                x = getattr(g, "CGDisplayModeGet" + n)
                x.restype = C.c_size_t
                x.argtypes = [P]
            g.CGDisplaySetDisplayMode.argtypes = [C.c_uint32, P, P]
            d = g.CGMainDisplayID()
            a = g.CGDisplayCopyAllDisplayModes(d, None)
            l = [f.CFArrayGetValueAtIndex(a, i) for i in range(f.CFArrayGetCount(a))]
            l = sorted(
                (
                    abs(g.CGDisplayModeGetWidth(m) - w) + abs(g.CGDisplayModeGetHeight(m) - h),
                    g.CGDisplayModeGetWidth(m),
                    g.CGDisplayModeGetHeight(m),
                    m,
                )
                for m in l
            )
            print(
                "  screen:",
                l[0][1:3],
                g.CGDisplaySetDisplayMode(d, l[0][3], None),
                [x[1:3] for x in l][:12],
            )
    except Exception as e:
        print("  screen stays as it is:", repr(e))


def answer_no():
    """REAPER asks for an audio device at its first start, and nothing goes on before the answer"""
    if sys.platform == "darwin":
        t = 'tell application "System Events"|tell process "REAPER"|repeat with w in windows|if exists button "No" of w then|click button "No" of w|return "answered"|end if|end repeat|end tell|end tell'
        q = subprocess.run(
            ["osascript"] + [x for l in t.split("|") for x in ("-e", l)],
            capture_output=True,
            text=True,
            timeout=30,
        )
        return "answered" in q.stdout
    if sys.platform == "win32":
        import ctypes as C

        u = C.windll.user32
        u.FindWindowExW.restype = C.c_void_p
        u.FindWindowExW.argtypes = [C.c_void_p, C.c_void_p, C.c_wchar_p, C.c_wchar_p]
        u.GetDlgItem.restype = C.c_void_p
        u.GetDlgItem.argtypes = [C.c_void_p, C.c_int]
        u.PostMessageW.argtypes = [C.c_void_p, C.c_uint, C.c_size_t, C.c_ssize_t]
        w = None
        while True:
            w = u.FindWindowExW(None, w, "#32770", "REAPER")
            if not w:
                return False
            if u.GetDlgItem(w, 7):
                u.PostMessageW(w, 0x111, 7, 0)
                return True
    return False


def tidy():
    """closes REAPER's own notices (unregistered copy, no sound card), they would cover the pictures"""
    if sys.platform == "darwin":
        t = 'tell application "System Events"|tell process "REAPER"|repeat with w in windows|if exists button "Still Evaluating" of w then click button "Still Evaluating" of w|if exists button "Close" of w then click button "Close" of w|end repeat|end tell|end tell'
        subprocess.run(
            ["osascript"] + [x for l in t.split("|") for x in ("-e", l)],
            capture_output=True,
            timeout=30,
        )
    elif sys.platform == "win32":
        import ctypes as C

        u = C.windll.user32
        F = C.WINFUNCTYPE(C.c_bool, C.c_void_p, C.c_void_p)
        u.GetWindowTextW.argtypes = [C.c_void_p, C.c_wchar_p, C.c_int]
        u.PostMessageW.argtypes = [C.c_void_p, C.c_uint, C.c_size_t, C.c_ssize_t]

        def one(w, _):
            b = C.create_unicode_buffer(99)
            u.GetWindowTextW(w, b, 99)
            if b.value.startswith("About REAPER") or b.value == "Error opening devices":
                u.PostMessageW(w, 0x10, 0, 0)
            return True

        for _ in range(2):
            u.EnumWindows(F(one), None)
            time.sleep(1)


def press(key, cmd=False, ctrl=False):
    """a real key press. cmd: Command on a Mac, Ctrl elsewhere; ctrl: Control on a Mac"""
    if sys.platform == "darwin":
        m = [n + " down" for n, on in (("command", cmd), ("control", ctrl)) if on]
        q = subprocess.run(
            [
                "osascript",
                "-e",
                'tell application "System Events"',
                "-e",
                'set frontmost of process "REAPER" to true',
                "-e",
                "delay 0.3",
                "-e",
                f'keystroke "{key}"' + (f" using {{{', '.join(m)}}}" if m else ""),
                "-e",
                "end tell",
            ],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if q.returncode:
            print("  key", key, q.stderr)
    elif sys.platform == "win32":
        import ctypes as C

        u = C.windll.user32
        u.FindWindowW.restype = C.c_void_p
        u.SetForegroundWindow.argtypes = [C.c_void_p]
        w = u.FindWindowW("REAPERwnd", None)
        ok = u.SetForegroundWindow(w)
        time.sleep(0.4)
        if not ok:
            print("  the window does not come to the front")
        l = ([0x11] if cmd else []) + [ord(key.upper())]
        [u.keybd_event(k, 0, 0, 0) for k in l]
        time.sleep(0.05)
        [u.keybd_event(k, 0, 2, 0) for k in l[::-1]]
    else:
        for x in [["xdotool", "key", ("ctrl+" if cmd else "") + ("super+" if ctrl else "") + key]]:
            subprocess.run(x, timeout=10)
    time.sleep(1.2)


def keys(r):
    """do the keys of the theme arrive? X shows and hides the mixer, Command+A selects all regions, Control+M (Mac) mutes them"""
    if sys.platform == "linux" and not shutil.which("xdotool"):
        print("       keys: not without xdotool")
        return
    f = "reaper.SetCursorContext(1,nil) return "
    m = r.lua(f + "reaper.GetToggleCommandState(40078)")
    press("x")
    n = r.lua(f + "reaper.GetToggleCommandState(40078)")
    check("key X shows and hides the mixer", m != n, (m, n))
    press("x")
    r.lua("reaper.SelectAllMediaItems(0,false) " + f + "1")
    press("a", cmd=True)
    n = r.lua('return reaper.CountSelectedMediaItems(0).."/"..reaper.CountMediaItems(0)')
    check("Command+A selects all regions", n.split("/")[0] == n.split("/")[1] != "0", n)
    if sys.platform == "win32":
        return
    q = 'return reaper.GetMediaItemInfo_Value(reaper.GetMediaItem(0,0),"B_MUTE")'
    m = r.lua(q)
    r.lua(f + "1")
    press("m", ctrl=True)
    n = r.lua(q)
    check("Control+M mutes regions", m != n, (m, n))
    press("m", ctrl=True)


def loops():
    """a folder with loops for the search; odd names on purpose"""
    import array, math, wave

    d = OUT + "/my loops"
    w = array.array(
        "h", [int(9000 * math.exp(-(i % 22050) / 2000) * math.sin(i * 0.2)) for i in range(88200)]
    )
    for n in (
        "Drum Beat 120bpm.wav",
        "sub folder/Bass Line 120bpm Am.wav",
        "sub folder/it's ümlaut 120bpm.wav",
    ):
        os.makedirs(os.path.dirname(f"{d}/{n}"), exist_ok=True)
        with wave.open(f"{d}/{n}", "wb") as f:
            f.setparams((1, 2, 44100, 0, "NONE", ""))
            f.writeframes(w.tobytes())
    write(RES + "/Data/ReaPertino/folders.txt", (d + "\n").encode())


def installer(*a):
    return subprocess.run(
        [sys.executable, "-B", ROOT + "/install.py", *a, "--resource", RES],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def main():
    shutil.rmtree(RES, ignore_errors=True)
    ini = b"[REAPER]\nloadlastproj=19\nnewprojdo=0\nsplash=0\nverchk=0\nwnd_x=0\nwnd_y=0\nwnd_w=1600\nwnd_h=1000\nwnd_state=0\nmixwnd_vis=1\nmixwnd_dock=1\ndockheight=300\n"
    write(RES + "/reaper.ini", ini)
    write(RES + "/Scripts/__startup.lua", BRIDGE.encode())
    for f in glob.glob(OUT + "/reaper_sws*"):
        write(RES + "/UserPlugins/" + os.path.basename(f), read(f))
    before = {
        os.path.relpath(os.path.join(d, f), RES): read(os.path.join(d, f))
        for d, _, q in os.walk(RES)
        for f in q
    }
    p = installer("install", "--variant", VARIANT)
    check("install", p.returncode == 0, p.stdout + p.stderr)
    print("      " + p.stdout.strip().replace("\n", "\n      ")[:2500])
    loops()
    screen()
    r = Reaper()
    r.start()
    try:
        v = r.lua('return reaper.GetAppVersion().." "..reaper.GetOS()', 120, True)
        check("REAPER starts and runs scripts", v, v)
        print("      ", v)
        time.sleep(6)
        shot("start")
        p = installer("install", "--variant", VARIANT)
        check(
            "the installer sees that REAPER is running",
            p.returncode == 2 and "running" in p.stderr,
            p.stdout + p.stderr,
        )
        t = r.lua("return reaper.GetLastColorThemeFile()")
        check("the theme is loaded", NAME in t, t)
        check(
            "SWS is there",
            r.lua('return reaper.CF_GetSWSVersion and reaper.CF_GetSWSVersion("") or ""'),
        )
        ids = re.findall(
            r"^SCR \d+ \d+ (RSREAPERTINO_\S+)",
            read(f"{ROOT}/dist/KeyMaps/{NAME}.ReaperKeyMap").decode(),
            re.M,
        )
        miss = r.lua(
            'local o="" for n in ("'
            + " ".join(ids)
            + '"):gmatch("%S+") do if reaper.NamedCommandLookup("_"..n)==0 then o=o..n.." " end end return o'
        )
        check(f"all {len(ids)} commands are known", len(ids) > 200 and not miss, miss)
        print(
            "       fonts:",
            r.lua(
                'gfx.init("font test",60,60) local o="" for _,n in ipairs{"Inter Medium","Inter","Noto Mono"} do gfx.setfont(1,n,14) local _,f=gfx.getfont() o=o..n.." -> "..tostring(f).." ("..gfx.measurestr("Hamburgefonts")..")  " end gfx.quit() return o'
            ),
        )
        print(
            "       names of keys:",
            r.lua(
                'local o={} for _,c in ipairs{"_RSREAPERTINO_SELECT_ALL","_RSREAPERTINO_NEW_AUDIO","43487","40175","41051","40078","_RSREAPERTINO_PLAY","_RSREAPERTINO_ZOOM_SAVE_3"} do local id=tonumber(c) or reaper.NamedCommandLookup(c) for n=0,reaper.CountActionShortcuts(0,id)-1 do local _,d=reaper.GetActionShortcutDesc(0,id,n) o[#o+1]=d end end return table.concat(o,"  ")'
            ),
        )
        try:
            r.lua(open(ROOT + "/lab/scene.lua", encoding="utf-8").read(), 60)
            check(
                "the demo project is made",
                r.lua("return reaper.CountTracks(0)") == "12",
                r.lua("return reaper.CountTracks(0)"),
            )
        except RuntimeError as e:
            check("the demo project is made", False, e)
        time.sleep(1)
        tidy()
        time.sleep(1)
        shot("tracks")
        for n, c in PANELS.items():
            r.lua(f'reaper.Main_OnCommand(reaper.NamedCommandLookup("{c}"),0) return 1')
            time.sleep(4)
            shot(n)
            f = read(RES + "/faults.txt").decode("utf-8", "replace")
            check(f"panel {n}: no error", not f, f)
            if f:
                os.remove(RES + "/faults.txt")
            if n == "loops":
                f = RES + "/Data/ReaPertino/loops.txt"
                end = time.time() + 25
                while time.time() < end and "ümlaut" not in read(f).decode("utf-8", "replace"):
                    time.sleep(0.5)
                t = read(f).decode("utf-8", "replace")
                check(
                    "the search finds the three loops, their kind, tempo and key",
                    sum(x in t for x in ("Drum Beat", "Bass Line", "ümlaut")) == 3
                    and "\tdrums\t120\t" in t
                    and "\tbass\t120\t" in t,
                    t or "no list",
                )
                shot("loops")
            if n == "newtracks":
                r.lua(f'reaper.Main_OnCommand(reaper.NamedCommandLookup("{c}"),0) return 1')
        for c in ("_RSREAPERTINO_PLAY", "_RSREAPERTINO_STOP"):
            r.lua(f'reaper.Main_OnCommand(reaper.NamedCommandLookup("{c}"),0) return 1')
            time.sleep(1.5)
        r.lua(f'reaper.Main_OnCommand(reaper.NamedCommandLookup("_RSREAPERTINO_STOP"),0) return 1')
        tidy()
        keys(r)
        check("still running at the end", r.lua("return 1") == "1")
    except (RuntimeError, TimeoutError) as e:
        shot("error")
        check(
            "REAPER answers",
            False,
            f"{e}\nwindows: {windows()}\nlog: "
            + read(OUT + "/log.txt").decode("utf-8", "replace")[-1200:],
        )
    finally:
        r.stop()
    p = installer("uninstall")
    check("uninstall", p.returncode == 0, p.stdout + p.stderr)
    left = [
        f for f in before if f not in ("reaper.ini",) and read(os.path.join(RES, f)) != before[f]
    ]
    check("the own files are back", not left, left)
    rest = [
        f
        for f in glob.glob(RES + "/**", recursive=True)
        if re.search(r"ReaPertino(Dark|Classic)|Scripts.ReaPertino|reapertino_", f)
        and "Backups" not in f
    ]
    check("nothing of the theme is left", not rest, rest[:8])
    print(
        f"smoke test {sys.platform} {VARIANT}: {OK} ok, {len(BAD)} failed"
        + (": " + ", ".join(BAD) if BAD else "")
    )
    return bool(BAD)


if __name__ == "__main__":
    sys.exit(main())
