#!/usr/bin/env python3
"""The test drive before a release: uses REAPER with a real mouse and real keys, on any system.

  python3 ci/drive.py FOLDER VARIANT [--before ZIP] [--name NAME]

FOLDER comes from ci/get_reaper.py. ZIP is a released reapertino-v*.zip: it is installed first, makes
a project, and is then updated to this version. NAME stands in the names of the pictures.

ci/smoke.py asks whether everything starts. This one clicks buttons, drags faders and regions, types,
saves and opens again, and asks REAPER after each step what has changed. It knows no positions: REAPER
says itself what is where (GetThingFromPoint), in each look, version and system.

A machine does not see that something looks wrong. So there is a picture of each step, and
FOLDER/shots/NAME.md says what has to be seen on it: docs/development/release-test.md.
"""

import argparse
import contextlib
import os
import shutil
import sys
import time
import zipfile

import desktop
import smoke
from smoke import check

NUMBER_OF_TRACKS = 12
AUDIO_TRACK = 12  # "Lead Vocal" of lab/scene.lua, its region is the only one with audio
STACK = 4  # "Drum Stack" of lab/scene.lua, with three tracks in it
# the search field of the Library, from the top of the first track. No thing of REAPER, so its place
# has to be known
SEARCH_FIELD = {"dark13": -22, "classic": 92}
# how often everything is looked at when a window of Windows opens meanwhile
LOOKS = 3
PROJECT = smoke.OUT + "/test drive.rpp"

# (command behind the key, the key in each look, the track whose first region is selected, what has
# to be seen)
KEYS_OF_PANELS = (
    (
        "LIVE_LOOPS",
        {"dark13": ("l", {"alt": True}), "classic": ("b", {"alt": True})},
        1,
        "Live Loops at the bottom: a row of empty cells for each track, scenes below",
    ),
    (
        "FLEX",
        {"dark13": ("f", {}), "classic": ("f", {"cmd": True})},
        AUDIO_TRACK,
        "Flex at the bottom with the waveform of Lead Vocal, the settings at its left",
    ),
    (
        "TRANSFORM",
        {"dark13": ("9", {"cmd": True}), "classic": ("9", {"cmd": True})},
        1,
        "the window MIDI Transform with conditions, operations and three buttons, nothing cut off",
    ),
)

# {name of the thing: box} of all that REAPER knows on the screen. A name is "3 tcp.mute": the number
# of the track (0: none, -1: Stereo Out), and what it is
FIND_THINGS = """
local boxes, names = {}, {}
local left, top, right, bottom = %d, %d, %d, %d
for y = top, bottom, 3 do
  for x = left, right, 4 do
    local track, what = reaper.GetThingFromPoint(x, y)
    if what ~= "" then
      local number = track and reaper.GetMediaTrackInfo_Value(track, "IP_TRACKNUMBER") or 0
      local name = math.floor(number) .. " " .. what
      local box = boxes[name]
      if box then
        box[1], box[3], box[4] = math.min(box[1], x), math.max(box[3], x), y
      else
        boxes[name] = { x, y, x, y }
        names[#names + 1] = name
      end
    end
  end
end
for i, name in ipairs(names) do
  names[i] = name .. "\\t" .. table.concat(boxes[name], "\\t")
end
return table.concat(names, "\\n")
"""

# what must be the same after saving and opening
READ_PROJECT = """
local lines = {}
for i = 0, reaper.CountTracks(0) - 1 do
  local track = reaper.GetTrack(0, i)
  local _, name = reaper.GetTrackName(track)
  local line = { name }
  for _, key in ipairs({ "B_MUTE", "I_SOLO", "I_RECARM", "D_VOL", "D_PAN", "I_FOLDERDEPTH" }) do
    line[#line + 1] = ("%.4f"):format(reaper.GetMediaTrackInfo_Value(track, key))
  end
  line[#line + 1] = "effects " .. reaper.TrackFX_GetCount(track)
  for n = 0, reaper.CountTrackMediaItems(track) - 1 do
    local region = reaper.GetTrackMediaItem(track, n)
    line[#line + 1] = ("%.3f+%.3f"):format(
      reaper.GetMediaItemInfo_Value(region, "D_POSITION"),
      reaper.GetMediaItemInfo_Value(region, "D_LENGTH")
    )
  end
  lines[#lines + 1] = table.concat(line, " ")
end
return table.concat(lines, "\\n")
"""


