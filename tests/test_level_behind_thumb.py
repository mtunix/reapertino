#!/usr/bin/env python3
"""The level in the track headers behind the glass thumb of the volume, as in Logic: drawn by the theme, told by
scripts/reapertino_header_level.lua. The disc is the same all over, the bar has the right length and colours, and nothing else is
disturbed while it moves: dragging, typing a name, the undo history. Also with more tracks than the theme has parameters for, and
when the helper ends. REAPER's own meter is in test_header_level.py.
  python3 tests/test_level_behind_thumb.py [classic|dark13] [1|1.25|1.5|2] [folder for pictures]"""

import math

from common import *
from PIL import Image
from volume_slider import LOOK, MASTER, RAIL, WELL, near, slider_of, tcp

SCALE = float(sys.argv[2]) if len(sys.argv) > 2 else 1
OUT = sys.argv[3] if len(sys.argv) > 3 else None
SILENT, LOUD, QUIET, NEARLY_FULL = range(1, 5)
MANY = 150  # more tracks than the 96 that the theme has room for
QUIET_LEVEL = -40  # dB, of the tone generator

ACTION_SHOW_MASTER_TRACK = 40075
ACTION_UNSELECT_TRACKS = 40297
ACTION_SCROLL_TO_TRACK = 40913

ADD_TRACKS = f"""
local r = reaper
for i = r.CountTracks(0) + 1, COUNT do
  r.InsertTrackAtIndex(i - 1, false)
  r.SetMediaTrackInfo_Value(r.GetTrack(0, i - 1), "I_HEIGHTOVERRIDE", {round(48 * SCALE)})
end
r.TrackList_AdjustWindows(false)
"""
SHOW_MASTER_TRACK = f"""
local r = reaper
if r.GetToggleCommandState({ACTION_SHOW_MASTER_TRACK}) == 0 then
  r.Main_OnCommand({ACTION_SHOW_MASTER_TRACK}, 0)
end
r.Main_OnCommand({ACTION_UNSELECT_TRACKS}, 0)
"""
SOUND = f"""
local r = reaper
local LEVELS = {{ [{LOUD}] = 0, [{QUIET}] = {QUIET_LEVEL}, [{NEARLY_FULL}] = 0 }}
-- the end of the bar must not hide behind the thumb
local FADERS = {{ [{LOUD}] = 1, [{QUIET}] = 1, [{NEARLY_FULL}] = 0.4 }}
for number, level in pairs(LEVELS) do
  local track = r.GetTrack(0, number - 1)
  r.TrackFX_AddByName(track, "JS: Tone Generator", false, -1)
  r.TrackFX_SetParam(track, 0, 0, level)
  local louder = r.TrackFX_AddByName(track, "JS: Volume Adjustment", false, -1)
  r.TrackFX_SetParam(track, louder, 1, 12) -- its limit
  r.TrackFX_SetParam(track, louder, 0, 6)
  r.SetMediaTrackInfo_Value(track, "D_VOL", FADERS[number])
end
"""
# the level of a track as the theme gets it: 0 nobody tells it, 1 silent, 255 full. nil when it is not among the 96
TOLD_LEVEL = """
local r = reaper
local value_of = {}
local index = 0
while true do
  local name, _, value = r.ThemeLayout_GetParameter(index)
  if not name then break end
  value_of[name] = value
  index = index + 1
end
local place = NUMBER - value_of.lgLevelFrom
if NUMBER >= value_of.lgLevelGoOn then place = place - value_of.lgLevelSkip end
local three_tracks = value_of["lgLevel" .. place // 3]
return three_tracks and three_tracks >> 8 * (place % 3) & 255
"""


# ---------------- What a picture shows ----------------


def take_picture(reaper, name):
    path = f"{OUT or reaper.dir}/behind-{LOOK}-{SCALE}-{name}.png"
    reaper.shot(path)
    return Image.open(path).convert("RGB")


def take_sliders(reaper, name):
    """[slider], the place in the list is the number of the track"""
    picture = take_picture(reaper, name)
    numbers = (MASTER, SILENT, LOUD, QUIET, NEARLY_FULL)
    return [slider_of(reaper, picture, number, SCALE) for number in numbers]


def middle_row(slider):
    return (slider.top + slider.bottom) // 2


def coloured_parts(slider):
    """[(first x, last x + 1)]: the bar and the line are coloured, all the rest is grey"""
    y = middle_row(slider)
    parts = []
    for x in range(slider.left, slider.right):
        colour = slider.pixels[x, y]
        if max(colour) - min(colour) <= 60:
            continue
        if parts and parts[-1][1] == x:
            parts[-1] = (parts[-1][0], x + 1)
        else:
            parts.append((x, x + 1))
    return parts


