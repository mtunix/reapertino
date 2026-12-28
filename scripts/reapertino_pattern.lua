-- The engine of the step sequencer: patterns, and the notes they make. No window here, that is
-- reapertino_panel_steps.lua. (reapertino_steps.lua is only the command that opens it.)
--
-- This file: the tables of names and limits, what a pattern is, and its text. The rest of the
-- engine is in three parts, which add their functions to the same table `engine`:
--   reapertino_pattern_notes.lua     which notes and controllers a pattern makes
--   reapertino_pattern_region.lua    a pattern and its region in REAPER: read, check, write
--   reapertino_pattern_convert.lua   from the notes of a region to a pattern
-- What the buttons of the window do to a pattern is in reapertino_pattern_edit.lua.
--
-- A pattern lives in a normal MIDI region: its notes are written into the region, so the piano
-- roll, an export or a computer without these scripts see plain MIDI. The pattern itself is a text
-- of the take (P_EXT:reapertino_pattern), it goes along with undo, copies and splits.
--
-- Time: ticks, 960 for a quarter, counted from the beginning of the pattern. Every step rate is a
-- whole number of ticks. All times are kept as fractions of whole numbers and rounded once, at the
-- end, to the ticks of the region (floor(x + 1/2)), so nothing drifts, however long the region is.
--
-- What a row plays: its steps from loop start to loop end, without the skipped ones, in the order
-- of its playback mode, again and again to the end of the region. Each step lasts as long as its
-- rate says, so rows of different length or rate run against each other. Steps tied together are
-- one long step with the values of the first. Swing moves everything inside of two eighths or two
-- sixteenths: the first half gets longer, the second one shorter. Rows in triplets do not swing.
--
-- Chance and the random orders are not random at all: each roll is a number made of the pattern's
-- seed, the row, the step and the pass. So a pattern always gives the same notes, also after undo
-- or opening the project again, but each repetition gives others. engine.roll() takes another seed.
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
dofile(HERE .. "reapertino_compat.lua")
local engine = {}
local floor, max, min = math.floor, math.max, math.min

-- ---------------- Names and limits ----------------

engine.TICKS_PER_QUARTER = 960
engine.MOST_STEPS = 64
local MOST_ROWS = 128

-- step rates, in the order of the menus. T: triplet, D: dotted
engine.RATES = {
  { name = "4", ticks = 15360 },
  { name = "2", ticks = 7680 },
  { name = "1", ticks = 3840 },
  { name = "/2", ticks = 1920 },
  { name = "/4", ticks = 960 },
  { name = "/8", ticks = 480 },
  { name = "/16", ticks = 240 },
  { name = "/32", ticks = 120 },
  { name = "/64", ticks = 60 },
  { name = "1T", ticks = 2560 },
  { name = "2T", ticks = 1280 },
  { name = "4T", ticks = 640 },
  { name = "8T", ticks = 320 },
  { name = "16T", ticks = 160 },
  { name = "32T", ticks = 80 },
  { name = "1D", ticks = 5760 },
  { name = "2D", ticks = 2880 },
  { name = "4D", ticks = 1440 },
  { name = "8D", ticks = 720 },
  { name = "16D", ticks = 360 },
  { name = "32D", ticks = 180 },
  { name = "64D", ticks = 90 },
}
engine.RATE_NAME = {} -- [ticks] = name
for _, rate in ipairs(engine.RATES) do
  engine.RATE_NAME[rate.ticks] = rate.name
end

-- the pattern lengths of the menu, in steps
engine.LENGTHS = {
  { title = "4 Based", steps = { 16, 32, 48, 64 } },
  { title = "3 Based", steps = { 12, 24, 36, 48 } },
  { title = "5 Based", steps = { 20, 40, 60 } },
  { title = "7 Based", steps = { 14, 28, 42, 56 } },
}

engine.MODES = {
  { id = "fwd", title = "Forward" },
  { id = "rev", title = "Reverse" },
  { id = "ping", title = "Ping Pong" },
  { id = "pend", title = "Pendulum" },
  { id = "wander", title = "Wander" },
  { id = "shuffle", title = "Shuffle" },
  { id = "random", title = "Random" },
}
engine.MODE_NAME = {} -- [id] = title
for _, mode in ipairs(engine.MODES) do
  engine.MODE_NAME[mode.id] = mode.title