class Drive:
    def __init__(self, name):
        self.name = name
        self.reaper = smoke.Reaper()
        self.mouse = desktop.Mouse()
        self.things = {}
        self.must_look = False  # the places in things can be wrong
        self.pictures = []
        self.last_windows = ""  # what was open when something went wrong

    @contextlib.contextmanager
    def running(self):
        """with drive.running(): REAPER runs. When something goes wrong in there, a picture is taken
        before REAPER ends"""
        self.reaper.start()
        try:
            yield
        except (RuntimeError, LookupError, TimeoutError):
            smoke.shot("error")
            self.last_windows = desktop.open_windows()
            raise
        finally:
            self.reaper.stop()

    # ---------------- Looking ----------------

    def track(self, number, key):
        """a value of a track, as REAPER calls it"""
        code = f'return reaper.GetMediaTrackInfo_Value(reaper.GetTrack(0,{number - 1}),"{key}")'
        return float(self.reaper.lua(code))

    def number(self, code):
        return float(self.reaper.lua("return " + code))

    def project(self):
        return self.reaper.lua(READ_PROJECT)

    def shot(self, name, to_see):
        """to_see: what a person or an agent has to find on the picture"""
        desktop.uncover_reaper()
        name = f"{len(self.pictures) + 1:02}-{name}"
        smoke.shot(name)
        self.pictures.append((name, to_see))

    def write_list_of_pictures(self):
        os.makedirs(smoke.SHOTS, exist_ok=True)
        with open(f"{smoke.SHOTS}/{self.name}.md", "w", encoding="utf-8") as f:
            for name, to_see in self.pictures:
                f.write(f"- `{smoke.PICTURE}-{name}.png`: {to_see}\n")

    # ---------------- The screen ----------------

    def calibrate(self):
        """REAPER counts from the bottom on a Mac, and a screen can be scaled: move the mouse to two
        places and ask REAPER where it is"""
        seen = []
        for place in ((300, 300), (900, 700)):
            self.mouse.move(*place)
            time.sleep(0.3)
            x, y = self.reaper.lua('local x,y=reaper.GetMousePosition() return x.." "..y').split()
            seen.append((float(x), float(y)))
        (x1, y1), (x2, y2) = seen
        good = x2 != x1 and y2 != y1
        check("the mouse of the test arrives in REAPER", good, seen)
        if not good:
            raise RuntimeError("no mouse")
        self.scale = ((x2 - x1) / 600, (y2 - y1) / 400)
        self.origin = (x1 - 300 * self.scale[0], y1 - 300 * self.scale[1])

    def to_reaper(self, x, y):
        return self.origin[0] + x * self.scale[0], self.origin[1] + y * self.scale[1]

    def to_screen(self, x, y):
        return (x - self.origin[0]) / self.scale[0], (y - self.origin[1]) / self.scale[1]

    def look(self):
        """finds everything on the screen anew. That takes seconds, and what a window covers in the
        meantime is missing: then once more"""
        for _ in range(LOOKS):
            if desktop.WINDOWS:
                desktop.close_notices()
            is_free = desktop.uncover_reaper()
            self.find_things()
            if is_free and not desktop.reaper_is_covered():
                break
            print("  something covered REAPER while looking, once more", flush=True)
        self.must_look = False

    def find_things(self):
        x1, y1 = self.to_reaper(0, 0)
        x2, y2 = self.to_reaper(1910, 1070)
        corners = (min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2))
        self.things = {}
        found = self.reaper.lua(FIND_THINGS % corners, 90)
        if not found:
            raise LookupError("REAPER finds nothing of itself on the screen: is it covered?")
        for line in found.split("\n"):
            name, *box = line.split("\t")
            left, top = self.to_screen(float(box[0]), float(box[1]))
            right, bottom = self.to_screen(float(box[2]), float(box[3]))
            self.things[name] = (left, min(top, bottom), right, max(top, bottom))

    def box(self, name):
        if name not in self.things:
            raise LookupError(name + " is not on the screen")
        return self.things[name]

    def middle(self, name):
        left, top, right, bottom = self.box(name)
        return (left + right) / 2, (top + bottom) / 2

    def click(self, name, **how):
        self.mouse.click(*self.middle(name), **how)

    def region(self, track, number):
        """the middle of a region on the screen. The arrange view is wide open: its first pixel is
        the start of what is seen"""
        left, top, right, bottom = self.box(f"{track} arrange")
        start, end = self.reaper.lua(
            "local a,b=reaper.GetSet_ArrangeView2(0,false,0,0) return a..' '..b"
        ).split()
        region = f"reaper.GetTrackMediaItem(reaper.GetTrack(0,{track - 1}),{number})"
        position = self.number(f'reaper.GetMediaItemInfo_Value({region},"D_POSITION")')
        zoom = self.number("reaper.GetHZoomLevel()")
        return left + (position - float(start) + 1) * zoom, (top + bottom) / 2 + 6


