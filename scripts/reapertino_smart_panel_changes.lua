-- Smart Controls, part of the panel: what a click may change. Whether a plug-in can be changed now,
-- undo steps, names, typed values and the windows of the plug-ins. Loaded by
-- reapertino_panel_smart.lua, which explains the fields of Panel.
local r = reaper
local max, min = math.max, math.min

-- what TrackFX_Show does
local SHOW_CHAIN, HIDE_CHAIN, HIDE_WINDOW, SHOW_WINDOW = 1, 0, 2, 3
-- a full way of a knob, in pixels of the mouse at 100%
local DRAG_WAY, FINE_DRAG_WAY = 180, 1800

return function(Panel)
  local U, E = Panel.ui, Panel.engine
  local M, say = U.mouse, U.say

  -- ---------------- May it be changed? ----------------

  -- false when the track is frozen, and says so
  function Panel.thawed()
    local reason = Panel.frozen()
    if reason then
      say(reason, true)
      return false
    end
    return true
  end

  -- Can this plug-in (or block) be changed now, and this control be turned? Says why not. control
  -- may be left out
  function Panel.ready(plugin, control)
    local strip = Panel.strip
    if not strip or not Panel.thawed() then
      return false
    end
    if plugin.state == "offline" then
      say(plugin.name .. " is offline. Click its name to set it online.", true)
      return false
    end
    if plugin.state == "missing" then
      say(plugin.name .. " is not installed on this computer, or it could not be loaded.", true)
      return false
    end
    if not E.there(strip, plugin) then
      Panel.refresh(true)
      return false
    end
    if not control then
      return true
    end
    local mode = E.held(strip, control)
    if mode then
      say(
        "Automation turns “"
          .. control.label
          .. "” now, because the track is in "
          .. mode
          .. ". Choose Touch or Latch to change it with the knob.",
        true
      )
      return false
    end
    -- after Undo in a parameter whose range nobody knows: a click may ask
    if E.unknown(strip, control) then
      E.ask_again(strip, control.main.f)
    end
    return true
  end

  -- ---------------- One undo step ----------------

  -- fn returns false when nothing has changed, and then why, if there is something to say. The
  -- layout is read again at once. Returns what was said
  function Panel.change(name, fn)
    local reason
    U.change(name, function()
      local ok, why = fn()
      reason = why
      return ok
    end)
    if reason then
      say(reason, true)
    end
    Panel.refresh(true)
    return reason
  end

  -- Changes a control in the own layout of the track: fn(control as it is kept, all groups)
  function Panel.edit(control, name, fn)
    if not Panel.ready(control.block) then
      return
    end
    Panel.change(name, function()
      return E.edit(Panel.strip, control.block, function(groups)
        local kept = E.at(groups, control)
        if not kept then
          return false
        end
        return fn(kept, groups)
      end)
    end)
  end

  function Panel.remove(control)
    Panel.selected = nil
    Panel.edit(control, "Remove control " .. control.label, function(_, groups)
      table.remove(groups[control.at[1]], control.at[2])
    end)
  end

  -- the user types a new name. id: of the line where it is typed
  function Panel.rename(control, id)
    Panel.select(control)
    U.type(id, control.label, function(name)
      name = name:gsub("^%s+", ""):gsub("%s+$", "")
      if name ~= control.label then
        Panel.edit(control, "Rename control " .. control.label, function(kept)
          kept.label, kept.live = name, nil
        end)
      end
    end)
  end

  function Panel.toggle_bypass(block)
    Panel.change("Bypass " .. block.name, function()
      local is_enabled = r.TrackFX_GetEnabled(Panel.strip, block.fx)
      r.TrackFX_SetEnabled(Panel.strip, block.fx, not is_enabled)
    end)
  end

  function Panel.set_offline(block, offline)
    local name = (offline and "Set offline " or "Set online ") .. block.name
    Panel.change(name, function()
      r.TrackFX_SetOffline(Panel.strip, block.fx, offline)
    end)
  end

  function Panel.toggle_line(control, name)
    Panel.change(name, function()
      return E.toggle_line(Panel.strip, control)
    end)
  end

  -- ---------------- Values ----------------

  -- the user types a value
  function Panel.type_value(control)
    local main = control.main
    if not main then
      return
    end
    local plugin = main.f
    if plugin.guid == control.block.guid then
      plugin = control.block
    end
    if not Panel.ready(plugin, control) then
      return
    end
    Panel.select(control)
    U.type("value" .. control.id, E.shown(Panel.strip, control), function(text)
      local strip = Panel.strip
      if
        not Panel.ready(control.block, control)
        or not E.there(strip, main.f)
        or text == E.shown(strip, control)
      then
        return
      end
      local value = E.value_of(strip, main.f.fx, main.p, text)
      if value then
        local low, high = min(main.lo, main.hi), max(main.lo, main.hi)
        E.pick(strip, control, max(low, min(high, value)))
      else
        say("“" .. text .. "” is not a value of " .. control.label .. ".", true)
      end
    end)
  end

  function Panel.set_to_default(control)
    local place = E.normal(Panel.strip, control)
    if place then
      E.jump(Panel.strip, control, place)
    end
  end

  -- Shift or Ctrl: small steps
  function Panel.is_fine()
    return M.shift or M.ctrl
  end

  -- where the mouse has moved a knob that was at this place when the mouse was at from_y. May be
  -- below 0 or above 1
  function Panel.dragged_place(place, from_y, fine)
    return place - (M.y - from_y) / U.k / (fine and FINE_DRAG_WAY or DRAG_WAY)
  end

  -- ---------------- The windows of the plug-ins ----------------

  function Panel.toggle_window(plugin)
    -- says that it is not there
    if plugin.state == "missing" then
      Panel.ready(plugin)
      return
    end
    local is_open = r.TrackFX_GetFloatingWindow(Panel.strip, plugin.fx)
    r.TrackFX_Show(Panel.strip, plugin.fx, is_open and HIDE_WINDOW or SHOW_WINDOW)
  end

  function Panel.show_window(plugin)
    if Panel.ready(plugin) and not r.TrackFX_GetFloatingWindow(Panel.strip, plugin.fx) then
      r.TrackFX_Show(Panel.strip, plugin.fx, SHOW_WINDOW)
    end
  end

  function Panel.show_chain(fx)
    r.TrackFX_Show(Panel.strip, fx, SHOW_CHAIN)
  end

  function Panel.toggle_chain()
    if not Panel.strip then
      say("Select a track first.")
    elseif r.TrackFX_GetChainVisible(Panel.strip) ~= -1 then
      r.TrackFX_Show(Panel.strip, 0, HIDE_CHAIN)
    else
      Panel.show_chain(0)
    end
  end
end
