-- Takes a note apart: its centre, the drift (how the centre wanders: scoops, sagging ends) and what
-- swings around it, a vibrato or a mere waver. A part of the Flex Pitch engine
-- (reapertino_pitch_engine.lua).
--
-- track: the curve of the ear, see E.job of reapertino_pitch_ear.lua. One value stands for a frame of
-- track.dt seconds. What is known about a note is kept in note.body as long as its edges stay:
--   track, a, b          what it belongs to
--   first, last, count   its frames in the track
--   heard     its pitch in each of its frames, without holes
--   from, to  the frames of the note that were taken apart; before and behind them is a glide
--   slow      the centre with its drift
--   swing     what swings around that
--   vibrato   [frame] = true: here it swings as a vibrato
local layers = {}
local floor, ceil, max, min, abs = math.floor, math.ceil, math.max, math.min, math.abs

-- semitones: what lies so far from the centre is an octave or another wrong pitch
local WRONG_PITCH = 7
-- semitones: what lies so much further from the centre than the middle of the note does is a scoop or
-- a fall
local FAR = 0.3
-- seconds after a glide in which a change of drift or vibrato begins, and before one in which it ends
layers.SETTLE = 0.02
-- seconds: the window that tells drift from vibrato, about one swing of a slow vibrato
local SWING = 0.20

-- A vibrato: at least so many half swings in a row, each at most so many times as long and as far as
-- the one before it
local HALF_SWINGS, ALIKE_LENGTH, ALIKE_SIZE = 4, 1.7, 2.2
-- seconds: how long a half swing takes, 3 to 11 swings in a second
local SHORTEST_HALF, LONGEST_HALF = 0.045, 0.165
-- semitones: less is no swing at all, and not one of a vibrato
local SWINGS, SWINGS_WIDE = 0.03, 0.05

-- 0 to 1 without a kink at both ends
function layers.ease(x)
  x = max(0, min(1, x))
  return x * x * (3 - 2 * x)
end
local ease = layers.ease

-- ---------------- The frames of a note ----------------
-- the first and the last frame of a time, at least one
local function frames(track, from, to)
  local first = ceil((from - track.t0) / track.dt - 1e-6) + 1
  local last = floor((to - track.t0) / track.dt + 1e-6) + 1
  first = max(1, min(track.n, first))
  return first, max(first, min(track.n, last))
end

-- Puts a straight line between what is known. false: nothing is known there
local function fill_holes(values, count)
  local known
  for i = 1, count do
    if values[i] then
      known = i
      break
    end
  end
  if not known then
    return false
  end
  for i = 1, known - 1 do
    values[i] = values[known]
  end
  local i = known
  while i <= count do
    if values[i] then
      known = i
      i = i + 1
    else
      local after = i
      while after <= count and not values[after] do
        after = after + 1
      end
      local left = values[known]
      local right = after <= count and values[after] or left
      for k = i, after - 1 do
        values[k] = left + (right - left) * (k - known) / (after - known)
      end
      i = after
    end
  end
  return true
end

function layers.body(track, note)
  local body = note.body
  if body and body.track == track and body.a == note.a and body.b == note.b then
    return body
  end
  local first, last = frames(track, note.a, note.b)
  local count, heard = last - first + 1, {}
  for k = 1, count do
    local pitch = track.p[first + k - 1]
    heard[k] = pitch and abs(pitch - note.p) <= WRONG_PITCH and pitch or false
  end
  if not fill_holes(heard, count) then
    for k = 1, count do
      heard[k] = note.p
    end
  end
  note.body = {
    track = track,
    a = note.a,
    b = note.b,
    first = first,
    last = last,
    count = count,
    heard = heard,
  }
  return note.body
end

