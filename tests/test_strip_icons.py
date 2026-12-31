#!/usr/bin/env python3
"""The track icons in normal, narrow and wide channel strips are sharp at 100, 125, 150 and 200 %: the screen shows the picture for this
scale pixel by pixel. Narrow and wide strips have folders of their own. What is missing there REAPER takes from the pictures for 100 %
and makes it larger.
  python3 tests/test_strip_icons.py [classic|dark13] [folder for pictures]"""

from common import *
from PIL import Image
from test_layout_125 import LOOK, OUT, Pictures, is_shown, scan

LAYOUTS = ("", "Narrow", "Wide")
# name of a track -> its icon. A name without an icon of its own gets the tile for audio, which the mixer has in a larger size
ICONS = {"Kick": "kick", "Grand Piano": "piano", "Xyz": "m_audio"}
SELECTED = (
    "_sel" if LOOK == "classic" else "_strip"
)  # the icons on the lighter ground of a selected strip
SCALES = (1, 1.25, 1.5, 2)

ADD_TRACK = """
local r = reaper
local index = r.CountTracks(0)
r.InsertTrackAtIndex(index, true)
local track = r.GetTrack(0, index)
r.GetSetMediaTrackInfo_String(track, "P_NAME", "<name>", true)
r.GetSetMediaTrackInfo_String(track, "P_MCP_LAYOUT", "<layout>", true)
r.SetMediaTrackInfo_Value(track, "I_CUSTOMCOLOR", r.ColorToNative(90, 160, 220) | 0x1000000)
"""


def check_scale(report, pictures, scale):
    size = (round(1300 * scale), round(900 * scale))
    percent = round(scale * 100)
    folder = "" if scale == 1 else f"{percent}/"
    scaled = {"scale": scale} if scale != 1 else {}
    dock = {"dockheight": round(560 * scale)}
    with installed(0, variant=LOOK, size=size, ini=dock, **scaled) as reaper:
        reaper.close_about()
        for layout in LAYOUTS:
            for name in ICONS:
                reaper.lua(ADD_TRACK.replace("<name>", name).replace("<layout>", layout))
        # 40297: no track is selected, 40296: all are
        for action, ending, state in ((40297, "", "strip"), (40296, SELECTED, "selected strip")):
            reaper.lua(f"reaper.Main_OnCommand({action}, 0) reaper.TrackList_AdjustWindows(false)")
            reaper.xkey("move:5,5")
            time.sleep(1.5)
            path = f"{OUT or reaper.dir}/strip-icons-{LOOK}-{percent}{ending}.png"
            reaper.shot(path)
            screen = Image.open(path).convert("RGB")
            boxes = scan(reaper, *size)
            track = 0
            for layout in LAYOUTS:
                for icon in ICONS.values():
                    track += 1
                    file = f"reapertino_sym{ending}_{icon}.png"
                    picture = pictures.named(folder.rstrip("/"), file)[file]
                    left, right = boxes[track, "mcp.mute"][0], boxes[track, "mcp.solo"][2]
                    area = (left, boxes[track, "mcp.env"][3], right, boxes[track, "mcp.volume"][1])
                    place = f"{percent} %, {layout or 'Normal'} {state}"
                    sharp = is_shown(screen, area, picture)
                    report.check(f"{place}: the icon {icon} is shown as it was drawn", sharp)


def main():
    report = Report("strip icons " + LOOK)
    pictures = Pictures()
    for scale in SCALES:
        check_scale(report, pictures, scale)
    return report.end()


if __name__ == "__main__":
    sys.exit(main())
