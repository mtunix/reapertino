-- Moves the notes of a take and changes their length, all in one go. Used by the commands of the
-- piano roll (reapertino_core_notes.lua). The List Editors and MIDI Transform write their notes with
-- reapertino_list_data_stream.lua: there a note ends where the next one of its pitch begins. A nudge
-- has to come back to where it was, so here it does not.
--
-- MIDI_SetNote does it one by one, and between two notes of one pitch it takes the end of the wrong
-- one as soon as they lie over each other, also on the way: notes get another length, even those
-- that nobody moved. Here each note keeps its own end. When two notes of one pitch lie over each
-- other in the result, REAPER ends both at the first end; moved apart they are as before.
local r = reaper

local Places = {}

-- an event in the text of MIDI_GetAllEvts: ticks since the event before, flags, message
local EVENT_FORMAT = "<i4Bs4"
local SELECTED, MUTED = 1, 2 -- bits of the flags
local NOTE_ON, NOTE_OFF = 0x90, 0x80
-- what the score knows about the note at the same place
local NOTATION = "^\255\15NOTE (%d+) (%d+)"

-- The end that belongs to a note: the first one of its channel and pitch. When notes lie over each
-- other, the first one that is selected like the note itself
local function take_out_note_of_end(sounding, is_selected)
  for i, note in ipairs(sounding) do
    if note.selected == is_selected then
      return table.remove(sounding, i)
    end
  end
  return table.remove(sounding, 1)
end

-- All events of a take, and its notes in their order: {from, to (both in ppq), selected, muted,
-- channel, pitch, velocity, first, last (the events of its start and end), marks (those of the
-- score)}. A note without an end has no `to` and cannot be moved
function Places.read(take)
  local _, text = r.MIDI_GetAllEvts(take, "")
  local events, notes = {}, {}
  local sounding = {} -- a list for each channel and pitch
  local tick, position = 0, 1
  while position <= #text do
    local distance, flags, message
    distance, flags, message, position = string.unpack(EVENT_FORMAT, text, position)
    tick = tick + distance
    local event = { tick = tick, flags = flags, message = message, index = #events + 1, order = 1 }
    events[#events + 1] = event
    local status, pitch, velocity = message:byte(1, 3)
    local kind, channel = (status or 0) & 0xF0, (status or 0) & 0x0F
    local is_selected = flags & SELECTED ~= 0
    if kind == NOTE_ON and velocity > 0 then
      local note = {
        from = tick,
        selected = is_selected,
        muted = flags & MUTED ~= 0,
        channel = channel,
        pitch = pitch,
        velocity = velocity,
        first = event,
        marks = {},
      }
      notes[#notes + 1] = note
      local voice = channel << 7 | pitch
      sounding[voice] = sounding[voice] or {}
      table.insert(sounding[voice], note)
    elseif kind == NOTE_ON or kind == NOTE_OFF then
      local note = take_out_note_of_end(sounding[channel << 7 | pitch] or {}, is_selected)
      if note then
        note.to = tick
        note.last = event
      end
    else
      local mark_channel, mark_pitch = message:match(NOTATION)
      local note = notes[#notes]
      if
        note
        and note.from == tick
        and note.channel == tonumber(mark_channel)
        and note.pitch == tonumber(mark_pitch)
      then
        table.insert(note.marks, event)
      end
    end
  end
  return { take = take, events = events, notes = notes }
end

-- Where a note goes. Nothing is written yet
function Places.move(note, from, to)
  if not note.last then
    return
  end
  note.first.tick = from
  note.last.tick = to
  -- at one tick: the ends, what did not move, the starts. Then no note ends another one, and a
  -- controller at the same place counts already
  local BEHIND_THE_OTHERS = 2
  note.first.order = BEHIND_THE_OTHERS
  note.last.order = to > from and 0 or BEHIND_THE_OTHERS
  for _, mark in ipairs(note.marks) do
    mark.tick = from
    mark.order = BEHIND_THE_OTHERS
  end
end

-- Writes all events, with the moved ones at their new place
function Places.write(places)
  local events = places.events
  -- the last event is the end of the source: notes behind it make the source longer
  local source_end = table.remove(events)
  table.sort(events, function(a, b)
    if a.tick ~= b.tick then
      return a.tick < b.tick
    elseif a.order ~= b.order then
      return a.order < b.order
    end
    return a.index < b.index
  end)
  local last_event = events[#events]
  if last_event then
    source_end.tick = math.max(source_end.tick, last_event.tick)
  end
  events[#events + 1] = source_end
  local parts, tick = {}, 0
  for i, event in ipairs(events) do
    parts[i] = string.pack(EVENT_FORMAT, event.tick - tick, event.flags, event.message)
    tick = event.tick
  end
  r.MIDI_SetAllEvts(places.take, table.concat(parts))
end

return Places
