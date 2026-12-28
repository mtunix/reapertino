-- Reads and writes MIDI files for the loop browser: only what is played, and tempo, bar and key.
-- Places and lengths are counted in beats (quarter notes).
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
local Helpers = dofile(HERE .. "reapertino_loop_helpers.lua")
local round = Helpers.round
local max, min, abs = math.max, math.min, math.abs

local Midi = {}

-- larger files are not read
local MAX_FILE_SIZE = 1 << 20
local MAX_TRACKS = 256
-- what we write
local TICKS_PER_BEAT = 960

-- the upper four bits of a status byte
local NOTE_OFF, NOTE_ON, PITCH_BEND = 8, 9, 14
local DATA_BYTES = { [8] = 2, [9] = 2, [10] = 2, [11] = 2, [12] = 1, [13] = 1, [14] = 2 }
local DRUM_CHANNEL = 9
-- events that are not played
local META_EVENT, SYSEX_START, SYSEX_ESCAPE = 0xFF, 0xF0, 0xF7
local META_END_OF_TRACK, META_TEMPO = 0x2F, 0x51
local META_TIME_SIGNATURE, META_KEY_SIGNATURE = 0x58, 0x59
local MICROSECONDS_PER_MINUTE = 6e7

-- ---------------- Reading ----------------

-- A number in the way of MIDI files: seven bits in each byte. Returns it and the place behind it.
local function read_variable_length(text, position)
  local value = 0
  for _ = 1, 4 do
    local byte = text:byte(position)
    if not byte then
      return nil
    end
    position = position + 1
    value = value << 7 | byte & 127
    if byte < 128 then
      return value, position
    end
  end
  return nil
end

function Midi.valid_tempo(tempo)
  if tempo and tempo >= 30 and tempo <= 400 then
    return tempo
  end
  return nil
end

-- The first tempo, bar and key of the file count.
local function read_meta_event(facts, kind, text, position, length)
  if kind == META_TEMPO and length == 3 and not facts.tempo and position + 2 <= #text then
    local microseconds = string.unpack(">I3", text, position)
    facts.tempo = Midi.valid_tempo(MICROSECONDS_PER_MINUTE / microseconds)
  elseif length < 2 or position + 1 > #text then
    return
  elseif kind == META_TIME_SIGNATURE and not facts.beats_per_bar then
    local numerator, denominator_power = text:byte(position, position + 1)
    if numerator > 0 and numerator < 33 and denominator_power == 2 then
      facts.beats_per_bar = numerator
    end
  elseif kind == META_KEY_SIGNATURE and not facts.key then
    local sharps, mode = string.unpack("bB", text, position)
    if abs(sharps) < 8 then
      if mode == 1 then
        facts.key = (sharps * 7 + 9) % 12 + 12
      else
        facts.key = sharps * 7 % 12
      end
      facts.is_c_major = facts.key == 0
    end
  end
end