# ---------------- The steps ----------------


def attempt(step, drive):
    """one step that fails does not end the drive, and the next one looks anew: it shall not fail for
    the same reason"""
    print(step.__name__.replace("_", " "), flush=True)
    try:
        if drive.must_look:
            drive.look()
        step(drive)
    except (RuntimeError, LookupError, TimeoutError) as e:
        drive.must_look = True
        smoke.shot("error-" + step.__name__)
        check(step.__name__.replace("_", " "), False, f"{e}\n{desktop.open_windows()}")
    faults = smoke.read_text(smoke.FAULTS)
    if faults:
        os.remove(smoke.FAULTS)
        check(step.__name__.replace("_", " ") + ": no error of a script", False, faults)


def track_headers(drive):
    """Mute, Solo, Record Enable, the volume and the name of track 1"""
    for what, key in (("mute", "B_MUTE"), ("solo", "I_SOLO"), ("recarm", "I_RECARM")):
        before = drive.track(1, key)
        drive.click(f"1 tcp.{what}")
        on = drive.track(1, key)
        if what == "solo":
            drive.shot("solo", "track 1 is solo: its S is yellow, the other tracks are dimmed")
        drive.click(f"1 tcp.{what}")
        after = drive.track(1, key)
        check(f"track header: {what} on and off", before == after != on, (before, on, after))
    before = drive.track(1, "D_VOL")
    x, y = drive.middle("1 tcp.volume")
    drive.mouse.drag(x + 10, y, x - 25, y)
    after = drive.track(1, "D_VOL")
    check("track header: the volume goes down", after < before, (before, after))
    drive.click("5 tcp.label")
    check("track header: a click selects the track", drive.track(5, "I_SELECTED") == 1)


def mixer(drive):
    before = drive.track(2, "B_MUTE")
    drive.click("2 mcp.mute")
    on = drive.track(2, "B_MUTE")
    drive.click("2 mcp.mute")
    check("mixer: mute on and off", before == drive.track(2, "B_MUTE") != on, (before, on))
    before = drive.track(3, "D_VOL")
    x, y = drive.middle("3 mcp.volume")
    for start in (y, y - 15, y + 15):  # the handle is somewhere near the middle
        drive.mouse.drag(x, start, x, start + 25)
        if drive.track(3, "D_VOL") != before:
            break
    after = drive.track(3, "D_VOL")
    check("mixer: the fader goes down", after < before, (before, after))


def track_stack(drive):
    """the arrow of the stack in the mixer (#13), and the one in the track header"""
    shown = f"{STACK + 1} mcp"
    drive.click(f"{STACK} mcp.folder")
    drive.look()
    drive.shot("stack-closed", "the mixer without the tracks Kick In, Snare Top and Overheads")
    closed = shown not in drive.things
    drive.click(f"{STACK} mcp.folder")
    drive.look()
    check("mixer: the arrow closes and opens the track stack", closed and shown in drive.things)
    # REAPER first makes the tracks small, the second click closes the stack, the third opens it
    seen = []
    for _ in range(3):
        drive.click(f"{STACK} tcp.foldercomp")
        drive.look()
        box = drive.things.get(f"{STACK + 1} tcp")
        seen.append(round(box[3] - box[1]) if box else 0)
    small, closed, opened = seen
    check("track header: the arrow closes and opens it", closed == 0 < small < opened, seen)


def control_bar(drive):
    before = drive.number("reaper.GetSetRepeat(-1)")
    drive.click("0 trans.repeat")
    on = drive.number("reaper.GetSetRepeat(-1)")
    drive.click("0 trans.repeat")
    after = drive.number("reaper.GetSetRepeat(-1)")
    check("control bar: the cycle button", before == after != on, (before, on, after))


