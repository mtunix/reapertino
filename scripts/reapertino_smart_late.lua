-- Plug-ins that tell REAPER an old value. After Undo and Redo, Surge XT and Six Sines answer with the
-- values from before that step, and Six Sines with those of its start sound when a project was
-- opened or a track was copied. What they play is right, and so is their state. So the engine of the
-- Smart Controls (reapertino_smart_engine_values.lua) reads the values there.
-- Nothing is written: setting the state again would help too, but it stops the notes that sound.
--
-- The file returns {key of the plug-in (E.key) -> rules}. Rules are
--
--   read(state)      takes the decoded state of the plug-in apart. ->
--                    {values = {ident -> {value = as the plug-in keeps it, name = its name there,
--                    wide = true when the user has extended its range}},
--                    by_name = {name there -> value}, for range(),
--                    asleep = {name of a filter -> true}, or nil}
--   range(name in the state, name of the parameter, what read() returned)
--                    -> lowest value, highest value, true when it has steps. nil: not known, for
--                    example because it changes with the type of an effect
--   place(value, low, high, stepped) -> the value from 0 to 1 that REAPER would report
--   wake(state, name of a filter, type from 0 to 1) -> the state with this filter awake, or nil.
--                    Only for plug-ins with asleep
--   slow             true: a value that was just set comes into the state a moment later
--
-- The ranges were measured with every parameter at 0, 1/4 and 1 (December 2026). The part "late" of
-- tests/test_smart.py measures them again.
local floor = math.floor

-- The first line whose pattern is in the name counts: {Lua pattern, lowest, highest, has steps}
local function find_range(ranges, name)
  for _, range in ipairs(ranges) do
    if name:find(range[1]) then
      return range[2], range[3], range[4]
    end
  end
end

-- ---------------- Surge XT ----------------
-- Its state is XML with a line <name value="..." .../> per parameter. The names begin with the scene,
-- "a_" or "b_", which is left out here

local SURGE_RANGES = {
  { "^env%d_attack$", -8, 5 },
  { "^env%d_decay$", -8, 5 },
  { "^env%d_release$", -8, 5 },
  { "^env%d_sustain$", 0, 1 },
  { "^lfo%d+_attack$", -8, 5 },
  { "^lfo%d+_decay$", -8, 5 },
  { "^lfo%d+_delay$", -8, 5 },
  { "^lfo%d+_hold$", -8, 5 },
  { "^lfo%d+_release$", -8, 5 },
  { "^lfo%d+_rate$", -7, 9 },
  { "^lfo%d+_magnitude$", 0, 1 },
  { "^lfo%d+_phase$", 0, 1 },
  { "^lfo%d+_sustain$", 0, 1 },
  { "^lfo%d+_deform$", -1, 1 },
  { "^filter1_cutoff$", -60, 70 },
  { "^filter%d_envmod$", -96, 96 },
  { "^filter%d_resonance$", 0, 1 },
  { "^filter%d_keytrack$", -1, 1 },
  { "^filter%d_type$", 0, 33, true },
  { "^ws_drive$", -24, 24 },
  { "^ws_type$", 0, 42, true },
  { "^lowcut$", -72, 15 },
  { "^send_fx_%d$", 0, 2 ^ (2 / 3) },
  { "^level_o%d$", 0, 1 },
  { "^level_noise$", 0, 1 },
  { "^level_ring%d%d$", 0, 1 },
  { "^level_pfg$", -48, 48 },
  { "^vca_level$", -48, 48 },
  { "^vca_velsense$", -48, 0 },
  { "^noisecol$", -1, 1 },
  { "^pan2?$", -1, 1 },
  { "^feedback$", -1, 1 },
  { "^f_balance$", -1, 1 },
  { "^drift$", 0, 1 },
  { "^fm_depth$", -48, 24 },
  { "^portamento$", -8, 2 },
  { "^pitch$", -7, 7 },
  { "^osc%d_pitch$", -7, 7 },
  { "^octave$", -3, 3, true },
  { "^osc%d_octave$", -3, 3, true },
}
-- The seven knobs of an oscillator, by its type: {lowest, highest, has steps}. Types and knobs that
-- are not here: not known
local SURGE_OSCILLATOR_RANGES = {
  [0] = { { -1, 1 }, { 0, 1 }, { 0, 1 }, { 0, 1 }, { 0, 60 }, { 0, 1 }, { 1, 16, true } },
  {
    [2] = { -1, 1 },
    [3] = { 0, 1 },
    [4] = { -60, 70 },
    [5] = { -60, 70 },
    [6] = { 0, 1 },
    [7] = { 1, 16, true },
  },
  { { 0, 1 }, { -1, 1 }, { 0, 1 }, { 0, 60 }, { -1, 1 }, { 0, 1 }, { 1, 16, true } },
  { { -1, 1 }, { 0, 1 }, { -60, 70 }, { -60, 70 }, { 0, 60 }, { 0, 1 }, { 1, 16, true } },
  [8] = { { -1, 1 }, { -1, 1 }, { -1, 1 }, { 0, 1 }, { 0, 60 }, { 0, 1 }, { 1, 16, true } },
}
local SURGE_FILTER_TYPES = 33 -- the highest type
-- of a parameter with steps REAPER reports 0.005 for the lowest and 0.995 for the highest
local SURGE_STEP_MARGIN = 0.005

