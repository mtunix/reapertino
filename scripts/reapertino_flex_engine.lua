-- The engine of the Flex panel: which hit goes where, and the stretch markers that do it. There is
-- no window here, that is reapertino_panel_flex.lua; the hits come from reapertino_flex_ear.lua.
-- (reapertino_flex.lua is only the command that opens the panel.)
--
-- docs/development/flex.md has the rules and the words: hit, base, point, member, set, plan.
--
-- The result is normal stretch markers of REAPER. What the user asked for is a text in the take
-- (P_EXT:reapertino_flex), it goes along with undo, copies and splits.
--
-- This file is everything the panel and the tests may use. The work is done by the parts of the
-- engine, one file each:
--
--   reapertino_flex_grid.lua       the lines of the grid
--   reapertino_flex_maps.lua       stretch markers as a map from places to the source
--   reapertino_flex_memory.lua     the text in the take, and the settings with their limits
--   reapertino_flex_member.lua     one region
--   reapertino_flex_follow.lua     finds the base again after trimming, splitting, another tempo ...
--   reapertino_flex_document.lua   several regions that get one plan
--   reapertino_flex_plan.lua       which hit goes where
--   reapertino_flex_hand.lua       what the user moves by hand
--   reapertino_flex_fit.lua        does the grid fit? Is there a feel to keep?
--   reapertino_flex_markers.lua    the stretch markers for a plan
--   reapertino_flex_write.lua      writes them and removes them
--   reapertino_flex_shift.lua      moves whole regions
--   reapertino_flex_sets.lua       which regions belong together
--   reapertino_flex_players.lua    microphones of one take, or several players?
--
-- All times here are project seconds. A normal use:
--
--   for _, set in ipairs(F.sets(items)) do
--     local doc = F.read(set)
--     local hits = ...                    -- F.hits for each member, put together by ear.merge
--     doc.set.quantize = true
--     local plan = F.plan(doc, hits)
--     U.change("Flex: ...", function() return (F.write(doc, plan)) end, 4)  -- one undo step
--   end
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
local F = {}

-- ---------------- The parts ----------------
-- Each part is loaded once, and gets this function to load others. So all of them share what one
-- part keeps, and it is not in the way of another script
local loaded = {}
local function part(name)
  if loaded[name] == nil then
    local load_part = assert(loadfile(HERE .. "reapertino_flex_" .. name .. ".lua"))
    loaded[name] = load_part(part)
  end
  return loaded[name]
end

local grid = part("grid")
local maps = part("maps")
local memory = part("memory")
local members = part("member")
local document = part("document")
local plans = part("plan")
local hand = part("hand")
local fit = part("fit")
local write = part("write")
local shift = part("shift")
local sets = part("sets")
local players = part("players")

-- ---------------- Settings ----------------
-- the names of the grids, in the order of the menu. T: triplets, D: dotted
F.GRIDS = grid.NAMES

-- the sounds, REAPER's stretch modes: {name, bits in I_STRETCHFLAGS}
F.SOUNDS = members.SOUNDS

-- the settings of a new document: doc.set
F.defaults = memory.defaults

-- does this grid have a swing?
F.can_swing = grid.can_swing

-- F.grid_lines(set, from, to): the lines between two times, {{time, level}, ...}. level: 1 a bar, 2
-- a beat, 3 a division
F.grid_lines = grid.lines

-- ---------------- Regions ----------------
-- F.sets(items): which of these regions belong together? A list of lists of regions, in the order of
-- the selection. Second value: why the first one left out cannot be flexed. A set has added = the
-- regions that came in by themselves, and frozen = true when one more is on a frozen track. While
-- nothing changed it is the very same list again: ask as often as you like
F.sets = sets.find

-- F.read(items): the document of these regions, see reapertino_flex_document.lua, or nil and why
F.read = document.read

-- F.hits(doc, member, found): what the ear found in the source of a member, as project times
F.hits = document.hits

-- project time in the base of a member -> seconds in its source, and back
F.src = members.source_at
F.base = members.time_of

