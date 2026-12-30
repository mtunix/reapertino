-- MIDI Transform: the conditions and operations there are, their limits, the presets, and a set as
-- text. Used by reapertino_transform_engine.lua, which does the work, and by the panel. Nothing
-- here knows about notes, regions or windows.
--
-- A set says which notes are taken and what happens to them:
--   preset      id of the preset it began as, nil for one of the user
--   conditions  {[column] = {how, a, b}}
--   operations  {[column] = {how, a, b}}
-- how is an id from the lists below, a and b are its values, nil when it needs none.
--
-- Values: positions are quarter notes from the start of the project, lengths and grids are quarter
-- notes, channels count from 1, factors are plain numbers.
local floor, max, min = math.floor, math.max, math.min
local Sets = {}

Sets.COLUMNS = { "position", "channel", "pitch", "velocity", "length" }

local TICK = 1 / 960 -- in quarter notes
local LONGEST = 4000 -- quarter notes, a thousand bars

-- ---------------- Kinds of values ----------------

-- lowest, highest, whole = only whole numbers
Sets.KINDS = {
  position = { lowest = 0, highest = 1e6 },
  channel = { lowest = 1, highest = 16, whole = true },
  pitch = { lowest = 0, highest = 127, whole = true },
  velocity = { lowest = 1, highest = 127, whole = true },
  length = { lowest = TICK, highest = LONGEST },
  -- how far something goes. Subtracting is an operation of its own, but a negative transposition is
  -- what everybody types
  channels = { lowest = -15, highest = 15, whole = true },
  semitones = { lowest = -127, highest = 127, whole = true },
  steps = { lowest = -126, highest = 126, whole = true },
  distance = { lowest = 0, highest = LONGEST },
  -- how far something goes at most, up or down
  spread_semitones = { lowest = 0, highest = 127, whole = true },
  spread_steps = { lowest = 0, highest = 126, whole = true },
  factor = { lowest = 0.01, highest = 100 },
  grid = { lowest = 1 / 64, highest = LONGEST },
}

function Sets.clamp(kind, value)
  local limits = Sets.KINDS[kind]
  if limits.whole then
    value = floor(value + 0.5)
  end
  return max(limits.lowest, min(limits.highest, value))
end

-- ---------------- Conditions ----------------

-- values: how many a condition needs
Sets.CONDITIONS = {
  { id = "all", name = "All", values = 0 },
  { id = "equal", name = "=", values = 1 },
  { id = "unequal", name = "Unequal", values = 1 },
  { id = "most", name = "<=", values = 1 },
  { id = "least", name = ">=", values = 1 },
  { id = "inside", name = "Inside", values = 2 },
  { id = "outside", name = "Outside", values = 2 },
}

-- ---------------- Operations ----------------

local OPERATION_NAMES = {
  thru = "Thru",
  fix = "Fix",
  add = "Add",
  sub = "Sub",
  mul = "Mul",
  div = "Div",
  scale = "Scale",
  min = "Min",
  max = "Max",
  range = "Range",
  flip = "Flip",
  reverse = "Reverse",
  random = "Random",
  spread = "+-Random",
  crescendo = "Crescendo",
  quantize = "Quantize",
}

-- The operations of a column, in the order of the menu: {id, kinds of its values ...}
local OPERATIONS = {
  position = {
    { "thru" },
    { "add", "distance" },
    { "sub", "distance" },
    { "mul", "factor" },
    { "div", "factor" },
    { "flip", "position" },
    { "reverse" },
    { "spread", "distance" },
    { "quantize", "grid" },
  },
  channel = {
    { "thru" },
    { "fix", "channel" },
    { "add", "channels" },
    { "sub", "channels" },
  },
  pitch = {
    { "thru" },
    { "fix", "pitch" },
    { "add", "semitones" },
    { "sub", "semitones" },
    { "min", "pitch" },
    { "max", "pitch" },
    { "range", "pitch", "pitch" },
    { "flip", "pitch" },
    { "random", "pitch", "pitch" },
    { "spread", "spread_semitones" },
    { "crescendo", "pitch", "pitch" },
  },
  velocity = {
    { "thru" },
    { "fix", "velocity" },
    { "add", "steps" },
    { "sub", "steps" },
    { "mul", "factor" },
    { "div", "factor" },
    { "scale", "factor", "steps" },
    { "min", "velocity" },
    { "max", "velocity" },
    { "range", "velocity", "velocity" },
    { "flip", "velocity" },
    { "random", "velocity", "velocity" },
    { "spread", "spread_steps" },
    { "crescendo", "velocity", "velocity" },
  },
  length = {
    { "thru" },
    { "fix", "length" },
    { "add", "distance" },
    { "sub", "distance" },
    { "mul", "factor" },
    { "div", "factor" },
    { "min", "length" },
    { "max", "length" },
    { "range", "length", "length" },
    { "random", "length", "length" },
    { "spread", "distance" },
    { "quantize", "grid" },
  },
}

