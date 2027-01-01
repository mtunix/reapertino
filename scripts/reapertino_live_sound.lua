-- Live Loops: makes the sound of a cell ready for the effect that plays it. The effect only copies
-- samples, so everything else happens here: the part of the file, the tempo and the sample rate of
-- the project, the pitch, the volume, exactly as many samples as a round has.
--
-- REAPER itself does the work, with the same stretching as for a loop in the arrangement: a region
-- is laid far behind the project, opened for reading, and taken away before anybody sees or hears it.
-- Reading is what takes long, it goes on in many small steps when the region is gone already.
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
local BLOCK = 8192 -- frames that are read in one go: some milliseconds of work when they are stretched
local VALUES_PER_PACK = 4096 -- Lua hands over only so many values at once
local HEADER_SIZE = 44
local FLOAT, CHANNELS, BYTES = 3, 2, 4
local NOT_WRITTEN = "The sound cannot be written. The disk may be full."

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
-- seconds of the round until the sound ends. Returns a function that does the next block: true when
-- there is more to do, or false and why not when it cannot be written.
-- No coroutine: REAPER fills no array for a call out of one
local function writer(file, accessor, frames, sample_rate, before, heard, gain)
  local run_up = floor(before * sample_rate + 0.5)
  local seam = min(frames, floor(SEAM * sample_rate))
  local buffer = r.new_array(max(run_up, 2 * BLOCK + seam) * CHANNELS)
  local place = 0
  local function read(count)
    buffer.clear()
    local answer =
      r.GetAudioAccessorSamples(accessor, sample_rate, CHANNELS, place / sample_rate, count, buffer)
    assert(answer >= 0, "REAPER does not read on")
    place = place + count
    local values = buffer.table(1, count * CHANNELS)
    if gain ~= 1 then
      for i = 1, #values do
        values[i] = values[i] * gain
      end
    end
    return values
  end

  -- Stretched rounds are never quite the same: the waves of the end do not meet those of the
  -- beginning. So the round begins with what follows its end, and goes over into itself
  local function write_seam(head, behind)
    for i = 1, seam do
      local part = i / seam
      for value = 2 * i - 1, 2 * i do
        head[value] = head[value] * part + behind[value] * (1 - part)
      end
    end
    return file:seek("set", HEADER_SIZE) and file:write(pack(head, 1, seam * CHANNELS))
  end

  -- REAPER begins to stretch where it is read first, so the time before the round is read too. In how
  -- many pieces it is read changes the sound at two places, and then the ends of the round fit together
  -- much worse: the time before the round has to be one piece, and what follows the round comes with its
  -- last piece
  local first, head = 0, nil
  return function()
    if place == 0 then
      read(run_up)
      return file:write(wav_header(frames, sample_rate)) and true, NOT_WRITTEN
    end
    local count, behind = frames - first, nil
    local is_last = count < 2 * BLOCK
    count = is_last and count or BLOCK
    local values = read(count + (is_last and seam or 0))
    if is_last then
      behind = table.move(values, count * CHANNELS + 1, #values, 1, {})
    end
    if (first + count) / sample_rate > heard - FADE then
      silence_behind(values, first, heard * sample_rate, FADE * sample_rate)
    end
    head = head or values
    first = first + count
    if not file:write(pack(values, 1, count * CHANNELS)) then
      return false, NOT_WRITTEN
    end
    if is_last then
      return false, not write_seam(head, behind) and NOT_WRITTEN or nil
    end
    return true
  end
end

-- Reads a region of the cell that is in the project only while this function runs. Returns what reads
-- its sound and how many seconds are before the round, or nil
local function open_region(cell, seconds, sample_rate)
  local track = r.GetTrack(0, 0)
  r.PreventUIRefresh(1)
  local ok, accessor, before = pcall(function()
    local item, run_up = lay_region(track, cell, seconds, sample_rate)
    if item then
      -- this keeps all it needs: it reads on, sample for sample the same, when the region is gone
      local reader = r.CreateTakeAudioAccessor(r.GetActiveTake(item))
      r.DeleteTrackMediaItem(track, item)
      return reader, run_up
    end
  end)
  r.PreventUIRefresh(-1)
  if ok then
    return accessor, before
  end
end

-- Begins to make the file for a cell. Returns nil and why, or a job:
--   job.step(until)  works until this time (r.time_precise), at least on one block. Returns the path when the
--                    file is ready, false and why when it cannot be made, nil: there is more to do
--   job.cancel()     takes away what is there of it
-- cell: see reapertino_live_grid.lua
function Sound.begin(cell, tempo, sample_rate)
  local name = cell.path:match("[^/\\]+$")
  if not r.file_exists(cell.path) then
    return nil, "This file is gone: " .. name
  end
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

  local seconds = cell.beats * 60 / tempo
  local accessor, before = open_region(cell, seconds, sample_rate)
  if not accessor then
    file:close()
    os.remove(path)
    return nil, "REAPER cannot read this file: " .. name
  end
  local heard = cell.sound / Sound.speed(cell, seconds)
  if heard > seconds - 0.001 then
    heard = math.huge
  end

  local job = {}
  local next_block = writer(file, accessor, frames, sample_rate, before, heard, cell.gain)
  local function finish()
    r.DestroyAudioAccessor(accessor)
    accessor = nil
    return file:close()
  end
  function job.step(work_ends)
    local ok, has_more, why
    repeat
      ok, has_more, why = pcall(next_block)
    until not ok or not has_more or r.time_precise() >= work_ends
    if ok and has_more then
      return nil
    end
    if not finish() then
      why = why or NOT_WRITTEN
    end
    if ok and not why then
      return path
    end
    os.remove(path)
    return false, ok and why or "This sound cannot be read."
  end
  function job.cancel()
    if accessor then
      finish()
      os.remove(path)
    end
  end
  return job
end

-- The same in one go, for the tests. Returns the path, or nil and why
function Sound.make(cell, tempo, sample_rate)
  local job, why = Sound.begin(cell, tempo, sample_rate)
  if not job then
    return nil, why
  end
  local path, fault = job.step(math.huge)
  return path or nil, fault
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
