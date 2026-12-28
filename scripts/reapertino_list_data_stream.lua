-- The byte stream of a MIDI take (MIDI_GetAllEvts), taken apart into rows for the event list and
-- put together again after an edit. A part of reapertino_list_data.lua. Nothing here asks REAPER:
-- text goes in, text comes out.
--
-- Why a stream: only what is edited moves, all other events keep their bytes and their order.
-- Moving notes one by one (MIDI_SetNote) mixes up notes of the same pitch.
--
-- REAPER ends all sounding notes of a pitch at the first note end, so an edited note ends where the
-- next one of its pitch begins.
--
-- A row (a line of the event list):
--   k            kind: "note", "ctrl", "bend", "prog", "touch", "poly", "sysex" or "text"
--   t            its tick in the source
--   c            channel, from 0
--   f            flags: 1 selected, 2 muted, the higher bits are the curve of a controller
--   m            the message, as bytes
--   b            notes: the tick of the end
--   end_message  notes: the message of the end
--   lost_end     notes: true when the stream has no end of its own for this note
--   notation     notes: list of {flags, message}, what the score editor keeps about it
--   curve        other rows: the event behind a controller that bends its curve, as bytes
--   new          true for a row that is not in the take yet; order: its rank among other new rows
--
-- An edit of a row is a table with the fields that become different: t, b, c, f as above, m (only
-- SysEx and text), data1 and data2 (second and third byte), or del = true to take the row out.
local byte, char, pack, unpack = string.byte, string.char, string.pack, string.unpack
local max, min = math.max, math.min
local Stream = {}

-- an event in the stream: ticks since the event before, flags, message with its length in front
local EVENT_FORMAT = "<i4Bs4"
-- the first bytes of what REAPER writes for the curve of a controller and for the notation of a
-- note
local CURVE_EVENT = "^\255?\15?CCBZ "
local NOTATION_EVENT = "^\255\15NOTE (%d+) (%d+) "
local NOTATION_TARGET = "^(\255\15NOTE )%d+ %d+"

local NO_EDIT = {}

-- ---------------- Taking apart ----------------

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

-- The kind of a message and its channel. nil for what is no row of its own.
local function kind_of(message)
  local status, data1, data2 = byte(message, 1, 3)
  if not status then
    return
  elseif status < 240 then
    local kind = KIND_OF_STATUS[status >> 4]
    -- a note with velocity 0 is a note end
    if kind == "note" and data2 == 0 then
      kind = "note_end"
    end
    return kind, status & 15
  elseif status == 240 then
    return "sysex", 0
  elseif status == 255 and data1 and data1 > 0 and data1 < 15 then
    return "text", 0
  end
end

local function voice_of(channel, pitch)
  return channel << 7 | pitch
end

-- A note end belongs to all notes of its pitch that sound.
local function end_notes(event, sounding)
  local status, pitch = byte(event.message, 1, 2)
  local voice = voice_of(status & 15, pitch)
  local notes = sounding[voice]
  if not notes then
    event.orphan = true
    return
  end
  event.is_note_end = true
  event.row = notes[1]
  for i, note in ipairs(notes) do
    note.b = event.tick
    note.end_message = event.message
    if i > 1 then
      note.lost_end = true
    end
  end
  sounding[voice] = nil
end

-- The note that a notation event speaks of: one of the last rows, at the same tick.
local function note_of_notation(event, rows)
  local channel, pitch = event.message:match(NOTATION_EVENT)
  if not channel then
    return
  end
  channel, pitch = tonumber(channel), tonumber(pitch)
  for i = #rows, 1, -1 do
    local row = rows[i]
    if row.t ~= event.tick then
      return
    end
    if row.k == "note" and row.c == channel and byte(row.m, 2) == pitch then
      return row
    end
  end
end

-- An event that is no row: it may belong to one, then it goes along with it.
local function attach(event, rows, last_row)
  local bends_curve = event.message:find(CURVE_EVENT)
    and last_row
    and last_row.t == event.tick
    and last_row.k ~= "note"
  if bends_curve then
    last_row.curve = (last_row.curve or "") .. pack(EVENT_FORMAT, 0, event.flags, event.message)
    event.belongs_to = last_row
    return
  end
  local note = note_of_notation(event, rows)
  if note then
    note.notation = note.notation or {}
    table.insert(note.notation, { event.flags, event.message })
    event.belongs_to = note
  end