-- {[column] = {{id, name, kinds}, ...}}
Sets.OPERATIONS = {}
for column, list in pairs(OPERATIONS) do
  Sets.OPERATIONS[column] = {}
  for i, entry in ipairs(list) do
    Sets.OPERATIONS[column][i] = {
      id = entry[1],
      name = OPERATION_NAMES[entry[1]],
      kinds = { entry[2], entry[3] },
    }
  end
end

-- What a rule starts with when it was chosen from the menu, for each kind of value. first, second:
-- for two values. The place of a range comes from the project, see Sets.new.
local START_VALUES = {
  position = { 0, 4 },
  channel = { 1, 16 },
  pitch = { 48, 72 },
  velocity = { 40, 100 },
  length = { 0.25, 1 },
  channels = { 1 },
  semitones = { 12 },
  steps = { 10, 0 },
  distance = { 10 * TICK },
  spread_semitones = { 12 },
  spread_steps = { 10 },
  factor = { 2, 2 },
  grid = { 0.25 },
}
-- where the first of two values would be a poor start for one alone
local START_OF_ONE = {
  flip = { position = 0, pitch = 60, velocity = 64 },
  fix = { channel = 1, pitch = 60, velocity = 80, length = 0.25 },
  max = { pitch = 72, velocity = 100, length = 1 },
}

local function find(list, id)
  for _, entry in ipairs(list) do
    if entry.id == id then
      return entry
    end
  end
end

-- area: "conditions" or "operations"
function Sets.choices(area, column)
  if area == "conditions" then
    return Sets.CONDITIONS
  end
  return Sets.OPERATIONS[column]
end

-- The kinds of the values that a rule needs: none, one or two.
function Sets.kinds(area, column, how)
  local choice = find(Sets.choices(area, column), how)
  if not choice then
    return
  elseif area == "operations" then
    return choice.kinds
  end
  local kinds = {}
  for i = 1, choice.values do
    kinds[i] = column
  end
  return kinds
end

-- A rule as the menu makes it. context: see Sets.new.
function Sets.rule(area, column, how, context)
  local kinds = Sets.kinds(area, column, how)
  local rule = { how = how }
  for i, field in ipairs({ "a", "b" }) do
    local kind = kinds[i]
    if kind then
      rule[field] = START_VALUES[kind][i]
      if kind == "position" and context then
        rule[field] = i == 1 and context.left or context.right
      end
    end
  end
  local start = not kinds[2] and START_OF_ONE[how]
  if start and kinds[1] ~= "position" then
    rule.a = start[column] or rule.a
  end
  return rule
end

-- ---------------- Presets ----------------

local INSIDE = { how = "inside" } -- the values come from the project
local ALL_PITCHES = { how = "random" } -- from the lowest to the highest note there is

