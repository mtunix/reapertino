#!/usr/bin/env python3
"""Rare states in which something in the track headers or in the mixer was cut off, hidden or could not be read: stereo and dual pan,
bright track colours, a narrow track list, track alternatives, the curve of the Velocity Processor, heights of the mixer between two rows, and
Stereo Out in narrow and wide strips.
  python3 tests/test_look_corners.py [classic|dark13] [1|1.25|1.5|2]"""

from common import *
from PIL import Image

LOOK = (sys.argv + ["dark13"])[1]
SCALE = float((sys.argv + ["", "1"])[2] or 1)
WINDOW = (2000, 1300)
ACTION_SHOW_MIXER = 40078
ACTION_DOCK_MIXER = 40083
ACTION_SHOW_MASTER_TRACK = 40075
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
            left, top, width, height = map(int, line.split() or [0] * 4)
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


def overlap(a, b):
    return min(a[2], b[2]) > max(a[0], b[0]) and min(a[3], b[3]) > max(a[1], b[1])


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


def contrast(a, b):
    a, b = light(a), light(b)
    return (max(a, b) + 0.05) / (min(a, b) + 0.05)


def check_numbers(stage):
    """the number of a track can be read on every track colour"""
    stage.track_heights(44)
    image = stage.picture()
    for track, (colour, _) in enumerate(TRACKS, 1):
        left, top, right, bottom = stage.places(track, "tcp.trackidx")["tcp.trackidx"]
        field = image.crop((left, top, right, bottom))
        ground = field.getpixel((field.width - 2, 1))
        clear = max(contrast(ink, ground) for _, ink in field.getcolors(10000))
        stage.report.check(f"the number on the colour {colour}", clear >= 4, round(clear, 1))


def check_narrow_list(stage):
    """without the column of the icons nothing lies on the buttons"""
    buttons = ("tcp.env", "tcp.fx", "tcp.mute", "tcp.solo", "tcp.label")
    stage.run("r.SetOnlyTrackSelected(T(3))")
    stage.track_heights(72)
    for stacks in (False, True):
        stage.run(f'r.SetMediaTrackInfo_Value(T(1), "I_FOLDERDEPTH", {int(stacks)})')
        for width in (160, 200, 230, 300):
            stage.list_width(width)
            at = stage.places(3, "tcp.folder", *buttons)
            what = f"{width} wide, {'with' if stacks else 'without'} a stack"
            folder = at.pop("tcp.folder", None)
            hidden = [name for name, place in at.items() if folder and overlap(folder, place)]
            stage.report.check(f"{what}: Make a stack lies on nothing", not hidden, hidden)
            there = bool(folder) == (width >= 240)
            stage.report.check(f"{what}: Make a stack is there or not", there, folder)


ALTERNATIVES = """
r.SetOnlyTrackSelected(T(NUMBER))
r.CreateNewMIDIItemInProj(T(NUMBER), 10, 1000)
for _, command in ipairs { "DUPLICATE", "SHOW" } do
  r.Main_OnCommand(r.NamedCommandLookup("_RSREAPERTINO_ALTERNATIVE_" .. command), 0)
end
r.GetSet_ArrangeView2(0, true, 0, 0, 0, 20)
r.SelectAllMediaItems(0, false)
r.UpdateArrange()
"""
# where the inactive one of a track can be seen: the middle of its rows
INACTIVE = """
local first, last
for y = TOP, BOTTOM do
  local item = r.GetItemFromPoint(X, y, true)
  if item and r.GetMediaItemInfo_Value(item, "C_LANEPLAYS") == 0 then
    first, last = first or y, y
  end
end
return first and (first + last) // 2 or 0
"""


def lane_name_begin(stage, name, right, y):
    """the first x of this name of the first lane, which ends at a button"""
    stage.run(f'r.GetSetMediaTrackInfo_String(T(4), "P_LANENAME:0", "{name}", true)')
    stage.run("r.TrackList_AdjustWindows(false)")  # REAPER 7.18 does not draw it on its own
    time.sleep(0.5)
    image = stage.picture()
    left, button, half = right - round(75 * SCALE), right - round(24 * SCALE), round(8 * SCALE)
    ground = light(image.getpixel((button, y)))
    for x in range(left, button):
        if any(abs(light(image.getpixel((x, y + i))) - ground) > 0.05 for i in range(-half, half)):
            return x
    return None


