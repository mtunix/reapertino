-- One frame of the sound: which pitches can it have? And do its partials belong to one note or to two? A
-- part of reapertino_pitch_ear.lua.
--
-- How like itself the sound is after a time, the lag: 1 at each multiple of its period. That is the
-- autocorrelation of a windowed frame, divided by the one of the window (Boersma 1993), made with
-- REAPER's fast Fourier transform.
--
-- Three lengths of frames are used: a short one (32 ms) that follows vibrato and fast runs, for all that
-- is above 92 Hz, and longer ones (50 and 80 ms) for the low notes, whose waves are too long for it.
local part = ...
local r = reaper
local floor, ceil, max, min = math.floor, math.ceil, math.max, math.min
local units = part("units")
local frames = {}

local SILENT = 1e-12 -- a frame with less power than this

-- ---------------- The three lengths ----------------
-- seconds
-- lowest, highest   pitch in Hz
-- finer             the lags are so many times finer than the samples
-- dark              above this frequency less and less counts: there a voice is mostly breath
-- has_rumble        false: what rumbles below 50 Hz does not count
frames.LOWEST, frames.HIGHEST = 38, 1650
local SHORT = { seconds = 0.032, lowest = 92, highest = frames.HIGHEST, finer = 4, dark = 2500 }
local MIDDLE = { seconds = 0.050, lowest = 58, highest = 104, finer = 2, dark = 2000 }
local LONG = { seconds = 0.080, lowest = frames.LOWEST, highest = 72, finer = 1, dark = 1500 }
SHORT.has_rumble, MIDDLE.has_rumble, LONG.has_rumble = false, true, true

-- A hiss is like itself after a wave or two, but no longer after so many seconds
local FAR = 0.009

-- Turns a frame, tool.size numbers, into its likeness with itself
local function correlate(tool, array)
  array.fft_real(tool.size, true)
  array.multiply(array)
  array.convolve(tool.add_pairs, 1, tool.size, 1)
  array.multiply(tool.weights, 1, tool.size, 1)
  array[2] = 0
  if tool.fine_size > tool.size then
    array.clear(0, tool.size + 1, tool.fine_size - tool.size)
  end
  array.ifft_real(tool.fine_size, true)
end

-- What is needed to look at frames of one length:
--   width        samples of a frame at the lower rate
--   size         with the silence behind it that a transform needs
--   fine_size    after it was made finer
--   array        for all the work
--   window       see above
--   add_pairs    see below
--   weights      of the frequencies
--   first, count which lags are looked at
--   rate         lags in a second
--   far          lags after which a hiss is no longer like itself
--   norm         [lag] = what the window alone would give, turned over
--   full         the power of the window
local function make_tool(length, low_rate)
  local width = floor(length.seconds * low_rate / 2) * 2
  local last_lag = ceil(low_rate / length.lowest) + 2
  local size = 256
  while size < width + last_lag * 0.9 do
    size = size * 2
  end
  local tool = { width = width, size = size, fine_size = size * length.finer }
  tool.array = r.new_array(tool.fine_size)

  local values = {}
  for i = 1, width do
    values[i] = 0.5 - 0.5 * math.cos(2 * math.pi * (i - 0.5) / width)
  end
  tool.window = r.new_array(values)

  -- the squares x, y of a pair are to be added up: (x + iy)(1 - i) = x + y + i(y - x)
  tool.add_pairs = r.new_array(size)
  for i = 1, size, 2 do
    tool.add_pairs[i], tool.add_pairs[i + 1] = 1, -1
  end

  values = {}
  for k = 0, size // 2 - 1 do
    local hz = k * low_rate / size
    values[2 * k + 1], values[2 * k + 2] = 1 / (1 + (hz / length.dark) ^ 4), 0
  end
  tool.weights = r.new_array(values)
  tool.weights[1] = 1

  tool.first = max(2, floor(low_rate * length.finer / length.highest) - 2)
  tool.count = last_lag * length.finer - tool.first
  tool.rate = low_rate * length.finer
  tool.far = FAR * tool.rate

  -- the likeness of the window with itself
  local array = tool.array
  array.clear()
  array.copy(tool.window, 1, width, 1)
  correlate(tool, array)
  tool.full = array[1]
  values = array.table(tool.first + 1, tool.count)
  for i = 1, #values do
    values[i] = tool.full / values[i]
  end
  tool.norm = r.new_array(values)

  if not length.has_rumble then
    local weights = tool.weights
    weights[1], weights[3], weights[5] = 0, 0, low_rate / size * 2 > 45 and 1 or 0
  end
  return tool
end

function frames.prepare(listener)
  listener.short = make_tool(SHORT, listener.low_rate)
  listener.middle = make_tool(MIDDLE, listener.low_rate)
  listener.long = make_tool(LONG, listener.low_rate)
end