def regions(drive):
    """selects, moves, deletes a region; each time one Undo brings the project back"""
    selected = "reaper.GetMediaItemInfo_Value(reaper.GetTrackMediaItem(reaper.GetTrack(0,0),0),"
    drive.reaper.lua("reaper.SelectAllMediaItems(0,false) reaper.UpdateArrange() return 1")
    x, y = drive.region(1, 0)
    drive.mouse.click(x, y)
    check("region: a click selects it", drive.number(selected + '"B_UISEL")') == 1)

    before = drive.project()
    drive.mouse.drag(x, y, x + 150, y)
    moved = drive.project()
    check("region: the mouse moves it", moved != before)
    drive.shot("region-moved", "the first region of track 1 stands further right, selected")
    desktop.press("z", cmd=True)
    check("region: Undo moves it back", drive.project() == before, drive.project())

    drive.mouse.click(*drive.region(1, 0))
    desktop.press("backspace")
    fewer = drive.project()
    check("region: Delete removes one region", len(before) > len(fewer), fewer)
    desktop.press("z", cmd=True)
    check("region: Undo brings it back", drive.project() == before, drive.project())


def context_menu(drive):
    selected = "reaper.CountSelectedMediaItems(0)"
    drive.reaper.lua("reaper.SelectAllMediaItems(0,false) reaper.UpdateArrange() return 1")
    x, y = drive.region(1, 0)
    # twice: the first menu after a start takes longer
    for number in (1, 2):
        begin = time.time()
        drive.mouse.click(x, y, button=1, wait=0)
        opened = wait_for_menu(8)
        passed = time.time() - begin
        time.sleep(1)  # it fades in
        if number == 1:
            drive.shot("menu-region", "the menu of a region is open, short and in Logic's words")
        if opened is not None:
            check(f"region: right click {number} opens the menu", opened, "not within 8 seconds")
            print(f"       it took {passed:.1f} s", flush=True)
        desktop.press("escape", to_main=False)
        time.sleep(0.5)
    count = drive.number(selected)
    check("region: a right click selects it", count == 1, count)


def wait_for_menu(seconds):
    """True, False, or None where the system cannot tell"""
    end = time.time() + seconds
    while time.time() < end:
        is_open = desktop.menu_is_open()
        if is_open is not False:
            return is_open
        time.sleep(0.2)
    return False


def piano_roll(drive):
    drive.mouse.click(*drive.region(1, 0), count=2)
    time.sleep(2)
    is_open = drive.reaper.lua("return tostring(reaper.MIDIEditor_GetActive() ~= nil)")
    drive.shot(
        "piano-roll", "the piano roll with the notes of the region, in the colours of the look"
    )
    check("region: a double click opens the piano roll", is_open == "true")
    drive.reaper.lua(
        "local e=reaper.MIDIEditor_GetActive() if e then reaper.MIDIEditor_OnCommand(e,2) end return 1"
    )


def panels(drive):
    """each key opens its panel and closes it again, and none of them changes the project"""
    before = drive.project()
    for name, keys_of_looks, track, to_see in KEYS_OF_PANELS:
        key, modifiers = keys_of_looks[smoke.VARIANT]
        is_open = f'reaper.GetToggleCommandState(reaper.NamedCommandLookup("_RSREAPERTINO_{name}"))'
        select_first_region(drive, track)
        desktop.press(key, **modifiers)
        time.sleep(2)
        opened = drive.number(is_open)
        drive.shot("panel-" + name.lower().replace("_", "-"), to_see)
        desktop.press(key, **modifiers)
        time.sleep(1)
        closed = drive.number(is_open)
        check(f"{name}: its key opens and closes it", (opened, closed) == (1, 0), (opened, closed))
    check("the panels change nothing", drive.project() == before, drive.project())


def select_first_region(drive, track):
    drive.reaper.lua(
        f"""
        local track = reaper.GetTrack(0, {track - 1})
        reaper.SetOnlyTrackSelected(track)
        reaper.SelectAllMediaItems(0, false)
        reaper.SetMediaItemSelected(reaper.GetTrackMediaItem(track, 0), true)
        reaper.UpdateArrange()
        reaper.SetCursorContext(1, nil)
        return 1
        """
    )


