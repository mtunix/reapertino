-- The curve that takes the sound where the notes shall go, frame by frame. A part of the Flex Pitch
-- engine (reapertino_pitch_engine.lua).
--
-- Between two notes the correction changes once and softly, just while the voice glides. So a glide of
-- 5 semitones that shall be one of 4 stays a glide of the same shape, and what the voice does shortly
-- before and after it stays as it was sung.
local part = ... -- gives another part of the engine, see reapertino_pitch_engine.lua
local notes, layers = part("notes"), part("layers")
local curves = {}
local floor, ceil, max, min = math.floor, math.ceil, math.max, math.min
local abs, huge = math.abs, math.huge
local ease = layers.ease

-- seconds: notes with a smaller gap between them are sung in one breath, the correction glides
local LEGATO = 0.045
-- seconds: so far into each note such a glide may reach, and not further than this part of it
local GLIDE, PART_OF_NOTE = 0.130, 0.4
-- seconds a correction takes at least to change between two notes that touch
local SHORTEST_GLIDE = 0.05
-- semitones: between notes that are nearer to each other a glide cannot be seen
local STEP = 0.4
-- a glide goes from this part of the way to that one
local BEGINS, ENDS = 0.1, 0.9
-- seconds before the glide into a note that stays as it was sung: from there on the effect may begin
-- to find its way back
local BACK = 0.3
-- semitones: a hundredth of a cent is nothing
local TINY = 1e-4

-- ---------------- Is there something to do? ----------------
-- is the sound of this note changed?
function curves.busy(set, note)
  if not set.on then
    return false
  end
  return abs(notes.goal(set, note) - note.p) > TINY
    or notes.steady(set, note) > 0
    or (note.t0 or note.t1 or note.vib or note.gain or note.form) ~= nil
end

function curves.idle(list, set)
  for _, note in ipairs(list) do
    if curves.busy(set, note) then
      return false
    end
  end
  return true
end

-- ---------------- Glides ----------------
-- The frames first to last in which the voice is on its way between two pitches, around the place
-- where it is half way. edge: of several such places the one that is nearest to this frame. nil: there
-- is none
local function way_between(track, from_pitch, to_pitch, first, last, edge)
  local distance = to_pitch - from_pitch
  -- how much of the way lies behind this frame, nil: nothing is sung
  local function way_at(i)
    local pitch = track.p[i]
    return pitch and (pitch - from_pitch) / distance
  end
  local half, nearest
  local here = way_at(first)
  for i = first, last - 1 do
    local next_one = way_at(i + 1)
    if here and next_one and here < 0.5 and next_one >= 0.5 then
      local beside = abs(i - edge)
      if not nearest or beside < nearest then
        half, nearest = i, beside
      end
    end
    here = next_one
  end
  if not half then
    return nil
  end
  local from, to = half, half + 1
  while from > first and (way_at(from) or 0) > BEGINS do
    from = from - 1
  end
  while to < last and (way_at(to) or 1) < ENDS do
    to = to + 1
  end
  return from, to
end

-- where the voice goes from this note to the next one: the first and the last frame, with fractions
local function glide(track, note, next_note)
  local a, b = layers.body(track, note), layers.body(track, next_note)
  local reach = max(1, floor(GLIDE / track.dt + 0.5))
  local function room(body)
    return min(reach, max(1, floor(body.count * PART_OF_NOTE)))
  end
  local first, last = a.last - room(a) + 1, b.first + room(b) - 1
  local from, to
  if abs(next_note.p - note.p) > STEP then
    from, to = way_between(track, note.p, next_note.p, first, last, (a.last + b.first) / 2)
  end
  if not from then
    from, to = a.last, b.first
  end
  -- a voice never jumps
  local shortest = SHORTEST_GLIDE / track.dt
  if to - from < shortest then
    local middle = (from + to) / 2
    from, to = middle - shortest / 2, middle + shortest / 2
  end
  if from < first then
    to, from = min(last, max(to, first + shortest)), first
  end
  if to > last then
    from, to = max(first, min(from, last - shortest)), last
  end
  return from, to
end

