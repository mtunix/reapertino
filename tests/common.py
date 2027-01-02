"""Shared helpers of the tests: a niced Lab, a fast key and mouse sender, the project paths."""

import ctypes as C, os, re, shutil, signal, sys, time

# so that a stopped test still closes its REAPER
signal.signal(signal.SIGTERM, lambda *a: sys.exit(143))
sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for d in ("lab", "keymap"):
    sys.path.insert(0, os.path.join(ROOT, d))
import build as B
from lab import Lab, REAPER

# of the REAPER to test: 7.61 is 7061
try:
    VERSION = int(
        "".join(
            "%d%03d"
            % tuple(
                int(v)
                for v in open(os.path.dirname(REAPER) + "/whatsnew.txt", errors="replace")
                .readline()
                .split()[0]
                .lstrip("v")
                .split(".")[:2]
            )
        )
    )
except (OSError, ValueError, IndexError, TypeError):
    VERSION = 7999
try:
    os.nice(5)
except OSError:
    pass
DISPLAY = int(os.environ.get("REAPERTINO_TEST_DISPLAY", "160"))
SCR_DIR = "Scripts/" + B.FOLDER
XK = {
    "semicolon": "semicolon",
    "equal": "equal",
    "comma": "comma",
    "minus": "minus",
    "period": "period",
    "slash": "slash",
    "backquote": "grave",
    "bracketleft": "bracketleft",
    "backslash": "backslash",
    "bracketright": "bracketright",
    "quote": "apostrophe",
    "left": "Left",
    "right": "Right",
    "up": "Up",
    "down": "Down",
    "home": "Home",
    "end": "End",
    "pageup": "Prior",
    "pagedown": "Next",
    "insert": "Insert",
    "delete": "Delete",
    "backspace": "BackSpace",
    "enter": "Return",
    "tab": "Tab",
    "space": "space",
    "escape": "Escape",
    "kp:multiply": "KP_Multiply",
    "kp:plus": "KP_Add",
    "kp:minus": "KP_Subtract",
    "kp:period": "KP_Decimal",
    "kp:slash": "KP_Divide",
    "kp:enter": "KP_Enter",
    **{f"kp:{i}": f"KP_{i}" for i in range(10)},
    **{f"f{i}": f"F{i}" for i in range(1, 13)},
}
MOD = {"cmd": "Control_L", "alt": "Alt_L", "ctrl": "Super_L", "shift": "Shift_L"}
# before 7.68 a docker with a single window has its strip of tabs too: 15 pixels at the outer edge.
# The window of an installed lab hangs over the screen by that much at both sides, so all places are
# the same as with the present REAPER, only the buttons at the top stand further out and what
# belongs to the lower edge of a panel at the side is 6 pixels lower
STRIP, LOW = (15, 6) if VERSION < 7068 else (0, 0)
# display -> width of the screen, for an installed lab that hangs over it
WIDE = {}