def check_alternatives(stage):
    """shown track alternatives: the inactive ones can be seen on tracks of every colour, and so can their names"""
    stage.track_heights(66)
    list_right = stage.places(4, "tcp.size")["tcp.size"][2]
    stage.run('r.SetMediaTrackInfo_Value(T(4), "I_CUSTOMCOLOR", 0)')
    for track, colour in ((3, "a dark"), (4, "no")):
        stage.run(ALTERNATIVES.replace("NUMBER", str(track)))
        time.sleep(1)
        at = stage.places(track, "tcp.size", "tcp.pan", "tcp.custom.letter_do")
        _, top, _, bottom = at["tcp.size"]
        # the region begins in the middle of the tracks area
        before_region, x = list_right + (WINDOW[0] - list_right) // 4, WINDOW[0] - 60
        find = INACTIVE.replace("X", str(x)).replace("TOP", str(top))
        y = int(stage.run(find.replace("BOTTOM", str(bottom))))
        image = stage.picture()
        clear = contrast(image.getpixel((x, y)), image.getpixel((before_region, y)))
        what = f"an inactive alternative on a track with {colour} colour"
        stage.report.check(f"{what} can be seen", y > 0 and clear >= 1.6, (y, round(clear, 2)))
        above = at["tcp.custom.letter_do"][3] < at["tcp.pan"][1]
        stage.report.check("... its letter does not touch the knob", above, at)
    first_lane = top + (bottom - top) // 4
    border = lane_name_begin(stage, "WWWWWWWWWWWW", list_right, first_lane)
    name = lane_name_begin(stage, "Final", list_right, first_lane)
    whole = border and name and name > border + 1
    stage.report.check("a name of five letters is whole", whole, (border, name))


def check_velocity_grid(stage):
    """the lines behind the curve of the Velocity Processor"""
    folder = "panels-dark13" if LOOK == "dark13" else "panels"
    with open(f"{ROOT}/dist/{folder}/reapertino_midi_colours.jsfx-inc") as f:
        colours = dict(re.findall(r"(look_\w+) = 0x(\w+);", f.read()))
    line, field = (tuple(bytes.fromhex(colours[name])) for name in ("look_grid", "look_field"))
    if LOOK == "dark13":
        clear = contrast(line, field)
        stage.report.check("the grid can be seen on its field", clear >= 1.3, round(clear, 2))
    stage.run(
        """local effect = r.TrackFX_AddByName(T(1), "JS: Velocity Processor (ReaPertino)", false, -1)
        r.TrackFX_Show(T(1), effect, 3)"""
    )
    time.sleep(1.5)
    count = sum(pixel == line for pixel in stage.picture().getdata())
    stage.report.check("the Velocity Processor draws it", count > 1000, count)
    stage.run("r.TrackFX_Delete(T(1), 0)")


def check_mixer(stage):
    """at each height of the mixer there is a way to the plug-ins: the button Audio FX or the lists"""
    stage.run(f"r.Main_OnCommand({ACTION_SHOW_MIXER}, 0)")
    time.sleep(0.5)
    stage.run(f"r.Main_OnCommand({ACTION_DOCK_MIXER}, 0)")
    time.sleep(0.5)
    seen = set()
    for height in range(300, 420, 5):
        size = f"{round(700 * SCALE)}, {round(height * SCALE)}"
        stage.run(
            f'r.BR_Win32_SetWindowPos(r.BR_Win32_GetMixerHwnd(), "HWND_TOP", 0, 0, {size}, 0)'
        )
        time.sleep(0.3)
        found = stage.run(
            f"""local found = {{}}
            for y = 0, {round(200 * SCALE)} do
              local _, thing = r.GetThingFromPoint({round(30 * SCALE)}, y)
              local name = thing:match("^mcp%.(%a+)")
              if name == "fx" or name == "fxlist" then found[name] = true end
            end
            return (found.fx and "button " or "") .. (found.fxlist and "list" or "")"""
        ).strip()
        seen.add(found)
        stage.report.check(f"mixer {height} high: a way to the plug-ins", found != "", found)
    stage.report.check(
        "low mixers have the button, high ones the list", len(seen - {""}) >= 2, seen
    )


def dark_columns(image, place):
    """how wide the dark block of a meter is, without its frame"""
    left, top, right, bottom = place
    y = (top + 3 * bottom) // 4
    row = [sum(image.getpixel((x, y))) for x in range(left - 2, right + 2)]
    middle = (min(row) + max(row)) / 2
    return sum(v < middle for v in row)