-- ---------------- The curve ----------------
-- Nothing is exactly nothing: there the effect lets the sound pass
local function calm(shift, first, last)
  for i = first, last do
    local v = shift[i]
    if v and v ~= 0 and abs(v) < TINY then
      shift[i] = 0
    end
  end
end

-- changes drift and vibrato of a note. In a glide both stay as they were sung. comes, goes: where the
-- glide into the note ends and the one out of it begins, nil: there is none
local function change_layers(curve, track, note, by, keep, vibrato, comes, goes)
  local body = note.body
  local before = body.first - 1 -- frames of the track before the note
  local from = comes and max(1, ceil(comes) - before) or 1
  local to = goes and min(body.count, floor(goes) - before) or body.count
  if to - from <= 2 then
    return
  end
  layers.take_apart(track, note, from, to)
  local soft = layers.SETTLE / track.dt
  for k = from, to do
    local part_of_it = 1
    if comes then
      part_of_it = ease((k - from) / soft)
    end
    if goes then
      part_of_it = min(part_of_it, ease((to - k) / soft))
    end
    -- what swings but is no vibrato belongs to the drift
    local swing = (body.vibrato[k] and 1 or keep) * vibrato
    curve.shift[before + k] = by
      + ((body.slow[k] - note.p) * (keep - 1) + body.swing[k] * (swing - 1)) * part_of_it
  end
end

local function bend_ends(curve, note)
  local body = note.body
  for k = 1, body.count do
    local place = body.count > 1 and (k - 1) / (body.count - 1) or 0.5
    local i = body.first - 1 + k
    curve.shift[i] = curve.shift[i]
      + (note.t0 or 0) * (1 - ease(place * 2))
      + (note.t1 or 0) * ease(place * 2 - 1)
  end
end

-- note number x alone, without what its neighbours do to it
local function add_note(curve, track, set, note, x, comes, goes)
  local body = layers.body(track, note)
  local by, vibrato = notes.goal(set, note) - note.p, note.vib or 1
  local keep = 1 - notes.steady(set, note) / 100 -- how much of the drift stays
  if abs(by) < TINY then
    by = 0
  end
  for i = body.first, body.last do
    curve.shift[i], curve.gain[i], curve.form[i] = by, note.gain or 0, note.form or 0
    curve.owner[i] = x
  end
  local has_layers, is_bent = keep < 1 or vibrato ~= 1, note.t0 or note.t1
  if has_layers then
    change_layers(curve, track, note, by, keep, vibrato, comes, goes)
  end
  if is_bent then
    bend_ends(curve, note)
  end
  if has_layers or is_bent then
    calm(curve.shift, body.first, body.last)
  end
end

-- the correction of note number x goes over into that of the next one between these frames
local function add_glide(curve, note, next_note, x, from, to)
  local shift = curve.shift
  local last, first = note.body.last, next_note.body.first
  local left, right = shift[last], shift[first]
  if last == first then
    left = shift[last - 1] or right
  end
  for i = last + 1, first - 1 do
    shift[i], curve.owner[i] = left, x
    curve.gain[i], curve.form[i] = note.gain or 0, note.form or 0
  end
  if abs(left - right) > TINY or note.t1 or next_note.t0 then
    for i = ceil(from), floor(to) do
      local a = i < first and shift[i] or left
      local b = i >= first and shift[i] or right
      shift[i] = a + (b - a) * ease((i - from) / max(1, to - from))
    end
  end
  -- a glide that lies all on one side of the border
  for i = first, floor(from) do
    shift[i] = left
  end
  for i = ceil(to), last do
    shift[i] = right
  end
  calm(shift, min(floor(from), last), max(ceil(to), first))
end

local function stays_as_sung(set, note)
  return notes.steady(set, note) <= 0
    and not (note.vib or note.t0 or note.t1 or note.form)
    and abs(notes.goal(set, note) - note.p) < TINY
end

