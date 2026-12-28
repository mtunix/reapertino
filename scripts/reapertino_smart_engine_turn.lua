-- Smart Controls, part of the engine: turning a control, with one undo step for each turn, and
-- Compare. Loaded by reapertino_smart_engine.lua.
local r = reaper
local floor, max, min, abs = math.floor, math.max, math.min, math.abs

local SAME_PLACE = 1e-7 -- two values that differ by no more are the same
local OFF = 1e-6 -- a switch below this value is off
-- REAPER's automation modes (GetTrackAutomationMode, GetGlobalAutomationOverride)
local MODE_TRIM, MODE_READ, MODE_TOUCH, MODE_LATCH = 0, 1, 2, 4
local OVERRIDE_NONE_BUT_BYPASS = 6 -- global override: envelopes are bypassed
local PLAYING = 1 -- bit of GetPlayStateEx
local UNDO_ALL, UNDO_FX = -1, 2 -- flags of Undo_OnStateChangeEx2

return function(E)
  -- ---------------- Place of a control and value of a parameter ----------------

  -- place of the control from 0 to 1 -> value of the target
  local function to_param(control, target, place)
    place = max(0, min(1, place))
    if control.curve ~= 1 then
      place = place ^ control.curve
    end
    return target.lo + (target.hi - target.lo) * place
  end

  local function from_param(control, target, value)
    if target.hi == target.lo then
      return 0
    end
    local place = max(0, min(1, (value - target.lo) / (target.hi - target.lo)))
    if control.curve ~= 1 then
      place = place ^ (1 / control.curve)
    end
    return place
  end

  -- the value of a target now, from 0 to 1
  function E.raw(track, target)
    return (E.value_now(track, target.f, target.p))
  end

  -- place of the control now, nil: it has nothing to turn
  function E.get(track, control)
    local main = control.main
    if not main then
      return nil
    end
    return from_param(control, main, E.raw(track, main))
  end

  -- the text below the control; place: for this one instead of the present one
  function E.shown(track, control, place)
    local main = control.main
    if not main then
      return ""
    end
    if place then
      return E.text(track, main.f.fx, main.p, to_param(control, main, place))
    end
    if E.unknown(track, control) then
      return "?"
    end
    return E.text_now(track, main.f, main.p)
  end

  -- calls fn(target) for all targets of a control whose plug-in is still there
  local function each_target(track, control, fn)
    for _, target in ipairs(control.maps) do
      if target.p and E.there(track, target.f) then
        fn(target)
      end
    end
  end

  -- turns all parameters of a control, without an undo step. false when all plug-ins are gone
  function E.set(track, control, place)
    local any = false
    each_target(track, control, function(target)
      any = true
      -- a switch that belongs to a knob: only when it is off
      if not target.on or E.raw(track, target) < OFF then
        E.set_value(track, target.f, target.p, to_param(control, target, place))
      end
    end)
    return any
  end

  function E.release(track, control)
    each_target(track, control, function(target)
      r.TrackFX_EndParamEdit(track, target.f.fx, target.p)
    end)
  end

  -- where Alt-click puts it, nil: nobody knows
  function E.normal(track, control)
    local main = control.main
    if not main then
      return nil
    end
    if main.def then
      return from_param(control, main, main.def)
    end
    if control.two then
      return 0.5
    end
    local first_value = E.base(main)
    return first_value and from_param(control, main, first_value) or nil
  end

  -- ---------------- Automation ----------------

  -- does REAPER write automation now? Then it makes the undo step for it itself
  function E.writing(track, project)
    local mode = r.GetGlobalAutomationOverride()
    if mode < 0 or mode >= OVERRIDE_NONE_BUT_BYPASS then
      mode = r.GetTrackAutomationMode(track)
    end
    return mode >= MODE_TOUCH
      and mode <= MODE_LATCH
      and r.GetPlayStateEx(project or 0) & PLAYING == PLAYING
  end

  -- In Trim and Read a line with points decides: what a knob sends is not heard, or only until the
  -- line is played. Then the name of the mode, else nil
  function E.held(track, control)
    local mode = r.GetGlobalAutomationOverride()
    if mode == OVERRIDE_NONE_BUT_BYPASS then
      return nil
    elseif mode < 0 or mode > OVERRIDE_NONE_BUT_BYPASS then
      mode = r.GetTrackAutomationMode(track)
    end
    if mode ~= MODE_TRIM and mode ~= MODE_READ then
      return nil
    end
    for _, target in ipairs(control.maps) do
      if target.p and E.there(track, target.f) then
        local envelope = r.GetFXEnvelope(track, target.f.fx, target.p, false)
        if envelope and r.CountEnvelopePoints(envelope) > 0 then
          local _, active = r.GetSetEnvelopeInfo_String(envelope, "ACTIVE", "", false)
          if active == "1" then
            return mode == MODE_TRIM and "Trim" or "Read"
          end
        end
      end
    end
    return nil
  end

  -- One undo step. REAPER adds a step of its own ("Edit FX parameter") half a second after the last
  -- change of a parameter, but only when nobody was faster
  function E.step(track, name, project)
    project = project or 0
    if E.writing(track, project) then
      return
    end
    E.wait_for_states(track)
    local index, flags = -1, UNDO_ALL
    if track ~= r.GetMasterTrack(project) then
      index = floor(r.GetMediaTrackInfo_Value(track, "IP_TRACKNUMBER")) - 1
      flags = index < 0 and UNDO_ALL or UNDO_FX
    end
    r.Undo_OnStateChangeEx2(project, "ReaPertino: " .. name, flags, index)
  end

  -- ---------------- A turn that lasts ----------------
  -- A knob, a point of the equalizer or the wheel. A turn remembers its project, its track and its
  -- plug-ins, so it can be ended there whatever is shown by then.
  -- A turn without its end is bad: REAPER goes on writing automation until Stop

  -- controls: those that are turned together. -> a turn:
  --   t        the track
  --   project, name (of the undo step)
  --   list     for each control {control, at = place at the start, now = the present one,
  --            sent = it was moved}
  --   from     for each target {control, target, guid, param, value at the start}
  --   moved    something was moved
  --   set      time when something was sent last
  function E.begin(track, name, controls)
    local turn =
      { t = track, project = r.EnumProjects(-1), name = name, list = {}, from = {}, moved = false }
    for i, control in ipairs(controls) do
      local place = E.get(track, control)
      turn.list[i] = { control = control, at = place, now = place }
      each_target(track, control, function(target)
        turn.from[#turn.from + 1] = {
          control = control,
          target = target,
          guid = target.f.guid,
          param = target.p,
          value = E.raw(track, target),
        }
      end)
    end
    return turn
  end

  -- puts a control exactly where it was at the start, also when that was beyond its range
  local function put_back(turn, control)
    local any = false
    for _, start in ipairs(turn.from) do
      if start.control == control and E.there(turn.t, start.target.f) then
        E.set_value(turn.t, start.target.f, start.param, start.value)
        any = true
      end
    end
    return any
  end

  -- Sends control i again, or all that were moved: after half a second of rest REAPER thinks that
  -- the turn is over and makes an undo step. false: a plug-in is gone
  function E.again(turn, i)
    local all_there = true
    for k, moved in ipairs(turn.list) do
      if moved.sent and (not i or i == k) then
        local sent
        if moved.now == moved.at then
          sent = put_back(turn, moved.control)
        else
          sent = E.set(turn.t, moved.control, moved.now)
        end
        all_there = sent and all_there
      end
    end
    turn.set = r.time_precise()
    return all_there
  end

  -- Control i of the turn to this place. Nothing is sent before it moves for the first time.
  -- false: its plug-in is gone
  function E.turn(turn, i, place)
    local moved = turn.list[i]
    if place == moved.now then
      return true
    end
    if not turn.moved then
      turn.moved = true
      for _, one in ipairs(turn.list) do
        E.remember(turn.t, one.control)
      end
    end
    moved.now, moved.sent = place, true
    return E.again(turn, i)
  end

  local function is_project_open(project)
    if r.EnumProjects(-1) == project then
      return true
    end
    local i = 0
    while true do
      local open = r.EnumProjects(i)
      if not open then
        return false
      elseif open == project then
        return true
      end
      i = i + 1
    end
  end

  -- where a plug-in is now, because it may have moved: its track and number, or nil. The track
  -- where it was comes first
  local function find_plugin(project, guid, first_track)
    local tracks = {}
    if first_track then
      tracks[1] = first_track
    end
    tracks[#tracks + 1] = r.GetMasterTrack(project)
    for i = 0, r.CountTracks(project) - 1 do
      tracks[#tracks + 1] = r.GetTrack(project, i)
    end
    for _, track in ipairs(tracks) do
      if E.guids(track):find(guid, 1, true) then
        for _, plugin in ipairs(E.chain(track)) do
          if plugin.guid == guid then
            return track, plugin.fx
          end
        end
      end
    end
  end

  -- the end of a turn, with one undo step when something stands elsewhere now
  function E.finish(turn)
    if not turn or turn.done then
      return
    end
    turn.done = true
    if not turn.moved or not is_project_open(turn.project) then
      return
    end
    local old_track = r.ValidatePtr2(turn.project, turn.t, "MediaTrack*") and turn.t or nil
    local changed_track
    for _, start in ipairs(turn.from) do
      local track, fx = old_track, start.target.f.fx
      if not track or r.TrackFX_GetFXGUID(track, fx) ~= start.guid then
        track, fx = find_plugin(turn.project, start.guid, old_track)
      end
      if track and fx then
        r.TrackFX_EndParamEdit(track, fx, start.param)
        local value = r.TrackFX_GetParamNormalized(track, fx, start.param)
        if abs(value - start.value) > SAME_PLACE then
          changed_track = changed_track or track
        end
      end
    end
    if changed_track then
      E.step(changed_track, turn.name, turn.project)
    end
  end

  -- ---------------- A turn that is over at once ----------------

  -- with its undo step. false: nothing has changed
  function E.jump(track, control, place)
    if E.held(track, control) then
      return false
    end
    local old_values = {} -- target -> value
    local is_there_already = true
    each_target(track, control, function(target)
      old_values[target] = E.raw(track, target)
      if abs(to_param(control, target, place) - old_values[target]) > SAME_PLACE then
        is_there_already = false
      end
    end)
    if is_there_already then
      return false
    end
    E.remember(track, control)
    if not E.set(track, control, place) then
      return false
    end
    local has_changed = false
    for target, old_value in pairs(old_values) do
      -- Diva answers with the old value for a moment, so a long way counts as well
      if
        abs(E.raw(track, target) - old_value) > SAME_PLACE
        or abs(to_param(control, target, place) - old_value) > 0.05
      then
        has_changed = true
      end
    end
    E.release(track, control)
    if has_changed then
      E.step(track, control.label)
    end
    return has_changed
  end

  -- a named step of a switch or menu: the value of the parameter itself, not the place
  function E.pick(track, control, value)
    local main = control.main
    if not main or main.hi == main.lo then
      return false
    end
    -- a type for a filter that is off: 0.006 is the end of the step "Off" of Surge XT
    if value > 0.006 and not E.held(track, control) and E.there(track, main.f) then
      local filter = E.sleeping_filter(track, main)
      local new_state = filter and E.state_with_filter(track, main.f, filter, value)
      if new_state then
        E.remember(track, control)
        E.wake_filter(track, main.f, filter, new_state)
        E.step(track, control.label)
        return true
      end
    end
    return E.jump(track, control, from_param(control, main, value))
  end

  -- ---------------- Compare: the sound before the first knob was turned here ----------------

  -- GUID of a plug-in ->
  --   count    of its parameters
  --   values   number of a parameter -> value before
  --   changed  number of a parameter -> value with the change, kept while the old sound is heard
  --   sample   list of {param, value}, to see whether another sound was loaded
  local before = {}
  local SAMPLE_SIZE = 24
  local AUDIBLE = 1e-4 -- values that differ by no more count as the same

  -- A preset or another sound was loaded since then: more than a third of the parameters that were
  -- not turned here stand elsewhere. Then the old values mean nothing
  local function has_other_sound(track, plugin, old)
    local count, moved = 0, 0
    for _, one in ipairs(old.sample) do
      if old.values[one.param] == nil then
        count = count + 1
        if abs(E.value_now(track, plugin, one.param) - one.value) > AUDIBLE then
          moved = moved + 1
        end
      end
    end
    return count >= 3 and moved * 3 > count
  end

  local function take_sample(track, plugin)
    local sample, candidates = {}, E.candidates(track, plugin)
    for i = 1, #candidates, max(1, #candidates // SAMPLE_SIZE) do
      local param = candidates[i]
      sample[#sample + 1] = { param = param, value = (E.value_now(track, plugin, param)) }
    end
    return sample
  end

  -- the value of a target before it was turned here for the first time, or nil
  function E.base(target)
    local old = before[target.f.guid]
    return old and old.values[target.p]
  end

  -- called before a control moves
  function E.remember(track, control)
    each_target(track, control, function(target)
      local plugin, param = target.f, target.p
      local old = before[plugin.guid]
      if not old or old.count ~= plugin.count or has_other_sound(track, plugin, old) then
        old = {
          count = plugin.count,
          values = {},
          changed = {},
          sample = take_sample(track, plugin),
        }
        before[plugin.guid] = old
      end
      if old.values[param] == nil then
        old.values[param] = E.raw(track, target)
      end
      -- it gets a new value; those of the other knobs stay
      old.changed[param] = nil
    end)
  end

  -- calls fn(block, param, value before, value now, changed) for every parameter that was turned here
  local function each_edit(track, layout, fn)
    for _, block in ipairs(layout.blocks) do
      local old = before[block.guid]
      if
        old
        and old.count == block.count
        and E.there(track, block)
        and block.state ~= "offline"
        and not has_other_sound(track, block, old)
      then
        for param, value in pairs(old.values) do
          fn(block, param, value, (E.value_now(track, block, param)), old.changed)
        end
      end
    end
  end

  -- "": nothing was turned; "edited"; "before" while the old sound is heard and there is another one
  -- to go back to
  function E.compare_state(track, layout)
    local state = ""
    each_edit(track, layout, function(_, param, value, value_now, changed)
      if abs(value_now - value) > AUDIBLE then
        state = "edited"
      elseif state == "" and changed[param] and abs(changed[param] - value) > AUDIBLE then
        state = "before"
      end
    end)
    return state
  end

  -- to the old sound and back, each is one undo step
  function E.compare(track, layout)
    local state = E.compare_state(track, layout)
    if state == "" then
      return false
    end
    local changes = {}
    each_edit(track, layout, function(block, param, value, value_now, changed)
      if state == "before" then
        if changed[param] then
          changes[#changes + 1] = { plugin = block, param = param, value = changed[param] }
        end
      elseif abs(value_now - value) > AUDIBLE then
        changed[param] = value_now
        changes[#changes + 1] = { plugin = block, param = param, value = value }
      end
    end)
    for _, change in ipairs(changes) do
      E.set_value(track, change.plugin, change.param, change.value)
      r.TrackFX_EndParamEdit(track, change.plugin.fx, change.param)
    end
    if state == "before" then
      E.step(track, "Compare: with the changes")
    else
      E.step(track, "Compare: before the changes")
    end
    return true
  end
end
