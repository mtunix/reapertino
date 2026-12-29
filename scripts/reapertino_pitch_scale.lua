-- Names of notes and scales, and which note of a scale is the next one. A part of the Flex Pitch
-- engine (reapertino_pitch_engine.lua). Pitches are MIDI numbers with a fraction, 60 = C3 as in Logic.
local scales = {}
local floor, ceil, abs = math.floor, math.ceil, math.abs

-- name in the settings, name in the menu, its steps above the root in semitones
scales.SCALES = {
  { "chromatic", "All Notes", { 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11 } },
  { "major", "Major", { 0, 2, 4, 5, 7, 9, 11 } },
  { "minor", "Minor", { 0, 2, 3, 5, 7, 8, 10 } },
  { "harmonic", "Harmonic Minor", { 0, 2, 3, 5, 7, 8, 11 } },
  { "dorian", "Dorian", { 0, 2, 3, 5, 7, 9, 10 } },
  { "mixolydian", "Mixolydian", { 0, 2, 4, 5, 7, 9, 10 } },
  { "pentamajor", "Major Pentatonic", { 0, 2, 4, 7, 9 } },
  { "pentaminor", "Minor Pentatonic", { 0, 3, 5, 7, 10 } },
  { "blues", "Minor Blues", { 0, 3, 5, 6, 7, 10 } },
}

-- [name of the scale][semitones above the root] = true
local has_step = {}
for _, scale in ipairs(scales.SCALES) do
  local steps = {}
  for _, step in ipairs(scale[3]) do
    steps[step] = true
  end
  has_step[scale[1]] = steps
end

function scales.exists(name)
  return has_step[name] ~= nil
end

scales.NAMES = { [0] = "C", "Db", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B" }

-- "C3", with cents "C3 +12"
function scales.name(pitch, with_cents)
  local note = floor(pitch + 0.5)
  local name = scales.NAMES[note % 12] .. (note // 12 - 2)
  if not with_cents then
    return name
  end
  local cents = floor((pitch - note) * 100 + 0.5)
  return cents == 0 and name or ("%s %+d"):format(name, cents)
end

-- set: anything with scale and root
function scales.in_scale(set, note)
  local steps = has_step[set.scale] or has_step.chromatic
  return steps[(note - (set.root or 0)) % 12] == true
end
local in_scale = scales.in_scale

-- The note of the scale that is nearest. Exactly between two it is the lower one, so that it does not
-- depend on rounding
function scales.nearest(set, pitch)
  local note = floor(pitch + 0.5)
  if in_scale(set, note) then
    return note
  end
  for distance = 1, 12 do
    local below, above = note - distance, note + distance
    local has_below, has_above = in_scale(set, below), in_scale(set, above)
    if has_below and has_above then
      return pitch - below <= above - pitch and below or above
    elseif has_below or has_above then
      -- on the other side one step further may still be nearer by the fraction of the pitch
      local found = has_below and below or above
      local other = has_below and above + 1 or below - 1
      if in_scale(set, other) and abs(other - pitch) < abs(found - pitch) then
        return other
      end
      return found
    end
  end
  return note
end

-- The next note of the scale above (direction 1) or below (-1), for the arrow keys. From beside the
-- notes it goes first to the next one in that direction
function scales.step(set, pitch, direction)
  local is_up = direction > 0
  local note = is_up and floor(pitch + 1e-6) + 1 or ceil(pitch - 1e-6) - 1
  for _ = 1, 12 do
    if in_scale(set, note) then
      return note
    end
    note = note + (is_up and 1 or -1)
  end
  return note
end

return scales
