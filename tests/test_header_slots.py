#!/usr/bin/env python3
"""The columns with plug-ins and sends at the right of the track headers, which REAPER's options "Show FX inserts in TCP" and "Show
sends in TCP" switch on: from which width of the track list on, at 100, 125, 150 and 200 %, and that nothing lies under them.
  python3 tests/test_header_slots.py [classic|dark13] [folder for pictures]"""

from common import *
from PIL import Image

sys.path.insert(0, ROOT + "/theme")
from kit import pixels
from parts import tcp

LOOK = (sys.argv + ["dark13"])[1]
OUT = sys.argv[2] if len(sys.argv) > 2 else None
ACTION_SHOW_INSERTS = 40302
ACTION_SHOW_SENDS = 40677
ACTION_SHOW_MASTER_TRACK = 40075
# at 100 %, as in theme/rtconfig/5-tracks.txt
WIDTH_FOR_COLUMN, WIDTH_FOR_BOTH = 480, 584
COLUMN_STEP, COLUMN_SPACE = 104, 9
SLOT_HEIGHT = 18
MODES = {"off": (0, 0), "both": (1, 1), "inserts": (1, 0), "sends": (0, 1)}
COLUMNS = {"tcp.fxlist": "inserts", "tcp.sendlist": "sends"}
STACK, IN_STACK, LOWEST, HIGH, ONE_ROW, TARGET = 1, 2, 3, 4, 5, 6
TRACKS = range(1, 7)

SCENE = """
local r = reaper
local function T(i) return r.GetTrack(0, i - 1) end
local long = "A track with a name that is much longer than any header in this test is wide, whatever the screen, and it goes on and on"
local rows = { { 48, 1 }, { 72, -1 }, { 38, 0 }, { 150, 0 }, { 30, 0 }, { 48, 0 } }
for i, row in ipairs(rows) do
  r.InsertTrackAtIndex(i - 1, false)
  r.GetSetMediaTrackInfo_String(T(i), "P_NAME", long, true)
  r.SetMediaTrackInfo_Value(T(i), "I_FOLDERDEPTH", row[2])
  r.SetMediaTrackInfo_Value(T(i), "I_HEIGHTOVERRIDE", math.floor(row[1] * SCALE + 0.5))
end
for i = 1, 5 do
  for _, name in ipairs { "ReaEQ", "ReaComp", "ReaDelay" } do r.TrackFX_AddByName(T(i), name, false, -1) end
  r.TrackFX_SetEnabled(T(i), 1, false)
  r.TrackFX_SetOffline(T(i), 2, true)
  local muted = r.CreateTrackSend(T(i), T(6))
  r.SetTrackSendInfo_Value(T(i), 0, muted, "B_MUTE", 1)
  local silent = r.CreateTrackSend(T(i), T(6))
  r.SetTrackSendInfo_Value(T(i), 0, silent, "D_VOL", 0)
end
r.SetOnlyTrackSelected(T(2))
r.Main_OnCommand(40406, 0) -- shows its volume envelope
if r.GetToggleCommandState(MASTER) == 0 then r.Main_OnCommand(MASTER, 0) end
if r.GetToggleCommandState(40078) == 1 then r.Main_OnCommand(40078, 0) end -- the mixer needs the room
r.TrackList_AdjustWindows(false)
"""

# Which element is where: "track name left right top bottom" for each, from every point
SCAN = """
local r = reaper
local out = {}
for number = 0, 6 do
  local track = number == 0 and r.GetMasterTrack(0) or r.GetTrack(0, number - 1)
  local found, names = {}, {}
  local top = TOP + math.floor(r.GetMediaTrackInfo_Value(track, "I_TCPY"))
  local height = r.GetMediaTrackInfo_Value(track, "I_WNDH")
  for y = top + 1, top + height - 1 do
    for x = LEFT, RIGHT - 1 do
      local _, thing = r.GetThingFromPoint(x, y)
      thing = thing:gsub("^master%.", ""):match("^%a+%.%a+")
      if thing then
        local box = found[thing]
        if not box then
          box = { x, x, y, y }
          found[thing] = box
          names[#names + 1] = thing
        end
        box[1], box[2] = math.min(box[1], x), math.max(box[2], x)
        box[3], box[4] = math.min(box[3], y), math.max(box[4], y)
      end
    end
  end
  for _, name in ipairs(names) do out[#out + 1] = number .. " " .. name .. " " .. table.concat(found[name], " ") end
end
return table.concat(out, "\\n")
"""