-- In the order of the menu.
Sets.PRESETS = {
  { id = "fixed_velocity", name = "Fixed Velocity", velocity = { how = "fix", a = 80 } },
  { id = "random_pitch", name = "Random Pitch", pitch = ALL_PITCHES },
  {
    id = "random_velocity",
    name = "Random Velocity",
    velocity = { how = "random", a = 40, b = 100 },
  },
  {
    id = "random_all",
    name = "Random Pitch, Velocity, Length",
    pitch = ALL_PITCHES,
    velocity = { how = "random", a = 40, b = 100 },
    length = { how = "random", a = 0.25, b = 1 },
  },
  {
    id = "crescendo",
    name = "Crescendo",
    range = INSIDE,
    velocity = { how = "crescendo", a = 40, b = 110 },
  },
  {
    id = "double_speed",
    name = "Double Speed",
    position = { how = "div", a = 2 },
    length = { how = "div", a = 2 },
  },
  {
    id = "half_speed",
    name = "Half Speed",
    position = { how = "mul", a = 2 },
    length = { how = "mul", a = 2 },
  },
  {
    id = "humanize",
    name = "Humanize",
    position = { how = "spread", a = 10 * TICK },
    velocity = { how = "spread", a = 10 },
    length = { how = "spread", a = 10 * TICK },
  },
  { id = "exact_quantize", name = "Exact Quantize", position = { how = "quantize", a = 0.25 } },
  {
    id = "reverse_position",
    name = "Reverse Position",
    range = INSIDE,
    position = { how = "reverse" },
  },
  { id = "reverse_pitch", name = "Reverse Pitch", pitch = { how = "flip", a = 60 } },
  { id = "transposition", name = "Transposition", pitch = { how = "add", a = 12 } },
  { id = "velocity_limiter", name = "Velocity Limiter", velocity = { how = "max", a = 100 } },
  { id = "fixed_length", name = "Fixed Note Length", length = { how = "fix", a = 0.25 } },
  { id = "maximum_length", name = "Maximum Note Length", length = { how = "max", a = 1 } },
  { id = "minimum_length", name = "Minimum Note Length", length = { how = "min", a = 0.25 } },
  {
    id = "quantize_length",
    name = "Quantize Note Length",
    length = { how = "quantize", a = 0.25 },
  },
}

-- A set that takes all notes and does nothing with them.
function Sets.empty()
  local set = { conditions = {}, operations = {} }
  for _, column in ipairs(Sets.COLUMNS) do
    set.conditions[column] = { how = "all" }
    set.operations[column] = { how = "thru" }
  end
  return set
end

-- A set from a preset. context: what the project gives it, see Engine.context:
--   left, right      the range of a preset that works on one
--   lowest, highest  pitches of the notes
function Sets.new(id, context)
  local set = Sets.empty()
  set.preset = id
  local preset = find(Sets.PRESETS, id)
  for _, column in ipairs(Sets.COLUMNS) do
    local rule = preset[column]
    if rule then
      set.operations[column] = { how = rule.how, a = rule.a, b = rule.b }
    end
  end
  if preset.range then
    set.conditions.position = { how = "inside", a = context.left, b = context.right }
  end
  if preset.pitch == ALL_PITCHES then
    set.operations.pitch.a, set.operations.pitch.b = context.lowest, context.highest
  end
  return set
end

function Sets.preset_name(id)
  local preset = find(Sets.PRESETS, id)
  return preset and preset.name
end

-- ---------------- A set as text ----------------
-- "c.position=inside,0,16;o.velocity=fix,80;": what is All or Thru is left out.

local function rule_as_text(rule)
  local parts = { rule.how }
  for _, value in ipairs({ rule.a, rule.b }) do
    parts[#parts + 1] = ("%.12g"):format(value)
  end
  return table.concat(parts, ",")
end

function Sets.as_text(set)
  local parts = {}
  for _, column in ipairs(Sets.COLUMNS) do
    local condition, operation = set.conditions[column], set.operations[column]
    if condition.how ~= "all" then
      parts[#parts + 1] = "c." .. column .. "=" .. rule_as_text(condition) .. ";"
    end
    if operation.how ~= "thru" then
      parts[#parts + 1] = "o." .. column .. "=" .. rule_as_text(operation) .. ";"
    end
  end
  return table.concat(parts)
end

-- What does not make sense is left out: the text may come from a later version.
function Sets.from_text(text)
  local set = Sets.empty()
  for area, column, how, values in text:gmatch("([co])%.(%l+)=(%l+)([^;]*);") do
    area = area == "c" and "conditions" or "operations"
    local kinds = set[area][column] and Sets.kinds(area, column, how)
    if kinds then
      local rule, count = { how = how }, 0
      for number in values:gmatch(",([^,]+)") do
        count = count + 1
        local value = tonumber(number)
        if value and value == value and kinds[count] then
          rule[count == 1 and "a" or "b"] = Sets.clamp(kinds[count], value)
        end
      end
      local is_whole = (rule.a ~= nil) == (kinds[1] ~= nil) and (rule.b ~= nil) == (kinds[2] ~= nil)
      if is_whole then
        set[area][column] = rule
      end
    end
  end
  return set
end

return Sets
