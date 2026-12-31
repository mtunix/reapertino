-- The ear of the Flex panel: finds the hits in a recording and gives its waveform. It knows only
-- sources (files): no regions, no markers, no window. How to use it: docs/development/flex.md.
--
-- How it listens: the sound is cut into frames of 21 ms, one every 5 ms, and each frame into 21
-- bands of about a third of an octave. A hit is where many bands get louder at once.
-- Louder than what? Than the loudest of the last 60 ms in the same band (above 2.3 kHz: 27 ms), not
-- only than the frame before. So the pulses of a low string, the beating of a cymbal, vibrato and
-- tremolo, which go up and down all the time, are no hits. Loudness counts in decibels above a
-- floor that lies 60 dB below the loudest sound of the seconds around. So a quiet recording gives
-- the same hits as a loud one, and the noise of the room gives none.
--
-- Then the start of each hit is looked for in the samples themselves, in the differences from one
-- to the next: what still rings is mostly low there, and a pick, a stick or a bow is not.
--
-- All that a hit depends on lies within a few seconds around it. So the ear can listen to any part
-- of a long file, in small steps, and always comes to the same result.
local r = reaper
local ear = {}
local floor, ceil, max, min, abs = math.floor, math.ceil, math.max, math.min, math.abs
local log, exp, huge = math.log, math.exp, math.huge

-- ---------------- Settings ----------------
-- The borders of the bands, in lines of the spectrum (about 47 Hz each): 94 Hz to 16 kHz. Lower
-- ones are left out: a frame is too short for them, they would go up and down with each wave
local BAND_EDGES =
  { 2, 3, 4, 5, 6, 8, 10, 13, 16, 20, 25, 32, 40, 50, 64, 80, 101, 128, 161, 203, 256, 341 }
local BANDS = #BAND_EDGES - 1
-- the lower bands, up to about 2.3 kHz: there pitch, vibrato and beating live
local LOW_BANDS = 13
local FLOOR = 60 -- dB below the loudest of the seconds around
local LEAST_RISE = 0.4 -- dB, on average of all bands: less is no candidate
local WORTH_A_LOOK = 0.8 -- dB: the start of a weaker one is looked for only once
local HALF_RISE = 5 -- dB, on average of all bands: a hit of the strength 0.5

local BLOCK = 2048 -- frames that are heard and remembered together, about 11 s
local WARM_UP = 16 -- frames before a block that are needed to judge its first ones
local PART = 128 -- frames that are read from the file at once
local MARGIN = 0.11 -- seconds around them for the search in the samples

local SAME_HIT = 0.012 -- seconds: hits closer than this are one
local SAME_HIT_LOUDER = 0.018 -- also up to here, when one of the two is louder by
local MUCH_LOUDER = 12 -- dB

-- A file of floating point numbers can hold broken samples: no number at all, infinite, or absurdly
-- large. What is beyond this counts as silence
local BROKEN = 64

-- the memory of what was heard: files, and hits of all files together
local MOST_FILES, MOST_HITS = 60, 400000
local MOST_PEAKS = 500 -- sources whose peaks are known to be there
local MOST_PICTURES = 12 -- waveforms that are kept
local PICTURE_LIFE = 2 -- seconds: then a file that was written again is seen

local DB = 10 / log(10) -- times the natural logarithm of an energy: decibels
-- the lowest 20 bits of what PCM_Source_GetPeaks returns: how many samples or peaks it gave
local COUNT_BITS = 0xFFFFF

-- ---------------- The memory of what was heard ----------------
-- [name of the sound] = {blocks = {[number] = its hits}, count = hits in all, used = when}. So a
-- second look at a region costs nothing. The least used go when it gets too much
local heard = {}
ear.heard = heard
local use_counter = 0

local function mark_used(memory)
  use_counter = use_counter + 1
  memory.used = use_counter
end

local function forget_least_used()
  while true do
    local files, hits, oldest = 0, 0, nil
    for name, memory in pairs(heard) do
      files = files + 1
      hits = hits + memory.count
      if not oldest or memory.used < heard[oldest].used then
        oldest = name
      end
    end
    if not oldest or files <= MOST_FILES and hits <= MOST_HITS then
      return
    end
    heard[oldest] = nil
  end
end

function ear.forget()
  for name in pairs(heard) do
    heard[name] = nil
  end
end

-- ---------------- Sources ----------------
local function is_valid(source)
  return source and r.ValidatePtr2(0, source, "PCM_source*")
end

-- A name for a source object, only good while REAPER runs. Which part of the file it is and which way
-- round belongs to it: after Reverse the new source may stand where the old one stood
local function source_name(source, length, channels)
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

-- the channels that are listened to, as text. nil: all
local function channels_name(picked)
  return picked and "only " .. table.concat(picked, "+") or ""
end

-- REAPER's peaks. A file that has none yet, or only those of what it was before, gets them here, a
-- little with each call. Asking for them also makes REAPER read a changed file anew: without that
-- even the samples may be the old ones.
-- [source_name] = true when they are there, false while they are being made
local peaks_known, peaks_asked = {}, 0

-- works on the peaks for about that many seconds; true when they are there
local function build_peaks(source, name, seconds)
  local done = peaks_known[name]
  if done == nil then
    if peaks_asked > MOST_PEAKS then
      peaks_known, peaks_asked = {}, 0
    end
    done = r.PCM_Source_BuildPeaks(source, 0) == 0
    peaks_asked = peaks_asked + 1
  end
  if not done then
    local stop = r.time_precise() + seconds
    repeat
      done = r.PCM_Source_BuildPeaks(source, 1) == 0
    until done or r.time_precise() > stop
    if done then
      r.PCM_Source_BuildPeaks(source, 2)
    end
  end
  peaks_known[name] = done
  return done
