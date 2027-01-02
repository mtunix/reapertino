#!/usr/bin/env python3
"""Track alternatives: nobody may ever lose a region.
  python3 tests/test_alternatives.py engine          each function of scripts/reapertino_alternatives.lua, with the exact result
  python3 tests/test_alternatives.py random [seed]   a thousand random steps, also with REAPER's own actions, against a model in Python
  python3 tests/test_alternatives.py safe            saving, other projects, frozen and locked tracks, stacks, groups, no undo history
  python3 tests/test_alternatives.py act             keys, menus, the button in the track header, recording, and the other commands
  python3 tests/test_alternatives.py together        with MIDI Transform, Show Other Regions, Live Loops, Bounce in Place, Flex, lists, loops
  python3 tests/test_alternatives.py regions         commands for regions do the same as on a track without alternatives; sections with all alternatives
  python3 tests/test_alternatives.py piano           the piano roll leaves a region that is hidden now
  python3 tests/test_alternatives.py look [classic|dark13] [folder for pictures]

The regions are read from REAPER itself (lane by lane, with their whole text), never through the engine."""

import random
import re

from common import *

ARGUMENTS = sys.argv[1:] + [""] * 3
PART = ARGUMENTS[0] or "engine"

SPLIT = 40012
DELETE = 40006
UNSELECT_ALL = 40289
SELECT_ALL = 40182
COPY = 40698
PASTE = 42398
NEW_MIDI_REGION = 40214
NUDGE_RIGHT = 40119
DUPLICATE_TRACKS = 40062
FREEZE, UNFREEZE = 41223, 41644
LOCK_TRACK, UNLOCK_TRACK = 41312, 41313

LUA = f"""
local r = reaper
local A = dofile([[{ROOT}/scripts/reapertino_alternatives.lua]])
local function T(i) return r.GetTrack(0, i - 1) end
local function run(id) r.Main_OnCommand(id, 0) end
local function value(track, key) return math.floor(r.GetMediaTrackInfo_Value(track, key)) end
local function step(change, name)
  r.Undo_BeginBlock2(0)
  r.PreventUIRefresh(1)
  local result = change()
  r.PreventUIRefresh(-1)
  r.Undo_EndBlock2(0, name or "step", -1)
  return result
end
-- a MIDI region with one note and a text of its own
local function add(t, name, from, to, lane)
  local item = r.CreateNewMIDIItemInProj(T(t), from, to)
  if lane then r.SetMediaItemInfo_Value(item, "I_FIXEDLANE", lane) end
  local take = r.GetActiveTake(item)
  r.MIDI_InsertNote(take, false, false, 0, 480, 0, 36 + #name, 90)
  r.GetSetMediaItemTakeInfo_String(take, "P_NAME", name, true)
  return item
end
local function item_named(name)
  for i = 0, r.CountMediaItems(0) - 1 do
    local item = r.GetMediaItem(0, i)
    if r.GetTakeName(r.GetActiveTake(item)) == name then return item end
  end
  error("no region " .. name)
end
local function only(...)
  r.SelectAllMediaItems(0, false)
  for _, name in ipairs {{ ... }} do r.SetMediaItemSelected(item_named(name), true) end
end
local function new_tracks(n)
  for i = r.CountTracks(0), 1, -1 do r.DeleteTrack(T(i)) end
  for i = 1, n do r.InsertTrackAtIndex(i - 1, false) end
  r.SetOnlyTrackSelected(T(1))
end
-- one line for the track, one for each lane, then the whole text of each region in it
local function world(t)
  local track = T(t)
  local fixed = value(track, "I_FREEMODE") == 2
  local out = {{ ("T %d %d %d"):format(value(track, "I_FREEMODE"), value(track, "I_NUMFIXEDLANES"), value(track, "C_LANESCOLLAPSED")) }}
  for lane = 0, value(track, "I_NUMFIXEDLANES") - 1 do
    local _, name = r.GetSetMediaTrackInfo_String(track, "P_LANENAME:" .. lane, "", false)
    out[#out + 1] = ("L %d %s"):format(fixed and value(track, "C_LANEPLAYS:" .. lane) or 1, fixed and name or "")
    for i = 0, r.CountTrackMediaItems(track) - 1 do
      local item = r.GetTrackMediaItem(track, i)
      if math.floor(r.GetMediaItemInfo_Value(item, "I_FIXEDLANE")) == lane then
        local _, text = r.GetItemStateChunk(item, "", false)
        out[#out + 1] = "I " .. text:gsub("\\n", "\\1")
      end
    end
  end
  return table.concat(out, "\\n")
end
"""
# what may differ: where it is drawn, whether it is selected, a running number, and the lane of the
# piano roll that REAPER 7.18 adds when Undo reads a region
NOT_CONTENT = re.compile(r"^(?:YPOS|SEL|IID|VELLANE) ")
IDENTITY = re.compile(r"^\s*(?:IGUID|GUID|POOLEDEVTS|EGUID|FXID) ")
ONLY_ID = re.compile(r"\{[0-9A-F-]{36}\}")


class Lane:
    def __init__(self, plays, name):
        self.plays = plays
        self.name = name
        self.regions = []  # their texts

    def names(self):
        return [re.search(r'\nNAME "?(.*?)"?\n', region)[1] for region in self.regions]

    def __eq__(self, other):
        return (self.plays, self.name, sorted(self.regions)) == (
            other.plays,
            other.name,
            sorted(other.regions),
        )

    def __repr__(self):
        return f"{self.name}{'*' if self.plays > 0 else ''}={'+'.join(self.names())}"


class World:
    """one track as REAPER has it"""

    def __init__(self, text):
        lines = text.split("\n")
        self.mode, self.count, self.collapsed = (int(x) for x in lines[0].split()[1:])
        self.lanes = []
        for line in lines[1:]:
            kind, rest = line[0], line[2:]
            if kind == "L":
                plays, name = rest.split(" ", 1)
                self.lanes.append(Lane(int(plays), name))
            else:
                rows = [row for row in rest.split("\1") if not NOT_CONTENT.match(row)]
                self.lanes[-1].regions.append("\n".join(rows))

    def __eq__(self, other):
        return (self.mode, self.count, self.collapsed, self.lanes) == (
            other.mode,
            other.count,
            other.collapsed,
            other.lanes,
        )

    def __repr__(self):
        return f"{self.mode}/{self.count}/{self.collapsed} {self.lanes}"


def without_ids(region):
    return "\n".join(row for row in region.split("\n") if not IDENTITY.match(row))


def ids(region):
    """the identities that stand in the text of a region"""
    rows = [row for row in region.split("\n") if IDENTITY.match(row)]
    return [found for row in rows for found in ONLY_ID.findall(row)]


class Tester:
    def __init__(self, reaper, report):
        self.reaper = reaper
        self.check = report.check

    def lua(self, code):
        return self.reaper.lua(LUA + code)

    def world(self, track=1):
        return World(self.lua(f"return world({track})"))

    def step(self, code):
        """as one undo step. Returns what the engine returned"""
        return self.lua(f"return tostring(step(function() return {code} end))")

    def expect(self, what, expected, track=1):
        """expected: the lanes from above, as 'B*=b1+b2 C= A=a1'"""
        world = self.world(track)
        found = " ".join(repr(lane) for lane in world.lanes)
        self.check(what, found == expected, f"{found}, expected {expected}")
        return world

    def undo(self, times=1):
        self.lua("for i = 1, %d do r.Undo_DoUndo2(0) end" % times)

    def redo(self, times=1):
        self.lua("for i = 1, %d do r.Undo_DoRedo2(0) end" % times)

    def two_regions(self):
        self.lua('new_tracks(2) add(1, "a1", 0, 2) add(1, "a2", 4, 6) add(2, "z", 0, 2)')
        self.lua('r.Undo_OnStateChangeEx("scene", -1, -1)')


# ---------------- Each function ----------------


def test_engine(t):
    check = t.check
    t.two_regions()
    plain = t.world()
    check("a normal track has none", t.lua("return tostring(A.read(T(1)))") == "nil")

    t.step("A.new(T(1))")
    world = t.expect("new: empty, active and on top", "B*= A=a1+a2")
    check("the inactive ones are hidden", world.collapsed == 2, world)
    check("nothing about the regions changed", world.lanes[1].regions == plain.lanes[0].regions)
    t.undo()
    check("undo: exactly the track from before", t.world() == plain, t.world())
    t.redo()
    check("redo: exactly the two", t.world() == world, t.world())

    t.lua('step(function() A.put_into_active(add(1, "b1", 1, 3)) end)')
    t.expect("a region that a script makes goes into the active one", "B*=b1 A=a1+a2")
    t.step("A.new(T(1))")
    t.expect("a third one stands behind the others in the circle", "C*= A=a1+a2 B=b1")
    read = """local all = A.read(T(1)) return table.concat(all.names, " ") .. " " .. all.active .. " " .. tostring(all.are_shown)"""
    check("read: the order of the names stays", t.lua(read) == "A B C 3 false", t.lua(read))
    check("the name of the active one", t.lua("return A.active_name(T(1))") == "C")
    check("a track without: no name", t.lua("return tostring(A.active_name(T(2)))") == "nil")

    t.step("A.step(T(1), 1)")
    t.expect("next: after the last comes the first", "A*=a1+a2 B=b1 C=")
    t.step("A.step(T(1), 1)")
    t.expect("next", "B*=b1 C= A=a1+a2")
    t.step("A.step(T(1), -1)")
    t.expect("previous", "A*=a1+a2 B=b1 C=")
    t.step("A.step(T(1), -1)")
    t.expect("previous: before the first comes the last", "C*= A=a1+a2 B=b1")
    t.step("A.activate(T(1), 2)")
    before = t.expect("a certain one", "B*=b1 C= A=a1+a2")
    check("the active one again: no change", t.step("A.activate(T(1), 2)") == "false")
    check("one that is not there: no change", t.step("A.activate(T(1), 9)") == "false")
    check("so everything is as before", t.world() == before)

    # names
    for name in ("Chorus 2", "it's", 'the "best" one', "both ' and \"", "Übung ♪", "#1", ";x", "|"):
        t.lua(f"step(function() return A.rename(T(1), 2, [==[{name}]==]) end)")
        t.lua(
            'local _, text = r.GetTrackStateChunk(T(1), "", false) r.SetTrackStateChunk(T(1), text, false)'
        )
        names = [lane.name for lane in t.world().lanes]
        check(f"the name {name} is still there after loading", names == [name, "C", "A"], names)
    t.lua("step(function() return A.rename(T(1), 2, [==[ a ' b \" c ` d\n]==]) end)")
    t.lua(
        'local _, text = r.GetTrackStateChunk(T(1), "", false) r.SetTrackStateChunk(T(1), text, false)'
    )
    names = [lane.name for lane in t.world().lanes]
    check("all three quotation marks in a name", names == ["a ' b \" c ' d", "C", "A"], names)
    for name in ("", "  ", "a ' b \" c ' d"):
        check(
            f"no change by the name '{name}'",
            t.step(f"A.rename(T(1), 2, [==[{name}]==])") == "false",
        )
    t.step('A.rename(T(1), 2, "B")')

    # showing them
    t.step("A.show(T(1), true)")
    world = t.expect("shown: the same lanes", "B*=b1 C= A=a1+a2")
    check("shown: all lanes are seen", world.collapsed == 0, world)
    check("shown already: no change", t.step("A.show(T(1), true)") == "false")
    t.step("A.step(T(1), 1)")
    world = t.expect("switched while they are shown", "C*= A=a1+a2 B=b1")
    check("they stay shown", world.collapsed == 0, world)
    t.step("A.new(T(1))")
    check("also with a new one", t.world().collapsed == 0)
    t.undo()
    t.step("A.show(T(1), false)")
    world = t.expect("hidden again", "C*= A=a1+a2 B=b1")
    check("hidden again: one lane", world.collapsed == 2, world)

    # copies
    t.step("A.activate(T(1), 1)")
    t.lua("only('a1', 'a2') run(40032) r.SelectAllMediaItems(0, false)")
    original = t.world().lanes[0].regions
    t.step("A.duplicate(T(1), A.new_groups())")
    world = t.expect("duplicate: the same regions again", "D*=a1+a2 A=a1+a2 B=b1 C=")
    check("the originals are untouched", world.lanes[1].regions == original)
    copies = world.lanes[0].regions
    without_group = [re.sub(r"\nGROUP \d+", "", without_ids(x)) for x in copies + original]
    check("the copies are equal to them", without_group[:2] == without_group[2:], without_group)
    used = [x for lane in world.lanes for region in lane.regions for x in ids(region)]
    check("no identity twice, or notes would change in both", len(used) == len(set(used)), used)
    groups = [re.search(r"\nGROUP (\d+)", x)[1] for x in copies + original]
    check(
        "copies are grouped with each other, not with the originals",
        groups[0] == groups[1] != groups[2] == groups[3],
        groups,
    )
    t.lua("""local item = r.GetTrackMediaItem(T(1), 0)
        for i = 0, r.CountTrackMediaItems(T(1)) - 1 do
          item = r.GetTrackMediaItem(T(1), i)
          if r.GetMediaItemInfo_Value(item, "C_LANEPLAYS") > 0 then
            step(function() r.MIDI_InsertNote(r.GetActiveTake(item), false, false, 480, 960, 0, 99, 90) r.MIDI_Sort(r.GetActiveTake(item)) end)
          end
        end""")
    check("notes in the copy change only there", t.world().lanes[1].regions == original)

    # deleting
    check("nothing chosen: no change", t.step("A.delete(T(1), {})") == "false")
    check("one always stays", t.step("A.delete(T(1), {true, true, true, true})") == "false")
    full = t.world()
    t.step("A.delete(T(1), {[2] = true})")
    t.expect("an inactive one", "D*=a1+a2 A=a1+a2 C=")
    t.undo()
    check("undo brings it back", t.world() == full)
    t.step("A.delete(T(1), {[4] = true})")
    t.expect("the active one: the last one before it follows", "C*= A=a1+a2 B=b1")
    t.undo()
    t.step("A.activate(T(1), 2)")
    t.step("A.delete(T(1), {[2] = true})")
    t.expect("the active one: the next one follows", "C*= D=a1+a2 A=a1+a2")
    t.step("A.new(T(1))")
    t.expect("a new one takes the first free letter", "B*= A=a1+a2 C= D=a1+a2")
    t.step("A.activate(T(1), 1)")
    t.step("A.delete(T(1), {false, true, true, true})")
    world = t.expect("one is left: a normal track", "*=a1+a2")
    check("a normal track without lanes", (world.mode, world.count) == (0, 1), world)
    check("its regions are the originals", world.lanes[0].regions == original)
    text = t.lua('return select(2, r.GetTrackStateChunk(T(1), "", false))')
    settings = re.search(r"FIXEDLANES (\d+)", text)
    check("nothing of ours is left", "reapertino" not in text, text[:600])
    check("the old settings of the lanes", settings and settings[1] == "9", settings)

    # regions that overlap, and a track that had other lanes before
    t.lua(
        'new_tracks(1) add(1, "a", 0, 4) add(1, "b", 1, 3) add(1, "c", 2, 9) r.Undo_OnStateChangeEx("scene", -1, -1)'
    )
    t.step("A.new(T(1))")
    t.expect("regions that overlap stay together", "B*= A=a+b+c")
    t.lua("new_tracks(1)")
    t.step("A.new(T(1))")
    t.step("A.new(T(1))")
    t.expect("a track without regions can have some too", "C*= A= B=")
    check(
        "letters after Z",
        t.lua("for i = 1, 25 do A.new(T(1)) end return A.active_name(T(1))") == "AB",
    )


