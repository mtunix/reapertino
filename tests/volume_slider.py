"""The volume slider of a track header in a picture of the screen. For test_header_level.py (REAPER's own meter) and
test_level_behind_thumb.py (our level). Both get the look as their first argument."""

from common import *

sys.path.insert(0, ROOT + "/theme")
from kit import Ctx
from parts import tcp

LOOK = (sys.argv + ["dark13"])[1]
WELL = tuple(tcp.look(Ctx(LOOK))["well"])
RAIL = tuple(tcp.look(Ctx(LOOK))["rail"])
MASTER = 0  # the number of the master track, the others begin at 1

# in the middle of the track list a header is searched from the top. NUMBER, X: which track, and where to search
FIND_HEADER = """
local r = reaper
local track = NUMBER == 0 and r.GetMasterTrack(0) or r.GetTrack(0, NUMBER - 1)
local function is_there(x, y)
  local _, thing = r.GetThingFromPoint(x, y)
  return r.GetTrackFromPoint(x, y) == track and thing:match("^%a*") == "tcp"
end
local top = 0
while not is_there(X, top) do
  top = top + 1
  assert(top < 5000, "no such header")
end
local left, right, bottom = X, X, top
while is_there(X, bottom) do bottom = bottom + 1 end
while is_there(left - 1, top + 3) do left = left - 1 end
while is_there(right, top + 3) do right = right + 1 end
return left .. " " .. top .. " " .. right .. " " .. bottom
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


def slider_of(reaper, picture, number, scale):
    """the slider of this track in a picture that was just taken. Its header is (left, top, right, bottom)"""
    code = FIND_HEADER.replace("NUMBER", str(number)).replace("X", str(round(480 * scale)))
    left, top, right, bottom = map(int, reaper.lua(code).split())
    before_pan = right - round(34 * scale)
    slider = Slider(picture, (left + right) // 2, before_pan, top, bottom)
    slider.header = (left, top, right, bottom)
    return slider
