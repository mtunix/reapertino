-- The pitch without its vibrato, the centre of a note, and what a note is like. A part of
-- reapertino_pitch_ear.lua.
--
-- Here a line is a table by the number of the frame: a pitch in semitones, or false where there is none.
local part = ...
local floor, max, min, abs, huge = math.floor, math.max, math.min, math.abs, math.huge
local vibrato = {}

local FRAME = part("units").FRAME

-- what turns back less is no turning point, semitones
local LEAST_TURN = 0.12
local LONGEST_GAP = 6 -- frames without a pitch that do not end a stretch
local STRETCH_ENDS = 0 -- stands between the turning points of two stretches

-- The swings of a vibrato, from one turning point to the next: 3.7 to 10 Hz, up to 2.2 semitones up and
-- down from the middle
local LEAST_FAR, MOST_FAR = 0.15, 4.4 -- semitones
local LEAST_LONG, MOST_LONG = 9, 28 -- frames

-- ---------------- Turning points ----------------
-- the line from frame a to frame b without the smallest jitter
local function smooth(line, a, b)
  local smoothed = {}
  for i = a, b do
    local v = line[i]
    if v then
      local x, y = i > a and line[i - 1], i < b and line[i + 1]
      if x and y and abs(x - v) < 1 and abs(y - v) < 1 then
        v = (x + 2 * v + y) / 4
      end
    end
    smoothed[i] = v
  end
  return smoothed
end