def test_refusals(t):
    check = t.check
    refusal = lambda track=1: t.lua(f"return tostring(A.refusal(T({track})))")
    t.two_regions()
    check("a normal track", refusal() == "nil", refusal())
    answer = t.lua("return tostring(A.refusal(r.GetMasterTrack(0)))")
    check("not the output", "Stereo Out" in answer, answer)
    t.lua('r.SetMediaTrackInfo_Value(T(1), "I_FREEMODE", 1)')
    check("not with free positioning", "free item positioning" in refusal(), refusal())
    # lanes that the user made for comping
    t.two_regions()
    t.lua("""r.SetMediaTrackInfo_Value(T(1), "I_FREEMODE", 2) r.SetMediaTrackInfo_Value(T(1), "I_NUMFIXEDLANES", 2)
        r.SetMediaItemInfo_Value(item_named("a2"), "I_FIXEDLANE", 1) r.UpdateTimeline()""")
    check("not with lanes for something else", "something else" in refusal(), refusal())
    check("their number is no alternative", t.lua("return tostring(A.read(T(1)))") == "nil")
    # a comp inside our lanes
    t.two_regions()
    t.step("A.new(T(1))")
    t.step("A.activate(T(1), 1)")
    check("our own lanes", refusal() == "nil", refusal())
    t.lua("""r.GetSetMediaTrackInfo_String(T(1), "P_RAZOREDITS", '0.5 1.5 ""', true) run(42475)""")
    check("not with comp areas", "comp" in refusal(), refusal())
    # REAPER's own buttons: another lane plays, or several
    t.two_regions()
    t.step("A.new(T(1))")
    t.step("A.new(T(1))")
    t.lua('r.SetMediaTrackInfo_Value(T(1), "C_LANEPLAYS:1", 1)')
    check("played by REAPER: that one is active", t.lua("return A.active_name(T(1))") == "A")
    t.step("A.step(T(1), 1)")
    t.expect("and the next one follows it", "B*= C= A=a1+a2")
    t.lua(
        'r.SetMediaTrackInfo_Value(T(1), "C_LANESCOLLAPSED", 0) r.SetMediaTrackInfo_Value(T(1), "C_ALLLANESPLAY", 1)'
    )
    check("all play: the uppermost counts", t.lua("return A.active_name(T(1))") == "B")
    t.step("A.show(T(1), false)")
    t.expect("hiding makes it one again", "B*= C= A=a1+a2")
    # fewer lanes than regions need
    t.lua('r.SetMediaTrackInfo_Value(T(1), "I_NUMFIXEDLANES", 2)')
    t.step("A.step(T(1), 1)")
    regions = sum((lane.names() for lane in t.world().lanes), [])
    check(
        "the number of lanes was made smaller: no region is lost",
        sorted(regions) == ["a1", "a2"],
        regions,
    )


# ---------------- A thousand random steps ----------------


class Model:
    """what there should be: the alternatives in their order"""

    def __init__(self, world):
        self.names = ["A"]
        self.regions = [sorted(world.lanes[0].regions)]
        self.active = 0
        self.shown = False

    def copy(self):
        other = Model.__new__(Model)
        other.names, other.regions = self.names[:], [list(x) for x in self.regions]
        other.active, other.shown = self.active, self.shown
        return other

    def free_letter(self):
        return next(x for x in "ABCDEFGHIJKLMNOPQRSTUVWXYZ" if x not in self.names)

    def lanes(self):
        """the lanes from above: a circle that begins with the active one"""
        order = [(self.active + i) % len(self.names) for i in range(len(self.names))]
        return [(self.names[i], self.regions[i]) for i in order]

    def differs(self, world):
        """'' or what is wrong"""
        if len(self.names) == 1:
            if world.mode != 0:
                return f"still has lanes: {world}"
            if sorted(world.lanes[0].regions) != self.regions[0]:
                return f"other regions: {world}"
            return ""
        if world.collapsed != (0 if self.shown else 2):
            return f"shown {world.collapsed}"
        found = [(lane.name, sorted(lane.regions)) for lane in world.lanes]
        if found != self.lanes():
            return f"{world}, expected {[(n, len(x)) for n, x in self.lanes()]}"
        plays = [lane.plays > 0 for lane in world.lanes]
        if plays != [True] + [False] * (len(plays) - 1):
            return f"plays {plays}"
        return ""


# REAPER's own editing, with every region selected that REAPER selects
NATIVE = {
    "new region": f"r.GetSet_LoopTimeRange(true, false, X, X + 1, false) run({NEW_MIDI_REGION})",
    "delete all": f"run({SELECT_ALL}) run({DELETE})",
    "nudge all": f"run({SELECT_ALL}) run({NUDGE_RIGHT})",
    "split all": f"run({SELECT_ALL}) r.SetEditCurPos(X + 0.3, false, false) run({SPLIT})",
    "copy and paste": f"run({UNSELECT_ALL}) for i = 0, r.CountTrackMediaItems(T(1)) - 1 do local item = r.GetTrackMediaItem(T(1), i) if r.GetMediaItemInfo_Value(item, 'C_LANEPLAYS') > 0 then r.SetMediaItemSelected(item, true) end end run({COPY}) r.SetEditCurPos(X, false, false) run({PASTE})",
    "marquee delete": "r.GetSetMediaTrackInfo_String(T(1), 'P_RAZOREDITS', X .. ' ' .. X + 2 .. ' \"\"', true) run(40006)",
    "paste from another track": f"r.SelectAllMediaItems(0, false) r.SetMediaItemSelected(r.GetTrackMediaItem(T(2), 0) or add(2, 'z', 0, 2), true) run({COPY}) r.SetOnlyTrackSelected(T(1)) run(40914) r.SetEditCurPos(X, false, false) run({PASTE})",
}


