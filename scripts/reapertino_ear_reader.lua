-- The reader of both ears, that of Flex Time (reapertino_flex_ear.lua) and that of Flex Pitch
-- (reapertino_pitch_ear.lua). It opens a source (file), gives the sound in it a name, and hands out its
-- samples and how loud it is around a time. What REAPER demands for that stands only here. It knows
-- nothing of hits and notes, and what an ear has heard the ear remembers itself.
--
--   local reader, fault = Reader.open(source, picked, 1000)
--   reader:begin(function(rest)                    -- the listening. rest(): call it often, it comes
--     reader:read(first, count, into)              -- back when there is time again
--     reader:level_around(time)
--   end)
--   while not reader:step(0.008) do ... end        -- about that many seconds of work each time
--
-- What can be read of a reader:
--   source, picked           as they were given
--   length, rate, channels   seconds, samples in a second, channels of the source
--   samples                  how many it has
--   width                    channels that are heard: 1, or 2 (a left and a right one). 0: none of
--                            them plays, there is nothing to hear
--   name                     of the sound, only after Reader.open. Two sources that sound alike have
--                            the same one, as long as REAPER runs
-- Only the reader uses:
--   object                   a name for the source itself, see object_name
--   peaks_per_second         how closely level_around looks
--   levels, near             what it has found
--   raw                      array for what REAPER gives
--   work, thread, call       the listening, its coroutine, and a call that waits for the next step
--   stop                     when this step has to end
local r = reaper
local floor, max, min, huge = math.floor, math.max, math.min, math.huge
local Reader = {}
Reader.__index = Reader

-- A file of floating point numbers can hold broken samples: no number at all, infinite, or absurdly
-- large. What is beyond this counts as silence
local BROKEN = 64
Reader.BROKEN = BROKEN

local DECIBEL = 10 / math.log(10) -- a power p is DECIBEL * log(p) dB
-- the lowest 20 bits of what PCM_Source_GetPeaks returns: how many samples or peaks it gave
local COUNT_BITS = 0xFFFFF
local PORTION = 4096 -- samples that are taken out of an array at once
local LARGEST_ARRAY = 4194303 -- numbers: reaper.new_array makes no longer one
Reader.LARGEST_ARRAY = LARGEST_ARRAY

local GONE = "The audio is not there any more"
-- the fault of a job whose listening came to an error: it has heard nothing, which is not the same as
-- a file without hits or notes
Reader.FAILED = "Listening to the audio failed"

local function is_there(source)
  return source and r.ValidatePtr2(0, source, "PCM_source*")
end

-- ---------------- Peaks ----------------
-- REAPER's own peaks. A file that has none yet, or only those of what it was before, gets them here, a
-- little with each call. Asking for them also makes REAPER read a changed file anew: without that
-- even the samples may be the old ones
local ASK, WORK, FINISH = 0, 1, 2 -- modes of PCM_Source_BuildPeaks
local MOST_ASKED = 500
-- [object_name] = true when they are there, false while they are being made
local peaks_known, asked = {}, 0

-- A name for a source object, only good while it is open. Which part of the file it is and which way
-- round belongs to it: after Reverse the new source may stand where the old one stood
local function object_name(source, length, channels)
  local file = r.GetMediaSourceFileName(source, "")
  local _, from, _, is_reversed = r.PCM_Source_GetSectionInfo(source)
  return ("%s %s %.9f %d %.9f %s"):format(
    tostring(source),
    file,
    length,
    channels,
    from or 0,
    is_reversed
  )
end

-- True when its peaks are there. They are made for about so many seconds
function Reader:has_peaks(seconds)
  local source = self.source
  local done = peaks_known[self.object]
  if done == nil then
    if asked > MOST_ASKED then
      peaks_known, asked = {}, 0
    end
    done = r.PCM_Source_BuildPeaks(source, ASK) == 0
    asked = asked + 1
  end
  if not done then
    local stop = r.time_precise() + seconds
    repeat
      done = r.PCM_Source_BuildPeaks(source, WORK) == 0
    until done or r.time_precise() > stop
    if done then
      r.PCM_Source_BuildPeaks(source, FINISH)
    end
  end
  peaks_known[self.object] = done
  return done
end

-- ---------------- The name of a sound ----------------
-- a sum over about a second of samples from all of the source: a file may be rendered again with the
-- same length
local function checksum(reader)
  local PLACES, SAMPLES, RATE = 8, 512, 4000
  local channels = reader.channels
  local sum, buffer = 0, r.new_array(SAMPLES * channels * 2)
  for i = 0, PLACES - 1 do
    local at = reader.length * i / PLACES
    local got = r.PCM_Source_GetPeaks(reader.source, RATE, at, channels, SAMPLES, 0, buffer)
      & COUNT_BITS
    if got > 0 then
      for _, v in ipairs(buffer.table(1, got * channels)) do
        local number = v > -BROKEN and v < BROKEN and floor(v * 1e6) or 7
        sum = (sum * 31 + number) & 0xFFFFFFFFFFFF
      end
    end
  end
  return sum
