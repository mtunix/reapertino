-- What in a track is no note of a single voice: several notes at once, the hum of the mains, echo, drums.
-- A part of reapertino_pitch_ear.lua.
--
-- track, seen: see path.track in reapertino_pitch_ear_path.lua. Frames that are none get no pitch.
local part = ...
local floor, max, min, abs, log, huge =
  math.floor, math.max, math.min, math.abs, math.log, math.huge
local units = part("units")
local judge = {}

local FRAME, OCTAVE = units.FRAME, units.OCTAVE
local SECOND = floor(1 / FRAME + 0.5) -- frames
local SILENCE = -200 -- dB, quieter than all there is

-- so many frames are done between two rests
local WORK = 1024

local function forget_frames(track, a, b)
  for i = a, b do
    track.p[i] = false
    track.c[i] = 0
  end
end

-- how loud the loudest frame of each second is. first: number of the frame before the track
local function loudest_in_seconds(track, first, rest)
  local loudness, loudest = track.e, {}
  for i = 1, track.n do
    local second = (first + i) // SECOND
    if loudness[i] > (loudest[second] or SILENCE) then
      loudest[second] = loudness[i]
    end
    if i % WORK == 0 then
      rest()
    end
  end
  return loudest
end

-- ---------------- Several notes at once ----------------
-- More than one note at once? Then most of what is loud is hollow (see reapertino_pitch_ear_frames.lua),
-- or not much like itself after any time. Gives the answer, and how much speaks for it, 0 to 1
function judge.is_several(track, seen, rest)
  local LOUD = 20 -- dB: so far below the loudest around a frame counts
  local LEAST_FRAMES, LIMIT = 5, 0.43
  local loudest = loudest_in_seconds(track, 0, rest)
  local all, odd, count = 0, 0, 0
  for i, partials in pairs(seen) do
    local second = i // SECOND
    count = count + 1
    if count % 256 == 0 then
      rest()
    end
    local before, behind = loudest[second - 1] or SILENCE, loudest[second + 1] or SILENCE
    if track.e[i] > max(loudest[second], before, behind) - LOUD then
      all = all + 1
      odd = odd + (partials.was_hollow and 1 or max(0, min(1, (0.95 - partials.alike) / 0.25)))
    end
  end
  return all >= LEAST_FRAMES and odd / all > LIMIT, all > 0 and odd / all or 0
end

-- ---------------- Hum ----------------
-- The mains hum in the pauses: a pitch of exactly 50, 60, 100 or 120 Hz that never moves, far below the
-- voice
local HUMS = {}
for i, hz in ipairs({ 50, 60, 100, 120 }) do
  HUMS[i] = units.pitch_of(hz)
end
local HUM_NEAR, HUM_NEAR_ON_AVERAGE = 0.12, 0.05 -- semitones
local HUM_SHORTEST = 12 -- frames
local HUM_BELOW = 12 -- dB below the loudest of the two seconds before and behind

-- are the frames a to b so much quieter than what is around them?
local function is_background(track, loudest, first, a, b)
  local top, around = SILENCE, SILENCE
  for i = a, b do
    top = max(top, track.e[i])
  end
  local second = (first + a) // SECOND
  for i = second - 2, second + 2 do
    around = max(around, loudest[i] or SILENCE)
  end
  return top < around - HUM_BELOW
end

function judge.remove_hum(track, rest)
  local pitch, count = track.p, track.n
  local first = floor(track.t0 / FRAME + 0.5)
  local loudest = loudest_in_seconds(track, first, rest)
  for _, hum in ipairs(HUMS) do
    local i, stop = 1, WORK
    while i <= count do
      if i > stop then
        rest()
        stop = i + WORK
      end
      local a, beside = i, 0
      while pitch[i] and abs(pitch[i] - hum) < HUM_NEAR do
        beside = beside + abs(pitch[i] - hum)
        i = i + 1
      end
      local is_hum = i - a >= HUM_SHORTEST and beside < HUM_NEAR_ON_AVERAGE * (i - a)
      if is_hum and is_background(track, loudest, first, a, i - 1) then
        forget_frames(track, a, i - 1)
      end
      if i == a then
        i = i + 1
      end
    end
  end
end

-- ---------------- Islands ----------------
-- Is most of what was seen of the frames a to b hollow?
local function is_hollow(seen, a, b)
  local hollow, all = 0, 0
  for i = a, b do
    local partials = seen[i]
    if partials then
      all = all + 1
      if partials.is_hollow then
        hollow = hollow + 1
      end
    end
  end
  return hollow > all / 2
end

-- Does the pitch leap away before frame a and back after frame b, and is the ear not sure of it?
local function is_doubtful_leap(track, a, b)
  local pitch = track.p
  local before, behind = a > 1 and pitch[a - 1], pitch[b + 1]
  if not before or not behind or (before - pitch[a]) * (behind - pitch[b]) <= 0 then
    return false
  end
  local sure = 0
  for i = a, b do
    sure = sure + track.c[i]
  end
  return sure / (b - a + 1) < 0.9
end

-- Short islands that lie far from what is around them and are hollow come from two notes at once: the
-- end of one in the echo of the room and the next. What is shorter than 30 ms is nothing at all
function judge.remove_islands(track, seen, rest)
  local LEAP = 5 -- semitones
  local NOTHING, SHORT, MOST = 5, 60, 200 -- frames, one more than so many
  local pitch, count = track.p, track.n
  local i, stop = 1, WORK
  while i <= count do
    if i > stop then
      rest()
      stop = i + WORK
    end
    if pitch[i] then
      local a = i
      while i < count and pitch[i + 1] and abs(pitch[i + 1] - pitch[i]) < LEAP do
        i = i + 1
      end
      local length = i - a
      local is_out = length < NOTHING
        or length < SHORT and is_doubtful_leap(track, a, i)
        or length < MOST and is_hollow(seen, a, i)
      if is_out then
        forget_frames(track, a, i)
      end
    end
    i = i + 1
  end
