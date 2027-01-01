-- The event text of a MIDI region: all its events as one string, as REAPER gives it
-- (MIDI_GetAllEvts) and takes it (MIDI_SetAllEvts). Only this file knows its format, and
-- reapertino_pattern_region.lua, which writes its many notes itself to be fast. Text goes in and comes
-- out, nothing here asks REAPER.
--
-- In the text each event has the distance to the one before in ticks, a byte with flags and the
-- message. Here an event is a table:
--   tick       its place in the source
--   flags      EventText.SELECTED and EventText.MUTED, the higher bits are the shape of a controller
--   message    its bytes
--   followers  nil, or what stands right behind it at the same tick: {{flags, message}, ...}
-- The last event of every text is the end mark: its tick is the length of the source.
--
-- Which end belongs to a note when several of one pitch sound is not the same for all: EventText.read
-- takes the first note for the first end. Who needs another rule goes through the text with
-- EventText.walk: reapertino_note_places.lua, reapertino_list_data_stream.lua,
-- reapertino_region_quantize.lua and reapertino_pattern_region.lua.
local byte, char, pack, unpack = string.byte, string.char, string.pack, string.unpack

local EventText = { SELECTED = 1, MUTED = 2 }

local FORMAT = "<i4Bs4"

-- ---------------- What an event is ----------------

local NOTE_OFF = 0x80
-- by the upper half of the first byte
local KIND_OF_STATUS = {
  [8] = "note_end",
  [9] = "note",
  [10] = "poly",
  [11] = "ctrl",
  [12] = "prog",
  [13] = "touch",
  [14] = "bend",
}
local SYSEX, TEXT = 0xF0, 0xFF
-- texts that REAPER writes for itself
local CURVE = "^\255\15CCBZ "
local NOTATION = "^\255\15NOTE (%d+) (%d+) "

-- What a message is, its channel (from 0), and for notes and their ends pitch and velocity:
--   "note", "note_end"   a note that begins with velocity 0 is an end
--   "ctrl", "bend", "prog", "touch", "poly", "sysex", "text"
--   "curve"              how the controller in front of it is bent
--   "notation"           what the score knows about a note at the same tick: its channel and pitch
--   nil                  something else
function EventText.kind(message)
  local status, data1, data2 = byte(message, 1, 3)
  if not status then
    return nil
  elseif status < SYSEX then
    local kind = KIND_OF_STATUS[status >> 4]
    if kind == "note" and data2 == 0 then
      kind = "note_end"
    end
    return kind, status & 15, data1, data2
  elseif status == SYSEX then
    return "sysex", 0
  elseif status == TEXT and data1 then
    if data1 > 0 and data1 < 15 then
      return "text", 0
    elseif message:find(CURVE) then
      return "curve"
    end
    local channel, pitch = message:match(NOTATION)
    if channel then
      return "notation", tonumber(channel), tonumber(pitch)
    end
  end
  return nil
end

function EventText.note_end(channel, pitch)
  return char(NOTE_OFF | channel, pitch, 0)
end

-- the message of a notation event, for a note that has another channel or pitch now
function EventText.notation_for(message, channel, pitch)
  return (message:gsub("^(\255\15NOTE )%d+ %d+", "%1" .. channel .. " " .. pitch, 1))
end

-- ---------------- Reading ----------------

-- for tick, flags, message, is_end_mark in EventText.walk(text) do
function EventText.walk(text)
  local tick, position, size = 0, 1, #text
  return function()
    if position > size then
      return nil
    end
    local distance, flags, message
    distance, flags, message, position = unpack(FORMAT, text, position)
    tick = tick + distance
    return tick, flags, message, position > size
  end
end

-- All events in their order, and the end mark. Each also has its kind, and a note and its end have
-- each other as partner: the note that began first ends first. A note or an end can be without one
function EventText.read(text)
  local events, end_mark = {}, nil
  local sounding = {} -- a list for each channel and pitch
  for tick, flags, message, is_end_mark in EventText.walk(text) do
    local kind, channel, pitch = EventText.kind(message)
    local event = { tick = tick, flags = flags, message = message, kind = kind }
    if is_end_mark then
      end_mark = event
    else
      events[#events + 1] = event
      if kind == "note" then
        local voice = channel << 7 | pitch
        sounding[voice] = sounding[voice] or {}
        table.insert(sounding[voice], event)
      elseif kind == "note_end" then
        local note = table.remove(sounding[channel << 7 | pitch] or {}, 1)
        if note then
          note.partner, event.partner = event, note
        end
      end
    end
  end
  return events, end_mark
end

-- ---------------- Writing ----------------

-- The text of events that are in their order already. An end mark that the events go beyond moves
-- behind the last one
function EventText.join(events, end_mark)
  local parts, tick = {}, 0
  for _, event in ipairs(events) do
    parts[#parts + 1] = pack(FORMAT, event.tick - tick, event.flags, event.message)
    tick = event.tick
    if event.followers then
      for _, follower in ipairs(event.followers) do
        parts[#parts + 1] = pack(FORMAT, 0, follower[1], follower[2])
      end
    end
  end
  if end_mark then
    local distance = math.max(0, end_mark.tick - tick)
    parts[#parts + 1] = pack(FORMAT, distance, end_mark.flags, end_mark.message)
  end
  return table.concat(parts)
end

-- The same for events in any order. At one tick the ends of notes go first, so that a note can begin
-- where one of its pitch ends; the others stay in the order of the list
function EventText.write(events, end_mark)
  local order, is_end, sorted = {}, {}, {}
  for i, event in ipairs(events) do
    order[event] = i
    is_end[event] = EventText.kind(event.message) == "note_end"
    sorted[i] = event
  end
  table.sort(sorted, function(a, b)
    if a.tick ~= b.tick then
      return a.tick < b.tick
    elseif is_end[a] ~= is_end[b] then
      return is_end[a]
    end
    return order[a] < order[b]
  end)
  return EventText.join(sorted, end_mark)
end

return EventText
