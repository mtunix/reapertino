#!/usr/bin/env python3
"""Smoke test for any system.

  python3 ci/smoke.py FOLDER [variant]      FOLDER comes from ci/get_reaper.py

Installs the theme into a fresh resource folder, starts the real REAPER with it, opens every panel,
looks for errors of the scripts, takes pictures (FOLDER/shots), and uninstalls again. Then it starts
REAPER once more with nothing but the theme, as people have it from ReaPack. The tests in tests/ go
much further, but they need Linux.

What is different on macOS, Windows and Linux is in ci/desktop.py.
"""

import array
import glob
import math
import os
import re
import shutil
import subprocess
import sys
import time
import unicodedata
import wave

import desktop

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import install  # noqa: E402
from installer.names import VARIANTS  # noqa: E402

OUT = os.path.abspath(sys.argv[1])
VARIANT = sys.argv[2] if len(sys.argv) > 2 else "dark13"
NAME = VARIANTS[VARIANT]
PROGRAM = {
    "linux": OUT + "/reaper/reaper",
    "darwin": OUT + "/reaper/REAPER.app/Contents/MacOS/REAPER",
    "win32": OUT + "/reaper/reaper.exe",
}[sys.platform]
# a space in the name, as in "Application Support"
RESOURCE = f"{OUT}/resource {VARIANT}"
SHOTS = OUT + "/shots"
# the names of the pictures begin with it; ci/drive.py has more to say here
PICTURE = f"{sys.platform}-{VARIANT}"
LOG = OUT + "/log.txt"
# Our scripts write their errors here instead of showing them
FAULTS = RESOURCE + "/faults.txt"
LOOP_LIST = RESOURCE + "/Data/ReaPertino/loops.txt"

SETTINGS = b"""[REAPER]
loadlastproj=19
newprojdo=0
splash=0
verchk=0
wnd_x=0
wnd_y=0
wnd_w=1600
wnd_h=1000
wnd_state=0
mixwnd_vis=1
mixwnd_dock=1
dockheight=300
"""
# The machines at GitHub have no sound card, and without one REAPER does not play and shows an error.
# This is "Dummy Audio"
if sys.platform == "win32":
    SETTINGS += b"\n[audioconfig]\nmode=4\n"
elif sys.platform == "linux":
    SETTINGS += b"linux_audio_mode=2\n"

ACTION_SHOW_MIXER = 40078

# name of the picture -> command that opens the panel
PANELS = {
    "library": "_RSREAPERTINO_LIBRARY",
    "loops": "_RSREAPERTINO_LOOPS",
    "smart": "_RSREAPERTINO_SMART",
    "steps": "_RSREAPERTINO_STEPS",
    "flex": "_RSREAPERTINO_FLEX",
    "live": "_RSREAPERTINO_LIVE_LOOPS",
    "lists": "_RSREAPERTINO_LISTS",
    "transform": "_RSREAPERTINO_TRANSFORM",
    "newtracks": "_RSREAPERTINO_NEW_TRACKS",
}
# These are windows of their own, the same command closes them again
WINDOWS = ("transform", "newtracks")
# the same for those that begin with a selected audio region, see check_audio_panels()
AUDIO_PANELS = {
    "pitch": "_RSREAPERTINO_FLEX",
    "sampler": "_RSREAPERTINO_SAMPLER_TRACK",
    "drums": "_RSREAPERTINO_DRUM_REPLACE",
}

# ---------------- Results ----------------

passed = []
failed = []


def check(what, good, info=""):
    """info: shown when it is not good"""
    if good:
        passed.append(what)
        print("  ok  ", what, flush=True)
    else:
        failed.append(what)
        print("  FAIL", what, str(info)[:1500], flush=True)


def write(path, content):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(content)


def read(path):
    """b"" when there is no such file"""
    try:
        with open(path, "rb") as f:
            return f.read()
    except OSError:
        return b""


def read_text(path):
    return read(path).decode("utf-8", "replace")


# ---------------- REAPER ----------------


def bridge():
    """the script of lab/lab.py that runs our Lua code inside REAPER"""
    with open(ROOT + "/lab/lab.py", encoding="utf-8") as f:
        script = re.search(r'BRIDGE = r"""(.*?)"""', f.read(), re.S)[1]
    # on Windows a file cannot get the name of another one
    return script.replace("os.rename(", 'os.remove(out.."/res.txt") os.rename(')