end

-- ---------------- Echo ----------------
-- pieces of the track without a leap: {first frame, last frame}
local function find_pieces(track, rest)
  local LEAP = 3 -- semitones
  local pitch, count = track.p, track.n
  local pieces, i = {}, 1
  while i <= count do
    if pitch[i] then
      local a = i
      while i < count and pitch[i + 1] and abs(pitch[i + 1] - pitch[i]) < LEAP do
        i = i + 1
      end
      pieces[#pieces + 1] = { a, i }
    end
    i = i + 1
    if i % WORK == 0 then
      rest()
    end
  end
  return pieces
end

-- The pitch of the next longer piece on this side (1: behind, -1: before), near its edge. nil: there is
-- none so near
local function pitch_beside(track, pieces, number, side)
  local NEAR, EDGE = 12, 15 -- frames
  local piece = pieces[number]
  local function gap_to(other)
    return max(piece[1] - other[2], other[1] - piece[2])
  end
  local i = number + side
  local other = pieces[i]
  while other and other[2] - other[1] <= piece[2] - piece[1] and gap_to(other) <= NEAR do
    i = i + side
    other = pieces[i]
  end
  if not other or gap_to(other) > NEAR then
    return nil
  end
  local from, to = other[1], min(other[2], other[1] + EDGE)
  if side < 0 then
    from, to = max(other[1], other[2] - EDGE), other[2]
  end
  local pitches = {}
  for k = from, to do
    if track.p[k] then
      pitches[#pitches + 1] = track.p[k]
    end
  end
  table.sort(pitches)
  return pitches[#pitches // 2 + 1]
end

-- The pitch so many whole times higher or lower that it comes near to this one, nil: there is none
local function folded(pitch, wished)
  local MOST_TIMES, NEAR = 6, 1
  local distance = wished - pitch
  local times = floor(2 ^ (abs(distance) / 12) + 0.5)
  if times <= 1 or times > MOST_TIMES then
    return nil
  end
  local new = distance > 0 and pitch + OCTAVE * log(times) or pitch - OCTAVE * log(times)
  return abs(new - wished) < NEAR and new or nil
end

-- takes the piece as the pitch of the note beside it, where it fits. True when it does
local function fold_piece(track, piece, wished)
  local FITTING = 0.6 -- of the frames
  local pitch, new, count = track.p, {}, 0
  for i = piece[1], piece[2] do
    new[i] = folded(pitch[i], wished)
    if new[i] then
      count = count + 1
    end
  end
  if count <= FITTING * (piece[2] - piece[1] + 1) then
    return false
  end
  for i = piece[1], piece[2] do
    pitch[i] = new[i] or false
    if not new[i] then
      track.c[i] = 0
    end
  end
  return true
end

-- Only when somebody said that this is one voice: where the last note still rings the next one starts at
-- a pitch that fits both, a whole number of times too low, or too high. One voice does not leap there and
-- back within a moment, so that is taken as the pitch of the note beside it
function judge.fold_echo(track, rest)
  local SHORT = 60 -- frames
  local pieces = find_pieces(track, rest)
  for number = #pieces, 1, -1 do
    local piece = pieces[number]
    if piece[2] - piece[1] < SHORT then
      for _, side in ipairs({ 1, -1 }) do
        local wished = pitch_beside(track, pieces, number, side)
        if wished and fold_piece(track, piece, wished) then
          break
        end
      end
    end
    if number % 64 == 0 then
      rest()
    end
  end
end

-- ---------------- Drums ----------------
-- A drum has a pitch as well: nearly a pure tone, loudest at once, and it falls off without a stop. Gives
-- whether this note is like that, and the share of its first partial
local function is_thud(track, seen, note)
  local a = floor((note.s0 - track.t0) / FRAME + 0.5) + 1
  local b = floor((note.s1 - track.t0) / FRAME + 0.5)
  local loudness, top, loudest = track.e, -huge, a
  for i = a, b do
    if loudness[i] > top then
      top, loudest = loudness[i], i
    end
  end
  local pure, count = 0, 0
  for i = a, b do
    if seen[i] then
      count = count + 1
      pure = pure + seen[i].share
    end
  end
  if count == 0 then
    return false, 0
  end
  pure = pure / count
  -- dB in a second, and in the first 60 ms
  local fall = (top - loudness[b]) / max(1, b - loudest) / FRAME
  local early_fall = top - loudness[min(b, loudest + 12)]
  local falls = note.p < 51 and fall > 45 and early_fall >= 4
    or note.p < 70 and fall > 80 and early_fall >= 5
  return pure > 0.85 and loudest - a < 12 and falls, pure
end

-- A drum among notes is taken away, and where many are like that there are no notes
function judge.without_drums(track, seen, notes, rest)
  local ALL_PURE = 0.97 -- of the first partial: from this on it is no note at all
  local MOST_THUDS = 0.3 -- of the notes
  local kept, thuds = {}, 0
  for _, note in ipairs(notes) do
    rest()
    local is_drum, pure = is_thud(track, seen, note)
    if is_drum then
      thuds = thuds + 1
    end
    if not is_drum or pure < ALL_PURE then
      kept[#kept + 1] = note
    end
  end
  return thuds > MOST_THUDS * #notes and {} or kept
end

return judge
