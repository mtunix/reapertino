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
local EventText = core.load_script("reapertino_event_text.lua")
local undo_step_keeping_marquee, show_hint = core.undo_step_keeping_marquee, core.show_hint

local ACTION_LOOP_SECTION = 40547

local LOOP_KEY = "P_EXT:reapertino_loop"

-- ---------------- MIDI ----------------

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
  local repeats = r.GetMediaItemInfo_Value(item, "B_LOOPSRC") > 0
    and last - first > end_mark.tick + 1
  if repeats then
    return 0, end_mark.tick, true
  end
  return math.floor(first + 0.5), math.floor(last + 0.5), false
end

local function rotate_midi(item, take, seconds)
  local events, end_mark = EventText.read(select(2, r.MIDI_GetAllEvts(take, "")))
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
    if event.kind ~= "note_end" and event.tick >= first and event.tick < last then
      local tick = first + (event.tick - first + shift) % length
      local note_end = event.partner
      if note_end then
        note_end.tick = note_end.tick + tick - event.tick
        -- a note that hangs over the end would make the loop longer
        if repeats then
          note_end.tick = math.min(note_end.tick, last)
        end
      end
      event.tick = tick
      moved = true
    end
  end
  if moved then
    r.MIDI_SetAllEvts(take, EventText.write(events, end_mark))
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
