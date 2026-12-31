-- Notes: the commands of the piano roll.
-- Part of reapertino_core.lua. They work on the take that is open in the piano roll or the event
-- list, and do nothing when they were started elsewhere. section: see core.midi_take.
local L, core = ...
local r = reaper

local undo_step, without_undo_step, show_hint =
  core.undo_step, core.without_undo_step, core.show_hint
local midi_take, read_notes = core.midi_take, core.read_notes
local item_start = core.item_start
local Places = core.load_script("reapertino_note_places.lua")

local MIDI_ACTION_PASTE = 40011
local MIDI_ACTION_SELECT_NEXT_NOTE = 40413
local MIDI_ACTION_SELECT_PREVIOUS_NOTE = 40414
local MIDI_ACTION_SHOW_ALL_ROWS = 40452
local MIDI_ACTION_HIDE_UNUSED_ROWS = 40454

-- ---------------- Helpers ----------------

-- changes only what is given; REAPER sorts the notes later, with MIDI_Sort
local function set_note_selected(take, note, selected)
  r.MIDI_SetNote(take, note.index, selected, nil, nil, nil, nil, nil, nil, true)
end

local function insert_selected_copy(take, note, from, to)
  r.MIDI_InsertNote(take, true, note.muted, from, to, note.channel, note.pitch, note.velocity, true)
end

