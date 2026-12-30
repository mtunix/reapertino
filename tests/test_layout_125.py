#!/usr/bin/env python3
"""The layout for 125 %: from which scale of the screen on REAPER takes it, that new tracks have two rows in it, that it can be chosen
by hand, and that every button and icon in it is sharp. Sharp means that the screen shows the picture for 125 % pixel by pixel: when an element is only one pixel wider or
narrower than its picture, REAPER stretches it and the letters get blurred.
  python3 tests/test_layout_125.py [classic|dark13] [folder for pictures]"""

import io, zipfile

from common import *
from PIL import Image

LOOK = (sys.argv + ["dark13"])[1]
OUT = sys.argv[2] if len(sys.argv) > 2 else None
THEME = "ReaPertinoClassic" if LOOK == "classic" else "ReaPertinoDark13"
# scale of the screen -> width of the button M in the layout that REAPER takes
M_WIDTH = {100: 18, 125: 23, 150: 27}
TAKEN = {1.1: 100, 1.15: 125, 1.3: 125, 1.35: 150}
ACTION_SHOW_MASTER_TRACK = 40075
ACTION_SHOW_VOLUME_ENVELOPE = 40406
NEW_TRACK = {
    100: 44,
    125: 55,
    150: 66,
}  # its height, see tcp_heights in theme/rtconfig/1-settings.txt
HIGH = 100  # height of the tracks at 100 %, so that all three rows are there

# element -> how the names of its pictures begin. One of them is on the screen
HEADER = {
    "tcp.mute": "track_mute_o",
    "tcp.solo": "track_solo_o",
    "tcp.recarm": "track_recarm_",
    "tcp.recmon": "track_monitor_",
    "tcp.env": "track_env",
    "tcp.fx": "track_fx_",
    "tcp.fxbyp": "track_fx",
    "tcp.io": "track_io",
    "tcp.phase": "track_phase_",
    "envcp.arm": "envcp_arm_",
    "envcp.hide": "envcp_hide",
}
STRIP = {
    "mcp.mute": "mcp_mute_o",
    "mcp.solo": "mcp_solo_o",
    "mcp.recarm": "mcp_recarm_",
    "mcp.recmon": "mcp_monitor_",
    "mcp.fx": "mcp_fx_",
    "mcp.env": "mcp_env",
}
# they touch each other, without a gap and without lying on top of each other
NEIGHBOURS = (
    ("tcp.mute", "tcp.solo"),
    ("tcp.recarm", "tcp.recmon"),
    ("tcp.fx", "tcp.fxbyp"),
    ("mcp.recarm", "mcp.recmon"),
)
STRIPS = {1: ("125%", "125"), 2: ("Narrow 125%", "narrow125"), 3: ("Wide 125%", "wide125")}
NAMES = {1: ("Kick", "kick"), 2: ("Lead Guitar", "guitar"), 3: ("Grand Piano", "piano")}

SCENE = """
local r = reaper
local names = { NAMES }
for i, name in ipairs(names) do
  r.InsertTrackAtIndex(i - 1, true)
  local track = r.GetTrack(0, i - 1)
  r.GetSetMediaTrackInfo_String(track, "P_NAME", name, true)
  r.SetMediaTrackInfo_Value(track, "I_CUSTOMCOLOR", r.ColorToNative(90, 160, 220) | 0x1000000)
  r.SetMediaTrackInfo_Value(track, "I_HEIGHTOVERRIDE", TRACK_H)
end
r.SetOnlyTrackSelected(r.GetTrack(0, 0))
r.Main_OnCommand(ENVELOPE, 0)
r.Main_OnCommand(40297, 0) -- no track is selected
r.TrackList_AdjustWindows(false)
"""

# "track element left top right bottom" for each element of our tracks
SCAN = """
local r = reaper
local found, names = {}, {}
for y = 0, HEIGHT - 1 do
  for x = 0, WIDTH - 1 do
    local track, thing = r.GetThingFromPoint(x, y)
    if track and thing ~= "" and thing ~= "arrange" then
      local name = math.floor(r.GetMediaTrackInfo_Value(track, "IP_TRACKNUMBER")) .. " " .. thing:match("^%S+")
      local box = found[name]
      if not box then
        box = { x, y, x, y }
        found[name] = box
        names[#names + 1] = name
      end
      box[1], box[3] = math.min(box[1], x), math.max(box[3], x)
      box[4] = y
    end
  end
end
for i, name in ipairs(names) do names[i] = name .. " " .. table.concat(found[name], " ") end
return table.concat(names, "\\n")
"""


def scan(reaper, width, height):
    """{(track, element): (left, top, right, bottom)}"""
    code = SCAN.replace("WIDTH", str(width)).replace("HEIGHT", str(height))
    boxes = {}
    for line in reaper.lua(code, 90).splitlines():
        track, name, left, top, right, bottom = line.split()
        boxes[int(track), name] = (int(left), int(top), int(right) + 1, int(bottom) + 1)
    return boxes


