#!/usr/bin/env python3
"""Isolated REAPER for tests. Never touches ~/.config/REAPER and never uses your real display.

  from lab import Lab
  with Lab(display=120, size=(1920,1080)) as r:
      r.install_theme('dist/ColorThemes/ReaPertinoClassic.ReaperThemeZip')   # copy + load
      r.scene()                       # demo project (tracks, folder, items, FX, sends, envelope, markers)
      print(r.lua('return reaper.GetAppVersion()'))
      r.keys('ctrl+m'); r.shot('/tmp/x.png')

Each Lab has its own temporary resource folder, Xvfb display and REAPER process. stop() ends only those.
Use a display number that nobody else uses (each agent gets its own range).
"""

import atexit, os, shutil, subprocess, sys, tempfile, threading, time

HERE = os.path.dirname(os.path.abspath(__file__))
REAPER = os.path.expanduser(os.environ.get("REAPER_DIR") or "~/.local/opt/REAPER") + "/reaper"
MODE = int(os.environ.get("LAB_AUDIO", "2"))
BRIDGE = r"""
local out=os.getenv("RP_OUT")
local function loop()
  local f=io.open(out.."/cmd.lua")
  if f then local src=f:read("a"); f:close(); os.remove(out.."/cmd.lua")
    local fn,err=load(src,"cmd"); local ok,res
    if fn then ok,res=xpcall(fn,debug.traceback) else ok,res=false,err end
    local g=io.open(out.."/res.tmp","w"); g:write(ok and "OK\n" or "ERR\n",tostring(res)); g:close(); os.rename(out.."/res.tmp",out.."/res.txt")
  end
  reaper.defer(loop)
end
loop()
"""
# script errors that the panels caught and nobody saw, of all labs of this program. Report.end()
# counts them
FAULTS = []
LABS = []