class Reaper:
    def start(self):
        self.process = subprocess.Popen(
            [PROGRAM, "-newinst", "-cfgfile", os.path.join(RESOURCE, "reaper.ini"), "-nosplash"],
            cwd=RESOURCE,
            env=dict(os.environ, RP_OUT=RESOURCE, REAPERTINO_FAULTS=FAULTS),
            stdout=open(LOG, "ab"),
            stderr=subprocess.STDOUT,
        )

    def lua(self, code, timeout=40, first=False):
        """runs Lua code inside REAPER and returns what it returns.
        first: REAPER has just been started, and may ask something before it does anything"""
        result = RESOURCE + "/res.txt"
        if os.path.exists(result):
            os.remove(result)
        write(RESOURCE + "/cmd.tmp", code.encode())
        os.replace(RESOURCE + "/cmd.tmp", RESOURCE + "/cmd.lua")
        next_look = time.time() + 5
        end = time.time() + timeout
        while time.time() < end:
            if os.path.exists(result):
                time.sleep(0.05)
                status, _, answer = read_text(result).replace("\r", "").partition("\n")
                if status != "OK":
                    raise RuntimeError(answer)
                return answer
            if self.process.poll() is not None:
                exit_code = self.process.returncode
                raise RuntimeError(f"REAPER has ended ({exit_code}): {read_text(LOG)[-1500:]}")
            if first and time.time() > next_look:
                next_look = time.time() + 3
                if desktop.answer_no():
                    print("  answered No to a question of REAPER", flush=True)
            time.sleep(0.05)
        raise TimeoutError("no answer from REAPER")

    def command(self, name):
        self.lua(f'reaper.Main_OnCommand(reaper.NamedCommandLookup("{name}"),0) return 1')

    def stop(self):
        if self.process.poll() is not None:
            return
        self.process.terminate()
        try:
            self.process.wait(10)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait()


def shot(name):
    os.makedirs(SHOTS, exist_ok=True)
    try:
        desktop.take_picture(f"{SHOTS}/{PICTURE}-{name}.png")
    except Exception as e:
        print("  no picture:", name, e)


# ---------------- The parts of the test ----------------