class Scale:
    """REAPER at one scale of the screen"""

    def __init__(self, reaper, report, scale):
        self.reaper = reaper
        self.report = report
        self.scale = scale
        self.keys = Keys(reaper.d)
        self.mode = ""
        self.width = 0

    def check(self, what, good, info=""):
        place = f"{round(self.scale * 100)} %, {self.mode}, {self.width} wide"
        return self.report.check(f"{place}: {what}", good, info)

    def pixels(self, size):
        return size * self.scale

    def edges(self):
        """left edge and width of the headers, upper edge of the arrange view"""
        left, right, top = map(
            int,
            self.reaper.lua(f"""local r = reaper
            local function at(x, y) return ({{ r.GetThingFromPoint(x, y) }})[2]:match("^%a*") end
            local y = {round(420 * self.scale)}
            local left = 0 while at(left, y) ~= "tcp" and at(left, y) ~= "envcp" do left = left + 1 end
            local right = left while at(right, y) ~= "arrange" do right = right + 1 end
            local top = 60 while at(right + 100, top) ~= "arrange" do top = top + 1 end
            return left .. " " .. right .. " " .. top""").split(),
        )
        splitter = 8  # at every scale
        return left, right - left - splitter, top

    def show(self, mode, width):
        """switches the options and drags the edge of the track list"""
        self.mode, self.width = mode, width
        for action, wanted in zip((ACTION_SHOW_INSERTS, ACTION_SHOW_SENDS), MODES[mode]):
            self.reaper.lua(
                f"""if reaper.GetToggleCommandState({action}) ~= {wanted} then reaper.Main_OnCommand({action}, 0) end"""
            )
        goal = round(self.pixels(width))
        for _ in range(4):
            self.left, now, self.top = self.edges()
            if now == goal:
                break
            x, y = self.left + now + 4, self.top + 300
            self.keys.drag(x, y, x + goal - now, y)
        # at 125 and 150 % REAPER moves the edge in steps of 1.25 and 1.5 pixels
        fits = now == goal or self.scale % 1 and goal - 2 < now < goal
        self.check("the track list has this width", fits, now)
        time.sleep(0.4)
        self.right = self.left + now

    def scan(self):
        """{track: {element: (left, top, right, bottom)}}"""
        code = SCAN
        for name, value in (("TOP", self.top), ("LEFT", self.left), ("RIGHT", self.right)):
            code = code.replace(name, str(value))
        tracks = {}
        for line in self.reaper.lua(code, 60).splitlines():
            track, name, left, right, top, bottom = line.split()
            box = (int(left), int(top), int(right) + 1, int(bottom) + 1)
            tracks.setdefault(int(track), {})[name] = box
        return tracks

    def picture(self):
        folder = OUT or self.reaper.dir
        path = f"{folder}/slots-{LOOK}-{round(self.scale * 100)}-{self.mode}-{self.width}.png"
        self.reaper.shot(path)
        return Image.open(path).convert("RGB")


def wanted_columns(mode, width):
    lists = [name for name, on in zip(("tcp.fxlist", "tcp.sendlist"), MODES[mode]) if on]
    if width < WIDTH_FOR_COLUMN:
        return []
    return lists[:1] if width < WIDTH_FOR_BOTH else lists


def check_places(screen):
    tracks = screen.scan()
    check = screen.check
    wanted = wanted_columns(screen.mode, screen.width)
    step, space = screen.pixels(COLUMN_STEP), screen.pixels(COLUMN_SPACE)
    for track in TRACKS:
        found = tracks[track]
        columns = [name for name in COLUMNS if name in found]
        if track == ONE_ROW:
            check("no slots in a track with one row", not columns, columns)
            right = found["tcp.volume"][2]
            check("... and it uses the whole width", screen.right - right < 2 * space, right)
            continue
        if not check(f"track {track}: its columns", columns == wanted, (columns, wanted)):
            continue
        for place, name in enumerate(reversed(columns)):
            box = found[name]
            right = screen.right - place * step - space
            good = abs(box[2] - right) <= 1.5 and abs(box[2] - box[0] - (step - space)) <= 1.5
            check(f"track {track}: the place of {name}", good, (box, screen.right))
        controls_right = screen.right - len(columns) * step
        for name, box in found.items():
            if name not in COLUMNS:
                clear = box[2] <= controls_right + 1
                check(f"track {track}: {name} is not under a column", clear, (box, controls_right))
        for name in ("tcp.label", "tcp.volume", "tcp.pan"):
            check(f"track {track}: {name} is there", name in found, sorted(found))
        # the pan knob keeps its distance from what is at its right
        gap = controls_right - found["tcp.pan"][2]
        check(f"track {track}: the pan knob beside the edge", abs(gap - space) <= 1.5, gap)

    # below the buttons is what has no column
    rest = [name for name, on in zip(COLUMNS, MODES[screen.mode]) if on and name not in wanted]
    below = "tcp.fxparm" in tracks[HIGH]
    check("slots below the buttons, or none", below == bool(rest), (below, rest))

    controls_right = screen.right - len(wanted) * step
    # the two thumbs differ in size: their middles have to end below each other
    slider = tracks[IN_STACK]["envcp.fader"][2] - tcp.THUMB / 2 * screen.scale
    volume = tracks[IN_STACK]["tcp.volume"][2] - tcp.VOLUME_THUMB / 2 * screen.scale
    check(
        "the slider of an automation lane ends below the volume",
        abs(slider - volume) <= 1.5,
        (slider, volume),
    )
    arm = tracks[IN_STACK]["envcp.arm"][2]
    check("... and its arm button beside the columns", arm <= controls_right, (arm, controls_right))
    master = tracks[0]
    on_the_right = screen.right - master["tcp.pan"][2] < 2 * space
    check("the master track has no columns", on_the_right and not set(COLUMNS) & set(master))
    return tracks


