#!/usr/bin/env python3
"""A separate REAPER for tests. Never touches ~/.config/REAPER and never uses your real display.

  from lab import Lab
  with Lab(display=120, size=(1920, 1080)) as r:
      r.install_theme("dist/ColorThemes/ReaPertinoClassic.ReaperThemeZip")  # copies and loads it
      r.scene()  # demo project (tracks, folder, regions, FX, sends, envelope, markers)
      print(r.lua("return reaper.GetAppVersion()"))
      r.keys("ctrl+m")
      r.shot("/tmp/x.png")

Each Lab has its own temporary resource folder, Xvfb display and REAPER process. stop() ends only
those. Use a display number that nobody else uses.
"""

import atexit
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REAPER = os.path.expanduser(os.environ.get("REAPER_DIR") or "~/.local/opt/REAPER") + "/reaper"
SWS = os.path.expanduser("~/.config/REAPER/UserPlugins/reaper_sws-x86_64.so")
AUDIO_MODE = int(os.environ.get("LAB_AUDIO", "2"))  # REAPER's number for the audio system
SHOW_MIXER = 40078

# Runs inside REAPER as its start script: does what stands in cmd.lua and writes the answer into
# res.txt. ci/smoke.py and tests/coverage.py use this text too
BRIDGE = r"""
local out = os.getenv("RP_OUT")
local function answer(ok, result)
  local file = io.open(out .. "/res.tmp", "w")
  file:write(ok and "OK\n" or "ERR\n", tostring(result))
  file:close()
  os.rename(out .. "/res.tmp", out .. "/res.txt")
end
local function loop()
  local file = io.open(out .. "/cmd.lua")
  if file then
    local code = file:read("a")
    file:close()
    os.remove(out .. "/cmd.lua")
    local run, message = load(code, "cmd")
    if run then
      answer(xpcall(run, debug.traceback))
    else
      answer(false, message)
    end
  end
  reaper.defer(loop)
end
loop()
"""
# The environment of REAPER. No sound: tests must never reach the real audio server
NO_SOUND = {
    "PULSE_SERVER": "unix:/nonexistent",
    "PIPEWIRE_REMOTE": "nonexistent",
    "PIPEWIRE_RUNTIME_DIR": "/nonexistent",
    "JACK_NO_START_SERVER": "1",
    "JACK_DEFAULT_SERVER": "nonexistent",
    "ALSA_CONFIG_PATH": "/dev/null",
}
PLUGIN_PATHS = ("VST_PATH", "VST3_PATH", "LV2_PATH", "CLAP_PATH", "LADSPA_PATH")
NOT_FROM_USER = ("WAYLAND_DISPLAY", "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME")

# Script errors that the panels caught and nobody saw, of all labs of this program. Report.end() in
# tests/common.py counts them
FAULTS = []
# All labs of this program
LABS = []


def read(path):
    with open(path) as f:
        return f.read()


def write(path, text):
    with open(path, "w") as f:
        f.write(text)