end

-- when a step plays
engine.CONDITIONS = {
  { id = "always", title = "Always" },
  { id = "cycle", title = "Recurrence" },
  { id = "first", title = "First Loop" },
  { id = "last", title = "Last Loop" },
}

-- the values of a step; letter: how the text of the pattern calls them
engine.FIELDS = {
  { name = "vel", letter = "v", normal = 100, low = 1, high = 127 },
  { name = "gate", letter = "g", normal = 100, low = 1, high = 100 },
  { name = "note", letter = "n", normal = 0, low = -127, high = 127 },
  { name = "oct", letter = "o", normal = 0, low = -4, high = 4 },
  { name = "rep", letter = "r", normal = 1, low = 1, high = 16 },
  { name = "chance", letter = "c", normal = 100, low = 0, high = 100 },
  { name = "off", letter = "f", normal = 0, low = -50, high = 50 },
  { name = "val", letter = "w", normal = 64, low = 0, high = 127 },
  { name = "it", letter = "i", normal = 1, low = 1, high = 16 },
  { name = "cyc", letter = "y", normal = 2, low = 1, high = 16 },
  { name = "ramp", letter = "a", normal = 0, low = -100, high = 100 },
  { name = "curve", letter = "u", normal = 0, low = -100, high = 100 },
  { name = "dist", letter = "d", normal = 0, low = -100, high = 100 },
}
local FIELD_OF_LETTER = {}
engine.FIELD = {} -- [name] = its entry in FIELDS
for _, field in ipairs(engine.FIELDS) do
  engine.FIELD[field.name] = field
  FIELD_OF_LETTER[field.letter] = field
end

-- General MIDI
engine.DRUM_NAMES = {
  [35] = "Kick 2",
  [36] = "Kick 1",
  [37] = "Side Stick",
  [38] = "Snare 1",
  [39] = "Hand Clap",
  [40] = "Snare 2",
  [41] = "Floor Tom Low",
  [42] = "Hi-Hat Closed",
  [43] = "Floor Tom High",
  [44] = "Hi-Hat Pedal",
  [45] = "Tom Low",
  [46] = "Hi-Hat Open",
  [47] = "Tom Low-Mid",
  [48] = "Tom High-Mid",
  [49] = "Crash 1",
  [50] = "Tom High",
  [51] = "Ride 1",
  [52] = "China",
  [53] = "Ride Bell",
  [54] = "Tambourine",
  [55] = "Splash",
  [56] = "Cowbell",
  [57] = "Crash 2",
  [58] = "Vibraslap",
  [59] = "Ride 2",
  [60] = "Bongo High",
  [61] = "Bongo Low",
  [62] = "Conga Mute",
  [63] = "Conga High",
  [64] = "Conga Low",
  [65] = "Timbale High",
  [66] = "Timbale Low",
  [67] = "Agogo High",
  [68] = "Agogo Low",
  [69] = "Cabasa",
  [70] = "Maracas",
  [71] = "Whistle Short",
  [72] = "Whistle Long",
  [73] = "Guiro Short",
  [74] = "Guiro Long",
  [75] = "Claves",
  [76] = "Woodblock High",
  [77] = "Woodblock Low",
  [78] = "Cuica Mute",
  [79] = "Cuica Open",
  [80] = "Triangle Mute",
  [81] = "Triangle Open",
}
engine.CONTROLLER_NAMES = {
  [1] = "Modulation",
  [2] = "Breath",
  [4] = "Foot Controller",
  [5] = "Portamento Time",
  [7] = "Volume",
  [10] = "Pan",
  [11] = "Expression",
  [64] = "Sustain",
  [65] = "Portamento",
  [66] = "Sostenuto",
  [67] = "Soft Pedal",
  [71] = "Resonance",
  [72] = "Release",
  [73] = "Attack",
  [74] = "Cutoff",
  [91] = "Reverb Send",
  [93] = "Chorus Send",
}
local NOTE_LETTERS = { "C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B" }

-- REAPER calls note 60 C4, unless its preference moves the octaves
function engine.octave_offset()
  return r.SNM_GetIntConfigVar and r.SNM_GetIntConfigVar("midioctoffs", 1) or 1
end

function engine.pitch_name(pitch)
  local octave = pitch // 12 - 2 + engine.octave_offset()
  return NOTE_LETTERS[pitch % 12 + 1] .. octave