def check_look(screen, tracks):
    """what stands in the slots, with both columns"""
    image = screen.picture()
    height = pixels(SLOT_HEIGHT, screen.scale)

    def slot(track, name, number):
        left, top, right, _ = tracks[track][name]
        box = (left, top + number * height, right, top + (number + 1) * height - screen.scale)
        return image.crop(tuple(round(value) for value in box))

    def ground(picture):
        """the colour of the slot itself, left of its text"""
        return picture.getpixel((round(2 * screen.scale), picture.height // 2))

    def differ(colours):
        pairs = [(a, b) for i, a in enumerate(colours) for b in colours[:i]]
        return min(max(abs(x - y) for x, y in zip(a, b)) for a, b in pairs) >= 10

    for track in (IN_STACK, HIGH):
        plugins = [ground(slot(track, "tcp.fxlist", i)) for i in range(3)]
        screen.check(
            f"track {track}: on, bypassed and offline look different", differ(plugins), plugins
        )
        # an empty slot is known by having neither a name nor a knob
        sends = [ground(slot(track, "tcp.sendlist", i)) for i in range(2)]
        screen.check(f"track {track}: a muted send looks different", differ(sends), sends)
        empty = slot(track, "tcp.sendlist", 2)
        edge = round(4 * screen.scale)
        inner = empty.crop((edge, edge, empty.width - edge, empty.height - edge))
        colours = inner.getcolors()
        screen.check(f"track {track}: an empty send slot has no knob", len(colours) == 1, colours)
        silent = slot(track, "tcp.sendlist", 1)
        knob = silent.crop((silent.width - round(height), 0, silent.width, silent.height))
        parts = len(knob.getcolors())
        screen.check(f"track {track}: a send at minus infinity has one", parts > 8, parts)


def check_mouse(screen, tracks):
    """a send is turned in its slot, a plug-in is switched off with Shift"""
    height = pixels(SLOT_HEIGHT, screen.scale)
    left, top, right, _ = tracks[HIGH]["tcp.sendlist"]
    x, y = right - height / 2, top + height * 1.5
    screen.keys.drag(x, y, x, y - 40)
    volume = float(
        screen.reaper.lua(
            f"return reaper.GetTrackSendInfo_Value(reaper.GetTrack(0, {HIGH - 1}), 0, 1, 'D_VOL')"
        )
    )
    screen.check("the knob of a send turns it up", volume > 0, volume)
    left, top, *_ = tracks[HIGH]["tcp.fxlist"]
    screen.keys.click(left + height, top + height / 2, mods=("shift",))
    state = screen.reaper.lua(
        f"return tostring(reaper.TrackFX_GetEnabled(reaper.GetTrack(0, {HIGH - 1}), 0))"
    )
    screen.check("Shift-click on a plug-in bypasses it", state == "false", state)


def main():
    report = Report("header slots " + LOOK)
    for scale in (1, 1.25, 1.5, 2):
        scaled = {"scale": scale} if scale != 1 else {}
        with installed(0, variant=LOOK, size=(2400, 1500), **scaled) as reaper:
            reaper.close_about()
            scene = SCENE.replace("SCALE", str(scale))
            reaper.lua(scene.replace("MASTER", str(ACTION_SHOW_MASTER_TRACK)))
            time.sleep(1)
            screen = Scale(reaper, report, scale)
            for width in (
                WIDTH_FOR_COLUMN - 1,
                WIDTH_FOR_COLUMN,
                WIDTH_FOR_BOTH - 1,
                WIDTH_FOR_BOTH,
            ):
                for mode in MODES:
                    screen.show(mode, width)
                    tracks = check_places(screen)
                    if len(wanted_columns(mode, width)) == 2:
                        check_look(screen, tracks)
                        check_mouse(screen, tracks)
    return report.end()


if __name__ == "__main__":
    sys.exit(main())
