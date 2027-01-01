-- Selects, moves and copies the notes of a take and changes their length, all in one go. Used by the
-- commands of the piano roll (reapertino_core_notes.lua). The List Editors and MIDI Transform make
-- the text of their events with reapertino_list_data_stream.lua: there a note ends where the next one
-- of its pitch begins. A nudge has to come back to where it was, so here it does not. They only write
-- that text with this file (Places.write_text).
--
-- MIDI_SetNote does it one by one. With thousands of notes that takes many seconds, even when only
-- the selection changes. And between two notes of one pitch it takes the end of the wrong one as soon
-- as they lie over each other, also on the way: notes get another length, even those that nobody
-- moved. Here each note keeps its own end. When two notes of one pitch lie over each
-- other in the result, REAPER ends both at the first end; moved apart they are as before.
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
local EventText = dofile(HERE .. "reapertino_event_text.lua")

local Places = {}

local SELECTED, MUTED = EventText.SELECTED, EventText.MUTED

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
  local source_end
  local number = -1 -- of the event for MIDI_SetEvt, which does not count the curves of controllers
  for tick, flags, message, is_source_end in EventText.walk(text) do
    local kind, channel, pitch, velocity = EventText.kind(message)
    local event = { tick = tick, flags = flags, message = message, index = #events + 1, order = 1 }
    if kind ~= "curve" then
      number = number + 1
      event.number = number
    end
    if is_source_end then
      source_end = event
    else
      events[#events + 1] = event
    end
    local is_selected = flags & SELECTED ~= 0
    if kind == "note" then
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
    elseif kind == "note_end" then
      local voice = sounding[channel << 7 | pitch] or {}
      local note = take_out_note_of_end(voice, is_selected)
      if note then
        note.to = tick
        note.last = event
      end
      for _, other in ipairs(voice) do
        other.foreign_end = other.foreign_end or tick
      end
    elseif kind == "notation" then
      local note = notes[#notes]
      if note and note.from == tick and note.channel == channel and note.pitch == pitch then
        table.insert(note.marks, event)
      end
    end
  end
  for _, note in ipairs(notes) do
    note.to = note.to or note.foreign_end or source_end.tick
  end
  return {
    take = take,
    events = events,
    source_end = source_end,
    notes = notes,
    moved = {}, -- events, by Places.move
    copies = {}, -- {note, from, to}, by Places.add_copy
  }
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

local function move_event(places, event, tick, order)
  if event.tick ~= tick then
    event.tick = tick
    event.order = order
    table.insert(places.moved, event)
  end
end

local function end_message(note)
  return EventText.note_end(note.channel, note.pitch)
end

-- Where a note goes
function Places.move(places, note, from, to)
  if not note.last then
    note.last = add_event(places, to, note.first.flags, end_message(note), ENDS)
    places.has_new_ends = true
  end
  move_event(places, note.first, from, STARTS)
  move_event(places, note.last, to, to > from and ENDS or STARTS)
  for _, mark in ipairs(note.marks) do
    move_event(places, mark, from, STARTS)
  end
end

-- The same note once more, selected. What the score knows about it stays with the old one
function Places.add_copy(places, note, from, to)
  table.insert(places.copies, { note = note, from = from, to = to })
  local flags = note.first.flags | SELECTED
  add_event(places, from, flags, note.first.message, STARTS)
  add_event(places, to, flags, end_message(note), to > from and ENDS or STARTS)
end

-- ---------------- Writing ----------------

-- all regions with the same notes: the one of the take, and those that share them (pooled ones)
function Places.items_with_notes_of(take)
  local _, content = r.MIDI_GetHash(take, false, "")
  local items = {}
  for i = 0, r.CountMediaItems(0) - 1 do
    local item = r.GetMediaItem(0, i)
    for k = 0, r.CountTakes(item) - 1 do
      local other = r.GetTake(item, k)
      if
        other
        and r.TakeIsMIDI(other)
        and select(2, r.MIDI_GetHash(other, false, "")) == content
      then
        items[#items + 1] = item
        break
      end
    end
  end
  return items
end

-- After quantizing or legato REAPER remembers where the starts and ends were, for Unquantize. Only
-- the text of the region has that: one more number behind the event. Of regions that share their
-- notes only one has them in its text
local function has_quantized_notes(take)
  for _, item in ipairs(Places.items_with_notes_of(take)) do
    local _, text = r.GetItemStateChunk(item, "", false)
    if text:find("\n[eE]m? %d+ [89]%x %x+ %x+ %-?%d") then
      return true
    end
  end
  return false
end

-- Do some of these notes of one pitch and channel lie over each other? spans: {{voice, from, to}, ...}
local function any_overlap(spans)
  table.sort(spans, function(a, b)
    return a.from < b.from
  end)
  local sounds_until = {}
  for _, span in ipairs(spans) do
    if span.from < (sounds_until[span.voice] or 0) then
      return true
    end
    sounds_until[span.voice] = span.to
  end
  return false
end

-- Before or after the change. Then REAPER would take the end of the wrong note, see above
local function has_notes_over_others(places)
  local before, after = {}, {}
  local function add(spans, note, from, to)
    spans[#spans + 1] = { voice = note.channel << 7 | note.pitch, from = from, to = to }
  end
  for _, note in ipairs(places.notes) do
    add(before, note, note.from, note.to)
    add(after, note, note.first.tick, note.last and note.last.tick or note.to)
  end
  for _, copy in ipairs(places.copies) do
    add(after, copy.note, copy.from, copy.to)
  end
  return any_overlap(before) or any_overlap(after)
end

-- What to do for the selection: {{number of the note, is it selected}, ...}, and whether nothing has
-- to be selected before that
local function steps_of_selection(places)
  local wanted, changed = {}, {}
  local others = 0 -- selected events that are no notes
  for _, event in ipairs(places.events) do
    others = others + (event.flags & SELECTED)
  end
  for i, note in ipairs(places.notes) do
    local is_wanted = note.first.flags & SELECTED ~= 0
    others = others
      - (note.first.flags & SELECTED)
      - (note.last and note.last.flags & SELECTED or 0)
    if is_wanted then
      wanted[#wanted + 1] = { i - 1, true }
    end
    if is_wanted ~= note.selected then
      changed[#changed + 1] = { i - 1, is_wanted }
    end
  end
  if others == 0 and #wanted < #changed then
    return wanted, true
  end
  return changed, false
end

-- Slow, but what did not move can still be unquantized
local function write_one_by_one(places, selection, start_from_none)
  local take = places.take
  if start_from_none then
    r.MIDI_SelectAll(take, false)
  end
  for _, step in ipairs(selection) do
    r.MIDI_SetNote(take, step[1], step[2], nil, nil, nil, nil, nil, nil, true)
  end
  for _, event in ipairs(places.moved) do
    local is_selected, is_muted = event.flags & SELECTED ~= 0, event.flags & MUTED ~= 0
    r.MIDI_SetEvt(take, event.number, is_selected, is_muted, event.tick, event.message, true)
  end
  for _, copy in ipairs(places.copies) do
    local note = copy.note
    local channel, pitch, velocity = note.channel, note.pitch, note.velocity
    r.MIDI_InsertNote(take, true, note.muted, copy.from, copy.to, channel, pitch, velocity, true)
  end
  r.MIDI_Sort(take)
end

-- REAPER counts from the first event on to find each one. So the time goes with the number of
-- changes times the number of events; more than this takes a second
local MOST_ONE_BY_ONE = 4000000

-- The events of a text: {tick, flags, message}, and the curves of controllers, which MIDI_SetEvt does
-- not count, one text for each place between two events
local function events_of_text(text)
  local events, curves = {}, {}
  for tick, flags, message in EventText.walk(text) do
    if EventText.kind(message) == "curve" then
      curves[#events] = (curves[#events] or "") .. message
    else
      events[#events + 1] = { tick = tick, flags = flags, message = message }
    end
  end
  return events, curves
end

-- The events that are different in the new text: {{number for MIDI_SetEvt, new event, does it stay at
-- its tick}, ...}. nil when there are more or fewer, or other curves
local function different_events(old_text, new_text)
  local old, old_curves = events_of_text(old_text)
  local new, new_curves = events_of_text(new_text)
  if #old ~= #new then
    return
  end
  local different = {}
  for i, event in ipairs(new) do
    local before = old[i]
    if old_curves[i] ~= new_curves[i] then
      return
    end
    local stays = event.tick == before.tick
    if not stays or event.flags ~= before.flags or event.message ~= before.message then
      different[#different + 1] = { i - 1, event, stays }
    end
  end
  return different, #new
end

-- Like MIDI_SetAllEvts. But when only some events are different, only these are written in a region
-- with quantized notes, so that Unquantize still works
function Places.write_text(take, text)
  local _, old_text = r.MIDI_GetAllEvts(take, "")
  local different, count = different_events(old_text, text)
  if different and #different * count <= MOST_ONE_BY_ONE and has_quantized_notes(take) then
    for _, change in ipairs(different) do
      local number, event, stays = change[1], change[2], change[3]
      local is_selected, is_muted = event.flags & SELECTED ~= 0, event.flags & MUTED ~= 0
      -- with a tick REAPER forgets the old place, also when it is the same tick
      local tick = not stays and event.tick or nil
      r.MIDI_SetEvt(take, number, is_selected, is_muted, tick, event.message, true)
    end
    if select(2, r.MIDI_GetAllEvts(take, "")) == text then
      return true
    end
  end
  return r.MIDI_SetAllEvts(take, text)
end

-- Writes all events, each at its place
function Places.write(places)
  local selection, start_from_none = steps_of_selection(places)
  local changes = #selection + #places.moved + #places.copies
  if
    changes * #places.events <= MOST_ONE_BY_ONE
    and not places.has_new_ends
    and has_quantized_notes(places.take)
    and not has_notes_over_others(places)
  then
    write_one_by_one(places, selection, start_from_none)
    return
  end
  local events = places.events
  table.sort(events, function(a, b)
    if a.tick ~= b.tick then
      return a.tick < b.tick
    elseif a.order ~= b.order then
      return a.order < b.order
    end
    return a.index < b.index
  end)
  -- notes behind the end make the source longer
  r.MIDI_SetAllEvts(places.take, EventText.join(events, places.source_end))
end

return Places