-- ---------------- Drift ----------------
-- The mean of `beside` values to each side, twice. Beyond the ends a vibrato goes on swinging (left,
-- right: frames of one swing there, or nil). Else the line goes on as it came: a scoop stays a scoop
local function smooth(values, count, beside, left, right)
  if beside < 1 or count < 3 then
    return values
  end
  beside = min(beside, (count - 1) // 2)
  for _ = 1, 2 do
    local before, new = values, {}
    local twice_first, twice_last = 2 * before[1], 2 * before[count]
    local left_step = left and before[1] - before[1 + left]
    local right_step = right and before[count] - before[count - right]
    local function at(i)
      if i < 1 then
        return left and before[i + left] + left_step or twice_first - before[2 - i]
      elseif i > count then
        return right and before[i - right] + right_step or twice_last - before[2 * count - i]
      end
      return before[i]
    end
    local sum = 0
    for i = 1 - beside, 1 + beside do
      sum = sum + at(i)
    end
    new[1] = sum / (2 * beside + 1)
    for i = 2, count do
      sum = sum + at(i + beside) - at(i - beside - 1)
      new[i] = sum / (2 * beside + 1)
    end
    values = new
  end
  return values
end

-- Does a vibrato go on up to this end of the note? edge: its last frame, step: 1 or -1, into the note,
-- window: frames, as for the drift. Gives how many frames one swing takes, nil: it does not
local function swing_at_edge(values, slow, count, edge, step, window)
  local last, first, crossings, top = nil, nil, 0, 0
  for k = window, min(count - 1, 5 * window) do
    local i = edge + k * step
    local v = values[i] - slow[i]
    top = max(top, abs(v))
    local crosses = v * (values[i - step] - slow[i - step]) < 0
    if crosses and (not last or k - last > window * 0.35) then
      if last and k - last > window * 1.5 then
        break
      end
      last = k
      first = first or k
      crossings = crossings + 1
    end
  end
  if crossings < 3 or top < 0.1 then
    return nil
  end
  local length = floor(2 * (last - first) / (crossings - 1) + 0.5)
  local is_inside = length > window and length < count
  if is_inside and abs(values[edge] - values[edge + length * step]) < 0.7 * top then
    return length
  end
end

-- ---------------- Vibrato ----------------
-- The half swings of the frames from to to: {first frame, last frame, how far}. Their borders lie
-- where the swing passes 0
local function half_swings(swing, from, to)
  local halves = {}
  local begins, side, zero, top = from, 0, from, 0
  for k = from, to do
    local v = swing[k]
    if k > from and v * swing[k - 1] <= 0 then
      zero = k
    end
    if abs(v) > SWINGS and (v > 0 and 1 or -1) ~= side then
      if side ~= 0 then
        halves[#halves + 1] = { begins, zero - 1, top }
        begins = zero
      end
      side, top = v > 0 and 1 or -1, 0
    end
    top = max(top, abs(v))
  end
  halves[#halves + 1] = { begins, to, top }
  return halves
end

local function length_of(half)
  return half[2] - half[1] + 1
end

-- is_cut: the second one is at the edge of the note, so it may be as short and small as it likes
local function are_alike(half, other, is_cut)
  local size, length = other[3] / half[3], length_of(other) / length_of(half)
  if length >= ALIKE_LENGTH or size >= ALIKE_SIZE then
    return false
  end
  return is_cut or length > 1 / ALIKE_LENGTH and size > 1 / ALIKE_SIZE
end

-- Which of the frames from to to swing as a vibrato: several half swings in a row that are alike. What
-- swings only once or twice is none: a voice that goes too far and comes back, or that wavers. The
-- borders lie where the swing passes 0, so there is no step between the two
local function find_vibrato(swing, from, to, dt)
  local is_vibrato, halves = {}, half_swings(swing, from, to)
  local count = #halves
  local shortest, longest = SHORTEST_HALF / dt, LONGEST_HALF / dt
  local function could_be_one(i)
    local half = halves[i]
    if not half or half[3] <= SWINGS_WIDE then
      return false
    end
    local length = length_of(half)
    return length >= shortest and length <= longest
  end
  local i = 1
  while i <= count do
    local last = i
    if could_be_one(i) then
      while could_be_one(last + 1) and are_alike(halves[last], halves[last + 1]) do
        last = last + 1
      end
      if last - i + 1 >= HALF_SWINGS then
        -- the note may begin and end in the middle of a swing
        local a, b = i, last
        if a == 2 and are_alike(halves[2], halves[1], true) then
          a = 1
        end
        if b == count - 1 and are_alike(halves[b], halves[count], true) then
          b = count
        end
        for k = halves[a][1], halves[b][2] do
          is_vibrato[k] = true
        end
      end
    end
    i = last + 1
  end
  return is_vibrato
end

-- ---------------- All of it ----------------
-- where the scoop at the beginning of these frames ends, and where the fall at their end begins
local function without_scoop_and_fall(heard, centre, from, to)
  local quarter = (to - from + 1) // 4
  local far = 0
  for k = from + quarter, to - quarter do
    far = max(far, abs(heard[k] - centre))
  end
  far = far + FAR
  local first, last = from, to
  while first < from + quarter and abs(heard[first] - centre) > far do
    first = first + 1
  end
  while last > to - quarter and abs(heard[last] - centre) > far do
    last = last - 1
  end
  return first, last
end

local function cut(values, from, to)
  return table.move(values, from, to, 1, {})
end

-- the centre with its drift of these frames, numbered from 1
local function drift(values, count, dt)
  local window = floor(SWING / 2 / dt + 0.5)
  local slow = smooth(values, count, window)
  if count > 3 * window then
    local left = swing_at_edge(values, slow, count, 1, 1, window)
    local right = swing_at_edge(values, slow, count, count, -1, window)
    if left or right then
      slow = smooth(values, count, window, left, right)
    end
  end
  return slow
end

-- Finds drift and vibrato in the frames from to to of the note and writes them into its body. What
-- lies before and behind them belongs to a glide, which is neither. A scoop and a fall are drift alone
function layers.take_apart(track, note, from, to)
  local body = note.body
  if body.slow and body.from == from and body.to == to then
    return
  end
  local heard = body.heard
  local first, last = without_scoop_and_fall(heard, note.p, from, to)
  local values = cut(heard, first, last)
  local count = last - first + 1
  local slow = drift(values, count, track.dt)
  local has_scoop, has_fall = first > from, last < to
  -- the little trembling of a voice is not drift, in a scoop as well
  local near = values
  if has_scoop or has_fall then
    near = smooth(cut(heard, from, to), to - from + 1, 3)
  end

  body.slow, body.swing, body.from, body.to = {}, {}, from, to
  local soft = layers.SETTLE / track.dt
  for k = from, to do
    local centre, part = slow[k - first + 1], 1
    if has_scoop then
      part = ease((k - first) / soft)
    end
    if has_fall then
      part = min(part, ease((last - k) / soft))
    end
    if part < 1 then
      local close = near[k - from + 1]
      centre = centre and close + (centre - close) * part or close
    end
    body.slow[k], body.swing[k] = centre, (heard[k] - centre) * part
  end
  body.vibrato = find_vibrato(body.swing, from, to, track.dt)
end

return layers
