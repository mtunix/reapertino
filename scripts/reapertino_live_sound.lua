-- Live Loops: makes the sound of a cell ready for the effect that plays it. The effect only copies
-- samples, so everything else happens here: the part of the file, the tempo and the sample rate of
-- the project, the pitch, the volume, exactly as many samples as a round has.
--
-- REAPER itself does the work, with the same stretching as for a loop in the arrangement: a region
-- is laid far behind the project for a moment, read, and taken away before anybody sees or hears it.
-- The result is a WAV file of our own in Data/ReaPertino/live. Part of reapertino_live_engine.lua.
local r = reaper
local Sound = {}
local floor, max, min = math.floor, math.max, math.min

local FOLDER = r.GetResourcePath() .. "/Data/ReaPertino/live"
-- seconds behind everything, where nobody plays
local FAR_BEHIND = 100000
-- REAPER's "no pre-echo reduction", as for a loop in the arrangement (reapertino_loop_place.lua)
local STRETCH_NO_PRE_ECHO_REDUCTION = 5
-- seconds in front of the round, for the stretching
local RUN_UP = 0.5
local FADE = 0.003 -- seconds, where a sound is cut
local SEAM = 0.008 -- seconds, in which the end of a round goes over into its beginning
local BLOCK = 131072 -- frames that are read in one go
local VALUES_PER_PACK = 4096 -- Lua hands over only so many values at once
local HEADER_SIZE = 44
local FLOAT, CHANNELS, BYTES = 3, 2, 4

-- as in the effect: a sound with more values does not fit into its memory
local MOST_FRAMES = 7900000 // CHANNELS

local file_count = 0

-- samples of one round
function Sound.frames(beats, tempo, sample_rate)
  return math.ceil(beats * 60 / tempo * sample_rate - 0.0001)
end

function Sound.fits(beats, tempo, sample_rate)
  return Sound.frames(beats, tempo, sample_rate) <= MOST_FRAMES
end

-- How much faster than the file it plays, when a round takes so many seconds
function Sound.speed(cell, seconds)
  return cell.length > 0 and cell.length / seconds or cell.speed
end

local function wav_header(frames, sample_rate)
  local size = frames * CHANNELS * BYTES
  return "RIFF"
    .. string.pack("<I4", HEADER_SIZE - 8 + size)
    .. "WAVEfmt "
    .. string.pack(
      "<I4I2I2I4I4I2I2",
      16,
      FLOAT,
      CHANNELS,
      sample_rate,
      sample_rate * CHANNELS * BYTES,
      CHANNELS * BYTES,
      BYTES * 8
    )
    .. "data"
    .. string.pack("<I4", size)
end

-- Makes the part of the file that is one round out of the whole file: then REAPER repeats it, also
-- without SWS. A part that is longer than the file ends with silence.
local function cut_to_round(item, start, length)
  local _, state = r.GetItemStateChunk(item, "", false)
  local part = ("<SOURCE SECTION\nLENGTH %.10f\nMODE 0\nSTARTPOS %.10f\nOVERLAP 0\n"):format(
    length,
    start
  )
  local first, last = state:find("<SOURCE .-\n>")
  if not first then
    return false
  end
  state = state:sub(1, first - 1) .. part .. state:sub(first, last) .. "\n>" .. state:sub(last + 1)
  return r.SetItemStateChunk(item, state, false)
end

-- The region that is read: one round, and a little of the round before it. At its very beginning
-- stretched sound is quieter for some milliseconds, in the middle of a repeated region it is not.
-- Returns the region and how many seconds are before the round, or nil.
local function lay_region(track, cell, seconds, sample_rate)
  local source = r.PCM_Source_CreateFromFileEx(cell.path, true)
  if not source then
    return nil
  end
  if r.GetMediaSourceLength(source) <= 0 then
    r.PCM_Source_Destroy(source)
    return nil
  end
  local rate = Sound.speed(cell, seconds)
  local item = r.AddMediaItemToTrack(track)
  r.SetMediaItemTake_Source(r.AddTakeToMediaItem(item), source)
  if not cut_to_round(item, cell.start, seconds * rate) then
    r.DeleteTrackMediaItem(track, item)
    return nil
  end
  local before = min(floor(RUN_UP * sample_rate), floor(seconds * sample_rate)) / sample_rate
  local values = {
    C_BEATATTACHMODE = 0,
    B_LOOPSRC = 1,
    D_FADEINLEN = 0,
    D_FADEOUTLEN = 0,
    D_FADEINLEN_AUTO = 0,
    D_FADEOUTLEN_AUTO = 0,
    D_POSITION = FAR_BEHIND,
    D_LENGTH = before + 2 * seconds,
  }
  for name, value in pairs(values) do
    r.SetMediaItemInfo_Value(item, name, value)
  end
  local take_values = {
    D_STARTOFFS = (seconds - before) * rate,
    D_PLAYRATE = rate,
    D_PITCH = cell.semitones,
    B_PPITCH = 1,
    I_STRETCHFLAGS = STRETCH_NO_PRE_ECHO_REDUCTION,
  }
  local take = r.GetActiveTake(item)
  for name, value in pairs(take_values) do
    r.SetMediaItemTakeInfo_Value(take, name, value)
  end
  return item, before
