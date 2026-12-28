-- Hidden notes of a looped MIDI region.
--
-- A MIDI region can show only a part of its notes: it was shortened, or its left edge was moved.
-- When it is looped with L, Logic repeats what is seen, REAPER repeats everything that is in it.
-- So the hidden notes are taken out while the region is looped, and wait in the region itself
-- (P_EXT:reapertino_loop_notes). When the loop is switched off they come back.
--
-- Used by L.toggle_loop (reapertino_core.lua), by the inspector and by reapertino_pattern.lua.
local r = reaper
dofile(debug.getinfo(1, "S").source:match("^@(.*[/\\])") .. "reapertino_compat.lua")
local LoopNotes = {}

local HIDDEN_NOTES_KEY = "P_EXT:reapertino_loop_notes"
-- bytes of MIDI; a larger region is looped as REAPER does it
local MAX_MIDI_SIZE = 3000000
-- an empty MIDI source: only its end mark
local MIN_MIDI_SIZE = 12

-- "Convert active take MIDI to in-project MIDI source data"
local ACTION_MIDI_TO_IN_PROJECT = 40684
-- "Item: Remove active take from MIDI source data pool (unpool)"
local ACTION_UNPOOL_MIDI = 41613

local STATUS_NOTE_OFF, STATUS_NOTE_ON = 8, 9

-- ---------------- Base64, without the "=" at the end ----------------

local BASE64_DIGITS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"

