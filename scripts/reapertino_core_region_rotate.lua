-- Rotate: the content of a region moves by the nudge value, and what leaves it at one end comes back
-- at the other, as though the region were a loop.
-- Part of reapertino_core.lua. Slip, without the coming back, is a nudge: reapertino_core_region_place.lua.
--
-- MIDI: the notes and events that the region shows are moved. Those that are hidden behind its edges
-- stay. Audio: the region plays a section of its file, as long as the region, that repeats
-- (REAPER's "loop section"), and only its start offset moves. Logic makes a folder with two regions
-- of it; here it stays one region.
-- A looped region (key L) rotates what it repeats.
local L, core = ...
local r = reaper

local item_start, item_end = core.item_start, core.item_end
local undo_step_keeping_marquee, show_hint = core.undo_step_keeping_marquee, core.show_hint

local ACTION_LOOP_SECTION = 40547

local LOOP_KEY = "P_EXT:reapertino_loop"
local NOTE_OFF, NOTE_ON = 8, 9

-- ---------------- MIDI ----------------

-- all events of a take: {at = place in ticks, flags, message, stop = the event that ends this note,
-- ends_note = true for such an event}. Second value: the end mark of the source
local function read_events(take)
  local _, buffer = r.MIDI_GetAllEvts(take, "")
  local events, sounding = {}, {}
  local offset, at = 1, 0
  while offset <= #buffer do
    local distance, flags, message
    distance, flags, message, offset = string.unpack("<i4Bs4", buffer, offset)
    at = at + distance
    local event = { at = at, flags = flags, message = message }
    events[#events + 1] = event

    local status = #message == 3 and message:byte(1) >> 4 or 0
    local note = #message == 3 and (message:byte(1) & 15) << 8 | message:byte(2)
    if status == NOTE_ON and message:byte(3) > 0 then
      sounding[note] = sounding[note] or {}
      table.insert(sounding[note], event)
    elseif status == NOTE_ON or status == NOTE_OFF then
      event.ends_note = true
      local start = sounding[note] and table.remove(sounding[note], 1)
      if start then
        start.stop = event
      end
    end
  end
  return events, table.remove(events)
end

local function write_events(take, events, end_mark)
  for i, event in ipairs(events) do
    event.order = i
  end
  -- at the same place the ends of notes go first
  table.sort(events, function(a, b)
    if a.at ~= b.at then
      return a.at < b.at
    end
    if a.ends_note ~= b.ends_note then
      return a.ends_note == true
    end
    return a.order < b.order
  end)
  local parts, previous = {}, 0
  for _, event in ipairs(events) do
    parts[#parts + 1] = string.pack("<i4Bs4", event.at - previous, event.flags, event.message)
    previous = event.at
  end
  -- a note may hang over the end of the source: its end stands at the mark then
  local distance = math.max(0, end_mark.at - previous)
  parts[#parts + 1] = string.pack("<i4Bs4", distance, end_mark.flags, end_mark.message)
  r.MIDI_SetAllEvts(take, table.concat(parts))
end

-- a name for the notes of this take, the same one for all its aliases
local function pool_of(item, take)
  if r.CountTakes(item) == 1 then
    local _, state = r.GetItemStateChunk(item, "", false)
    return state:match("\n%s*POOLEDEVTS (%S+)") or tostring(take)
  end
  if r.BR_GetMidiTakePoolGUID then
    local ok, id = r.BR_GetMidiTakePoolGUID(take)
    if ok and id ~= "" then
      return id
    end
  end
  return tostring(take)
end

-- the ticks that the region shows, or the whole source when that repeats in
-- it (third value: true)
local function visible_ticks(item, take, end_mark)
  local first = r.MIDI_GetPPQPosFromProjTime(take, item_start(item))
  local last = r.MIDI_GetPPQPosFromProjTime(take, item_end(item))
  local repeats = r.GetMediaItemInfo_Value(item, "B_LOOPSRC") > 0 and last - first > end_mark.at + 1
  if repeats then
    return 0, end_mark.at, true
  end
  return math.floor(first + 0.5), math.floor(last + 0.5), false
end

local function rotate_midi(item, take, seconds)
  local events, end_mark = read_events(take)
  local first, last, repeats = visible_ticks(item, take, end_mark)
  local length = last - first
  local from = item_start(item)
  local shift = r.MIDI_GetPPQPosFromProjTime(take, from + seconds)
    - r.MIDI_GetPPQPosFromProjTime(take, from)
  shift = math.floor(shift + 0.5)
  if length <= 0 or shift % length == 0 then
    return false
  end
  local moved = false
  for _, event in ipairs(events) do
    if not event.ends_note and event.at >= first and event.at < last then
      local at = first + (event.at - first + shift) % length
      if event.stop then
        event.stop.at = event.stop.at + at - event.at
        -- a note that hangs over the end would make the loop longer
        if repeats then
          event.stop.at = math.min(event.stop.at, last)
        end
      end
      event.at = at
      moved = true
    end
  end
  if moved then
    write_events(take, events, end_mark)
  end
  return moved
end

-- ---------------- Audio ----------------

-- does the region repeat a source that is as long as the region, or shorter?
local function repeats_source(item, take, source_length)
  local shown = core.item_length(item) * r.GetMediaItemTakeInfo_Value(take, "D_PLAYRATE")
  return r.GetMediaItemInfo_Value(item, "B_LOOPSRC") > 0 and shown > source_length - 1e-6
end

local function source_length_of(take)
  return (r.GetMediaSourceLength(r.GetMediaItemTake_Source(take)))
end

-- Is it a section of its file already, as a reversed region is, and not looped? REAPER cannot make
-- another section of it
local function is_part_of_section(item, take)
  return not repeats_source(item, take, source_length_of(take))
    and r.GetMediaSourceType(r.GetMediaItemTake_Source(take), "") == "SECTION"
end

-- why the sound of this take cannot simply begin at another place, or nil: the beginning of a hint
local function why_not_rotate(item, take)
  if r.GetTakeNumStretchMarkers(take) > 0 then
    return "A region with Flex markers"
  elseif r.CountTakeEnvelopes(take) > 0 then
    return "A region with automation of its own"
  elseif is_part_of_section(item, take) then
    return "A region that was reversed, or rotated and then shortened,"
  end
end

local function repeat_what_it_shows(item, take)
  if repeats_source(item, take, source_length_of(take)) then
    return
  end
  core.select_only_items({ item })
  core.run_action(ACTION_LOOP_SECTION)
  r.SetMediaItemInfo_Value(item, "B_LOOPSRC", 1)
end

-- what the key L remembers of the region holds its start offset
local function correct_loop_text(item, offset)
  local _, text = r.GetSetMediaItemInfo_String(item, LOOP_KEY, "", false)
  local rest = text:match("^(%S+ %S+ %S+ %S+) %S+$")
  if rest then
    r.GetSetMediaItemInfo_String(item, LOOP_KEY, ("%s %.14f"):format(rest, offset), true)
  end
end

local function rotate_audio(item, take, seconds)
  repeat_what_it_shows(item, take)
  local length = source_length_of(take)
  local shift = seconds * r.GetMediaItemTakeInfo_Value(take, "D_PLAYRATE")
  local offset = (r.GetMediaItemTakeInfo_Value(take, "D_STARTOFFS") - shift) % length
  -- a rounding error before the beginning is the beginning
  if length - offset < 1e-7 then
    offset = 0
  end
  r.SetMediaItemTakeInfo_Value(take, "D_STARTOFFS", offset)
  correct_loop_text(item, offset)
  r.UpdateItemInProject(item)
  return true
end

-- ---------------- The command ----------------

-- direction: 1 right, -1 left
function L.rotate(direction)
  local refused
  undo_step_keeping_marquee("Rotate", function()
    local selection = core.selected_items()
    local changed = false
    -- aliases share their notes: they are moved once
    local done = {}
    for _, item in ipairs(core.with_group(core.unlocked_selected_items())) do
      local take = r.GetActiveTake(item)
      local seconds = core.nudged_time(item_start(item), direction) - item_start(item)
      if take and r.TakeIsMIDI(take) then
        local pool = pool_of(item, take)
        if not done[pool] then
          done[pool] = true
          changed = rotate_midi(item, take, seconds) or changed
        end
      elseif take then
        local reason = why_not_rotate(item, take)
        refused = refused or reason
        if not reason then
          changed = rotate_audio(item, take, seconds) or changed
        end
      end
    end
    core.select_only_items(selection)
    return changed
  end)
  if refused then
    show_hint(refused .. " cannot rotate. Bounce it in place first")
  end
end