-- puts the frame around this sample of listener.low into the array of the tool
local function take_frame(listener, tool, sample)
  local array, width = tool.array, tool.width
  array.clear(0, width + 1, tool.size - width)
  array.copy(listener.low, sample - width // 2 + 1, width, 1)
  array.multiply(tool.window, 1, width, 1)
  return array
end

-- ---------------- Candidates ----------------
-- The candidates of the frame around this sample: adds {lag in seconds, how alike} to the list. Gives
-- the power of the frame, and how much of it is bright: that of the differences from one sample to the
-- next, which an m, n, l or v takes away far more than loudness
function frames.look(listener, tool, sample, list)
  local array = take_frame(listener, tool, sample)
  correlate(tool, array)
  local power = array[1]
  if not (power > SILENT) then
    return 0, 0
  end
  local bright = power - array[2]
  local first, count, rate, far = tool.first, tool.count, tool.rate, tool.far
  array.copy(array, first + 1, count, 1)
  array.multiply(tool.norm, 1, count, 1)
  local values = array.table(1, count)
  local needed = 0.3 * power
  local x, y = values[1], values[2]
  for i = 3, #values do
    local z = values[i]
    if y > needed and y > x and y >= z then
      -- the top of the parabola through the three
      local bend = x - 2 * y + z
      local beside = (x - z) / (2 * bend)
      local lag, alike = first + i - 2 + beside, (y - (x - z) * beside / 4) / power
      -- a high tone has to be like itself after a while too, a hiss is not
      if lag < far / 3 then
        local k = floor(far // lag * lag - first + 1)
        local later =
          max(values[k] or 0, values[k + 1] or 0, values[k + 2] or 0, values[k - 1] or 0)
        alike = min(alike, later / power + 0.3)
      end
      list[#list + 1] = { lag / rate, alike }
    end
    x, y = y, z
  end
  return power / tool.full, bright / tool.full
end

-- ---------------- Partials ----------------
-- Two notes and more at once have a common period too, that of a much lower tone which nobody plays: C, E
-- and G are its 4th, 5th and 6th partial, a fifth its 2nd and 3rd. But then hardly anything is at its
-- 1st, 7th, 11th and 13th. A pitch is hollow when these have less than this share of the first 16
frames.HOLLOW = 0.0008
local RARE = { [1] = true, [7] = true, [11] = true, [13] = true }

-- And what a room does: the last note still rings under the new one, and both together have such a common
-- period as well. If nearly all is at the multiples of two numbers, and each of them has far more than
-- the rest, these are the two notes.
-- The pairs of numbers: none is a multiple of the other one, or the same pair as a smaller one
local PAIRS = {}
for b = 4, 9 do
  for a = 2, b - 1 do
    local is_smaller_pair = a == 4 and b == 6 or a == 6 and (b == 8 or b == 9)
    if b % a > 0 and not is_smaller_pair then
      PAIRS[#PAIRS + 1] = { a, b }
    end
  end
end

-- the power around bin x of a spectrum
local function power_at(spectrum, x)
  local most = 0
  for i = floor(x), floor(x) + 1 do
    local a, b = spectrum[2 * i + 1], spectrum[2 * i + 2]
    a = a * a + b * b
    if a > most then
      most = a
    end
  end
  return most
end

local function sum_of_multiples(powers, number)
  local sum = 0
  for k = number, #powers, number do
    sum = sum + powers[k]
  end
  return sum
end

-- the two notes in the powers of the partials: the pair, and the share of each. nil: it is one
local function find_two_notes(powers, sum)
  local LEAST_PARTIALS, MOST_REST = 9, 0.025
  if #powers < LEAST_PARTIALS then
    return nil, 0, 0
  end
  local least, found, share_a, share_b = MOST_REST, nil, 0, 0
  for _, pair in ipairs(PAIRS) do
    local a, b = sum_of_multiples(powers, pair[1]), sum_of_multiples(powers, pair[2])
    local both = sum_of_multiples(powers, pair[1] * pair[2])
    local rest = 1 - (a + b - both) / sum
    -- with 2 it takes more: a voice with weak odd partials looks nearly like that
    local needed = pair[1] == 2 and 6 or 3
    if rest < least and min(a, b) - both > needed * rest * sum then
      least, found, share_a, share_b = rest, pair, a / sum, b / sum
    end
  end
  return found, share_a, share_b
end

-- What the partials of this pitch (Hz) tell about the frame around this sample. Gives the share of the
-- rare partials of the first 16, that of the 1st alone, and what find_two_notes gives
function frames.partials(listener, sample, hz)
  local tool = listener.long
  local size = tool.size
  local spectrum = take_frame(listener, tool, sample)
  spectrum.fft_real(size, true)
  local all, rare, first = 1e-20, 0, 0 -- of the first 16
  local powers, sum = {}, 1e-20 -- of all below 4100 Hz
  for k = 1, 20 do
    local x = k * hz * size / listener.low_rate
    if x > size / 2 - 3 then
      break
    end
    local power = power_at(spectrum, x)
    if k <= 16 then
      all = all + power
      if k == 1 then
        first = power
      end
      if RARE[k] then
        rare = rare + power
      end
    end
    if k * hz < 4100 then
      powers[k] = power
      sum = sum + power
    end
  end
  return rare / all, first / all, find_two_notes(powers, sum)
end

return frames
