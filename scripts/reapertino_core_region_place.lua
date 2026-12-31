-- Where regions are and how long: nudge, shuffle, quantize, to the playhead, trim, stretch,
-- transpose, reverse. Part of reapertino_core.lua. Adds to core, for reapertino_core_notes.lua: nudged_time.
local L, core = ...
local r = reaper

local run_action, action_is_on, show_hint = core.run_action, core.action_is_on, core.show_hint
local undo_step, undo_step_keeping_marquee, without_undo_step =
  core.undo_step, core.undo_step_keeping_marquee, core.without_undo_step
local selected_items, unlocked_selected_items, select_only_items =
  core.selected_items, core.unlocked_selected_items, core.select_only_items
local item_start, item_length, item_end, item_locked =
  core.item_start, core.item_length, core.item_end, core.item_locked
local alternatives = core.load_script("reapertino_alternatives.lua")
local neighbour_item, group_partners, with_group =
  core.neighbour_item, core.group_partners, core.with_group
local move_item, trim_item_start = core.move_item, core.trim_item_start
local bar_at, bar_start = core.bar_at, core.bar_start
local time_to_quarters, quarters_to_time = core.time_to_quarters, core.quarters_to_time
local read_marquee, reshape_marquee = core.read_marquee, core.reshape_marquee

local ACTION_TOGGLE_ITEM_GROUPING = 1156
local ACTION_CURSOR_TO_NEXT_TRANSIENT = 40375
local ACTION_CURSOR_TO_PREVIOUS_TRANSIENT = 40376
local ACTION_REVERSE_TAKES = 41051
local ACTION_ENVELOPE_POINTS_UP = 41180
local ACTION_ENVELOPE_POINTS_DOWN = 41181
local ACTION_MOVE_ITEM_TO_CURSOR = 41205
local ACTION_TRIM_LEFT_EDGE_TO_CURSOR = 41305
local ACTION_TRIM_RIGHT_EDGE_TO_CURSOR = 41311

-- ---------------- Helpers ----------------

local function set_item_length(item, length)
  r.SetMediaItemInfo_Value(item, "D_LENGTH", length)
end