-- Reads one track from first to last (places in text). found: see Midi.read.
local function read_track(text, first, last, ticks_per_beat, facts, found)
  local position, tick, status_byte = first, 0, nil
  local events, notes = facts.events, facts.notes
  -- where the notes began that have not ended yet, by channel and pitch
  local started = {}
  while position <= last do
    local distance
    distance, position = read_variable_length(text, position)
    if not distance then
      break
    end
    tick = tick + distance
    local byte = text:byte(position)
    if not byte then
      break
    end
    if byte == META_EVENT then
      local kind, length = text:byte(position + 1), nil
      length, position = read_variable_length(text, position + 2)
      if not length then
        break
      end
      read_meta_event(facts, kind, text, position, length)
      position = position + length
      if kind == META_END_OF_TRACK then
        break
      end
    elseif byte == SYSEX_START or byte == SYSEX_ESCAPE then
      local length
      length, position = read_variable_length(text, position + 1)
      if not length then
        break
      end
      position = position + length
    else
      -- without a status byte of its own an event has that of the one before
      if byte >= 128 then
        status_byte = byte
        position = position + 1
      end
      local status = status_byte and status_byte >> 4
      local size = DATA_BYTES[status]
      if not size then
        break
      end
      local data1, data2 = text:byte(position, position + 1)
      position = position + size
      if not data1 then
        break
      end
      if events then
        local message = string.char(status_byte, text:byte(position - size, position - 1))
        events[#events + 1] = { tick / ticks_per_beat, message }
      end
      if status == NOTE_ON or status == NOTE_OFF then
        local channel = status_byte & 15
        local note = channel << 7 | data1
        local start = started[note]
        if start then
          found.last_tick = max(found.last_tick, tick)
          if notes then
            local length = (tick - start) / ticks_per_beat
            notes[#notes + 1] = { start / ticks_per_beat, length, data1 }
          end
          started[note] = nil
        end
        if status == NOTE_ON and (data2 or 0) > 0 then
          started[note] = tick
          if channel == DRUM_CHANNEL then
            found.drum_notes = found.drum_notes + 1
          else
            found.other_notes = found.other_notes + 1
          end
        end
      end
    end
  end
  found.last_tick = max(found.last_tick, tick)
end

-- Reads an open MIDI file and fills facts: beats, tempo, beats_per_bar, key, is_c_major (nobody
-- chose a key, or C major), is_drums.
-- facts.notes = {} asks for the notes as well: {start, length, pitch}.
-- facts.events = {} asks for all that is played: {place, message}.
-- A broken file raises an error: call it with pcall.
function Midi.read(file, size, facts)
  if size > MAX_FILE_SIZE or not file:seek("set", 0) then
    return
  end
  local text = file:read(size) or ""
  if text:sub(1, 4) ~= "MThd" or #text < 14 then
    return
  end
  local track_count, ticks_per_beat = string.unpack(">I2I2", text, 11)
  -- 0x8000 and above: time code instead of beats
  if ticks_per_beat == 0 or ticks_per_beat >= 0x8000 then
    return
  end
  local position = 9 + string.unpack(">I4", text, 5)
  if position < 15 then
    return
  end
  local found = { last_tick = 0, drum_notes = 0, other_notes = 0 }
  for _ = 1, min(track_count, MAX_TRACKS) do
    if position + 8 > #text + 1 then
      break
    end
    local id, length = string.unpack(">c4I4", text, position)
    if id == "MTrk" then
      local last = min(#text, position + 7 + length)
      read_track(text, position + 8, last, ticks_per_beat, facts, found)
    end
    position = position + 8 + length
  end
  if found.drum_notes + found.other_notes > 0 then
    facts.beats = found.last_tick / ticks_per_beat
    facts.is_drums = found.drum_notes > found.other_notes
  end
end

-- Reads the MIDI file at this path into facts. What can be read of a broken file stays in it.
function Midi.read_path(path, facts)
  local file = io.open(path, "rb")
  if file then
    pcall(Midi.read, file, file:seek("end"), facts)
    file:close()
  end
end

-- ---------------- Writing ----------------

local function variable_length(value)
  local bytes = string.char(value & 127)
  value = value >> 7
  while value > 0 do
    bytes = string.char(value & 127 | 128) .. bytes
    value = value >> 7
  end
  return bytes
end

function Midi.tempo_event(tempo)
  return "\0\xFF\x51\3" .. string.pack(">I3", round(MICROSECONDS_PER_MINUTE / tempo))
end

function Midi.name_event(name)
  return "\0\xFF\x03" .. variable_length(#name) .. name
end

-- major: the major key with the same notes, 0 to 11
function Midi.key_event(major, is_minor)
  local sharps = major * 7 % 12
  if sharps > 6 then
    sharps = sharps - 12
  end
  return "\0\xFF\x59\2" .. string.pack("bB", sharps, is_minor and 1 or 0)
end

-- at the same place: first the ends of notes, then controllers, then the beginnings of notes
local RANK_NOTE_OFF, RANK_OTHER, RANK_NOTE_ON = 0, 1, 2

-- A MIDI file in the making, so many beats long. Takes only notes and what is played with them, and
-- ends notes that are held too long.
function Midi.new_song(beats)
  local song = {}
  local last_tick = round(beats * TICKS_PER_BEAT)
  local events = {}
  -- the notes that have not ended yet, by channel and pitch
  local held = {}

  local function put(tick, rank, message)
    local order = #events + 1
    events[order] = { tick = tick, rank = rank, order = order, message = message }
  end

  local function put_note_off(tick, channel, pitch)
    put(max(0, min(last_tick, tick)), RANK_NOTE_OFF, string.char(0x80 | channel, pitch, 0))
  end

  function song.add(beat, message)
    local tick = round(beat * TICKS_PER_BEAT)
    local status = #message > 1 and message:byte(1) >> 4 or 0
    if status < NOTE_OFF or status > PITCH_BEND then
      return
    end
    local channel, data1 = message:byte(1) & 15, message:byte(2)
    local note = channel << 7 | data1
    if status == NOTE_ON and #message > 2 and message:byte(3) > 0 then
      if tick >= -1 and tick < last_tick then
        put(max(0, tick), RANK_NOTE_ON, message)
        held[note] = true
      end
    elseif status == NOTE_ON or status == NOTE_OFF then
      if held[note] then
        put_note_off(tick, channel, data1)
        held[note] = nil
      end
    elseif tick >= 0 and tick < last_tick then
      put(tick, RANK_OTHER, message)
    end
  end

  -- all held notes end here
  function song.end_notes(beat)
    for note in pairs(held) do
      put_note_off(round(beat * TICKS_PER_BEAT), note >> 7, note & 127)
    end
    held = {}
  end

  -- The whole file. first_events: what stands at its beginning, from Midi.tempo_event and so on.
  function song.to_file(first_events)
    song.end_notes(beats)
    table.sort(events, function(a, b)
      if a.tick ~= b.tick then
        return a.tick < b.tick
      end
      if a.rank ~= b.rank then
        return a.rank < b.rank
      end
      return a.order < b.order
    end)
    local parts, tick = { first_events }, 0
    for _, event in ipairs(events) do
      parts[#parts + 1] = variable_length(event.tick - tick) .. event.message
      tick = event.tick
    end
    parts[#parts + 1] = variable_length(max(0, last_tick - tick)) .. "\xFF\x2F\0"
    local track = table.concat(parts)
    local header = "MThd" .. string.pack(">I4I2I2I2", 6, 0, 1, TICKS_PER_BEAT)
    return header .. "MTrk" .. string.pack(">I4", #track) .. track
  end

  return song
end

return Midi
