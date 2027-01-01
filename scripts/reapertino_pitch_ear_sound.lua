-- Brings the samples for the ear of Flex Pitch to a lower rate of about 12 kHz. A part of
-- reapertino_pitch_ear.lua, which gets them from reapertino_ear_reader.lua.
--
-- The lower rate is made with REAPER's fast Fourier transform: a chunk of samples is transformed, and
-- only the lower part of its spectrum is turned back. The loudness is made in the same way, from the
-- squares of the samples.
local r = reaper
local floor, ceil, max = math.floor, math.ceil, math.max
local sound = {}

-- Samples that are brought to the lower rate at once. A quarter at each end is thrown away. REAPER's
-- transform takes no more
local CHUNK = 32768
local USED, SIDE = CHUNK // 2, CHUNK // 4
-- the lower rate is below this, and the values of the loudness are so many times fewer
local LOW_RATE_BELOW, ENVELOPE_STEP = 20000, 32
local GRID = 1024 -- a chunk begins at a multiple of so many samples

-- ---------------- The listener ----------------
-- What the ear needs while it listens to a source:
--   reader         see reapertino_ear_reader.lua
--   rate, width    those of the reader: samples in a second; 1: one channel, 2: pairs of a left and a
--                  right one
--   divisor, low_rate            the lower rate is so many times lower
--   env_divisor, env_rate        the same for the loudness
--   chunk, squares the samples of a chunk, and their squares
--   low            array: the sound at the lower rate
--   env            table: its loudness, see sound.lower
--   low_filter, env_filter       see below
--   short, middle, long          see reapertino_pitch_ear_frames.lua
function sound.listener(reader)
  local rate, divisor = reader.rate, 1
  while rate / divisor >= LOW_RATE_BELOW do
    divisor = divisor * 2
  end
  return {
    reader = reader,
    rate = rate,
    width = reader.width,
    divisor = divisor,
    low_rate = rate / divisor,
    env_divisor = ENVELOPE_STEP * divisor,
    env_rate = rate / (ENVELOPE_STEP * divisor),
  }
end

-- ---------------- Filters ----------------
-- from 0 to 1 without a corner
local function smooth_step(x)
  if x <= 0 then
    return 0
  elseif x >= 1 then
    return 1
  end
  return 0.5 - 0.5 * math.cos(math.pi * x)
end

-- What is taken of the spectrum of a chunk, for its first `size` samples: gain(hz). Pairs of numbers, as
-- the spectrum has them. With two channels the negative frequencies follow behind the positive ones
local function make_filter(listener, size, gain)
  local hz = listener.rate / CHUNK
  local values = {}
  for k = 0, size // 2 - 1 do
    local v = gain(k * hz) / CHUNK / (listener.width == 1 and 2 or 1)
    values[2 * k + 1], values[2 * k + 2] = v, v
  end
  if listener.width == 2 then
    for k = 1, size // 2 - 1 do
      local positive, negative = 2 * k + 1, 2 * (size - k) + 1
      values[negative], values[negative + 1] = values[positive], values[positive]
    end
    values[size + 1], values[size + 2] = 0, 0
  end
  return r.new_array(values)
end

-- makes the arrays and filters. seconds: so much sound.lower is asked for at once
function sound.prepare(listener, seconds)
  local low_rate = listener.low_rate
  listener.chunk = r.new_array(CHUNK * listener.width)
  listener.squares = r.new_array(CHUNK * listener.width)
  listener.low = r.new_array(ceil(seconds * low_rate) + CHUNK)
  -- all from 15 Hz to nearly half the lower rate, softly cut
  listener.low_filter = make_filter(listener, CHUNK // listener.divisor, function(hz)
    return smooth_step((hz - 15) / 25) * smooth_step((low_rate * 0.5 - hz) / (low_rate * 0.07))
  end)
  -- for the loudness only what is slower than about 40 Hz, or else the waves of a bass would be in it
  listener.env_filter = make_filter(listener, CHUNK // listener.env_divisor, function(hz)
    return math.exp(-2 * (math.pi * 0.0055 * hz) ^ 2)
  end)
end

