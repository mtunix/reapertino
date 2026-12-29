-- Where notes begin and end. A part of reapertino_pitch_ear.lua.
--
-- From the whole track to its notes:
--   runs       stretches with a pitch; over a small gap the sound goes on
--   attacks    in a run the sound gets louder all at once, or an m, n, l or v is sung: a new note
--   steps      between two attacks the pitch, without its vibrato, is divided into steps. Each new one
--              has to be worth its price
--   cleaning   what is no step but the way from one to the next, a scoop or a fall
--   trimming   what only rings on is no note any more
--
-- All places are numbers of frames of 5 ms. A piece of a run is {a, b = first and last frame, centre}.
local part = ...
local floor, max, min, abs, huge = math.floor, math.max, math.min, math.abs, math.huge
local vibrato = part("vibrato")
local notes = {}

local FRAME = part("units").FRAME

-- ---------------- Loudness and brightness ----------------
-- the loudest of the frames a to b, dB
local function loudest(track, a, b)
  local loudness, most = track.e, -huge
  for i = max(1, a), min(track.n, b) do
    if loudness[i] > most then
      most = loudness[i]
    end
  end
  return most
end

local function quietest(track, a, b)
  local loudness, least = track.e, huge
  for i = max(1, a), min(track.n, b) do
    if loudness[i] < least then
      least = loudness[i]
    end
  end
  return least
end

local function brightest(track, a, b)
  local brightness, most = track.h, -huge
  for i = max(1, a), min(track.n, b) do
    if brightness[i] > most then
      most = brightness[i]
    end
  end
  return most
end

-- ---------------- Runs ----------------
local SHORTEST_RUN = 6 -- frames: what is shorter than 30 ms is none
local SPLIT = 11 -- frames without a pitch that always part two notes
-- So many do when it also gets quieter by so many dB: a consonant. And a rise by so many dB is a new
-- attack
local GAP, DIP = 5, 7
local LEAP = 3 -- semitones between two runs that are never one