def bar(slider):
    """(first x, last x + 1) of all that is coloured, also behind the glass, or None"""
    parts = coloured_parts(slider)
    return (parts[0][0], parts[-1][1]) if parts else None


def lines(slider):
    """[x] of thin lines"""
    return [left for left, right in coloured_parts(slider) if right - left <= 2 * SCALE]


def disc_colours(slider, x, rows):
    """the colours of the thumb without its rim. x, rows: see Slider.thumb()"""
    middle = (rows[0] + rows[-1]) / 2
    radius = len(rows) / 2 - 1 - SCALE
    reach = range(-int(radius), int(radius) + 1)
    colours = set()
    for y in rows:
        for from_middle in reach:
            if from_middle**2 + (y - middle) ** 2 <= radius**2:
                colours.add(slider.pixels[x + from_middle, y])
    return colours


def behind_glass(colour):
    """how the thumb changes a colour behind it"""
    opacity = tcp.GLASS[3] / 255
    return tuple(round(own + (glass - own) * opacity) for own, glass in zip(colour, tcp.GLASS))


def is_glass_before(colours, ground, tolerance=8):
    return all(near(colour, behind_glass(ground), tolerance) for colour in colours)


def rails(picture):
    """how many sliders of the picture show the rail of REAPER's meter"""
    width, height = picture.size
    pixels, count, row_before = picture.load(), 0, False
    for y in range(height):
        length = longest = 0
        for x in range(round(480 * SCALE)):
            length = length + 1 if pixels[x, y] == RAIL else 0
            longest = max(longest, length)
        row = 15 * SCALE < longest < 110 * SCALE
        count += row and not row_before
        row_before = row
    return count


# ---------------- The checks ----------------


def check_silence(report, silent):
    """returns the thumb: (x of its middle, its rows)"""
    slider = silent[SILENT]
    report.check("a silent track has no bar", bar(slider) is None, bar(slider))
    report.check("... and no rail, REAPER's meter is hidden", not slider.rail_rows(), RAIL)
    x, rows = slider.thumb()
    report.check("the thumb is whole", len(rows) == rows[-1] + 1 - rows[0], rows)
    colours = disc_colours(slider, x, rows)
    even = is_glass_before(colours, WELL)
    report.check("the disc has no line in it, only glass before the groove", even, sorted(colours))
    return x, rows


def level_in_db(reaper, number):
    """the highest of eight looks: a single one can be too low, the helper reads them too"""
    code = f"return reaper.Track_GetPeakInfo(reaper.GetTrack(0, {number - 1}), 0)"
    peaks = []
    for _ in range(8):
        peaks.append(float(reaper.lua(code)))
        time.sleep(0.05)
    return 20 * math.log10(max(peaks))


def check_bars(report, reaper, loud):
    setting = lambda name: float(
        reaper.lua(f"return ({{reaper.get_config_var_string('{name}')}})[2]")
    )
    lowest, highest = setting("vuminvol"), setting("vumaxvol")
    for name, number in (("loud", LOUD), ("quiet", QUIET), ("nearly full", NEARLY_FULL)):
        slider = loud[number]
        found = bar(slider)
        if not found:
            report.check(f"{name}: it has a bar", False)
            continue
        level = level_in_db(reaper, number)
        # 7 pixels are free at both ends of the groove
        start = slider.left + 7 * SCALE
        room = slider.right - slider.left - 14 * SCALE
        end = start + room * (level - lowest) / (highest - lowest)
        good = abs(found[0] - start) <= 1.5 and abs(found[1] - end) <= 3
        report.check(f"{name}: the bar has the right length", good, (found, start, end, level))
    report.check("the master track has a bar", bar(loud[MASTER]) is not None)


def check_colours(report, loud):
    def ends(number):
        """the colours at both ends of a bar. The second is that of the line at the highest level when a gap in the sound separates them"""
        slider = loud[number]
        start, end = bar(slider)
        y = middle_row(slider)
        return slider.pixels[start + 1, y], slider.pixels[end - 1, y]

    first, last = ends(LOUD)
    report.check("it begins green", first[1] > 150 and first[0] < 150, first)
    report.check("above 0 dB it ends orange", last[0] > 200 and last[1] < 160, last)
    _, last = ends(NEARLY_FULL)
    report.check("just below that yellow", last[0] > 170 and last[1] > 180, last)


def check_thumb_before_bar(report, silent, slider, x, rows):
    """slider: of the loud track, whose bar goes on behind the thumb"""
    middle = middle_row(slider)
    # the left half of the thumb stands before the green part
    seen = slider.pixels[x - round(5 * SCALE), middle]
    green = slider.pixels[slider.left + round(30 * SCALE), middle]
    report.check("the green can be seen through it", is_glass_before([seen], green, 12), seen)
    inner_rows = [y - silent.top + slider.top for y in rows][2:-2]
    beside_bar = {slider.pixels[x, y] for y in inner_rows if abs(y - middle) > 7 * SCALE / 2}
    even = is_glass_before(beside_bar, WELL)
    report.check("above and below the level it is as before", even, sorted(beside_bar))
    covered = bar(slider)[1] > x + len(rows) / 2
    report.check("the bar goes on behind the whole thumb", covered, (bar(slider), x))