-- ---------------- The lower rate ----------------
-- The spectrum of the squares of the chunk, in listener.squares. False: the sum cannot be right, there
-- are broken samples
local function square(listener)
  local MOST = 40 * CHUNK
  local squares, width = listener.squares, listener.width
  squares.copy(listener.chunk, 1, CHUNK * width, 1)
  squares.multiply(squares)
  if width == 1 then
    squares.fft_real(CHUNK, true)
    return squares[1] < MOST
  end
  squares.fft(CHUNK, true)
  local is_good = squares[1] + squares[2] < MOST
  -- the negative frequencies behind the positive ones
  local size = CHUNK // listener.env_divisor
  squares.copy(squares, (CHUNK - size // 2) * 2 + 1, size, size + 1)
  return is_good
end

-- the values of the loudness for the used part of the chunk, not finished yet. One or two for each
local function slow_squares(listener)
  local squares, width = listener.squares, listener.width
  local size = CHUNK // listener.env_divisor
  squares.multiply(listener.env_filter)
  if width == 1 then
    squares[2] = 0
    squares.ifft_real(size, true)
  else
    squares.ifft(size, true)
  end
  return squares.table(size * width // 4 + 1, size * width // 2)
end

-- turns the lower part of the spectrum of one channel back
local function lower_one(listener, to)
  local chunk, size = listener.chunk, CHUNK // listener.divisor
  chunk.multiply(listener.low_filter)
  chunk[1], chunk[2] = 0, 0
  chunk.ifft_real(size, true)
  listener.low.copy(chunk, size // 4 + 1, size // 2, to)
end

-- The same for two channels, and their middle. When one side cancels the other one out, only the left
-- one is taken
local function lower_two(listener, to)
  local chunk, size = listener.chunk, CHUNK // listener.divisor
  chunk.copy(chunk, (CHUNK - size // 2) * 2 + 1, size, size + 1)
  chunk.multiply(listener.low_filter)
  chunk.ifft(size, true)
  local values, middle = chunk.table(size // 2 + 1, size), {}
  local power_of_both, power_of_each = 0, 0
  for i = 1, size, 2 do
    local x, y = values[i], values[i + 1]
    power_of_each = power_of_each + x * x + y * y
    x = x + y
    power_of_both = power_of_both + x * x
    middle[(i + 1) // 2] = x * 0.5
  end
  if power_of_both < 0.1 * power_of_each then
    for i = 1, size, 2 do
      middle[(i + 1) // 2] = values[i]
    end
  end
  listener.low.copy(middle, 1, size // 2, to)
end

-- Makes listener.low, the sound from this second on at the lower rate, and listener.env, its loudness as
-- power. Both are long enough for so many seconds. Gives the time of their first value
function sound.lower(listener, from, seconds, rest)
  local reader, width, chunk = listener.reader, listener.width, listener.chunk
  local first = floor(from * listener.rate / GRID) * GRID
  local low_size, env_size = USED // listener.divisor, USED // listener.env_divisor
  local env, count = {}, 0
  for c = 0, ceil(((from + seconds) * listener.rate - first) / USED) - 1 do
    local got = reader:read(first + c * USED - SIDE, CHUNK, chunk)
    local to = c * low_size + 1
    rest()
    if got == 0 then
      listener.low.clear(0, to, low_size)
      for i = 1, env_size do
        env[count + i] = 0
      end
      count = count + env_size
    else
      if not square(listener) then
        reader:silence_broken(chunk, CHUNK, rest)
        square(listener)
      end
      local values = slow_squares(listener)
      rest()
      if width == 1 then
        chunk.fft_real(CHUNK, true)
      else
        chunk.fft(CHUNK, true)
      end
      -- a recording may lie beside zero, that is no loudness
      local x, y = chunk[1] / got, chunk[2] / got
      local zero = width == 1 and x * x / 4 or (x * x + y * y) / 2
      for i = 1, #values, width do
        local power = width == 1 and values[i] or (values[i] + values[i + 1]) / 2
        count = count + 1
        env[count] = max(0, power - zero)
      end
      rest()
      if width == 1 then
        lower_one(listener, to)
      else
        lower_two(listener, to)
      end
    end
    rest()
  end
  listener.env = env
  return first / listener.rate
end

return sound