def track_alternatives(drive):
    """a second set of regions, moved by the mouse. The first one is as it was"""
    names = 'reaper.GetMediaTrackInfo_Value(reaper.GetTrack(0,0),"I_NUMFIXEDLANES")'
    before = drive.project()
    select_first_region(drive, 1)
    drive.reaper.command("_RSREAPERTINO_ALTERNATIVE_NEW")
    time.sleep(1)
    drive.look()
    drive.shot("alternatives", "track 1 has no regions and the letter B, all others are as before")
    check("track alternatives: a new one", drive.number(names) == 2, drive.number(names))
    drive.reaper.command("_RSREAPERTINO_ALTERNATIVE_PREV")
    time.sleep(1)
    drive.reaper.command("_RSREAPERTINO_ALTERNATIVE_DELETE_INACTIVE")
    time.sleep(1)
    check("... back to the first, without the other", drive.project() == before, drive.project())


def has_sound_device(drive):
    """the Macs at GitHub do not always have one, and without it REAPER does not play"""
    for _ in range(3):
        if drive.number("reaper.Audio_IsRunning()") == 1:
            return True
        drive.reaper.lua("reaper.Audio_Init() return 1")
        time.sleep(2)
    return drive.number("reaper.Audio_IsRunning()") == 1


def keys(drive):
    playing = "reaper.GetPlayState()"
    sound = has_sound_device(drive)
    cycle = drive.number("(reaper.GetSet_LoopTimeRange(false,true,0,0,false))")
    drive.reaper.lua("reaper.SetEditCurPos(0,false,false) reaper.SetCursorContext(1,nil) return 1")
    desktop.press("space")
    end = time.time() + 5
    while sound and drive.number(playing) != 1 and time.time() < end:
        time.sleep(0.3)
    on = drive.number(playing)
    playhead = drive.number("reaper.GetCursorPosition()")
    desktop.press("space")
    check("Space starts at the cycle", abs(playhead - cycle) < 0.01, (playhead, cycle))
    if sound:
        check("Space plays and stops", on == 1 and drive.number(playing) == 0, on)
    else:
        print("       playing: not tested, this machine gives REAPER no sound device", flush=True)
    repeat = "reaper.GetSetRepeat(-1)"
    before = drive.number(repeat)
    desktop.press("c")
    on = drive.number(repeat)
    desktop.press("c")
    check("C switches the cycle", before == drive.number(repeat) != on, (before, on))


def new_tracks(drive):
    """the first button above the track headers, where in #7 something else stood, and the window Create
    New Track with its key"""
    left, top, _, _ = drive.box("1 tcp")
    drive.mouse.click(left + 19, top - 36)
    drive.shot("new-audio-track", "the button + above the tracks has made the track Audio 1")
    one_more_and_undo(drive, "the button + makes a track")
    desktop.press("n", cmd=True, alt=True)
    time.sleep(2)
    drive.shot("new-tracks", "the window Create New Track is open, in the middle")
    desktop.press("return", to_main=False)
    time.sleep(1.5)
    one_more_and_undo(drive, "Create New Track makes a track with Return")


def one_more_and_undo(drive, what):
    count = "reaper.CountTracks(0)"
    now = drive.number(count)
    check(what, now == NUMBER_OF_TRACKS + 1, now)
    if now > NUMBER_OF_TRACKS:
        desktop.press("z", cmd=True)
        now = drive.number(count)
        check("Undo removes it", now == NUMBER_OF_TRACKS, now)


def library_search(drive):
    """what is typed into the search stays there: no letter may reach the tracks behind it"""
    # Create New Track has opened it already, when its step went well
    library = 'reaper.GetToggleCommandState(reaper.NamedCommandLookup("_RSREAPERTINO_LIBRARY"))'
    if drive.number(library) != 1:
        drive.reaper.command("_RSREAPERTINO_LIBRARY")
        time.sleep(3)
    check("Library: it is open and its button is lit", drive.number(library) == 1)
    drive.look()
    before = (
        drive.project(),
        drive.number(f"reaper.GetToggleCommandState({smoke.ACTION_SHOW_MIXER})"),
    )
    right = max(box[2] for name, box in drive.things.items() if name.endswith(" arrange"))
    end = drive.box("0 trans")[2]
    _, top, _, _ = drive.box("1 tcp")
    drive.mouse.click((right + end) / 2, top + SEARCH_FIELD[smoke.VARIANT])
    desktop.type_text("xmsdrum")
    drive.shot("library-search", "the Library, its search field shows: xmsdrum")
    after = (
        drive.project(),
        drive.number(f"reaper.GetToggleCommandState({smoke.ACTION_SHOW_MIXER})"),
    )
    check("Library: letters in the search change nothing else", before == after, after)
    drive.reaper.command("_RSREAPERTINO_LIBRARY")
    time.sleep(1)
    drive.look()


