-- The notes of a region: where each one goes, and what the hand does with it. A part of the Flex Pitch
-- engine (reapertino_pitch_engine.lua).
--
-- A note is a table. What nobody changed is nil:
--   a, b     where it begins and ends, seconds in the source
--   p        its centre as it was sung
--   to       where the hand put the centre
--   t0, t1   how much its beginning and its end are bent, semitones
--   vib      factor of the vibrato: 0 = none, 1 = as sung
--   gain     dB
--   form     how far the formants are moved, semitones
--   steady   percent, instead of what the settings say for all
--   own      true: its edges were made by hand
--   body     how it was sung, frame by frame: see reapertino_pitch_layers.lua. It is never saved
--
-- The settings of a region:
--   on       false: it sounds as it was recorded, everything stays known
--   correct  percent: how far the notes that nobody placed by hand go to their note
--   steady   percent: how much of the drift is taken out of them
--   root     0 = C to 11 = B
--   scale    see scales.SCALES
--   tune     cents: the whole line was sung so much beside the pitch. A C that is 44 cents sharp, of a
--            singer who is always 39 flat, was meant as a C#. The notes still go to the pitch of the
--            project, this only tells which note was meant
local part = ... -- gives another part of the engine, see reapertino_pitch_engine.lua
local scales = part("scale")
local notes = {}
local floor, max, min, abs = math.floor, math.max, math.min, math.abs

-- the lowest and the highest value of each. tilt: for t0 and t1
notes.RANGE = {
  tune = { -50, 50 },
  correct = { 0, 100 },
  steady = { 0, 100 },
  gain = { -24, 12 },
  form = { -12, 12 },
  vib = { 0, 3 },
  tilt = { -3, 3 },
}
-- what the hand can change of a note, in the order of the text in the take
notes.EDITS = { "to", "t0", "t1", "vib", "gain", "form", "steady" }
local EDITS = notes.EDITS

local LOWEST, HIGHEST = 0, 127
-- semitones: a note that was put so near to where it was sung still means the same note
local STILL_THE_SAME = 0.15
-- seconds: a note is not cut into shorter ones, and notes further from each other are not joined
local SHORTEST, FURTHEST = 0.03, 0.25

function notes.defaults()
  return { on = true, correct = 0, steady = 0, tune = 0, root = 0, scale = "chromatic" }
end

function notes.held(name, value)
  local range = notes.RANGE[name]
  return max(range[1], min(range[2], value))
end

-- all but what is known about how it was sung
local function copy_note(note)
  local copy = {}
  for name, value in pairs(note) do
    if name ~= "body" then
      copy[name] = value
    end
  end
  return copy
end

function notes.copy(list)
  local copies = {}
  for i, note in ipairs(list) do
    copies[i] = copy_note(note)
  end
  return copies
end

-- ---------------- Where a note goes ----------------
function notes.touched(note)
  for _, name in ipairs(EDITS) do
    if note[name] then
      return true
    end
  end
  return false
end

function notes.steady(set, note)
  return note.steady or set.steady
end

-- the note that was sung
function notes.meant(set, note)
  return scales.nearest(set, note.p - (set.tune or 0) / 100)
end

-- where its centre is going
function notes.goal(set, note)
  if note.to then
    return note.to
  end
  if set.correct <= 0 then
    return note.p
  end
  return note.p + (notes.meant(set, note) - note.p) * set.correct / 100
end

-- The hand put it somewhere: is that still the note that was meant? With a tuning a place between the
-- pitch that was sung and the note that was meant means that one, so that a note left as sung does not
-- become another. nil: it is not
local function still_meant(set, note)
  if (set.tune or 0) == 0 then
    return nil
  end
  local meant = notes.meant(set, note)
  if abs(note.to - meant) <= abs(note.p - meant) + STILL_THE_SAME then
    return meant
  end
end

local function note_of_place(set, note)
  return still_meant(set, note) or scales.nearest(set, note.to)
end

-- the note whose name it has everywhere
function notes.named(set, note)
  if set.on and note.to then
    return still_meant(set, note) or floor(note.to + 0.5)
  end
  if set.on and set.correct > 0 then
    return notes.meant(set, note)
  end
  return floor(note.p - (set.tune or 0) / 100 + 0.5)