class Keys:
    """sends real key and mouse events (XTEST) to one display. With a lab as the second argument it waits after each click, move while dragging and key until REAPER
    and its panels have seen it: a panel reads the mouse once per round, on a busy machine a short click would fall between two rounds"""

    def __init__(s, display, lab=None):
        s.seen = lab.rounds if lab else lambda n=2: None
        s.wide = WIDE.get(display, 0)
        s.lab = lab if "--no-keys" in os.environ.get("REAPERTINO_TEST_PARTS", "") else None
        X = s.X = C.CDLL("libX11.so.6")
        T = s.T = C.CDLL("libXtst.so.6")
        X.XOpenDisplay.restype = C.c_void_p
        X.XOpenDisplay.argtypes = [C.c_char_p]
        X.XStringToKeysym.restype = C.c_ulong
        X.XStringToKeysym.argtypes = [C.c_char_p]
        X.XKeysymToKeycode.argtypes = [C.c_void_p, C.c_ulong]
        X.XKeysymToKeycode.restype = C.c_ubyte
        X.XSync.argtypes = [C.c_void_p, C.c_int]
        T.XTestFakeKeyEvent.argtypes = [C.c_void_p, C.c_uint, C.c_int, C.c_ulong]
        T.XTestFakeButtonEvent.argtypes = [C.c_void_p, C.c_uint, C.c_int, C.c_ulong]
        T.XTestFakeMotionEvent.argtypes = [C.c_void_p, C.c_int, C.c_int, C.c_int, C.c_ulong]
        s.d = X.XOpenDisplay(display.encode())
        if not s.d:
            raise RuntimeError("no display " + display)

    def raw(s, name, down):
        k = s.X.XKeysymToKeycode(s.d, s.X.XStringToKeysym(name.encode()))
        if not k:
            raise ValueError("no key " + name)
        s.T.XTestFakeKeyEvent(s.d, k, down, 0)
        s.X.XSync(s.d, 0)

    def numlock(s):
        s.raw("Num_Lock", 1)
        s.raw("Num_Lock", 0)
        time.sleep(0.2)

    def down(s, ch):
        m, k = B.split(ch)
        s.m = [MOD[x] for x in ("ctrl", "alt", "shift", "cmd") if x in m]
        s.k = k
        for x in s.m:
            s.raw(x, 1)
        if k == "wheel":
            s.button(4, 1)
            s.button(4, 0)
        else:
            s.raw(XK.get(k, k), 1)

    def up(s):
        if s.k != "wheel":
            s.raw(XK.get(s.k, s.k), 0)
        for x in reversed(s.m):
            s.raw(x, 0)

    def opens(s, ch):
        """a key of ours that opens a panel. In an installation without our keys its command runs instead, as from the button"""
        n = (
            {
                **({"cmd+3": "STEPS"} if "test_steps" in sys.argv[0] else {}),
                "cmd+alt+n": "NEW_TRACKS",
                "ctrl+b": "BOUNCE_REGIONS",
                "smart": "SMART",
            }.get(ch)
            if s.lab
            else None
        )
        if n:
            s.lab.lua(f'reaper.Main_OnCommand(reaper.NamedCommandLookup("_RSREAPERTINO_{n}"),0)')
        return bool(n)

    def press(s, ch, hold=0.05, seen=True):
        if s.lab and "+" in ch and s.opens(ch):
            return
        after = hold  # not longer: what is pressed several times has to follow soon
        if "+" in ch:
            hold = max(
                hold, min(0.25, 0.05 * os.getloadavg()[0] / (os.cpu_count() or 1))
            )  # a panel reads the key first and Alt or Ctrl a round later: on a busy machine a short press is over by then
        s.down(ch)
        time.sleep(hold)
        s.up()
        time.sleep(after)
        if seen:
            s.seen()

    def move(s, x, y):
        if s.wide:
            x, y = (
                x
                + (
                    0
                    if y > 100
                    else -STRIP
                    if x < s.wide * 0.36
                    else STRIP
                    if x > s.wide * 0.64
                    else 0
                ),
                y + (LOW if x < 235 and y > 450 or x > s.wide - 300 and y > 900 else 0),
            )
        s.T.XTestFakeMotionEvent(s.d, -1, int(x), int(y), 0)
        s.X.XSync(s.d, 0)

    def button(s, b, down):
        s.T.XTestFakeButtonEvent(s.d, b, down, 0)
        s.X.XSync(s.d, 0)

    def click(s, x, y, mods=()):
        s.drag(x, y, x, y, mods)

    def drag(s, x, y, x2, y2, mods=()):
        s.move(x, y)
        time.sleep(0.25)
        for m in mods:
            s.raw(MOD[m], 1)
        time.sleep(0.1)
        s.seen()
        s.button(1, 1)
        time.sleep(0.15)
        s.seen()
        if (x, y) != (x2, y2):
            for i in range(1, 11):
                s.move(x + (x2 - x) * i / 10, y + (y2 - y) * i / 10)
                time.sleep(0.04)
            time.sleep(0.15)
            s.seen()
        s.button(1, 0)
        time.sleep(0.15)
        s.seen()
        for m in mods:
            s.raw(MOD[m], 0)
        time.sleep(0.25)


def reaper_version():
    """of the REAPER in REAPER_DIR as install.py counts it, None when it does not say"""
    return None if VERSION == 7999 else divmod(VERSION, 1000)


def files(variant, kb=None):
    """resource files of an installed key map, as install.py writes them for this REAPER"""
    sys.path.insert(0, ROOT)
    import install as I

    f = {
        "reaper-kb.ini": I.older_keys(
            (kb if kb is not None else B.keymap_text(variant)).encode(), reaper_version() or (99, 0)
        )
    }
    for n in os.listdir(ROOT + "/scripts"):
        if n.endswith(".lua"):
            f[SCR_DIR + "/" + n] = ROOT + "/scripts/" + n
    f[SCR_DIR + "/panels"] = ROOT + "/dist/panels" + ("-dark13" if variant == "dark13" else "")
    return f