end

-- a sum over about a second of samples from all of the source: a file may be rendered again with
-- the same length
local function checksum(source, length, channels)
  local sum = 0
  local buffer = r.new_array(512 * channels * 2)
  for i = 0, 7 do
    local got = r.PCM_Source_GetPeaks(source, 4000, length * i / 8, channels, 512, 0, buffer)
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

-- a name for the sound of a source: which channels and which part of it, its file, how long it is,
-- and the checksum
local function sound_name(source, length, rate, channels, picked)
  local words = { channels_name(picked) }
  local root = source
  while root do
    local is_section, from, section_length, reversed = r.PCM_Source_GetSectionInfo(root)
    if is_section then
      words[#words + 1] = ("section %.9f %.9f %s"):format(from, section_length, reversed)
    end
    local parent = r.GetMediaSourceParent(root)
    if not parent then
      break
    end
    root = parent
  end
  local file = r.GetMediaSourceFileName(root, "")
  words[#words + 1] = file ~= "" and file or tostring(source)
  words[#words + 1] = ("%.9f %d %d"):format(length, rate, channels)
  words[#words + 1] = tostring(checksum(source, length, channels))
  return table.concat(words, "\n")
end

-- ---------------- Reading samples ----------------
-- REAPER fills no reaper.array for a call out of a coroutine, and the listening is one. So it hands
-- such a call to Job:step, which makes it and goes on. Gives how many samples came
local function read_peaks(job, rate, start, channels, count)
  local got = coroutine.yield(function()
    return r.PCM_Source_GetPeaks(job.source, rate, start, channels, count, 0, job.raw)
  end)
  return (got or 0) & COUNT_BITS
end

-- more than two channels are added up to two: the odd ones left, the even ones right
local function fold_to_stereo(raw, channels, count)
  local samples, folded = raw.table(1, count * channels), {}
  for i = 0, count - 1 do
    local left, right = 0, 0
    local before = i * channels
    for c = 1, channels, 2 do
      left = left + samples[before + c]
      if c < channels then
        right = right + samples[before + c + 1]
      end
    end
    folded[2 * i + 1], folded[2 * i + 2] = left, right
  end
  raw.copy(folded, 1, 2 * count, 1)
end

-- of all channels only the picked ones stay
local function pick_channels(raw, channels, count, picked)
  local samples, left = raw.table(1, count * channels), {}
  for i = 0, count - 1 do
    for n, channel in ipairs(picked) do
      left[i * #picked + n] = samples[i * channels + channel]
    end
  end
  raw.copy(left, 1, count * #picked, 1)
end

-- Do the two sides cancel each other out? A few places are enough to see that
local function sides_cancel(raw, count)
  local both, single = 0, 0
  for i = 0, 15 do
    local first = count * i // 16
    local pairs_here = raw.table(2 * first + 1, 2 * min(32, count - first))
    for k = 1, #pairs_here, 2 do
      local left, right = pairs_here[k], pairs_here[k + 1]
      local energy = left * left + right * right
      if energy < BROKEN * BROKEN then
        both = both + (left + right) * (left + right)
        single = single + energy
      end
    end
  end
  return both < 0.1 * single
end

-- Brings `count` samples from sample `first` on into job.samples_buffer and tells how many there
-- were. One channel stays as it is, two are pairs. job.right_gain: what the right side counts when
-- both become one signal, 0 where it would only cancel the left one out
local function read_samples(job, first, count)
  if count <= 0 then
    return 0
  end
  local channels, raw = job.channels, job.raw
  local got = read_peaks(job, job.rate, first / job.rate, channels, count)
  if got == 0 then
    return 0
  end
  if job.picked then
    pick_channels(raw, channels, got, job.picked)
  elseif channels > 2 then
    fold_to_stereo(raw, channels, got)
  end
  if job.width > 1 then
    job.right_gain = sides_cancel(raw, got) and 0 or 1
  end
  job.samples_buffer.copy(raw, 1, got * job.width, 1)
  return got
end

-- Puts silence where samples in the buffer are broken. To look at each one costs time, so this is
-- only called when a result cannot be right
local function silence_broken(job, count, rest)
  local buffer = job.samples_buffer
  local size = count * job.width
  for first = 1, size, 4096 do
    local samples = buffer.table(first, min(4096, size - first + 1))
    for i = 1, #samples do
      local v = samples[i]
      if not (v > -BROKEN and v < BROKEN) then
        buffer[first + i - 1] = 0
      end
    end
    rest()
  end
end

-- the loudest sample in one second of the source: half the way from the lowest to the highest one,
-- because a recording may lie beside zero
local function loudest_sample(job, second)
  if second < 0 or second >= job.length then
    return 0
  end
  local picked = job.picked
  local channels = picked and picked[#picked] or min(job.channels, 64)
  local count = 1000
  local got = read_peaks(job, count, second, channels, count)
  if got == 0 then
    return 0
  end
  -- REAPER gives all maxima, then all minima
  local peaks = job.raw.table(1, count * channels * 2)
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
local function second_level(job, second)
  local level = job.second_levels[second]
  if not level then
    level = 2 * DB * log(max(loudest_sample(job, second), 3e-5))
    job.second_levels[second] = level
  end
  return level
end

-- The loudest of the seconds around a time, in dB. It glides from one second to the next, without
-- steps. The last pair of seconds is kept: this is asked for each frame
local function level_around(job, time)
  time = time - 0.5
  local second = floor(time)
  local pair = job.level_pair
  if pair.second ~= second then
    local here, next_one = -huge, -huge
    for i = second - 3, second + 4 do
      local level = second_level(job, i)
      if i < second + 4 and level > here then
        here = level
      end
      if i > second - 3 and level > next_one then
        next_one = level
      end
    end
    pair.second, pair.here, pair.next_one = second, here, next_one
  end
  return pair.here + (pair.next_one - pair.here) * (time - second)
end

-- ---------------- The start of a hit ----------------
-- In this part `energy` is a list of energies of single samples, summed up: energy[0] = 0, and what
-- lies between a and b is energy[b] - energy[a]. A `step` is half a millisecond, in samples, and
-- power[k] the energy of the two milliseconds (4 steps) that begin at step k.

-- how many samples half a millisecond has
local function half_ms(rate)
  return max(1, floor(rate / 2000))
end

-- the sample where a rise begins: the first one that is louder than those before, on the way to the
-- two loud milliseconds that begin at step k
local function rise_begin(energy, k, step)
  local fallback = (k + 1) * step
  local first, last = max(1, fallback - 5 * step), min(#energy, fallback + 2 * step)
  local before, most = 0, 0
  for i = max(1, first - 8 * step), first - 1 do
    local v = energy[i] - energy[i - 1]
    if v > before then
      before = v
    end
  end
  for i = first, last do
    local v = energy[i] - energy[i - 1]
    if v > most then
      most = v
    end
  end
  local limit = max(before * 1.5, most * 0.02)
  for i = first, last do
    if energy[i] - energy[i - 1] > limit then
      return i
    end
  end
  return fallback
end

-- the place that divides the samples best into a quiet and a loud part, as two different loudnesses
local function quiet_to_loud(energy, first, last)
  local count = #energy
  local total = energy[count]
  local best, place = huge, first
  first, last = max(first, 9), min(last, count - 8)
  local function try(i)
    local before = i - 1
    local quiet = energy[before]
    local misfit = before * log(quiet / before)
      + (count - before) * log((total - quiet) / (count - before))
    if misfit < best then
      best, place = misfit, i
    end
  end
  for i = first, last, 8 do
    try(i)
  end
  for i = max(first, place - 7), min(last, place + 7) do
    try(i)
  end
  return place
end

-- The start of a hit between the samples `first` and `last`. Second value: how sudden it is, that
-- is how many times louder than what was before
local function find_start(energy, first, last, rate)
  last = min(last, #energy)
  local step = half_ms(rate)
  local last_step = #energy // step - 4
  local power, peak = {}, 0
  for k = 0, last_step do
    local v = energy[(k + 4) * step] - energy[k * step]
    power[k] = v
    if v > peak then
      peak = v
    end
  end
  -- a sudden start: the first place where two milliseconds are far louder than any two of the 12
  -- before. What lies 50 dB below the hit is silence
  local silence = peak * 1e-5
  local jump, highest_jump = {}, 0
  local from, to = max(4, first // step), min(last_step, last // step)
  for k = from, to do
    local before = 0
    for i = max(0, k - 24), k - 4 do
      local v = power[i]
      if v > before then
        before = v
      end
    end
    local v = (power[k] + silence) / (before + silence)
    jump[k] = v
    if v > highest_jump then
      highest_jump = v
    end
  end
  if highest_jump > 4 then
    local enough = max(4, highest_jump ^ 0.6)
    for k = from, to do
      if jump[k] >= enough and power[k] > peak * 0.003 then
        -- up to the top of this rise: there all two milliseconds are inside the hit
        while jump[k + 1] and jump[k + 1] > jump[k] do
          k = k + 1
        end
        return rise_begin(energy, k, step), highest_jump
      end
    end
  end
  -- a slow one
  return quiet_to_loud(energy, first, last), highest_jump
end

-- the highest value of `power` between the steps a and b
local function highest_power(power, a, b)
  local highest = 1e-12
  for k = max(a, power.first), min(b, power.last) do
    local v = power[k]
    if v > highest then
      highest = v
    end
  end
  return highest
end

-- A string that still rings is struck again: that begins with a low push, and only its next wave,
-- up to 25 ms later, has something high. So the push is looked for before the start that was found
-- (`found`, a step). The old note is made of such pushes too: only one that is louder than all of
-- the 30 ms before it counts, comes at once, and is about as loud as what was found. Gives its step
-- and how loud it is, or nil
local function push_before(power, found, last_step)
  local from, to = max(8, found - 60), min(last_step, found - 6)
  local jump, highest_jump = {}, 2
  for k = from, to do
    local v = power[k] / highest_power(power, k - 60, k - 4)
    jump[k] = v
    if v > highest_jump then
      highest_jump = v
    end
  end
  local enough = max(2, highest_jump ^ 0.6)
  for k = from, to do
    if jump[k] >= enough then
      while jump[k + 1] and jump[k + 1] > jump[k] do
        k = k + 1
      end
      local loud = highest_power(power, k, k + 4)
      if
        loud > 0.7 * highest_power(power, found, found + 16)
        and loud > 5 * highest_power(power, k - 12, k - 4)
      then
        return k, loud
      end
      return nil
    end
  end
end

-- Something small came first, a finger on the string, a hi-hat just before the snare: what follows
-- within 18 ms and is 12 dB louder than all before gives the place. Gives its step, or nil
local function louder_one_behind(power, found, last_step)
  local highest_jump, best = 16, nil
  for k = found + 9, min(last_step, found + 36) do
    local v = power[k] / highest_power(power, k - 40, k - 4)
    if v > highest_jump then
      highest_jump, best = v, k
    end
  end
  return best
end

-- A second look at the start that find_start gave, now at the samples as they are, not at their
-- differences. Gives the start and how loud it is.
-- sudden: what find_start gave. Something as sudden as a stick (200 and more) is no second wave of
-- a string, so two strokes close together stay two.
-- last_hit: where the last hit is. What lies closer to it than 20 ms may not be taken, unless it is
-- that very push: then this is the same note, heard once more
local STICK = 200
local function look_again(energy, start, sudden, last_hit, rate)
  local step = half_ms(rate)
  local last_step = #energy // step - 4
  local found = start // step
  local power = { first = max(0, found - 128), last = min(last_step, found + 40) }
  for k = power.first, power.last do
    power[k] = energy[(k + 4) * step] - energy[k * step]
  end
  if sudden < STICK then
    local push, loud = push_before(power, found, last_step)
    if push then
      local distance = push * step - last_hit
      if distance > 40 * step then
        return rise_begin(energy, push, step), loud
      elseif abs(distance) < 8 * step then
        return last_hit, loud
      end
    end
  end
  local louder = louder_one_behind(power, found, last_step)
  if louder then
    return rise_begin(energy, louder, step), highest_power(power, louder, louder + 16)
  end
  return start, highest_power(power, found, found + 16)
end

-- ---------------- Listening ----------------
-- Soft windows by their size. width 1: single samples, 2: pairs. A full sine has the power 2 in its
-- band
local windows = {}
local function soft_window(frame_size, width)
  local size = frame_size * width
  local window = windows[size]
  if window then
    return window
  end
  -- REAPER's transform of single samples gives twice as much as the one of pairs
  local gain = 2 * (2 / width) ^ 0.5 * width / frame_size
  window = r.new_array(size)
  for i = 0, frame_size - 1 do
    local v = (0.5 - 0.5 * math.cos(2 * math.pi * (i + 0.5) / frame_size)) * gain
    for c = 1, width do
      window[i * width + c] = v
    end
  end
  windows[size] = window
  return window
end

-- The energy of `count` samples, summed up, as the search for the start needs it. Each of them is
-- the sum of `thin` ones in the list. differences: of the steps from one to the next (what is high
-- counts more), else of the samples as they are, without their middle
local function sum_energy(job, samples, count, thin, differences)
  local width = job.width
  local right_gain = width > 1 and job.right_gain or 0
  local energy, sum = { [0] = 0 }, 0
  local last = 0
  if differences then
    last = (samples[1] + right_gain * samples[2]) * thin
  else
    for i = 1, count * thin * width, 7 * width do
      last = last + samples[i] + right_gain * samples[i + 1]
    end
    last = last / ((count * thin - 1) // 7 + 1) * thin
  end
  local k = 1 + width
  for i = 1, count do
    local v = samples[k] + right_gain * samples[k + 1]
    k = k + width
    for _ = 2, thin do
      v = v + samples[k] + right_gain * samples[k + 1]
      k = k + width
    end
    local d = v - last
    sum = sum + d * d + 1e-12
    energy[i] = sum
    if differences then
      last = v
    end
  end
  return energy
end

-- A pass is one run over the frames of a block: what is known of each frame while it goes on.
-- rest(): called often, comes back when there is time again
local function new_pass(job, first_frame, end_frame, rest)
  local edges = {}
  for k = 1, BANDS + 1 do
    edges[k] = min(BAND_EDGES[k], job.frame_size // 2)
  end
  local nothing = {}
  for k = 1, BANDS do
    nothing[k] = 0
  end
  return {
    job = job,
    rest = rest,
    first_wanted = first_frame, -- the hits of these frames are wanted,
    last_wanted = end_frame - 1,
    first = max(0, first_frame - WARM_UP), -- these are heard
    last = min(job.frame_count - 1, end_frame + 3),
    window = soft_window(job.frame_size, job.width),
    edges = edges,
    levels = {}, -- [frame] = its bands in dB above the floor
    loudest = {}, -- [frame] = the loudest of it and the three frames before, for each band
    rises = {}, -- [frame] = how much louder it is than what was before
    before_file = nothing, -- what the first frames of the file are compared with
    thin = max(1, floor(job.rate / 44100)), -- samples taken together to look for a start
    read_from = 0, -- the samples in the buffer: the first one, and how many
    read_count = 0,
    hits = {},
  }
end

-- The bands of a frame in dB above the floor. Second value: the energy of the highest band. A
-- broken sample is in all bands, also in that one, where music has little
local function frame_levels(pass, frame)
  local job = pass.job
  local size, width = job.frame_size, job.width
  local buffer, spectrum = job.samples_buffer, job.spectrum
  local first = frame * job.hop - size // 2 - pass.read_from
  if first >= 0 and first + size <= pass.read_count then
    spectrum.copy(buffer, first * width + 1, size * width, 1)
  else
    -- before the beginning of the file its first sample is held, behind its end the last one
    local held = {}
    for i = 0, size - 1 do
      local k = max(0, min(pass.read_count - 1, first + i)) * width
      for c = 1, width do
        held[i * width + c] = buffer[k + c]
      end
    end
    spectrum.copy(held, 1, size * width, 1)
  end
  spectrum.multiply(pass.window)
  if width == 1 then
    spectrum.fft_real(size, true)
  else
    spectrum.fft(size, true)
  end
  spectrum.multiply(spectrum)

  local edges = pass.edges
  local lines = spectrum.table(2 * edges[1] + 1, 2 * (edges[BANDS + 1] - edges[1]))
  local base = exp((level_around(job, frame * job.hop / job.rate) - FLOOR) / DB)
  local levels, i, sum = {}, 1, 0
  for k = 1, BANDS do
    -- of the wide bands every second or fourth line is enough (a line is two numbers)
    local stride = 8
    if k < 13 then
      stride = 2
    elseif k < 20 then
      stride = 4
    end
    local stop = i + 2 * (edges[k + 1] - edges[k])
    sum = 0
    for n = i, stop - 1, stride do
      sum = sum + lines[n] + lines[n + 1]
    end
    i = stop
    levels[k] = DB * log(1 + sum * stride / 2 / base)
  end
  return levels, sum
end

-- the levels of the frames `from` to `to`, whose samples are in the buffer
local function measure_levels(pass, from, to)
  local mended = false
  for frame = from, to do
    local levels, highest_band = frame_levels(pass, frame)
    -- written like this because a broken sum may be no number
    if not (highest_band < 1) and not mended then
      mended = true
      silence_broken(pass.job, pass.read_count, pass.rest)
      -- the frames before may have the broken sample at their soft end
      for i = from, frame do
        levels = frame_levels(pass, i)
        pass.levels[i] = levels
        pass.rest()
      end
    end
    pass.levels[frame] = levels
    pass.rest()
  end
end

-- The file begins. With a sound: that is a hit. With the noise of a room, that is something quiet
-- that goes on like that: then this noise is what was before
local function judge_beginning(pass, last_frame)
  local far = min(last_frame, 60)
  local from = min(far, 20)
  local noise, sum = {}, 0
  for k = 1, BANDS do
    local total = 0
    for frame = from, far do
      total = total + pass.levels[frame][k]
    end
    noise[k] = total / (far - from + 1) + 3
    sum = sum + exp(noise[k] / DB)
  end
  if far > 20 and DB * log(sum) < FLOOR - 20 then
    pass.before_file = noise
  end
end

-- how much louder a frame is than what was before it, on average of all bands
local function measure_rise(pass, frame)
  local levels, loudest, before = pass.levels, pass.loudest, pass.before_file
  local now = levels[frame]
  local one, two, three =
    levels[frame - 1] or before, levels[frame - 2] or before, levels[frame - 3] or before
  local of_four = {}
  loudest[frame] = of_four
  for k = 1, BANDS do
    local most, v = now[k], one[k]
    if v > most then
      most = v
    end
    v = two[k]
    if v > most then
      most = v
    end
    v = three[k]
    if v > most then
      most = v
    end
    of_four[k] = most
  end
  -- together these reach back over 4 frames (upper bands) or 11 (lower ones), the newest of them
  -- two frames ago
  local near, middle, far =
    loudest[frame - 2] or before, loudest[frame - 6] or before, loudest[frame - 9] or before
  local rise = 0
  for k = 1, LOW_BANDS do
    local most, v = near[k], middle[k]
    if v > most then
      most = v
    end
    v = far[k]
    if v > most then
      most = v
    end
    v = now[k]
    if v > most then
      rise = rise + v - most
    end
  end
  -- the three highest bands also for themselves: a hi-hat under a snare that still rings is only
  -- there
  local rise_on_top = 0
  for k = LOW_BANDS + 1, BANDS do
    local most, v = near[k], now[k]
    if v > most then
      rise = rise + v - most
      if k > BANDS - 3 then
        rise_on_top = rise_on_top + v - most
      end
    end
  end
  pass.rises[frame] = max(rise / BANDS, rise_on_top * 0.1)
end

-- does this frame rise more than the three on each side? Of two alike the first one counts
local function is_top(rises, frame)
  local rise = rises[frame]
  if not rise or rise < LEAST_RISE then
    return false
  end
  for i = frame - 3, frame + 3 do
    local other = rises[i]
    if other and (other > rise or other == rise and i < frame) then
      return false
    end
  end
  return true
end

-- the energy of `count` samples from sample `first` of the source on, see sum_energy
local function energy_from(pass, first, count, thin, differences)
  local job = pass.job
  local width = job.width
  local at, size = (first - 1 - pass.read_from) * width + 1, (count * thin + 1) * width + 1
  local energy = sum_energy(job, job.samples_buffer.table(at, size), count, thin, differences)
  if not (energy[count] < BROKEN * BROKEN * 8 * thin * thin) then
    silence_broken(job, pass.read_count, pass.rest)
    energy = sum_energy(job, job.samples_buffer.table(at, size), count, thin, differences)
  end
  return energy
end

-- The start of the hit in a frame, as a sample of the source, and how loud it is in dB against the
-- loudest of the seconds around (nil for a very weak one)
local function locate(pass, frame)
  local job, thin = pass.job, pass.thin
  local rate = job.rate
  local ms = rate / 1000
  local centre = frame * job.hop
  local read_end = min(job.sample_count, pass.read_from + pass.read_count)
  -- the samples around: from 31 ms before the frame to 18 after. The start may lie between 18
  -- before and 12 after
  local earliest = max(1, centre - floor(18 * ms))
  local first = max(1, earliest - floor(13 * ms))
  local count = (min(read_end, centre + floor(18 * ms)) - first) // thin
  local from, to = (earliest - first) // thin + 1, (earliest - first + floor(30 * ms)) // thin
  local place, sudden =
    find_start(energy_from(pass, first, count, thin, true), from, to, rate / thin)
  -- hardly to be seen in the differences: a drum under a cymbal is low. So the samples as they are
  if sudden < 8 then
    local place2, sudden2 =
      find_start(energy_from(pass, first, count, thin, false), from, to, rate / thin)
    if sudden2 > max(4, sudden) * 1.5 then
      place = place2
    end
  end
  local start = first + (place - 1) * thin
  -- the second look is not worth it for what only the highest sense brings
  if not (pass.rises[frame] > WORTH_A_LOOK) then
    return start, nil
  end

  thin = 4 * thin
  first = max(1, start - floor((sudden < STICK and 62 or 17) * ms))
  count = (min(read_end, start + floor(22 * ms)) - first) // thin
  local last_hit = pass.hits[#pass.hits]
  local last_place = -huge
  if last_hit then
    last_place = floor((last_hit.s * rate - first) / thin + 1.5)
  end
  local loud
  place, loud = look_again(
    energy_from(pass, first, count, thin, false),
    (start - first) // thin + 1,
    sudden,
    last_place,
    rate / thin
  )
  if abs(place - (start - first) // thin - 1) > 2 * ms // thin then
    start = first + (place - 1) * thin
  end
  local level = DB * log(loud / (2 * ms / thin) / thin ^ 2) - level_around(job, centre / rate)
  return start, level
end

-- hears the frames first_frame to end_frame - 1 and gives their hits
local function hear_frames(job, first_frame, end_frame, rest)
  local pass = new_pass(job, first_frame, end_frame, rest)
  local half_frame, margin = job.frame_size // 2, floor(MARGIN * job.rate)
  for from = pass.first, pass.last, PART do
    local to = min(pass.last, from + PART - 1)
    -- samples: from a margin before the first frame to a margin after the last
    pass.read_from = max(0, from * job.hop - half_frame - margin)
    local read_end = min(job.sample_count, to * job.hop + half_frame + margin)
    pass.read_count = read_samples(job, pass.read_from, read_end - pass.read_from)
    rest()
    if pass.read_count == 0 then
      break
    end

    measure_levels(pass, from, to)
    if from == 0 then
      judge_beginning(pass, to)
    end
    for frame = from, to do
      measure_rise(pass, frame)
      if frame % 16 == 0 then
        rest()
      end
    end

    -- a frame can be judged when the three behind it are known
    local judged = to == pass.last and to or to - 3
    for frame = max(first_frame, from - 3), min(judged, pass.last_wanted) do
      if is_top(pass.rises, frame) then
        local start, level = 0, nil
        if frame > 1 then
          start, level = locate(pass, frame)
        end
        local rise = pass.rises[frame]
        pass.hits[#pass.hits + 1] =
          { s = start / job.rate, v = rise / (rise + HALF_RISE), l = level }
      end
      rest()
    end
    for frame = from - PART, to - WARM_UP do
      pass.levels[frame], pass.loudest[frame] = nil, nil
    end
  end
  return pass.hits
end

-- ---------------- Jobs ----------------
-- A job is one question: the hits of a source, or of a part of it. For the caller: done,
-- progress (0..1), fault (text, when it cannot be read) and hits.
local Job = {}
Job.__index = Job

-- the hits of all blocks in one list, two that turned out to be one place only once
local function collect_hits(job)
  local all = {}
  for block = job.first_block, job.last_block do
    for _, hit in ipairs(job.memory.blocks[block] or {}) do
      if hit.s >= job.from and hit.s <= job.to then
        local last = all[#all]
        if last and hit.s - last.s < SAME_HIT then
          last.v = max(last.v, hit.v)
          last.l = last.l and hit.l and max(last.l, hit.l) or last.l or hit.l
        else
          all[#all + 1] = { s = hit.s, v = hit.v, l = hit.l }
        end
      end
    end
  end
  return all
end

local function finish(job)
  job.hits = collect_hits(job)
  job.done = true
  job.progress = 1
  job.raw, job.samples_buffer, job.spectrum, job.thread = nil, nil, nil, nil
  forget_least_used()
end

local function fail(job, why)
  job.fault = why
  job.done = true
  job.hits = {}
end

-- runs as a coroutine, see Job:step
local function hear_blocks(job, rest)
  local memory = job.memory
  for block = job.first_block, job.last_block do
    if not memory.blocks[block] then
      local end_frame = min(job.frame_count, (block + 1) * BLOCK)
      local hits = hear_frames(job, block * BLOCK, end_frame, rest)
      memory.blocks[block] = hits
      memory.count = memory.count + #hits
    end
    job.next_block = block + 1
    rest()
  end
end

local function all_blocks_heard(job)
  for block = job.first_block, job.last_block do
    if not job.memory.blocks[block] then
      return false
    end
  end
  return true
end

-- the size of a frame: the power of two that lasts between 15 and 30 ms
local function frame_size_for(rate)
  local size = 1024
  while rate / size > 66 do
    size = size * 2
  end
  while rate / size < 33 and size > 64 do
    size = size // 2
  end
  return size
end

local function make_buffers(job)
  local most_samples = PART * job.hop + job.frame_size + 2 * ceil(MARGIN * job.rate) + 8
  job.raw = r.new_array(max(most_samples * job.channels * 2, 2000 * job.channels) + 8)
  job.width = min(job.picked and #job.picked or job.channels, 2)
  job.samples_buffer = r.new_array(most_samples * job.width + 8)
  job.spectrum = r.new_array(job.frame_size * job.width)
end

-- source: a PCM_source. from, to: only this part of it (seconds), nil: all. picked: a list of one or
-- two channels, only these are listened to, nil: all. From the memory when this source was heard
-- already
function ear.job(source, from, to, picked)
  local job = setmetatable({ source = source, hits = {}, progress = 0, done = false }, Job)
  if not is_valid(source) then
    fail(job, "The audio is not there any more")
    return job
  end
  local kind = r.GetMediaSourceType(source, "")
  local length, in_beats = r.GetMediaSourceLength(source)
  local rate = floor(r.GetMediaSourceSampleRate(source) + 0.5)
  local channels = r.GetMediaSourceNumChannels(source)
  if kind == "MIDI" or kind == "MIDIPOOL" or in_beats then
    fail(job, "This is not audio")
    return job
  end
  if rate <= 0 or length <= 0 or channels <= 0 then
    fail(job, "The file is missing or offline")
    return job
  end

  if picked and #picked == 0 then
    job.done, job.progress = true, 1 -- silence
    return job
  end

  job.length, job.rate, job.channels, job.picked = length, rate, channels, picked
  job.sample_count = floor(length * rate + 0.5)
  job.frame_size = frame_size_for(rate)
  job.hop = job.frame_size // 4
  -- a frame that hangs over the end would hear the cut as a hit
  job.frame_count = max(1, (job.sample_count - job.frame_size // 2) // job.hop + 1)
  job.second_levels, job.level_pair = {}, {}
  make_buffers(job)
  local first_samples =
    r.PCM_Source_GetPeaks(source, rate, 0, channels, min(64, job.sample_count), 0, job.raw)
  if first_samples & COUNT_BITS == 0 then
    fail(job, "The file cannot be read")
    return job
  end

  -- this makes REAPER look at the file again, before its sound gets a name
  job.name = source_name(source, length, channels)
  peaks_known[job.name] = nil
  build_peaks(source, job.name, 0)
  local key = sound_name(source, length, rate, channels, picked)
  local memory = heard[key]
  if not memory then
    memory = { blocks = {}, count = 0 }
    heard[key] = memory
  end
  job.memory = memory
  mark_used(memory)

  job.from, job.to = max(0, from or 0), min(length, to or length)
  local blocks_per_second = rate / job.hop
  job.first_block = max(0, floor((job.from - 0.05) * blocks_per_second / BLOCK))
  job.last_block =
    min((job.frame_count - 1) // BLOCK, floor((job.to + 0.05) * blocks_per_second / BLOCK))
  job.next_block = job.first_block
  if all_blocks_heard(job) then
    finish(job)
  end
  return job
end

-- works for about that many seconds; true when all is done
function Job:step(seconds)
  if self.done then
    return true
  end
  if not is_valid(self.source) then
    fail(self, "The audio is not there any more")
    return true
  end
  local stop = r.time_precise() + (seconds or 0.008)
  if not self.thread then
    if not build_peaks(self.source, self.name, seconds or 0.008) then
      return false
    end
    self.thread = coroutine.create(function()
      hear_blocks(self, function()
        if r.time_precise() >= self.stop then
          coroutine.yield()
        end
      end)
    end)
  end
  self.stop = stop
  -- call: what the coroutine wants to have called for it, see read_peaks. It may have been left
  -- over when the time was up
  local ok, call = true, self.call
  repeat
    if call then
      ok, call = coroutine.resume(self.thread, call())
    else
      ok, call = coroutine.resume(self.thread)
    end
  until not call or not ok or r.time_precise() >= stop
  if not ok then
    self.done = true
    error(call, 0)
  end
  self.call = call
  if coroutine.status(self.thread) == "dead" then
    finish(self)
    return true
  end
  self.progress = (self.next_block - self.first_block) / (self.last_block - self.first_block + 1)
  return false
end

-- ---------------- Which hits count ----------------
-- The strength that a hit needs at a sense of 0 to 100. At 0 only what is as sudden as it gets, at
-- 100 a rise of 0.4 dB, the least that is a candidate
function ear.limit(sense)
  sense = max(0, min(100, sense or 50))
  local strict = 50 - sense
  local curve
  if strict > 0 then
    curve = strict * (0.0173 + 0.000733 * strict)
  else
    curve = strict * 0.0243
  end
  local rise = 1.35 * exp(curve)
  return rise / (rise + HALF_RISE)
end

function ear.pick(hits, sense)
  local picked, limit = {}, ear.limit(sense)
  for _, hit in ipairs(hits) do
    if hit.v >= limit then
      picked[#picked + 1] = hit
    end
  end
  return picked
end

-- in dB; guessed from the strength when it is not known
local function loudness(hit)
  return hit.l or 25 * (hit.v - 1)
end

-- The hits of several sources that sound together (drums with many microphones), their times
-- already on one time line. What lies closer than 12 ms is one hit, with the strength of the
-- strongest.
-- Its time comes from the first that is at most 12 dB quieter than the loudest of them, each as
-- loud as it is within its own microphone (l): what only leaks into one does not decide.
-- And like in a single source, something 12 dB quieter up to 18 ms before or after belongs to the
-- loud one
function ear.merge(lists)
  local all, merged = {}, {}
  for _, hits in ipairs(lists) do
    for _, hit in ipairs(hits) do
      all[#all + 1] = hit
    end
  end
  table.sort(all, function(a, b)
    if a.s ~= b.s then
      return a.s < b.s
    end
    return loudness(a) > loudness(b)
  end)
  -- of the group that is being put together: its first hit, and the one that gives the time so far
  local first, leader
  for _, hit in ipairs(all) do
    local group = merged[#merged]
    local gap, louder_by = huge, 0
    if group then
      gap = hit.s - first.s
      louder_by = loudness(hit) - loudness(leader)
    end
    if gap < SAME_HIT or gap < SAME_HIT_LOUDER and abs(louder_by) >= MUCH_LOUDER then
      group.v = max(group.v, hit.v)
      if louder_by >= MUCH_LOUDER then
        group.s, group.l, leader = hit.s, hit.l, hit
      end
    else
      merged[#merged + 1] = { s = hit.s, v = hit.v, l = hit.l }
      first, leader = hit, hit
    end
  end
  return merged
end

-- ---------------- The waveform ----------------
-- REAPER's own peaks are used where they are fine enough, else the samples. Until a file has some,
-- a wide view of it is empty.
local pictures = {} -- the last ones: [name] = {highs, lows, time}
local picture_buffer -- one for all calls, it only grows

-- broken samples: none for what is no number, as high as the window for what is too large
local function mend_for_picture(samples)
  for i = 1, #samples do
    local v = samples[i]
    if not (v > -BROKEN and v < BROKEN) then
      if v >= BROKEN then
        samples[i] = 1
      elseif v <= -BROKEN then
        samples[i] = -1
      else
        samples[i] = 0
      end
    end
  end
end

-- fills the buffer with samples or peaks; tells how many came
local function read_for_picture(source, rate, start, channels, count)
  local size = count * channels * 2
  if not picture_buffer or #picture_buffer < size then
    picture_buffer = r.new_array(max(size, 16384))
  end
  local got = r.PCM_Source_GetPeaks(source, rate, start, channels, count, 0, picture_buffer)
  return (got or 0) & COUNT_BITS
end

-- Close up: the samples themselves. Between two of them the line goes straight, and a column has
-- all that the line passes in it
local function columns_from_samples(view, highs, lows)
  local rate, channels = view.rate, view.channels
  local first = max(0, floor(view.from * rate) - 1)
  local count = ceil(view.to * rate) + 2 - first
  if count <= 0 or first >= view.length * rate then
    return
  end
  local got = read_for_picture(view.source, rate, first / rate, channels, count)
  if got == 0 then
    return
  end
  local samples = picture_buffer.table(1, got * channels)
  local step = view.column * rate -- samples of a column
  mend_for_picture(samples)
  for n = 1, view.picked and #view.picked or channels do
    local c = view.picked and view.picked[n] or n
    for i = 1, view.count do
      -- the sides of the column, in samples from the first one that was read
      local x1, x2 = view.from * rate + (i - 1) * step - first, view.from * rate + i * step - first
      if x2 > 0 and x1 < got - 1 or x1 >= 0 and x1 < got then
        x1, x2 = max(0, x1), min(got - 1, max(0, x2))
        local k1, k2 = floor(x1), floor(x2)
        local a, b = samples[k1 * channels + c], samples[min(got - 1, k1 + 1) * channels + c]
        local v = a + (b - a) * (x1 - k1)
        local high, low = v, v
        for k = k1 + 1, k2 do
          v = samples[k * channels + c]
          if v > high then
            high = v
          elseif v < low then
            low = v
          end
        end
        a, b = samples[k2 * channels + c], samples[min(got - 1, k2 + 1) * channels + c]
        v = a + (b - a) * (x2 - k2)
        if v > high then
          high = v
        elseif v < low then
          low = v
        end
        if n == 1 or high > highs[i] then
          highs[i] = high
        end
        if n == 1 or low < lows[i] then
          lows[i] = low
        end
      end
    end
  end
end

-- From further away: REAPER's peaks. False while they are not there yet
local function columns_from_peaks(view, highs, lows)
  local column, channels = view.column, view.channels
  -- The columns before the source, and how many lie in it. Where the source begins inside a column,
  -- the columns are moved by up to half of one: else its first hit would be lost
  local before = max(0, floor(-view.from / column + 0.5))
  local start = max(0, view.from + before * column)
  local count = min(view.count - before, ceil((view.length - start) / column - 1e-9))
  if count <= 0 then
    return true
  end
  -- so many a second REAPER takes from the samples at once
  local from_samples = 1 / column >= 500
  if not from_samples and not build_peaks(view.source, view.name, 0.003) then
    return false
  end
  local got = read_for_picture(view.source, 1 / column, start, channels, count)
  if got == 0 then
    return true
  end
  -- all maxima, then all minima
  local peaks, minima = picture_buffer.table(1, count * channels * 2), count * channels
  mend_for_picture(peaks)
  for n = 1, view.picked and #view.picked or channels do
    local c = view.picked and view.picked[n] or n
    for i = 1, got do
      local k = (i - 1) * channels + c
      local high, low = peaks[k], peaks[minima + k]
      if n == 1 or high > highs[before + i] then
        highs[before + i] = high
      end
      if n == 1 or low < lows[before + i] then
        lows[before + i] = low
      end
    end
  end
  return true
end

local function keep_picture(key, picture)
  pictures[key] = picture
  local oldest, count = nil, 0
  for name, other in pairs(pictures) do
    count = count + 1
    if not oldest or other.time < pictures[oldest].time then
      oldest = name
    end
  end
  if count > MOST_PICTURES then
    pictures[oldest] = nil
  end
end

-- `count` columns between two times of the source: maxima, minima (of all channels or the picked
-- ones, so nothing is lost where they differ), and true when that is final, false while the peaks are not there yet.
-- The lists belong to the ear, do not change them
function ear.wave(source, from, to, count, picked)
  count = floor(count)
  local highs, lows = {}, {}
  for i = 1, count do
    highs[i], lows[i] = 0, 0
  end
  if count < 1 or not (to > from) or not is_valid(source) then
    return highs, lows, true
  end
  local length, in_beats = r.GetMediaSourceLength(source)
  local rate, channels = r.GetMediaSourceSampleRate(source), r.GetMediaSourceNumChannels(source)
  if in_beats or rate <= 0 or channels <= 0 or length <= 0 then
    return highs, lows, true
  end

  local name = source_name(source, length, channels)
  local key = ("%s %.12g %.12g %d %s"):format(name, from, to, count, channels_name(picked))
  local now = r.time_precise()
  local known = pictures[key]
  if known and now - known.time < PICTURE_LIFE then
    return known.highs, known.lows, true
  end

  local view = {
    source = source,
    name = name,
    length = length,
    rate = rate,
    channels = channels,
    picked = picked,
    from = from,
    to = to,
    count = count,
    column = (to - from) / count, -- seconds
  }
  local done = true
  if view.column * rate < 6 then
    columns_from_samples(view, highs, lows)
  else
    done = columns_from_peaks(view, highs, lows)
  end
  if done then
    keep_picture(key, { highs = highs, lows = lows, time = now })
  end
  return highs, lows, done
end

return ear