-- Where a changed note goes over into one that stays as it was: {first frame, the frame where the way
-- to 0 begins, the one where it ends}, or nil. Before that way the shift stands still
local function way_back(curve, note, comes, from, to)
  local shift, begins = curve.shift, note.body.first
  local stop, first = ceil(to), max(begins, ceil(comes or 1))
  if abs(shift[max(begins, floor(from))] or 0) < TINY then
    -- only its vibrato or its end were changed
    stop = floor(from)
    while stop > first and (shift[stop - 1] or 0) == 0 do
      stop = stop - 1
    end
    from = stop - layers.SETTLE / curve.dt
  end
  local start = max(begins, ceil(from))
  local value, earliest = shift[start], max(first, ceil(from - BACK / curve.dt))
  while start > earliest and shift[start - 1] and abs(shift[start - 1] - value) < 0.5 do
    start = start - 1
  end
  if stop > start + 1 and stop > first and (shift[stop - 1] or 0) ~= 0 then
    return { start, max(start, from), stop }
  end
end

-- The correction of all notes:
--   t0, dt, n          as in the track
--   shift, gain, form  [frame] = semitones, dB, semitones
--   owner              [frame] = number of the note
--   back               a list of ways back, see way_back
-- Frames without a value belong to no note
function curves.make(track, list, set)
  local curve = {
    t0 = track.t0,
    dt = track.dt,
    n = track.n,
    shift = {},
    gain = {},
    form = {},
    owner = {},
    back = {},
  }
  if not set.on then
    return curve
  end
  -- of a file that is cut into a loop only a part is heard: the notes beside it have no frames
  local stop = track.t0 + (track.n - 1) * track.dt
  local function is_heard(note)
    return note.b > track.t0 and note.a < stop
  end
  -- the glide from a note to the next one begins and ends at these frames
  local from, to = {}, {}
  for x, note in ipairs(list) do
    local next_note = list[x + 1]
    local touches = next_note and next_note.a - note.b < LEGATO
    if touches and is_heard(note) and is_heard(next_note) then
      from[x], to[x] = glide(track, note, next_note)
    end
  end
  for x, note in ipairs(list) do
    if is_heard(note) then
      add_note(curve, track, set, note, x, to[x - 1], from[x])
    end
  end
  for x in pairs(from) do
    add_glide(curve, list[x], list[x + 1], x, from[x], to[x])
  end
  for x in pairs(from) do
    if stays_as_sung(set, list[x + 1]) then
      curve.back[#curve.back + 1] = way_back(curve, list[x], to[x - 1], from[x], to[x])
    end
  end
  return curve
end

-- ---------------- As few points as possible ----------------
-- Does the value stand still from here on?
local function stands_still(values, i, last)
  local v = values[i]
  return i == last or values[i + 1] == v and values[i + 2] == v and values[i + 3] == v
end

-- The line from the point (i, start) that goes as far as one can that passes all values in between, at
-- most `beside` from each: the slopes that do so get fewer with each value, until none is left. Gives
-- its end
local function longest_line(values, i, start, last, beside)
  local lowest, highest = -huge, huge
  local stop, value = i + 1, values[i + 1]
  for j = i + 1, last do
    local v, steps = values[j], j - i
    lowest = max(lowest, (v - beside - start) / steps)
    highest = min(highest, (v + beside - start) / steps)
    if lowest > highest then
      break
    end
    local slope = (v - start) / steps
    if slope < lowest then
      slope = lowest
    elseif slope > highest then
      slope = highest
    end
    -- what stands still is met exactly
    local is_still = stands_still(values, j, last)
    if is_still and abs(start + slope * steps - v) > 1e-9 then
      break
    end
    stop, value = j, is_still and v or start + slope * steps
    if is_still then
      break
    end
  end
  return stop, value
end

-- The values first to last as a line with few points, nowhere further from them than `beside`:
-- {{number, value}, ...}. What stands still is met exactly
function curves.points(values, first, last, beside)
  local points = { { first, values[first] } }
  local i, value = first, values[first]
  while i < last do
    local stop = i
    while stop < last and values[stop + 1] == value do
      stop = stop + 1
    end
    if stop - i < 3 and stop < last then
      stop, value = longest_line(values, i, value, last, beside)
    end
    i = stop
    points[#points + 1] = { i, value }
  end
  return points
end

return curves