def width_of_m(reaper):
    """of the first track. Only the pixels that are needed, so it is quick"""
    return int(
        reaper.lua(
            """local r = reaper
            local function is_m(x, y) return ({ r.GetThingFromPoint(x, y) })[2] == "tcp.mute" end
            for y = 60, 600, 4 do
              for x = 200, 700, 4 do
                if is_m(x, y) then
                  local left, right = x, x
                  while is_m(left - 1, y) do left = left - 1 end
                  while is_m(right + 1, y) do right = right + 1 end
                  return right - left + 1
                end
              end
            end
            return 0"""
        )
    )


def scene(reaper, scale):
    names = ", ".join(f'"{name}"' for name, _ in NAMES.values())
    code = SCENE.replace("NAMES", names).replace("TRACK_H", str(round(HIGH * scale)))
    reaper.lua(code.replace("ENVELOPE", str(ACTION_SHOW_VOLUME_ENVELOPE)))
    time.sleep(1.5)


class Pictures:
    """those of the theme"""

    def __init__(self):
        self.zip = zipfile.ZipFile(f"{ROOT}/dist/ColorThemes/{THEME}.ReaperThemeZip")
        self.names = self.zip.namelist()

    def named(self, folder, start):
        """{name: picture} of all whose name begins so, without the empty ones that lie over a button"""
        path = f"{THEME}/{folder}/{start}" if folder else f"{THEME}/{start}"
        return {
            os.path.basename(name): Image.open(io.BytesIO(self.zip.read(name))).convert("RGBA")
            for name in self.names
            if name.startswith(path) and not name.endswith("_ol.png")
        }


def largest_difference(picture, other):
    pairs = zip(picture.tobytes(), other.tobytes())
    return max(abs(a - b) for a, b in pairs)


def on_ground(picture, colour):
    ground = Image.new("RGBA", picture.size, (*colour, 255))
    ground.alpha_composite(picture)
    return ground.convert("RGB")


