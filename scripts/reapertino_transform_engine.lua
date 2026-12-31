-- MIDI Transform without its window: which notes a set takes, what becomes of them, and writing it
-- into the project. What a set is: reapertino_transform_sets.lua. How it is meant to work, with all
-- decisions: docs/development/midi-transform.md.
--
-- The way: Engine.read finds the regions and reads their notes, Engine.plan calculates and changes
-- nothing, Engine.apply reads anew, plans and writes. The caller makes the undo step.
--
-- Places. A "tick" is a place in the source, as the events have it. In a loop the same note is
-- played many times: a "far tick" counts on through the rounds, tick + round * length of the
-- source. "q" is a place in the project in quarter notes.
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
dofile(HERE .. "reapertino_compat.lua")
local Places = dofile(HERE .. "reapertino_list_data_places.lua")
local Events = dofile(HERE .. "reapertino_list_data_events.lua")
local Regions = dofile(HERE .. "reapertino_list_data_regions.lua")
local Quantize = dofile(HERE .. "reapertino_region_quantize.lua")
local Hidden = dofile(HERE .. "reapertino_hidden_regions.lua")
local floor, ceil, max, min = math.floor, math.ceil, math.max, math.min

local Engine = {}

Engine.Sets = dofile(HERE .. "reapertino_transform_sets.lua")
Engine.Places = Places
Engine.GRIDS = {}
for _, grid in ipairs(Quantize.GRIDS) do
  if grid[2] > 0 then
    table.insert(Engine.GRIDS, { name = grid[1], length = grid[2] })
  end
end

local SELECTED = 1 -- bit of the flags of an event
local TICKS_PER_QUARTER = 960 -- as they are shown, whatever a source has
-- two places closer together than this are the same, in ticks
local SAME_TICK = 0.01
local HALF_TICK = 0.5
local MOST_EDITOR_TAKES = 1000

local function round(value)
  return floor(value + 0.5)
end

-- ---------------- Which regions ----------------

local function is_in_this_project(item)
  return r.GetItemProjectContext(item) == r.EnumProjects(-1)
end

