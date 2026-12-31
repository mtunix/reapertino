#!/usr/bin/env python3
"""REAPER's own meter in the track headers, which the setup calls "simple": without the script that draws the level behind the
thumb (test_level_behind_thumb.py). It runs through the middle of the volume slider, at 100, 125, 150 and 200 %. Without a level a rail
stands there, and the thumb is whole. Gain reduction draws nothing, the master track looks the same, and the slider moves with the
mouse on the rail.
  python3 tests/test_header_level.py [classic|dark13] [folder for pictures]"""

from common import *
from PIL import Image

sys.path.insert(0, ROOT + "/theme")
from kit import Ctx
from parts import tcp

LOOK = (sys.argv + ["dark13"])[1]
OUT = sys.argv[2] if len(sys.argv) > 2 else None
WELL = tuple(tcp.look(Ctx(LOOK))["well"])
RAIL = tuple(tcp.look(Ctx(LOOK))["rail"])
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


def near(colour, other, tolerance=6):
    return max(abs(a - b) for a, b in zip(colour, other)) <= tolerance


def is_level(colour):
    red, green, blue = colour
    return green > 150 and red < 150 and blue < 150


class Slider:
    """the groove of one header in a picture of the screen"""

    def __init__(self, picture, left, right, top, bottom):
        """inside of these edges of the header the groove is the longest row in its colour"""
        self.pixels = picture.load()
        runs = [self._longest_run(left, right, y) + (y,) for y in range(top, bottom)]
        length = max(end - start for start, end, _ in runs)
        rows = [run for run in runs if run[1] - run[0] > length * 0.45]
        self.top, self.bottom = rows[0][2], rows[-1][2] + 1
        self.left = min(run[0] for run in rows)
        self.right = max(run[1] for run in rows)
        self.box = (self.left, self.top, self.right, self.bottom)
        self.picture = picture.crop(self.box)

    def _longest_run(self, left, right, y):
        """thumb and level may interrupt it"""
        dark = [x for x in range(left, right) if near(self.pixels[x, y], WELL, 2)]
        return (min(dark), max(dark) + 1) if len(dark) > (right - left) / 9 else (0, 0)

    def thumb(self):
        """(x of its middle, the rows in which it shows there)"""
        rail = self.rail_rows()
        above_rail = range(self.top, rail[0] if rail else (self.top + self.bottom) // 2)
        lighter = min(WELL) + 12
        grey = lambda x, y: min(self.pixels[x, y]) > lighter and not is_level(self.pixels[x, y])
        corner = (self.bottom - self.top) // 2
        inner = range(self.left + corner, self.right - corner)
        columns = [x for x in inner if any(grey(x, y) for y in above_rail)]
        middle = (min(columns) + max(columns)) // 2
        return middle, [y for y in range(self.top, self.bottom) if grey(middle, y)]

    def rail_rows(self):
        x = self.right - (self.bottom - self.top) // 2 - 1
        return [y for y in range(self.top, self.bottom) if near(self.pixels[x, y], RAIL, 2)]

    def level_rows(self):
        x = self.left + (self.bottom - self.top) // 2
        return [y for y in range(self.top, self.bottom) if is_level(self.pixels[x, y])]

    def strange(self, thumb):
        """colours beside the thumb that are neither groove nor rail nor level"""
        half = self.bottom - self.top
        inner = range(self.left + half // 2, self.right - half // 2)
        beside = [x for x in inner if abs(x - thumb) > half // 2]
        middle = range(self.top + 1, self.bottom - 1)
        colours = {self.pixels[x, y] for x in beside for y in middle}
        colours = {c for c in colours if not near(c, WELL, 2) and not near(c, RAIL, 2)}
        return {c for c in colours if c[1] < 120}


def check_scale(report, scale, offset):
    percent = f"{round(scale * 100)} %"
    check = lambda what, good, info="": report.check(f"{percent}: {what}", good, info)
    scaled = {"scale": scale} if scale != 1 else {}
    with installed(offset, variant=LOOK, size=(1920, 1200), more=["--no-level"], **scaled) as reaper:
        reaper.close_about()
        height = str(round(48 * scale))
        code = TRACKS.replace("HEIGHT", height).replace("MASTER", str(ACTION_SHOW_MASTER_TRACK))
        reaper.lua(code)
        time.sleep(1.5)

        def sliders(name):
            path = f"{OUT or reaper.dir}/level-{LOOK}-{round(scale * 100)}-{name}.png"
            reaper.shot(path)
            picture = Image.open(path).convert("RGB")
            found = []
            for number in (0, SILENT, LOUD, COMPRESSOR):
                # the place of a header, from the middle of the track list
                place = reaper.lua(f"""local r = reaper
                    local track = {number} == 0 and r.GetMasterTrack(0) or r.GetTrack(0, {number} - 1)
                    local at = function(x, y) return (r.GetTrackFromPoint(x, y)) == track
                      and ({{r.GetThingFromPoint(x, y)}})[2]:match("^%a*") == "tcp" end
                    local x = {round(480 * scale)}
                    local top = 0 while not at(x, top) do top = top + 1 assert(top < 1200) end
                    local bottom = top while at(x, bottom) do bottom = bottom + 1 end
                    local left = x while at(left - 1, top + 3) do left = left - 1 end
                    local right = x while at(right, top + 3) do right = right + 1 end
                    return left .. " " .. right .. " " .. top .. " " .. bottom""")
                left, right, top, bottom = map(int, place.split())
                before_pan = right - round(34 * scale)
                found.append(Slider(picture, (left + right) // 2, before_pan, top, bottom))
            return found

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
        for name, slider in zip(("master", "", "loud", "compressor"), sliders("loud")):
            if not name:
                continue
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
        for number, name, slider in ((0, "master", master), (SILENT, "track", silent)):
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