def check_peak(report, reaper):
    """a line stays for two seconds at the highest level"""

    def set_level(level):
        reaper.lua(f"reaper.TrackFX_SetParam(reaper.GetTrack(0, {QUIET - 1}), 0, 0, {level})")

    for _ in range(4):  # on a busy computer the sound itself has gaps
        slider = take_sliders(reaper, "before-peak")[QUIET]
        if not lines(slider):
            break
    end = bar(slider)[1]
    report.check("no line while the bar reaches it", not lines(slider), lines(slider))
    set_level(QUIET_LEVEL - 18)
    time.sleep(0.6)
    slider = take_sliders(reaper, "peak")[QUIET]
    found = lines(slider)
    report.check("quieter: one line stays", len(found) == 1, found)
    if found:
        report.check("... where the bar ended", abs(found[0] - end) <= 3, (found, end))
        colour = slider.pixels[found[0], middle_row(slider)]
        report.check("... in the colour of that place", colour[1] > 150, colour)
    time.sleep(2.5)
    found = lines(take_sliders(reaper, "after-peak")[QUIET])
    report.check("after two seconds it is gone", not found, found)
    set_level(QUIET_LEVEL)
    time.sleep(2)  # REAPER writes its undo step a bit later


def check_work(report, reaper, loud, x):
    """dragging, typing and undo while the levels move"""
    keys = Keys(reaper.d)
    state = lambda: reaper.lua(
        "return reaper.GetProjectStateChangeCount(0) .. ' ' .. (reaper.Undo_CanUndo2(0) or '-')"
    )
    before = state()
    time.sleep(2)
    report.check("the levels change nothing in the project", state() == before, (before, state()))
    volume = lambda: float(
        reaper.lua(
            f"return reaper.GetMediaTrackInfo_Value(reaper.GetTrack(0, {LOUD - 1}), 'D_VOL')"
        )
    )
    old = volume()
    y = middle_row(loud[LOUD])
    keys.drag(x, y, x - round(20 * SCALE), y)
    report.check("the volume can be dragged during sound", volume() < old * 0.8, (old, volume()))
    _, top, right, _ = loud[QUIET].header
    double(keys, right - round(325 * SCALE), top + round(12 * SCALE))  # on the name
    time.sleep(1.5)  # many updates while the field is open
    reaper.xkey("ctrl+a", "b", "a", "s", "sleep:0.7", "s", "Return")
    time.sleep(0.5)
    name = reaper.lua(f"return ({{reaper.GetTrackName(reaper.GetTrack(0, {QUIET - 1}))}})[2]")
    report.check("a name can be typed during sound", name == "bass", name)


def check_many_tracks(report, reaper):
    below_the_window = 60
    reaper.lua(ADD_TRACKS.replace("COUNT", str(MANY)))
    reaper.lua(f"""local r = reaper
        for _, number in ipairs({{ {below_the_window}, {MANY} }}) do
          local track = r.GetTrack(0, number - 1)
          r.TrackFX_AddByName(track, "JS: Tone Generator", false, -1)
          r.TrackFX_SetParam(track, 0, 0, 0)
        end""")
    time.sleep(1)
    # each level that is told costs time, see test_speed.py
    told = lambda: int(reaper.lua(TOLD_LEVEL.replace("NUMBER", str(below_the_window))) or 0)
    report.check("the level of a track below the window is not told", told() == 1, told())
    # as on a second, higher screen: what counts is the window and not the first screen
    reaper.lua("""local r = reaper
        window_rect = r.BR_Win32_GetWindowRect
        r.BR_Win32_GetWindowRect = function(window)
          local ok, left, top, right, bottom = window_rect(window)
          return ok, left, top, right, bottom + 20000
        end""")
    report.until("... but it is in a higher window", lambda: told() > 100, told)
    reaper.lua("reaper.BR_Win32_GetWindowRect = window_rect")
    scroll_to(reaper, MANY)
    time.sleep(2)
    picture = take_picture(reaper, "many")
    last = slider_of(reaper, picture, MANY, SCALE)
    before = slider_of(reaper, picture, MANY - 1, SCALE)
    report.check(f"track {MANY} has its bar", bar(last) is not None)
    report.check("... and the silent one above it none", bar(before) is None, bar(before))


