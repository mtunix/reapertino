-- Smart Controls, part of the engine: where a parameter stands, and moving it.
-- Loaded by reapertino_smart_engine.lua.
--
-- For most plug-ins REAPER knows the value. Some tell REAPER an old one after Undo, Redo or opening
-- a project: those have rules in reapertino_smart_late.lua. For them the value that REAPER reports is
-- compared with the state of the plug-in, once after every change of the project.
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
local LATE_PLUGINS = dofile(HERE .. "reapertino_smart_late.lua")
local abs, max, min = math.abs, math.max, math.min

-- a value that was just set comes into the state of the plug-in a moment later. Until then the
-- value that REAPER reports counts
local STATE_FOLLOWS_AFTER = 0.6 -- seconds
local SAME_VALUE = 0.002 -- two values that differ by no more are the same
local LONGEST_WAIT_FOR_STATE = 0.08 -- seconds, before an undo step
local LONGEST_WAIT_FOR_WAKING = 0.3 -- seconds

return function(E)
  -- reapertino_sounds.lua decodes the state of a plug-in. Loaded when it is needed for the first time
  local Sounds
  function E.plugin_state(track, plugin)
    Sounds = Sounds or dofile(HERE .. "reapertino_sounds.lua")
    return Sounds.decode(E.config(track, plugin.fx, "vst_chunk")) or ""
  end
  local plugin_state = E.plugin_state

  -- ---------------- Plug-ins that tell REAPER an old value ----------------

  -- GUID of the plug-in -> what was read from its state:
  --   changes     count of the project's changes at that time
  --   in_state    what the rules of the plug-in have read, see reapertino_smart_late.lua
  --   checked     number of a parameter -> {reported = what REAPER says, value = where it stands,
  --               nil: nobody knows}
  --   seen        number of a parameter -> {kept = value in the state, reported, lost = true when
  --               nobody knows where it stands}
  --   seen_before the same from the reading before this one
  --   turned      number of a parameter -> time when it was turned here
  --   read_again  time when the state must be read again
  local readings = {}

  local function read_state(track, plugin, rules, changes, now)
    local last = readings[plugin.guid]
    local reading = {
      changes = changes,
      in_state = rules.read(plugin_state(track, plugin)),
      checked = {},
      seen = {},
      seen_before = last and last.seen or {},
      turned = last and last.turned or {},
    }
    readings[plugin.guid] = reading
    for param, time in pairs(reading.turned) do
      if now - time > STATE_FOLLOWS_AFTER then
        reading.turned[param] = nil
      else
        reading.read_again = now + STATE_FOLLOWS_AFTER
      end
    end
    return reading
  end

  -- a value of the state on the scale of the parameter, from 0 to 1
  local function on_scale(rules, kept, low, high, stepped)
    return max(0, min(1, rules.place(kept.value, low, high, stepped)))
  end

  -- compares what REAPER reports with the state. -> {reported, value}
  local function check_with_state(track, plugin, param, reported, rules, reading)
    local checked = { reported = reported, value = reported }
    local scan = E.scan(track, plugin)
    local kept = reading.in_state.values[E.stable_ident(scan.ident[param] or "")]
    if not kept then
      return checked
    end
    local low, high, stepped = rules.range(kept.name, scan.name[param], reading.in_state)
    if kept.wide then
      low = nil
    end
    if low then
      local value = on_scale(rules, kept, low, high, stepped)
      local tolerance = stepped and 0.45 / (high - low) or SAME_VALUE
      if abs(value - reported) > tolerance then
        checked.value = value
      end
    else
      -- The range is not known. When only one of the two has moved since the last time, they no
      -- longer say the same
      local before = reading.seen_before[param]
      if before then
        local state_moved = before.kept ~= kept.value
        local report_moved = before.reported ~= reported
        if before.lost or state_moved ~= report_moved then
          checked.value = nil
        end
      end
    end
    reading.seen[param] = {
      kept = kept.value,
      reported = reported,
      lost = checked.value == nil,
    }
    return checked
  end

  -- -> the value from 0 to 1, and true when nobody knows it (then it is what REAPER reports)
  function E.value_now(track, plugin, param)
    local reported = r.TrackFX_GetParamNormalized(track, plugin.fx, param)
    local rules = LATE_PLUGINS[plugin.key]
    if not rules or not E.is_online(plugin) then
      return reported
    end
    local reading = readings[plugin.guid]
    local changes, now = r.GetProjectStateChangeCount(0), r.time_precise()
    if
      not reading
      or reading.changes ~= changes
      or reading.read_again and now > reading.read_again
    then
      reading = read_state(track, plugin, rules, changes, now)
    end
    if reading.turned[param] then
      return reported
    end
    local checked = reading.checked[param]
    if not checked then
      checked = check_with_state(track, plugin, param, reported, rules, reading)
      reading.checked[param] = checked
    end
    if checked.reported ~= reported then
      -- moved since then, so REAPER knows it again
      reading.checked[param] = { reported = reported, value = reported }
      local seen = reading.seen[param]
      if seen then
        seen.reported, seen.lost = reported, false
      end
      return reported
    end
    return checked.value or reported, checked.value == nil
  end

  -- does this plug-in tell REAPER old values?
  function E.is_late(plugin)
    return LATE_PLUGINS[plugin.key] ~= nil
  end

  -- true when nobody knows where the parameter of this control stands
  function E.unknown(track, control)
    local main = control.main
    if not main or not E.is_late(main.f) then
      return false
    end
    local _, unknown = E.value_now(track, main.f, main.p)
    return unknown == true
  end

  -- The last resort, at a click: gives the plug-in its own state, then REAPER knows all values. No
  -- undo step, but notes that sound are cut
  function E.ask_again(track, plugin)
    local state = E.config(track, plugin.fx, "vst_chunk")
    if state ~= "" then
      r.TrackFX_SetNamedConfigParm(track, plugin.fx, "vst_chunk", state)
    end
    readings[plugin.guid] = nil
  end

  -- ---------------- Moving a parameter ----------------

  function E.set_value(track, plugin, param, value)
    r.TrackFX_SetParamNormalized(track, plugin.fx, param, value)
    local reading = readings[plugin.guid]
    if reading then
      local now = r.time_precise()
      reading.turned[param] = now
      reading.read_again = now + STATE_FOLLOWS_AFTER
      if reading.seen[param] then
        reading.seen[param].lost = false
      end
    end
  end

  -- does the state of the plug-in have all values that were just turned?
  local function state_has_turned_values(track, plugin, rules, reading)
    local scan = E.scan(track, plugin)
    local in_state = rules.read(plugin_state(track, plugin))
    local has_all = true
    for param, time in pairs(reading.turned) do
      local kept = in_state.values[E.stable_ident(scan.ident[param] or "")]
      if kept and r.time_precise() - time < 1 then
        local low, high, stepped = rules.range(kept.name, scan.name[param], in_state)
        if low and not stepped then
          local reported = r.TrackFX_GetParamNormalized(track, plugin.fx, param)
          if abs(on_scale(rules, kept, low, high) - reported) > SAME_VALUE then
            has_all = false
          end
        end
      end
    end
    return has_all
  end

  -- Before an undo step: a step that is made in the same moment as the last turn would keep the
  -- value before it. Waits until the state has what was turned
  function E.wait_for_states(track)
    for _, plugin in ipairs(E.chain(track)) do
      local rules, reading = LATE_PLUGINS[plugin.key], readings[plugin.guid]
      if rules and rules.slow and reading and next(reading.turned) and E.is_online(plugin) then
        local till = r.time_precise() + LONGEST_WAIT_FOR_STATE
        repeat
          local done = state_has_turned_values(track, plugin, rules, reading)
        until done or r.time_precise() > till
      end
    end
  end

  -- ---------------- Filters that are asleep ----------------
  -- Surge XT puts a filter that is off to sleep. No parameter wakes it, only the state does

  -- is the filter with this name asleep?
  function E.is_sleeping(track, plugin, filter)
    E.value_now(track, plugin, 0) -- reads the state when it is out of date
    local reading = readings[plugin.guid]
    local sleeping = reading and reading.in_state.asleep
    return sleeping and sleeping[filter] or false
  end

  -- the state of the plug-in with this filter awake and of this type (0 to 1), or nil
  function E.state_with_filter(track, plugin, filter, type_value)
    return LATE_PLUGINS[plugin.key].wake(plugin_state(track, plugin), filter, type_value)
  end

  -- gives the plug-in this state and waits until the filter is awake. The plug-in takes it a moment
  -- later. An undo step before that finds nothing new, and then Undo would take back something else
  function E.wake_filter(track, plugin, filter, new_state)
    r.TrackFX_SetNamedConfigParm(track, plugin.fx, "vst_chunk", Sounds.encode(new_state))
    readings[plugin.guid] = nil
    local rules = LATE_PLUGINS[plugin.key]
    local till = r.time_precise() + LONGEST_WAIT_FOR_WAKING
    repeat
      local sleeping = rules.read(plugin_state(track, plugin)).asleep
    until not (sleeping and sleeping[filter]) or r.time_precise() > till
  end
end
