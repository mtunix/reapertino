-- Plug-ins that tell REAPER an old value. After Undo and Redo, Surge XT and Six Sines answer with
-- the values from before that step, and Six Sines with those of its start
-- sound when a project was opened or a track was copied. What they play is right, and so is their
-- state. So the engine of the Smart Controls reads the values there.
-- Nothing is written: setting the state again would help too, but it stops the notes that sound.
--
-- read(state) -> {ident -> {value as the plug-in keeps it, its name there}}; range(name in the
-- state, name of the parameter, all) -> lowest, highest, true when it has steps;
-- nil: not known, for example because it changes with the type of an effect. Measured with every
-- parameter at 0, 1/4 and 1 (December 2026), tests/test_smart.py asks again.
local floor = math.floor
local function rules(list, s)
  for _, q in ipairs(list) do
    if s:find(q[1]) then
      return q[2], q[3], q[4]
    end
  end
end
local SURGE = {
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
-- the seven knobs of an oscillator, by its type. Types and knobs that are not here: not known
local OSC = {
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
local surge = {
  read = function(s)
    local o = {}
    for name, rest in s:gmatch("<([%l%d_]+) ([^>]*)") do
      local v = tonumber(rest:match('value="([^"]*)"'))
      -- its ident is made from the name
      if v then
        local h = 0
        for i = 1, #name do
          h = (31 * h + name:byte(i)) & 0xFFFFFFFF
        end
        o[tostring(h & 0x7FFFFFFF)] =
          { v, name, wide = rest:find('extend_range="1"', 1, true) ~= nil }
        o[name] = v
        if rest:find('deactivated="1"', 1, true) then
          o.asleep = o.asleep or {}
          o.asleep[name] = true
        end
      end
    end
    return o
  end,
  range = function(name, _, all)
    if name == "volume" then
      return -48, 0
    elseif name == "scene_active" then
      return nil
    end
    local scene, s = name:match("^([ab]_)(.+)$")
    if not s then
      return nil
    elseif s == "volume" then
      return 0, 1
    end
    local n, k = s:match("^osc(%d)_param(%d)$")
    if n then
      local q = OSC[all[scene .. "osc" .. n .. "_type"]]
      q = q and q[tonumber(k) + 1]
      if q then
        return q[1], q[2], q[3]
      end
      return nil
    end
    return rules(SURGE, s)
  end,
  value = function(v, lo, hi, step)
    v = (v - lo) / (hi - lo)
    return step and 0.005 + 0.99 * v or v
  end,
  -- the start sound has its filters asleep: no parameter wakes them, only the state does. The new
  -- type goes in with it, because the plug-in takes a state a moment later and
  -- would forget a type that was set in between. The text keeps its length, which stands in front of it
  wake = function(s, name, v)
    local n = floor(33 * (v - 0.005) / 0.99 + 0.5)
    local done
    s = s:gsub(
      "(<" .. name .. ' [^>]*value=")(%d+)(" deactivated=")1(")( */>)',
      function(a, old, b, c, z)
        local new = tostring(n)
        local free = #z - 2 + #old - #new
        if free < 0 then
          return nil
        end
        done = true
        return a .. new .. b .. "0" .. c .. (" "):rep(free) .. "/>"
      end
    )
    return done and s or nil
  end,
}
local SIX = {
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
local NOT = { [" LFO Shape$"] = true, [" Phase Map Shape$"] = true }
local six = {
  read = function(s)
    local o = {}
    for id, v in s:gmatch('<p id="(%d+)" v="([^"]*)"') do
      v = tonumber(v)
      if v then
        o[id] = { v, id }
      end
    end
    return o
  end,
  range = function(_, name)
    for a in pairs(NOT) do
      if name:find(a) then
        return nil
      end
    end
    return rules(SIX, name)
  end,
  value = function(v, lo, hi)
    return (v - lo) / (hi - lo)
  end,
}
six.slow = true -- a value that was just set comes into its state a moment later
return { surgext = surge, sixsines = six, sixsinessevenouts = six }
