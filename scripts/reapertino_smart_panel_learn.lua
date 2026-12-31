-- Smart Controls, part of the panel: Learn. The user moves a knob in the window of a plug-in, and
-- that parameter goes to the selected control or gets a new one. Loaded by reapertino_panel_smart.lua.
--
-- Panel.learn is nil, or while learning:
--   since   the parameter that was touched last before, see E.listen
--   add     the block that gets a new control, nil: the selected control gets the parameter
--   poll    time of the next look
--   text    what the header says, bad: as a warning
local r = reaper
local max, min = math.max, math.min

local LOOK_EVERY = 0.08 -- seconds
local PLAYING = 1 -- bit of GetPlayState

return function(Panel)
  local U, E = Panel.ui, Panel.engine
  local M = U.mouse

  -- block: gets a new control. Without it the selected control learns
  function Panel.start_learn(block)
    if not Panel.strip or not Panel.thawed() then
      return
    end
    Panel.learn = { since = E.listen(), add = block, poll = 0 }
    if block then
      Panel.selected = nil
    end
    local control = Panel.selected_control()
    local plugin = block or control and control.block
    if plugin and E.is_online(plugin) then
      Panel.show_window(plugin)
    end
    local text = "Click a control, then move a knob in the window of the plug-in."
    if block then
      text = "Move a knob in the window of a plug-in: it gets a control here."
    elseif control then
      text = "Move a knob in the window of the plug-in: this control will turn it."
    end
    Panel.learn.text = text
    U.say()
  end

  function Panel.stop_learn()
    if Panel.learn then
      Panel.learn = nil
      U.dirty = true
    end
  end

  local function report(text, bad)
    Panel.learn.text, Panel.learn.bad = text, bad
    U.dirty = true
  end

  -- was the parameter moved by its automation, not by the user?
  local function is_automation(track, fx, param)
    local since = Panel.learn.since
    return r.GetPlayState() & PLAYING == PLAYING
      and track == since[1]
      and fx == since[2]
      and param == since[3]
      and r.GetFXEnvelope(track, fx, param, false)
  end

  local function assign_to(control, block, param, label)
    local k = max(1, min(Panel.mapping_row, #control.maps + 1))
    local target = control.maps[k]
    if target and target.p == param and target.f and target.f.guid == block.guid then
      return
    end
    Panel.change("Assign " .. label, function()
      return E.assign(Panel.strip, control, k, block.f, param)
    end)
    report("“" .. label .. "” is on this control now. Click the next control, or Done.")
  end

  local function control_for(block, param)
    local found
    Panel.each_control(function(control)
      local main = control.main
      if main and main.p == param and main.f.guid == block.guid then
        found = control
      end
    end)
    return found
  end

  local function add_control(block, param, label)
    local existing = control_for(block, param)
    if existing then
      local name = ""
      if existing.label ~= label then
        name = ", as “" .. existing.label .. "”"
      end
      report("“" .. label .. "” is here already" .. name .. ".")
      return
    end
    -- the block that learns, as it was when learning began
    local learner = Panel.learn.add
    if not learner or learner.guid ~= block.guid or not E.there(Panel.strip, learner) then
      learner = block
    end
    local refused = Panel.change("Add control " .. label, function()
      return E.add_control(Panel.strip, learner, block.f, param)
    end)
    if refused then
      report(refused, true)
      return
    end
    report("“" .. label .. "” has a control now. Move the next knob, or click Done.")
  end

  -- looks whether a parameter was moved. Called at every step of the panel while learning
  function Panel.step_learn()
    local learn, strip = Panel.learn, Panel.strip
    if M.now < learn.poll then
      return
    end
    learn.poll = M.now + LOOK_EVERY
    local track, fx, param = E.heard(learn.since)
    if not track then
      return
    end
    if is_automation(track, fx, param) then
      learn.since = E.listen()
      return
    end
    learn.since = { track, fx, param, r.TrackFX_GetParamNormalized(track, fx, param) }
    if track ~= strip then
      report(
        "That plug-in is on another track. Only plug-ins of “"
          .. Panel.name_of(strip)
          .. "” can be used here.",
        true
      )
      return
    end
    Panel.refresh(true)
    local block
    for _, one in ipairs(Panel.layout.blocks) do
      if one.fx == fx then
        block = one
      end
    end
    if not block or param >= block.count then
      return
    end
    local label = E.tidy(E.scan(strip, block.f).name[param] or "")
    local control = Panel.selected_control()
    if control then
      assign_to(control, block, param, label)
    else
      add_control(block, param, label)
    end
  end
end