def installer(*arguments, root=ROOT):
    """root: the folder of the ReaPertino whose installer runs"""
    return subprocess.run(
        [sys.executable, "-B", root + "/install.py", *arguments, "--resource", RESOURCE],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def make_resource_folder():
    """returns {path: content} of what stands in it before the installation"""
    shutil.rmtree(RESOURCE, ignore_errors=True)
    write(RESOURCE + "/reaper.ini", SETTINGS)
    write(RESOURCE + "/Scripts/__startup.lua", bridge().encode())
    for path in glob.glob(OUT + "/reaper_sws*"):
        write(RESOURCE + "/UserPlugins/" + os.path.basename(path), read(path))
    files = {}
    for folder, _, names in os.walk(RESOURCE):
        for name in names:
            path = os.path.join(folder, name)
            files[os.path.relpath(path, RESOURCE)] = read(path)
    return files


def make_loops():
    """a folder with loops for the search of the Loop Browser; odd names on purpose"""
    rate = 44100
    folder = OUT + "/my loops"
    sound = array.array("h")
    for i in range(2 * rate):
        # one stroke in each half second
        fading = math.exp(-(i % (rate // 2)) / 2000)
        sound.append(int(9000 * fading * math.sin(i * 0.2)))
    for name in (
        "Drum Beat 120bpm.wav",
        "sub folder/Bass Line 120bpm Am.wav",
        "sub folder/it's ümlaut 120bpm.wav",
    ):
        path = f"{folder}/{name}"
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with wave.open(path, "wb") as f:
            f.setparams((1, 2, rate, 0, "NONE", ""))
            f.writeframes(sound.tobytes())
    write(RESOURCE + "/Data/ReaPertino/folders.txt", (folder + "\n").encode())


def check_start(reaper):
    version = reaper.lua('return reaper.GetAppVersion().." "..reaper.GetOS()', 120, first=True)
    check("REAPER starts and runs scripts", version, version)
    print("      ", version)
    time.sleep(6)
    shot("start")
    result = installer("install", "--variant", VARIANT)
    check(
        "the installer sees that REAPER is running",
        result.returncode == 2 and "running" in result.stderr,
        result.stdout + result.stderr,
    )
    theme = reaper.lua("return reaper.GetLastColorThemeFile()")
    check("the theme is loaded", NAME in theme, theme)
    sws = reaper.lua('return reaper.CF_GetSWSVersion and reaper.CF_GetSWSVersion("") or ""')
    check("SWS is there", sws)


def check_commands(reaper):
    keymap = read(f"{ROOT}/dist/KeyMaps/{NAME}.ReaperKeyMap").decode()
    names = re.findall(r"^SCR \d+ \d+ (RSREAPERTINO_\S+)", keymap, re.M)
    unknown = reaper.lua(
        f"""
        local unknown = ""
        for name in ("{" ".join(names)}"):gmatch("%S+") do
          if reaper.NamedCommandLookup("_" .. name) == 0 then
            unknown = unknown .. name .. " "
          end
        end
        return unknown
        """
    )
    check(f"all {len(names)} commands are known", len(names) > 200 and not unknown, unknown)


def print_fonts_and_key_names(reaper):
    """these are different on each system; ci/report.py shows them on the page of the run"""
    fonts = reaper.lua(
        """
        gfx.init("font test", 60, 60)
        local result = ""
        for _, name in ipairs({ "Inter Medium", "Inter", "Noto Mono" }) do
          gfx.setfont(1, name, 14)
          local _, font = gfx.getfont()
          local width = gfx.measurestr("Hamburgefonts")
          result = result .. name .. " -> " .. tostring(font) .. " (" .. width .. ")  "
        end
        gfx.quit()
        return result
        """
    )
    print("       fonts:", fonts)
    key_names = reaper.lua(
        """
        local result = {}
        for _, command in ipairs({
          "_RSREAPERTINO_SELECT_ALL", "_RSREAPERTINO_NEW_AUDIO", "43487", "40175", "41051", "40078",
          "_RSREAPERTINO_PLAY", "_RSREAPERTINO_ZOOM_SAVE_3",
        }) do
          local id = tonumber(command) or reaper.NamedCommandLookup(command)
          for n = 0, reaper.CountActionShortcuts(0, id) - 1 do
            local _, key = reaper.GetActionShortcutDesc(0, id, n)
            result[#result + 1] = key
          end
        end
        return table.concat(result, "  ")
        """
    )
    print("       names of keys:", key_names)
    if sys.platform == "win32":
        face = reaper.lua(
            """
            gfx.init("font test", 60, 60)
            local folder = reaper.GetResourcePath() .. "/Scripts/ReaPertino/"
            local face = dofile(folder .. "reapertino_ui.lua").face()
            gfx.quit()
            return face
            """
        )
        check("the panels know the Inter of REAPER", face == "Inter Medium", face)


def make_demo_project(reaper, picture="tracks"):
    try:
        with open(ROOT + "/lab/scene.lua", encoding="utf-8") as f:
            reaper.lua(f.read(), 60)
        count = reaper.lua("return reaper.CountTracks(0)")
        check("the demo project is made", count == "12", count)
    except RuntimeError as e:
        check("the demo project is made", False, e)
    time.sleep(1)
    desktop.close_notices()
    time.sleep(1)
    shot(picture)


def check_panels(reaper):
    for name, command in PANELS.items():
        reaper.command(command)
        time.sleep(4)
        shot(name)
        check_faults(f"panel {name}")
        if name == "loops":
            check_loops()
        if name in WINDOWS:
            reaper.command(command)


def check_faults(what):
    """did a script write an error since the last look?"""
    faults = read_text(FAULTS)
    check(f"{what}: no error", not faults, faults)
    if faults:
        os.remove(FAULTS)


def check_loops():
    end = time.time() + 25
    while time.time() < end and "ümlaut" not in read_text(LOOP_LIST):
        time.sleep(0.5)
    loops = read_text(LOOP_LIST)
    found = [name for name in ("Drum Beat", "Bass Line", "ümlaut") if name in loops]
    check(
        "the search finds the three loops, their kind, tempo and key",
        len(found) == 3 and "\tdrums\t120\t" in loops and "\tbass\t120\t" in loops,
        loops or "no list",
    )
    shot("loops")


def add_audio_track(reaper):
    """a new last track with one of our loops as a region of 2 seconds. Both are selected"""
    reaper.lua(
        f"""
        reaper.InsertTrackAtIndex(reaper.CountTracks(0), false)
        local track = reaper.GetTrack(0, reaper.CountTracks(0) - 1)
        reaper.SetOnlyTrackSelected(track)
        local region = reaper.AddMediaItemToTrack(track)
        local sound = reaper.PCM_Source_CreateFromFile([=[{OUT}/my loops/Drum Beat 120bpm.wav]=])
        reaper.SetMediaItemTake_Source(reaper.AddTakeToMediaItem(region), sound)
        reaper.SetMediaItemLength(region, 2, false)
        reaper.SelectAllMediaItems(0, false)
        reaper.SetMediaItemSelected(region, true)
        reaper.UpdateArrange()
        return 1
        """
    )


def remove_last_track(reaper):
    """and selects the audio region of the demo project, so that every panel has something to show"""
    reaper.lua(
        """
        reaper.DeleteTrack(reaper.GetTrack(0, reaper.CountTracks(0) - 1))
        local track = reaper.GetTrack(0, reaper.CountTracks(0) - 1)
        reaper.SetOnlyTrackSelected(track)
        reaper.SelectAllMediaItems(0, false)
        reaper.SetMediaItemSelected(reaper.GetTrackMediaItem(track, 0), true)
        reaper.UpdateArrange()
        return 1
        """
    )


def check_audio_panels(reaper):
    """Flex Pitch, Convert to New Sampler Track, Replace or Double Drum Track"""
    add_audio_track(reaper)
    flex_side = 'reaper.SetExtState("ReaPertino", "flex_mode", "{}", false) return 1'
    reaper.lua(flex_side.format("pitch"))
    for name, command in AUDIO_PANELS.items():
        reaper.command(command)
        time.sleep(4)
        shot(name)
        check_faults(f"panel {name}")
        reaper.command(command)
        time.sleep(1)
    reaper.lua(flex_side.format("time"))
    remove_last_track(reaper)


def check_effects(reaper):
    """REAPER compiles an effect when it is added. One with a mistake has only the parameters Bypass,
    Wet and Delta"""
    files = [name for name in sorted(os.listdir(ROOT + "/effects")) if name.endswith(".jsfx")]
    bad = reaper.lua(
        f"""
        reaper.InsertTrackAtIndex(reaper.CountTracks(0), false)
        local track = reaper.GetTrack(0, reaper.CountTracks(0) - 1)
        local bad = ""
        for name in ("{" ".join(files)}"):gmatch("%S+") do
          local fx = reaper.TrackFX_AddByName(track, "JS:ReaPertino/" .. name, false, -1)
          if fx < 0 or reaper.TrackFX_GetNumParams(track, fx) <= 3 then
            bad = bad .. name .. " "
          end
        end
        return bad
        """
    )
    check(f"REAPER knows our {len(files)} effects", files and not bad, bad)
    check_faults("effects")
    remove_last_track(reaper)


def check_bounce(reaper):
    """Bounce Regions in Place: the window opens, and the file is made, with umlauts in its name"""
    command = "_RSREAPERTINO_BOUNCE_REGIONS"
    folder = OUT + "/bounced"
    # of the run before: CI does this once for each look
    shutil.rmtree(folder, ignore_errors=True)
    reaper.lua(
        f"""
        local folder = [=[{folder.replace(chr(92), "/")}]=]
        reaper.GetSetProjectInfo_String(0, "RECORD_PATH", folder, true)
        return 1
        """
    )
    add_audio_track(reaper)
    reaper.command(command)
    time.sleep(3)
    shot("bounce")
    check_faults("the window Bounce Regions in Place")
    reaper.command(command)
    time.sleep(2)

    answer = reaper.lua(
        """
        local folder = reaper.GetResourcePath() .. "/Scripts/ReaPertino/"
        local Bounce = dofile(folder .. "reapertino_bounce.lua")
        local tracks = reaper.CountTracks(0)
        local ok, why = Bounce.go(Bounce.normal(), "Bounce ümlaut")
        local region = reaper.GetSelectedMediaItem(0, 0)
        local sound = reaper.GetMediaItemTake_Source(reaper.GetActiveTake(region))
        return table.concat({
          tostring(ok) .. tostring(why or Bounce.raw),
          reaper.CountTracks(0) - tracks,
          ("%.2f"):format(reaper.GetMediaSourceLength(sound)),
          reaper.GetMediaSourceFileName(sound, ""),
        }, "|")
        """,
        90,
    )
    check(
        "Bounce Regions in Place makes the file",
        answer.startswith("truenil|1|2.0") and answer.endswith("Bounce ümlaut.wav"),
        answer,
    )
    path = answer.split("|")[-1]
    content = read(path)
    # behind the word "fmt " the number of bits stands at 22
    settings = content.find(b"fmt ")
    check(
        "... it is a WAV file with 24 bits",
        content[:4] == b"RIFF"
        and settings > 0
        and content[settings + 22 : settings + 24] == b"\x18\0",
        (path, content[:64]),
    )
    # macOS may write the umlaut as two characters
    sounds = [
        unicodedata.normalize("NFC", os.path.basename(file))
        for file in glob.glob(folder + "/*")
        if file.lower().endswith(".wav")
    ]
    check("... and nothing else is left in the folder", sounds == ["Bounce ümlaut.wav"], sounds)
    reaper.lua(
        """
        reaper.Undo_DoUndo2(0)
        return 1
        """
    )
    remove_last_track(reaper)


def check_playing(reaper):
    for command in ("_RSREAPERTINO_PLAY", "_RSREAPERTINO_STOP"):
        reaper.command(command)
        time.sleep(1.5)
    reaper.command("_RSREAPERTINO_STOP")


def check_keys(reaper):
    """do the keys of the theme arrive? X shows and hides the mixer, Command+A selects all regions,
    Control+M (Mac) mutes them"""
    if sys.platform == "linux" and not shutil.which("xdotool"):
        print("       keys: not without xdotool")
        return
    focus = "reaper.SetCursorContext(1,nil) "
    mixer = f"{focus} return reaper.GetToggleCommandState({ACTION_SHOW_MIXER})"
    before = reaper.lua(mixer)
    desktop.press("x")
    after = reaper.lua(mixer)
    check("key X shows and hides the mixer", before != after, (before, after))
    desktop.press("x")

    reaper.lua(f"reaper.SelectAllMediaItems(0,false) {focus} return 1")
    desktop.press("a", cmd=True)
    counts = reaper.lua('return reaper.CountSelectedMediaItems(0).."/"..reaper.CountMediaItems(0)')
    selected, regions = counts.split("/")
    check("Command+A selects all regions", selected == regions != "0", counts)

    if sys.platform == "win32":
        return
    muted = 'return reaper.GetMediaItemInfo_Value(reaper.GetMediaItem(0,0),"B_MUTE")'
    before = reaper.lua(muted)
    reaper.lua(focus + "return 1")
    desktop.press("m", ctrl=True)
    after = reaper.lua(muted)
    check("Control+M mutes regions", before != after, (before, after))
    desktop.press("m", ctrl=True)


def check_everything(reaper):
    check_start(reaper)
    check_commands(reaper)
    print_fonts_and_key_names(reaper)
    make_demo_project(reaper)
    check_audio_panels(reaper)
    check_panels(reaper)
    check_effects(reaper)
    check_bounce(reaper)
    check_playing(reaper)
    desktop.close_notices()
    check_keys(reaper)
    check("still running at the end", reaper.lua("return 1") == "1")


def check_theme_only(reaper):
    """the theme file from ReaPack, with the settings that REAPER has by itself"""
    path = f"{RESOURCE}/ColorThemes/{NAME}.ReaperThemeZip"
    write(path, install.source(f"dist/ColorThemes/{NAME}.ReaperThemeZip", alone=True))
    reaper.lua("return 1", 120, first=True)
    reaper.lua(f"reaper.OpenColorThemeFile([[{path}]]) return 1")
    time.sleep(2)
    theme = reaper.lua("return reaper.GetLastColorThemeFile()")
    check("the theme alone is loaded", NAME in theme, theme)
    make_demo_project(reaper, "theme-only")


def with_running_reaper(steps):
    """steps: a function that gets the Reaper"""
    reaper = Reaper()
    reaper.start()
    try:
        steps(reaper)
    except (RuntimeError, TimeoutError) as e:
        shot("error")
        check(
            "REAPER answers",
            False,
            f"{e}\nwindows: {desktop.open_windows()}\nlog: {read_text(LOG)[-1200:]}",
        )
    finally:
        reaper.stop()


def check_uninstall(before):
    """before: what make_resource_folder() returned"""
    result = installer("uninstall")
    check("uninstall", result.returncode == 0, result.stdout + result.stderr)
    changed = [
        name
        for name, content in before.items()
        if name != "reaper.ini" and read(os.path.join(RESOURCE, name)) != content
    ]
    check("the own files are back", not changed, changed)
    ours = re.compile(r"ReaPertino(Dark|Classic)|Scripts.ReaPertino|reapertino_")
    left = [
        path
        for path in glob.glob(RESOURCE + "/**", recursive=True)
        if ours.search(path) and "Backups" not in path
    ]
    check("nothing of the theme is left", not left, left[:8])


def main():
    before = make_resource_folder()
    result = installer("install", "--variant", VARIANT)
    check("install", result.returncode == 0, result.stdout + result.stderr)
    print("      " + result.stdout.strip().replace("\n", "\n      ")[:2500])
    make_loops()
    desktop.enlarge_screen()
    with_running_reaper(check_everything)
    check_uninstall(before)
    make_resource_folder()
    with_running_reaper(check_theme_only)
    summary = f"smoke test {sys.platform} {VARIANT}: {len(passed)} ok, {len(failed)} failed"
    if failed:
        summary += ": " + ", ".join(failed)
    print(summary)
    return bool(failed)


if __name__ == "__main__":
    sys.exit(main())