-- Adds the turning points of the stretch that begins at frame i, and STRETCH_ENDS. Gives the frame
-- behind it
local function add_turns(line, turns, i, b, rest)
  local first = i
  local highest, lowest = i, i -- the frames where it was, since the last turning point
  local direction -- "up", "down", nil: not known yet
  local gap = 0
  turns[#turns + 1] = first
  while i <= b and gap <= LONGEST_GAP do
    local v = line[i]
    if v then
      gap = 0
      if v > line[highest] then
        highest = i
      end
      if v < line[lowest] then
        lowest = i
      end
      if direction ~= "down" and v < line[highest] - LEAST_TURN then
        if (direction == "up" or lowest < highest) and highest > first then
          turns[#turns + 1] = highest
        end
        direction, lowest = "down", i
      elseif direction ~= "up" and v > line[lowest] + LEAST_TURN then
        if (direction == "down" or highest < lowest) and lowest > first then
          turns[#turns + 1] = lowest
        end
        direction, highest = "up", i
      end
      if direction == "up" and v >= line[highest] then
        highest = i
      elseif direction == "down" and v <= line[lowest] then
        lowest = i
      end
    else
      gap = gap + 1
    end
    i = i + 1
    if i % 1024 == 0 then
      rest()
    end
  end
  turns[#turns + 1] = STRETCH_ENDS
  return i
end

local function find_turns(line, a, b, rest)
  local turns, i = {}, a
  while i <= b do
    if line[i] then
      i = add_turns(line, turns, i, b, rest)
    else
      i = i + 1
    end
  end
  return turns
end

-- ---------------- Which swings are a vibrato? ----------------
-- The swing from turn k to the next one, when it can be one of a vibrato: how far, and how many frames
local function swing_at(line, turns, k)
  local x, y = turns[k], turns[k + 1]
  if not x or not y or x == STRETCH_ENDS or y == STRETCH_ENDS then
    return nil
  end
  local far, long = abs(line[x] - line[y]), y - x
  if far < LEAST_FAR or far > MOST_FAR or long < LEAST_LONG or long > MOST_LONG then
    return nil
  end
  return far, long
end

-- the last turn of the chain of swings that begins at turn k, each of them like the one before
local function end_of_chain(line, turns, k, far, long)
  local last = k + 1
  while true do
    local next_far, next_long = swing_at(line, turns, last)
    local is_alike = next_far
      and next_far <= far * 2.2
      and next_far >= far / 2.2
      and next_long <= long * 1.9
      and next_long >= long / 1.9
    if not is_alike then
      return last
    end
    far, long, last = next_far, next_long, last + 1
  end
end

-- Short notes up and down stay long at their pitch and change quickly, a vibrato moves all the time
local function moves_all_the_time(line, turns, first, last)
  local still, all = 0, 0
  for k = first, last - 1 do
    local x, y = turns[k], turns[k + 1]
    local middle, half = (line[x] + line[y]) / 2, abs(line[x] - line[y]) / 2
    for i = x, y - 1 do
      if line[i] then
        all = all + 1
        if abs(line[i] - middle) > 0.6 * half then
          still = still + 1
        end
      end
    end
  end
  return still < 0.76 * all
end

-- The last swing of a chain may be the way to the next note, and the first one that from the note before.
-- Then the pitch does not come back from it, but stays beyond turn k. step: 1 at the end, -1 at the
-- beginning
local function stays_beyond(line, turns, k, step, a, b)
  local x, before, beyond = turns[k], turns[k - step], turns[k + step]
  local long, far = abs(x - before), abs(line[x] - line[before])
  if beyond and beyond ~= STRETCH_ENDS then
    return abs(line[beyond] - line[x]) < 0.45 * far or abs(beyond - x) > 2 * long
  end
  local count = 0
  for i = x, step > 0 and min(b, x + 2 * long) or max(a, x - 2 * long), step do
    if line[i] and abs(line[i] - line[x]) < 0.3 * far then
      count = count + 1
    end
  end
  return count > 1.2 * long
end

-- One swing up and down only: the end of a note whose vibrato has just begun, when it goes around the
-- pitch that was held before it
local function is_late_vibrato(line, turns, k, a)
  local HELD = 14 -- frames
  local x, y, z = turns[k], turns[k + 1], turns[k + 2]
  local middle, one, two = (line[x] + 2 * line[y] + line[z]) / 4, y - x, z - y
  local held_to = x - one * 3 // 4
  local is_even = one >= 12 and two >= 12 and max(one, two) < 1.5 * min(one, two)
  if not is_even or held_to - HELD < a then
    return false
  end
  for i = held_to, held_to - HELD, -1 do
    if not line[i] or abs(line[i] - middle) > 0.3 then
      return false
    end
  end
  return true
end

-- the vibratos between the turns: {number of the first turn, number of the last turn}
local function find_chains(line, turns, a, b)
  local chains, k = {}, 1
  while k < #turns do
    local far, long = swing_at(line, turns, k)
    if not far then
      k = k + 1
    else
      local last = end_of_chain(line, turns, k, far, long)
      if last - k >= 3 then
        if moves_all_the_time(line, turns, k, last) then
          chains[#chains + 1] = {
            stays_beyond(line, turns, k, -1, a, b) and k + 1 or k,
            stays_beyond(line, turns, last, 1, a, b) and last - 1 or last,
          }
        end
      elseif last - k == 2 and is_late_vibrato(line, turns, k, a) then
        chains[#chains + 1] = { k, last }
      end
      k = max(last - 1, k + 1)
    end
  end
  return chains
end

-- ---------------- Without the vibrato ----------------
-- the middle of the vibrato at each turn of a chain
local function middles_of(line, turns, first, last)
  local middles = {}
  for k = first + 1, last - 1 do
    local before, here, behind = line[turns[k - 1]], line[turns[k]], line[turns[k + 1]]
    middles[k] = (before + 2 * here + behind) / 4
  end
  if last - first == 1 then
    middles[first] = (line[turns[first]] + line[turns[last]]) / 2
    middles[last] = middles[first]
  else
    middles[first], middles[last] = middles[first + 1], middles[last - 1]
  end
  return middles
end

-- the half swing at an end of a chain, from frame x on
local function flatten_end(line, flat, x, step, long, half, middle, a, b)
  for i = x + step, x + step * long, step do
    if i < a or i > b or not line[i] or abs(line[i] - middle) > half * 1.15 then
      return
    end
    flat[i] = middle
  end
end

-- The line from frame a to frame b, and where it swings like a vibrato the middle between the turning
-- points. Also the swings that were taken for a vibrato: {from, to = frames, depth = how far from the
-- middle}
function vibrato.remove(line, a, b, rest)
  rest = rest or function() end
  line = smooth(line, a, b)
  local turns = find_turns(line, a, b, rest)
  local chains = find_chains(line, turns, a, b)
  local flat, swings = {}, {}
  for i = a, b do
    flat[i] = line[i]
  end
  for _, chain in ipairs(chains) do
    local first, last = chain[1], chain[2]
    local middles = middles_of(line, turns, first, last)
    for k = first, last - 1 do
      local x, y = turns[k], turns[k + 1]
      swings[#swings + 1] = { from = x, to = y, depth = abs(line[x] - line[y]) / 2 }
      for i = x, y do
        if line[i] then
          flat[i] = middles[k] + (middles[k + 1] - middles[k]) * (i - x) / (y - x)
        end
      end
    end
    local x, y = turns[first], turns[first + 1]
    local half = abs(line[x] - line[y]) / 2
    flatten_end(line, flat, x, -1, y - x, half, middles[first], a, b)
    x, y = turns[last - 1], turns[last]
    half = abs(line[y] - line[x]) / 2
    flatten_end(line, flat, y, 1, y - x, half, middles[last], a, b)
  end
  return flat, swings
end

-- ---------------- Centre ----------------
-- The centre of the frames a to b of a line without vibrato: the median of them, those in the middle of
-- the note and the loud ones counting more, then the mean of what lies around it. nil: no pitch
function vibrato.centre(line, loudness, a, b)
  local length, loudest = b - a + 1, -huge
  for i = a, b do
    if line[i] and loudness[i] > loudest then
      loudest = loudness[i]
    end
  end
  local list, weights, all = {}, {}, 0
  for i = a, b do
    if line[i] then
      local from_edge = min(i - a + 1, b - i + 1) / length
      local weight = min(1, 0.15 + 4 * from_edge)
        * max(0.05, min(1, 1 + (loudness[i] - loudest + 6) / 18))
      list[#list + 1] = i
      weights[i] = weight
      all = all + weight
    end
  end
  if #list == 0 then
    return nil
  end
  table.sort(list, function(x, y)
    if line[x] == line[y] then
      return x < y -- in order too, or else the sum below ends in other digits each time
    end
    return line[x] < line[y]
  end)
  local sum, centre = 0, line[list[1]]
  for _, i in ipairs(list) do
    sum = sum + weights[i]
    if sum >= all / 2 then
      centre = line[i]
      break
    end
  end
  local ROUNDS, AROUND = 2, 0.5
  for _ = 1, ROUNDS do
    local pitches, weight = 0, 0
    for _, i in ipairs(list) do
      local far = abs(line[i] - centre)
      if far < AROUND then
        local w = weights[i] * (1 - 2 * far)
        pitches = pitches + w * line[i]
        weight = weight + w
      end
    end
    if weight > 0 then
      centre = pitches / weight
    end
  end
  return centre
end

-- What the track is like from one time to another:
--   p        its centre
--   d0, d1   how far from it the pitch lies at its beginning and its end, semitones, without vibrato
--   vib      how far the vibrato goes up and down from the middle, semitones, 0: none
--   rate     its swings in Hz
-- nil where there is no pitch
function vibrato.measure(track, from, to)
  local a = max(1, floor((from - track.t0) / FRAME + 0.5) + 1)
  local b = min(track.n, floor((to - track.t0) / FRAME + 0.5))
  while a <= b and not track.p[a] do
    a = a + 1
  end
  while b >= a and not track.p[b] do
    b = b - 1
  end
  if a > b then
    return nil
  end
  local line, swings = vibrato.remove(track.p, a, b)
  local centre = vibrato.centre(line, track.e, a, b)

  -- how far the frames x to y lie from the centre on average
  local function beside(x, y)
    local sum, count = 0, 0
    for i = x, y do
      if line[i] then
        sum = sum + line[i]
        count = count + 1
      end
    end
    return count > 0 and sum / count - centre or 0
  end
  local edge = max(1, min(12, floor((b - a + 1) * 0.15)))

  local depth, long = 0, 0
  for _, swing in ipairs(swings) do
    depth = depth + swing.depth * (swing.to - swing.from)
    long = long + swing.to - swing.from
  end
  return {
    p = centre,
    d0 = beside(a, a + edge - 1),
    d1 = beside(b - edge + 1, b),
    vib = long > 0 and depth / long or 0,
    rate = long > 0 and #swings / (2 * long * FRAME) or 0,
  }
end

return vibrato