local surge = {}

-- the ident of a parameter is a hash of its name, that of Java's String.hashCode
local function surge_ident(name)
  local hash = 0
  for i = 1, #name do
    hash = (31 * hash + name:byte(i)) & 0xFFFFFFFF
  end
  return tostring(hash & 0x7FFFFFFF)
end

function surge.read(state)
  local found = { values = {}, by_name = {}, asleep = nil }
  for name, attributes in state:gmatch("<([%l%d_]+) ([^>]*)") do
    local value = tonumber(attributes:match('value="([^"]*)"'))
    if value then
      local is_wide = attributes:find('extend_range="1"', 1, true) ~= nil
      found.values[surge_ident(name)] = { value = value, name = name, wide = is_wide }
      found.by_name[name] = value
      if attributes:find('deactivated="1"', 1, true) then
        found.asleep = found.asleep or {}
        found.asleep[name] = true
      end
    end
  end
  return found
end

function surge.range(name, _, found)
  if name == "volume" then
    return -48, 0
  elseif name == "scene_active" then
    return nil
  end
  local scene, in_scene = name:match("^([ab]_)(.+)$")
  if not scene then
    return nil
  elseif in_scene == "volume" then
    return 0, 1
  end
  local oscillator, knob = in_scene:match("^osc(%d)_param(%d)$")
  if oscillator then
    local oscillator_type = found.by_name[scene .. "osc" .. oscillator .. "_type"]
    local ranges = SURGE_OSCILLATOR_RANGES[oscillator_type]
    local range = ranges and ranges[tonumber(knob) + 1]
    if range then
      return range[1], range[2], range[3]
    end
    return nil
  end
  return find_range(SURGE_RANGES, in_scene)
end

function surge.place(value, low, high, stepped)
  local place = (value - low) / (high - low)
  if stepped then
    return SURGE_STEP_MARGIN + (1 - 2 * SURGE_STEP_MARGIN) * place
  end
  return place
end