end

-- ---------------- A pattern ----------------
--
-- pattern:
--   len      steps, 1 to 64
--   rate     ticks of a step
--   mode     playback mode, an id of MODES
--   swing    50 (none) to 75
--   div      what swings: 240 = sixteenths, 480 = eighths
--   legato   true: a note with a gate of 100 % touches the next one
--   ch       MIDI channel, 1 to 16
--   slide    automation: true = moves to the next value, false = the value stays
--   mono     true: one row of notes at a time in a column (only the window cares)
--   drums    true: the rows are drums, they are called by DRUM_NAMES
--   seed     decides chance and the random orders
--   ids      the last number that was given to a row
--   rows     from top to bottom
--   w        what stands in the region, see reapertino_pattern_region.lua
-- row:
--   id       its number, never given twice in a pattern
--   kind     "note", "cc", "bend" (pitch bend) or "press" (channel pressure)
--   num      pitch or number of the controller
--   a, b     loop start and loop end, nil: first and last step of the pattern
--   rate, mode, ch, slide    nil: as the pattern
--   name, icon, color, mute, solo
--   melodic  true: its steps have pitches of their own
--   steps    {[1 to 64] = step, or nil}
-- step:
--   on, tie (with the next step), skip, rate (ticks), cond (an id of CONDITIONS)
--   and the values of FIELDS. A value that is normal is left out; a step that says nothing is nil

function engine.new_seed()
  return math.random(1, 0x7FFFFFFF)
end

function engine.new_pattern(length, rate)
  return {
    len = length or 16,
    rate = rate or 240,
    mode = "fwd",
    swing = 50,
    div = 240,
    legato = false,
    ch = 1,
    slide = false,
    seed = engine.new_seed(),
    ids = 0,
    rows = {},
  }
end