-- Where the items are and what they show, as one text. The same text afterwards: the command did
-- nothing, and it must make no step, or Redo would be gone
local function places_of(items)
  local parts = {}
  for _, item in ipairs(items) do
    parts[#parts + 1] = string.format("%.12f %.12f", item_start(item), item_length(item))
    for i = 0, r.CountTakes(item) - 1 do
      local take = r.GetTake(item, i)
      local content = ""
      if take then
        content = string.format("%.12f ", r.GetMediaItemTakeInfo_Value(take, "D_STARTOFFS"))
        if r.TakeIsMIDI(take) then
          local _, hash = r.MIDI_GetHash(take, false)
          content = content .. hash
        end
      end
      parts[#parts + 1] = content
    end
  end
  return table.concat(parts, " ")
end

-- Calls a function that runs REAPER's actions, with only these items selected and the edit cursor at
-- the playhead. REAPER would do nothing at all as soon as one of the selected or grouped items is
-- locked or cannot do it. false: there are no items
local function only_with(items, fn)
  if #items == 0 then
    return false
  end
  local selection = selected_items()
  local marquee = read_marquee()
  local grouping = action_is_on(ACTION_TOGGLE_ITEM_GROUPING)
  select_only_items(items)
  if grouping then
    run_action(ACTION_TOGGLE_ITEM_GROUPING)
  end
  local ok, problem = xpcall(function()
    core.with_cursor_at_playhead(fn)
  end, debug.traceback)
  if grouping then
    run_action(ACTION_TOGGLE_ITEM_GROUPING)
  end
  select_only_items(selection)
  core.restore_marquee(marquee)
  if not ok then
    error(problem, 0)
  end
end

local function run_action_at_playhead_on(items, action)
  return only_with(items, function()
    run_action(action)
  end)
end

-- ---------------- Nudge ----------------

-- The nudge value: {unit, amount} for REAPER's ApplyNudge
local NUDGE_VALUES = {
  bar = { 16, 1 },
  beat = { 13, 1 },
  division = { 2, 1 },
  tick = { 15, 1 / 3840 },
  frame = { 18, 1 },
  sample = { 17, 1 },
  ms = { 0, 1 },
  ms10 = { 0, 10 },
}

-- a key of NUDGE_VALUES
function L.set_nudge(value)
  r.SetExtState(core.SAVED, "nudge", value, true)
end

local function nudge_value()
  local value = r.GetExtState(core.SAVED, "nudge")
  return NUDGE_VALUES[value] and value or "division"
end

local function sample_rate()
  if r.GetSetProjectInfo(0, "PROJECT_SRATE_USE", 0, false) > 0 then
    return r.GetSetProjectInfo(0, "PROJECT_SRATE", 0, false)
  end
  local _, device_rate = r.GetAudioDeviceInfo("SRATE", "")
  return tonumber(device_rate) or 48000
end

-- This time moved by the nudge value, later (1) or earlier (-1). grid: length of a division in
-- quarter notes; without it the grid of the arrange window
local function nudged_time(time, direction, grid)
  local value = nudge_value()
  if value == "bar" then
    local bar, this_line = bar_at(time)
    local other_line = bar_start(bar + direction)
    return quarters_to_time(
      time_to_quarters(other_line) + time_to_quarters(time) - time_to_quarters(this_line)
    )
  elseif value == "beat" then
    return quarters_to_time(time_to_quarters(time) + direction)
  elseif value == "tick" then
    return quarters_to_time(time_to_quarters(time) + direction / 960)
  elseif value == "division" then
    if not grid then
      local _, whole_notes = r.GetSetProjectGrid(0, false)
      grid = whole_notes * 4
    end
    return quarters_to_time(time_to_quarters(time) + direction * grid)
  elseif value == "frame" then
    return time + direction / r.TimeMap_curFrameRate(0)
  elseif value == "sample" then
    return time + direction / sample_rate()
  end
  local milliseconds = NUDGE_VALUES[value][2]
  return time + direction * milliseconds / 1000
end
core.nudged_time = nudged_time

-- What a nudge changes. target: "nudgewhat" of ApplyNudge
local NUDGE_TARGETS = {
  position = { step = "Nudge", target = 0 },
  length = { step = "Nudge length", target = 3 },
  slip = { step = "Slip", target = 4 }, -- the content inside the region
}

local function nudge_items(what, direction)
  if r.CountSelectedMediaItems(0) == 0 then
    return false
  end
  local unit, amount = table.unpack(NUDGE_VALUES[nudge_value()])
  -- with a locked one among them REAPER would move none
  local locked = {}
  for _, item in ipairs(selected_items()) do
    if item_locked(item) then
      locked[#locked + 1] = item
      r.SetMediaItemSelected(item, false)
    end
  end
  local items = selected_items()
  local before = places_of(items)
  if #items > 0 then
    r.ApplyNudge(0, 0, NUDGE_TARGETS[what].target, unit, amount, direction < 0, 0)
  end
  for _, item in ipairs(locked) do
    r.SetMediaItemSelected(item, true)
  end
  return places_of(items) ~= before
end

-- what: "position", "length" or "slip". A marquee moves, or gets longer, instead of the regions
function L.nudge(what, direction)
  local marquee, first, last = read_marquee()
  if marquee and what == "position" then
    core.shift_marquee(marquee, first, nudged_time(first, direction) - first)
    return
  elseif marquee and what == "length" then
    without_undo_step(function()
      reshape_marquee(marquee, first, last, first, nudged_time(last, direction))
    end)
    return
  end
  undo_step(NUDGE_TARGETS[what].step, function()
    return nudge_items(what, direction)
  end)
end

-- ---------------- Transpose ----------------

local function has_selected_point(envelope)
  for i = 0, r.CountEnvelopePoints(envelope) - 1 do
    local _, _, _, _, _, selected = r.GetEnvelopePoint(envelope, i)
    if selected then
      return true
    end
  end
  return false
end

-- Option-Up/Down, and with Shift: transposes the regions by 1 or 12 semitones. The same keys give a
-- marquee more or fewer tracks, and move selected automation points up and down
function L.transpose(semitones)
  local is_octave = math.abs(semitones) == 12
  local by_key = core.started_by_key()
  if by_key and core.step_marquee_track(is_octave, semitones > 0 and -1 or 1) then
    return
  end
  local envelope = by_key and r.GetCursorContext2(true) == 2 and r.GetSelectedEnvelope(0)
  if envelope and has_selected_point(envelope) then
    undo_step("Nudge automation", function()
      for _ = 1, is_octave and 10 or 1 do
        run_action(semitones > 0 and ACTION_ENVELOPE_POINTS_UP or ACTION_ENVELOPE_POINTS_DOWN)
      end
    end)
    return
  end
  -- not with REAPER's command: that one transposes locked regions too
  local pitch_envelopes = core.load_script("reapertino_pitch_tune.lua")
  undo_step("Transpose regions", function()
    local changed = false
    for _, item in ipairs(with_group(unlocked_selected_items())) do
      local take = r.GetActiveTake(item)
      if take then
        local pitch = r.GetMediaItemTakeInfo_Value(take, "D_PITCH")
        pitch_envelopes.to(take, pitch + semitones)
        r.UpdateItemInProject(item)
        changed = true
      end
    end
    return changed
  end)
end

-- Control-Shift-R: plays the regions backwards. REAPER leaves the envelopes as they are, so what
-- Flex Pitch has corrected is turned around here
function L.reverse()
  local pitch_envelopes = core.load_script("reapertino_pitch_tune.lua")
  undo_step("Reverse regions", function()
    local items = {}
    for _, item in ipairs(with_group(unlocked_selected_items())) do
      local take = r.GetActiveTake(item)
      -- REAPER cannot turn MIDI around
      if take and not r.TakeIsMIDI(take) then
        items[#items + 1] = item
      end
    end
    return only_with(items, function()
      run_action(ACTION_REVERSE_TAKES)
      for _, item in ipairs(items) do
        pitch_envelopes.mirror(item)
      end
    end)
  end)
end

-- ---------------- To the playhead, to another track ----------------

function L.to_playhead()
  if r.CountSelectedMediaItems(0) == 0 then
    return
  end
  undo_step("Move region to playhead", function()
    local items = with_group(unlocked_selected_items())
    return run_action_at_playhead_on(items, ACTION_MOVE_ITEM_TO_CURSOR)
  end)
end

function L.to_playhead_next()
  undo_step_keeping_marquee("Move region to playhead, select next", function()
    local first = r.GetSelectedMediaItem(0, 0)
    if not first then
      return false
    end
    local next_item = neighbour_item(first, 1)
    local items = selected_items()
    local before = places_of(items)
    core.with_cursor_at_playhead(function()
      run_action(ACTION_MOVE_ITEM_TO_CURSOR)
    end)
    local changed = places_of(items) ~= before
    if next_item then
      select_only_items({ next_item })
    end
    return changed
  end)
end

-- Command-[ and ]: the "start" or the "end" of the marquee, else of the selected regions, to the
-- playhead
function L.edge_to_playhead(edge)
  local marquee, first, last = read_marquee()
  local playhead = core.playhead()
  if marquee and core.started_by_key() then
    without_undo_step(function()
      if edge == "start" then
        reshape_marquee(marquee, first, last, playhead, last)
      else
        reshape_marquee(marquee, first, last, first, playhead)
      end
    end)
    return
  end
  if r.CountSelectedMediaItems(0) == 0 then
    return
  end
  undo_step("Region " .. edge .. " to playhead", function()
    -- not those whose edge is there already: they would make a step for nothing
    local items = {}
    for _, item in ipairs(with_group(unlocked_selected_items())) do
      local from = item_start(item)
      local to = from + item_length(item)
      local can_move
      if edge == "start" then
        can_move = playhead < to - 1e-6 and math.abs(playhead - from) > 1e-6
      else
        can_move = playhead > from + 1e-6 and math.abs(playhead - to) > 1e-6
      end
      if can_move then
        items[#items + 1] = item
      end
    end
    local action = ACTION_TRIM_RIGHT_EDGE_TO_CURSOR
    if edge == "start" then
      action = ACTION_TRIM_LEFT_EDGE_TO_CURSOR
    end
    return run_action_at_playhead_on(items, action)
  end)
end

-- the selected regions, at their place in time
function L.to_focused_track()
  undo_step("Move regions to focused track", function()
    local track = core.focused_track()
    if not track or not r.IsTrackSelected(track) then
      track = r.GetSelectedTrack(0, 0)
    end
    if not track then
      return false
    end
    local changed = false
    for _, item in ipairs(unlocked_selected_items()) do
      if r.GetMediaItem_Track(item) ~= track then
        changed = r.MoveMediaItemToTrack(item, track) or changed
        alternatives.put_into_active(item)
      end
    end
    return changed
  end)
end

-- ---------------- Shuffle ----------------

-- to the start of the next item, so that this one ends there. It keeps its beats, or its seconds
-- when the time base is TIME: the first move brings it to the right tempo, the second one corrects
-- the place
local function move_against_next(item, next_item)
  local start = item_start(item)
  local quarters = time_to_quarters(start + item_length(item)) - time_to_quarters(start)
  local target = quarters_to_time(time_to_quarters(item_start(next_item)) - quarters)
  move_item(item, math.max(0, target))
  move_item(item, math.max(0, item_start(next_item) - item_length(item)))
end

-- left (-1): the region moves up against the one before it; right (1): against the one after it
function L.shuffle(direction)
  local name = direction < 0 and "Shuffle left" or "Shuffle right"
  undo_step_keeping_marquee(name, function()
    local selection = selected_items()
    local partners = group_partners(selection)
    local items = unlocked_selected_items()
    -- to the right: the last one first, so that each finds its neighbour in place
    if direction > 0 then
      local reversed = {}
      for i = #items, 1, -1 do
        reversed[#reversed + 1] = items[i]
      end
      items = reversed
    end
    local changed = false
    for _, item in ipairs(items) do
      local neighbour = neighbour_item(item, direction)
      if neighbour then
        local old_start = item_start(item)
        if direction < 0 then
          move_item(item, item_end(neighbour))
        else
          move_against_next(item, neighbour)
        end
        changed = changed or math.abs(item_start(item) - old_start) > 1e-9
        for _, partner in ipairs(partners[item] or {}) do
          move_item(partner, math.max(0, item_start(partner) + item_start(item) - old_start))
        end
      end
    end
    select_only_items(selection)
    return changed
  end)
end

-- ---------------- Quantize ----------------

-- What GetSetProjectGrid returns as its swing mode
local GRID_HAS_SWING = 1
local GRID_IS_BAR = 3

-- returns a function: a place in quarter notes -> the nearest line of the arrange window's grid
local function grid_of_arrange_window()
  local _, whole_notes, mode, swing = r.GetSetProjectGrid(0, false)
  return function(place)
    local _, bar, bar_end = r.TimeMap_QNToMeasures(0, place + 1e-6)
    local step = whole_notes * 4
    if mode == GRID_IS_BAR then
      step = bar_end - bar
    end
    local index = math.floor((place - bar) / step)
    local nearest
    for i = math.max(0, index - 1), index + 2 do
      -- swing delays every second line
      local delay = 0
      if mode == GRID_HAS_SWING then
        delay = i % 2 * swing * 0.5
      end
      -- the lines count from the bar. The next bar line counts too when the grid does not divide
      -- the bar
      local line = math.min(bar_end, bar + (i + delay) * step)
      if not nearest or math.abs(line - place) <= math.abs(nearest - place) + 1e-6 then
        nearest = line
      end
    end
    return nearest
  end
end

-- notes of one pitch and channel: the end of the first would cut the second, so it ends where that
-- one begins
local function shorten_overlapping_notes(voice)
  table.sort(voice, function(a, b)
    return a.new_from < b.new_from
  end)
  for i = #voice - 1, 1, -1 do
    local note, next_note = voice[i], voice[i + 1]
    if next_note.new_from > note.new_from then
      note.latest_end = next_note.new_from
    else
      -- both begin together
      note.latest_end = next_note.latest_end
    end
    if note.latest_end then
      note.new_to = math.min(note.new_to, note.latest_end)
    end
  end
end

-- true when a note was moved
local function quantize_notes(take, nearest_line)
  local notes = core.read_notes(take)
  local voices = {}
  for _, note in ipairs(notes) do
    local line = nearest_line(r.MIDI_GetProjQNFromPPQPos(take, note.from))
    note.new_from = math.floor(r.MIDI_GetPPQPosFromProjQN(take, line) + 0.5)
    note.new_to = note.new_from + note.to - note.from
    local key = note.channel << 7 | note.pitch
    voices[key] = voices[key] or {}
    table.insert(voices[key], note)
  end
  for _, voice in pairs(voices) do
    shorten_overlapping_notes(voice)
  end
  local changed = false
  for _, note in ipairs(notes) do
    if note.new_from ~= note.from or note.new_to ~= note.to then
      r.MIDI_SetNote(take, note.index, nil, nil, note.new_from, note.new_to, nil, nil, nil, true)
      changed = true
    end
  end
  r.MIDI_Sort(take)
  return changed
end

-- MIDI regions: the start of every note; audio regions: the region itself. To the grid of the
-- arrange window
function L.quantize()
  undo_step_keeping_marquee("Quantize regions", function()
    local selection, items = selected_items(), unlocked_selected_items()
    local before = places_of(items)
    local nearest_line = grid_of_arrange_window()
    local notes_changed = false
    for _, item in ipairs(items) do
      local take = r.GetActiveTake(item)
      if take and r.TakeIsMIDI(take) then
        if quantize_notes(take, nearest_line) then
          notes_changed = true
        end
      else
        local line = nearest_line(time_to_quarters(item_start(item)))
        move_item(item, math.max(0, quarters_to_time(line)))
      end
    end
    select_only_items(selection)
    return notes_changed or places_of(items) ~= before
  end)
end

-- ---------------- Length ----------------

function L.trim_to_next()
  undo_step("Trim region end to next region", function()
    local changed = false
    local items = unlocked_selected_items()
    local partners = group_partners(items)
    for _, item in ipairs(items) do
      local next_item = neighbour_item(item, 1)
      if next_item and item_start(next_item) > item_start(item) then
        local difference = item_start(next_item) - item_start(item) - item_length(item)
        if math.abs(difference) > 1e-9 then
          set_item_length(item, item_length(item) + difference)
          changed = true
        end
        for _, partner in ipairs(partners[item] or {}) do
          if item_length(partner) + difference > 0 then
            set_item_length(partner, item_length(partner) + difference)
          end
        end
      end
    end
    return changed
  end)
end

-- Two regions of a track that overlap by so many seconds; first starts earlier or together with
-- second. selected: a set of items. Returns: was anything changed, does a region start later now
local function remove_overlap(first, second, overlap, selected)
  -- second starts later by so many seconds, its content stays where it is
  local function start_later(item, seconds)
    if item_length(item) <= seconds + 1e-6 or item_locked(item) then
      return false
    end
    trim_item_start(item, item_start(item) + seconds)
    return true
  end

  local starts_later = false
  if item_start(second) - item_start(first) < 1e-6 then
    -- both start together: the longer one keeps its end
    if item_length(second) < item_length(first) then
      first, second = second, first
    end
    if not start_later(second, item_length(first)) then
      return false, false
    end
    starts_later = true
  elseif selected[first] and not selected[second] and start_later(second, overlap) then
    starts_later = true
  elseif item_locked(first) then
    return false, false
  else
    set_item_length(first, item_start(second) - item_start(first))
  end
  -- no crossfade is left there
  r.SetMediaItemInfo_Value(first, "D_FADEOUTLEN_AUTO", -1)
  r.SetMediaItemInfo_Value(second, "D_FADEINLEN_AUTO", -1)
  return true, starts_later
end

local FREE_POSITIONING = 1 -- I_FREEMODE of a track

local function sorted_items_in_lane_of(item)
  local items = core.items_in_lane_of(item)
  table.sort(items, function(a, b)
    if item_start(a) ~= item_start(b) then
      return item_start(a) < item_start(b)
    end
    return r.GetMediaItemInfo_Value(a, "IP_ITEMNUMBER")
      < r.GetMediaItemInfo_Value(b, "IP_ITEMNUMBER")
  end)
  return items
end

-- One look at the items beside this one. Returns: was anything changed, and true when the order may
-- be another one now, so that the look has to start again
local function remove_overlaps_once(item, selected)
  local changed = false
  local items = sorted_items_in_lane_of(item)
  for i, first in ipairs(items) do
    for k = i + 1, #items do
      local second = items[k]
      local overlap = item_end(first) - item_start(second)
      if overlap <= 1e-6 then
        break
      end
      if selected[first] or selected[second] then
        local was_changed, starts_later = remove_overlap(first, second, overlap, selected)
        changed = changed or was_changed
        if starts_later then
          return changed, true
        end
      end
    end
  end
  return changed, false
end

-- Where regions overlap, the earlier one ends at the start of the next. Only the earlier one
-- selected: then the later one starts at its end
function L.remove_overlaps()
  undo_step_keeping_marquee("Remove overlaps", function()
    local selection = selected_items()
    local selected = {}
    for _, item in ipairs(selection) do
      selected[item] = true
    end
    local changed, seen = false, {}
    for _, item in ipairs(selection) do
      local track = r.GetMediaItem_Track(item)
      -- 0, or the number of its lane on a track with lanes
      local lane = r.GetMediaItemInfo_Value(item, "I_FIXEDLANE")
      seen[track] = seen[track] or {}
      -- with free positioning, regions lie above each other on purpose
      if
        not seen[track][lane]
        and r.GetMediaTrackInfo_Value(track, "I_FREEMODE") ~= FREE_POSITIONING
      then
        seen[track][lane] = true
        local again = true
        while again do
          local was_changed
          was_changed, again = remove_overlaps_once(item, selected)
          changed = changed or was_changed
        end
      end
    end
    if changed then
      select_only_items(selection)
    end
    return changed
  end)
end

-- regions inside the locators reach to the next one there; the last one keeps its end
function L.fill_locators()
  undo_step("Fill within locators", function()
    local left, right = core.locators()
    if right <= left then
      return false
    end
    local changed = false
    for _, item in ipairs(unlocked_selected_items()) do
      local next_item = neighbour_item(item, 1)
      if next_item and item_start(item) >= left - 1e-6 then
        local next_start = item_start(next_item)
        if next_start < right - 1e-6 and next_start > item_end(item) + 1e-6 then
          set_item_length(item, next_start - item_start(item))
          changed = true
        end
      end
    end
    return changed
  end)
end

-- the end of the last note, nil without notes
local function end_of_notes(take)
  local last
  for _, note in ipairs(core.read_notes(take)) do
    last = math.max(last or note.to, note.to)
  end
  return last and r.MIDI_GetProjTimeFromPPQPos(take, last)
end

-- where the file of an audio item ends; no limit when the item is longer already: REAPER repeats
-- the file
local function end_of_file(item, take)
  local source = r.GetMediaItemTake_Source(take)
  if not source then
    return math.huge
  end
  local rest = r.GetMediaSourceLength(source) - r.GetMediaItemTakeInfo_Value(take, "D_STARTOFFS")
  local file_end = item_start(item) + rest / r.GetMediaItemTakeInfo_Value(take, "D_PLAYRATE")
  if item_end(item) > file_end + 1e-3 then
    return math.huge
  end
  return file_end
end

-- the end that L.optimal_length gives to this item
local function optimal_end(item, take)
  local content_end, limit = item_end(item), math.huge
  if r.TakeIsMIDI(take) then
    local notes_end = end_of_notes(take)
    if notes_end then
      content_end = math.max(item_start(item) + 1e-3, notes_end)
    end
  else
    limit = end_of_file(item, take)
  end
  local bar, line = bar_at(content_end)
  if content_end - line > 1e-3 then
    line = bar_start(bar + 1)
  end
  return math.min(line, limit)
end

-- MIDI regions end at the bar line behind their last note, audio regions at the bar line behind
-- their end, as far as the file goes
function L.optimal_length()
  undo_step("Optimal region length by bar", function()
    local changed = false
    for _, item in ipairs(unlocked_selected_items()) do
      local take = r.GetActiveTake(item)
      if take and not core.loop_state(item) then
        local length = optimal_end(item, take) - item_start(item)
        if length > 1e-3 and math.abs(length - item_length(item)) > 1e-6 then
          set_item_length(item, length)
          changed = true
        end
      end
    end
    return changed
  end)
end

-- how far an item may grow while REAPER looks for a transient outside of it, in seconds
local TRANSIENT_SEARCH = 4

-- edge: "start" or "end". true when the edge was moved
local function trim_item_to_transient(item, take, source, edge, direction)
  local start, length = item_start(item), item_length(item)
  local stop = start + length
  local offset = r.GetMediaItemTakeInfo_Value(take, "D_STARTOFFS")
  local rate = r.GetMediaItemTakeInfo_Value(take, "D_PLAYRATE")
  local function set_edges(from, to)
    r.SetMediaItemTakeInfo_Value(take, "D_STARTOFFS", offset + (from - start) * rate)
    r.SetMediaItemInfo_Value(item, "D_POSITION", from)
    set_item_length(item, to - from)
  end

  -- the item grows for the search, as far as its file goes
  local search_from, search_to = start, stop
  if edge == "start" and direction < 0 then
    local room = math.max(0, math.min(TRANSIENT_SEARCH, offset / rate))
    search_from = math.max(0, start - room)
  elseif edge == "end" and direction > 0 then
    local file_end = start + (r.GetMediaSourceLength(source) - offset) / rate
    search_to = math.max(stop, math.min(stop + TRANSIENT_SEARCH, file_end))
  end
  set_edges(search_from, search_to)
  select_only_items({ item })
  local old_edge = edge == "start" and start or stop
  r.SetEditCurPos2(0, old_edge, false, false)
  if direction > 0 then
    run_action(ACTION_CURSOR_TO_NEXT_TRANSIENT)
  else
    run_action(ACTION_CURSOR_TO_PREVIOUS_TRANSIENT)
  end
  local transient = r.GetCursorPosition()

  local found = (transient - old_edge) * direction > 1e-4
    and transient > search_from - 1e-6
    and transient < search_to + 1e-6
  local leaves_something
  if edge == "start" then
    leaves_something = transient < stop - 1e-3
  else
    leaves_something = transient > start + 1e-3
  end
  if not found or not leaves_something then
    set_edges(start, stop)
    return false
  end
  if edge == "end" then
    set_edges(start, transient)
  else
    -- the search moved one take only: first everything back, then a real trim
    set_edges(start, stop)
    trim_item_start(item, transient)
  end
  return true
end

-- the "start" or "end" of audio regions to the next (1) or previous (-1) transient
function L.trim_to_transient(edge, direction)
  if r.GetPlayState() ~= 0 then
    show_hint("Stop first: transients are searched with the playhead")
    return
  end
  undo_step_keeping_marquee("Trim region " .. edge .. " to transient", function()
    local selection = selected_items()
    local cursor = r.GetCursorPosition()
    local changed = false
    for _, item in ipairs(unlocked_selected_items()) do
      local take = r.GetActiveTake(item)
      local source = take and not r.TakeIsMIDI(take) and r.GetMediaItemTake_Source(take)
      if source and not core.loop_state(item) then
        if trim_item_to_transient(item, take, source, edge, direction) then
          changed = true
        end
      end
    end
    select_only_items(selection)
    r.SetEditCurPos2(0, cursor, false, false)
    return changed
  end)
end

function L.stretch_to_bar()
  undo_step("Time stretch region length to nearest bar", function()
    local changed = false
    for _, item in ipairs(with_group(unlocked_selected_items())) do
      local start, length = item_start(item), item_length(item)
      local stop = core.nearest_bar_line(start + length)
      if stop <= start then
        stop = bar_start(bar_at(start) + 1)
      end
      local factor = (stop - start) / length
      for i = 0, r.CountTakes(item) - 1 do
        local take = r.GetTake(item, i)
        local rate = r.GetMediaItemTakeInfo_Value(take, "D_PLAYRATE")
        r.SetMediaItemTakeInfo_Value(take, "D_PLAYRATE", rate / factor)
      end
      set_item_length(item, stop - start)
      changed = changed or math.abs(factor - 1) > 1e-9
    end
    return changed
  end)
end
