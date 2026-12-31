-- Smart Controls, part of the panel: which track is shown, its layout, and ending a turn when
-- something else is shown. Loaded by reapertino_panel_smart.lua, which explains the fields of Panel.
local r = reaper
local floor = math.floor

-- how often it is asked whether the layout has to be made again
local LOOK_EVERY = 0.4 -- seconds

return function(Panel)
  local U, E = Panel.ui, Panel.engine
  local M = U.mouse
  local layout_sign -- what the layout was made from, see E.sign
  local look_again = 0 -- time when it is compared again

  -- ---------------- Turns that are going on ----------------

  function Panel.finish_drag()
    local drag = Panel.knob_drag
    Panel.knob_drag = nil
    if drag then
      E.finish(drag.turn)
    end
  end
  function Panel.finish_wheel()
    local wheel = Panel.wheel_turn
    Panel.wheel_turn = nil
    if wheel then
      E.finish(wheel.turn)
    end
  end
  function Panel.finish_eq_drag()
    local drag = Panel.eq_drag
    Panel.eq_drag = nil
    if drag then
      E.finish(drag.turn)
    end
  end

  -- The panel shows something else, is covered or ends: nothing may go on under the mouse, or
  -- automation would be written until Stop
  function Panel.let_go()
    if
      Panel.knob_drag
      or Panel.scroll_drag
      or Panel.wheel_turn
      or Panel.eq_drag
      or Panel.range_drag
    then
      Panel.finish_drag()
      Panel.finish_wheel()
      Panel.finish_eq_drag()
      Panel.scroll_drag, Panel.range_drag = nil, nil
      M.held = nil
    end
  end

  -- ---------------- The track ----------------

  function Panel.name_of(track)
    if track == r.GetMasterTrack(0) then
      return "Master"
    end
    local _, name = r.GetSetMediaTrackInfo_String(track, "P_NAME", "", false)
    if name == "" then
      return "Track " .. floor(r.GetMediaTrackInfo_Value(track, "IP_TRACKNUMBER"))
    end
    return name
  end

  -- all strips that a track plays through: its folders, the tracks it sends to, the master
  function Panel.strips_behind(track)
    local strips, seen = {}, { [track] = true }
    local function add(strip)
      if E.alive(strip) and not seen[strip] then
        seen[strip] = true
        strips[#strips + 1] = strip
      end
    end
    local parent = r.GetParentTrack(track)
    while parent do
      add(parent)
      parent = r.GetParentTrack(parent)
    end
    if track ~= r.GetMasterTrack(0) then
      for i = 0, r.GetTrackNumSends(track, 0) - 1 do
        add(r.GetTrackSendInfo_Value(track, 0, i, "P_DESTTRACK"))
      end
    end
    add(r.GetMasterTrack(0))
    return strips
  end

  -- the second strip of the header for the selected track: Master, or the one that was chosen
  function Panel.second_strip()
    local track = Panel.track
    if not track then
      return nil
    end
    local chosen = Panel.second_of[track]
    if chosen and not E.alive(chosen) then
      Panel.second_of[track] = nil
      chosen = nil
    end
    return chosen or r.GetMasterTrack(0)
  end

  local function selected_track()
    local track = r.GetLastTouchedTrack()
    if E.alive(track) and r.IsTrackSelected(track) then
      return track
    end
    return r.GetSelectedTrack2(0, 0, true)
  end

  -- finds out which strip the panel shows now. When it is another one, all that belonged to the old
  -- one goes: turns, lists, messages
  function Panel.find_strip()
    local track = selected_track()
    if track ~= Panel.track then
      Panel.track = track
      Panel.scroll, Panel.selected, Panel.mapping_row = 0, nil, 1
      look_again = 0
    end
    local strip = track
    if Panel.show_second then
      strip = Panel.second_strip()
    end
    if strip == Panel.strip then
      return
    end
    Panel.let_go()
    Panel.learn = nil
    if U.said() then
      U.say()
    end
    if U.edit or U.pop then
      U.finish(false)
      U.pop = nil
    end
    Panel.strip, Panel.selected = strip, nil
    Panel.layout, layout_sign, look_again = { blocks = {} }, nil, 0
    U.dirty = true
  end

  function Panel.open_inspector(open)
    Panel.inspector_open = open
    r.SetExtState(Panel.EXT_SECTION, Panel.EXT_INSPECTOR, open and "1" or "0", true)
  end

  function Panel.has_strip()
    return Panel.strip and E.alive(Panel.strip)
  end

  -- why the plug-ins of the strip cannot be changed now ("This track is frozen ..."), or nil
  function Panel.frozen()
    return Panel.strip and E.plugins.frozen(Panel.strip)
  end

  -- ---------------- The layout ----------------

  -- makes the layout again when something has changed that it is made from. at_once: without waiting
  function Panel.refresh(at_once)
    if not Panel.has_strip() then
      Panel.layout, layout_sign = { blocks = {} }, nil
      return
    end
    if not at_once and M.now < look_again then
      return
    end
    look_again = M.now + LOOK_EVERY
    if E.sign(Panel.strip, Panel.layout) ~= layout_sign then
      Panel.layout = E.layout(Panel.strip)
      layout_sign = E.sign(Panel.strip, Panel.layout)
      U.dirty = true
    end
  end

  function Panel.has_layout()
    return layout_sign ~= nil
  end

  -- calls fn(control) for all controls of the layout
  function Panel.each_control(fn)
    for _, block in ipairs(Panel.layout.blocks) do
      for _, group in ipairs(block.groups) do
        for _, control in ipairs(group) do
          fn(control)
        end
      end
    end
  end

  function Panel.selected_control()
    local selected
    if Panel.selected then
      Panel.each_control(function(control)
        if control.id == Panel.selected then
          selected = control
        end
      end)
    end
    return selected
  end

  function Panel.select(control)
    if Panel.selected ~= control.id then
      Panel.selected, Panel.mapping_row = control.id, 1
      U.dirty = true
    end
  end

  -- the ReaEQ that is shown in the view "eq" or nil, all of them, and which one of them it is
  function Panel.equalizers()
    local all, index = {}, 1
    for _, block in ipairs(Panel.layout.blocks) do
      if block.key == "reaeq" then
        all[#all + 1] = block
        if block.guid == Panel.eq_guid then
          index = #all
        end
      end
    end
    return all[index], all, index
  end

  -- ---------------- What the picture depends on ----------------

  local function add_equalizer_values(marks)
    local block = Panel.equalizers()
    if block and E.there(Panel.strip, block) then
      marks[#marks + 1] = block.guid
      marks[#marks + 1] = tostring(Panel.has_analyzer())
      for param = 0, block.count - 1 do
        local value = r.TrackFX_GetParamNormalized(Panel.strip, block.fx, param)
        marks[#marks + 1] = ("%.5f"):format(value)
      end
    end
  end

  local function add_control_values(marks)
    local strip = Panel.strip
    Panel.each_control(function(control)
      if control.seen and control.main and E.there(strip, control.main.f) then
        control.has_line = E.line(strip, control) ~= nil
        marks[#marks + 1] = ("%.5f"):format(E.raw(strip, control.main))
        marks[#marks + 1] = E.asleep(strip, control) and "asleep" or ""
        marks[#marks + 1] = control.has_line and "line" or ""
      end
    end)
  end

  -- a text with everything that the panel shows: when it changes, the panel is drawn again
  function Panel.signature()
    E.watch()
    Panel.find_strip()
    Panel.refresh()
    local track, strip = Panel.track, Panel.strip
    local marks = {
      tostring(track),
      tostring(strip),
      track and Panel.name_of(track) or "",
      tostring(Panel.show_second and strip and Panel.name_of(strip)),
    }
    if Panel.has_strip() then
      marks[#marks + 1] = r.GetMediaTrackInfo_Value(strip, "I_CUSTOMCOLOR")
      marks[#marks + 1] = r.GetTrackAutomationMode(strip)
      marks[#marks + 1] = r.GetGlobalAutomationOverride()
      marks[#marks + 1] = r.GetMediaTrackInfo_Value(strip, "I_FREEZECOUNT")
      marks[#marks + 1] = layout_sign or ""
      if Panel.view == "eq" then
        add_equalizer_values(marks)
      else
        add_control_values(marks)
      end
    end
    return table.concat(marks, "\n")
  end
end