-- at: the place of the new row, nil: at the bottom
function engine.add_row(pattern, kind, number, at)
  pattern.ids = pattern.ids + 1
  local row = { id = pattern.ids, kind = kind, num = number, steps = {} }
  table.insert(pattern.rows, at or #pattern.rows + 1, row)
  return row
end

-- a value of step i, the normal one when the step does not say
function engine.get(row, i, name)
  local step = row.steps[i]
  local value = step and step[name]
  if value == nil then
    local field = engine.FIELD[name]
    return field and field.normal
  end
  return value
end

local function says_nothing(step)
  for _, value in pairs(step) do
    if value then
      return false
    end
  end
  return true
end

-- sets a value of step i. -> true when that is new
function engine.put(row, i, name, value)
  local field = engine.FIELD[name]
  if field and value then
    value = max(field.low, min(field.high, floor(value + 0.5)))
    if value == field.normal then
      value = nil
    end
  end
  value = value or nil -- false is left out too
  local step = row.steps[i]
  if (step and step[name] or nil) == value then
    return false
  end
  if not step then
    step = {}
    row.steps[i] = step
  end
  step[name] = value
  if says_nothing(step) then
    row.steps[i] = nil
  end
  return true
end

local function copy(value)
  if type(value) ~= "table" then
    return value
  end
  local new = {}
  for k, v in pairs(value) do
    new[k] = copy(v)
  end
  return new
end
engine.copy = copy

-- the steps that a row plays: from its first to its last one
function engine.first_step(row)
  return row.a or 1
end

function engine.last_step(pattern, row)
  return max(engine.first_step(row), min(pattern.len, row.b or pattern.len))
end

function engine.row_rate(pattern, row)
  return row and row.rate or pattern.rate
end

function engine.row_mode(pattern, row)
  return row and row.mode or pattern.mode
end

function engine.channel(pattern, row)
  return row.ch or pattern.ch
end

function engine.pattern_ticks(pattern)
  return pattern.len * pattern.rate
end

-- rates of triplets: 2560, 1280, 640, 320, 160, 80
function engine.is_triplet(rate)
  return rate % 3 ~= 0 and rate % 5 == 0
end

-- which rows are heard: mute and solo. -> {[place of the row] = true or false}
function engine.audible(pattern)
  local any_solo = false
  for _, row in ipairs(pattern.rows) do
    any_solo = any_solo or row.solo
  end
  local audible = {}
  for i, row in ipairs(pattern.rows) do
    audible[i] = not row.mute and (not any_solo or row.solo) or false
  end
  return audible
end

-- other chance and other random orders from now on
function engine.roll(pattern)
  local before = pattern.seed
  repeat
    pattern.seed = engine.new_seed()
  until pattern.seed ~= before
  return true
end

-- ---------------- The text of a pattern ----------------
--
-- 1|len=16;rate=240;...|id=1;kind=note;num=36;name=Kick;...:1x,5xv90|...|@what stands in the region
--
-- The first 1 is the version. Then the pattern, each row with its steps, and the state of the
-- region. A step is its number, then x (on), t (tie), k (skip), R240 (rate), Ccycle. (condition)
-- and the letters of FIELDS with their value. Names are written with %20 and the like.

local PATTERN_KEYS =
  { "len", "rate", "mode", "swing", "div", "legato", "ch", "slide", "seed", "ids", "drums", "mono" }
local ROW_KEYS = {
  "id",
  "kind",
  "num",
  "name",
  "mute",
  "solo",
  "rate",
  "mode",
  "a",
  "b",
  "ch",
  "slide",
  "icon",
  "color",
  "melodic",
}
local REGION_KEYS = { "phase", "len", "eff", "stop", "lead", "sum", "raw", "quant", "loop", "q0" }
-- all others are numbers, or "yes"
local TEXT_KEYS =
  { name = true, quant = true, sum = true, raw = true, mode = true, kind = true, icon = true }

local function escape(text)
  text = text:gsub("[^%w%-_.+# ]", function(char)
    return ("%%%02X"):format(char:byte())
  end)
  return (text:gsub(" ", "%%20"))
end

local function unescape(text)
  return (text:gsub("%%(%x%x)", function(hex)
    return string.char(tonumber(hex, 16))
  end))
end

local function number_text(value)
  if math.type(value) == "integer" then
    return tostring(value)
  end
  if value == floor(value) and math.abs(value) < 1e15 then
    return ("%d"):format(value)
  end
  return ("%.17g"):format(value)
end

-- key=value;key=value
local function encode_values(from, keys)
  local parts = {}
  for _, key in ipairs(keys) do
    local value = from[key]
    if value == true then
      parts[#parts + 1] = key .. "=yes"
    elseif type(value) == "number" then
      parts[#parts + 1] = key .. "=" .. number_text(value)
    elseif value then
      parts[#parts + 1] = key .. "=" .. escape(value)
    end
  end
  return table.concat(parts, ";")
end

local function decode_values(text)
  local values = {}
  for key, value in text:gmatch("(%w+)=([^;]*)") do
    if TEXT_KEYS[key] then
      values[key] = unescape(value)
    elseif value == "yes" then
      values[key] = true
    else
      values[key] = math.tointeger(tonumber(value)) or tonumber(value)
    end
  end
  return values
end

local function encode_step(i, step)
  local text = tostring(i)
  if step.on then
    text = text .. "x"
  end
  if step.tie then
    text = text .. "t"
  end
  if step.skip then
    text = text .. "k"
  end
  if step.rate then
    text = text .. "R" .. step.rate
  end
  if step.cond then
    text = text .. "C" .. step.cond .. "."
  end
  for _, field in ipairs(engine.FIELDS) do
    if step[field.name] then
      text = text .. field.letter .. step[field.name]
    end
  end
  return text
end

local function encode_steps(row)
  local places = {}
  for i in pairs(row.steps) do
    places[#places + 1] = i
  end
  table.sort(places)
  local parts = {}
  for _, i in ipairs(places) do
    parts[#parts + 1] = encode_step(i, row.steps[i])
  end
  return table.concat(parts, ",")
end

local function decode_step(text)
  local step = {}
  text = text:gsub("C(%a+)%.", function(id)
    for _, condition in ipairs(engine.CONDITIONS) do
      if condition.id == id and id ~= "always" then
        step.cond = id
      end
    end
    return ""
  end)
  for letter, digits in text:gmatch("(%a)(%-?%d*)") do
    local number = tonumber(digits)
    local field = FIELD_OF_LETTER[letter]
    if letter == "x" then
      step.on = true
    elseif letter == "t" then
      step.tie = true
    elseif letter == "k" then
      step.skip = true
    elseif letter == "R" then
      step.rate = engine.RATE_NAME[number] and number or nil
    elseif field and number then
      local value = max(field.low, min(field.high, floor(number)))
      if value ~= field.normal then
        step[field.name] = value
      end
    end
  end
  return step
end

local function decode_steps(text)
  local steps = {}
  for part in text:gmatch("[^,]+") do
    local i, rest = part:match("^(%d+)(.*)$")
    i = tonumber(i)
    if i and i >= 1 and i <= engine.MOST_STEPS then
      local step = decode_step(rest)
      if not says_nothing(step) then
        steps[i] = step
      end
    end
  end
  return steps
end

-- bare: without the state of the region, for files and the clipboard
function engine.encode(pattern, bare)
  local parts = { "1", encode_values(pattern, PATTERN_KEYS) }
  for _, row in ipairs(pattern.rows) do
    parts[#parts + 1] = encode_values(row, ROW_KEYS) .. ":" .. encode_steps(row)
  end
  if pattern.w and not bare then
    parts[#parts + 1] = "@" .. encode_values(pattern.w, REGION_KEYS)
  end
  return table.concat(parts, "|")
end

-- a whole number between two limits, else the normal value
local function whole(value, low, high, normal)
  value = math.tointeger(value)
  return value and value >= low and value <= high and value or normal
end

local ROW_KINDS = { note = true, cc = true, bend = true, press = true }

local function decode_header(text)
  local pattern = decode_values(text)
  pattern.len = whole(pattern.len, 1, engine.MOST_STEPS, 16)
  pattern.rate = engine.RATE_NAME[pattern.rate] and pattern.rate or 240
  pattern.mode = engine.MODE_NAME[pattern.mode] and pattern.mode or "fwd"
  pattern.swing = whole(pattern.swing, 50, 75, 50)
  pattern.div = pattern.div == 480 and 480 or 240
  pattern.legato = pattern.legato == true
  pattern.ch = whole(pattern.ch, 1, 16, 1)
  pattern.slide = pattern.slide == true
  pattern.mono = pattern.mono == true or nil
  pattern.drums = pattern.drums == true or nil
  pattern.seed = whole(pattern.seed, 0, math.maxinteger, 1)
  pattern.ids = whole(pattern.ids, 0, 1 << 40, 0)
  pattern.rows = {}
  return pattern
end

local function decode_row(pattern, text, steps)
  local row = decode_values(text)
  if not ROW_KINDS[row.kind] then
    return
  end
  if row.kind == "cc" then
    row.num = whole(row.num, 0, 119, 1)
  else
    row.num = whole(row.num, 0, 127, 60)
  end
  row.a = whole(row.a, 1, engine.MOST_STEPS)
  row.b = whole(row.b, 1, engine.MOST_STEPS)
  row.ch = whole(row.ch, 1, 16)
  row.rate = engine.RATE_NAME[row.rate] and row.rate or nil
  row.mode = engine.MODE_NAME[row.mode] and row.mode or nil
  if not whole(row.id, 1, 1 << 40) then
    pattern.ids = pattern.ids + 1
    row.id = pattern.ids
  end
  pattern.ids = max(pattern.ids, row.id)
  row.steps = decode_steps(steps)
  return row
end

-- nil when it is no pattern. A damaged or newer text never breaks anything: what makes no sense is
-- left out
function engine.decode(text)
  if type(text) ~= "string" or text:sub(1, 2) ~= "1|" then
    return nil
  end
  local parts = {}
  for part in (text:sub(3) .. "|"):gmatch("([^|]*)|") do
    parts[#parts + 1] = part
  end
  local pattern = decode_header(parts[1] or "")
  for n = 2, #parts do
    if parts[n]:sub(1, 1) == "@" then
      local written = decode_values(parts[n]:sub(2))
      if written.phase and written.len and written.eff and written.sum then
        pattern.w = written
      end
    else
      local values, steps = parts[n]:match("^([^:]*):(.*)$")
      if values and #pattern.rows < MOST_ROWS then
        pattern.rows[#pattern.rows + 1] = decode_row(pattern, values, steps)
      end
    end
  end
  return pattern
end

-- ---------------- The other parts of the engine ----------------

for _, part in ipairs({ "notes", "region", "convert" }) do
  assert(loadfile(HERE .. "reapertino_pattern_" .. part .. ".lua"))(engine)
end
return engine
