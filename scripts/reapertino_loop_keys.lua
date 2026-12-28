-- Musical keys as numbers, for the loop browser.
--
-- 0 to 11: major from C, 12 to 23: minor from C (the numbers of the display in the control bar),
-- 24 to 35: only the root is known.
local Keys = {}

local FIRST_MINOR, FIRST_ROOT_ONLY = 12, 24
local MAJOR_NAMES = { "C", "Db", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B" }
local MINOR_NAMES = { "C", "C#", "D", "Eb", "E", "F", "F#", "G", "G#", "A", "Bb", "B" }
-- H is the German B
local SEMITONES = { C = 0, D = 2, E = 4, F = 5, G = 7, A = 9, B = 11, H = 11 }
local FIFTH_UP, FIFTH_DOWN = 7, 5

function Keys.name(key)
  if not key then
    return ""
  end
  if key < FIRST_MINOR then
    return MAJOR_NAMES[key + 1]
  end
  if key < FIRST_ROOT_ONLY then
    return MINOR_NAMES[key - FIRST_MINOR + 1] .. "m"
  end
  return MAJOR_NAMES[key - FIRST_ROOT_ONLY + 1]
end

-- The major key with the same notes, nil when only the root is known.
function Keys.relative_major(key)
  if key < FIRST_MINOR then
    return key
  end
  if key < FIRST_ROOT_ONLY then
    return (key - 9) % 12
  end
  return nil
end

-- Semitones from one key to the other, the shorter way: A minor in a project in C major stays as
-- it is.
function Keys.shift(from, to)
  if not from or not to then
    return 0
  end
  local from_root, to_root = Keys.relative_major(from), Keys.relative_major(to)
  if not from_root then
    from_root, to_root = from - FIRST_ROOT_ONLY, to % 12
  end
  local semitones = (to_root - from_root) % 12
  if semitones > 6 then
    return semitones - 12
  end
  return semitones
end

-- Is it the wanted key? With `near` also one that goes with it: the relative key, and those a fifth
-- up and down.
function Keys.fits(key, wanted, near)
  if not key then
    return false
  end
  if key == wanted then
    return true
  end
  if key >= FIRST_ROOT_ONLY and key - FIRST_ROOT_ONLY == wanted % 12 then
    return true
  end
  if not near then
    return false
  end
  local key_major, wanted_major = Keys.relative_major(key), Keys.relative_major(wanted)
  if not key_major or not wanted_major then
    return false
  end
  local distance = (key_major - wanted_major) % 12
  return distance == 0 or distance == FIFTH_DOWN or distance == FIFTH_UP
end

local MINOR_WORDS = { min = true, minor = true, mi = true }
local MAJOR_WORDS = { maj = true, major = true, ma = true }

-- "Am", "F# minor", "Bbmaj", "c#min" -> number, or nil. Words in a file name look like keys: a
-- letter alone ("A") or a small one ("a", "db", "gbm") counts only with is_surely_key.
function Keys.parse(text, is_surely_key)
  local letter, accidental, mode = text:match("^%s*([A-Ha-h])([#b]?)%s*(%a*)%s*$")
  if not letter then
    return nil
  end
  local is_minor = mode == "m" or MINOR_WORDS[mode:lower()]
  local is_major = mode == "M" or MAJOR_WORDS[mode:lower()]
  if mode ~= "" and not is_minor and not is_major then
    return nil
  end
  if not is_surely_key then
    local looks_like_word = mode == "" or accidental == "b" and mode == "m"
    if letter:match("%l") and looks_like_word then
      return nil
    end
    if mode == "" and accidental == "" then
      return nil
    end
  end

  local root = SEMITONES[letter:upper()]
  if accidental == "#" then
    root = root + 1
  elseif accidental == "b" then
    root = root - 1
  end
  root = root % 12
  if is_minor then
    return FIRST_MINOR + root
  elseif is_major then
    return root
  end
  return FIRST_ROOT_ONLY + root
end

return Keys