end

-- The sound of a region that was cut shorter than its round ends there, with a short fade
local function silence_behind(values, first_frame, last_heard, fade)
  for i = 1, #values, CHANNELS do
    local frame = first_frame + (i - 1) // CHANNELS
    if frame > last_heard - fade then
      local gain = max(0, (last_heard - frame) / fade)
      values[i], values[i + 1] = values[i] * gain, values[i + 1] * gain
    end
  end
end

local function pack(values, first, last)
  local parts = {}
  for i = first, last, VALUES_PER_PACK do
    local part_end = min(last, i + VALUES_PER_PACK - 1)
    local format = "<" .. ("f"):rep(part_end - i + 1)
    parts[#parts + 1] = string.pack(format, table.unpack(values, i, part_end))
  end
  return table.concat(parts)
end

-- Reads the round from the region and writes it. before: seconds in front of the round. heard:
-- seconds of the round until the sound ends
local function write_samples(file, accessor, frames, sample_rate, before, heard, gain)
  local buffer = r.new_array(BLOCK * CHANNELS)
  local place = 0
  local function read(count)
    buffer.clear()
    r.GetAudioAccessorSamples(accessor, sample_rate, CHANNELS, place / sample_rate, count, buffer)
    place = place + count
    local values = buffer.table(1, count * CHANNELS)
    if gain ~= 1 then
      for i = 1, #values do
        values[i] = values[i] * gain
      end
    end
    return values
  end

  -- REAPER begins to stretch where it is read first, so the time before the round is read too
  read(floor(before * sample_rate + 0.5))
  local head
  for first = 0, frames - 1, BLOCK do
    local values = read(min(BLOCK, frames - first))
    if (first + BLOCK) / sample_rate > heard - FADE then
      silence_behind(values, first, heard * sample_rate, FADE * sample_rate)
    end
    head = head or values
    if not file:write(pack(values, 1, #values)) then
      return false
    end
  end

  -- Stretched rounds are never quite the same: the waves of the end do not meet those of the
  -- beginning. So the round begins with what follows its end, and goes over into itself
  local count = min(frames, floor(SEAM * sample_rate))
  local behind = read(count)
  for i = 1, count do
    local part = i / count
    for value = 2 * i - 1, 2 * i do
      head[value] = head[value] * part + behind[value] * (1 - part)
    end
  end
  return file:seek("set", HEADER_SIZE) and file:write(pack(head, 1, count * CHANNELS)) and true
end

-- Makes the file for a cell. Returns its path, or nil and why.
-- cell: see reapertino_live_grid.lua
function Sound.make(cell, tempo, sample_rate)
  if not r.file_exists(cell.path) then
    return nil, "This file is gone: " .. cell.path:match("[^/\\]+$")
  end
  local track = r.GetTrack(0, 0)
  local frames = Sound.frames(cell.beats, tempo, sample_rate)
  if frames > MOST_FRAMES then
    return nil, "This loop is too long for a cell."
  end
  file_count = file_count + 1
  r.RecursiveCreateDirectory(FOLDER, 0)
  local id = floor(r.time_precise() * 1000) % 1000000000
  local path = ("%s/%d-%d.wav"):format(FOLDER, id, file_count)
  local file = io.open(path, "wb")
  if not file then
    return nil, "The sound cannot be written into " .. FOLDER
  end

  r.PreventUIRefresh(1)
  local ok, result = pcall(function()
    local seconds = cell.beats * 60 / tempo
    local item, before = lay_region(track, cell, seconds, sample_rate)
    if not item then
      return "REAPER cannot read this file: " .. cell.path:match("[^/\\]+$")
    end
    local accessor = r.CreateTakeAudioAccessor(r.GetActiveTake(item))
    local heard = cell.sound / Sound.speed(cell, seconds)
    if heard > seconds - 0.001 then
      heard = math.huge
    end
    local is_written = file:write(wav_header(frames, sample_rate))
      and write_samples(file, accessor, frames, sample_rate, before, heard, cell.gain)
    r.DestroyAudioAccessor(accessor)
    r.DeleteTrackMediaItem(track, item)
    return not is_written and "The sound cannot be written. The disk may be full." or nil
  end)
  r.PreventUIRefresh(-1)
  if not file:close() and ok then
    result = result or "The sound cannot be written. The disk may be full."
  end
  if not ok or result then
    os.remove(path)
    return nil, ok and result or "This sound cannot be read."
  end
  return path
end

-- Takes away what this REAPER or an earlier one has left
function Sound.clean()
  local names, i = {}, 0
  while true do
    local name = r.EnumerateFiles(FOLDER, i)
    if not name then
      break
    end
    names[#names + 1], i = name, i + 1
  end
  for _, name in ipairs(names) do
    if name:match("^%d+%-%d+%.wav$") then
      os.remove(FOLDER .. "/" .. name)
    end
  end
end

return Sound