def menu_place(stage, mute):
    """REAPER does not tell the place of this button, so look above M"""
    left, top, right, bottom = mute
    return tuple(
        int(v)
        for v in stage.run(
            f"""local x1, y1, x2, y2 = 9999, 9999, 0, 0
            for y = {2 * top - bottom - 9}, {top} do for x = {left - 30}, {left + 4 * (right - left)} do
              local _, thing = r.GetThingFromPoint(x, y)
              if thing == "master.mcp.menubutton" then
                x1, y1, x2, y2 = math.min(x1, x), math.min(y1, y), math.max(x2, x + 1), math.max(y2, y + 1)
              end
            end end
            return x1 .. " " .. y1 .. " " .. x2 .. " " .. y2"""
        ).split()
    )


def check_master(stage):
    """the strip Stereo Out in each width: its meter covers nothing, and it looks like that of a track"""
    size = f"{round(700 * SCALE)}, {round(500 * SCALE)}"
    stage.run(f'r.BR_Win32_SetWindowPos(r.BR_Win32_GetMixerHwnd(), "HWND_TOP", 0, 0, {size}, 0)')
    for layout in ("", "Narrow", "Wide"):
        stage.run(
            f"""for _, panel in ipairs {{ "mcp", "master_mcp" }} do r.ThemeLayout_SetLayout(panel, "{layout}") end
            r.ThemeLayout_RefreshAll()"""
        )
        time.sleep(1)
        what = f"Stereo Out, {layout or 'Normal'}"
        at = stage.places(0, "mcp.meter", "mcp.volume", "mcp.volume.label", "mcp.mute")
        if not stage.report.check(f"{what}: all is there", len(at) == 4, at):
            continue
        meter = at.pop("mcp.meter")
        at["menu"] = menu_place(stage, at["mcp.mute"])
        heights = [at[name][3] - at[name][1] for name in ("menu", "mcp.mute")]
        stage.report.check(f"{what}: the menu button is whole", heights[0] == heights[1], heights)
        covered = [name for name, place in at.items() if overlap(meter, place)]
        stage.report.check(f"{what}: the meter covers nothing", not covered, (meter, at))
        if layout == "Narrow":
            image = stage.picture()
            track = stage.places(3, "mcp.meter")["mcp.meter"]
            blocks = dark_columns(image, meter), dark_columns(image, track)
            same = abs(blocks[0] - blocks[1]) <= 1
            stage.report.check(f"{what}: the bars are as in a track", same, blocks)


def check_master_name(stage):
    """the track list calls the master Stereo Out, too, and a click there selects it"""
    stage.run(f"r.Main_OnCommand({ACTION_SHOW_MASTER_TRACK}, 0) r.SetOnlyTrackSelected(T(3))")
    time.sleep(0.5)
    at = stage.places(0, "tcp.label", "tcp.mute")
    stage.report.check("not REAPER's name MASTER", "tcp.label" not in at, at)
    # REAPER does not tell the place of our own title: it stands above M
    left, top, right, bottom = at["tcp.mute"]
    height = bottom - top
    field = stage.picture().crop((left, top - height, left + 4 * (right - left), top - 2))
    lights = [sum(colour) for _, colour in field.getcolors(10000)]
    stage.report.check("a title in its place", max(lights) - min(lights) > 300, lights[:9])
    stage.keys.click(left + 10, top - height // 2)
    time.sleep(0.3)
    selected = stage.run("return tostring(r.IsTrackSelected(T(0)))")
    stage.report.check("a click on it selects the master", selected == "true", selected)
    stage.run(f"r.Main_OnCommand({ACTION_SHOW_MASTER_TRACK}, 0)")


def main():
    report = Report(f"look corners {LOOK} {SCALE:g}")
    scaled = {"scale": SCALE} if SCALE != 1 else {}
    with installed(0, variant=LOOK, size=WINDOW, **scaled) as reaper:
        reaper.close_about()
        stage = Stage(reaper, report)
        rows = ", ".join("{ %d, %d, %d, %d }" % (*colour, mode) for colour, mode in TRACKS)
        stage.run(MAKE.replace("ROWS", rows).replace("MIXER", str(ACTION_SHOW_MIXER)))
        time.sleep(1)
        check_two_knobs(stage)
        check_numbers(stage)
        check_narrow_list(stage)
        check_master_name(stage)
        check_alternatives(stage)
        check_velocity_grid(stage)
        check_mixer(stage)
        check_master(stage)
    return report.end()


if __name__ == "__main__":
    sys.exit(main())