end

-- the perfect pitch for it
function notes.target(set, note)
  return note.to and note_of_place(set, note) or notes.meant(set, note)
end

-- how far it is from that, in semitones. now: after the correction
function notes.beside(set, note, now)
  if now and set.on and note.to then
    return note.to - note_of_place(set, note)
  end
  return (now and set.on and notes.goal(set, note) or note.p) - notes.meant(set, note)
end

-- ---------------- What the hand does ----------------
-- Each says whether something has changed

function notes.put(note, pitch)
  pitch = max(LOWEST, min(HIGHEST, pitch))
  if note.to and abs(note.to - pitch) < 1e-9 then
    return false
  end
  note.to = pitch
  return true
end

function notes.perfect(set, note)
  return notes.put(note, notes.target(set, note))
end

-- it stays there, whatever the sliders do
function notes.as_sung(note)
  local steady = note.steady
  note.steady = 0
  return notes.put(note, note.p) or steady ~= 0
end

-- does this value change nothing? "to" and "steady" always mean something, 0 as well
local function is_neutral(name, value)
  if name == "vib" then
    return abs(value - 1) < 1e-6
  end
  return name ~= "to" and name ~= "steady" and abs(value) < 1e-6
end

function notes.change(note, name, value)
  local before = note[name]
  local range = (name == "t0" or name == "t1") and "tilt" or name
  note[name] = notes.held(range, value)
  for _, edit in ipairs(EDITS) do
    if note[edit] and is_neutral(edit, note[edit]) then
      note[edit] = nil
    end
  end
  return note[name] ~= before
end

function notes.reset(note)
  local was_touched = notes.touched(note)
  for _, name in ipairs(EDITS) do
    note[name] = nil
  end
  return was_touched
end

-- ---------------- A list of notes ----------------
-- the number of the note at a time, or nil
function notes.at(list, time)
  local low, high = 0, #list
  while low < high do
    local middle = (low + high + 1) // 2
    if list[middle].a <= time then
      low = middle
    else
      high = middle - 1
    end
  end
  return low > 0 and time < list[low].b and low or nil
end

-- Cuts note number i in two. It sounds as before the cut.
-- measure(a, b) gives the centre of a piece, see E.measure of reapertino_pitch_ear.lua
function notes.split(list, i, time, measure)
  local left = list[i]
  if not left or time < left.a + SHORTEST or time > left.b - SHORTEST then
    return false
  end
  local right, sung = copy_note(left), left.p
  left.b, right.a = time, time
  left.own, right.own = true, true
  left.body = nil
  left.p = measure(left.a, left.b) or sung
  right.p = measure(right.a, right.b) or sung
  if left.to then
    local moved = left.to - sung
    left.to, right.to = left.p + moved, right.p + moved
  end
  left.t1, right.t0 = nil, nil
  table.insert(list, i + 1, right)
  return true
end

-- Joins note number i with the next one. What was changed of the longer one counts
function notes.join(list, i, measure)
  local left, right = list[i], list[i + 1]
  if not left or not right or right.a - left.b > FURTHEST then
    return false
  end
  local longer = left.b - left.a >= right.b - right.a and left or right
  local joined = {
    a = left.a,
    b = right.b,
    own = true,
    vib = longer.vib,
    gain = longer.gain,
    form = longer.form,
    steady = longer.steady,
  }
  joined.p = measure(joined.a, joined.b) or longer.p
  if longer.to then
    joined.to = joined.p + (longer.to - longer.p)
  end
  list[i] = joined
  table.remove(list, i + 1)
  return true
end

-- Notes that the ear finds later (more of the file came to light, or it is a newer ear) are put beside
-- those that are known already. What the hand did is never lost
function notes.merge(known, found)
  local list, k = {}, 1
  for i, note in ipairs(known) do
    list[i] = note
  end
  for _, note in ipairs(found) do
    while known[k] and known[k].b <= note.a + 1e-6 do
      k = k + 1
    end
    if not known[k] or known[k].a >= note.b - 1e-6 then
      list[#list + 1] = { a = note.a, b = note.b, p = note.p }
    end
  end
  table.sort(list, function(x, y)
    return x.a < y.a
  end)
  return list
end

return notes