class TestLab(Lab):
    about = False
    counting = None
    still = False
    up = None
    patience = 60

    def lua(s, code, timeout=20):
        """at least a minute, and more for the first answer while REAPER starts: on a crowded machine the usual 20 seconds were too short. A REAPER that has ended is noticed at once"""
        # what a test does itself (write notes ...) needs the same bridge as the scripts, else Undo
        # goes back too far
        if VERSION < 7078 and s.up is not s.p:
            super().lua(
                f'local v=dofile("{ROOT}/scripts/reapertino_compat.lua").version assert(v=={VERSION},"this REAPER is "..v..", not {VERSION}")',
                90,
            )
            s.up = s.p
        v = super().lua(code, max(timeout, s.patience if s.up is s.p else 90))
        s.up = s.p
        return v

    def rounds(s, n=2, timeout=3):
        """waits until REAPER has gone round n times: all running scripts have had their turn, events sent before are handled. False when it stands still (an open menu, a dialog)"""
        # once per REAPER: takes the file away after the number of rounds that stands in it
        if s.counting is not s.p:
            s.lua(
                'local p=os.getenv("RP_OUT").."/rounds" local n local function f() if n then n=n-1 if n<=0 then n=nil os.remove(p) end else local h=io.open(p) if h then n=tonumber(h:read("a")) h:close() end end reaper.defer(f) end f()'
            )
            s.counting = s.p
        p = s.dir + "/rounds"
        open(p + ".new", "w").write(str(n))
        os.rename(p + ".new", p)
        ok = wait(lambda: not os.path.exists(p), 0.4 if s.still else timeout, 0.01)
        s.still = not ok
        return ok

    def close_about(s):
        """the evaluation notice of the fresh profile comes some time after the start: wait for it once, close it with the keyboard"""
        if not s.about:
            s.about = wait(lambda: "About REAPER" in s.windows(), 6, 0.1) or True
        for _ in range(20):
            if "About REAPER" not in s.windows():
                return True
            s.xkey("focus:About REAPER", "Escape")
            wait(lambda: "About REAPER" not in s.windows(), 1.5)
        return False

    def scene(s, mixer=True):
        """the demo project in exactly the state that the tests expect, whatever lab/scene.lua adds"""
        super().scene(mixer)
        s.lua(
            "local r=reaper r.SelectAllMediaItems(0,false) r.SetMediaItemSelected(r.GetTrackMediaItem(r.GetTrack(0,2),1),true) r.SetOnlyTrackSelected(r.GetTrack(0,2)) r.SetEditCurPos(4,false,false) r.GetSet_ArrangeView2(0,true,0,0,0,26) r.UpdateArrange()"
        )


def lab(offset=0, **k):
    WIDE.pop(f":{DISPLAY + offset}", None)
    return TestLab(DISPLAY + offset, **k)


def commands_of_the_theme():
    """{"_RSREAPERTINO_STOP", ...}: the scripts that the buttons of the theme run"""
    import glob

    files = glob.glob(ROOT + "/theme/rtconfig/*.txt")
    return {
        command
        for file in files
        for command in re.findall(r"\b_RSREAPERTINO_\w+", open(file, encoding="utf-8").read())
    }


def installed(offset=0, variant="dark13", more=(), ini=None, **k):
    """a lab with a real installation of this project, not started yet. REAPERTINO_TEST_PARTS="--no-keys --no-menus" leaves parts out"""
    import subprocess

    wide = k.get("size", (1920,))[0]
    scale = k.get("scale") or 1
    r = lab(
        offset,
        sws=True,
        ini={
            "mixwnd_vis": 1,
            "mixwnd_dock": 1,
            "dockheight": 285,
            "undomaxmem": 100,
            **(
                {
                    "dockheight_l": round(235 * scale) + STRIP,
                    "dockheight_r": round(300 * scale) + STRIP,
                    "wnd_x": -STRIP,
                    "wnd_w": wide + 2 * STRIP,
                }
                if STRIP
                else {}
            ),
            **(ini or {}),
        },
        **k,
    )
    v = reaper_version()
    WIDE[r.d] = wide if STRIP else 0
    # the font of the panels comes with REAPER since 7.70. The tests know the columns of the panels
    # with it, so an older REAPER is given those of the folder "fonts", as MANUAL.md says
    if VERSION < 7070:
        for name in ("Inter-Regular.ttf", "Inter-Medium.ttf"):
            r.put("home/.local/share/fonts/" + name, f"{ROOT}/fonts/{name}")
    # as if this REAPER had run here once ...
    if v:
        r.put("reaper-install-rev.txt", b"%d.%02d\n" % v)
    p = subprocess.run(
        [
            sys.executable,
            "-B",
            ROOT + "/install.py",
            "install",
            "--variant",
            variant,
            "--resource",
            r.dir,
            *more,
            *os.environ.get("REAPERTINO_TEST_PARTS", "").split(),
        ],
        capture_output=True,
        text=True,
    )
    # ... but it has not: without this file it brings its own plug-ins at the first start
    if v:
        os.remove(r.dir + "/reaper-install-rev.txt")
    if p.returncode:
        raise RuntimeError(p.stdout + p.stderr)
    return r


