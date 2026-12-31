#!/usr/bin/env python3
"""The level in the track headers behind the glass thumb of the volume, as in Logic: drawn by the theme, told by
scripts/reapertino_header_level.lua. The disc is the same all over, the bar has the right length and colours, and nothing else is
disturbed while it moves: dragging, typing a name, the undo history. Also with more tracks than the theme has parameters for, and
when the helper ends.
  python3 tests/test_level_behind_thumb.py [classic|dark13] [1|1.25|1.5|2] [folder for pictures]"""

import math

from common import *
from PIL import Image
from test_header_level import RAIL, WELL, Slider, near, tcp

LOOK = (sys.argv + ["dark13"])[1]
SCALE = float(sys.argv[2]) if len(sys.argv) > 2 else 1
OUT = sys.argv[3] if len(sys.argv) > 3 else None
MASTER, SILENT, LOUD, QUIET, NEARLY_FULL = range(5)

TRACKS = f"""
local r = reaper
for i = 1, 4 do
  r.InsertTrackAtIndex(i - 1, false)
  r.SetMediaTrackInfo_Value(r.GetTrack(0, i - 1), "I_HEIGHTOVERRIDE", {round(48 * SCALE)})
end
if r.GetToggleCommandState(40075) == 0 then r.Main_OnCommand(40075, 0) end
r.Main_OnCommand(40297, 0) -- no track is selected
r.TrackList_AdjustWindows(false)
"""
SOUND = """
local r = reaper
local LEVELS = { [2] = 0, [3] = -40, [4] = 0 }
local FADERS = { [2] = 1, [3] = 1, [4] = 0.4 } -- the end of the bar must not hide behind the thumb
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


def slider_of(reaper, picture, number):
    place = reaper.lua(f"""local r = reaper
        local track = {number} == 0 and r.GetMasterTrack(0) or r.GetTrack(0, {number} - 1)
        local at = function(x, y) return (r.GetTrackFromPoint(x, y)) == track
          and ({{r.GetThingFromPoint(x, y)}})[2]:match("^%a*") == "tcp" end
        local x = {round(480 * SCALE)}
        local top = 0 while not at(x, top) do top = top + 1 assert(top < 1700) end
        local bottom = top while at(x, bottom) do bottom = bottom + 1 end
        local right = x while at(right, top + 3) do right = right + 1 end
        return right .. " " .. top .. " " .. bottom""")
    right, top, bottom = map(int, place.split())
    slider = Slider(picture, right - round(170 * SCALE), right - round(34 * SCALE), top, bottom)
    slider.header = (right, top)
    return slider


def coloured(colour):
    """a part of a level, not grey"""
    return max(colour) - min(colour) > 60


def bar(slider):
    """(first x, last x + 1, colour at the start, colour near the end) of the level in the upper row of it, or None"""
    middle = (slider.top + slider.bottom) // 2
    found = [x for x in range(slider.left, slider.right) if coloured(slider.pixels[x, middle])]
    if not found:
        return None
    first, last = found[0], found[-1]
    return first, last + 1, slider.pixels[first + 1, middle], slider.pixels[last - 1, middle]


def thumb_pixels(slider, x, rows):
    """the disc without its rim"""
    middle, radius = (rows[0] + rows[-1]) / 2, len(rows) / 2 - 1 - SCALE
    inside = lambda dx, y: dx**2 + (y - middle) ** 2 <= radius**2
    half = range(-int(radius), int(radius) + 1)
    return [slider.pixels[x + dx, y] for y in rows for dx in half if inside(dx, y)]


def check_picture(report, sliders):
    silent = sliders("silent")
    x, rows = silent[SILENT].thumb()
    report.check("a silent track has no bar", bar(silent[SILENT]) is None, bar(silent[SILENT]))
    report.check("... and no rail, REAPER's meter is hidden", not silent[SILENT].rail_rows(), RAIL)
    report.check("the thumb is whole", len(rows) == rows[-1] + 1 - rows[0], rows)
    return silent, x, rows


def check_bars(report, reaper, silent, loud, x, rows):
    lowest = float(reaper.lua("return ({reaper.get_config_var_string('vuminvol')})[2]"))
    highest = float(reaper.lua("return ({reaper.get_config_var_string('vumaxvol')})[2]"))
    room = lambda s: (s.left + 7 * SCALE, s.right - s.left - 14 * SCALE)
    for name, number in (("loud", LOUD), ("quiet", QUIET), ("nearly full", NEARLY_FULL)):
        found = bar(loud[number])
        if not found:
            report.check(f"{name}: it has a bar", False)
            continue
        peaks = []
        for _ in range(8):  # a single one can be too low, the helper reads them too
            peak = reaper.lua(
                f"return reaper.Track_GetPeakInfo(reaper.GetTrack(0, {number - 1}), 0)"
            )
            peaks.append(float(peak))
            time.sleep(0.05)
        level = 20 * math.log10(max(peaks))
        start, length = room(loud[number])
        end = start + length * (level - lowest) / (highest - lowest)
        good = abs(found[0] - start) <= 1.5 and abs(found[1] - end) <= 3
        report.check(f"{name}: the bar has the right length", good, (found, start, end, level))
    first, last = bar(loud[LOUD])[2:]
    report.check("it begins green", first[1] > 150 and first[0] < 150, first)
    report.check("above 0 dB it ends orange", last[0] > 200 and last[1] < 160, last)
    high = bar(loud[NEARLY_FULL])[3]
    report.check("just below that yellow", high[0] > 170 and high[1] > 180, high)
    report.check("the master track has a bar", bar(loud[MASTER]) is not None)
    behind_glass = lambda colour: tuple(
        round(low + (high - low) * tcp.GLASS[3] / 255) for low, high in zip(colour, tcp.GLASS)
    )
    disc = set(thumb_pixels(silent[SILENT], x, rows))
    even = all(near(colour, behind_glass(WELL), 8) for colour in disc)
    report.check("the disc has no line in it, only glass before the groove", even, sorted(disc)[:4])
    # the left half of it stands before the green part
    slider = loud[LOUD]
    middle = (slider.top + slider.bottom) // 2
    seen = slider.pixels[x - round(5 * SCALE), middle]
    glass = near(seen, behind_glass(slider.pixels[slider.left + round(30 * SCALE), middle]), 12)
    report.check("the green can be seen through it", glass, seen)
    beside = [
        y for y in rows_in(slider, silent[SILENT], rows)[2:-2] if abs(y - middle) > 7 * SCALE / 2
    ]
    apart = {slider.pixels[x, y] for y in beside}
    even = all(near(colour, behind_glass(WELL), 8) for colour in apart)
    report.check("above and below the level it is as before", even, sorted(apart))
    covered = bar(loud[LOUD])[1] > x + len(rows) / 2
    report.check("the bar goes on behind the whole thumb", covered, (bar(loud[LOUD]), x))


def rows_in(slider, other, rows):
    return [y - other.top + slider.top for y in rows]


def check_work(report, reaper, loud, x, rows):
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
    middle = (loud[LOUD].top + loud[LOUD].bottom) // 2
    old = volume()
    keys.drag(x, middle, x - round(20 * SCALE), middle)
    report.check("the volume can be dragged during sound", volume() < old * 0.8, (old, volume()))
    right, top = loud[QUIET].header
    double(keys, right - round(325 * SCALE), top + round(12 * SCALE))
    time.sleep(1.5)  # many updates while the field is open
    reaper.xkey("ctrl+a", "b", "a", "s", "sleep:0.7", "s", "Return")
    time.sleep(0.5)
    name = reaper.lua(f"return ({{reaper.GetTrackName(reaper.GetTrack(0, {QUIET - 1}))}})[2]")
    report.check("a name can be typed during sound", name == "bass", name)


def lines(slider):
    """x and colour of the thin line at the highest level: coloured, with groove on both sides"""
    middle = (slider.top + slider.bottom) // 2
    xs = [x for x in range(slider.left, slider.right) if coloured(slider.pixels[x, middle])]
    groups = []
    for x in xs:
        if groups and x == groups[-1][-1] + 1:
            groups[-1].append(x)
        else:
            groups.append([x])
    return [(g[0], slider.pixels[g[0], middle]) for g in groups if len(g) <= 2 * SCALE]


def check_peak(report, reaper, sliders):
    """a line stays for two seconds at the highest level"""
    loud = sliders("before-peak")
    end = bar(loud[QUIET])[1]
    report.check("no line while the bar reaches it", not lines(loud[QUIET]), lines(loud[QUIET]))
    reaper.lua(f"reaper.TrackFX_SetParam(reaper.GetTrack(0, {QUIET - 1}), 0, 0, -58)")
    time.sleep(0.6)
    found = lines(sliders("peak")[QUIET])
    report.check("quieter: one line stays", len(found) == 1, found)
    if found:
        report.check("... where the bar ended", abs(found[0][0] - end) <= 3, (found, end))
        report.check("... in the colour of that place", found[0][1][1] > 150, found)
    time.sleep(2.5)
    found = lines(sliders("after-peak")[QUIET])
    report.check("after two seconds it is gone", not found, found)
    reaper.lua(f"reaper.TrackFX_SetParam(reaper.GetTrack(0, {QUIET - 1}), 0, 0, -40)")
    time.sleep(2)  # REAPER writes its undo step a bit later


def check_many_tracks(report, reaper):
    reaper.lua(f"""local r = reaper
        for i = 5, 150 do
          r.InsertTrackAtIndex(i - 1, false)
          r.SetMediaTrackInfo_Value(r.GetTrack(0, i - 1), "I_HEIGHTOVERRIDE", {round(48 * SCALE)})
        end
        local last = r.GetTrack(0, 149)
        r.TrackFX_AddByName(last, "JS: Tone Generator", false, -1)
        r.TrackFX_SetParam(last, 0, 0, 0)
        r.TrackList_AdjustWindows(false)
        r.SetOnlyTrackSelected(last)
        r.Main_OnCommand(40913, 0) -- scroll to it""")
    time.sleep(2)
    path = f"{OUT or reaper.dir}/behind-{LOOK}-{SCALE}-many.png"
    reaper.shot(path)
    last = slider_of(reaper, Image.open(path).convert("RGB"), 150)
    before = slider_of(reaper, Image.open(path).convert("RGB"), 149)
    report.check("track 150 has its bar", bar(last) is not None)
    report.check("... and the silent one above it none", bar(before) is None, bar(before))


def rails(path):
    """how many sliders of the picture show the rail of REAPER's meter"""
    picture = Image.open(path).convert("RGB")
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