end

-- Notes that still sound at the end of the stream end there.
local function end_unfinished_notes(sounding, end_mark)
  for _, notes in pairs(sounding) do
    for _, note in ipairs(notes) do
      note.b = end_mark and end_mark.tick or note.t + 1
      note.end_message = char(0x80 | note.c, byte(note.m, 2), 0)
      note.lost_end = true
    end
  end
end

-- Returns all events of the stream, the rows among them, and the last event, which marks the end of
-- the source. An event: {tick, flags, message}, and one of
--   row (a note end has the row of its note and is_note_end = true),
--   belongs_to (curve or notation of that row),
--   orphan = true (a note end without a note).
function Stream.parse(text)
  local events, rows = {}, {}
  local sounding = {} -- notes that have not ended yet, a list for each channel and pitch
  local last_row
  local tick, position = 0, 1
  while position <= #text do
    local distance, flags, message, next_position = unpack(EVENT_FORMAT, text, position)
    position = next_position
    tick = tick + distance
    local event = { tick = tick, flags = flags, message = message }
    local kind, channel = kind_of(message)
    if kind == "note_end" then
      end_notes(event, sounding)
    elseif kind then
      local row = { k = kind, t = tick, c = channel, f = flags, m = message }
      rows[#rows + 1] = row
      event.row = row
      last_row = row
      if kind == "note" then
        local voice = voice_of(channel, byte(message, 2))
        sounding[voice] = sounding[voice] or {}
        table.insert(sounding[voice], row)
      end
    else
      attach(event, rows, last_row)
    end
    events[#events + 1] = event
  end
  local end_mark = table.remove(events)
  if end_mark and rows[#rows] and end_mark.row == rows[#rows] then
    rows[#rows] = nil
  end
  end_unfinished_notes(sounding, end_mark)
  return events, rows, end_mark
end

-- ---------------- Writing events ----------------

-- Collects events and writes them with their distances.
local function new_writer()
  return { parts = {}, tick = 0 }
end

-- tail: more events in the format of the stream, at the same tick
local function write_event(writer, tick, flags, message, tail)
  local text = pack(EVENT_FORMAT, tick - writer.tick, flags, message)
  writer.parts[#writer.parts + 1] = text .. (tail or "")
  writer.tick = tick
end

local function finish_stream(writer, end_mark)
  if end_mark then
    local distance = max(0, end_mark.tick - writer.tick)
    writer.parts[#writer.parts + 1] = pack(EVENT_FORMAT, distance, end_mark.flags, end_mark.message)
  end
  return table.concat(writer.parts)
end

-- The stream after a change of flags only: it keeps its length, no sorting, no new order.
function Stream.with_flags_of_rows(events, end_mark)
  local writer = new_writer()
  for _, event in ipairs(events) do
    if event.row then
      event.flags = event.row.f
    end
    write_event(writer, event.tick, event.flags, event.message)
  end
  return finish_stream(writer, end_mark)
end

-- ---------------- Messages after an edit ----------------

local function channel_of(row, edit)
  return edit.c or row.c
end

local function data1_of(row, edit)
  return edit.data1 or byte(row.m, 2)
end

-- The message of a row with its edit.
function Stream.message(row, edit)
  if row.k == "sysex" or row.k == "text" then
    return edit.m or row.m
  end
  local status, data1, data2 = byte(row.m, 1, 3)
  status = status & 0xF0 | channel_of(row, edit)
  data1 = edit.data1 or data1
  if row.k == "prog" or row.k == "touch" then
    return char(status, data1)
  end
  return char(status, data1, edit.data2 or data2)
end

local function end_message(row, edit)
  local status, _, velocity = byte(row.end_message, 1, 3)
  return char(status & 0xF0 | channel_of(row, edit), data1_of(row, edit), velocity or 0)
end

-- A notation event names channel and pitch of its note.
local function notation_message(message, row, edit)
  local target = channel_of(row, edit) .. " " .. data1_of(row, edit)
  return (message:gsub(NOTATION_TARGET, "%1" .. target, 1))
end

-- What follows a row wherever it goes: notation and curve.
local function tail_of(row, edit)
  local tail = ""
  for _, notation in ipairs(row.notation or {}) do
    local flags, message = notation[1], notation[2]
    tail = tail .. pack(EVENT_FORMAT, 0, flags, notation_message(message, row, edit))
  end
  return tail .. (row.curve or "")
end

-- ---------------- Notes of one pitch ----------------

local function voice_after(row, edit)
  return voice_of(channel_of(row, edit), data1_of(row, edit))
end

-- The notes of every channel and pitch that an edit touches, as they are after it, in the order of
-- their beginning.
local function touched_voices(rows, edits)
  local voices = {}
  for row, edit in pairs(edits) do
    if row.k == "note" and not edit.del then
      voices[voice_after(row, edit)] = {}
    end
  end
  local function add(row)
    if row.k ~= "note" then
      return
    end
    local edit = edits[row]
    local notes = voices[voice_after(row, edit or NO_EDIT)]
    if notes and not (edit and edit.del) then
      notes[#notes + 1] = {
        row = row,
        edit = edit,
        start = edit and edit.t or row.t,
        finish = edit and edit.b or row.b,
        order = #notes,
      }
    end
  end
  for _, row in ipairs(rows) do
    add(row)
  end
  for row in pairs(edits) do
    if row.new then
      add(row)
    end
  end
  for _, notes in pairs(voices) do
    table.sort(notes, function(x, y)
      if x.start ~= y.start then
        return x.start < y.start
      end
      return x.order < y.order
    end)
  end
  return voices
end

-- Did the first note already reach into the second one before the edit?
local function overlapped_before(first, second)
  local a, b = first.row, second.row
  return not a.new
    and not b.new
    and voice_after(a, NO_EDIT) == voice_after(b, NO_EDIT)
    and a.t < b.t
    and a.b > b.t
end

local function shorten_overlaps(notes)
  for i, note in ipairs(notes) do
    local j = i + 1
    while notes[j] and notes[j].start < note.finish do
      local later = notes[j]
      if note.edit or later.edit then
        -- they lay over each other before: as REAPER reads that, both end together
        if note.start == later.start or overlapped_before(note, later) then
          local finish = min(note.finish, later.finish)
          note.finish, later.finish = finish, finish
        else
          note.finish = later.start
        end
      end
      j = j + 1
    end
  end
end

-- Notes of one pitch must not overlap. Puts the new ends into the edits, also of a note that was
-- not edited but lies under an edited one.
local function untangle(rows, edits)
  for _, notes in pairs(touched_voices(rows, edits)) do
    shorten_overlaps(notes)
    for _, note in ipairs(notes) do
      local row = note.row
      local edit = edits[row]
      local finish = edit and edit.b or row.b
      if note.finish ~= finish then
        edits[row] = edit or {}
        edits[row].b = note.finish
      end
    end
  end
end

-- ---------------- The order at one tick ----------------
-- To write an edited stream every event becomes a "piece": {tick, class, rank, flags, message,
-- tail, row, edit, old_index (its number in the old stream), number (only pieces at a new tick)}.
-- At one tick the classes follow each other, inside of a class the ranks.
local NOTE_ENDS, OTHERS, NOTES = 1, 2, 3

local BANK_COARSE, BANK_FINE = 0, 32
-- controllers that select a parameter and set it (RPN, NRPN)
local PARAMETER_CONTROLLERS = {
  [6] = true,
  [38] = true,
  [96] = true,
  [97] = true,
  [98] = true,
  [99] = true,
  [100] = true,
  [101] = true,
}

local function is_bank(row, controller)
  return row.k == "ctrl" and (controller == BANK_COARSE or controller == BANK_FINE)
end

-- Notes and their ends: by pitch, then by channel.
local function note_rank(row, edit)
  return data1_of(row, edit) << 4 | channel_of(row, edit)
end

-- The others: bank, program, texts, then controllers by their number, bends and pressure. What
-- selects a parameter and sets it always comes last.
local function other_rank(row, data1)
  if row.k == "ctrl" then
    if data1 == BANK_COARSE then
      return 0
    elseif data1 == BANK_FINE then
      return 1
    elseif PARAMETER_CONTROLLERS[data1] then
      return 400
    end
    return 10 + data1
  elseif row.k == "prog" then
    return 2
  elseif row.k == "sysex" or row.k == "text" then
    return 3
  elseif row.k == "bend" then
    return 200
  end
  return 201 + data1
end

local function class_and_rank(row, edit)
  if row.k == "note" then
    return NOTES, note_rank(row, edit)
  end
  return OTHERS, other_rank(row, data1_of(row, edit) or 0)
end

-- Events that only mean something in their order form a chain: those of one chain never overtake
-- each other when they come to one tick. Returns its name, nil for notes and what is no row.
local function chain_of(piece)
  local row, edit = piece.row, piece.edit or NO_EDIT
  if not row or row.k == "note" then
    return
  end
  local channel, data1 = channel_of(row, edit), data1_of(row, edit) or 0
  if row.k == "prog" or is_bank(row, data1) then
    return "bank" .. channel
  elseif row.k ~= "ctrl" then
    return row.k .. channel .. ":"
  elseif PARAMETER_CONTROLLERS[data1] then
    return "param" .. channel
  end
  return "ctrl" .. channel .. ":" .. data1
end

-- A bank counts for the program after it, so it goes in front of one that was there, the coarse
-- half in front of a lone fine one.
local function rank_in_chain(piece)
  local row = piece.row
  if row.k == "prog" then
    return 2
  elseif row.k == "ctrl" and data1_of(row, piece.edit or NO_EDIT) == BANK_FINE then
    return 1
  end
  return 0
end

-- The place of a piece among the others of its chain: the last one it has to follow, else the first
-- one it has to precede.
local function neighbours_in_chain(group, piece, chain)
  local rank = rank_in_chain(piece)
  local members, has_same_rank = {}, false
  for i, other in ipairs(group) do
    if other.class == OTHERS and chain_of(other) == chain then
      members[#members + 1] = i
      if rank_in_chain(other) == rank then
        has_same_rank = true
      end
    end
  end
  local before, behind
  for _, i in ipairs(members) do
    local other = group[i]
    local other_rank_here = rank_in_chain(other)
    -- a whole bank onto another one stays together
    if has_same_rank and rank < 2 and other_rank_here < 2 then
      other_rank_here = rank
    end
    local follows = other.number
      or other_rank_here < rank
      or other_rank_here == rank and other.old_index <= piece.old_index
    if follows then
      before = i
    elseif not behind then
      behind = i
    end
  end
  return before, behind
end

-- The place by class and rank: behind all pieces that came here before, in front of the first old
-- one with a higher rank.
local function place_by_rank(group, piece)
  for i, other in ipairs(group) do
    local is_old = not other.number
    if
      other.class > piece.class
      or is_old and other.class == piece.class and other.rank > piece.rank
    then
      return i
    end
  end
  return #group + 1
end

local function insert_into_group(group, piece)
  local place = place_by_rank(group, piece)
  local chain = chain_of(piece)
  if chain then
    local before, behind = neighbours_in_chain(group, piece, chain)
    if before then
      place = before + 1
      -- its curve stays with it
      while group[place] and group[place].is_attached do
        place = place + 1
      end
    elseif behind then
      place = behind
    end
  end
  table.insert(group, place, piece)
end

-- ---------------- Putting together ----------------

-- The old stream as pieces. kept: those that stay at their tick, in their order. moved: the others.
local function sort_events(events, edits)
  local kept, moved = {}, {}
  for index, event in ipairs(events) do
    local row = event.row or event.belongs_to
    local edit = row and edits[row]
    local piece = {
      tick = event.tick,
      flags = event.flags,
      message = event.message,
      old_index = index,
    }
    local list = kept
    if event.orphan or edit and edit.del then
      -- an end without a beginning could cut a note that comes here
      list = nil
    elseif event.belongs_to then
      -- with a new tick it goes along as the tail of its row
      if edit and edit.t then
        list = nil
      elseif edit and row.notation then
        piece.message = notation_message(event.message, row, edit)
      end
      piece.class, piece.rank = OTHERS, 0
      piece.is_attached = true
    elseif event.is_note_end then
      piece.class, piece.rank = NOTE_ENDS, note_rank(row, edit or NO_EDIT)
      piece.flags = edit and edit.f or row.f
      if edit then
        piece.message = end_message(row, edit)
        if edit.b and edit.b ~= row.b then
          piece.tick = edit.b
          list = moved
        end
      end
    elseif not row then
      piece.class, piece.rank = OTHERS, 3
    else
      piece.row, piece.edit = row, edit
      piece.class, piece.rank = class_and_rank(row, edit or NO_EDIT)
      if edit then
        piece.flags = edit.f or row.f
        piece.message = Stream.message(row, edit)
        if edit.t and edit.t ~= row.t then
          piece.tick = edit.t
          piece.tail = tail_of(row, edit)
          list = moved
        end
      end
    end
    if list then
      list[#list + 1] = piece
    end
  end
  return kept, moved
end

local function end_piece(row, edit)
  return {
    tick = edit.b or row.b,
    class = NOTE_ENDS,
    rank = note_rank(row, edit),
    flags = edit.f or row.f,
    message = end_message(row, edit),
    old_index = math.huge,
  }
end

-- Notes without an end of their own get one.
local function add_lost_ends(moved, rows, edits)
  for _, row in ipairs(rows) do
    local edit = edits[row] or NO_EDIT
    if row.lost_end and not edit.del then
      moved[#moved + 1] = end_piece(row, edit)
    end
  end
end

local function add_new_rows(moved, edits)
  local added = {}
  for row, edit in pairs(edits) do
    if row.new and not edit.del then
      added[#added + 1] = row
    end
  end
  table.sort(added, function(a, b)
    return (a.order or 0) < (b.order or 0)
  end)
  for _, row in ipairs(added) do
    local class, rank = class_and_rank(row, NO_EDIT)
    moved[#moved + 1] = {
      tick = row.t,
      class = class,
      rank = rank,
      flags = row.f,
      message = row.m,
      tail = tail_of(row, NO_EDIT),
      row = row,
      old_index = math.huge,
    }
    if row.k == "note" then
      -- of the edit only the end counts: another note may have shortened this one
      moved[#moved + 1] = end_piece(row, { b = edits[row].b })
    end
  end
end

local function sort_moved(moved)
  for i, piece in ipairs(moved) do
    piece.number = i
  end
  table.sort(moved, function(x, y)
    if x.tick ~= y.tick then
      return x.tick < y.tick
    elseif x.class ~= y.class then
      return x.class < y.class
    end
    return x.number < y.number
  end)
end

-- Both lists together. At one tick: note ends, then the others, then the notes. The old ones keep
-- their order, and so do the moved ones among themselves.
local function merge(kept, moved, end_mark)
  local writer = new_writer()
  local function write(piece)
    write_event(writer, piece.tick, piece.flags, piece.message, piece.tail)
  end
  local i, j = 1, 1
  while i <= #kept or j <= #moved do
    local old, new = kept[i], moved[j]
    if not new or old and old.tick < new.tick then
      write(old)
      i = i + 1
    elseif not old or new.tick < old.tick then
      write(new)
      j = j + 1
    else
      local tick, group = old.tick, {}
      while kept[i] and kept[i].tick == tick do
        group[#group + 1] = kept[i]
        i = i + 1
      end
      while moved[j] and moved[j].tick == tick do
        insert_into_group(group, moved[j])
        j = j + 1
      end
      for _, piece in ipairs(group) do
        write(piece)
      end
    end
  end
  return finish_stream(writer, end_mark)
end

-- The stream after an edit. take_events: from Events.read. edits: {[row] = edit}. Rows that are not
-- in the take have to be marked new = true.
function Stream.build(take_events, edits)
  untangle(take_events.rows, edits)
  local kept, moved = sort_events(take_events.stream, edits)
  add_lost_ends(moved, take_events.rows, edits)
  add_new_rows(moved, edits)
  sort_moved(moved)
  return merge(kept, moved, take_events.end_mark)
end

return Stream