def test_random(t, seed):
    dice = random.Random(seed)
    print("  seed", seed)
    t.two_regions()
    model = Model(t.world())
    history, future = [], []  # models for undo and redo
    path = t.reaper.dir + "/random.rpp"
    counts = {}
    for number in range(1000):
        before = model.copy()
        count, code = len(model.names), None
        kind = dice.choice(
            "new duplicate switch switch switch next rename delete delete_inactive show native native native native native undo undo redo reopen".split()
        )
        if (
            kind == "delete_inactive"
            and dice.random() < 0.7
            or kind == "reopen"
            and dice.random() < 0.6
        ):
            continue
        if kind in ("new", "duplicate"):
            if count > 6:
                continue
            model.names.append(model.free_letter())
            model.regions.append([])
            model.active = count
            code = "A.new(T(1))" if kind == "new" else "A.duplicate(T(1), A.new_groups())"
        elif kind in ("switch", "next"):
            if count == 1:
                continue
            place = dice.randrange(count)
            code = f"A.activate(T(1), {place + 1})"
            if kind == "next":
                way = dice.choice((1, -1))
                place, code = (model.active + way) % count, f"A.step(T(1), {way})"
            if place == model.active:
                continue
            model.active = place
        elif kind == "rename":
            place, name = dice.randrange(count), dice.choice(("Verse", "x y", 'say "no"', "Ü"))
            if count == 1 or name in model.names:
                continue
            model.names[place] = name
            code = f"A.rename(T(1), {place + 1}, [==[{name}]==])"
        elif kind in ("delete", "delete_inactive"):
            if count == 1:
                continue
            places = {dice.randrange(count)}
            if kind == "delete_inactive":
                places = set(range(count)) - {model.active}
            stay = [i for i in range(count) if i not in places]
            active = next((i for i in stay if i >= model.active), stay[-1])
            model.active = stay.index(active)
            model.names = [model.names[i] for i in stay]
            model.regions = [model.regions[i] for i in stay]
            # a normal track again: the next time it is A, and the others are hidden at first
            if len(stay) == 1:
                model.names, model.shown = ["A"], False
            code = "A.delete(T(1), {%s})" % ",".join(f"[{i + 1}]=true" for i in places)
        elif kind == "show":
            if count == 1:
                continue
            model.shown = not model.shown
            code = f"A.show(T(1), {str(model.shown).lower()})"
        elif kind == "native":
            # while they are shown all regions are there for REAPER
            if model.shown:
                continue
            kind = dice.choice(list(NATIVE))
            # REAPER's Split without a region to split cuts at the playhead on all tracks and in all
            # lanes. Our Split does nothing then, see test_act
            if kind == "split all" and not model.regions[model.active]:
                continue
            # REAPER 7.18 removes selected regions in hidden lanes too, when they are further right
            # than the window shows: see MANUAL.md. So there all are inside
            if VERSION < 7042:
                t.lua("r.GetSet_ArrangeView2(0, true, 0, 0, 0, 120)")
                t.reaper.rounds(2)
            t.lua(
                f"step(function() local X = {dice.randrange(12)} {NATIVE[kind]} r.SelectAllMediaItems(0, false) end, 'step {number}')"
            )
            model.regions[model.active] = sorted(t.world().lanes[0].regions)
        elif kind == "undo":
            times = min(len(history), dice.randrange(1, 5))
            for _ in range(times):
                future.append(model)
                model = history.pop()
            t.undo(times)
        elif kind == "redo":
            times = min(len(future), dice.randrange(1, 5))
            for _ in range(times):
                history.append(model)
                model = future.pop()
            t.redo(times)
        elif kind == "reopen":
            t.lua(f"r.Main_SaveProjectEx(0, [[{path}]], 0) r.Main_openProject([[noprompt:{path}]])")
            history, future = [], []

        if code:
            t.lua(f"step(function() return {code} end, 'step {number}')")
        world = t.world()
        if kind == "duplicate":
            copies, originals = world.lanes[0].regions, before.regions[before.active]
            clean = lambda list_: sorted(re.sub(r"\nGROUP \d+", "", without_ids(x)) for x in list_)
            if not t.check(f"{number} duplicate: equal copies", clean(copies) == clean(originals)):
                break
            model.regions[model.active] = sorted(copies)
        # REAPER makes no step when nothing was there to be changed
        if t.lua("return tostring(r.Undo_CanUndo2(0))") == f"step {number}":
            history.append(before)
            future = []
        counts[kind] = counts.get(kind, 0) + 1
        wrong = model.differs(world)
        if not t.check(f"seed {seed}, step {number}: {kind}", not wrong, wrong[:900]):
            break
    print("  ", counts)
    t.check("every kind of step was made", len(counts) >= 17, counts)


# ---------------- What a project goes through ----------------


def rich_track(t):
    """regions with all that belongs to a region: takes, take automation, fades, a stretch marker, a group, a colour, a lock"""
    wav = t.reaper.dir + "/tone.wav"
    write_wav(wav)
    t.lua(f"""new_tracks(3)
        add(1, "midi", 0, 2)
        r.SetOnlyTrackSelected(T(1)) r.SetEditCurPos(3, false, false)
        local item = r.AddMediaItemToTrack(T(1))
        r.SetMediaItemInfo_Value(item, "D_POSITION", 3) r.SetMediaItemInfo_Value(item, "D_LENGTH", 1)
        for _, name in ipairs {{ "take 1", "take 2" }} do
          local take = r.AddTakeToMediaItem(item)
          r.SetMediaItemTake_Source(take, r.PCM_Source_CreateFromFile([[{wav}]]))
          r.GetSetMediaItemTakeInfo_String(take, "P_NAME", name, true)
          r.SetActiveTake(take)
        end
        r.SelectAllMediaItems(0, false) r.SetMediaItemSelected(item, true)
        run(40693) -- its volume envelope
        local take = r.GetActiveTake(item)
        local envelope = r.GetTakeEnvelope(take, 0)
        r.InsertEnvelopePoint(envelope, 0.25, 0.5, 0, 0, false, false)
        r.InsertEnvelopePoint(envelope, 0.75, 0.9, 0, 0, false, false)
        r.SetTakeStretchMarker(take, -1, 0.5)
        r.TakeFX_AddByName(take, "ReaEQ", -1)
        r.SetMediaItemInfo_Value(item, "D_FADEINLEN", 0.1)
        r.SetMediaItemInfo_Value(item, "I_CUSTOMCOLOR", 0x1332211)
        r.SetMediaItemInfo_Value(item, "I_GROUPID", 7)
        r.SetMediaItemInfo_Value(add(2, "partner", 3, 4), "I_GROUPID", 7)
        r.SetMediaItemInfo_Value(add(1, "locked", 6, 7), "C_LOCK", 1)
        r.SelectAllMediaItems(0, false)
        r.Undo_OnStateChangeEx("scene", -1, -1)""")


