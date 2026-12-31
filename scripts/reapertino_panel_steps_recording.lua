-- The window of the step sequencer: notes that are played on a MIDI keyboard.
--
-- Loaded by reapertino_panel_steps.lua, which hands over the table `panel`. Four uses, switched on
-- by buttons and menus:
--   state.learn = "add"      each new note gets a row
--   state.learn = "assign"   the selected row takes the note, then the next row waits
--   state.step_input         into the selected step, then on to the next step; REAPER is stopped
--   state.recording          live record while REAPER plays
--
-- Live record: a note counts for the time it was heard at, and goes to the step that begins nearest
-- to it. In the last half step of a region or of the cycle that is the first step of what comes
-- next, also in another region. The notes wait until the player pauses, so that a phrase is one
-- undo step.
local panel = ...
local r = reaper
local ui, engine, edit = panel.ui, panel.engine, panel.edit
local state, changes, sound = panel.state, panel.changes, panel.sound
local recording = panel.recording
local floor, max, min = math.floor, math.max, math.min

-- recorded notes are written after a pause of so many seconds; the longer one while a key is down
local PAUSE, PAUSE_KEY_DOWN = 1, 5
-- a note may come so many seconds before a region and still counts for its first step
local EARLY = 0.15
local SHORTEST_GATE = 5 -- percent
-- a moment behind the beginning of a step, so that rounding does not find the step before
local JUST_BEHIND = 0.0015
local MOST_NEW_EVENTS = 64 -- are looked at in one round

-- Recorded notes that are not written yet, one entry for each take: {take, item, last = when the
-- last note came, notes = {{pitch, velocity, step, ticks (of the step), ticks_per_quarter, time,
-- turn, gate, entry = this entry}}}
local waiting = {}
local keys_down = {} -- [pitch] = the recorded note whose key is still down

-- from the clock of the MIDI events to what is heard, in seconds, and the last measurements of it
local latency, latencies = 0, {}

local function find_row(pattern, pitch)
  for _, row in ipairs(pattern.rows) do
    if row.kind == "note" and row.num == pitch then
      return row
    end
  end
end

local function find_or_add_row(pattern, pitch)
  return find_row(pattern, pitch) or engine.add_row(pattern, "note", pitch)
end

-- -> start, stop of REAPER's loop
local function cycle_range()
  return r.GetSet_LoopTimeRange2(0, false, true, 0, 0, false)
end

-- does it go back to the start at its end? With Skip Cycle (reapertino_core_skip.lua) it does not
local function is_cycle_on()
  local _, swapped = r.GetProjExtState(0, "ReaPertino", "skip_cycle")
  return r.GetSetRepeatEx(0, -1) == 1 and swapped ~= "1"
end

-- ---------------- Live record: writing ----------------

