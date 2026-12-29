-- What a whole line of notes tells: how the singer is tuned, which key it is in, and how far off the
-- notes are. A part of the Flex Pitch engine (reapertino_pitch_engine.lua).
local part = ... -- gives another part of the engine, see reapertino_pitch_engine.lua
local scales, notes = part("scale"), part("notes")
local melody = {}
local floor, max, min, abs, huge = math.floor, math.max, math.min, math.abs, math.huge
local cos, sin, exp, log = math.cos, math.sin, math.exp, math.log
local FULL_CIRCLE = 2 * math.pi

-- How often a melody sings each step of its key (D. Temperley, A Probabilistic Model of Melody
-- Perception, figure 1: counted in thousands of folk songs)
local HOW_OFTEN = {
  major = { 0.184, 0.001, 0.155, 0.003, 0.191, 0.109, 0.005, 0.214, 0.001, 0.078, 0.004, 0.055 },
  minor = { 0.192, 0.005, 0.149, 0.179, 0.002, 0.144, 0.002, 0.201, 0.038, 0.012, 0.053, 0.022 },
}

-- fewer notes than this do not tell a tuning, or a key
local FOR_TUNING, FOR_KEY = 8, 12
-- seconds: a longer note does not count more
local LONGEST = 1

local function weight(note)
  return min(LONGEST, note.b - note.a)
end

local function empty_steps()
  local steps = {}
  for step = 0, 11 do
    steps[step] = 0
  end
  return steps
end

-- The tuning of the singer against 440 Hz in cents, nil: it cannot be told. How far each note is from
-- the next semitone is an angle, and the notes together point into one direction or into all.
-- Also the weight of all notes, and how many notes of the same length would weigh that much
local function tuning(list)
  local x, y, total, squares = 0, 0, 0, 0
  for _, note in ipairs(list) do
    local w = weight(note)
    local angle = FULL_CIRCLE * note.p
    x, y = x + w * cos(angle), y + w * sin(angle)
    total, squares = total + w, squares + w * w
  end
  local clear = total > 0 and math.sqrt(x * x + y * y) / total or 0 -- 1: all are alike
  local count = squares > 0 and total * total / squares or 0
  -- notes of a sure singer tell it at once. The more there are the less alike they need to be: notes
  -- that lie anywhere pass the second test three times in a hundred
  local is_sure = #list >= FOR_TUNING and (clear > 0.5 or clear * clear * count > 3.5)
  local cents = is_sure and math.atan(y, x) / FULL_CIRCLE * 100 or nil
  return cents, total, count
end

-- How long each step of the octave was sung: of all notes, and of the first and the second half
local function sung_steps(list, cents, total)
  local all, halves = empty_steps(), { empty_steps(), empty_steps() }
  local seen = 0
  for _, note in ipairs(list) do
    local step, w = floor(note.p - (cents or 0) / 100 + 0.5) % 12, weight(note)
    seen = seen + w
    all[step] = all[step] + w
    local half = halves[seen <= total / 2 and 1 or 2]
    half[step] = half[step] + w
  end
  return all, halves
end

-- A minor key has the notes of the major one three semitones above it: those two are not against
-- each other
local function family(key)
  return (key.root + (key.scale == "minor" and 3 or 0)) % 12
end

-- how likely the best key is against all others, 0 to 1
local function likelihood(keys, best)
  local same, all = 0, 0
  for _, key in ipairs(keys) do
    local likely = exp(key.fit - best.fit)
    all = all + likely
    if family(key) == family(best) then
      same = same + likely
    end
  end
  return same / all
end

-- how long notes outside of this key were sung, as a part of all
local function outside(key, steps, total)
  local sum = 0
  for step = 0, 11 do
    if not scales.in_scale(key, step) then
      sum = sum + steps[step]
    end
  end
  return sum / max(total, 1e-9)
end

-- The tuning of the singer (see above), and the key the notes fit best: {root, scale, sure = 0 to 1,
-- out = part of the notes outside of it}, nil: too few notes
function melody.listen(list)
  local cents, total, count = tuning(list)
  if #list < FOR_KEY then
    return cents, nil
  end
  local steps, halves = sung_steps(list, cents, total)
  local keys, best = {}, nil
  local best_first, best_second = -huge, -huge
  local factor = 0.4 * count / max(total, 1e-9)
  for scale, how_often in pairs(HOW_OFTEN) do
    for root = 0, 11 do
      local first, second = 0, 0
      for step = 0, 11 do
        local v = factor * log(how_often[step + 1] + 0.01)
        first = first + halves[1][(root + step) % 12] * v
        second = second + halves[2][(root + step) % 12] * v
      end
      local key = { root = root, scale = scale, fit = first + second }
      keys[#keys + 1] = key
      if not best or key.fit > best.fit then
        best = key
      end
      best_first, best_second = max(best_first, first), max(best_second, second)
    end
  end
  -- a key that leaves out what was sung for long is no key, and where each half has another one there
  -- is not one for all
  best.out = outside(best, steps, total)
  local halves_differ = best_first + best_second - best.fit
  best.sure = likelihood(keys, best) * (1 - min(1, 5 * best.out)) * min(1, exp(1.5 - halves_differ))
  return cents, best
end

-- How far the notes are from their notes on average, in cents. now: after the correction
function melody.off(set, list, now)
  local sum, total = 0, 0
  for _, note in ipairs(list) do
    local w = weight(note)
    sum, total = sum + w * abs(notes.beside(set, note, now)), total + w
  end
  return total > 0 and 100 * sum / total or 0
end

return melody