def edges(r):
    """where the track list starts, where the arrange view starts, and the top of the arrange view: (x, x, y) on the screen. The project needs a track, scrolled to the top"""
    return tuple(
        int(v)
        for v in r.lua("""local r=reaper local at=function(x,y) local _,i=r.GetThingFromPoint(x,y) return i:match("^%a*") end
      local a=0 while at(a,185)~="tcp" and a<1900 do a=a+1 end local b=a while at(b,185)~="arrange" and b<1900 do b=b+1 end local c=60 while at(b+300,c)~="arrange" and c<900 do c=c+1 end return a.." "..b.." "..c""").split()
    )


def double(k, x, y):
    """a double click; two Keys.click are too slow for one"""
    k.move(x, y)
    time.sleep(0.2)
    for _ in range(2):
        k.button(1, 1)
        time.sleep(0.05)
        k.button(1, 0)
        time.sleep(0.06)
    time.sleep(0.2)


def panel_double(k, x, y):
    """a double click in one of our panels. They read the mouse once per round, so it must stand still for one"""
    k.move(x, y)
    time.sleep(0.2)
    k.seen()
    t = 0
    # the two presses must be less than 0.4 s apart
    for _ in range(2):
        l = t
        t = time.time()
        k.button(1, 1)
        time.sleep(0.01)
        k.seen(1)
        e = time.time()
        k.button(1, 0)
        time.sleep(0.01)
        k.seen(1)
    # False: the machine was too slow to be sure of it
    time.sleep(0.2)
    k.seen()
    return e - l < 0.38


def restart(r, between=None):
    """quits REAPER the normal way (so that it writes its files), calls between(), starts it again on the same resource folder"""
    import subprocess

    r.lua(
        'reaper.Main_SaveProjectEx(0,os.getenv("RP_OUT").."/quit.rpp",0) reaper.Main_openProject("noprompt:"..os.getenv("RP_OUT").."/quit.rpp") reaper.defer(function() reaper.Main_OnCommand(40004,0) end) return 1'
    )
    try:
        r.p.wait(15)
    except subprocess.TimeoutExpired:
        raise RuntimeError("REAPER does not quit: " + str(r.windows()))
    if between:
        between()
    r.p = subprocess.Popen(
        r.p.args,
        cwd=r.dir,
        env=r.env,
        stdout=open(r.dir + "/log.txt", "w"),
        stderr=subprocess.STDOUT,
        start_new_session=True,
    )
    r.lua("return 1", timeout=25)
    time.sleep(0.3)
    r.about = False
    r.close_about()


def tell_messages(r):
    """the panels of this lab that are opened from now on also write their messages (U.say) into the ExtState "MessagesTest" "last", "" when it is taken away"""
    path = f"{r.dir}/{SCR_DIR}/reapertino_ui.lua"
    with open(path) as f:
        text = f.read()
    line = "function U.say(text, bad, seconds)\n"
    assert text.count(line) == 1
    tell = '  r.SetExtState("MessagesTest", "last", text or "", false)\n'
    with open(path, "w") as f:
        f.write(text.replace(line, line + tell))


def wait(f, timeout=8, step=0.05):
    end = time.time() + timeout
    while True:
        v = f()
        if v or time.time() > end:
            return v
        time.sleep(step)


class Report:
    def __init__(s, name):
        s.name = name
        s.ok = 0
        s.bad = []
        s.skipped = 0

    def check(s, what, good, info=""):
        if good:
            s.ok += 1
        else:
            s.bad.append(f"{what}: {info}".rstrip(": "))
            print("  FAIL", s.bad[-1])
        return good

    def until(s, what, good, info=lambda: "", timeout=5):
        """for a result that a panel or REAPER brings a moment later: good and info are functions, asked again until good is true or the time is over"""
        v = wait(good, timeout)
        return s.check(what, v, "" if v else info())

    def skip(s, what, limit):
        """for what an older REAPER cannot do. limit: the words of MANUAL.md that say so. What the manual does not name is a fault, not a limit"""
        with open(ROOT + "/MANUAL.md", encoding="utf-8") as f:
            s.check("MANUAL.md names the limit", limit in f.read(), limit)
        s.skipped += 1
        print(f"  skipped: {what} ({limit})")

    def end(s):
        import lab

        for r in lab.LABS:
            r.faults()
        for f in dict.fromkeys(lab.FAULTS):
            s.check("an error in a script", False, f[:600])
        skipped = f", {s.skipped} skipped" if s.skipped else ""
        print(f"{s.name}: {s.ok} ok, {len(s.bad)} failed{skipped}")
        return 1 if s.bad else 0
