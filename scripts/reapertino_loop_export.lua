-- A region becomes a loop of the user, a file in "My Loops". A part of reapertino_loop_browser.lua,
-- which loads it and hands over its table.
--
-- Audio: the region as it sounds without its track (speed, pitch, fades, volume, its curves and its
-- own plug-ins), as WAV with 24 bit; tempo and beats stand in an ACID chunk, the key in a tag.
-- MIDI: its notes with tempo and key.
--
-- It is written in a coroutine, a little at a time: LoopBrowser.export begins, LoopBrowser.export_step
-- goes on, the result is in LoopBrowser.exported = {path = } or {why = text}.
local LoopBrowser = ...
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
local Helpers = dofile(HERE .. "reapertino_loop_helpers.lua")
local Keys = dofile(HERE .. "reapertino_loop_keys.lua")
local LoopFiles = dofile(HERE .. "reapertino_loop_files.lua")
local Midi = dofile(HERE .. "reapertino_loop_midi.lua")
local beat_at, round = Helpers.beat_at, Helpers.round
local floor, max, min, abs = math.floor, math.max, math.min, math.abs

local MAX_LENGTH = 600 -- seconds
local MAX_NAME_BYTES = 200
-- samples that are read at once
local AUDIO_BLOCK = 512
local BYTES_PER_SAMPLE, HIGHEST_SAMPLE, LOWEST_SAMPLE = 3, 8388607, -8388608

-- ---------------- The region ----------------

-- A name that every disk takes: no signs that mean something, not too long, never half a letter.
function LoopBrowser.file_name(name)
  name = Helpers.tidy(name):gsub('[/\\:*?"<>|%c]', " ")
  name = name:gsub("^%s+", ""):gsub("%s+$", "")
  if #name > MAX_NAME_BYTES then
    -- the letter that holds the first byte too many
    local letter_start = utf8.offset(name, 0, MAX_NAME_BYTES + 1) or MAX_NAME_BYTES + 1
    name = name:sub(1, letter_start - 1):gsub("%s+$", "")
  end
  return name
end

local function name_of_region(take)
  local take_name = Helpers.valid_utf8(r.GetTakeName(take))
  local name = LoopBrowser.file_name((take_name:gsub("%.%w%w%w%w?$", "")))
  if name:find("%w") or name:find("[\x80-\xFF]") then
    return name
  end
  return "Loop"
end

local function why_not(item, length)
  if length > MAX_LENGTH then
    return "This region is longer than ten minutes."
  end
  if r.GetMediaItemInfo_Value(item, "B_MUTE") == 1 then
    return "This region is muted. Unmute it first."
  end
  local has_lanes = r.GetMediaTrackInfo_Value(r.GetMediaItem_Track(item), "I_FREEMODE") == 2
  if has_lanes and r.GetMediaItemInfo_Value(item, "C_LANEPLAYS") <= 0 then
    return "This region lies in a lane that is not heard."
  end
end

-- What a region is as a loop: {name, kind, beats, tempo, loop, midi, start, len, item, take}, or nil
-- and why it cannot be one.
function LoopBrowser.describe(item)
  local take = r.GetActiveTake(item)
  if not take then
    return nil, "This region is empty."
  end
  local start = r.GetMediaItemInfo_Value(item, "D_POSITION")
  local length = r.GetMediaItemInfo_Value(item, "D_LENGTH")
  local why = why_not(item, length)
  if why then
    return nil, why
  end
  local beats = beat_at(start + length) - beat_at(start)
  local whole_beats = round(beats)
  local is_midi = r.TakeIsMIDI(take)
  local name = name_of_region(take)
  local _, track_name = r.GetTrackName(r.GetMediaItem_Track(item))
  return {
    name = name,
    kind = LoopFiles.kind_of(name, { track_name }),
    midi = is_midi,
    start = start,
    len = length,
    tempo = beats * 60 / length,
    beats = whole_beats,
    loop = is_midi or whole_beats >= 1 and abs(beats - whole_beats) < 0.01,
    take = take,
    item = item,
  }
end

-- ---------------- MIDI ----------------

