-- Selects, moves and copies the notes of a take and changes their length, all in one go. Used by the
-- commands of the piano roll (reapertino_core_notes.lua). The List Editors and MIDI Transform write their notes with
-- reapertino_list_data_stream.lua: there a note ends where the next one of its pitch begins. A nudge
-- has to come back to where it was, so here it does not.
--
-- MIDI_SetNote does it one by one. With thousands of notes that takes many seconds, even when only
-- the selection changes. And between two notes of one pitch it takes the end of the wrong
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
-- score)}. A note without an end of its own has no `last`: it sounds up to the end of another one of
-- its pitch, or of the source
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
      local voice = sounding[channel << 7 | pitch] or {}
      local note = take_out_note_of_end(voice, is_selected)
      if note then
        note.to = tick
        note.last = event
      end
      for _, other in ipairs(voice) do
        other.foreign_end = other.foreign_end or tick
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
  local source_end = table.remove(events)
  for _, note in ipairs(notes) do
    note.to = note.to or note.foreign_end or source_end.tick
  end
  return { take = take, events = events, source_end = source_end, notes = notes }
end

-- ---------------- Changes: nothing is written before Places.write ----------------

function Places.select(note, is_selected)
  for _, event in ipairs({ note.first, note.last }) do
    event.flags = event.flags & ~SELECTED | (is_selected and SELECTED or 0)
  end
end

-- At one tick: the ends, what did not move, the starts. Then no note ends another one, and a
-- controller at the same place counts already
local ENDS, STARTS = 0, 2

local function add_event(places, tick, flags, message, order)
  local events = places.events
  local event =
    { tick = tick, flags = flags, message = message, index = #events + 1, order = order }
  events[#events + 1] = event
  return event
end

local function end_message(note)
  return string.char(NOTE_OFF | note.channel, note.pitch, 0)
end

-- Where a note goes
function Places.move(places, note, from, to)
  note.last = note.last or add_event(places, to, note.first.flags, end_message(note), ENDS)
  note.first.tick = from
  note.last.tick = to
  note.first.order = STARTS
  note.last.order = to > from and ENDS or STARTS
  for _, mark in ipairs(note.marks) do
    mark.tick = from
    mark.order = STARTS
  end
end

-- The same note once more, selected. What the score knows about it stays with the old one
function Places.add_copy(places, note, from, to)
  local flags = note.first.flags | SELECTED
  add_event(places, from, flags, note.first.message, STARTS)
  add_event(places, to, flags, end_message(note), to > from and ENDS or STARTS)
end

-- ---------------- Writing ----------------

-- Writes all events, each at its place
function Places.write(places)
  local events = places.events
  table.sort(events, function(a, b)
    if a.tick ~= b.tick then
      return a.tick < b.tick
    elseif a.order ~= b.order then
      return a.order < b.order
    end
    return a.index < b.index
  end)
  local source_end, last_event = places.source_end, events[#events]
  if last_event then
    -- notes behind the end make the source longer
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