def check_tracks_left_out(report, reaper):
    """more than 96 tracks from the first visible one to the last, but nobody sees those in between"""

    def check(what):
        time.sleep(1)
        picture = take_picture(reaper, "left-out")
        for number, loud in ((LOUD, True), (MANY - 1, False), (MANY, True)):
            slider = slider_of(reaper, picture, number, SCALE)
            seen = bar(slider) is not None
            report.check(f"{what}: track {number} has a bar or not", seen == loud, bar(slider))
            hidden = not slider.rail_rows()
            report.check(f"{what}: ... REAPER's meter is hidden on it", hidden, slider.rail_rows())

    show = """local r = reaper
        for i = 5, COUNT - 2 do r.SetMediaTrackInfo_Value(r.GetTrack(0, i - 1), "B_SHOWINTCP", SHOWN) end
        r.TrackList_AdjustWindows(false)""".replace("COUNT", str(MANY))
    reaper.lua(show.replace("SHOWN", "0"))
    check("hidden tracks")
    reaper.lua(show.replace("SHOWN", "1"))
    # its subtracks are not hidden for REAPER, each is one pixel high
    stack = """local r = reaper
        r.SetMediaTrackInfo_Value(r.GetTrack(0, 4), "I_FOLDERDEPTH", ON)
        r.SetMediaTrackInfo_Value(r.GetTrack(0, COUNT - 3), "I_FOLDERDEPTH", -ON)
        r.SetMediaTrackInfo_Value(r.GetTrack(0, 4), "I_FOLDERCOMPACT", 2 * ON)
        r.TrackList_AdjustWindows(false)""".replace("COUNT", str(MANY))
    reaper.lua(stack.replace("ON", "1"))
    scroll_to(reaper, 1)
    check("a closed stack")
    reaper.lua(stack.replace("ON", "0"))
    pin = f"""local r = reaper
        local track = r.GetTrack(0, {LOUD - 1})
        r.SetMediaTrackInfo_Value(track, "B_TCPPIN", PINNED)
        r.TrackList_AdjustWindows(false)
        return r.GetMediaTrackInfo_Value(track, "B_TCPPIN")"""
    # an older REAPER has no pinned tracks
    if float(reaper.lua(pin.replace("PINNED", "1"))) == 1:
        scroll_to(reaper, MANY)
        check("a pinned track")
        reaper.lua(pin.replace("PINNED", "0"))


def scroll_to(reaper, number):
    reaper.lua(f"""local r = reaper
        r.SetOnlyTrackSelected(r.GetTrack(0, {number - 1}))
        r.Main_OnCommand({ACTION_SCROLL_TO_TRACK}, 0)""")


def check_end(report, reaper):
    """all scripts end, also the one that answers this test"""
    scroll_to(reaper, 1)
    reaper.lua(f"reaper.Main_OnCommand({ACTION_UNSELECT_TRACKS}, 0)")
    time.sleep(1)
    before = rails(take_picture(reaper, "end"))
    command = reaper.lua("""local r = reaper
        for i = 0, 100000 do
          local command, name = r.kbd_enumerateActions(0, i)
          if command == 0 then return "0" end
          if name:lower():match("close all running reascripts") then return command end
        end""")
    command = int(float(command))
    report.check("REAPER can end all scripts", command > 0, command)
    try:
        reaper.lua(f"reaper.Main_OnCommand({command}, 0)", timeout=2)
    except Exception:
        pass  # its answer cannot come any more
    time.sleep(1)
    # the panels are gone, too, so the track list stands at another place
    after = rails(take_picture(reaper, "end"))
    back = after >= before + 3
    report.check("without the helper REAPER's meters are back", back, (before, after))


def main():
    report = Report(f"level behind thumb {LOOK} {SCALE:g}")
    size = (2600, 1700) if SCALE >= 1.5 else (1920, 1200)
    scaled = {"scale": SCALE} if SCALE != 1 else {}
    with installed(0, variant=LOOK, size=size, **scaled) as reaper:
        reaper.close_about()
        reaper.lua(ADD_TRACKS.replace("COUNT", str(NEARLY_FULL)))
        reaper.lua(SHOW_MASTER_TRACK)
        time.sleep(1.5)
        silent = take_sliders(reaper, "silent")
        x, rows = check_silence(report, silent)
        reaper.lua(SOUND)
        time.sleep(2)
        loud = take_sliders(reaper, "loud")
        check_bars(report, reaper, loud)
        check_colours(report, loud)
        check_thumb_before_bar(report, silent[SILENT], loud[LOUD], x, rows)
        check_peak(report, reaper)
        check_work(report, reaper, loud, x)
        check_many_tracks(report, reaper)
        check_tracks_left_out(report, reaper)
        check_end(report, reaper)
    return report.end()


if __name__ == "__main__":
    sys.exit(main())
