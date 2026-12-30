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


# ---------------- What is seen ----------------


def test_look(t, look, folder):
    """the letter is there at every size, and over nothing else. Found by comparing pictures with and without it"""
    from PIL import Image, ImageChops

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
            for y = 0, 900 do for x = 0, 1700 do
              local track, what = r.GetThingFromPoint(x, y)
              if track == T(1) and what:find("^tcp") then
                for _, name in ipairs { what, "header" } do
                  local f = found[name] or { x, y, x, y }
                  found[name] = { math.min(f[1], x), math.min(f[2], y), math.max(f[3], x), math.max(f[4], y) }
                end
              end
            end end
            for name, f in pairs(found) do out[#out + 1] = name .. " " .. table.concat(f, " ") end
            return table.concat(out, "\\n")""")
        rows = [line.split() for line in text.split("\n")]
        return {row[0]: tuple(int(x) for x in row[1:]) for row in rows}

    for scale_height in (30, 38, 48, 72, 150):
        height = scale_height * reaper.scale_for_test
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
        name = f"{look}, {scale_height} px high"
        if not check(f"{name}: there is a letter", box):
            continue
        box = (box[0] + left, box[1] + top, box[2] + left - 1, box[3] + top - 1)
        size = (box[2] - box[0] + 1, box[3] - box[1] + 1)
        expected = (18 * reaper.scale_for_test, 17 * reaper.scale_for_test)
        check(
            f"{name}: as big as the other buttons",
            all(abs(a - b) <= 2 * reaper.scale_for_test for a, b in zip(size, expected)),
            (size, expected),
        )
        for element, other in where.items():
            if element in ("header", "tcp", "tcp.custom.letter_do") or "custom" in element:
                continue
            apart = other[2] < box[0] or other[0] > box[2] or other[3] < box[1] or other[1] > box[3]
            check(f"{name}: not over {element}", apart, (box, other))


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
    if PART == "act":
        report = Report("alternatives act")
        with installed() as reaper:
            reaper.close_about()
            test_act(User(reaper, report))
        return report.end()
    if PART == "look":
        look = ARGUMENTS[1] or "dark13"
        report = Report(f"alternatives look {look}")
        for scale in (1, 2):
            with installed(variant=look, **({"scale": scale} if scale > 1 else {})) as reaper:
                reaper.close_about()
                reaper.scale_for_test = scale
                test_look(User(reaper, report), look, ARGUMENTS[2])
        return report.end()


if __name__ == "__main__":
    sys.exit(main())
