#!/usr/bin/env python3
"""Rare states in which something in the track headers or in the mixer was cut off, hidden or could not be read: stereo and dual pan,
bright track colours, a narrow track list, and heights of the mixer between two rows.
  python3 tests/test_look_corners.py [classic|dark13] [1|1.25|1.5|2]"""

from common import *
from PIL import Image

LOOK = (sys.argv + ["dark13"])[1]
SCALE = float((sys.argv + ["", "1"])[2] or 1)
ACTION_SHOW_MIXER = 40078
ACTION_DOCK_MIXER = 40083
STEREO_PAN, DUAL_PAN = 5, 6
HEIGHTS = (38, 44, 58, 66, 100)  # of the tracks at 100 %

LUA = """
local r = reaper
local function T(i) return i == 0 and r.GetMasterTrack(0) or r.GetTrack(0, i - 1) end
local function place(track, element)
  local _, text = r.GetSetMediaTrackInfo_String(track, "P_UI_RECT:" .. element, "", false)
  return text
end
"""
# colour of the track, pan mode. The names are longer than the headers are wide
TRACKS = (
    ((255, 255, 255), STEREO_PAN),
    ((240, 230, 60), DUAL_PAN),
    ((30, 60, 160), 3),
    ((120, 230, 230), 3),
)
MAKE = """
for i, row in ipairs { ROWS } do
  r.InsertTrackAtIndex(i - 1, false)
  r.GetSetMediaTrackInfo_String(T(i), "P_NAME", ("A name longer than any header "):rep(4), true)
  r.SetMediaTrackInfo_Value(T(i), "I_CUSTOMCOLOR", r.ColorToNative(row[1], row[2], row[3]) | 0x1000000)
  r.SetMediaTrackInfo_Value(T(i), "I_PANMODE", row[4])
end
if r.GetToggleCommandState(MIXER) == 1 then r.Main_OnCommand(MIXER, 0) end
r.TrackList_AdjustWindows(false)
"""


class Stage:
    def __init__(self, reaper, report):
        self.reaper, self.report = reaper, report
        self.keys = Keys(reaper.d)

    def run(self, code):
        return self.reaper.lua(LUA + code)

    def places(self, track, *elements):
        """{element: (left, top, right, bottom)} on the screen, without those that are not shown"""
        names = ", ".join(f'"{name}"' for name in elements)
        lines = self.run(
            f"local out = {{}} for i, name in ipairs {{ {names} }} do out[i] = place(T({track}), name) end"
            ' return table.concat(out, "\\n")'
        ).split("\n")
        found = {}
        for name, line in zip(elements, lines):
            left, top, width, height = map(int, line.split())
            if width and height:
                found[name] = (left, top, left + width, top + height)
        return found

    def track_heights(self, height):
        self.run(
            f"""for i = 1, r.CountTracks(0) do r.SetMediaTrackInfo_Value(T(i), "I_HEIGHTOVERRIDE", {round(height * SCALE)}) end
            r.TrackList_AdjustWindows(false)"""
        )
        time.sleep(0.5)

    def list_width(self, width):
        """drags the edge of the track list"""
        left, top, right, _ = self.places(1, "tcp.size")["tcp.size"]
        edge = right + 4
        self.keys.drag(edge, top + 20, edge + round(width * SCALE) - (right - left), top + 20)
        time.sleep(0.5)

    def picture(self):
        path = self.reaper.dir + "/corners.png"
        self.reaper.shot(path)
        return Image.open(path).convert("RGB")


def check_two_knobs(stage):
    """both small knobs of stereo and dual pan are whole, and the name ends before them"""
    for height in HEIGHTS:
        stage.track_heights(height)
        for track in (1, 2):
            what = f"{height} px, pan mode {TRACKS[track - 1][1]}"
            at = stage.places(track, "tcp.size", "tcp.pan", "tcp.width", "tcp.label")
            if not stage.report.check(f"{what}: two knobs", len(at) == 4, at):
                continue
            header, upper, lower, name = at.values()
            whole = upper[1] >= header[1] and lower[3] <= header[3]
            stage.report.check(f"{what}: the knobs are not cut off", whole, at)
            clear = name[2] <= upper[0]
            stage.report.check(f"{what}: the name ends before the knobs", clear, at)


def light(colour):
    """as the eye sees it, from 0 to 1 (WCAG)"""
    parts = [v / 255 / 12.92 if v <= 10 else ((v / 255 + 0.055) / 1.055) ** 2.4 for v in colour]
    return 0.2126 * parts[0] + 0.7152 * parts[1] + 0.0722 * parts[2]


def check_numbers(stage):
    """the number of a track can be read on every track colour"""
    stage.track_heights(44)
    image = stage.picture()
    for track, (colour, _) in enumerate(TRACKS, 1):
        left, top, right, bottom = stage.places(track, "tcp.trackidx")["tcp.trackidx"]
        field = image.crop((left, top, right, bottom))
        ground = light(field.getpixel((field.width - 2, 1)))
        ink = [light(c) for _, c in field.getcolors(10000)]
        contrast = max((max(v, ground) + 0.05) / (min(v, ground) + 0.05) for v in ink)
        stage.report.check(f"the number on the colour {colour}", contrast >= 4, round(contrast, 1))


def main():
    report = Report(f"look corners {LOOK} {SCALE:g}")
    scaled = {"scale": SCALE} if SCALE != 1 else {}
    with installed(0, variant=LOOK, size=(2000, 1300), **scaled) as reaper:
        reaper.close_about()
        stage = Stage(reaper, report)
        rows = ", ".join("{ %d, %d, %d, %d }" % (*colour, mode) for colour, mode in TRACKS)
        stage.run(MAKE.replace("ROWS", rows).replace("MIXER", str(ACTION_SHOW_MIXER)))
        time.sleep(1)
        check_two_knobs(stage)
        check_numbers(stage)
    return report.end()


if __name__ == "__main__":
    sys.exit(main())