local function find_runs(track, rest)
  local pitch, count = track.p, track.n
  local runs, i = {}, 1
  while i <= count do
    if pitch[i] then
      local a = i
      while i < count and pitch[i + 1] do
        i = i + 1
      end
      if i - a + 1 >= SHORTEST_RUN then
        runs[#runs + 1] = { a = a, b = i }
      end
    end
    i = i + 1
    if #runs % 16 == 0 or i % 1024 == 0 then
      rest()
    end
  end
  return runs
end

-- does the note go on from one run to the next?
local function goes_on(track, run, next_run)
  local a, b = run.b, next_run.a
  local gap = b - a - 1
  if gap >= SPLIT or abs(track.p[a] - track.p[b]) >= LEAP then
    return false
  end
  if gap < GAP then
    return true
  end
  local beside = min(loudest(track, a - 12, a), loudest(track, b, b + 16))
  return beside - quietest(track, a, b) < DIP
end

local function join_runs(track, runs)
  local joined = {}
  for _, run in ipairs(runs) do
    local last = joined[#joined]
    if last and goes_on(track, last, run) then
      last.b = run.b
    else
      joined[#joined + 1] = run
    end
  end
  return joined
end

-- ---------------- Attacks ----------------
-- The brightness falls and comes back by so many dB in a voiced consonant. In a new attack it rises by at
-- least so many
local DULL, CLEAR = 9, 7
-- in a vibrato loudness and brightness swing as well, there it takes more
local DIP_IN_VIBRATO, DULL_IN_VIBRATO = 13, 12
local NO_ATTACK_AT_START, NO_ATTACK_AT_END = 12, 10 -- frames
local NEXT_ATTACK = 12 -- frames from one to the next at least

-- the sound gets louder all at once after it got quieter, what is bright in it too
local function is_attack(track, k, is_swinging, last_attack)
  local loudness = track.e
  local here = loudness[k]
  return here <= loudness[k - 1]
    and here < loudness[k + 1]
    and loudest(track, k + 1, k + 9) - here >= (is_swinging and DIP_IN_VIBRATO or DIP)
    and brightest(track, k, k + 9) - track.h[k] >= CLEAR
    and loudest(track, last_attack, k) - here >= 4
end

-- only what is bright in it gets quieter and comes back: an m, n, l or v
local function is_voiced_consonant(track, k, is_swinging)
  local brightness = track.h
  local here = brightness[k]
  if here > brightness[k - 1] or here >= brightness[k + 1] then
    return false
  end
  local beside = min(brightest(track, k - 18, k), brightest(track, k, k + 18))
  return beside - here >= (is_swinging and DULL_IN_VIBRATO or DULL)
    and min(loudest(track, k - 18, k), loudest(track, k, k + 18)) - track.e[k] >= 2
end

-- the frames in a run where a new note begins
local function find_attacks(track, run, swinging, rest)
  local attacks, k = {}, run.a + NO_ATTACK_AT_START
  while k <= run.b - NO_ATTACK_AT_END do
    local last_attack = attacks[#attacks] or max(run.a, k - 60)
    local is_swinging = swinging[k]
    if
      is_attack(track, k, is_swinging, last_attack)
      or is_voiced_consonant(track, k, is_swinging)
    then
      attacks[#attacks + 1] = k
      k = k + NEXT_ATTACK - 1
    end
    k = k + 1
    if k % 256 == 0 then
      rest()
    end
  end
  return attacks
end

-- ---------------- Steps ----------------
local STEP = 0.2 -- semitones from one level to the next
local MOST_LEVELS = 240
-- What a frame costs that lies beside its level: (distance / NEAR)^2, but never more than MOST_COST. And
-- what a new step costs. It looks at each second frame: 10 ms at a wrong pitch cost up to MOST_COST
local NEAR, MOST_COST = 0.45, 1.5
local CHANGE = 5.5

-- the lowest and the highest pitch of the frames a to b
local function range_of(line, a, b)
  local lowest, highest = huge, -huge
  for i = a, b do
    local v = line[i]
    if v then
      if v < lowest then
        lowest = v
      end
      if v > highest then
        highest = v
      end
    end
  end
  return lowest, highest
end

-- The cheapest way through the levels: near the line, but each change costs. Gives the frames it was
-- asked for, for each of them a table [level] = the level it came from, when that is another one, and the
-- level at the end. A level is bottom + number * STEP
local function find_way(line, a, b, bottom, levels, rest)
  local cost, came_from, points = {}, {}, {}
  for level = 1, levels do
    cost[level] = 0
  end
  for i = a, b, 2 do
    local v = line[i] or line[i + 1]
    if v then
      local from = {}
      local best, best_level = huge, 1
      for level = 1, levels do
        local c = cost[level]
        if c < best then
          best, best_level = c, level
        end
      end
      best = best + CHANGE
      for level = 1, levels do
        local beside = (bottom + level * STEP - v) / NEAR
        beside = beside * beside
        if beside > MOST_COST then
          beside = MOST_COST
        end
        local c = cost[level]
        if c > best then
          c = best
          from[level] = best_level
        end
        -- less the best one, so that the numbers stay small
        cost[level] = c - best + CHANGE + beside
      end
      points[#points + 1] = i
      came_from[#points] = from
      if #points % 32 == 0 then
        rest()
      end
    end
  end
  local least, last_level = huge, 1
  for level = 1, levels do
    if cost[level] < least then
      least, last_level = cost[level], level
    end
  end
  return points, came_from, last_level
end

-- divides the frames a to b into pieces that each stay near one pitch
local function find_steps(track, line, a, b, rest)
  local lowest, highest = range_of(line, a, b)
  local bottom = lowest - STEP
  local levels = min(MOST_LEVELS, floor((highest - bottom) / STEP) + 2)
  local points, came_from, level = find_way(line, a, b, bottom, levels, rest)
  -- from the end back to the beginning
  local backwards = { { b = b, level = level } }
  for k = #points, 2, -1 do
    local before = came_from[k][level]
    if before then
      backwards[#backwards].a = points[k]
      level = before
      backwards[#backwards + 1] = { b = points[k] - 1, level = level }
    end
  end
  backwards[#backwards].a = a
  local pieces = {}
  for k = #backwards, 1, -1 do
    local piece = backwards[k]
    piece.centre = vibrato.centre(line, track.e, piece.a, piece.b) or bottom + piece.level * STEP
    pieces[#pieces + 1] = piece
  end
  return pieces
end

-- ---------------- Is it a note? ----------------
local QUICK, CREEP = 9, 25 -- frames from note to note that are a leap, and of the longest scoop or fall

-- How many frames it stays at its pitch without a break. A note does that for a while. What does not is
-- the way to the next one, or the end of the last one
local function longest_stay(line, piece, near)
  local longest, now = 0, 0
  for i = piece.a, piece.b do
    local v = line[i]
    if v and abs(v - piece.centre) < near then
      now = now + 1
      if now > longest then
        longest = now
      end
    elseif v then
      now = 0
    end
  end
  return longest
end

-- is there a vibrato in the frames a to b?
local function has_vibrato(swinging, a, b)
  for i = a, b do
    if swinging[i] then
      return true
    end
  end
  return false
end

-- Does the sung pitch stand still for 50 ms in this piece? The last swing of a vibrato never does
local function stands_still(pitch, piece)
  local LONG_ENOUGH, RANGE = 10, 0.2
  local now, lowest, highest = 0, huge, -huge
  for i = piece.a, piece.b do
    local v = pitch[i] or huge
    lowest, highest = min(lowest, v), max(highest, v)
    if highest - lowest > RANGE then
      now, lowest, highest = 0, v, v
    end
    now = now + 1
    if now >= LONG_ENOUGH then
      return true
    end
  end
  return false
end

-- A short piece at the edge of a phrase is a note when it stands still and the voice then leaps to the
-- other one. A scoop or a fall creeps. phrase: {track, line, swinging}, see divide
local function leaps(phrase, piece, other)
  local LEAST = 1.5 -- semitones
  local NEAR_PIECE, NEAR_OTHER, LEAST_FRAMES = 0.3, 0.35, 9
  local line = phrase.line
  if abs(piece.centre - other.centre) < LEAST then
    return false
  end
  -- from the far edge of the piece to the far edge of the other one
  local is_before = piece.a < other.a
  local step, first, last = 1, piece.a, other.b
  local near_a, near_b = other.a, other.a + 12 -- the frames of the other one beside this one
  if not is_before then
    step, first, last = -1, piece.b, other.a
    near_a, near_b = other.b - 12, other.b
  end
  if has_vibrato(phrase.swinging, near_a, near_b) and not stands_still(phrase.track.p, piece) then
    return false
  end

  local function is_near(i, which, near)
    return line[i] and abs(line[i] - which.centre) < near
  end
  -- where it has come to the other one, and from there back where it has left this one
  local arrives = first
  while arrives ~= last and not is_near(arrives, other, NEAR_OTHER) do
    arrives = arrives + step
  end
  local leaves = arrives
  while leaves ~= first and not is_near(leaves, piece, NEAR_PIECE) do
    leaves = leaves - step
  end
  local count = 0
  for i = min(first, leaves), max(first, leaves) do
    if is_near(i, piece, NEAR_PIECE) then
      count = count + 1
    end
  end
  return abs(arrives - leaves) <= QUICK and count >= LEAST_FRAMES
end

-- ---------------- Cleaning ----------------
-- Is this piece no note? before, after: the pieces beside it, or nil
local function is_no_note(phrase, piece, before, after)
  if not before and not after then
    return false
  end
  local length = piece.b - piece.a
  -- a scoop or a fall also when it is slow at its end
  local is_at_edge = not before or not after
  if is_at_edge and length < 18 and not leaps(phrase, piece, after or before) then
    return true
  end
  -- on the way up or down it has to stand still to be a note
  local is_passing = before
    and after
    and length < 30
    and (piece.centre - before.centre) * (after.centre - piece.centre) > 0
  if is_passing then
    return longest_stay(phrase.line, piece, 0.3) < 13
  end
  return longest_stay(phrase.line, piece, 0.4) < 10
end

-- does it lie so near to the piece before that both are one note?
local function is_same_note(before, piece, is_first, is_last)
  local SHORT = 32 -- frames
  local is_short = is_first and before.b - before.a < SHORT or is_last and piece.b - piece.a < SHORT
  return abs(before.centre - piece.centre) < (is_short and 0.8 or 0.6)
end

-- gives what is no note to the piece beside it, and joins what is one note
local function clean(phrase, pieces)
  local function find_centre(piece)
    piece.centre = vibrato.centre(phrase.line, phrase.track.e, piece.a, piece.b) or piece.centre
  end
  local k = 1
  while k <= #pieces do
    local piece, before, after = pieces[k], pieces[k - 1], pieces[k + 1]
    if is_no_note(phrase, piece, before, after) then
      table.remove(pieces, k)
      local belongs_to_before = before
        and abs(before.centre - piece.centre) < 0.7
        and (not after or abs(after.centre - piece.centre) > 0.7)
      if after and not belongs_to_before then
        after.a = piece.a
      else
        before.b = piece.b
      end
      -- both beside it are looked at again
      find_centre(after or before)
      if not after or k > 1 then
        k = k - 1
      end
    elseif before and is_same_note(before, piece, k == 2, not after) then
      before.b = piece.b
      find_centre(before)
      table.remove(pieces, k)
      k = max(1, k - 1)
    else
      k = k + 1
    end
  end
end

-- the way from one note to the next belongs to the next
local function give_ways_to_next(line, pieces)
  local LEAST_LEFT, LONGEST_WAY = 10, 40 -- frames
  for k = 2, #pieces do
    local piece, after = pieces[k - 1], pieces[k]
    local distance = after.centre - piece.centre
    local near = max(0.2, min(0.35, 0.1 * abs(piece.centre - after.centre)))

    -- does the frame before i belong to the way?
    local function is_on_the_way(i)
      if not line[i - 1] then
        return true
      elseif abs(line[i - 1] - piece.centre) <= near then
        return false
      elseif i > after.a - 6 or not line[i - 4] or not line[i] then
        return true
      end
      return (line[i] - line[i - 4]) * distance > 0.1 * abs(distance) ^ 0.5
    end

    local i = after.a
    while i > piece.a + LEAST_LEFT and i > after.a - LONGEST_WAY and is_on_the_way(i) do
      i = i - 1
    end
    after.a = i
    piece.b = i - 1
  end
end

-- a scoop at the beginning and a fall at the end belong to the note beside them
local function drop_scoop_and_fall(phrase, pieces)
  local first, second = pieces[1], pieces[2]
  if second and first.b - first.a < CREEP and not leaps(phrase, first, second) then
    second.a = first.a
    table.remove(pieces, 1)
  end
  local last, before = pieces[#pieces], pieces[#pieces - 1]
  if before and last.b - last.a < CREEP and not leaps(phrase, last, before) then
    before.b = last.b
    pieces[#pieces] = nil
  end
end

-- adds the pieces of a run to the list
local function divide(track, run, list, rest)
  local line, swings = vibrato.remove(track.p, run.a, run.b, rest)
  rest()
  local swinging = {} -- [frame] = true: in a vibrato
  for _, swing in ipairs(swings) do
    for i = swing.from, swing.to do
      swinging[i] = true
    end
  end
  local phrase = { track = track, line = line, swinging = swinging }
  local ends = find_attacks(track, run, swinging, rest)
  ends[#ends + 1] = run.b + 1
  local from = run.a
  for _, to in ipairs(ends) do
    local pieces = find_steps(track, line, from, to - 1, rest)
    clean(phrase, pieces)
    give_ways_to_next(line, pieces)
    drop_scoop_and_fall(phrase, pieces)
    for _, piece in ipairs(pieces) do
      list[#list + 1] = piece
    end
    from = to
    rest()
  end
end

-- ---------------- Trimming ----------------
-- dB below its loudest moment: a note has not begun yet, and only rings on
local BEFORE_BEGIN, AFTER_END = 30, 26
local SHORTEST = 12 -- frames of the shortest note
local SHORT = 26 -- a note with less frames has to be surer
local SURE, SURE_WHEN_SHORT = 0.55, 0.70

-- a piece as a note {s0, s1 = from and to, seconds, p = centre}, nil: it is none
local function make_note(track, piece)
  local pitch, sure, loudness = track.p, track.c, track.e
  local a, b = piece.a, piece.b
  local top = loudest(track, a, b)
  while b > a and (not pitch[b] or loudness[b] < top - AFTER_END) do
    b = b - 1
  end
  while a < b and (not pitch[a] or loudness[a] < top - BEFORE_BEGIN) do
    a = a + 1
  end
  local length = b - a + 1
  if length < SHORTEST then
    return nil
  end

  local sum = 0
  for i = a, b do
    sum = sum + (pitch[i] and sure[i] or 0)
  end
  local needed = SURE
  if length < SHORT then
    -- the more so the quieter it is than what is around it, or else it is the last note in the echo of
    -- the room
    local below = loudest(track, a - 60, b + 60) - 3 - loudest(track, a, b)
    needed = SURE_WHEN_SHORT + 0.03 * max(0, below)
  end
  local line = vibrato.remove(pitch, a, b)
  local centre = vibrato.centre(line, loudness, a, b)
  if centre and sum / length > needed then
    return { s0 = track.t0 + (a - 1) * FRAME, s1 = track.t0 + b * FRAME, p = centre }
  end
end

-- The notes of a track, see Job in reapertino_pitch_ear.lua
function notes.find(track, rest)
  local pieces = {}
  for _, run in ipairs(join_runs(track, find_runs(track, rest))) do
    divide(track, run, pieces, rest)
  end
  local found = {}
  for _, piece in ipairs(pieces) do
    rest()
    found[#found + 1] = make_note(track, piece)
  end
  return found
end

return notes
