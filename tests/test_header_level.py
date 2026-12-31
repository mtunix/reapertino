#!/usr/bin/env python3
"""REAPER's own meter in the track headers (install.py --no-level), which goes across the thumb. The other way, with the level behind
it, is in test_level_behind_thumb.py. The meter runs through the middle of the volume slider, at 100, 125, 150 and 200 %. Without a level a rail
stands there, and the thumb is whole. Gain reduction draws nothing, the master track looks the same, and the slider moves with the
mouse on the rail.
  python3 tests/test_header_level.py [classic|dark13] [folder for pictures]"""

from common import *
from PIL import Image
from volume_slider import LOOK, MASTER, RAIL, slider_of, tcp

OUT = sys.argv[2] if len(sys.argv) > 2 else None
SILENT, LOUD, COMPRESSOR = 1, 2, 3
ACTION_SHOW_MASTER_TRACK = 40075
MOST_OF_THUMB = 0.45  # more of its height must not be behind the level

TRACKS = """
local r = reaper
for i = 1, 3 do
  r.InsertTrackAtIndex(i - 1, false)
  local track = r.GetTrack(0, i - 1)
  r.SetMediaTrackInfo_Value(track, "I_HEIGHTOVERRIDE", HEIGHT)
end
if r.GetToggleCommandState(MASTER) == 0 then r.Main_OnCommand(MASTER, 0) end
r.SetMediaTrackInfo_Value(r.GetMasterTrack(0), "I_HEIGHTOVERRIDE", HEIGHT)
r.Main_OnCommand(40297, 0) -- no track is selected
r.TrackList_AdjustWindows(false)
"""
SOUND = """
local r = reaper
for i = 2, 3 do
  local track = r.GetTrack(0, i - 1)
  -- it is heard as soon as it is there, also while the project stands still
  r.TrackFX_AddByName(track, "JS: Tone Generator", false, -1)
  r.SetMediaTrackInfo_Value(track, "D_VOL", 0.3)
end
local track = r.GetTrack(0, 2)
r.TrackFX_AddByName(track, "ReaComp", false, -1)
r.TrackFX_SetParam(track, 1, 0, 0.02) -- a low threshold and a high ratio
r.TrackFX_SetParam(track, 1, 1, 0.5)
"""


def check_scale(report, scale, offset):
    percent = f"{round(scale * 100)} %"
    check = lambda what, good, info="": report.check(f"{percent}: {what}", good, info)
    scaled = {"scale": scale} if scale != 1 else {}
    with installed(
        offset, variant=LOOK, size=(1920, 1200), more=["--no-level"], **scaled
    ) as reaper:
        reaper.close_about()
        height = str(round(48 * scale))
        code = TRACKS.replace("HEIGHT", height).replace("MASTER", str(ACTION_SHOW_MASTER_TRACK))
        reaper.lua(code)
        time.sleep(1.5)

        def sliders(name):
            path = f"{OUT or reaper.dir}/level-{LOOK}-{round(scale * 100)}-{name}.png"
            reaper.shot(path)
            picture = Image.open(path).convert("RGB")
            numbers = (MASTER, SILENT, LOUD, COMPRESSOR)
            return [slider_of(reaper, picture, number, scale) for number in numbers]

        master, silent, *_ = sliders("silent")
        same = master.picture.tobytes() == silent.picture.tobytes()
        check("the master track has the same slider", same, (master.box, silent.box))

        x, rows = silent.thumb()
        line = silent.rail_rows()
        check("there is a rail", line, silent.box)
        if not line or not rows:
            return
        thumb = rows[-1] + 1 - rows[0]
        check("the thumb is whole on a silent track", len(rows) == thumb, rows)
        size = tcp.pixels(tcp.VOLUME_THUMB, scale)
        check("the thumb is as high as it was drawn", abs(thumb - size) <= 1, (thumb, size))
        behind = {silent.pixels[x, y] for y in line}
        check("behind the rail it has the colour of the rail", behind == {RAIL}, behind)
        edge = max(silent.pixels[x, rows[1]])
        check("its edge is brighter", edge > RAIL[0] + 25, (edge, RAIL))
        above = line[0] - rows[0]
        below = rows[-1] - line[-1]
        check("the rail crosses the middle of the thumb", abs(above - below) <= 1, (above, below))
        check("the thumb is clearly seen", len(line) <= MOST_OF_THUMB * thumb, (len(line), thumb))
        middle_of_line = (line[0] + line[-1] + 1) / 2
        middle_of_groove = (silent.top + silent.bottom) / 2
        check(
            "the rail is in the middle of the groove",
            abs(middle_of_line - middle_of_groove) <= 0.5,
            (middle_of_line, silent.box),
        )
        rows_wanted = tcp.LEVEL_ROWS[scale]
        check("it has the rows of the layout", len(line) == rows_wanted, len(line))

        reaper.lua(SOUND)
        time.sleep(2)
        master_loud, _, loud, compressed = sliders("loud")
        for name, slider in (("master", master_loud), ("loud", loud), ("compressor", compressed)):
            level = slider.level_rows()
            offset_of_line = [y - slider.top for y in level]
            wanted = [y - silent.top for y in line]
            inside = level and offset_of_line == wanted[: len(level)]
            check(f"{name}: the level fills the rail from above", inside, (offset_of_line, wanted))
            enough = len(level) >= len(line) / 2
            check(f"{name}: it has half of the rail or more", enough, (len(level), len(line)))
            other = slider.strange(slider.thumb()[0])
            check(f"{name}: no other line in the groove", not other, sorted(other)[:3])

        keys = Keys(reaper.d)
        volume = lambda number: float(
            reaper.lua(
                f"""local r = reaper local n = {number}
                return r.GetMediaTrackInfo_Value(n == 0 and r.GetMasterTrack(0) or r.GetTrack(0, n - 1), "D_VOL")"""
            )
        )
        middle_row = (line[0] + line[-1]) // 2 - silent.top
        for number, name, slider in ((MASTER, "master", master), (SILENT, "track", silent)):
            x, _ = slider.thumb()
            before = volume(number)
            results = []
            # on the line, and near the lower edge of the thumb
            for row in (middle_row, rows[-1] - silent.top - 1):
                y = slider.top + row
                keys.drag(x, y, x - round(20 * scale), y)
                results.append(volume(number))
                reaper.lua(
                    f"""local r = reaper local n = {number}
                    r.SetMediaTrackInfo_Value(n == 0 and r.GetMasterTrack(0) or r.GetTrack(0, n - 1), "D_VOL", {before})"""
                )
                time.sleep(0.5)
            check(f"{name}: dragged on the rail", results[0] < before * 0.8, (before, results))
            alike = abs(results[0] - results[1]) < 0.02
            check(f"{name}: ... as beside the rail", alike, results)


def main():
    report = Report("header level " + LOOK)
    for scale in (1, 1.25, 1.5, 2):
        check_scale(report, scale, 0)
    return report.end()


if __name__ == "__main__":
    sys.exit(main())