-- The events of a take as {ticks, message} and the length of its source in ticks. A repeated region
-- holds its notes once: the last event is the end of a round. Muted events have no message.
local function read_take(buffer)
  local MUTED = 2
  local events, offset, tick = {}, 1, 0
  while offset <= #buffer do
    local distance, flags, message
    distance, flags, message, offset = string.unpack("i4Bs4", buffer, offset)
    tick = tick + distance
    events[#events + 1] = { tick, flags & MUTED == 0 and message or "" }
  end
  local source_ticks = #events > 0 and tick or 0
  events[#events] = nil
  return events, source_ticks
end

local function write_midi(region, path, key)
  local take = region.take
  local ok, buffer = r.MIDI_GetAllEvts(take, "")
  if not ok then
    return false
  end
  local events, source_ticks = read_take(buffer)
  -- the rounds of its source that the region shows
  local first_round, last_round = 0, 0
  if r.GetMediaItemInfo_Value(region.item, "B_LOOPSRC") == 1 and source_ticks > 0 then
    local region_end = region.start + region.len
    local first_tick = r.MIDI_GetPPQPosFromProjTime(take, region.start + 1e-6)
    local last_tick = r.MIDI_GetPPQPosFromProjTime(take, region_end - 1e-6)
    first_round = floor(first_tick / source_ticks)
    last_round = max(first_round, math.ceil(last_tick / source_ticks) - 1)
  end

  local song = Midi.new_song(region.beats > 0 and region.beats or 1)
  local start_beat = beat_at(region.start)
  local function beat_of(tick)
    return r.MIDI_GetProjQNFromPPQPos(take, tick) - start_beat
  end
  for round_number = first_round, last_round do
    local round_tick = round_number * source_ticks
    for _, event in ipairs(events) do
      song.add(beat_of(event[1] + round_tick), event[2])
    end
    if round_number < last_round then
      song.end_notes(beat_of(round_tick + source_ticks))
    end
  end

  local first_events = Midi.tempo_event(region.tempo) .. Midi.name_event(region.name)
  if key and Keys.relative_major(key) then
    local is_minor = key >= 12
    first_events = first_events .. Midi.key_event(Keys.relative_major(key), is_minor)
  end
  return Helpers.write_file(path, song.to_file(first_events))
end

-- ---------------- The chunks of a WAV file ----------------

local function wav_chunk(id, content)
  local padding = #content % 2 == 1 and "\0" or ""
  return id .. string.pack("<I4", #content) .. content .. padding
end

local function format_chunk(channels, sample_rate)
  local PCM = 1
  local frame = channels * BYTES_PER_SAMPLE
  return wav_chunk(
    "fmt ",
    string.pack(
      "<I2I2I4I4I2I2",
      PCM,
      channels,
      sample_rate,
      sample_rate * frame,
      frame,
      BYTES_PER_SAMPLE * 8
    )
  )
end

local function acid_chunk(region, key)
  local HAS_ROOT, STRETCH = 2, 4
  local flags = (key and HAS_ROOT or 0) | STRETCH
  local root = key and key % 12 + 60 or 60
  local numerator, denominator = 4, 4
  return wav_chunk(
    "acid",
    string.pack(
      "<I4I2I2fI4I2I2f",
      flags,
      root,
      0x8000,
      0,
      region.beats,
      numerator,
      denominator,
      region.tempo
    )
  )
end

local function id3_chunk(region, key)
  local function text_frame(id, text)
    return id .. string.pack(">I4I2", #text + 1, 0) .. "\0" .. text
  end
  local frames = text_frame("TKEY", Keys.name(key))
    .. text_frame("TBPM", ("%d"):format(round(region.tempo)))
  -- seven bits in each byte
  local size = #frames
  local size_bytes = string.char(size >> 21 & 127, size >> 14 & 127, size >> 7 & 127, size & 127)
  return wav_chunk("id3 ", "ID3\3\0\0" .. size_bytes .. frames)
end

-- ---------------- Audio ----------------

-- The sound of the track as it is now, but of this region only: what else lies there is silent for
-- this moment. It stays as it is even when the project goes on changing. nil: it did not work.
local function capture_sound(region)
  local track = r.GetMediaItem_Track(region.item)
  local region_end = region.start + region.len
  local muted = {}
  for i = 0, r.CountTrackMediaItems(track) - 1 do
    local item = r.GetTrackMediaItem(track, i)
    local item_start = r.GetMediaItemInfo_Value(item, "D_POSITION")
    local item_end = item_start + r.GetMediaItemInfo_Value(item, "D_LENGTH")
    local overlaps = item_start < region_end and item_end > region.start
    local is_heard = r.GetMediaItemInfo_Value(item, "B_MUTE") == 0
    if item ~= region.item and overlaps and is_heard then
      muted[#muted + 1] = item
      r.SetMediaItemInfo_Value(item, "B_MUTE", 1)
    end
  end
  local ok, accessor = pcall(r.CreateTrackAudioAccessor, track)
  for _, item in ipairs(muted) do
    r.SetMediaItemInfo_Value(item, "B_MUTE", 0)
  end
  return ok and accessor or nil
end

-- sample rate and channels of the file that the region plays
local function audio_format(take)
  local source = r.GetMediaItemTake_Source(take)
  while r.GetMediaSourceParent(source) do
    source = r.GetMediaSourceParent(source)
  end
  local sample_rate = r.GetMediaSourceSampleRate(source)
  if sample_rate < 8000 then
    sample_rate = 44100
  end
  local channels = min(2, max(1, r.GetMediaSourceNumChannels(source)))
  local has_pan = r.GetMediaItemTakeInfo_Value(take, "D_PAN") ~= 0
    or r.GetTakeEnvelopeByName(take, "Pan")
  if has_pan or r.TakeFX_GetCount(take) > 0 then
    channels = 2
  end
  return sample_rate, channels
end

local function pack_samples(values)
  local packed = {}
  for i = 1, #values do
    local sample = floor(values[i] * HIGHEST_SAMPLE + 0.5)
    if sample > HIGHEST_SAMPLE then
      sample = HIGHEST_SAMPLE
    elseif sample < LOWEST_SAMPLE then
      sample = LOWEST_SAMPLE
    end
    packed[i] = string.pack("<i3", sample)
  end
  return table.concat(packed)
end

-- false when the region is gone or something cannot be read or written.
local function write_samples(file, region, sample_rate, channels, frame_count)
  local buffer
  local position = 0
  while position < frame_count do
    if not r.ValidatePtr2(region.project, region.item, "MediaItem*") then
      return false
    end
    local frames = min(AUDIO_BLOCK, frame_count - position)
    local result
    -- in a coroutine REAPER reads nothing and says nothing: LoopBrowser.export_step does this for us
    local values = coroutine.yield(function()
      buffer = buffer or r.new_array(AUDIO_BLOCK * channels)
      buffer.clear()
      local time = region.start + position / sample_rate
      result =
        r.GetAudioAccessorSamples(region.sound, sample_rate, channels, time, AUDIO_BLOCK, buffer)
      return buffer.table(1, frames * channels)
    end)
    if not result or result < 0 or not file:write(pack_samples(values)) then
      return false
    end
    position = position + frames
  end
  return true
end

-- Writes the whole WAV file.
local function write_wav(file, region, sample_rate, channels, key)
  if not region.sound then
    return false
  end
  local frame_count = round(region.len * sample_rate)
  local data_size = frame_count * channels * BYTES_PER_SAMPLE
  local padding = data_size % 2 == 1 and "\0" or ""
  local format = format_chunk(channels, sample_rate)
  local last_chunks = region.loop and acid_chunk(region, key) or ""
  if key then
    last_chunks = last_chunks .. id3_chunk(region, key)
  end
  local riff_size = #"WAVE" + #format + 8 + data_size + #padding + #last_chunks
  return file:write("RIFF", string.pack("<I4", riff_size), "WAVE", format)
    and file:write("data", string.pack("<I4", data_size))
    and write_samples(file, region, sample_rate, channels, frame_count)
    and file:write(padding, last_chunks)
end

local function write_audio(region, path, key)
  local sample_rate, channels = audio_format(region.take)
  local part_file = path .. ".part"
  local file = io.open(part_file, "wb")
  if not file then
    return false
  end
  local ran, ok = pcall(write_wav, file, region, sample_rate, channels, key)
  local closed = file:close()
  if not (ran and ok and closed) then
    os.remove(part_file)
    return false
  end
  return os.rename(part_file, path) and true or false
end

-- ---------------- Export ----------------

local export_coroutine
-- what the coroutine gets when it goes on: the result of the function that it has handed out
local answer

-- a path in "My Loops" that is not taken yet
local function free_path(kind, name, extension)
  local folder = LoopBrowser.mine
  if kind then
    folder = folder .. "/" .. LoopBrowser.kind[kind]
  end
  r.RecursiveCreateDirectory(folder, 0)
  for i = 1, 9999 do
    local number = i > 1 and " " .. i or ""
    local path = folder .. "/" .. name .. number .. extension
    if not r.file_exists(path) then
      return path
    end
  end
end

-- Begins to write a region. region: from LoopBrowser.describe; kind and key may be nil.
function LoopBrowser.export(region, name, kind, key)
  if region.sound then
    r.DestroyAudioAccessor(region.sound)
  end
  name = LoopBrowser.file_name(name)
  region.name, region.project = name, r.EnumProjects(-1)
  region.sound = nil
  if not region.midi then
    region.sound = capture_sound(region)
  end
  LoopBrowser.exported, answer = nil, nil
  export_coroutine = coroutine.create(function()
    local path = free_path(kind, name, region.midi and ".mid" or ".wav")
    local write = region.midi and write_midi or write_audio
    local ok = path and write(region, path, key)
    local sound = region.sound
    if sound then
      region.sound = nil
      coroutine.yield(function()
        r.DestroyAudioAccessor(sound)
      end)
    end
    if ok then
      LoopBrowser.exported = { path = path }
    else
      LoopBrowser.exported = { why = "The loop cannot be written into " .. LoopBrowser.mine }
    end
  end)
end

-- Goes on for so many seconds. true when it has just ended.
function LoopBrowser.export_step(seconds)
  if not export_coroutine then
    return false
  end
  local deadline = r.time_precise() + seconds
  repeat
    local ok, result = coroutine.resume(export_coroutine, answer)
    answer = nil
    if not ok then
      LoopBrowser.exported = { why = tostring(result):match("^[^\n]*") }
    elseif type(result) == "function" then
      answer = result()
    end
    if coroutine.status(export_coroutine) == "dead" then
      export_coroutine = nil
      return true
    end
  until r.time_precise() >= deadline
  return false
end