-- For Flex Pitch (reapertino_pitch_region.lua), whose curves run in the time of the region:
--
-- F.markers(take, length): the stretch markers as they are now, as a map. length: of the region, times
-- its speed. Second value: true when they play a piece of it backwards
-- F.source_at(map, start, place): a place in the region -> seconds in the source. start: D_STARTOFFS
-- F.place_of(map, start, source): and back
-- F.channels_of(take): the channels of its file that it plays, a list. nil: all
F.markers = maps.read_take
F.source_at = maps.source_at
F.place_of = maps.place_of
F.channels_of = maps.channels_of

-- Microphones of one take, or several players? set: one of F.sets. lists: for each of its regions
-- what F.hits gives. Gives a list of sets, {set} itself when all is one take; one with `maybe` (a
-- list of sets) could be several players as well.
-- With seconds it works about that long and gives nil and how far it is (0 to 1) when that was not
-- enough: ask again with the same set and lists
function F.parts(set, lists, seconds)
  return players.find(set, lists, seconds, F.read)
end

-- The word of the user, stronger than what the hits say, and kept when Flex is removed. Both give
-- true, or false and why. One undo step around it, with the write that follows.
--
-- F.apart(groups, lists): each group of regions is a player of his own, nobody else belongs to him.
-- Regions that were flexed as one before sound the same afterwards. But each group has its own
-- memory then: its own base, settings and edges, and of what the hand did the parts at its own hits
-- (lists: the hits of each group, as F.hits gives them; without them all of it stays). F.same says
-- false when the plan of a group alone is another one than that of all: write it in the same step.
-- F.together(items): all of these are one take
F.apart = write.apart
F.together = write.together

-- ---------------- The plan ----------------
-- F.plan(doc, hits): which hit goes where, see reapertino_flex_plan.lua. Writes nothing. hits: of all
-- members, put together by the ear
F.plan = plans.make

-- a time in the base -> in the plan, and back
F.forth = plans.forth
F.back = plans.back

-- F.ratio(plan, i): how many times its length the piece behind point i gets, 0 is the first edge
F.ratio = plans.ratio

-- F.twice(doc, plan, i): would the attack at the end of piece i be heard twice?
F.twice = plans.is_heard_twice

-- F.fit(doc, plan): does the grid fit? {n, fit, better, shift, loose}, see reapertino_flex_fit.lua
F.fit = fit.of

-- F.feel(doc, plan): is there a feel worth keeping? {steps = {{step, ms, n}, ...}, ms} or nil
function F.feel(doc, plan)
  return fit.feel(plan, F.fit(doc, plan))
end

-- ---------------- By hand ----------------
-- They change doc.hand, make a new plan afterwards. i: the number of the point in the plan
F.move = hand.move -- (doc, plan, i, time): gives the place it got, or false
F.free = hand.free -- (doc, plan, i): forgets where the hand put it
F.add = hand.add -- (doc, plan, time): a new point there
F.remove = hand.remove -- (doc, plan, i): takes the point away
F.mark = hand.mark -- (doc, plan, times): new points where notes begin, gives how many

-- ---------------- Writing ----------------
-- why nothing can be written, a sentence, or nil
F.blocked = document.blocked

-- F.same(doc, plan): do the regions sound like this plan already?
F.same = write.is_there

-- F.write(doc, plan): true, false when there is nothing to do, or false and why it is not possible
F.write = write.write

-- F.clear(doc): makes the regions as they were before Flex. Gives the same as F.write
F.clear = write.clear

-- F.beside(a, b): do two regions of one track follow each other without a pause? Second value: they
-- overlap
F.beside = shift.beside

-- Moves all these regions together so many ms earlier (less than 0: later), so that a take that
-- lies beside the grid as a whole lies on it: F.shift(items, F.fit(doc, plan).shift). Nothing else
-- changes. True, or false and why. Automation goes along or stays, as chosen in REAPER. Read them
-- again afterwards, and one undo step around all of it
function F.shift(items, ms)
  local ok, why = shift.shift(items, ms)
  if ok then
    write.forget_answers()
  end
  return ok, why
end

-- ---------------- For the tests ----------------
F.test = {
  forget = players.forget_recordings,
  held = players.held,
  bleed = players.bleed,
  lag = players.lag,
  settle = plans.settle,
  source_at = maps.source_at,
  place_of = maps.place_of,
  slope_of = maps.slope_of,
}

return F
