-- The text a take remembers: the settings and all notes. A part of the Flex Pitch engine
-- (reapertino_pitch_engine.lua). Projects of users hold it, so its form stays as it is:
--
--   1|on=yes;correct=50;...|a:b:p:to:t0:t1:vib:gain:form:own:steady,...
--
-- a is the time since the end of the note before, b how long the note is, both in 10 millionths of a
-- second. All other numbers are in 10 thousandths. What was not changed is empty.
local part = ... -- gives another part of the engine, see reapertino_pitch_engine.lua
local scales, notes = part("scale"), part("notes")
local text = {}
local floor = math.floor

local VERSION = "1"
local SETTINGS = { "on", "correct", "steady", "tune", "root", "scale" }
local TIME, VALUE = 1e7, 1e4 -- steps in a second, and in one of all others
-- the first of notes.EDITS stand behind a, b and p; "steady" came later and stands at the end
local EDITS_IN_ORDER = 6

local function whole(v)
  return ("%d"):format(floor(v + 0.5))
end

local function value_text(value)
  if type(value) == "boolean" then
    return value and "yes" or "no"
  elseif type(value) == "number" then
    return ("%.10g"):format(value)
  end
  return value
end

function text.write(set, list)
  local settings, words, last = {}, {}, 0
  for i, name in ipairs(SETTINGS) do
    settings[i] = name .. "=" .. value_text(set[name])
  end
  for i, note in ipairs(list) do
    local from, to = floor(note.a * TIME + 0.5), floor(note.b * TIME + 0.5)
    local fields = { whole(from - last), whole(to - from), whole(note.p * VALUE) }
    last = to
    for k = 1, EDITS_IN_ORDER do
      local value = note[notes.EDITS[k]]
      fields[#fields + 1] = value and whole(value * VALUE) or ""
    end
    fields[#fields + 1] = note.own and "1" or ""
    fields[#fields + 1] = note.steady and whole(note.steady * VALUE) or ""
    words[i] = table.concat(fields, ":"):gsub(":+$", "")
  end
  return VERSION .. "|" .. table.concat(settings, ";") .. "|" .. table.concat(words, ",")
end

local function read_settings(words)
  local set = notes.defaults()
  for name, value in words:gmatch("([%w_]+)=([^;]*)") do
    local default = set[name]
    if type(default) == "boolean" then
      set[name] = value == "yes"
    elseif type(default) == "number" then
      set[name] = tonumber(value) or default
    elseif default then
      set[name] = value
    end
  end
  set.correct = notes.held("correct", set.correct)
  set.steady = notes.held("steady", set.steady)
  set.tune = notes.held("tune", set.tune)
  set.root = floor(set.root) % 12
  if not scales.exists(set.scale) then
    set.scale = "chromatic"
  end
  return set
end

-- last: where the note before ended. nil: this is no note. Second value: where this one ends
local function read_note(word, last)
  local fields = {}
  for field in (word .. ":"):gmatch("([^:]*):") do
    fields[#fields + 1] = tonumber(field) or false
  end
  if not (fields[1] and fields[2] and fields[3]) then
    return nil
  end
  local from = last + fields[1]
  local to = from + fields[2]
  local note = { a = from / TIME, b = to / TIME, p = fields[3] / VALUE }
  for i = 1, EDITS_IN_ORDER do
    local value = fields[3 + i]
    note[notes.EDITS[i]] = value and value / VALUE or nil
  end
  local own, steady = fields[4 + EDITS_IN_ORDER], fields[5 + EDITS_IN_ORDER]
  note.own = own and true or nil
  note.steady = steady and notes.held("steady", steady / VALUE) or nil
  return note, to
end

-- {set, notes}; nil when there is nothing that can be read. Second value: true when it is from a newer
-- version
function text.read(words)
  local version, settings, list = (words or ""):match("^(%d+)|([^|]*)|([^|]*)")
  if not version then
    return nil
  end
  if version ~= VERSION then
    return nil, true
  end
  local set, found, last = read_settings(settings), {}, 0
  for word in list:gmatch("[^,]+") do
    local note, stop = read_note(word, last)
    if not note then
      return nil
    end
    found[#found + 1], last = note, stop
  end
  return { set = set, notes = found }
end

return text