def write_wav(path):
    import math
    import struct
    import wave

    with wave.open(path, "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(48000)
        file.writeframes(
            b"".join(struct.pack("<h", int(9000 * math.sin(i / 20))) for i in range(48000))
        )


def test_safe(t):
    check = t.check
    path = t.reaper.dir + "/safe.rpp"
    reopen = f"r.Main_SaveProjectEx(0, [[{path}]], 0) r.Main_openProject([[noprompt:{path}]])"

    # all that belongs to a region
    rich_track(t)
    t.lua(reopen)  # a plug-in writes its settings differently the first time
    plain = t.world()
    names = plain.lanes[0].names()
    check("the scene has three regions", len(names) == 3, names)
    check("with automation", "VOLENV" in "".join(plain.lanes[0].regions))
    t.step("A.new(T(1))")
    t.step("A.new(T(1))")
    world = t.world()
    check(
        "hidden with all that belongs to them",
        world.lanes[1].regions == plain.lanes[0].regions,
    )
    t.lua(reopen)
    check(
        "the same after saving and opening",
        t.world().lanes[1].regions == plain.lanes[0].regions,
        t.world(),
    )
    check("the names too", t.lua('return table.concat(A.read(T(1)).names, " ")') == "A B C")
    check("and which one is active", t.lua("return A.active_name(T(1))") == "C")
    with open(path) as file:
        saved = file.read()
    check(
        "the audio file stands in the project file",
        saved.count("tone.wav") == 2,
        saved.count("tone.wav"),
    )
    t.step("A.activate(T(1), 1)")
    t.step("A.duplicate(T(1), A.new_groups())")
    world = t.world()
    clean = lambda lane: [re.sub(r"\nGROUP \d+", "", without_ids(x)) for x in sorted(lane.regions)]
    check(
        "a duplicate has takes, automation, plug-ins, fades, markers",
        sorted(clean(world.lanes[0])) == sorted(clean(world.lanes[1])),
        world,
    )
    locked = t.lua("return tostring(A.has_locked_region(T(1), {true}))")
    check("the engine tells that there are locked regions", locked == "true", locked)
    regions = t.lua(
        """local all=A.read(T(1)) local o={} for place,lane in ipairs(all.lanes) do local n=0 for i=0,r.CountTrackMediaItems(T(1))-1 do
          if r.GetMediaItemInfo_Value(r.GetTrackMediaItem(T(1),i),"I_FIXEDLANE")==lane then n=n+1 end end
          for _,item in ipairs(A.items(T(1),place)) do if r.GetMediaItemInfo_Value(item,"I_FIXEDLANE")~=lane then o[#o+1]="wrong" end end o[#o+1]=n-#A.items(T(1),place) end return table.concat(o," ")"""
    )
    check("the engine gives the regions of each alternative", regions == "0 0 0 0", regions)
    t.step("A.delete(T(1), {false, true, true, true})")
    check(
        "back to the normal track from before",
        t.world().lanes[0].regions == plain.lanes[0].regions,
        t.world(),
    )
    check("... and it is one", t.world().mode == 0)

    # the hidden ones move with the project
    t.two_regions()
    t.step("A.new(T(1))")
    starts = 'local o = {} for i = 0, r.CountTrackMediaItems(T(1)) - 1 do o[#o + 1] = ("%.3f"):format(r.GetMediaItemInfo_Value(r.GetTrackMediaItem(T(1), i), "D_POSITION")) end return table.concat(o, " ")'
    check("positions of the hidden ones", t.lua(starts) == "0.000 4.000", t.lua(starts))
    t.lua("r.GetSet_LoopTimeRange(true, false, 2, 3, false) run(40200)")
    check("empty space inserted: they move along", t.lua(starts) == "0.000 5.000", t.lua(starts))
    t.lua("run(40201)")
    check("the time cut out again", t.lua(starts) == "0.000 4.000", t.lua(starts))
    t.lua("r.SetCurrentBPM(0, 60, true)")
    check("another tempo", t.lua(starts) == "0.000 8.000", t.lua(starts))
    t.lua("r.SetCurrentBPM(0, 120, true)")

    # copies of the track
    t.two_regions()
    t.step("A.new(T(1))")
    t.lua('A.put_into_active(add(1, "b1", 1, 3))')
    first = t.world()
    t.lua(f"r.SetOnlyTrackSelected(T(1)) run({DUPLICATE_TRACKS})")
    t.expect("a duplicated track has them too", "B*=b1 A=a1+a2", 2)
    t.lua("step(function() A.step(T(2), 1) end)")
    t.expect("they are switched on their own", "A*=a1+a2 B=b1", 2)
    check("the first track did not change", t.world() == first, t.world())
    t.lua("step(function() r.DeleteTrack(T(1)) end)")
    t.expect("the first one deleted: its copy keeps all", "A*=a1+a2 B=b1", 1)
    t.undo()
    check("undo: the deleted track is back with all", t.world() == first, t.world())

    # another project
    t.lua(f"r.SetOnlyTrackSelected(T(1)) run(40210) run(40859) run({PASTE})")
    check("a new project with one track", t.lua("return r.CountTracks(0)") == "1")
    t.expect("the track in another project", "B*=b1 A=a1+a2")
    t.step("A.step(T(1), 1)")
    t.lua('A.put_into_active(add(1, "a3", 9, 10))')
    t.expect("it is used there", "A*=a1+a2+a3 B=b1")
    t.lua("run(40862)")
    check("the first project is as it was", t.world() == first, t.world())
    t.undo()
    t.redo()
    check("also after undo and redo there", t.world() == first, t.world())
    t.lua("run(40861)")
    t.expect("and the other one too", "A*=a1+a2+a3 B=b1")
    t.lua("run(40862)")

    # frozen: REAPER puts all lanes away and brings them back
    t.two_regions()
    t.step("A.new(T(1))")
    t.lua('A.put_into_active(add(1, "b1", 1, 3))')
    before = t.world()
    t.lua(
        f"r.TrackFX_AddByName(T(1), 'ReaSynth', false, -1) r.SetOnlyTrackSelected(T(1)) run({FREEZE})"
    )
    answer = t.lua("return tostring(A.refusal(T(1)))")
    check("frozen: refused", "rozen" in answer or "nfreeze" in answer, answer)
    # 7.18 puts it into another lane; the button for freezing brings it into the active one
    count = t.lua("return r.CountTrackMediaItems(T(1))")
    check("frozen: one new region", count == "1", count)
    t.lua(reopen + f" r.SetOnlyTrackSelected(T(1)) run({UNFREEZE})")
    world = t.world()
    check(
        "saved, opened, no longer frozen: all are back",
        [sorted(l.names()) for l in world.lanes] == [sorted(l.names()) for l in before.lanes],
        world,
    )
    t.step("A.step(T(1), 1)")
    t.expect("and can be switched", "A*=a1+a2 B=b1")

    # a locked track (REAPER locks what is in its header)
    t.two_regions()
    t.step("A.new(T(1))")
    t.lua(f"r.SetOnlyTrackSelected(T(1)) run({LOCK_TRACK})")
    t.step("A.step(T(1), 1)")
    t.expect("a locked track", "A*=a1+a2 B=")
    t.step("A.duplicate(T(1), A.new_groups())")
    t.expect("... duplicate", "C*=a1+a2 A=a1+a2 B=")
    t.lua(f"run({UNLOCK_TRACK})")

    # a track stack
    t.lua("""new_tracks(4) add(2, "x", 0, 1) add(3, "y", 0, 1) add(4, "z", 0, 1)
        r.SetMediaTrackInfo_Value(T(1), "I_FOLDERDEPTH", 1) r.SetMediaTrackInfo_Value(T(3), "I_FOLDERDEPTH", -1)
        r.Undo_OnStateChangeEx("scene", -1, -1)
        step(function() for i = 1, 3 do A.new(T(i)) end end)""")
    t.expect("a main track", "B*= A=", 1)
    t.expect("a subtrack", "B*= A=x", 2)
    t.expect("the last subtrack", "B*= A=y", 3)
    t.expect("the track behind it has none", "*=z", 4)
    depths = 'local o = "" for i = 1, r.CountTracks(0) do o = o .. value(T(i), "I_FOLDERDEPTH") .. " " end return o:sub(1, -2)'
    check("the stack is still one", t.lua(depths) == "1 0 -1 0", t.lua(depths))
    t.lua(f"r.SetOnlyTrackSelected(T(1)) run({DUPLICATE_TRACKS})")
    t.expect("the stack duplicated", "B*= A=x", 5)
    t.undo()
    t.lua("step(function() for i = 1, 3 do A.activate(T(i), 1) end end)")
    t.expect("switched together", "A*=x B=", 2)

    # many regions
    t.lua("""new_tracks(1) r.PreventUIRefresh(1)
        for i = 0, 1999 do local item = r.AddMediaItemToTrack(T(1)) r.SetMediaItemInfo_Value(item, "D_POSITION", i / 2) r.SetMediaItemInfo_Value(item, "D_LENGTH", 0.4) end
        r.PreventUIRefresh(-1) A.new(T(1))""")
    spent = float(
        t.lua(
            "local t = r.time_precise() step(function() A.step(T(1), 1) end) return r.time_precise() - t"
        )
    )
    check("2000 regions: switched in less than half a second", spent < 0.5, spent)
    print(f"  2000 regions: {spent * 1000:.0f} ms")
    count = t.lua("return r.CountTrackMediaItems(T(1))")
    check("2000 regions are there", count == "2000", count)


def test_without_undo(t):
    """with an undo history that is off nothing helps against a mistake"""
    t.two_regions()
    check = t.check
    plain = t.world()
    check("the undo history is off", t.lua("return tostring(r.Undo_CanUndo2(0))") == "nil")
    for code in (
        "A.new(T(1))",
        "A.duplicate(T(1), A.new_groups())",
        "A.activate(T(1), 1)",
        "A.duplicate(T(1), A.new_groups())",
        "A.show(T(1), true)",
        "A.step(T(1), -1)",
        "A.show(T(1), false)",
        "A.activate(T(1), 1)",
    ):
        t.step(code)
    world = t.expect("without undo", "A*=a1+a2 B= C= D=a1+a2")
    check("the originals are unchanged", world.lanes[0].regions == plain.lanes[0].regions)
    t.step("A.delete(T(1), {false, true, true, true})")
    check("a normal track again", t.world() == plain, t.world())


# ---------------- With the keys and the mouse ----------------

# Logic: Ctrl-Opt-Cmd-N and so on
NEW, DUPLICATE, RENAME = "ctrl+alt+cmd+n", "ctrl+alt+cmd+d", "ctrl+alt+cmd+enter"
DELETE_INACTIVE, SHOW = "ctrl+alt+cmd+delete", "ctrl+alt+a"
NEXT, PREVIOUS = "ctrl+alt+up", "ctrl+alt+down"


class User(Tester):
    def __init__(self, reaper, report):
        super().__init__(reaper, report)
        self.keys = Keys(reaper.d, reaper)

    def lanes(self, track=1):
        return " ".join(repr(lane) for lane in self.world(track).lanes)

    def until(self, what, expected, undo=None, track=1):
        """waits for these lanes, and for the name of the undo step"""
        good = wait(lambda: self.lanes(track) == expected, 5)
        self.check(what, good, f"{self.lanes(track)}, expected {expected}")
        if undo:
            step = self.lua("return tostring(r.Undo_CanUndo2(0))")
            self.check(f"... undo step {undo}", step == "ReaPertino: " + undo, step)

    def letter(self, track=1):
        """what the header of the track shows: 0 nothing, 1 to 6 a letter, 7 dots"""
        return self.lua(f"""local track, index = T({track}), nil
            for i = 0, 499 do
              local name = r.ThemeLayout_GetParameter(i)
              if not name then break end
              if name == "lgLetter{(track - 1) // 3}" then index = i end
            end
            return index and select(3, r.ThemeLayout_GetParameter(index)) >> {(track - 1) % 3 * 8} & 255 or "?\"""")

    def command(self, name):
        self.lua(f'run(r.NamedCommandLookup("_RSREAPERTINO_{name}"))')

    def button(self, track=1):
        """the middle of the button with the letter: above the pan knob, beside the name"""
        place = self.lua(f"""local left, right, top, bottom
            for x = 100, 700 do for y = 60, 700, 3 do
              local track, what = r.GetThingFromPoint(x, y)
              if track == T({track}) and what == "tcp.pan" then left, right = left or x, x end
              if track == T({track}) and what == "tcp.label" then top, bottom = math.min(top or y, y), math.max(bottom or y, y) end
            end end
            return (left + right) // 2 .. " " .. (top + bottom) // 2""")
        return tuple(int(x) for x in place.split())

    def menu(self, *keys, track=1):
        """clicks the button, then chooses with the keys"""
        x, y = self.button(track)
        self.keys.click(x + 400, 700)  # or two clicks could be a double click
        self.keys.move(x, y)
        time.sleep(0.2)
        self.keys.button(1, 1)
        time.sleep(0.05)
        self.keys.button(1, 0)
        time.sleep(0.5)
        for key in keys:
            self.keys.press(key, seen=False)
            time.sleep(0.05)
        time.sleep(0.3)


def test_act(t):
    check, press = t.check, t.keys.press
    t.lua("if r.GetToggleCommandState(40078) == 1 then run(40078) end")
    t.two_regions()
    t.lua("r.SetOnlyTrackSelected(T(1)) r.SetCursorContext(0)")
    time.sleep(0.5)
    check("a track without alternatives shows no letter", t.letter() == "0", t.letter())

    press(NEXT)
    t.until("Next without alternatives: nothing", "*=a1+a2")
    press(NEW)
    t.until("New", "B*= A=a1+a2", "New track alternative")
    check("the letter B", wait(lambda: t.letter() == "2", 3), t.letter())
    press(NEXT)
    t.until("Next", "A*=a1+a2 B=", "Switch track alternative")
    check("the letter A", wait(lambda: t.letter() == "1", 3), t.letter())
    press(DUPLICATE)
    t.until("Duplicate", "C*=a1+a2 A=a1+a2 B=", "Duplicate track alternative")
    press(PREVIOUS)
    t.until("Previous", "B*= C=a1+a2 A=a1+a2", "Switch track alternative")
    press(SHOW)
    check("Show Inactive", wait(lambda: t.world().collapsed == 0, 3), t.world())
    press(SHOW)
    check("Hide Inactive", wait(lambda: t.world().collapsed == 2, 3), t.world())
    press(RENAME, seen=False)
    check(
        "a window asks for the name",
        wait(lambda: "Rename track" in str(t.reaper.windows()), 4),
        t.reaper.windows(),
    )
    for key in ("x", "y", "enter"):
        press(key, seen=False)
    t.until("Rename", "xy*= C=a1+a2 A=a1+a2", "Rename track alternative")
    check("dots for another name", wait(lambda: t.letter() == "7", 3), t.letter())
    press("cmd+z")
    t.until("Undo with the key", "B*= C=a1+a2 A=a1+a2")
    check("the letter follows undo", wait(lambda: t.letter() == "2", 3), t.letter())
    press(NEXT)
    t.command("ALTERNATIVE_RENAME_BY_REGION")
    t.until("Rename by Region", "a1*=a1+a2 A=a1+a2 B=", "Rename track alternative")
    press(DELETE_INACTIVE)
    t.until("Delete Inactive", "*=a1+a2", "Delete inactive track alternatives")
    check("no letter any more", wait(lambda: t.letter() == "0", 3), t.letter())
    press("cmd+z")
    t.until("... and Undo", "a1*=a1+a2 A=a1+a2 B=")

    # locked regions and recording
    t.lua(
        'r.SetMediaItemInfo_Value(r.GetTrackMediaItem(T(1), 0), "C_LOCK", 1) r.SetMediaItemInfo_Value(r.GetTrackMediaItem(T(1), 1), "C_LOCK", 1)'
    )
    press(DELETE_INACTIVE)
    t.until("Delete Inactive with a locked region: nothing", "a1*=a1+a2 A=a1+a2 B=")

    # several tracks
    t.two_regions()
    t.lua("r.SetOnlyTrackSelected(T(1)) r.SetTrackSelected(T(2), true)")
    press(NEW)
    t.until("two selected tracks: the first", "B*= A=a1+a2")
    t.until("... the second", "B*= A=z", track=2)
    press("cmd+z")
    t.until("one Undo for both", "*=a1+a2")
    t.until("one Undo for both", "*=z", track=2)

    # the button
    t.lua("r.SetOnlyTrackSelected(T(1)) step(function() A.new(T(1)) end)")
    time.sleep(1)
    t.menu("down", "enter")
    t.until("the button: New", "C*= A=a1+a2 B=", "New track alternative")
    t.menu("esc")
    t.until("the menu closed without a choice", "C*= A=a1+a2 B=")
    t.menu(*["down"] * 5, "enter")
    t.until("the button: the first one", "A*=a1+a2 B= C=", "Switch track alternative")

    # the other commands and the hidden regions
    t.two_regions()
    t.step("A.new(T(1))")
    t.lua(
        'A.put_into_active(add(1, "b1", 0, 2)) A.put_into_active(add(1, "b2", 2, 4)) r.SetOnlyTrackSelected(T(1)) r.SetCursorContext(1) r.Undo_OnStateChangeEx("scene", -1, -1)'
    )
    selected = """local o = {} for i = 0, r.CountMediaItems(0) - 1 do local item = r.GetMediaItem(0, i)
        if r.IsMediaItemSelected(item) then o[#o + 1] = r.GetTakeName(r.GetActiveTake(item)) end end table.sort(o) return table.concat(o, " ")"""
    press("cmd+a")
    check(
        "Select All: only what is seen",
        wait(lambda: t.lua(selected) == "b1 b2 z", 3),
        t.lua(selected),
    )
    t.lua("r.SetMediaItemSelected(item_named('z'), false)")
    press("cmd+j")
    time.sleep(1)
    world = t.world()
    check(
        "Join leaves the hidden ones alone",
        len(world.lanes[0].regions) == 1 and world.lanes[1].names() == ["a1", "a2"],
        world,
    )
    press("cmd+z")
    t.until("... Undo", "B*=b1+b2 A=a1+a2")
    t.step("A.show(T(1), true)")
    press("cmd+a")
    press("cmd+j")
    wait(lambda: len(t.world().lanes[0].regions) == 1, 4)
    world = t.world()
    check(
        "Join while they are shown: the active one only",
        len(world.lanes[0].regions) == 1 and world.lanes[1].names() == ["a1", "a2"],
        world,
    )
    press("cmd+z")
    press("cmd+z")
    t.until("... Undo", "B*=b1+b2 A=a1+a2")
    t.lua("r.SelectAllMediaItems(0, false) r.SetEditCurPos(1, false, false)")
    press("cmd+t")
    time.sleep(0.4)
    t.until("Split without a selected region: nothing", "B*=b1+b2 A=a1+a2")
    press("cmd+a")
    press("cmd+t")
    t.until("Split what is selected", "B*=b1+b1+b2 A=a1+a2")
    press("cmd+z")
    press("cmd+a")
    press("backspace")
    t.until("Delete what is selected", "B*= A=a1+a2")
    press("backspace")
    time.sleep(0.4)
    check(
        "Delete again: the track stays, it has hidden regions",
        t.lua("return r.CountTracks(0)") == "2",
    )
    press("cmd+z")
    t.until("... Undo", "B*=b1+b2 A=a1+a2")
    t.lua("r.SetOnlyTrackSelected(T(1)) r.SetCursorContext(0)")
    press("cmd+backspace")
    time.sleep(0.5)
    check(
        "no track is lost by the key that deletes tracks without Undo",
        t.lua("return r.CountTracks(0)") in "12",
    )

    # new regions of our commands
    t.two_regions()
    t.step("A.new(T(1))")
    t.lua("r.SetOnlyTrackSelected(T(1)) r.SetEditCurPos(0, false, false)")
    t.command("REGION_HERE")
    wait(lambda: len(t.world().lanes[0].regions) == 1, 4)
    world = t.world()
    check(
        "Create MIDI Region: in the active one, though an inactive one has a region there",
        len(world.lanes[0].regions) == 1 and world.lanes[1].names() == ["a1", "a2"],
        world,
    )
    t.step("A.new(T(1))")
    answer = t.lua(f"""local engine = dofile([[{ROOT}/scripts/reapertino_pattern.lua]])
        local item, why = engine.create_region(T(1), 0, engine.new_pattern(), "Pattern") return tostring(why)""")
    check("a pattern region too", len(t.world().lanes[0].regions) == 1, (answer, t.world()))

    # a copy of the track without regions
    t.two_regions()
    t.step("A.new(T(1))")
    t.lua("r.SetOnlyTrackSelected(T(1)) r.SetCursorContext(0)")
    press("cmd+d")
    check(
        "a new track with the same settings",
        wait(lambda: t.lua("return r.CountTracks(0)") == "3", 3),
    )
    t.until("... is a normal one", "*=", track=2)
    check(
        "... and has no mark",
        "reapertino_alternatives"
        not in t.lua('return select(2, r.GetTrackStateChunk(T(2), "", false))'),
    )
    t.until("... the first one is as before", "B*= A=a1+a2")

    # the button for freezing
    t.lua('r.TrackFX_AddByName(T(1), "ReaSynth", false, -1) A.put_into_active(add(1, "b1", 0, 2))')
    before = t.lanes()
    t.lua("r.SetOnlyTrackSelected(T(1))")
    t.command("FREEZE_ON")
    check("frozen", wait(lambda: t.lua("return value(T(1), 'I_FREEZECOUNT')") == "1", 8))
    heard = t.lua(
        "return r.CountTrackMediaItems(T(1)) .. ' ' .. r.GetMediaItemInfo_Value(r.GetTrackMediaItem(T(1), 0), 'C_LANEPLAYS')"
    )
    check("the frozen region is heard", heard in ("1 1.0", "1 1"), heard)
    press(NEXT)
    time.sleep(0.4)
    check("no switching while it is frozen", t.lua("return value(T(1), 'I_FREEZECOUNT')") == "1")
    t.command("FREEZE_OFF")
    t.until("no longer frozen: all are back", before)
    t.lua("r.DeleteTrackMediaItem(T(1), item_named('b1'))")

    # recording
    t.lua("""r.DeleteTrack(T(2)) r.SetOnlyTrackSelected(T(1)) r.SetEditCurPos(0, false, false)
        r.SetMediaTrackInfo_Value(T(1), "I_RECMODE", 1) r.SetMediaTrackInfo_Value(T(1), "I_RECARM", 1) run(1013)""")
    check("it records", wait(lambda: t.lua("return r.GetPlayState()") == "5", 4))
    time.sleep(0.6)
    press(NEXT)
    time.sleep(0.3)
    check("no switching while recording", t.lua("return A.active_name(T(1))") == "B")
    t.lua("run(40667)")
    time.sleep(0.8)
    world = t.world()
    check(
        "the recording is in the active one",
        len(world.lanes) == 2
        and len(world.lanes[0].regions) == 1
        and world.lanes[1].names() == ["a1", "a2"],
        world,
    )
    press(NEXT)
    time.sleep(0.4)
    world = t.world()
    check(
        "and goes away with it",
        world.lanes[0].names() == ["a1", "a2"] and len(world.lanes[1].regions) == 1,
        world,
    )
    check("no script has failed", not t.reaper.faults(), t.reaper.faults())


# ---------------- Together with the other parts ----------------


def tell_what_panels_show(reaper):
    """the installed Flex panel also writes down the names of the regions it is for"""
    names = """
    do local o = {} for i, item in ipairs(items) do o[i] = r.GetTakeName(r.GetActiveTake(item)) end
    r.SetExtState("AlternativesTest", "%s", table.concat(o, " "), false) end
"""
    for file, line, key in (
        ("flex_panel_regions", "    local sets, why = F.sets(items)\n", "time"),
        ("pitch_region_find", "  if #items == 0 and has_midi then\n", "pitch"),
    ):
        path = f"{reaper.dir}/{SCR_DIR}/reapertino_{file}.lua"
        with open(path) as f:
            text = f.read()
        assert text.count(line) == 1
        text = text.replace(line, names % key + line)
        if key == "pitch":  # the region at the playhead is found later
            line = '  if #items == 0 then\n    return items, "Select a recording'
            assert text.count(line) == 1
            text = text.replace(line, names % key + line)
        with open(path, "w") as f:
            f.write(text)
    path = f"{reaper.dir}/{SCR_DIR}/reapertino_list_panel_rows.lua"
    with open(path) as f:
        text = f.read()
    line = "      panel.rows = Data.regions(panel.selected_tracks_only)\n"
    assert text.count(line) == 1
    tell = """      do local o = {} for i, row in ipairs(panel.rows) do o[i] = Data.region_name(row) end
      reaper.SetExtState("AlternativesTest", "list", table.concat(o, " "), false) end\n"""
    with open(path, "w") as f:
        f.write(text.replace(line, line + tell))


def test_together(t):
    """MIDI Transform, Show Other Regions, Live Loops, Bounce in Place, Flex, List Editors, loops, arrow keys, Undo and Redo"""
    check, press, lua = t.check, t.keys.press, t.lua
    wav = t.reaper.dir + "/tone.wav"
    write_wav(wav)
    audio = f"""local function audio(name, from)
          local item = r.AddMediaItemToTrack(T(1))
          local take = r.AddTakeToMediaItem(item)
          r.SetMediaItemTake_Source(take, r.PCM_Source_CreateFromFile([[{wav}]]))
          r.SetMediaItemInfo_Value(item, "D_POSITION", from) r.SetMediaItemInfo_Value(item, "D_LENGTH", 1)
          r.GetSetMediaItemTakeInfo_String(take, "P_NAME", name, true)
          return item
        end """
    every = "for i = 0, r.CountMediaItems(0) - 1 do r.SetMediaItemSelected(r.GetMediaItem(0, i), true) end "

    def scene():
        lua(
            audio
            + """new_tracks(2) add(1, "a1", 0, 2) add(1, "a2", 2.5, 3.5) audio("wa", 4)
            A.new(T(1))
            A.put_into_active(add(1, "b1", 0, 2)) A.put_into_active(add(1, "b2", 2.5, 3.5)) A.put_into_active(audio("wb", 4))
            r.SetOnlyTrackSelected(T(1)) r.SelectAllMediaItems(0, false) r.SetEditCurPos(0, false, false)
            r.Undo_OnStateChangeEx("scene", -1, -1)"""
        )
        return t.world()

    before = scene()
    hidden = before.lanes[1]
    check("the scene", hidden.names() == ["a1", "a2", "wa"], before)
    t.keys.numlock()

    def untouched(what):
        world = t.world()
        check(
            f"{what}: nothing changed in the inactive one",
            world.lanes[1].regions == hidden.regions,
            world,
        )

    # commands that change nothing, while REAPER has selected hidden regions
    lua('step(function() r.SetMediaTrackInfo_Value(T(2), "D_VOL", 0.5) end, "volume")')
    t.undo()
    steps = lambda: lua(
        "return tostring(r.Undo_CanUndo2(0)) .. '/' .. tostring(r.Undo_CanRedo2(0))"
    )
    was = steps()
    check("there is something for Redo", was == "scene/volume", was)
    for name in ("ZOOM_SAVE_1", "GO_START", "MARKER_LIST", "MARKER_LIST", "INSPECTOR", "INSPECTOR"):
        if lua(f'return r.NamedCommandLookup("_RSREAPERTINO_{name}")') == "0":
            continue
        lua(every)
        t.command(name)
        time.sleep(0.3)
        t.reaper.rounds(6)
        check(f"{name}: no undo step, Redo stays", steps() == was, steps())
        left = lua(
            "local n = 0 for i = 0, r.CountSelectedMediaItems(0) - 1 do if r.GetMediaItemInfo_Value(r.GetSelectedMediaItem(0, i), 'C_LANEPLAYS') < 0 then n = n + 1 end end return n"
        )
        check(f"{name}: no hidden region stays selected", left == "0", left)
    lua("r.SetOnlyTrackSelected(T(2))")
    press(NEXT)
    time.sleep(0.4)
    check(
        "Next on a track without: no undo step, Redo stays",
        steps().split("/")[1] == "volume",
        steps(),
    )

    # arrow keys
    hidden = scene().lanes[1]
    lua("r.SetCursorContext(1) r.SetMediaItemSelected(item_named('b1'), true)")
    selected = "local o = {} for i = 0, r.CountSelectedMediaItems(0) - 1 do o[#o + 1] = r.GetTakeName(r.GetActiveTake(r.GetSelectedMediaItem(0, i))) end return table.concat(o, ' ')"
    for key, name in (("right", "b2"), ("right", "wb"), ("left", "b2"), ("left", "b1")):
        press(key)
        time.sleep(0.2)
        check(f"arrow key {key}: {name}", lua(selected) == name, lua(selected))

    # List Editors and loops
    engine = lambda name: f"dofile([[{ROOT}/scripts/reapertino_{name}.lua]])"
    rows = lua(
        f"local o = {{}} for i, row in ipairs({engine('list_data')}.regions(false)) do o[i] = r.GetTakeName(row.take) end return table.concat(o, ' ')"
    )
    check("List Editors: only what is seen", rows == "b1 b2 wb", rows)
    lua('r.SetExtState("ReaPertinoLive", "ListsPage", "region", false)')
    t.command("LISTS")
    seen = lambda key: lua(f'return r.GetExtState("AlternativesTest", "{key}")')
    check("the panel List Editors", wait(lambda: seen("list") == "b1 b2 wb", 8), seen("list"))
    t.command("LISTS")
    answer = lua(f"""local L = {engine("loop_browser")}
        local shown, no = L.describe(item_named("wa"))
        return tostring(shown) .. "|" .. tostring(no) .. "|" .. tostring(L.describe(item_named("wb")) ~= nil) .. "|"
          .. tostring(L.is_there(T(1), {{ name = "wa" }}, 4)) .. "|" .. tostring(L.is_there(T(1), {{ name = "wb" }}, 4))""")
    check(
        "loops: a hidden region is none, and does not lie there",
        answer == "nil|This region lies in a lane that is not heard.|true|false|true",
        answer,
    )

    # an audio track, though its first region is a MIDI one of a hidden alternative
    answer = lua(f"""local L, H = {engine("loop_browser")}, {engine("hidden_regions")}
        r.InsertTrackAtIndex(r.CountTracks(0), false)
        local track = r.GetTrack(0, r.CountTracks(0) - 1)
        r.SetMediaTrackInfo_Value(track, "I_FREEMODE", 2)
        r.CreateNewMIDIItemInProj(track, 0, 2)
        local item = r.AddMediaItemToTrack(track)
        r.SetMediaItemInfo_Value(item, "D_POSITION", 4)
        r.SetMediaItemInfo_Value(item, "D_LENGTH", 1)
        r.SetMediaItemTake_Source(r.AddTakeToMediaItem(item), r.PCM_Source_CreateFromFile([[{wav}]]))
        r.SetMediaItemInfo_Value(item, "I_FIXEDLANE", 1)
        r.SetMediaTrackInfo_Value(track, "C_LANESCOLLAPSED", 2)
        r.SetMediaTrackInfo_Value(track, "C_LANEPLAYS:1", 1)
        r.UpdateTimeline()
        local audio = L.why_not(track, {{}})
        local hidden = H.is_hidden(r.GetTrackMediaItem(track, 0))
        r.DeleteTrackMediaItem(track, item)
        local empty = L.why_not(track, {{}})
        r.DeleteTrack(track)
        return tostring(hidden) .. "|" .. tostring(audio) .. "|" .. tostring(empty)""")
    check(
        "loops: the shown regions say what kind of track it is, the hidden ones only without any",
        answer == "true|nil|This is an audio loop. It needs an audio track.",
        answer,
    )

    # Live Loops reads its sounds from a region on the first track, for a moment
    was = t.world()
    answer = lua(f"""local S = {engine("live_sound")}
        local path, no = S.make({{ path = [[{wav}]], start = 0, sound = 99, length = 1, speed = 1, beats = 2, semitones = 0, gain = 1 }}, 120, 48000)
        return tostring(path or "!" .. tostring(no))""")
    check("Live Loops: makes a sound", answer[:1] != "!", answer)
    if answer[:1] != "!":
        with open(answer, "rb") as f:
            data = f.read()
        check("Live Loops: it can be heard", any(data[200:]), len(data))
    check("Live Loops: the track is as before", t.world() == was, t.world())

    # Flex, both pages
    lua(
        "r.SelectAllMediaItems(0, false) r.SetEditCurPos(4.5, false, false) r.SetOnlyTrackSelected(T(1))"
    )
    t.command("FLEX")
    check("Flex: the region at the playhead", wait(lambda: seen("time") == "wb", 8), seen("time"))
    lua(every)
    check(
        "Flex: of all selected ones those that are seen",
        wait(lambda: seen("time") == "b1 b2 wb", 5),
        seen("time"),
    )
    found = lua(f"""local E = {engine("pitch_engine")} local F = {engine("flex_engine")}
        local R = {engine("pitch_region")}(E, F) return type(R)""")
    check("Flex Pitch loads", found == "table", found)
    answer = lua(f"""local E = {engine("pitch_engine")} local R = {engine("pitch_region")}(E, {engine("flex_engine")})
        local o = {{}} for i, item in ipairs((R.pick(4.5))) do o[#o + 1] = r.GetTakeName(r.GetActiveTake(item)) end
        r.SelectAllMediaItems(0, false)
        for i, item in ipairs((R.pick(4.5))) do o[#o + 1] = r.GetTakeName(r.GetActiveTake(item)) end return table.concat(o, " ")""")
    check("Flex Pitch: selected and at the playhead", answer == "wb wb", answer)
    t.command("FLEX")
    untouched("Flex")

    # the piano roll: other regions, and MIDI Transform
    scene_world = scene()
    hidden = scene_world.lanes[1]
    lua("r.SetCursorContext(1) r.SetMediaItemSelected(item_named('b1'), true) run(40153)")
    check(
        "the piano roll opens",
        wait(lambda: lua("return tostring(r.MIDIEditor_GetActive() ~= nil)") == "true", 6),
    )
    time.sleep(1)
    lua(
        'r.MIDIEditor_OnCommand(r.MIDIEditor_GetActive(), r.NamedCommandLookup("_RSREAPERTINO_MIDI_OTHER_REGIONS_MIDI"))'
    )
    shown = lambda: (
        lua("""local o, i = {}, 0 while true do local take = r.MIDIEditor_EnumTakes(r.MIDIEditor_GetActive(), i, false)
        if not take then break end o[#o + 1] = r.GetTakeName(take) i = i + 1 end table.sort(o) return table.concat(o, " ")""")
    )
    check(
        "Show Other Regions: those of the active one", wait(lambda: shown() == "b1 b2", 5), shown()
    )
    transform = f"local E = {engine('transform_engine')} "
    names = lambda scope: lua(
        transform
        + f"local takes, scope = E.takes('{scope}') local o = {{ scope }} for _, take in ipairs(takes) do o[#o + 1] = r.GetTakeName(take) end return table.concat(o, ' ')"
    )
    lua(every)
    check(
        "MIDI Transform: of all selected ones those that are seen",
        names("regions") == "regions b1 b2",
        names("regions"),
    )
    check("MIDI Transform: in the piano roll", names("editor") == "editor b1", names("editor"))
    lua(
        transform
        + 'step(function() E.apply("regions", E.Sets.from_text("o.pitch=add,1;"), "both", 1) end)'
    )
    world = t.world()
    check(
        "MIDI Transform: the notes changed", world.lanes[0].regions != scene_world.lanes[0].regions
    )
    untouched("MIDI Transform")
    # the piano roll still has b1 when its alternative goes away
    lua("r.SelectAllMediaItems(0, false)")
    before_switch = t.world().lanes[0].regions
    press(NEXT)
    wait(lambda: t.world().lanes[0].names() == ["a1", "a2", "wa"], 4)
    time.sleep(0.5)
    check(
        "MIDI Transform: not the region of the inactive one in the piano roll",
        "b1" not in names("editor"),
        names("editor"),
    )
    check(
        "switching did not touch the notes", t.world().lanes[1].regions == before_switch, t.world()
    )
    lua("if r.MIDIEditor_GetActive() then r.MIDIEditor_OnCommand(r.MIDIEditor_GetActive(), 2) end")

    # Bounce Regions in Place, with the window as it opens
    hidden = scene().lanes[1]
    lua("r.SetCursorContext(1) r.SetMediaItemSelected(item_named('wb'), true)")
    regions = int(lua("return r.CountMediaItems(0)"))
    t.command("BOUNCE_REGIONS")
    check(
        "the window for Bounce in Place",
        wait(lambda: "Bounce Regions in Place" in str(t.reaper.windows()), 6),
        t.reaper.windows(),
    )
    time.sleep(0.6)
    press("enter", seen=False)
    check(
        "a region was written",
        wait(
            lambda: (
                int(lua("return r.CountMediaItems(0)")) != regions
                or "Bounce" in lua("return tostring(r.Undo_CanUndo2(0))")
            ),
            15,
        ),
    )
    time.sleep(0.5)
    untouched("Bounce in Place")

    check("no script has failed", not t.reaper.faults(), t.reaper.faults())


# ---------------- The piano roll ----------------

ROLL = """
local function E() return r.MIDIEditor_GetActive() end
local function active()
  local take = E() and r.MIDIEditor_GetTake(E())
  return take and r.ValidatePtr2(0, take, "MediaItem_Take*") and r.GetTakeName(take) or "none"
end
local function in_roll(editable)
  local names, i = {}, 0
  while E() do
    local take = r.MIDIEditor_EnumTakes(E(), i, editable)
    if not take then break end
    names[#names + 1] = r.GetTakeName(take)
    i = i + 1
  end
  table.sort(names)
  return table.concat(names, " ")
end
local function focus()
  local window = r.BR_Win32_GetFocus()
  local first = window
  while window do
    if window == E() then return "piano roll" end
    window = r.BR_Win32_GetParent(window)
  end
  return tostring(first)
end
local function left_edge()
  local take = r.MIDIEditor_GetTake(E())
  local _, state = r.GetItemStateChunk(r.GetMediaItemTake_Item(take), "", false)
  return r.MIDI_GetProjTimeFromPPQPos(take, tonumber(state:match("CFGEDITVIEW (%S+)")))
end
"""


# ---------------- Commands for regions ----------------

# the alternative that is heard. b1 b2 and b4 b5 overlap, b4 has two takes
HEARD = """add(1, "b1", 1, 6) add(1, "b2", 5, 8) add(1, "b3", 10, 12) add(1, "b4", 14, 17) add(1, "b5", 16, 19)
    local other = r.AddTakeToMediaItem(item_named("b4")) r.GetSetMediaItemTakeInfo_String(other, "P_NAME", "b4x", true)
    r.SetMediaItemTake_Source(other, r.PCM_Source_CreateFromType("MIDI")) r.SetActiveTake(r.GetTake(item_named("b4"), 0)) """
# the other one. Its regions begin and end between those
INACTIVE = 'add(1, "a1", 0, 4) add(1, "a2", 6, 9.5) add(1, "a3", 11, 16) '
# regions, selection, places and lengths of the first track, by the letter of their name
REGIONS = """local function regions(letter)
      local o = {}
      for i = 0, r.CountTrackMediaItems(T(1)) - 1 do
        local item = r.GetTrackMediaItem(T(1), i)
        local get = function(key) return r.GetMediaItemInfo_Value(item, key) end
        local name = r.GetTakeName(r.GetActiveTake(item))
        if name:sub(1, 1) == letter then
          o[#o + 1] = ("%s%s@%.4f+%.4f %s"):format(name, item and r.IsMediaItemSelected(item) and "*" or "", get("D_POSITION"), get("D_LENGTH"),
            letter == "a" and ("%d %d"):format(get("I_FIXEDLANE"), get("C_LANEPLAYS")) or "")
        end
      end
      table.sort(o)
      return table.concat(o, " | ")
    end """
# command, selected regions, what it needs. Those that look for the next region, or for what lies there
COMMANDS = (
    ("PASTE_REPLACE", "b1", "run(40698) r.SetEditCurPos(11, false, false)"),
    ("REMOVE_OVERLAPS", "b1", ""),
    ("REMOVE_OVERLAPS", "b5", ""),
    ("TAKE_NEXT", "b4", ""),
    ("TAKE_PREV", "b4", ""),
    ("TAKE_FOLDER", "b4", ""),
    ("TRIM_TO_NEXT", "b2", ""),
    ("FILL_LOCATORS", "b2", ""),
    ("SHUFFLE_LEFT", "b3", ""),
    ("SHUFFLE_RIGHT", "b2", ""),
    ("SELECT_NEXT", "b2", ""),
    ("SELECT_PREV", "b3", ""),
    ("SELECT_FIRST", "b3", ""),
    ("SELECT_LAST", "b2", ""),
    ("SELECT_OVERLAPPED", "b3", ""),
    ("TO_PLAYHEAD_NEXT", "b2", ""),
)


def test_regions(t):
    """each command gives the alternative that is heard what it gives a normal track, and leaves the other one alone"""

    def result(name, region, before, state):
        make = {"normal": "", "hidden": INACTIVE + "A.new(T(1)) "}
        make["shown"] = make["hidden"] + "A.show(T(1), true) "
        t.lua(
            f"""new_tracks(2) {make[state]} {HEARD}
            for i = 0, r.CountTrackMediaItems(T(1)) - 1 do
              local item = r.GetTrackMediaItem(T(1), i)
              if r.GetTakeName(r.GetActiveTake(item)):sub(1, 1) == "b" then A.put_into_active(item) end
            end
            r.SetEditCurPos(6.5, false, false) r.GetSet_LoopTimeRange2(0, true, true, 4, 11, false) r.GetSet_LoopTimeRange2(0, true, false, 4, 11, false)
            r.SetCursorContext(1) only("{region}") {before} r.Undo_OnStateChangeEx("scene", -1, -1)"""
        )
        inactive = t.lua(REGIONS + 'return regions("a")')
        lanes = "return value(T(1), 'I_NUMFIXEDLANES') .. ' ' .. value(T(1), 'C_LANESCOLLAPSED')"
        was = t.lua(lanes)
        t.command(name)
        active = t.lua(REGIONS + 'return regions("b")')
        same = t.lua(REGIONS + 'return regions("a")') == inactive and t.lua(lanes) == was
        return active, same

    for name, region, before in COMMANDS:
        normal, _ = result(name, region, before, "normal")
        for state in ("hidden", "shown"):
            found, same = result(name, region, before, state)
            t.check(
                f"{name} with {region}, the other alternative is {state}: as on a normal track",
                found == normal,
                f"{found}, expected {normal}",
            )
            t.check(f"{name}, {state}: the other alternative stays", same)

    # out of an alternative that is shown onto a track where the inactive ones are hidden
    t.lua(
        """new_tracks(2) add(1, "a1", 0, 4) A.new(T(1)) A.show(T(1), true) add(2, "c1", 5, 6) A.new(T(2))
        only("a1") r.SetOnlyTrackSelected(T(2)) r.Undo_OnStateChangeEx("scene", -1, -1)"""
    )
    t.command("TO_FOCUSED_TRACK")
    t.expect("Move to Focused Track: into the alternative that is heard", "B*=a1 A=c1", 2)


def audio_kit(wav):
    """Lua: audio(track, name) puts a region into the alternative that is heard, names(regions), engine(name)"""
    return f"""local function audio(track, name)
      local item = r.AddMediaItemToTrack(T(track))
      local take = r.AddTakeToMediaItem(item)
      r.SetMediaItemTake_Source(take, r.PCM_Source_CreateFromFile([[{wav}]]))
      r.SetMediaItemInfo_Value(item, "D_LENGTH", 1)
      r.GetSetMediaItemTakeInfo_String(take, "P_NAME", name, true)
      A.put_into_active(item)
      return item
    end
    local function names(items)
      local o = {{}}
      for i, item in ipairs(items) do
        o[i] = r.GetTakeName(r.GetActiveTake(item)) .. (r.GetMediaItemInfo_Value(item, "C_LANEPLAYS") < 0 and " (hidden)" or "")
      end
      table.sort(o)
      return table.concat(o, ", ")
    end
    local function engine(name) return dofile([[{ROOT}/scripts/reapertino_]] .. name .. ".lua") end """


def test_hidden_audio(t):
    """panels that take many regions at once leave the hidden ones out"""
    wav = t.reaper.dir + "/clicks.wav"
    write_wav(wav)
    scene = "new_tracks(2) " + audio_kit(wav)
    two = 'audio(1, "a") A.new(T(1)) audio(1, "b") '

    found = t.lua(scene + two + 'return names(engine("drums").look().items)')
    t.check("Drum Replacement: only what is heard", found == "b", found)
    # REAPER's Select All takes the hidden ones too
    found = t.lua(scene + two + f'run({SELECT_ALL}) return names(engine("sampler").look().items)')
    t.check("Convert to New Sampler Track: only what is heard", found == "b", found)
    # two microphones that were flexed together, then the first track gets a copy of its alternative
    for is_seen in ("false", "true"):
        found = t.lua(
            scene
            + f"""local items = {{ audio(1, "near"), audio(2, "far") }}
            local F = engine("flex_engine")
            local doc = F.read(F.sets(items)[1])
            doc.set.quantize = true
            local written = F.write(doc, F.plan(doc, {{ {{ t = 0.3, v = 0.5 }}, {{ t = 0.8, v = 0.5 }} }}))
            A.duplicate(T(1), A.new_groups())
            A.show(T(1), {is_seen})
            local set = F.sets({{ items[2] }})[1]
            local plays = 0
            for _, item in ipairs(set) do
              if r.GetMediaItemInfo_Value(item, "C_LANEPLAYS") > 0 then plays = plays + 1 end
            end
            return tostring(written) .. ": " .. names(set) .. ", heard: " .. plays"""
        )
        t.check(
            f"Flex: with the region of the alternative that is heard, not with its original (seen: {is_seen})",
            found == "true: far, near, heard: 2",
            found,
        )


def test_lanes(t):
    """a region in an alternative that is seen, but not heard: some ask whether it is there, others
    whether it is heard. One in a hidden alternative is neither"""
    wav = t.reaper.dir + "/lanes.wav"
    write_wav(wav)
    kit = audio_kit(wav)
    muted = "These regions are muted or locked"
    for is_seen in (True, False):
        # "a" is not heard and comes later, so that whoever takes the last one of both takes it
        scene = (
            kit
            + f"""new_tracks(1) local a = audio(1, "a") r.SetMediaItemInfo_Value(a, "D_POSITION", 0.1)
            A.new(T(1)) local b = audio(1, "b") A.show(T(1), {str(is_seen).lower()}) r.UpdateTimeline()
            local function pick(...) r.SelectAllMediaItems(0, false) for _, x in ipairs {{ ... }} do r.SetMediaItemSelected(x, true) end end
            """
        )
        state = "seen" if is_seen else "hidden"

        def expect(what, code, seen, hidden):
            found = t.lua(scene + code)
            expected = seen if is_seen else hidden
            t.check(f"{what}, the other one is {state}", found == expected, (found, expected))

        expect("Drum Replacement", 'return names(engine("drums").look().items)', "b", "b")
        expect(
            "New Sampler Track: both",
            'pick(a, b) return names(engine("sampler").look().items)',
            "b",
            "b",
        )
        expect(
            "New Sampler Track: the other one",
            'pick(a) return select(2, engine("sampler").look())',
            muted,
            "Select audio regions first",
        )
        bounced = """local seen, why = engine("bounce").look() if not seen then return why end
            return seen.n .. " " .. r.GetTakeName(r.GetActiveTake(seen.first.item))"""
        expect("Bounce in Place: both", "pick(a, b) " + bounced, "1 b", "1 b")
        expect(
            "Bounce in Place: the other one",
            "pick(a) " + bounced,
            "The region is muted",
            "Select a region first",
        )
        expect(
            "List Editors",
            """local items = {} for i, row in ipairs(engine("list_data").regions(false)) do items[i] = row.it end
            return names(items)""",
            "a, b",
            "b",
        )
        expect(
            "a region as a loop",
            'return select(2, engine("loop_browser").describe(a))',
            "This region lies in a lane that is not heard.",
            "This region lies in a lane that is not heard.",
        )
        expect(
            "does the loop lie there already",
            'return tostring(engine("loop_browser").is_there(T(1), { name = "a" }, 0.1))',
            "true",
            "false",
        )
        pitch = """pick() local E = engine("pitch_engine")
            local R = engine("pitch_region")(E, engine("flex_engine")) return names((R.pick(0.5)))"""
        expect("Flex Pitch at the playhead", pitch, "b", "b")
        expect("... with nothing heard", "r.DeleteTrackMediaItem(T(1), b) " + pitch, "", "")
        heard = 'return names(engine("core_base").items_heard(T(1)))'
        expect("what commands look for", heard, "b", "b")
        expect("... with nothing heard", "r.DeleteTrackMediaItem(T(1), b) " + heard, "a", "")

        # REAPER would show a window "Nothing to render!"
        t.lua(
            f"""new_tracks(1) r.TrackFX_AddByName(T(1), "ReaSynth", false, -1) add(1, "a", 0, 1)
            A.new(T(1)) A.show(T(1), {str(is_seen).lower()}) r.Undo_OnStateChangeEx("scene", -1, -1)"""
        )
        t.command("FREEZE_ON")
        time.sleep(0.5)
        t.check(
            f"Freeze: nothing is heard, the other one is {state}: not frozen",
            t.lua("return value(T(1), 'I_FREEZECOUNT')") == "0",
        )


def test_sections(t):
    """what is cut comes back into the same alternative, wherever that is by now"""
    song = """new_tracks(2) add(1, "a1", 0, 4) add(1, "a2", 6, 10) add(2, "z", 0, 10) A.new(T(1))
        A.put_into_active(add(1, "b1", 0, 8)) r.SetEditCurPos(2, false, false)
        r.GetSet_LoopTimeRange2(0, true, true, 2, 7, false) r.Undo_OnStateChangeEx("scene", -1, -1) """
    places = """local o = {} for i = 0, r.CountTrackMediaItems(T(1)) - 1 do local item = r.GetTrackMediaItem(T(1), i)
          o[#o + 1] = ("%s %g+%g"):format(r.GetTakeName(r.GetActiveTake(item)), r.GetMediaItemInfo_Value(item, "D_POSITION"), r.GetMediaItemInfo_Value(item, "D_LENGTH")) end
        table.sort(o) return table.concat(o, ", ")"""

    def check_places(what, expected):
        found = t.lua(places)
        t.check(what, found == expected, f"{found}, expected {expected}")

    t.lua(song)
    before = t.world()
    t.command("CUT_SECTION")
    cut = t.world()
    t.expect("Cut Section takes it from all alternatives", "B*=b1+b1 A=a1+a2")
    t.command("INSERT_SECTION")
    t.expect("Insert Section brings all of it back", "B*=b1+b1+b1 A=a1+a1+a2+a2")
    check_places("... to its old place", "a1 0+2, a1 2+2, a2 6+1, a2 7+3, b1 0+2, b1 2+5, b1 7+1")
    after = t.world()
    t.undo()
    t.check("... Undo", t.world() == cut, t.world())
    t.undo()
    t.check("... Undo of the cut", t.world() == before, t.world())
    t.redo(2)
    t.check("... Redo of both", t.world() == after, t.world())

    t.lua(song)
    t.command("CUT_SECTION")
    t.command("ALTERNATIVE_NEXT")
    t.expect("the other alternative is chosen", "A*=a1+a2 B=b1+b1")
    t.command("INSERT_SECTION")
    t.expect("Insert Section: each region into its own alternative", "A*=a1+a1+a2+a2 B=b1+b1+b1")

    for is_seen in ("false", "true"):
        t.lua(song + f"A.show(T(1), {is_seen})")
        t.command("COPY_SECTION")
        t.lua(
            "A.new(T(1)) A.delete(T(1), {[1] = true, [2] = true}) r.SetEditCurPos(12, false, false)"
        )
        t.command("INSERT_SECTION")
        t.expect(
            f"Insert Section: only what was heard, when the alternatives are gone (seen: {is_seen})",
            "*=b1",
        )


def test_piano(t):
    """the piano roll goes along when its region is hidden: with keys, menu, Undo and Redo"""
    check, press = t.check, t.keys.press
    lua = lambda code: t.lua(ROLL + code)
    t.keys.numlock()
    active = lambda: lua("return active()")
    history = lambda: lua(
        "return tostring(r.Undo_CanUndo2(0)) .. '/' .. tostring(r.Undo_CanRedo2(0))"
    )

    def all_notes():
        """{alternative: the events of its regions}. The view of the piano roll is in a region, too"""
        return {
            lane.name: [re.findall(r"^E .*|^IGUID .*", text, re.M) for text in lane.regions]
            for lane in t.world().lanes
        }

    def goes_to(what, name):
        check(f"{what}: the piano roll shows {name}", wait(lambda: active() == name, 5), active())
        t.reaper.rounds(10)
        now = lua("return active() .. '|' .. in_roll(true)")
        check("... it stays, and nothing else can be edited", now == f"{name}|{name}", now)

    def scene(open_region="a2"):
        """A: a1 a2 far. B: b1 b2, a little later than those of A. C: no MIDI region"""
        lua("if E() then r.MIDIEditor_OnCommand(E(), 2) end")
        t.lua(f"""new_tracks(2) add(1, "a1", 0, 2) add(1, "a2", 4, 6) add(1, "far", 20, 22) add(2, "other", 4, 6)
            A.new(T(1)) A.put_into_active(add(1, "b1", 0.5, 2)) A.put_into_active(add(1, "b2", 4.5, 6))
            A.new(T(1)) A.activate(T(1), 1)
            r.SetOnlyTrackSelected(T(1)) r.SelectAllMediaItems(0, false)
            r.SetMediaItemSelected(item_named("{open_region}"), true) run(40153)
            r.SelectAllMediaItems(0, false) r.SetCursorContext(0)
            r.Undo_OnStateChangeEx("scene", -1, -1)""")
        wait(lambda: active() == open_region, 6)
        time.sleep(1)

    scene()
    check("the scene", active() == "a2", active())
    notes = all_notes()
    before, edge = lua("return focus()"), float(lua("return left_edge()"))
    press(NEXT)
    goes_to("Next", "b2")
    check("... the keyboard focus stays", lua("return focus()") == before, lua("return focus()"))
    now = float(lua("return left_edge()"))
    check("... the view stays", abs(now - edge) < 0.02, (edge, now))
    check(
        "... no undo step but the switch",
        history() == "ReaPertino: Switch track alternative/nil",
        history(),
    )
    selected = lua("return r.CountSelectedMediaItems(0)")
    check("... nothing is selected", selected == "0", selected)
    press("cmd+z")
    goes_to("Undo", "a2")
    check("... Redo stays", history() == "scene/ReaPertino: Switch track alternative", history())
    press("cmd+shift+z")
    goes_to("Redo", "b2")
    check("... and Undo", history() == "ReaPertino: Switch track alternative/nil", history())
    now = all_notes()
    check("no notes have changed", now == notes, (notes, now))

    # typed and drawn notes go into what is heard
    lua(
        "r.MIDIEditor_OnCommand(E(), 40006) r.MIDIEditor_OnCommand(E(), 40667)"
    )  # all notes, delete
    lanes = all_notes()
    check(
        "an edit changes the active one only", lanes["A"] == notes["A"] and lanes["B"] != notes["B"]
    )

    # the menu of the letter
    scene()
    t.lua("if r.GetToggleCommandState(40078) == 1 then run(40078) end")
    t.menu(*["down"] * 6, "enter")
    t.until("the menu", "B*=b1+b2 C= A=a1+a2+far")
    goes_to("the menu", "b2")

    # no region at this place
    scene("far")
    press(NEXT)
    goes_to("nothing at this place, the nearest one", "b2")

    # a1 is nearer, but not heard. REAPER never has a region that is seen and silent on a track that
    # also hides some, so this tells the script that it is so
    scene()
    went_to = lua(f"""
        local plays = {{ a1 = 0, a2 = -1, far = 1, b1 = -1, b2 = -1 }}
        local real = reaper
        reaper = setmetatable({{
          GetMediaItemInfo_Value = function(item, what)
            local name = what == "C_LANEPLAYS" and real.GetTakeName(real.GetActiveTake(item))
            return plays[name] or real.GetMediaItemInfo_Value(item, what)
          end,
        }}, {{ __index = real }})
        local is_fine, fault = pcall(function()
          dofile("{ROOT}/scripts/reapertino_other_regions.lua").leave_hidden()
        end)
        reaper = real
        return is_fine and active() or fault""")
    check("a region that is not heard is no place to go to", went_to == "far", went_to)

    # none at all
    scene()
    press(PREVIOUS)
    t.until("an alternative without regions", "C*= A=a1+a2+far B=b1+b2")
    check("... the piano roll closes", wait(lambda: active() == "none", 5), active())
    check(
        "... no undo step but the switch",
        history() == "ReaPertino: Switch track alternative/nil",
        history(),
    )
    press(NEXT)
    t.until("... the keys work", "A*=a1+a2+far B=b1+b2 C=")
    # from the piano roll, so that the keys were there
    scene()
    lua("r.BR_Win32_SetFocus(r.MIDIEditor_GetActive())")
    press(PREVIOUS)
    check("closed with the keys in it", wait(lambda: active() == "none", 5), active())
    t.until("... the switch", "C*= A=a1+a2+far B=b1+b2")
    press(NEXT)
    t.until("... the keys go to the arrange window", "A*=a1+a2+far B=b1+b2 C=")

    # the keys in the piano roll
    scene()
    lua("r.BR_Win32_SetFocus(r.MIDIEditor_GetActive())")
    check("the piano roll has the keys", lua("return focus()") == "piano roll")
    press(NEXT)
    goes_to("Next in the piano roll", "b2")
    check("... it keeps the keys", lua("return focus()") == "piano roll", lua("return focus()"))

    # shown lanes: the choice of the user
    scene()
    press(SHOW)
    wait(lambda: t.world().collapsed == 0, 3)
    press(NEXT)
    t.until("Next while all are shown", "B*=b1+b2 C= A=a1+a2+far")
    t.reaper.rounds(15)
    check("... the piano roll stays", active() == "a2", active())
    press(SHOW)
    goes_to("hidden again", "b2")

    # another track, and Show Other Regions
    scene("other")
    press(NEXT)
    t.until("another track is in the piano roll", "B*=b1+b2 C= A=a1+a2+far")
    t.reaper.rounds(10)
    check("... it stays there", active() == "other", active())
    scene()
    lua(
        'r.MIDIEditor_OnCommand(E(), r.NamedCommandLookup("_RSREAPERTINO_MIDI_OTHER_REGIONS_MIDI"))'
    )
    wait(lambda: lua("return in_roll(false)") == "a1 a2 far", 4)
    press(NEXT)
    seen = lambda: lua("return active() .. '|' .. in_roll(false) .. '|' .. in_roll(true)")
    check("with Show Other Regions", wait(lambda: seen() == "b2|b1 b2|b2", 5), seen())
    lua(
        'r.MIDIEditor_OnCommand(E(), r.NamedCommandLookup("_RSREAPERTINO_MIDI_OTHER_REGIONS_MIDI"))'
    )
    check("no script has failed", not t.reaper.faults(), t.reaper.faults())


# ---------------- What is seen ----------------


def test_look(t, report, look, folder):
    """the letter is there at every size, and over nothing else. Found by comparing pictures with and without it"""
    from PIL import Image, ImageChops
    from test_header_slots import WIDTH_FOR_BOTH, WIDTH_FOR_COLUMN, Scale

    check, reaper = t.check, t.reaper
    t.lua("if r.GetToggleCommandState(40078) == 1 then run(40078) end")
    count = 0

    def picture():
        nonlocal count
        time.sleep(0.6)
        count += 1
        path = f"{folder or reaper.dir}/alternatives-{look}-{reaper.scale_for_test}-{count}.png"
        reaper.shot(path)
        return Image.open(path).convert("RGB")

    def places():
        """rectangles of the elements of REAPER in this header, and the header"""
        text = t.lua("""local found, out = {}, {}
            for y = 0, 900 do for x = 0, 1800 do
              local track, what = r.GetThingFromPoint(x, y)
              if track == T(1) and what:find("^tcp") then
                for _, name in ipairs { what:match("^%S+"), "header" } do
                  local f = found[name] or { x, y, x, y }
                  found[name] = { math.min(f[1], x), math.min(f[2], y), math.max(f[3], x), math.max(f[4], y) }
                end
              end
            end end
            for name, f in pairs(found) do out[#out + 1] = name .. " " .. table.concat(f, " ") end
            return table.concat(out, "\\n")""")
        rows = [line.split() for line in text.split("\n")]
        return {row[0]: tuple(int(x) for x in row[1:]) for row in rows}

    scale = reaper.scale_for_test

    def check_header(name, scale_height):
        height = scale_height * scale
        t.lua(
            f"""new_tracks(1) r.GetSetMediaTrackInfo_String(T(1), "P_NAME", "Vox", true)
            r.SetMediaTrackInfo_Value(T(1), "I_HEIGHTOVERRIDE", {int(height)}) r.TrackList_AdjustWindows(false)"""
        )
        t.step("A.new(T(1))")
        t.step("A.step(T(1), 1)")
        wait(lambda: t.letter() == "1", 5)
        with_letter = picture()
        where = places()
        # the same lanes without the text that makes them alternatives: only the letter goes
        t.lua('r.GetSetMediaTrackInfo_String(T(1), "P_EXT:reapertino_alternatives", "", true)')
        wait(lambda: t.letter() == "0", 5)
        without = picture()
        left, top, right, bottom = where["header"]
        difference = (
            ImageChops.difference(without, with_letter).convert("L").point(lambda v: 255 * (v > 12))
        )
        box = difference.crop((left, top, right + 1, bottom + 1)).getbbox()
        if not check(f"{name}: there is a letter", box):
            return
        box = (box[0] + left, box[1] + top, box[2] + left - 1, box[3] + top - 1)
        size = (box[2] - box[0] + 1, box[3] - box[1] + 1)
        expected = (18 * scale, 17 * scale)
        check(
            f"{name}: as big as the other buttons",
            all(abs(a - b) <= 2 * scale for a, b in zip(size, expected)),
            (size, expected),
        )
        for element, other in where.items():
            if element in ("header", "tcp", "tcp.custom.letter_do") or "custom" in element:
                continue
            apart = other[2] < box[0] or other[0] > box[2] or other[3] < box[1] or other[1] > box[3]
            check(f"{name}: not over {element}", apart, (box, other))

    heights = (30, 38, 48, 72, 150)
    for height in heights:
        check_header(f"{look}, {scale:g}x, {height} px high", height)
    # with the columns of the plug-ins and the sends right of the letter
    t.lua(f'new_tracks(1) r.SetMediaTrackInfo_Value(T(1), "I_HEIGHTOVERRIDE", {int(600 * scale)})')
    t.lua("r.TrackList_AdjustWindows(false)")
    columns = Scale(reaper, report, scale)
    # REAPER takes this much of the header for its arrow, on each track with lanes
    lane_arrow = 20
    for number, width in enumerate((WIDTH_FOR_COLUMN, WIDTH_FOR_BOTH), 1):
        width += lane_arrow + 4
        t.lua(f'r.SetMediaTrackInfo_Value(T(1), "I_HEIGHTOVERRIDE", {int(600 * scale)})')
        t.lua("r.TrackList_AdjustWindows(false)")
        time.sleep(0.3)
        columns.show("both", width)
        for height in heights:
            check_header(f"{look}, {scale:g}x, {width} px wide, {height} px high", height)
        # empty lists are no elements for REAPER
        t.lua('r.TrackFX_AddByName(T(1), "ReaEQ", false, -1)')
        t.lua("r.InsertTrackAtIndex(1, false) r.CreateTrackSend(T(1), T(2))")
        time.sleep(0.4)
        found = {name for name in places() if name in ("tcp.fxlist", "tcp.sendlist")}
        check(f"{look}, {scale:g}x, {width} px wide: {number} columns", len(found) == number, found)


def main():
    if PART in ("engine", "random", "safe"):
        report = Report(f"alternatives {PART}")
        with lab(ini={"undomaxmem": 100}) as reaper:
            reaper.close_about()
            tester = Tester(reaper, report)
            if PART == "engine":
                test_engine(tester)
                test_refusals(tester)
            elif PART == "random":
                test_random(tester, int(ARGUMENTS[1] or 1))
            else:
                test_safe(tester)
        if PART == "safe":
            with lab(ini={"undomaxmem": 0}) as reaper:
                reaper.close_about()
                test_without_undo(Tester(reaper, report))
        return report.end()
    if PART in ("act", "together", "regions", "piano"):
        report = Report("alternatives " + PART)
        reaper = installed()
        if PART == "together":
            tell_what_panels_show(reaper)
        with reaper:
            reaper.close_about()
            for test in {
                "act": (test_act,),
                "together": (test_together,),
                "regions": (test_regions, test_hidden_audio, test_lanes, test_sections),
                "piano": (test_piano,),
            }[PART]:
                test(User(reaper, report))
        return report.end()
    if PART == "look":
        look = ARGUMENTS[1] or "dark13"
        report = Report(f"alternatives look {look}")
        for scale in (1, 1.25, 1.5, 2):
            with installed(
                variant=look, size=(2400, 1500), **({"scale": scale} if scale > 1 else {})
            ) as reaper:
                reaper.close_about()
                reaper.scale_for_test = scale
                test_look(User(reaper, report), report, look, ARGUMENTS[2])
        return report.end()


if __name__ == "__main__":
    sys.exit(main())