def check_end(report, reaper):
    """all scripts end, also the one that answers this test"""
    reaper.lua(
        "reaper.SetOnlyTrackSelected(reaper.GetTrack(0, 0)) reaper.Main_OnCommand(40913, 0) reaper.Main_OnCommand(40297, 0)"
    )
    time.sleep(1)
    path = f"{OUT or reaper.dir}/behind-{LOOK}-{SCALE}-end.png"
    reaper.shot(path)
    before = rails(path)
    command = reaper.lua("""local r = reaper
        for i = 0, 100000 do
          local command, name = r.kbd_enumerateActions(0, i)
          if command == 0 then return "0" end
          if name:lower():match("close all running reascripts") then return command end
        end""")
    report.check("REAPER can end all scripts", int(float(command)) > 0, command)
    try:
        reaper.lua(f"reaper.Main_OnCommand({int(float(command))}, 0)", timeout=2)
    except Exception:
        pass  # its answer cannot come any more
    time.sleep(1)
    reaper.shot(path)
    # the panels are gone, too, so the track list stands at another place
    after = rails(path)
    report.check(
        "without the helper REAPER's meters are back", after >= before + 3, (before, after)
    )


def main():
    report = Report(f"level behind thumb {LOOK} {SCALE:g}")
    size = (2600, 1700) if SCALE == 2 else (1920, 1200)
    scaled = {"scale": SCALE} if SCALE != 1 else {}
    with installed(0, variant=LOOK, size=size, **scaled) as reaper:
        reaper.close_about()
        reaper.lua(TRACKS)
        time.sleep(1.5)

        def sliders(name):
            path = f"{OUT or reaper.dir}/behind-{LOOK}-{SCALE}-{name}.png"
            reaper.shot(path)
            picture = Image.open(path).convert("RGB")
            return [slider_of(reaper, picture, number) for number in range(5)]

        silent, x, rows = check_picture(report, sliders)
        reaper.lua(SOUND)
        time.sleep(2)
        loud = sliders("loud")
        check_bars(report, reaper, silent, loud, x, rows)
        check_peak(report, reaper, sliders)
        check_work(report, reaper, loud, x, rows)
        check_many_tracks(report, reaper)
        check_end(report, reaper)
    return report.end()


if __name__ == "__main__":
    sys.exit(main())