-- the gate of a note from the time of its key. turn: how often the cycle was played
local function set_gate(note, time, turn)
  local cycle_start, cycle_stop = cycle_range()
  local seconds = time - note.time + (turn - note.turn) * (cycle_stop - cycle_start)
  if seconds > 0 then
    local ticks_per_second = sound.quarters_per_minute(time) * (engine.TICKS_PER_QUARTER // 60)
    local ticks = seconds * ticks_per_second * engine.TICKS_PER_QUARTER / note.ticks_per_quarter
    note.gate = max(SHORTEST_GATE, min(100, floor(ticks * 100 / note.ticks + 0.5)))
  end
end

-- the notes are written before their keys go up: they are as long as they are now
local function release_keys(entry)
  for pitch, note in pairs(keys_down) do
    if note.entry == entry then
      local _, _, _, _, _, turn = r.MIDI_GetRecentInputEvent(0)
      if state.is_playing() then
        set_gate(note, r.GetPlayPosition2(), turn or note.turn)
      end
      keys_down[pitch] = nil
    end
  end
end

local function put_notes(pattern, notes)
  for _, note in ipairs(notes) do
    local row = find_or_add_row(pattern, note.pitch)
    engine.put(row, note.step, "on", true)
    engine.put(row, note.step, "vel", note.velocity)
    if note.gate then
      engine.put(row, note.step, "gate", note.gate)
    end
  end
end

-- into a region that is not shown any more
local function write_elsewhere(entry)
  if changes.why_not(entry.item, entry.take) then
    return
  end
  local pattern = engine.read(entry.take)
  if not pattern then
    return
  end
  local check, phase, lead = engine.check(entry.take, pattern)
  if changes.QUESTION[check] then
    return
  end
  put_notes(pattern, entry.notes)
  changes.undo_step("Record steps", function()
    return engine.write(entry.take, pattern, phase, lead, true)
  end)
end

-- writes the notes that wait: all, or only those of this take
function recording.write_waiting(only_take)
  if #waiting == 0 or state.draft then
    return
  end
  local entries = waiting
  waiting = {}
  for _, entry in ipairs(entries) do
    if only_take and entry.take ~= only_take then
      waiting[#waiting + 1] = entry
    else
      release_keys(entry)
      if entry.take == state.take then
        changes.apply("Record steps", function(pattern)
          put_notes(pattern, entry.notes)
        end)
      else
        write_elsewhere(entry)
      end
    end
  end
end

function recording.forget(take)
  for i = #waiting, 1, -1 do
    if waiting[i].take == take then
      table.remove(waiting, i)
    end
  end
end

-- called all the time: measures the latency, writes after a pause
function recording.update(time)
  local playing = state.is_playing()
  if state.recording and playing then
    local behind = r.GetPlayPosition2() - r.GetPlayPosition()
    if behind >= 0 and behind < 0.5 then
      latency = engine.usual(latencies, behind)
    end
  end
  for _, entry in ipairs(waiting) do
    local pause = PAUSE
    for _, note in pairs(keys_down) do
      if note.entry == entry then
        pause = PAUSE_KEY_DOWN
      end
    end
    if time - entry.last > pause or not playing then
      recording.write_waiting()
      break
    end
  end
end

-- ---------------- Live record: which step ----------------

-- Which step of a pattern begins nearest to a time? region: {item, take, pattern, phase}. -> step,
-- its length in ticks. A third value when the next step is nearer, but not in this region any more:
-- the time it begins. nil when nothing plays there
local function nearest_step(region, pitch, time)
  local pattern = region.pattern
  local tick = sound.pattern_tick(region, time)
  if not tick then
    return
  end
  local row = find_row(pattern, pitch) or { id = 0, kind = "note", num = pitch, steps = {} }
  local known = {}
  local step = engine.step_at(pattern, row, tick, known)
  if not step then
    return
  end
  local here = known[row.id]
  local ticks = here.to - here.from
  if tick - here.from <= here.to - tick then
    return step, ticks
  end

  -- the next step is nearer
  local to_next = (here.to - tick) * pattern.w.eff / engine.TICKS_PER_QUARTER
  local next_time = r.MIDI_GetProjTimeFromPPQPos(
    region.take,
    r.MIDI_GetPPQPosFromProjTime(region.take, time) + to_next
  ) + JUST_BEHIND
  local cycle_start, cycle_stop = cycle_range()
  local cycle_ends_first = cycle_stop > cycle_start
    and is_cycle_on()
    and time < cycle_stop
    and next_time >= cycle_stop
  if cycle_ends_first then
    return step, ticks, cycle_start
  end
  tick = sound.pattern_tick(region, next_time)
  if not tick then
    return step, ticks, next_time
  end
  known = {}
  local next_step = engine.step_at(pattern, row, tick, known)
  if not next_step then
    return step, ticks
  end
  return next_step, known[row.id].to - known[row.id].from
end

-- the region that will be shown at this time: the same one again, or, when the window follows the
-- playhead, the next one of the track
local function item_at(time)
  if r.CountSelectedMediaItems(0) > 0 then
    return state.item
  end
  time = time + 2 * JUST_BEHIND
  for i = 0, r.CountTrackMediaItems(state.track) - 1 do
    local item = r.GetTrackMediaItem(state.track, i)
    local start = r.GetMediaItemInfo_Value(item, "D_POSITION")
    -- below 0: in an inactive track alternative
    local is_there = r.GetMediaItemInfo_Value(item, "C_LANEPLAYS") >= 0
    if is_there and start <= time and start + r.GetMediaItemInfo_Value(item, "D_LENGTH") > time then
      return item
    end
  end
end

-- the first step of what comes next. -> region, step, its length; nil when notes cannot go there
local function step_behind_the_end(pitch, time)
  local item = item_at(time)
  local take = item and r.GetActiveTake(item)
  if not take or not r.TakeIsMIDI(take) then
    return
  end
  local pattern = take == state.take and state.pattern or engine.read(take)
  if not pattern or not pattern.w or changes.why_not(item, take) then
    return
  end
  local check, phase = engine.check(take, pattern)
  local region = { item = item, take = take, pattern = pattern, phase = phase }
  time = max(time, r.GetMediaItemInfo_Value(item, "D_POSITION")) + JUST_BEHIND
  local step, ticks = nearest_step(region, pitch, time)
  if step and not changes.QUESTION[check] then
    return region, step, ticks
  end
end

local function entry_of(region)
  local found
  for _, entry in ipairs(waiting) do
    if entry.take == region.take then
      found = entry
    end
  end
  if not found then
    found = { take = region.take, item = region.item, notes = {} }
    waiting[#waiting + 1] = found
  end
  return found
end

-- time: of the event, turn: how often the cycle was played
local function record_note(pitch, velocity, event_time, turn)
  local time = event_time - latency
  local cycle_start, cycle_stop = cycle_range()
  if is_cycle_on() and cycle_stop > cycle_start and event_time >= cycle_start then
    time = max(time, cycle_start) -- heard in the round before: it is early
  end
  local start = r.GetMediaItemInfo_Value(state.item, "D_POSITION")
  if time >= start + r.GetMediaItemInfo_Value(state.item, "D_LENGTH") then
    state.signature() -- the next region has just begun
    if not state.pattern then
      return
    end
    start = r.GetMediaItemInfo_Value(state.item, "D_POSITION")
  end
  if time < start and start - time < EARLY then
    time = start
  end

  local region = {
    item = state.item,
    take = state.take,
    pattern = state.pattern,
    phase = state.phase,
  }
  local step, ticks, next_time = nearest_step(region, pitch, time)
  if not step or changes.why_not() or changes.QUESTION[state.check] then
    return
  end
  if next_time then
    local next_region, next_step, next_ticks = step_behind_the_end(pitch, next_time)
    if next_region then
      region, step, ticks = next_region, next_step, next_ticks
    end
  end

  local entry = entry_of(region)
  local note = {
    pitch = pitch,
    velocity = velocity,
    step = step,
    ticks = ticks,
    ticks_per_quarter = region.pattern.w.eff,
    time = event_time,
    turn = turn,
    entry = entry,
  }
  table.insert(entry.notes, note)
  entry.last = r.time_precise()
  keys_down[pitch] = note
end

local function record_key_up(pitch, time, turn)
  local note = keys_down[pitch]
  if note then
    set_gate(note, time, turn)
    note.entry.last = r.time_precise()
    keys_down[pitch] = nil
  end
end

-- ---------------- Learn and step input ----------------

function recording.toggle_learn(kind)
  if state.learn == kind then
    state.learn = nil
  else
    state.learn = kind
    state.step_input = false
    local text = "Play a note: the selected row takes it, then the next row waits."
    if kind == "add" then
      text = "Play notes: each new one gets a row. Click the button again when you are done."
    end
    ui.say(text, false, 8)
  end
  ui.dirty = true
end

function recording.toggle_step_input()
  state.step_input = not state.step_input
  state.learn = nil
  ui.dirty = true
end

function recording.toggle_live()
  state.recording = not state.recording
  recording.write_waiting()
end

local function learn_new_row(pitch)
  local row = edit.assigned_rows(state.pattern)[pitch]
  if row then
    state.select_row(row)
    return
  end
  changes.apply("Add row", function(pattern)
    state.select_row(engine.add_row(pattern, "note", pitch))
  end)
end

local function learn_assignment(pitch)
  local row, place = state.first_selected_row()
  if not row then
    return
  end
  panel.commands.assign_row(row.id, "note", pitch)
  local next_row = state.pattern.rows[place + 1]
  if next_row then
    state.select_row(next_row)
  else
    state.learn = nil
  end
end

-- into the selected step. A melodic row takes any pitch, all others only their own
local function enter_step(pitch, velocity)
  if not state.selection then
    state.select_step(1, 1)
  end
  local i, row_id = state.selection.step2, nil
  changes.apply("Step input", function(pattern)
    local selected = state.pattern.rows[state.selection.row2]
    local row
    if selected and selected.melodic then
      row = select(2, edit.find_row(pattern, selected.id))
    else
      row = find_or_add_row(pattern, pitch)
    end
    if row.melodic then
      edit.set_value(pattern, row, "oct", i, 0)
      edit.set_value(pattern, row, "note", i, pitch - row.num)
    end
    engine.put(row, i, "on", true)
    engine.put(row, i, "vel", velocity)
    row_id = row.id
  end)
  if row_id and state.pattern then
    local place, row = edit.find_row(state.pattern, row_id)
    if row then
      state.select_row(row)
      state.select_step(place, i % state.pattern.len + 1)
      state.selection.show = true
    end
  end
end

-- ---------------- Events from the keyboard ----------------

local function handle_event(status, pitch, velocity, time, turn)
  local kind = status >> 4
  local is_on = kind == 9 and velocity > 0
  local is_off = kind == 8 or kind == 9 and velocity == 0
  if not is_on and not is_off or not state.pattern then
    return
  end
  if is_on and state.learn == "add" then
    learn_new_row(pitch)
  elseif is_on and state.learn == "assign" then
    learn_assignment(pitch)
  elseif is_on and state.step_input and not state.is_playing() then
    enter_step(pitch, velocity)
  elseif state.recording and state.is_playing() then
    if time < 0 then
      time = r.GetPlayPosition2()
    end
    if is_on then
      record_note(pitch, velocity, time, turn)
    else
      record_key_up(pitch, time, turn)
    end
  end
  ui.dirty = true
end

local newest_event = nil -- the number of the newest event we know; nil: nobody listens

-- called all the time: takes the new events from REAPER
function recording.listen()
  if not (state.learn or state.recording or state.step_input) then
    newest_event = nil
    return
  end
  if not newest_event then
    -- just switched on: what was played before does not count
    newest_event = r.MIDI_GetRecentInputEvent(0) or 0
    return
  end
  local events = {} -- the newest one first
  for i = 0, MOST_NEW_EVENTS - 1 do
    local number, message, _, _, time, turn = r.MIDI_GetRecentInputEvent(i)
    if not number or number == 0 or number == newest_event then
      break
    end
    events[#events + 1] = { number = number, message = message, time = time, turn = turn }
  end
  if events[1] then
    newest_event = events[1].number
  end
  for i = #events, 1, -1 do
    local event = events[i]
    if #event.message >= 3 then
      local status, pitch, velocity = event.message:byte(1, 3)
      handle_event(status, pitch, velocity, event.time, event.turn)
    end
  end
end
