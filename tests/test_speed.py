#!/usr/bin/env python3
"""What the helper in the background costs in a large project. Time on a shared computer says little, so this counts how often REAPER is asked for
the expensive things instead: the levels in the track headers make it draw the whole track list anew, and with 300 tracks that takes 6 ms.
  python3 tests/test_speed.py"""

from common import *

TRACKS = 300
SOUNDING_ABOVE, SOUNDING_BELOW = 2, TRACKS - 5  # numbers of tracks
SECONDS = 2.5

BUILD = f"""
local r = reaper
r.PreventUIRefresh(1)
for i = 1, {TRACKS} do
  r.InsertTrackAtIndex(i - 1, false)
end
r.PreventUIRefresh(-1)
r.TrackList_AdjustWindows(false)
function sound(number, on)
  local track = r.GetTrack(0, number - 1)
  if on then
    r.TrackFX_AddByName(track, "JS: Tone Generator", false, -1)
    -- the level goes up and down
    r.TrackFX_AddByName(track, "JS: Tremolo", false, -1)
  else
    r.SetMediaTrackInfo_Value(track, "B_MUTE", 1)
  end
end
"""
# All scripts that REAPER starts by itself share one Lua state, so the helper calls these functions
COUNT = """
local r = reaper
local adjust = r.TrackList_AdjustWindows
drawn, taken, slowness = 0, 0, 0
r.TrackList_AdjustWindows = function(...)
  local begin = r.time_precise()
  adjust(...)
  while r.time_precise() < begin + slowness do end
  drawn, taken = drawn + 1, taken + r.time_precise() - begin
end
"""


def drawings(reaper, slowness=0):
    """(how often the track list was drawn in a second, which part of the time that took). slowness: it takes at least so many seconds"""
    reaper.lua(f"drawn, taken, slowness = 0, 0, {slowness}")
    start = time.time()
    time.sleep(SECONDS)
    drawn, taken = map(float, reaper.lua('return drawn .. " " .. taken').split())
    seconds = time.time() - start
    reaper.lua("slowness = 0")
    return drawn / seconds, taken / seconds


def main():
    report = Report("speed")
    with installed() as reaper:
        reaper.close_about()
        reaper.lua(BUILD)
        time.sleep(1.5)
        reaper.lua(COUNT)
        often, _ = drawings(reaper)
        report.check("silence: the track list is not drawn anew", often == 0, often)

        reaper.lua(f"sound({SOUNDING_BELOW}, true)")
        time.sleep(1)
        often, _ = drawings(reaper)
        report.check("... nor for the level of a track below the window", often == 0, often)

        reaper.lua(f"sound({SOUNDING_ABOVE}, true)")
        time.sleep(1)
        often, _ = drawings(reaper)
        report.check("a level that is seen moves", often >= 4, often)
        often, part = drawings(reaper, slowness=0.04)
        good = part < 0.15 and often >= 1
        report.check(
            "... but it never takes more than a small part of the time", good, (often, part)
        )

        # REAPER keeps the last level of a track that is not told any more
        reaper.lua(f"sound({SOUNDING_ABOVE}, false)")
        time.sleep(3)
        often, _ = drawings(reaper)
        report.check("... and it comes to rest after the sound", often == 0, often)
    return report.end()


if __name__ == "__main__":
    sys.exit(main())