-- The takes that can be edited in the open piano roll or event list. It can still have a region of a
-- track alternative that is not shown any more: that one does not count.
local function takes_in_editor()
  local editor = r.MIDIEditor_GetActive()
  if not editor then
    return {}
  end
  local takes = {}
  if r.MIDIEditor_EnumTakes then
    for i = 0, MOST_EDITOR_TAKES do
      local take = r.MIDIEditor_EnumTakes(editor, i, true)
      if not take then
        break
      end
      takes[#takes + 1] = take
    end
  end
  if #takes == 0 then
    takes[1] = r.MIDIEditor_GetTake(editor)
  end
  local list = {}
  for _, take in ipairs(takes) do
    if
      r.ValidatePtr2(0, take, "MediaItem_Take*")
      and r.TakeIsMIDI(take)
      and is_in_this_project(r.GetMediaItemTake_Item(take))
      and not Hidden.is_hidden(r.GetMediaItemTake_Item(take))
    then
      list[#list + 1] = take
    end
  end
  return list
end

local function takes_of_selected_regions()
  local list = {}
  for _, item in ipairs(Hidden.selected()) do
    list[#list + 1] = Events.midi_take(item)
  end
  return list
end

-- The takes to work on. wanted: "editor" or "regions". When there is nothing in one, the other one
-- counts. Returns the takes, which of the two it is, and whether each has something.
function Engine.takes(wanted)
  local takes = { editor = takes_in_editor(), regions = takes_of_selected_regions() }
  local has = { editor = #takes.editor > 0, regions = #takes.regions > 0 }
  local scope = wanted
  if not has[scope] then
    local other = scope == "editor" and "regions" or "editor"
    if has[other] then
      scope = other
    end
  end
  return takes[scope], scope, has
end

-- ---------------- Regions that share their notes ----------------

-- The pool of a take, as the project file has it. Without a pool of its own: nil
local function pool_of(take)
  if r.BR_GetMidiTakePoolGUID then
    local ok, guid = r.BR_GetMidiTakePoolGUID(take)
    if ok and guid ~= "" then
      return guid
    end
  end
  local item = r.GetMediaItemTake_Item(take)
  local ok, state = r.GetItemStateChunk(item, "", false)
  if not ok then
    return
  end
  -- each take has one source with one such line, an empty take has none
  local wanted = floor(r.GetMediaItemTakeInfo_Value(take, "IP_TAKENUMBER"))
  local index, pool = 0, nil
  for line in state:gmatch("[^\n]+") do
    if line:match("^TAKE%f[%s\0]") then
      index = index + 1
    elseif index == wanted then
      pool = pool or line:match("^%s*POOLEDEVTS (%S+)")
    end
  end
  return pool
end

-- Groups of takes with the same notes. Only takes with equal notes can share them, and only for
-- those the slow question is asked.
local function groups_of(regions)
  local by_text = {}
  for _, events in ipairs(regions) do
    by_text[events.text] = by_text[events.text] or {}
    table.insert(by_text[events.text], events)
  end
  local groups, by_pool = {}, {}
  for _, events in ipairs(regions) do
    local pool = #by_text[events.text] > 1 and pool_of(events.take)
    if pool and by_pool[pool] then
      table.insert(by_pool[pool], events)
    else
      local group = { events }
      groups[#groups + 1] = group
      if pool then
        by_pool[pool] = group
      end
    end
  end
  return groups
end

-- What there is to work on:
--   scope, has     see Engine.takes
--   groups         list of groups, each a list of regions (see Events.read) with the same notes
--   regions        how many regions that are, without the locked ones
--   locked         how many are locked
function Engine.read(wanted)
  local takes, scope, has = Engine.takes(wanted)
  local regions, locked = {}, 0
  for _, take in ipairs(takes) do
    if Regions.item_lock_message(r.GetMediaItemTake_Item(take)) then
      locked = locked + 1
    else
      regions[#regions + 1] = Events.read(take)
    end
  end
  -- in the order of the project: the first region that plays a note says where the note is
  for i, events in ipairs(regions) do
    events.order = i
  end
  table.sort(regions, function(a, b)
    if a.position ~= b.position then
      return a.position < b.position
    end
    return a.order < b.order
  end)
  return {
    scope = scope,
    has = has,
    groups = groups_of(regions),
    regions = #regions,
    locked = locked,
  }
end

-- ---------------- Where a note is played ----------------

-- Does the region play its source more than once?
local function has_rounds(events)
  return events.loops and events.stop > 0 and events.last_tick > events.stop + SAME_TICK
end

-- The first far tick at which the region plays a note between two far ticks, nil when it does not.
local function played_at(events, tick, from, to)
  from, to = max(from, events.first_tick), min(to, events.last_tick)
  if events.loops and events.stop > 0 and tick < from then
    tick = tick + ceil((from - tick) / events.stop) * events.stop
  end
  if tick >= from and tick < to then
    return tick
  end
end

-- The ranges of the project that a condition for the position allows: list of {from, to} in quarter
-- notes, with_end when the end belongs to it.
local function allowed_ranges(condition)
  local how, a, b = condition.how, condition.a, condition.b
  if how == "equal" then
    return { { a, a, with_end = true } }
  elseif how == "unequal" then
    return { { -math.huge, a }, { a, math.huge, without_start = true } }
  elseif how == "most" then
    return { { -math.huge, a, with_end = true } }
  elseif how == "least" then
    return { { a, math.huge } }
  elseif how == "inside" then
    return { { min(a, b), max(a, b) } }
  elseif how == "outside" then
    return { { -math.huge, min(a, b) }, { max(a, b), math.huge } }
  end
  return { { -math.huge, math.huge } }
end

-- The same ranges in the far ticks of a region.
local function ranges_in_ticks(events, ranges)
  local function to_tick(q)
    if q == math.huge or q == -math.huge then
      return q
    end
    return Events.ticks(events, q)
  end
  local list = {}
  for i, range in ipairs(ranges) do
    -- a source may have other ticks than the ones shown: half a tick of room when one place is meant
    list[i] = {
      to_tick(range[1])
        + (
          range.without_start and HALF_TICK
          or range.with_end and range[1] == range[2] and -HALF_TICK
          or -SAME_TICK
        ),
      to_tick(range[2]) + (range.with_end and HALF_TICK or -SAME_TICK),
    }
  end
  return list
end

-- The first place where a group plays a note in one of the ranges: the region and the far tick.
local function find_place(group, ranges, tick)
  for i, events in ipairs(group) do
    for _, range in ipairs(ranges[i]) do
      local far_tick = played_at(events, tick, range[1], range[2])
      if far_tick then
        return events, far_tick
      end
    end
  end
end

-- ---------------- Conditions ----------------

local function meets(condition, value, tolerance)
  local how, a, b = condition.how, condition.a, condition.b
  if how == "all" then
    return true
  elseif how == "equal" then
    return math.abs(value - a) <= tolerance
  elseif how == "unequal" then
    return math.abs(value - a) > tolerance
  elseif how == "most" then
    return value <= a + tolerance
  elseif how == "least" then
    return value >= a - tolerance
  end
  local is_inside = value >= min(a, b) - tolerance and value <= max(a, b) + tolerance
  return is_inside == (how == "inside")
end

local LENGTH_TOLERANCE = HALF_TICK / TICKS_PER_QUARTER

local function meets_all(conditions, note)
  return meets(conditions.channel, note.row.c + 1, 0)
    and meets(conditions.pitch, note.row.m:byte(2), 0)
    and meets(conditions.velocity, note.row.m:byte(3), 0)
    and meets(conditions.length, note.length, LENGTH_TOLERANCE)
end

-- The notes that count, each as
--   row, group
--   events, far_tick  the region and the round that say where it is
--   q, length         the same place, and how long it is, in quarter notes
-- by_hand: those that are selected already, else those that meet the conditions.
local function notes_of(groups, set, by_hand)
  local condition = set.conditions.position
  local everywhere = allowed_ranges({ how = "all" })
  local notes = {}
  for _, group in ipairs(groups) do
    local wanted, all = {}, {}
    for i, events in ipairs(group) do
      wanted[i] = ranges_in_ticks(events, allowed_ranges(condition))
      all[i] = ranges_in_ticks(events, everywhere)
    end
    for _, row in ipairs(group[1].rows) do
      if row.k == "note" and (not by_hand or row.f & SELECTED ~= 0) then
        local events, far_tick = find_place(group, wanted, row.t)
        if by_hand and not events then
          events, far_tick = find_place(group, all, row.t)
        end
        if events then
          local q = Events.q(events, far_tick)
          local note = {
            row = row,
            group = group,
            events = events,
            far_tick = far_tick,
            q = q,
            length = Events.q(events, far_tick + row.b - row.t) - q,
          }
          if by_hand or meets_all(set.conditions, note) then
            notes[#notes + 1] = note
          end
        end
      end
    end
  end
  return notes
end

-- ---------------- Operations on numbers ----------------

-- What becomes of a pitch, a velocity, a channel or a length. at: how far the note is into the
-- range, 0 to 1. unit: the smallest step of the value.
local NUMBER_OPERATIONS = {
  fix = function(_, rule)
    return rule.a
  end,
  add = function(value, rule)
    return value + rule.a
  end,
  sub = function(value, rule)
    return value - rule.a
  end,
  mul = function(value, rule)
    return value * rule.a
  end,
  div = function(value, rule)
    return value / rule.a
  end,
  scale = function(value, rule)
    return value * rule.a + rule.b
  end,
  min = function(value, rule)
    return max(value, rule.a)
  end,
  max = function(value, rule)
    return min(value, rule.a)
  end,
  range = function(value, rule)
    return max(min(rule.a, rule.b), min(max(rule.a, rule.b), value))
  end,
  flip = function(value, rule)
    return 2 * rule.a - value
  end,
  random = function(_, rule, _, unit)
    local lowest, highest = min(rule.a, rule.b), max(rule.a, rule.b)
    return math.random(round(lowest / unit), round(highest / unit)) * unit
  end,
  spread = function(value, rule, _, unit)
    local most = round(rule.a / unit)
    return value + math.random(-most, most) * unit
  end,
  crescendo = function(_, rule, at)
    return rule.a + (rule.b - rule.a) * at
  end,
  -- a length: a multiple of the step, at least one
  quantize = function(value, rule)
    return max(1, round(value / rule.a)) * rule.a
  end,
}

local function changed_number(rule, column, value, at)
  local unit = column == "length" and 1 / TICKS_PER_QUARTER or 1
  local result = NUMBER_OPERATIONS[rule.how](value, rule, at, unit)
  return Engine.Sets.clamp(column, result)
end

-- ---------------- Operations on places ----------------

-- The range that a note is mirrored in, and from whose start Mul and Div count, in quarter notes:
-- the one of the condition, else the region; of a loop the first round that it plays.
local function range_of(note, set)
  local condition = set.conditions.position
  if condition.how == "inside" then
    return min(condition.a, condition.b), max(condition.a, condition.b)
  end
  local events = note.events
  -- first_tick and last_tick lie a little before the edges
  local first, last = events.first_tick + SAME_TICK, events.last_tick + SAME_TICK
  if events.loops and events.stop > 0 then
    last = min(last, first + events.stop)
  end
  return Events.q(events, first), Events.q(events, last)
end

local function changed_place(rule, note, set)
  local how, q = rule.how, note.q
  if how == "add" then
    return q + rule.a
  elseif how == "sub" then
    return q - rule.a
  elseif how == "flip" then
    return 2 * rule.a - q
  elseif how == "spread" then
    local most = round(rule.a * TICKS_PER_QUARTER)
    return q + math.random(-most, most) / TICKS_PER_QUARTER
  elseif how == "quantize" then
    return Quantize.place(q, { grid = rule.a, swing = 50 })
  end
  local start, stop = range_of(note, set)
  if how == "mul" then
    return start + (q - start) * rule.a
  elseif how == "div" then
    return start + (q - start) / rule.a
  end
  -- reverse. A note that sounds beyond the end of the range begins with it
  return max(start, start + stop - (q + note.length))
end

-- Gives the note its new place in the source: tick, or leaves it where it is.
--   note.stays   the new place is outside of the region
--   note.behind  it lies behind the end of the region now, but is not lost
local function move_note(note, rule, set)
  if rule.how == "thru" then
    return
  end
  local events, stop = note.events, note.events.stop
  local goal = round(Events.ticks(events, changed_place(rule, note, set)))
  local first, last = ceil(events.first_tick), ceil(events.last_tick) - 1
  if rule.how == "mul" or rule.how == "div" then
    -- all in the round in which the range begins: the source grows when it has to
    local start = Events.ticks(events, (range_of(note, set)))
    local round_start = events.loops and stop > 0 and floor((start + SAME_TICK) / stop) * stop or 0
    note.behind = goal > last
    note.tick = max(0, goal - round_start)
    note.may_grow = true
    return
  elseif rule.how == "spread" then
    goal = max(first, min(last, goal))
  elseif goal < first or goal > last then
    note.stays = true
    return
  end
  if has_rounds(events) then
    goal = goal % stop
  elseif goal >= stop then
    -- the region is longer than its source and does not repeat it
    if rule.how == "spread" then
      goal = stop - 1
    else
      note.stays = true
      return
    end
  end
  note.tick = goal
end

-- ---------------- The plan ----------------

-- How far a note is into the range of a crescendo, 0 to 1.
local function crescendo_range(notes, set)
  local condition = set.conditions.position
  if condition.how == "inside" then
    return min(condition.a, condition.b), max(condition.a, condition.b)
  end
  local first, last = math.huge, -math.huge
  for _, note in ipairs(notes) do
    first, last = min(first, note.q), max(last, note.q)
  end
  return first, last
end

-- The edit of one note, only with what becomes different; nil when nothing does. May make the
-- source longer: sizes[group].
local function edit_of(note, set, at, sizes)
  local row, operations = note.row, set.operations
  local edit = {}
  move_note(note, operations.position, set)

  local channel, pitch, velocity = row.c + 1, row.m:byte(2), row.m:byte(3)
  local function change(column, value)
    local rule = operations[column]
    if rule.how == "thru" then
      return value
    end
    return changed_number(rule, column, value, at)
  end
  local new_channel, new_pitch = change("channel", channel), change("pitch", pitch)
  local new_velocity = change("velocity", velocity)
  edit.c = new_channel ~= channel and new_channel - 1 or nil
  edit.data1 = new_pitch ~= pitch and new_pitch or nil
  edit.data2 = new_velocity ~= velocity and new_velocity or nil

  local tick, ticks = note.tick or row.t, row.b - row.t
  if operations.length.how ~= "thru" then
    local length = change("length", note.length)
    local start = Events.q(note.events, tick)
    ticks = max(1, round(Events.ticks(note.events, start + length) - tick))
  end
  local stop = sizes[note.group]
  if note.may_grow and stop > 0 then
    -- a whole number of times as long, so that a loop stays in step
    stop = max(stop, ceil((tick + ticks) / note.events.stop) * note.events.stop)
    sizes[note.group] = stop
  end
  local finish = tick + ticks
  if stop > 0 then
    finish = min(stop, finish)
  end
  edit.t = tick ~= row.t and tick or nil
  edit.b = finish ~= row.b and finish or nil
  return next(edit) and edit or nil
end

-- What a set would do. what: "select", "operate" or "both". seed: a whole number for the random
-- operations, the same one gives the same numbers.
--   selected   how many notes are taken
--   changed    how many become different
--   stays      how many cannot go where they should, see move_note
--   behind     how many lie behind the end of their region afterwards
--   edits      {[group] = {[row] = edit}}
--   sizes      {[group] = new length of the source in ticks}
--   selection  {[row] = true} for the notes that are selected afterwards, nil for "operate"
function Engine.plan(material, set, what, seed)
  local by_hand = what == "operate"
  local plan = { selected = 0, changed = 0, stays = 0, behind = 0, edits = {}, sizes = {} }
  for _, group in ipairs(material.groups) do
    plan.edits[group] = {}
    plan.sizes[group] = group[1].stop
  end
  local notes = notes_of(material.groups, set, by_hand)
  plan.selected = #notes
  if not by_hand then
    plan.selection = {}
    for _, note in ipairs(notes) do
      plan.selection[note.row] = true
    end
  end
  if what == "select" then
    return plan
  end

  math.randomseed(seed)
  local first, last = crescendo_range(notes, set)
  for _, note in ipairs(notes) do
    local at = 0
    if last > first then
      at = max(0, min(1, (note.q - first) / (last - first)))
    end
    local edit = edit_of(note, set, at, plan.sizes)
    if edit then
      plan.edits[note.group][note.row] = edit
      plan.changed = plan.changed + 1
    end
    plan.stays = plan.stays + (note.stays and 1 or 0)
    plan.behind = plan.behind + (note.behind and 1 or 0)
  end
  return plan
end

-- ---------------- Writing ----------------

-- Puts the new selection into the edits of a group.
local function add_selection(rows, edits, selection)
  for _, row in ipairs(rows) do
    local flags = row.f & ~SELECTED
    if selection[row] then
      flags = flags | SELECTED
    end
    if flags ~= row.f then
      edits[row] = edits[row] or {}
      edits[row].f = flags
    end
  end
end

-- Reads the regions anew, and does what Engine.plan says. Returns whether the project was changed,
-- the plan, and what was read. The caller makes an undo step of it, or none when nothing changed.
function Engine.apply(wanted, set, what, seed)
  local material = Engine.read(wanted)
  local plan = Engine.plan(material, set, what, seed)
  local has_changed = false
  for _, group in ipairs(material.groups) do
    local events, edits = group[1], plan.edits[group]
    if plan.selection then
      add_selection(events.rows, edits, plan.selection)
    end
    if next(edits) then
      if plan.sizes[group] > events.stop then
        events.stop = plan.sizes[group]
        events.end_mark.tick = events.stop
      end
      if Events.commit(events, edits) then
        has_changed = true
      end
      for i = 2, #group do
        r.UpdateItemInProject(group[i].item)
      end
    end
  end
  return has_changed, plan, material
end

-- ---------------- What a preset needs to know ----------------

-- The range for presets that work on one: the locators, else from the first start to the last end
-- of the regions. And the lowest and highest pitch of the notes.
function Engine.context(material)
  local left, right = r.GetSet_LoopTimeRange2(0, false, true, 0, 0, false)
  local first, last = math.huge, -math.huge
  local lowest, highest = 127, 0
  for _, group in ipairs(material.groups) do
    for _, events in ipairs(group) do
      first = min(first, events.position)
      last = max(last, events.position + events.length)
    end
    for _, row in ipairs(group[1].rows) do
      if row.k == "note" and Events.heard(group[1], row.t) then
        local pitch = row.m:byte(2)
        lowest, highest = min(lowest, pitch), max(highest, pitch)
      end
    end
  end
  if right <= left then
    left, right = first, last
  end
  local context = { left = 0, right = 16, lowest = 48, highest = 72 }
  if right > left then
    context.left, context.right = Places.qn(left), Places.qn(right)
  end
  if highest >= lowest then
    context.lowest, context.highest = lowest, highest
  end
  return context
end

return Engine