end

-- which channels and which part of the file, the file, how long it is, and the sum
local function sound_name(reader)
  local words, inner = {}, reader.source
  if reader.picked then
    words[1] = "only " .. table.concat(reader.picked, "+")
  end
  while inner do
    local is_section, from, section_length, is_reversed = r.PCM_Source_GetSectionInfo(inner)
    if is_section then
      words[#words + 1] = ("section %.9f %.9f %s"):format(from, section_length, is_reversed)
    end
    local parent = r.GetMediaSourceParent(inner)
    if not parent then
      break
    end
    inner = parent
  end
  local file = r.GetMediaSourceFileName(inner, "")
  words[#words + 1] = file ~= "" and file or tostring(reader.source)
  words[#words + 1] = ("%.9f %d %d"):format(reader.length, reader.rate, reader.channels)
  words[#words + 1] = tostring(checksum(reader))
  return table.concat(words, "\n")
end

-- ---------------- Opening ----------------
-- What can be told without reading anything: a reader that has no name and cannot listen, enough to draw
-- a waveform. Or nil and why there is nothing to hear.
-- picked: a list of one or two channels, only these are heard, nil: all
function Reader.look(source, picked)
  if not is_there(source) then
    return nil, GONE
  end
  local kind = r.GetMediaSourceType(source, "")
  local length, is_in_beats = r.GetMediaSourceLength(source)
  local rate = floor(r.GetMediaSourceSampleRate(source) + 0.5)
  local channels = r.GetMediaSourceNumChannels(source)
  if kind == "MIDI" or kind == "MIDIPOOL" or is_in_beats then
    return nil, "This is not audio"
  end
  if rate <= 0 or length <= 0 or channels <= 0 then
    return nil, "The file is missing or offline"
  end
  return setmetatable({
    source = source,
    picked = picked,
    length = length,
    rate = rate,
    channels = channels,
    samples = floor(length * rate + 0.5),
    width = min(picked and #picked or channels, 2),
    object = object_name(source, length, channels),
  }, Reader)
end

local function can_be_read(reader)
  local count = min(64, reader.samples)
  local buffer = r.new_array(count * reader.channels * 2 + 8)
  local got =
    r.PCM_Source_GetPeaks(reader.source, reader.rate, 0, reader.channels, count, 0, buffer)
  return got & COUNT_BITS ~= 0
end

-- A reader that can listen, or nil and why not. peaks_per_second: how closely level_around looks
function Reader.open(source, picked, peaks_per_second)
  local reader, fault = Reader.look(source, picked)
  if not reader then
    return nil, fault
  end
  if reader.width == 0 then
    return reader
  end
  if not can_be_read(reader) then
    return nil, "The file cannot be read"
  end
  -- this makes REAPER look at the file again, before its sound gets a name
  peaks_known[reader.object] = nil
  reader:has_peaks(0)
  reader.name = sound_name(reader)
  reader.peaks_per_second = peaks_per_second
  reader.levels, reader.near = {}, {}
  return reader
end

-- ---------------- Listening in steps ----------------
-- listen(rest): does all the work, as a coroutine that reader:step moves on
function Reader:begin(listen)
  self.work = listen
end

-- Goes on for about so many seconds. True when the listening has come to its end, or nil and why it
-- cannot go on. An error in the listening comes out here
function Reader:step(seconds)
  if not is_there(self.source) then
    return nil, GONE
  end
  local stop = r.time_precise() + seconds
  if not self.thread then
    if not self:has_peaks(seconds) then
      return false
    end
    self.thread = coroutine.create(function()
      self.work(function()
        if r.time_precise() >= self.stop then
          coroutine.yield()
        end
      end)
    end)
  end
  self.stop = stop
  -- call: what the coroutine wants to have called for it, see get_peaks. It may have been left over
  -- when the time was up
  local ok, call = true, self.call
  repeat
    if call then
      ok, call = coroutine.resume(self.thread, call())
    else
      ok, call = coroutine.resume(self.thread)
    end
  until not call or not ok or r.time_precise() >= stop
  if not ok then
    error(call, 0)
  end
  self.call = call
  return coroutine.status(self.thread) == "dead"
end

-- ---------------- Reading ----------------
-- REAPER fills no reaper.array for a call out of a coroutine, and the listening is one. So it hands
-- such a call to Reader:step, which makes it and goes on. Fills reader.raw and gives how many samples or
-- peaks came
local SPARE = 8 -- numbers at the end that nothing uses
local function get_peaks(reader, rate, at, channels, count)
  local got = coroutine.yield(function()
    local size = count * channels * 2 + SPARE
    if not reader.raw or #reader.raw < size then
      reader.raw = r.new_array(size)
    end
    return r.PCM_Source_GetPeaks(reader.source, rate, at, channels, count, 0, reader.raw)
  end)
  return (got or 0) & COUNT_BITS
end

-- `size` frames of all channels, one after the other in `values`, as frames of a left and a right
-- one: the channels 1, 3, 5 ... and 2, 4, 6 ... are added up
local function fold(values, channels, size)
  local folded = {}
  for i = 0, size - 1 do
    local left, right, before = 0, 0, i * channels
    for c = 1, channels, 2 do
      left = left + values[before + c]
      if c < channels then
        right = right + values[before + c + 1]
      end
    end
    folded[2 * i + 1], folded[2 * i + 2] = left, right
  end
  return folded
end

-- the same frames with only the picked channels
local function pick(values, channels, size, picked)
  local left, width = {}, #picked
  for i = 0, size - 1 do
    for n, channel in ipairs(picked) do
      left[i * width + n] = values[i * channels + channel]
    end
  end
  return left
end

-- puts the first `got` samples of reader.raw into the array `into`, behind `before` others
local function hand_out(reader, got, into, before)
  local width, channels = reader.width, reader.channels
  local raw, picked = reader.raw, reader.picked
  if not picked and channels <= 2 then
    into.copy(raw, 1, got * width, before * width + 1)
    return
  end
  for from = 0, got - 1, PORTION do
    local size = min(PORTION, got - from)
    local values = raw.table(from * channels + 1, size * channels)
    if picked then
      values = pick(values, channels, size, picked)
    else
      values = fold(values, channels, size)
    end
    into.copy(values, 1, size * width, (before + from) * width + 1)
  end
end

-- Brings `count` samples from sample `first` on into the array `into`, for each sample as many numbers as
-- the reader is wide, and gives how many samples there were. `first` may lie before the source and the end
-- behind it: there is silence. Only the listening may call this
function Reader:read(first, count, into)
  local channels = self.channels
  into.clear(0, 1, count * self.width)
  local skipped = max(0, -first)
  local wanted = min(count, self.samples - first) - skipped
  if wanted <= 0 then
    return 0
  end
  -- with very many channels not all of them fit into one array
  local most = (LARGEST_ARRAY - SPARE) // (channels * 2)
  local got = 0
  repeat
    local asked = min(most, wanted - got)
    local at = (first + skipped + got) / self.rate
    local came = min(asked, get_peaks(self, self.rate, at, channels, asked))
    if came > 0 then
      hand_out(self, came, into, skipped + got)
    end
    got = got + came
  until came < asked or got == wanted
  return got
end

-- Puts silence where the first `count` samples in an array that reader:read has filled are broken. To
-- look at each one costs time, so call this only when a result cannot be right
function Reader:silence_broken(into, count, rest)
  local size = count * self.width
  for from = 1, size, PORTION do
    local values = into.table(from, min(PORTION, size - from + 1))
    for i = 1, #values do
      local v = values[i]
      if not (v > -BROKEN and v < BROKEN) then
        into[from + i - 1] = 0
      end
    end
    rest()
  end
end

-- ---------------- How loud it is ----------------
-- the loudest sample in a second of the source: half the way from the lowest to the highest one, because
-- a recording may lie beside zero
local function loudest_sample(reader, second)
  if second < 0 or second >= reader.length then
    return 0
  end
  local picked, count = reader.picked, reader.peaks_per_second
  local channels = picked and picked[#picked] or reader.channels
  local got = get_peaks(reader, count, second, channels, count)
  if got == 0 then
    return 0
  end
  -- REAPER gives all maxima, then all minima
  local peaks = reader.raw.table(1, count * channels * 2)
  local loudest = 0
  for n = 1, picked and #picked or channels do
    local c = picked and picked[n] or n
    local highest, lowest = -huge, huge
    for i = 0, got - 1 do
      local up, down = peaks[i * channels + c], peaks[(count + i) * channels + c]
      if up > highest and up < BROKEN then
        highest = up
      end
      if down < lowest and down > -BROKEN then
        lowest = down
      end
    end
    loudest = max(loudest, (highest - lowest) / 2)
  end
  return loudest
end

-- the same in dB, remembered
local function level_in(reader, second)
  local level = reader.levels[second]
  if not level then
    level = 2 * DECIBEL * math.log(max(loudest_sample(reader, second), 3e-5))
    reader.levels[second] = level
  end
  return level
end

-- The loudest of the seconds around a time, in dB. It glides from one second to the next, without
-- steps. The last pair of seconds is kept: this is asked for each frame. Only the listening may call this
function Reader:level_around(time)
  time = time - 0.5
  local second = floor(time)
  local near = self.near
  if near.second ~= second then
    local here, next_one = -huge, -huge
    for i = second - 3, second + 4 do
      local level = level_in(self, i)
      if i < second + 4 and level > here then
        here = level
      end
      if i > second - 3 and level > next_one then
        next_one = level
      end
    end
    near.second, near.here, near.next_one = second, here, next_one
  end
  return near.here + (near.next_one - near.here) * (time - second)
end

return Reader