-- The start sound has its filters asleep: no parameter wakes them, only the state does. The new type
-- goes in with it, because the plug-in takes a state a moment later and would forget a type that was
-- set in between. The text keeps its length, because the length stands in front of it
function surge.wake(state, filter, type_place)
  local steps = 1 - 2 * SURGE_STEP_MARGIN
  local new_type =
    tostring(floor(SURGE_FILTER_TYPES * (type_place - SURGE_STEP_MARGIN) / steps + 0.5))
  local is_done = false
  state = state:gsub(
    "(<" .. filter .. ' [^>]*value=")(%d+)(" deactivated=")1(")( */>)',
    function(before, old_type, between, quote, ending)
      -- spaces in front of "/>" make up for a type with more or fewer digits
      local spaces = #ending - 2 + #old_type - #new_type
      if spaces < 0 then
        return nil
      end
      is_done = true
      return before .. new_type .. between .. "0" .. quote .. (" "):rep(spaces) .. "/>"
    end
  )
  return is_done and state or nil
end

-- ---------------- Six Sines ----------------
-- Its state has a line <p id="..." v="..."/> per parameter. The ranges go by the name of the parameter

local SIX_SINES_RANGES = {
  { " to Extended Mode [MN]$", -1, 1 },
  { " Sweep Depth$", 0, 2 },
  { " Seq Step %d+$", -1, 1 },
  { " Mod Depth %d$", -1, 1 },
  { " Mod Source %d$", 0, 8192, true },
  { " Mod Target %d$", 0, 2000, true },
  { " Shape$", -1, 1 },
  { " LFO Deform$", -1, 1 },
  { " LFO Rate$", -7, 11 },
  { " Env Depth$", -1, 1 },
  { " LFO Depth$", -1, 1 },
  { " to Level$", -1, 1 },
  { "EnvToLevel$", -1, 1 },
  { " to Pan$", -1, 1 },
  { " to Depth$", -1, 1 },
  { " FB Amplitude$", -1, 1 },
  { "^Main Level$", 0, 1 },
  { " Mixer Level$", 0, 1 },
  { " Feedback Level$", -1, 1 },
  { " Depth$", 0, 1 },
  { " Pan$", -1, 1 },
  { "^Main High Pass$", 0, 3, true },
  { "^Main Low Pass$", 0, 5, true },
  { "^Main Saturation Drive$", 1, 3 },
  { "^Main Saturation Type$", 0, 2, true },
  { "^Main Portamento Time$", -8, 2 },
  { " Unison Voice Count$", 1, 5, true },
  { " Octave Transpose$", -3, 3, true },
  { " to Ratio$", -5, 5 },
  { " Source Ratio$", -5, 5 },
  { " Ratio %(Fine%)$", -200, 200 },
  { " Fine Tuning$", -200, 200 },
  { " Coarse Tuning$", -24, 24 },
  { " Active$", 0, 1, true },
  { " Env Delay$", 0, 1 },
  { " Env Attack$", 0, 1 },
  { " Env Hold$", 0, 1 },
  { " Env Decay$", 0, 1 },
  { " Env Sustain$", 0, 1 },
  { " Env Release$", 0, 1 },
  { " Velocity Sensitivity$", 0, 1 },
  { " Unison Stereo Field$", 0, 1 },
  { "^Main Unison Ratio Shift$", 0, 1 / 6 },
  { " Start Phase$", 0, 1 },
  { " Phase$", 0, 1 },
  { " Extended Mode [MN]$", 0, 1 },
}
-- names that end like others and have another range
local SIX_SINES_UNKNOWN = { " LFO Shape$", " Phase Map Shape$" }

local six_sines = { slow = true }

function six_sines.read(state)
  local found = { values = {}, by_name = {} }
  for id, text in state:gmatch('<p id="(%d+)" v="([^"]*)"') do
    local value = tonumber(text)
    if value then
      found.values[id] = { value = value, name = id }
    end
  end
  return found
end

function six_sines.range(_, name)
  for _, pattern in ipairs(SIX_SINES_UNKNOWN) do
    if name:find(pattern) then
      return nil
    end
  end
  return find_range(SIX_SINES_RANGES, name)
end

function six_sines.place(value, low, high)
  return (value - low) / (high - low)
end

return { surgext = surge, sixsines = six_sines, sixsinessevenouts = six_sines }