def shown_picture(screen, box, candidates):
    """the name of the picture that is on the screen as it is, or the sizes. Only the first of its three states"""
    left, top, right, bottom = box
    # above and below the element: at its sides may be another button
    grounds = {screen.getpixel((x, y)) for x in (left, right - 1) for y in (top - 2, bottom + 1)}
    shown = screen.crop(box)
    sizes = set()
    for name, states in candidates.items():
        picture = states.crop((0, 0, states.width // 3, states.height))
        sizes.add(picture.size)
        if picture.size == shown.size and any(
            largest_difference(on_ground(picture, ground), shown) <= 3 for ground in grounds
        ):
            return name
    return f"none: {shown.size} on the screen, pictures {sorted(sizes)}"


def is_shown(screen, area, picture):
    """whether an icon stands somewhere in this area exactly as it is, on a tile in one colour"""
    region = screen.crop(area)
    colours = sorted(region.getcolors(region.width * region.height), reverse=True)
    tiles = [colour for _, colour in colours if max(colour) - min(colour) > 80][:3]
    for tile in tiles:
        wanted = on_ground(picture, tile)
        corners = [(x, y) for x in range(0, picture.width, 5) for y in range(0, picture.height, 5)]
        for top in range(region.height - picture.height + 1):
            for left in range(region.width - picture.width + 1):
                close = all(
                    abs(a - b) <= 3
                    for x, y in corners
                    for a, b in zip(region.getpixel((left + x, top + y)), wanted.getpixel((x, y)))
                )
                if close:
                    box = (left, top, left + picture.width, top + picture.height)
                    if largest_difference(region.crop(box), wanted) <= 3:
                        return True
    return False


def check_taken(report):
    for scale, layout in TAKEN.items():
        with installed(0, variant=LOOK, size=(1600, 900), scale=scale) as reaper:
            reaper.close_about()
            reaper.lua("reaper.InsertTrackAtIndex(0, true) reaper.TrackList_AdjustWindows(false)")
            height = float(
                reaper.lua("return reaper.GetMediaTrackInfo_Value(reaper.GetTrack(0, 0), 'I_TCPH')")
            )
            reaper.lua("reaper.DeleteTrack(reaper.GetTrack(0, 0))")
            scene(reaper, scale)
            width = width_of_m(reaper)
            percent = round(scale * 100)
            report.check(
                f"a screen at {percent} % gets the layout for {layout} %",
                width == M_WIDTH[layout],
                width,
            )
            fits = height == NEW_TRACK[layout]
            report.check(f"... and new tracks as high as at {layout} %", fits, height)


def check_toolbars(report):
    """REAPER shows only those pictures of toolbars as they are whose size is a multiple of 5 pixels, see toolbar_states in theme/kit.py"""
    folder = f"{ROOT}/dist/toolbar_icons{'' if LOOK == 'classic' else '-dark13'}/125"
    icons = [
        Image.open(f"{folder}/{name}") for name in os.listdir(folder) if "_indent_" not in name
    ]
    icons += Pictures().named("125", "toolbar_").values()
    wrong = {icon.size for icon in icons if icon.width % 15 or icon.height % 5}
    report.check("toolbars: REAPER does not stretch the pictures", icons and not wrong, wrong)


def check_by_hand(report):
    with installed(0, variant=LOOK, size=(1600, 900)) as reaper:
        reaper.close_about()
        scene(reaper, 1.25)
        report.check("a screen at 100 % keeps its layout", width_of_m(reaper) == M_WIDTH[100])
        for panel in ("tcp", "mcp", "envcp", "trans"):
            names = reaper.lua(
                f"""local names = {{}}
                for i = 0, 99 do
                  local found, name = reaper.ThemeLayout_GetLayout("{panel}", i)
                  if not found then break end
                  names[#names + 1] = name
                end
                return table.concat(names, "|")"""
            ).split("|")
            wanted = {"125%"} | ({"Narrow 125%", "Wide 125%"} if panel == "mcp" else set())
            report.check(f"{panel}: the layout is in REAPER's menu", wanted <= set(names), names)
        reaper.lua('reaper.ThemeLayout_SetLayout("tcp", "125%") reaper.ThemeLayout_RefreshAll()')
        time.sleep(1)
        width = width_of_m(reaper)
        report.check("the layout can be chosen by hand", width == M_WIDTH[125], width)


def check_sharp(report):
    pictures = Pictures()
    size = (1700, 1400)
    with installed(0, variant=LOOK, size=size, scale=1.25, ini={"dockheight": 740}) as reaper:
        reaper.close_about()
        scene(reaper, 1.25)
        for track, (layout, _) in STRIPS.items():
            reaper.lua(
                f"""reaper.GetSetMediaTrackInfo_String(reaper.GetTrack(0, {track - 1}), "P_MCP_LAYOUT", "{layout}", true)"""
            )
        time.sleep(1.5)
        reaper.xkey("move:5,5")
        path = f"{OUT or reaper.dir}/layout-125-{LOOK}.png"
        reaper.shot(path)
        screen = Image.open(path).convert("RGB")
        boxes = scan(reaper, *size)

        def check_buttons(place, track, buttons, folder):
            for element, start in buttons.items():
                box = boxes.get((track, element))
                if not report.check(f"{place}: {element} is there", box):
                    continue
                name = shown_picture(screen, box, pictures.named(folder, start))
                sharp = not name.startswith("none")
                report.check(f"{place}: {element} is shown as it was drawn", sharp, name)

        check_buttons("header", 1, HEADER, "125")
        for track, (layout, folder) in STRIPS.items():
            place = f"strip {layout}"
            check_buttons(place, track, STRIP, folder)
            left, _, right, _ = boxes[track, "mcp.mute"]
            right = boxes[track, "mcp.solo"][2]
            fader = boxes[track, "mcp.volume"]
            icon = pictures.named(folder, f"reapertino_sym_{NAMES[track][1]}.png")
            area = (left, boxes[track, "mcp.env"][3], right, fader[1])
            there = is_shown(screen, area, next(iter(icon.values())))
            report.check(f"{place}: the icon is shown as it was drawn", there)

            # the lists have no picture of their own that says how wide they are
            slots = boxes[track, "mcp.fxlist"]
            lined = (slots[0], slots[2]) == (left, right)
            report.check(f"{place}: the slots are as wide as the buttons", lined, slots)
            edges = {boxes[track, name][2] for name in ("mcp.solo", "mcp.recmon", "mcp.env")}
            report.check(f"{place}: the buttons end at one line", len(edges) == 1, edges)
            edges = {boxes[track, name][0] for name in ("mcp.mute", "mcp.env")}
            report.check(f"{place}: the buttons begin at one line", len(edges) == 1, edges)

        left, top, _, bottom = boxes[1, "tcp.mute"]
        area = (left - 60, top - 40, left, bottom)
        icon = pictures.named("125", "reapertino_sym_kick.png")
        there = is_shown(screen, area, next(iter(icon.values())))
        report.check("header: the icon is shown as it was drawn", there)

        for first, second in NEIGHBOURS:
            for track in STRIPS if first.startswith("mcp") else (1,):
                a, b = boxes[track, first], boxes[track, second]
                # what lies on top hides the edge of the other one, so both must have their full width
                report.check(f"track {track}: {first} and {second} touch", a[2] == b[0], (a, b))


def main():
    report = Report("layout 125 " + LOOK)
    check_taken(report)
    check_toolbars(report)
    check_by_hand(report)
    check_sharp(report)
    return report.end()


if __name__ == "__main__":
    sys.exit(main())