class Lab:
    """d: the display, ":120". dir: the resource folder. env: the environment of REAPER. p, x: the
    processes of REAPER and of Xvfb.
    over: [(copy in the lab's folder, real folder)] for a plug-in that needs its files there"""

    def __init__(
        self, display, size=(1920, 1080), ini=None, files=None, keep=False, sws=False, scale=None
    ):
        """ini: more keys for [reaper]. files: {path in the resource folder: source path or bytes},
        copied before the start (reaper-kb.ini, reaper-menu.ini, libSwell-user.colortheme ...).
        keep: the folder stays. sws: also load the SWS extension. scale: ui_scale of SWELL"""
        self.d = f":{display}"
        self.size = size
        self.keep = keep
        self.scale = scale or 1
        self.dir = tempfile.mkdtemp(prefix="reaperlab-")
        self.over = []
        self.x = self.p = None
        LABS.append(self)
        # also a lab that was only filled and never started leaves no folder behind
        if not keep:
            atexit.register(self.stop)
        os.makedirs(self.dir + "/novst")
        write(self.dir + "/reaper.ini", self._settings(ini or {}, scale))
        os.makedirs(self.dir + "/Scripts")
        write(self.dir + "/Scripts/__startup.lua", BRIDGE)
        if sws:
            os.makedirs(self.dir + "/UserPlugins")
            shutil.copy(SWS, self.dir + "/UserPlugins/")
        for rel, source in (files or {}).items():
            self.put(rel, source)

    def _settings(self, ini, scale):
        """the text of reaper.ini"""
        no_plugins = self.dir + "/novst"
        width, height = self.size
        settings = {
            "audioconfig": 0,
            "linux_audio_mode": AUDIO_MODE,
            "loadlastproj": 19,
            "newprojdo": 0,
            "splash": 0,
            "undomaxmem": 0,
            "mixwnd_vis": 0,
            "mixwnd_dock": 1,
            "transport_vis": 1,
            "wnd_x": 0,
            "wnd_y": 0,
            "wnd_w": width,
            "wnd_h": height,
            "wnd_state": 0,
            "verchk": 0,
            "vstpath": no_plugins,
            "vstpath64": no_plugins,
            "lv2path_linux": no_plugins,
            "clap_path_linux-x86_64": no_plugins,
            **ini,
        }
        swell = f"[.swell]\nui_scale={scale}\nui_scale_auto=0\n\n" if scale else ""
        rows = "".join(f"{key}={value}\n" for key, value in settings.items())
        return f"{swell}[reaper]\n{rows}\n[verchk]\nlastt={int(time.time())}\n"

    def put(self, rel, source):
        """a file, a folder or bytes into the resource folder. Returns the path"""
        path = os.path.join(self.dir, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        if isinstance(source, bytes):
            with open(path, "wb") as f:
                f.write(source)
        elif os.path.isdir(source):
            shutil.copytree(source, path, dirs_exist_ok=True)
        else:
            shutil.copy(source, path)
        return path

    # ---------------- Start and end ----------------

    def start(self):
        self._start_screen()
        self.env = self._environment()
        self.p = subprocess.Popen(
            [
                *self.wall(),
                *self.mortal(),
                *[REAPER, "-newinst", "-cfgfile", self.dir + "/reaper.ini", "-nosplash"],
            ],
            cwd=self.dir,
            env=self.env,
            stdout=open(self.dir + "/log.txt", "w"),
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        self.lua("return 1", timeout=25)
        time.sleep(0.3)
        return self

    def _start_screen(self):
        socket = f"/tmp/.X11-unix/X{self.d[1:]}"
        if os.path.exists(socket):
            raise RuntimeError(f"display {self.d} is in use, pick another")
        width, height = self.size
        screen = ["-screen", "0", f"{width}x{height}x24"]
        self.x = subprocess.Popen(
            [*self.mortal("TERM"), "Xvfb", self.d, *screen, "-nolisten", "tcp"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        for _ in range(50):
            if os.path.exists(socket):
                break
            time.sleep(0.1)

    def _environment(self):
        """an own empty HOME: no scan of ~/.vst3 (yabridge would start Wine), and nothing is written
        to the real home"""
        for folder in ("home", "tmp"):
            os.makedirs(f"{self.dir}/{folder}", exist_ok=True)
        env = {name: value for name, value in os.environ.items() if name not in NOT_FROM_USER}
        env.update({name: self.dir + "/novst" for name in PLUGIN_PATHS})
        env.update(NO_SOUND)
        env.update(
            DISPLAY=self.d,
            RP_OUT=self.dir,
            REAPERTINO_FAULTS=self.dir + "/faults.txt",
            HOME=self.dir + "/home",
            TMPDIR=self.dir + "/tmp",
        )
        return env

    def mortal(self, sig="KILL"):
        """the begin of a command that ends with the program that started it, also when that is
        killed: else a REAPER goes on for hours without a display and takes a whole core"""
        if shutil.which("setpriv") and threading.current_thread() is threading.main_thread():
            return ["setpriv", "--pdeathsig", sig]
        return []

    def wall(self):
        """the begin of a command for which the real home folder is read-only, except the lab's own
        folder: some plug-ins ask the system for the home folder instead of looking at HOME, and
        write there"""
        if not shutil.which("bwrap"):
            return []
        home = os.path.realpath(os.path.expanduser("~"))
        own = os.path.realpath(self.dir)
        command = ["bwrap", "--dev-bind", "/", "/", "--ro-bind", home, home, "--bind", own, own]
        for copy, real_folder in self.over:
            command += ["--bind", copy, real_folder]
        return [*command, "--die-with-parent", "--"]

    @property
    def pid(self):
        """of REAPER itself, bwrap may stand before it"""
        pid = self.p.pid
        while read(f"/proc/{pid}/comm").strip() == "bwrap":
            children = read(f"/proc/{pid}/task/{pid}/children").split()
            if children:
                pid = int(children[0])
            else:
                time.sleep(0.05)
        return pid

    def faults(self):
        """collects the script errors in FAULTS"""
        path = self.dir + "/faults.txt"
        if os.path.exists(path):
            with open(path, errors="replace") as f:
                FAULTS.extend(f.read().splitlines())
            os.remove(path)

    def stop(self):
        for process in (self.p, self.x):
            if process and process.poll() is None:
                process.terminate()
                try:
                    process.wait(5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
        self.faults()
        if not self.keep and self.dir.startswith(tempfile.gettempdir() + "/reaperlab-"):
            shutil.rmtree(self.dir, ignore_errors=True)

    def __enter__(self):
        try:
            return self.start()
        except BaseException:
            self.stop()
            raise

    def __exit__(self, *_):
        self.stop()

    # ---------------- Working with it ----------------

    def lua(self, code, timeout=20):
        """runs Lua inside REAPER and returns the string that it returns. An error of Lua is raised
        here"""
        result = self.dir + "/res.txt"
        if os.path.exists(result):
            os.remove(result)
        write(self.dir + "/cmd.tmp", code)
        os.rename(self.dir + "/cmd.tmp", self.dir + "/cmd.lua")
        end = time.time() + timeout
        while time.time() < end:
            if os.path.exists(result):
                status, answer = read(result).split("\n", 1)
                if status != "OK":
                    raise RuntimeError(answer)
                return answer
            if self.p.poll() is not None:
                raise RuntimeError("REAPER ended: " + read(self.dir + "/log.txt")[-800:])
            time.sleep(0.05)
        raise TimeoutError(f"no answer from REAPER (a modal window open?) {self.windows()}")

    def xkey(self, *arguments):
        """see xkey.py"""
        command = [sys.executable, HERE + "/xkey.py", *arguments]
        return subprocess.run(command, env=self.env, capture_output=True, text=True).stdout.strip()

    def windows(self):
        return self.xkey("list")

    def keys(self, *chords):
        """key presses for the main window: "ctrl+m" """
        return self.xkey("focus:REAPER v7", *chords)

    def shot(self, path, crop=None, zoom=None):
        """a picture of the screen. crop: "WxH+X+Y". zoom: percent (nearest pixel)"""
        time.sleep(0.35)
        subprocess.run(["import", "-window", "root", path], env=self.env, check=True)
        changes = []
        if crop:
            changes += ["-crop", crop, "+repage"]
        if zoom:
            changes += ["-scale", f"{zoom}%"]
        if changes:
            subprocess.run(["magick", path, *changes, path], check=True)
        return path

    def install_theme(self, path):
        """a .ReaperThemeZip, or an unpacked X.ReaperTheme (its folder with the pictures is copied
        too when ui_img names it)"""
        copy = self.put("ColorThemes/" + os.path.basename(path), path)
        if path.endswith(".ReaperTheme"):
            with open(path, errors="replace") as f:
                names = [line.split("=", 1)[1].strip() for line in f if line.startswith("ui_img=")]
            for name in names:
                pictures = os.path.join(os.path.dirname(path), name)
                if os.path.isdir(pictures):
                    self.put("ColorThemes/" + name, pictures)
        self.lua(f"reaper.OpenColorThemeFile([[{copy}]]); reaper.ThemeLayout_RefreshAll()")
        time.sleep(1)
        return self.lua("return reaper.GetLastColorThemeFile()")

    def scene(self, mixer=True):
        """makes the demo project of scene.lua"""
        result = self.lua(read(HERE + "/scene.lua"))
        if not mixer:
            self.lua(
                f"if reaper.GetToggleCommandState({SHOW_MIXER})==1 then "
                f"reaper.Main_OnCommand({SHOW_MIXER},0) end"
            )
        self.close_about()
        time.sleep(0.4)
        return result

    def close_about(self):
        """waits for the evaluation notice of the fresh test profile and presses its button"""
        button = f"{round(488 * self.scale)},{round(395 * self.scale)}"
        for _ in range(30):
            if "About REAPER" not in self.windows():
                return True
            self.xkey("focus:About REAPER", "click:" + button)
            time.sleep(0.3)
        return False