local function encode_base64(bytes)
  local digits = {}
  for i = 1, #bytes, 3 do
    local byte1, byte2, byte3 = bytes:byte(i, i + 2)
    local value = byte1 << 16 | (byte2 or 0) << 8 | (byte3 or 0)
    local last_digit = 1
    if byte3 then
      last_digit = 3
    elseif byte2 then
      last_digit = 2
    end
    for k = 0, last_digit do
      local digit = value >> (18 - 6 * k) & 63
      digits[#digits + 1] = BASE64_DIGITS:sub(digit + 1, digit + 1)
    end
  end
  return table.concat(digits)
end

local function decode_base64(text)
  local value_of = {}
  for i = 1, 64 do
    value_of[BASE64_DIGITS:byte(i)] = i - 1
  end
  local parts = {}
  for i = 1, #text, 4 do
    local value, digit_count = 0, math.min(4, #text - i + 1)
    for k = 0, 3 do
      local digit = k < digit_count and value_of[text:byte(i + k)] or 0
      value = value << 6 | digit
    end
    local three_bytes = string.char(value >> 16 & 255, value >> 8 & 255, value & 255)
    parts[#parts + 1] = three_bytes:sub(1, digit_count - 1)
  end
  return table.concat(parts)
end

-- ---------------- MIDI events ----------------
-- REAPER hands out all events of a take as one string: for each event the distance to the one
-- before in ticks, a byte with flags (selected, muted, curve) and the message.

-- Returns a list of events {at = place in ticks, flags, message}. Notes also have note_on or
-- note_off = true and partner, the event at their other end. The last event marks the end of the
-- source.
local function read_events(buffer)
  local events, offset, at = {}, 1, 0
  -- the notes that have begun and not ended yet, by channel and pitch
  local sounding = {}
  while offset <= #buffer do
    local distance, flags, message
    distance, flags, message, offset = string.unpack("<i4Bs4", buffer, offset)
    at = at + distance
    local event = { at = at, flags = flags, message = message }
    events[#events + 1] = event

    local status_byte = #message == 3 and message:byte(1) or 0
    local status, channel = status_byte >> 4, status_byte & 15
    local note = channel << 8 | (message:byte(2) or 0)
    if status == STATUS_NOTE_ON and message:byte(3) > 0 then
      event.note_on = true
      sounding[note] = sounding[note] or {}
      table.insert(sounding[note], event)
    elseif status == STATUS_NOTE_OFF or status == STATUS_NOTE_ON then
      event.note_off = true
      local start = sounding[note] and table.remove(sounding[note], 1)
      if start then
        start.partner = event
        event.partner = start
      end
    end
  end
  return events
end

local function pack_event(event, previous_at)
  return string.pack("<i4Bs4", event.at - previous_at, event.flags, event.message)
end

-- The opposite of read_events. The events may come in any order, end_mark is the last one.
local function write_events(events, end_mark)
  for i, event in ipairs(events) do
    event.order = i
  end
  -- at the same place the ends of notes go first
  table.sort(events, function(a, b)
    if a.at ~= b.at then
      return a.at < b.at
    end
    local a_ends, b_ends = a.note_off or false, b.note_off or false
    if a_ends ~= b_ends then
      return a_ends
    end
    return a.order < b.order
  end)
  local parts, at = {}, 0
  for _, event in ipairs(events) do
    parts[#parts + 1] = pack_event(event, at)
    at = event.at
  end
  end_mark.at = math.max(at, end_mark.at)
  parts[#parts + 1] = pack_event(end_mark, at)
  return table.concat(parts)
end

-- The end of a note that is cut to the range. A note without an end gets one.
local function note_end_inside(note, range_start, range_end)
  local partner = note.partner
  if partner then
    return {
      at = math.min(partner.at, range_end) - range_start,
      flags = partner.flags,
      message = partner.message,
      note_off = true,
    }
  end
  local channel, pitch = note.message:byte(1) & 15, note.message:sub(2, 2)
  return {
    at = range_end - range_start,
    flags = note.flags,
    message = string.char(STATUS_NOTE_OFF << 4 | channel) .. pitch .. "\0",
    note_off = true,
  }
end

-- What begins inside the range, with places counted from its start. Notes end at the end of the
-- range at the latest.
local function events_inside(buffer, range_start, range_end)
  local events, inside = read_events(buffer), {}
  local end_mark = table.remove(events)
  for _, event in ipairs(events) do
    local begins_inside = event.at >= range_start and event.at < range_end
    -- the end of a note comes with its beginning
    if begins_inside and not event.note_off then
      inside[#inside + 1] = {
        at = event.at - range_start,
        flags = event.flags,
        message = event.message,
        note_on = event.note_on,
      }
      if event.note_on then
        inside[#inside + 1] = note_end_inside(event, range_start, range_end)
      end
    end
  end
  return write_events(inside, {
    at = range_end - range_start,
    flags = end_mark.flags,
    message = end_mark.message,
  })
end

-- ---------------- The region ----------------

local function root_source(take)
  local source = r.GetMediaItemTake_Source(take)
  while source and r.GetMediaSourceParent(source) do
    source = r.GetMediaSourceParent(source)
  end
  return source
end

-- the part of the notes that the region shows, in ticks
local function visible_range(item, take)
  local position = r.GetMediaItemInfo_Value(item, "D_POSITION")
  local length = r.GetMediaItemInfo_Value(item, "D_LENGTH")
  local range_start = r.MIDI_GetPPQPosFromProjTime(take, position)
  local range_end = r.MIDI_GetPPQPosFromProjTime(take, position + length)
  return math.floor(range_start + 0.5), math.floor(range_end + 0.5)
end

-- false when everything is seen, or when the region shows more than its notes: it repeats already
local function has_hidden_notes(buffer, range_start, range_end)
  local events = read_events(buffer)
  local source_end = events[#events].at
  if range_start < 0 or range_end > source_end + 1 then
    return false
  end
  return not (range_start == 0 and range_end >= source_end - 1)
end

-- Before the region is looped: only what it shows is left in it. It has to be the only selected
-- region. Returns the take, its pointer may be a new one.
function LoopNotes.cut(item, take)
  local ok, buffer = r.MIDI_GetAllEvts(take)
  if not ok or #buffer < MIN_MIDI_SIZE or #buffer > MAX_MIDI_SIZE then
    return take
  end
  if not has_hidden_notes(buffer, visible_range(item, take)) then
    return take
  end

  -- The region gets notes of its own: those of a .mid file and of other aliases stay as they are
  local source = root_source(take)
  if source and r.GetMediaSourceFileName(source) ~= "" then
    r.Main_OnCommand(ACTION_MIDI_TO_IN_PROJECT, 0)
  else
    r.Main_OnCommand(ACTION_UNPOOL_MIDI, 0)
  end
  take = r.GetActiveTake(item)
  buffer = select(2, r.MIDI_GetAllEvts(take))
  local range_start, range_end = visible_range(item, take)
  local start_offset = r.GetMediaItemTakeInfo_Value(take, "D_STARTOFFS")

  r.MIDI_SetAllEvts(take, events_inside(buffer, range_start, range_end))
  r.SetMediaItemTakeInfo_Value(take, "D_STARTOFFS", 0)
  local kept = string.format("%d %d %.14f ", range_start, range_end, start_offset)
    .. encode_base64(buffer)
  r.GetSetMediaItemInfo_String(item, HIDDEN_NOTES_KEY, kept, true)
  return take
end

-- The notes were edited while the region was looped: the notes before and behind the range come
-- from the old ones, those inside the range are the ones of now.
local function merge_edited(old_buffer, buffer_now, range_start, range_end)
  local merged = {}
  local old_events = read_events(old_buffer)
  local end_mark = table.remove(old_events)
  for _, event in ipairs(old_events) do
    -- the end of a note belongs to where the note begins
    local at = event.at
    if event.note_off and event.partner then
      at = event.partner.at
    end
    if at < range_start or at >= range_end then
      merged[#merged + 1] = event
    end
  end
  local events_now = read_events(buffer_now)
  table.remove(events_now) -- its end mark
  for _, event in ipairs(events_now) do
    event.at = event.at + range_start
    merged[#merged + 1] = event
  end
  return write_events(merged, end_mark)
end

-- The loop is off again: the hidden notes come back around what the region holds now.
function LoopNotes.restore(item)
  local _, kept = r.GetSetMediaItemInfo_String(item, HIDDEN_NOTES_KEY, "", false)
  if kept == "" then
    return
  end
  LoopNotes.forget(item)
  local range_start, range_end, start_offset, encoded = kept:match("^(%d+) (%d+) (%S+) (%S+)$")
  local take = r.GetActiveTake(item)
  if not range_start or not take or not r.TakeIsMIDI(take) then
    return
  end
  range_start, range_end = tonumber(range_start), tonumber(range_end)
  local ok, buffer_now = r.MIDI_GetAllEvts(take)
  if not ok then
    return
  end
  local buffer = decode_base64(encoded)
  if buffer_now ~= events_inside(buffer, range_start, range_end) then
    buffer = merge_edited(buffer, buffer_now, range_start, range_end)
  end
  r.MIDI_SetAllEvts(take, buffer)
  r.SetMediaItemTakeInfo_Value(take, "D_STARTOFFS", tonumber(start_offset))
end

function LoopNotes.forget(item)
  r.GetSetMediaItemInfo_String(item, HIDDEN_NOTES_KEY, "", true)
end

return LoopNotes
