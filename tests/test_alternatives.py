#!/usr/bin/env python3
"""Track alternatives: nobody may ever lose a region.
  python3 tests/test_alternatives.py engine          each function of scripts/reapertino_alternatives.lua, with the exact result
  python3 tests/test_alternatives.py random [seed]   a thousand random steps, also with REAPER's own actions, against a model in Python
  python3 tests/test_alternatives.py safe            saving, other projects, frozen and locked tracks, stacks, groups, no undo history
  python3 tests/test_alternatives.py act             keys, menus, the button in the track header, recording, and the other commands
  python3 tests/test_alternatives.py look [classic|dark13] [folder for pictures]

The regions are read from REAPER itself (lane by lane, with their whole text), never through the engine."""

import random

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
LOCK_TRACK = 41312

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
# what may differ: where it is drawn, whether it is selected, a running number
NOT_CONTENT = re.compile(r"^(?:YPOS|SEL|IID) ")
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
        return report.end()


if __name__ == "__main__":
    sys.exit(main())