STEPS = (
    track_headers,
    mixer,
    track_stack,
    control_bar,
    regions,
    context_menu,
    piano_roll,
    panels,
    track_alternatives,
    keys,
    new_tracks,
    library_search,
)

# ---------------- Before and after ----------------


def start(drive, title):
    version = drive.reaper.lua("return reaper.GetAppVersion()", 120, first=True)
    theme = drive.reaper.lua("return reaper.GetLastColorThemeFile()")
    check(f"{title}: REAPER {version} starts with the theme", smoke.NAME in theme, theme)
    time.sleep(4)
    clear_the_way()


def clear_the_way():
    """REAPER can ask for a sound device late, and then it takes no click before the answer"""
    if desktop.answer_no():
        print("  answered No to a question of REAPER", flush=True)
        time.sleep(1)
    desktop.close_notices()


def begin_with_release(drive, archive):
    """installs the released version, makes a project with it and closes REAPER. Returns the project
    as text"""
    folder = smoke.OUT + "/before"
    shutil.rmtree(folder, ignore_errors=True)
    with zipfile.ZipFile(archive) as z:
        z.extractall(folder)
    root = next(path for path, _, files in os.walk(folder) if "install.py" in files)
    print("  before:", os.path.basename(root), flush=True)
    result = smoke.installer("install", "--variant", smoke.VARIANT, root=root)
    check("the released version installs", result.returncode == 0, result.stdout + result.stderr)
    with drive.running():
        start(drive, "released version")
        make_project(drive)
        project = drive.project()
    result = smoke.installer("install")
    check("the update installs", result.returncode == 0, result.stdout + result.stderr)
    return project


def make_project(drive):
    with open(smoke.ROOT + "/lab/scene.lua", encoding="utf-8") as f:
        drive.reaper.lua(f.read(), 60)
    save(drive)


def save(drive):
    drive.reaper.lua(f"reaper.Main_SaveProjectEx(0,[[{PROJECT}]],0) return 1")
    check("the project is saved", os.path.getsize(PROJECT) > 5000)


def open_project(drive):
    drive.reaper.lua(f"reaper.Main_openProject([[noprompt:{PROJECT}]]) return 1", 60)
    time.sleep(2)
    clear_the_way()


def drive_through(drive, project):
    """project: what the released version has saved, or None"""
    with drive.running():
        start(drive, "this version")
        if project:
            open_project(drive)
            check("the project of the released version is the same", drive.project() == project)
        else:
            make_project(drive)
        clear_the_way()
        drive.calibrate()
        drive.look()
        drive.shot(
            "window", "the whole window: Inspector, track headers, regions, mixer, control bar"
        )
        for step in STEPS:
            attempt(step, drive)
        save(drive)
        project = drive.project()
    with drive.running():
        start(drive, "once more")
        open_project(drive)
        check("saved, closed and opened: the project is the same", drive.project() == project)
        drive.shot(
            "opened-again", "the window as on the first picture, tracks 1 and 3 are turned down"
        )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("folder")
    parser.add_argument("variant", choices=sorted(smoke.VARIANTS))
    parser.add_argument("--before")
    parser.add_argument("--name", default=sys.platform)
    options = parser.parse_args()
    name = f"{options.name}-{options.variant}"
    smoke.PICTURE = name
    files = smoke.make_resource_folder()
    desktop.enlarge_screen()
    drive = Drive(name)
    project = None
    try:
        if options.before:
            project = begin_with_release(drive, options.before)
        else:
            result = smoke.installer("install", "--variant", smoke.VARIANT)
            check("install", result.returncode == 0, result.stdout + result.stderr)
        drive_through(drive, project)
        smoke.check_uninstall(files)
    except (RuntimeError, LookupError, TimeoutError) as e:
        log = smoke.read_text(smoke.LOG)[-1200:]
        check("the drive gets to its end", False, f"{e}\n{drive.last_windows}\nlog: {log}")
    drive.write_list_of_pictures()
    print(f"test drive {name}: {len(smoke.passed)} ok, {len(smoke.failed)} failed")
    return bool(smoke.failed)


if __name__ == "__main__":
    sys.exit(main())