class Lab:
    def __init__(
        s, display, size=(1920, 1080), ini=None, files=None, keep=False, sws=False, scale=None
    ):
        """ini: extra [reaper] keys. files: {relative path in the resource folder: source path or bytes}, copied BEFORE start
        (reaper-kb.ini, reaper-menu.ini, libSwell-user.colortheme ...). sws: also load the SWS extension. scale: SWELL ui_scale."""
        s.d = f":{display}"
        s.size = size
        s.keep = keep
        s.scale = scale or 1
        s.dir = tempfile.mkdtemp(prefix="reaperlab-")
        s.over = []
        s.x = s.p = None
        LABS.append(s)
        # also a lab that was only filled and never started leaves no folder behind
        if not keep:
            atexit.register(s.stop)
        k = {
            "audioconfig": 0,
            "linux_audio_mode": MODE,
            "loadlastproj": 19,
            "newprojdo": 0,
            "splash": 0,
            "undomaxmem": 0,
            "mixwnd_vis": 0,
            "mixwnd_dock": 1,
            "transport_vis": 1,
            "wnd_x": 0,
            "wnd_y": 0,
            "wnd_w": size[0],
            "wnd_h": size[1],
            "wnd_state": 0,
            "verchk": 0,
        }
        empty = s.dir + "/novst"
        os.makedirs(empty)
        for v in ("vstpath", "vstpath64", "lv2path_linux", "clap_path_linux-x86_64"):
            k[v] = empty
        k.update(ini or {})
        t = ""
        if scale:
            t += f"[.swell]\nui_scale={scale}\nui_scale_auto=0\n\n"
        t += (
            "[reaper]\n"
            + "".join(f"{a}={b}\n" for a, b in k.items())
            + f"\n[verchk]\nlastt={int(time.time())}\n"
        )
        open(s.dir + "/reaper.ini", "w").write(t)
        os.makedirs(s.dir + "/Scripts")
        open(s.dir + "/Scripts/__startup.lua", "w").write(BRIDGE)
        if sws:
            os.makedirs(s.dir + "/UserPlugins")
            shutil.copy(
                os.path.expanduser("~/.config/REAPER/UserPlugins/reaper_sws-x86_64.so"),
                s.dir + "/UserPlugins/",
            )
        for rel, src in (files or {}).items():
            s.put(rel, src)

    def put(s, rel, src):
        dst = os.path.join(s.dir, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        if isinstance(src, bytes):
            open(dst, "wb").write(src)
        elif os.path.isdir(src):
            shutil.copytree(src, dst, dirs_exist_ok=True)
        else:
            shutil.copy(src, dst)
        return dst

    def start(s):
        n = s.d[1:]
        if os.path.exists(f"/tmp/.X11-unix/X{n}"):
            raise RuntimeError(f"display {s.d} is in use, pick another")
        w, h = s.size
        s.x = subprocess.Popen(
            s.mortal("TERM") + ["Xvfb", s.d, "-screen", "0", f"{w}x{h}x24", "-nolisten", "tcp"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        for _ in range(50):
            if os.path.exists(f"/tmp/.X11-unix/X{n}"):
                break
            time.sleep(0.1)
        s.env = dict(os.environ, DISPLAY=s.d, RP_OUT=s.dir, REAPERTINO_FAULTS=s.dir + "/faults.txt")
        for v in ("VST_PATH", "VST3_PATH", "LV2_PATH", "CLAP_PATH", "LADSPA_PATH"):
            s.env[v] = s.dir + "/novst"
        s.env.pop("WAYLAND_DISPLAY", None)
        # own empty HOME: no scan of ~/.vst3 (yabridge would start Wine), nothing written to the real home
        s.env["HOME"] = s.dir + "/home"
        os.makedirs(s.dir + "/home", exist_ok=True)
        for v in ("XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME"):
            s.env.pop(v, None)
        # no sound: tests must never reach the real audio server
        s.env.update(
            PULSE_SERVER="unix:/nonexistent",
            PIPEWIRE_REMOTE="nonexistent",
            PIPEWIRE_RUNTIME_DIR="/nonexistent",
            JACK_NO_START_SERVER="1",
            JACK_DEFAULT_SERVER="nonexistent",
            ALSA_CONFIG_PATH="/dev/null",
        )
        s.env["TMPDIR"] = s.dir + "/tmp"
        os.makedirs(s.dir + "/tmp", exist_ok=True)
        s.p = subprocess.Popen(
            s.wall()
            + s.mortal()
            + [REAPER, "-newinst", "-cfgfile", s.dir + "/reaper.ini", "-nosplash"],
            cwd=s.dir,
            env=s.env,
            stdout=open(s.dir + "/log.txt", "w"),
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        s.lua("return 1", timeout=25)
        time.sleep(0.3)
        return s

    def mortal(s, sig="KILL"):
        """ends with the program that started it, also when that is killed: else a REAPER goes on for hours without a display and takes a whole core"""
        return (
            ["setpriv", "--pdeathsig", sig]
            if shutil.which("setpriv") and threading.current_thread() is threading.main_thread()
            else []
        )

    def wall(s):
        """some plug-ins ask the system for the home folder instead of looking at HOME, and write there. So the real one is read-only for this REAPER, except the lab's own folder.
        s.over: [(copy in the lab's folder, real folder)] for a plug-in that needs its files there"""
        h = os.path.realpath(os.path.expanduser("~"))
        d = os.path.realpath(s.dir)
        return (
            [
                "bwrap",
                "--dev-bind",
                "/",
                "/",
                "--ro-bind",
                h,
                h,
                "--bind",
                d,
                d,
                *[x for a, b in s.over for x in ("--bind", a, b)],
                "--die-with-parent",
                "--",
            ]
            if shutil.which("bwrap")
            else []
        )

    @property
    def pid(s):
        """of REAPER itself, bwrap may stand before it"""
        p = s.p.pid
        while open(f"/proc/{p}/comm").read().strip() == "bwrap":
            c = open(f"/proc/{p}/task/{p}/children").read().split()
            if not c:
                time.sleep(0.05)
                continue
            p = int(c[0])
        return p

    def lua(s, code, timeout=20):
        """Run Lua inside REAPER, return the string it returns. Raises on a Lua error."""
        r = s.dir + "/res.txt"
        if os.path.exists(r):
            os.remove(r)
        open(s.dir + "/cmd.tmp", "w").write(code)
        os.rename(s.dir + "/cmd.tmp", s.dir + "/cmd.lua")
        end = time.time() + timeout
        while time.time() < end:
            if os.path.exists(r):
                a, b = open(r).read().split("\n", 1)
                if a != "OK":
                    raise RuntimeError(b)
                return b
            if s.p.poll() is not None:
                raise RuntimeError("REAPER ended: " + open(s.dir + "/log.txt").read()[-800:])
            time.sleep(0.05)
        raise TimeoutError("no answer from REAPER (a modal window open?) " + str(s.windows()))

    def xkey(s, *a):
        return subprocess.run(
            [sys.executable, HERE + "/xkey.py", *a], env=s.env, capture_output=True, text=True
        ).stdout.strip()

    def windows(s):
        return s.xkey("list")

    def keys(s, *a):
        return s.xkey("focus:REAPER v7", *a)

    def shot(s, path, crop=None, zoom=None):
        """crop: 'WxH+X+Y', zoom: percent (nearest pixel)."""
        time.sleep(0.35)
        subprocess.run(["import", "-window", "root", path], env=s.env, check=True)
        if crop or zoom:
            subprocess.run(
                ["magick", path]
                + (["-crop", crop, "+repage"] if crop else [])
                + (["-scale", f"{zoom}%"] if zoom else [])
                + [path],
                check=True,
            )
        return path

    def install_theme(s, path):
        """A .ReaperThemeZip, or an unpacked X.ReaperTheme (its folder of the same name is copied too when ui_img names it)."""
        dst = s.put("ColorThemes/" + os.path.basename(path), path)
        if path.endswith(".ReaperTheme"):
            for l in open(path, errors="replace"):
                if l.startswith("ui_img="):
                    n = l.split("=", 1)[1].strip()
                    q = os.path.join(os.path.dirname(path), n)
                    if os.path.isdir(q):
                        s.put("ColorThemes/" + n, q)
        s.lua(f"reaper.OpenColorThemeFile([[{dst}]]); reaper.ThemeLayout_RefreshAll()")
        time.sleep(1)
        return s.lua("return reaper.GetLastColorThemeFile()")

    def scene(s, mixer=True):
        r = s.lua(open(HERE + "/scene.lua").read())
        if not mixer:
            s.lua(
                "if reaper.GetToggleCommandState(40078)==1 then reaper.Main_OnCommand(40078,0) end"
            )
        s.close_about()
        time.sleep(0.4)
        return r

    def close_about(s):
        """wait for the evaluation notice of the fresh test profile and press its button"""
        for _ in range(30):
            if "About REAPER" not in s.windows():
                return True
            s.xkey("focus:About REAPER", f"click:{round(488 * s.scale)},{round(395 * s.scale)}")
            time.sleep(0.3)
        return False

    def faults(s):
        f = s.dir + "/faults.txt"
        if os.path.exists(f):
            FAULTS.extend(open(f, errors="replace").read().splitlines())
            os.remove(f)

    def stop(s):
        for p in (s.p, s.x):
            if p and p.poll() is None:
                p.terminate()
                try:
                    p.wait(5)
                except subprocess.TimeoutExpired:
                    p.kill()
                    p.wait()
        s.faults()
        if not s.keep and s.dir.startswith(tempfile.gettempdir() + "/reaperlab-"):
            shutil.rmtree(s.dir, ignore_errors=True)

    def __enter__(s):
        try:
            return s.start()
        except BaseException:
            s.stop()
            raise

    def __exit__(s, *a):
        s.stop()