local function selected_notes(take)
  local list = {}
  for _, note in ipairs(read_notes(take)) do
    if note.selected then
      list[#list + 1] = note
    end
  end
  return list
end

-- For commands that move notes: all of the take (reapertino_note_places.lua), and the selected ones
local function notes_to_move(take)
  local places = Places.read(take)
  local list = {}
  for _, note in ipairs(places.notes) do
    if note.selected and note.to then
      list[#list + 1] = note
    end
  end
  return places, list
end

local function time_to_ppq(take, time)
  return math.floor(r.MIDI_GetPPQPosFromProjTime(take, time) + 0.5)
end

-- the first place where a note can be and is audible: the start of the region, or that of its source
-- when the region begins before it
local function first_place(take)
  return math.max(0, time_to_ppq(take, item_start(r.GetMediaItemTake_Item(take))))
end

-- ---------------- Selecting ----------------

-- Selects notes: choose(all notes) returns a function(note) that says which ones, or nil to leave
-- all as it is
local function select_notes(section, choose)
  local take = midi_take(section)
  if not take then
    return
  end
  -- REAPER counts a selection of notes as an undo step
  undo_step("Select notes", function()
    local notes = read_notes(take)
    local is_wanted = choose(notes)
    if not is_wanted then
      return false
    end
    local changed = false
    for _, note in ipairs(notes) do
      local wanted = is_wanted(note)
      if wanted ~= note.selected then
        set_note_selected(take, note, wanted)
        changed = true
      end
    end
    if changed then
      r.MIDI_Sort(take)
    end
    return changed
  end)
end

-- for select_notes: only this note; nil without one
local function only(note)
  if not note then
    return nil
  end
  return function(candidate)
    return candidate == note
  end
end

-- Left (-1) and Right (1): the next note. REAPER's own command scrolls to it, too, but takes the
-- playhead along; while playing it would even jump
function L.midi_step(direction, section)
  local take, editor = midi_take(section)
  if not take then
    return
  end
  if not core.is_playing() then
    local cursor = r.GetCursorPosition()
    without_undo_step(function()
      if direction > 0 then
        r.MIDIEditor_OnCommand(editor, MIDI_ACTION_SELECT_NEXT_NOTE)
      else
        r.MIDIEditor_OnCommand(editor, MIDI_ACTION_SELECT_PREVIOUS_NOTE)
      end
      r.SetEditCurPos2(0, cursor, false, false)
    end)
    return
  end
  select_notes(section, function(notes)
    -- the last selected one to the right, the first one to the left
    local from
    for i, note in ipairs(notes) do
      if note.selected and (direction > 0 or not from) then
        from = i
      end
    end
    return only(notes[from and from + direction or 1])
  end)
end

-- the first (-1) or last (1) note
function L.midi_end(direction, section)
  select_notes(section, function(notes)
    return only(notes[direction < 0 and 1 or #notes])
  end)
end

-- Shift-Up/Down: keeps only the highest or lowest note of each chord, of the selection, or of all
-- notes without one
function L.midi_extreme(highest, section)
  select_notes(section, function(notes)
    local any_selected = false
    for _, note in ipairs(notes) do
      any_selected = any_selected or note.selected
    end
    local best = {}
    for _, note in ipairs(notes) do
      if note.selected or not any_selected then
        local other = best[note.from]
        if
          not other
          or highest and note.pitch > other.pitch
          or not highest and note.pitch < other.pitch
        then
          best[note.from] = note
        end
      end
    end
    return function(note)
      return best[note.from] == note
    end
  end)
end

-- the selected notes and all behind them
function L.midi_following(section)
  select_notes(section, function(notes)
    local first
    for _, note in ipairs(notes) do
      if note.selected then
        first = math.min(first or note.from, note.from)
      end
    end
    if not first then
      return nil
    end
    return function(note)
      return note.from >= first
    end
  end)
end

-- Notes like the selected ones. what: "similar": the same note in any octave. "channel": the same
-- MIDI channel. "subposition": the same place inside the bar. "following": the same pitch, and not
-- before the first of them
function L.midi_same(what, section)
  local take = midi_take(section)
  local function mark(note)
    if what == "following" then
      return note.pitch
    elseif what == "channel" then
      return note.channel
    elseif what == "similar" then
      return note.pitch % 12
    end
    local place = r.MIDI_GetProjQNFromPPQPos(take, note.from)
    local _, bar = r.TimeMap_QNToMeasures(0, place + 1e-6)
    return string.format("%.3f", place - bar)
  end
  select_notes(section, function(notes)
    local first_with_mark = {}
    for _, note in ipairs(notes) do
      if note.selected then
        local key = mark(note)
        first_with_mark[key] = math.min(first_with_mark[key] or note.from, note.from)
      end
    end
    if not next(first_with_mark) then
      return nil
    end
    return function(note)
      local first = first_with_mark[mark(note)]
      return first ~= nil and (what ~= "following" or note.from >= first)
    end
  end)
end

-- notes of one pitch and channel that sound at the same time
function L.midi_overlapped(section)
  select_notes(section, function(notes)
    local overlapped, longest = {}, {}
    for _, note in ipairs(notes) do
      local voice = note.pitch * 16 + note.channel
      local before = longest[voice]
      if before and note.from < before.to then
        overlapped[before] = true
        overlapped[note] = true
      end
      if not before or note.to > before.to then
        longest[voice] = note
      end
    end
    return function(note)
      return overlapped[note] or false
    end
  end)
end

-- ---------------- Paste and repeat ----------------

-- the playhead stays
function L.midi_paste(section)
  local take, editor = midi_take(section)
  if not take then
    return
  end
  local cursor = r.GetCursorPosition()
  local item = r.GetMediaItemTake_Item(take)
  if cursor < item_start(item) - 1e-6 or cursor >= core.item_end(item) then
    show_hint("The playhead is outside the region")
    return
  end
  undo_step("Paste notes", function()
    local _, before = r.MIDI_GetAllEvts(take, "")
    r.MIDIEditor_OnCommand(editor, MIDI_ACTION_PASTE)
    r.SetEditCurPos2(0, cursor, false, false)
    -- nothing was copied yet
    local _, after = r.MIDI_GetAllEvts(take, "")
    return after ~= before
  end)
end

-- the notes once more, directly behind themselves: the distance is their length in whole beats, or
-- in grid steps when it is less than a beat
function L.midi_repeat(section)
  local take = midi_take(section)
  if not take then
    return
  end
  undo_step("Repeat notes", function()
    local notes = selected_notes(take)
    if #notes == 0 then
      return false
    end
    local first, last = notes[1].from, notes[1].to
    for _, note in ipairs(notes) do
      first = math.min(first, note.from)
      last = math.max(last, note.to)
    end
    local length = last - first
    local beat = r.MIDI_GetPPQPosFromProjQN(take, r.MIDI_GetProjQNFromPPQPos(take, 0) + 1)
    -- notes may be a little shorter or longer than the beat they fill
    local tolerance = beat / 32
    local step = beat
    if length <= beat - tolerance then
      step = math.max(1, beat * r.MIDI_GetGrid(take))
    end
    local steps = math.max(1, math.ceil((length - tolerance) / step))
    local distance = math.floor(steps * step + 0.5)
    for _, note in ipairs(notes) do
      set_note_selected(take, note, false)
    end
    for _, note in ipairs(notes) do
      insert_selected_copy(take, note, note.from + distance, note.to + distance)
    end
    r.MIDI_Sort(take)
  end)
end

-- ---------------- Moving, length, splitting ----------------

local TRANSPOSE_STEP = "Transpose notes"
-- by semitones
local MIDI_ACTION_TRANSPOSE = { [1] = 40177, [-1] = 40178, [12] = 40179, [-12] = 40180 }

-- every take that can be edited in this piano roll, and what is in each of them
local function editable_takes(editor)
  local takes, events = {}, {}
  local take = r.MIDIEditor_EnumTakes(editor, 0, true)
  while take do
    takes[#takes + 1] = take
    events[#takes] = select(2, r.MIDI_GetAllEvts(take, ""))
    take = r.MIDIEditor_EnumTakes(editor, #takes, true)
  end
  return takes, events
end

-- For the next undo step: the region of this take has other notes now. So have the regions that
-- share its notes (pooled ones), maybe on other tracks; without them Undo would bring nothing back
local function mark_as_changed(take)
  local _, content = r.MIDI_GetHash(take, false, "")
  for i = 0, r.CountMediaItems(0) - 1 do
    local item = r.GetMediaItem(0, i)
    for k = 0, r.CountTakes(item) - 1 do
      local other = r.GetTake(item, k)
      if
        other
        and r.TakeIsMIDI(other)
        and select(2, r.MIDI_GetHash(other, false, "")) == content
      then
        r.MarkTrackItemsDirty(r.GetMediaItem_Track(item), item)
        break
      end
    end
  end
end

-- was transposing the last thing that happened, and nobody has taken it back
local function transposed_just_now()
  return r.Undo_CanUndo2(0) == "ReaPertino: " .. TRANSPOSE_STEP and not r.Undo_CanRedo2(0)
end

-- Writes the notes of a take back as they are: then REAPER forgets where they were before the first
-- press. The refresh lets the piano roll read them again before the next
-- press; else "Correct overlapping notes while editing" does nothing
local function start_anew(take, events)
  r.MIDI_SetAllEvts(take, events)
  r.MIDI_RefreshEditors(take)
end

-- semitones: one of MIDI_ACTION_TRANSPOSE. REAPER's own actions change the notes: they play them,
-- and they follow the settings of the piano roll (overlapping notes, Key snap, Collapse Mode).
-- Two things of them are put right here:
-- 1. They tell the undo history of it only 0.75 seconds later, to put quick repeats into one step.
--    An Undo before that takes back the step before it too, and Redo does not bring the new notes
--    back. When the regions are marked as changed, the step is made at once and no other one comes.
--    (Before REAPER 7.40 it still comes after a quick Undo, and Redo is gone.)
-- 2. They count on from the place where the notes were before the first press, so that notes which
--    pass others do not cut them. After an Undo in the main window that is wrong in a pooled region:
--    the next press goes two semitones.
function L.midi_transpose(semitones, section)
  local take, editor = midi_take(section)
  if not take then
    return
  end
  local goes_on = transposed_just_now()
  undo_step(TRANSPOSE_STEP, function()
    local takes, events_before = editable_takes(editor)
    if not goes_on then
      for i, edited in ipairs(takes) do
        start_anew(edited, events_before[i])
      end
    end
    r.MIDIEditor_OnCommand(editor, MIDI_ACTION_TRANSPOSE[semitones])
    local changed = false
    for i, edited in ipairs(takes) do
      local _, events = r.MIDI_GetAllEvts(edited, "")
      if events ~= events_before[i] then
        mark_as_changed(edited)
        changed = true
      end
    end
    return changed
  end)
end

-- By the nudge value; a division is a grid step of the piano roll. All selected notes go the same
-- way: by what it is for the first one. what: "position" or "length"
function L.midi_nudge(what, direction, section)
  local take = midi_take(section)
  if not take then
    return
  end
  local moves = what == "position"
  undo_step(moves and "Nudge notes" or "Nudge length", function()
    local places, notes = notes_to_move(take)
    if #notes == 0 then
      return false
    end
    local edge = moves and notes[1].from or notes[1].to
    local time = r.MIDI_GetProjTimeFromPPQPos(take, edge)
    local grid = r.MIDI_GetGrid(take)
    local new_time = core.nudged_time(time, direction, grid)
    local distance = math.floor(r.MIDI_GetPPQPosFromProjTime(take, new_time) - edge + 0.5)
    if distance == 0 then
      distance = direction
    end
    if moves and distance < 0 and notes[1].from + distance < first_place(take) then
      return false
    end
    local changed = false
    for _, note in ipairs(notes) do
      if moves then
        Places.move(note, note.from + distance, note.to + distance)
        changed = true
      elseif note.to + distance > note.from then
        Places.move(note, note.from, note.to + distance)
        changed = true
      end
    end
    if changed then
      Places.write(places)
    end
    return changed
  end)
end

-- can the notes go to the playhead
local function playhead_is_in_reach(take)
  return time_to_ppq(take, core.playhead()) >= first_place(take)
end

-- the first selected note goes to the playhead, the others keep their distance
function L.midi_to_playhead(section)
  local take = midi_take(section)
  if not take then
    return
  end
  undo_step("Move notes to playhead", function()
    if not playhead_is_in_reach(take) then
      return false
    end
    local places, notes = notes_to_move(take)
    if #notes == 0 then
      return false
    end
    local distance = time_to_ppq(take, core.playhead()) - notes[1].from
    for _, note in ipairs(notes) do
      Places.move(note, note.from + distance, note.to + distance)
    end
    Places.write(places)
  end)
end

function L.midi_to_playhead_next(section)
  local take = midi_take(section)
  if not take then
    return
  end
  local notes, last_selected = read_notes(take), nil
  for i, note in ipairs(notes) do
    if note.selected then
      last_selected = i
    end
  end
  if not last_selected then
    return
  end
  -- the notes cannot go there: the next one stays unselected too
  if not playhead_is_in_reach(take) then
    return
  end
  local wanted = notes[last_selected + 1]
  undo_step("Move notes to playhead, select next", function()
    L.midi_to_playhead(section)
    if not wanted then
      return
    end
    -- its index may be another one now
    local new_index
    for _, note in ipairs(read_notes(take)) do
      if
        not note.selected
        and note.from == wanted.from
        and note.to == wanted.to
        and note.pitch == wanted.pitch
        and note.channel == wanted.channel
      then
        new_index = note.index
      end
    end
    if new_index then
      for _, note in ipairs(read_notes(take)) do
        set_note_selected(take, note, note.index == new_index)
      end
      r.MIDI_Sort(take)
    end
  end)
end

function L.midi_split_locators(section)
  local take = midi_take(section)
  if not take then
    return
  end
  undo_step("Split notes at locators", function()
    local left, right = core.locators()
    if right <= left then
      return false
    end
    local changed = false
    for _, time in ipairs({ left, right }) do
      local cut = time_to_ppq(take, time)
      local places, notes = notes_to_move(take)
      local cut_notes = {}
      for _, note in ipairs(notes) do
        if note.from < cut and cut < note.to then
          Places.move(note, note.from, cut)
          cut_notes[#cut_notes + 1] = note
        end
      end
      if #cut_notes > 0 then
        Places.write(places)
        for _, note in ipairs(cut_notes) do
          insert_selected_copy(take, note, cut, note.to)
        end
        r.MIDI_Sort(take)
        changed = true
      end
    end
    return changed
  end)
end

-- ---------------- Quantize ----------------

-- the nearest line of the piano roll's grid, counted from the bar, in quarter notes; swing delays
-- every second one
local function nearest_grid_line(place, step, swing)
  local _, bar = r.TimeMap_QNToMeasures(0, place + 1e-6)
  local index = math.floor((place - bar) / step)
  local nearest
  for i = index - 1, index + 2 do
    local line = bar + (i + (i % 2) * swing * 0.5) * step
    if not nearest or math.abs(line - place) <= math.abs(nearest - place) + 1e-6 then
      nearest = line
    end
  end
  return nearest
end

-- half of this distance in whole ticks, never less than half
local function half_way(distance)
  if math.abs(distance) < 0.5 then
    return 0
  end
  local half = distance / 2
  if half < 0 then
    return math.floor(half)
  end
  return math.ceil(half)
end

-- the start of the selected notes half way to the grid of the piano roll, their length stays. Each
-- press halves what is left
function L.midi_quantize_half(section)
  local take = midi_take(section)
  if not take then
    return
  end
  undo_step("Quantize notes half way", function()
    local step, swing = r.MIDI_GetGrid(take)
    if not step or step <= 0 then
      return false
    end
    local changed = false
    local places, notes = notes_to_move(take)
    local earliest = first_place(take)
    for _, note in ipairs(notes) do
      local place = r.MIDI_GetProjQNFromPPQPos(take, note.from)
      local line = nearest_grid_line(place, step, swing or 0)
      local distance = half_way(r.MIDI_GetPPQPosFromProjQN(take, line) - note.from)
      if distance ~= 0 and note.from + distance >= earliest then
        Places.move(note, note.from + distance, note.to + distance)
        changed = true
      end
    end
    if not changed then
      return false
    end
    Places.write(places)
  end)
end

-- ---------------- The view of the piano roll ----------------

-- MIDI Draw closes the velocity and controller lanes under the notes, and opens them again as high
-- as they were. The lanes are lines "VELLANE <kind> <height> ..." in the state of the item, behind
-- the line "TAKE" of their take (the first take has no such line)
local LANE_WITH_REGIONS = "-2"
local HIGHEST_CLOSED_LANE = 20 -- pixels

-- setting the state would load the plug-ins of the takes again
local function has_take_plugins(item)
  for i = 0, r.CountTakes(item) - 1 do
    local take = r.GetTake(item, i)
    if take and r.TakeFX_GetCount(take) > 0 then
      return true
    end
  end
  return false
end

-- the lines of the state as {text, height}: height only for the lanes of this take. Also all
-- heights
local function read_lanes(state, take_index)
  local lines, heights = {}, {}
  local current_take = 0
  for text in state:gmatch("[^\n]+") do
    if text:match("^TAKE%f[%s\0]") then
      current_take = current_take + 1
    end
    local line = { text = text }
    local kind, height = text:match("^VELLANE (%S+) (%d+)")
    if height and current_take == take_index and kind ~= LANE_WITH_REGIONS then
      line.height = height
      heights[#heights + 1] = tonumber(height)
    end
    lines[#lines + 1] = line
  end
  return lines, heights
end

-- the state with other heights for the lanes: new_height(number of the lane) returns a text
local function state_with_heights(lines, new_height)
  local texts, lane = {}, 0
  for i, line in ipairs(lines) do
    local text = line.text
    if line.height then
      lane = lane + 1
      text = text:gsub("^(VELLANE %S+ )%d+", "%1" .. new_height(lane))
    end
    texts[i] = text
  end
  return table.concat(texts, "\n") .. "\n"
end

function L.midi_draw(section)
  local take = midi_take(section)
  if not take then
    return
  end
  local item = r.GetMediaItemTake_Item(take)
  if has_take_plugins(item) then
    return
  end
  local ok, state = r.GetItemStateChunk(item, "", false)
  if not ok then
    return
  end
  local take_index = math.floor(r.GetMediaItemTakeInfo_Value(take, "IP_TAKENUMBER"))
  local lines, heights = read_lanes(state, take_index)
  if #heights == 0 then
    return
  end

  local new_height
  if math.max(table.unpack(heights)) > HIGHEST_CLOSED_LANE then
    r.SetExtState(core.SAVED, "midi_draw", table.concat(heights, " "), false)
    new_height = function()
      return "0"
    end
  else
    local old_heights = {}
    for height in r.GetExtState(core.SAVED, "midi_draw"):gmatch("%d+") do
      old_heights[#old_heights + 1] = height
    end
    new_height = function(lane)
      return old_heights[lane] or "100"
    end
  end
  without_undo_step(function()
    r.SetItemStateChunk(item, state_with_heights(lines, new_height), false)
  end)
end

-- Collapse Mode: only the rows that have notes or names, and back to all
function L.midi_collapse()
  local editor = r.MIDIEditor_GetActive()
  if not editor then
    return
  end
  local shows_all = r.GetToggleCommandStateEx(core.SECTION_MIDI_EDITOR, MIDI_ACTION_SHOW_ALL_ROWS)
    == 1
  if shows_all then
    r.MIDIEditor_OnCommand(editor, MIDI_ACTION_HIDE_UNUSED_ROWS)
  else
    r.MIDIEditor_OnCommand(editor, MIDI_ACTION_SHOW_ALL_ROWS)
  end
end

-- Show Other Regions: the other regions of the track are visible too, faded and locked
function L.midi_other_regions()
  -- so that REAPER adds no undo step "(Unknown action)": an empty undo block does not help when the
  -- command comes from the piano roll
  r.defer(function() end)
  if not core.load_script("reapertino_other_regions.lua").switch() then
    show_hint("This needs REAPER 7.74 or the SWS extension")
  end
end
