-- Smart Controls, part of the panel: the menus of plug-ins and controls, and the assignment of a
-- MIDI or OSC control. Loaded by reapertino_panel_smart.lua. How an entry of a menu looks: U.menu in
-- reapertino_ui.lua.
local r = reaper

local ACTION_MIDI_LEARN = 41144 -- FX: Set MIDI learn for last touched FX parameter
local MODE_TRIM = 0 -- of GetTrackAutomationMode
local CONTAINER_FX = 0x1000000 -- numbers of plug-ins inside a container are larger
local MB_OK_CANCEL, MB_OK = 1, 1 -- type of a message box, and its answer
local STEPS_IN_ONE_MENU, STEPS_PER_PART = 40, 25

return function(Panel)
  local U, E = Panel.ui, Panel.engine
  local say = U.say

  -- what the menus call the source of a layout
  Panel.SOURCE_NAMES = {
    own = "Own, on this track",
    standard = "My standard",
    prepared = "Prepared",
    automatic = "Automatic",
  }

  local function param_name(block, param)
    return E.tidy(E.scan(Panel.strip, block.f).name[param] or "")
  end

  -- ---------------- The layout of a plug-in ----------------

  local function choose_new_control(block)
    if not Panel.ready(block) then
      return
    end
    Panel.choose_parameter("Parameter for a new control", block, function(chosen, param)
      Panel.change("Add control " .. param_name(chosen, param), function()
        return E.add_control(Panel.strip, block, chosen.f, param)
      end)
    end)
  end

  local function save_standard(block)
    if not Panel.ready(block) then
      return
    end
    local ok, why = E.save_standard(block)
    if not ok then
      say(why, true)
      return
    end
    if block.source == "own" then
      U.change("Use the standard controls of " .. block.short, function()
        return E.reset(Panel.strip, block)
      end)
    end
    Panel.refresh(true)
    say(
      "Every "
        .. block.short
        .. " without controls of its own shows this layout now, in all projects."
    )
  end

  local function reset_layout(block)
    Panel.selected = nil
    Panel.change("Reset the controls of " .. block.short, function()
      return E.reset(Panel.strip, block)
    end)
  end

  local function remove_standard(block)
    local question = "Remove your standard controls for "
      .. block.short
      .. " in all projects?\n\nThis cannot be undone."
    if r.MB(question, "Smart Controls", MB_OK_CANCEL) ~= MB_OK then
      return
    end
    local ok, why = E.remove_standard(block.key)
    if not ok then
      say(why, true)
    end
    Panel.selected = nil
    Panel.refresh(true)
  end

  -- the menu entries for the layout of a plug-in. The first one says which layout it is
  function Panel.layout_entries(block)
    local has_standard = E.standard(block.key)
    local back = "Back to the Automatic Layout"
    if has_standard then
      back = "Back to My Standard"
    elseif E.prepared[block.key] then
      back = "Back to the Prepared Layout"
    end
    local entries = {
      { "Layout: " .. Panel.SOURCE_NAMES[block.source], off = true },
      {
        "Add Control…",
        function()
          choose_new_control(block)
        end,
      },
      {
        "Add Controls by Learning",
        function()
          if Panel.ready(block) then
            Panel.start_learn(block)
          end
        end,
      },
      { "-" },
      {
        "Save as Standard for " .. block.short,
        function()
          save_standard(block)
        end,
        off = block.source == "standard" or #block.def == 0,
      },
      {
        back,
        function()
          reset_layout(block)
        end,
        off = block.source ~= "own",
      },
    }
    if has_standard then
      entries[#entries + 1] = {
        "Remove My Standard…",
        function()
          remove_standard(block)
        end,
      }
    end
    return entries
  end

  function Panel.block_menu(block, x, y)
    local is_missing, is_offline = block.state == "missing", block.state == "offline"
    local entries = {
      {
        "Open Plug-in Window",
        function()
          Panel.show_window(block)
        end,
        off = is_missing or is_offline,
      },
      {
        "Open FX Chain",
        function()
          Panel.show_chain(block.fx < CONTAINER_FX and block.fx or 0)
        end,
      },
      { "-" },
      {
        "Bypass",
        function()
          if Panel.thawed() then
            Panel.toggle_bypass(block)
          end
        end,
        on = not r.TrackFX_GetEnabled(Panel.strip, block.fx),
        off = is_missing,
      },
      {
        "Offline",
        function()
          if Panel.thawed() then
            Panel.set_offline(block, not is_offline)
          end
        end,
        on = is_offline,
        off = is_missing,
      },
      { "-" },
    }
    for _, entry in ipairs(Panel.layout_entries(block)) do
      entries[#entries + 1] = entry
    end
    U.menu(entries, x, y)
  end

  -- ---------------- Hardware ----------------

  -- the MIDI message of a REAPER assignment as a text
  local function midi_text(status, data)
    local kind, channel = status >> 4, (status & 15) + 1
    local names = {
      [9] = "Note " .. data,
      [11] = "CC " .. data,
      [12] = "Program change",
      [13] = "Channel pressure",
      [14] = "Pitch bend",
    }
    return (names[kind] or "MIDI " .. status) .. ", channel " .. channel
  end

  -- the MIDI or OSC control that turns the parameter as a text, nil: none
  function Panel.hardware_text(control)
    local main = control.main
    if not main or not E.there(Panel.strip, main.f) then
      return nil
    end
    local function assignment(name)
      return E.config(Panel.strip, main.f.fx, "param." .. main.p .. ".learn." .. name)
    end
    local osc = assignment("osc")
    if osc ~= "" then
      return osc
    end
    local status, data = tonumber(assignment("midi1")), tonumber(assignment("midi2"))
    if not status or status == 0 then
      return nil
    end
    return midi_text(status, data or 0)
  end

  -- opens REAPER's own MIDI Learn
  function Panel.assign_hardware(control)
    local main = control.main
    if not main or not Panel.ready(control.block) then
      return
    end
    -- REAPER's command works on the parameter that was touched last: set it to the value it has
    local fx, param = main.f.fx, main.p
    r.TrackFX_SetParamNormalized(Panel.strip, fx, param, E.raw(Panel.strip, main))
    r.TrackFX_EndParamEdit(Panel.strip, fx, param)
    r.defer(function()
      r.Main_OnCommand(ACTION_MIDI_LEARN, 0)
      Panel.refresh(true)
      U.dirty = true
    end)
  end

  function Panel.remove_hardware(control)
    local main = control.main
    Panel.change("Remove hardware control of " .. control.label, function()
      local learn = "param." .. main.p .. ".learn."
      r.TrackFX_SetNamedConfigParm(Panel.strip, main.f.fx, learn .. "midi1", "")
      r.TrackFX_SetNamedConfigParm(Panel.strip, main.f.fx, learn .. "osc", "")
    end)
  end

  -- ---------------- One control ----------------

  -- another parameter for line k of the mapping of a control
  function Panel.choose_target(control, k)
    if not Panel.ready(control.block) then
      return
    end
    local title = "Parameter for “" .. control.label .. "”"
    Panel.choose_parameter(title, control.block, function(chosen, param)
      Panel.change("Assign " .. param_name(chosen, param), function()
        return E.assign(Panel.strip, control, k, chosen.f, param)
      end)
      Panel.mapping_row = k
    end)
  end

  -- shown: the automation line is shown now
  local function toggle_automation(control, shown)
    if not Panel.ready(control.block) then
      return
    end
    Panel.toggle_line(control, (shown and "Hide" or "Show") .. " automation of " .. control.label)
    if not shown and r.GetTrackAutomationMode(Panel.strip) == MODE_TRIM then
      say("This track is in Trim. Choose Touch or Latch, then turning the knob writes automation.")
    end
  end

  function Panel.control_menu(control, x, y)
    Panel.select(control)
    local strip, block = Panel.strip, control.block
    local envelope = control.main and E.line(strip, control)
    local line_shown = envelope and E.line_shown(envelope)
    local is_missing = block.state == "missing"
    local works = control.main and E.is_online(block)
    local hardware = works and Panel.hardware_text(control)
    U.menu({
      {
        "Open Plug-in Window",
        function()
          for _, target in ipairs(control.maps) do
            if target.f and E.there(strip, target.f) then
              Panel.show_window(target.f)
            end
          end
        end,
        off = not works,
      },
      {
        line_shown and "Hide Automation" or "Show Automation",
        function()
          toggle_automation(control, line_shown)
        end,
        off = not works,
      },
      { "-" },
      {
        "Enter Value…",
        function()
          Panel.type_value(control)
        end,
        off = not works,
      },
      {
        "Set to Default",
        function()
          if E.normal(strip, control) and Panel.ready(block, control) then
            Panel.set_to_default(control)
          end
        end,
        off = not works or not E.normal(strip, control),
      },
      { "-" },
      {
        "Learn",
        function()
          Panel.select(control)
          Panel.start_learn()
        end,
        off = is_missing,
      },
      {
        "Choose Parameter…",
        function()
          Panel.choose_target(control, 1)
        end,
        off = is_missing,
      },
      {
        hardware and "Hardware Control: " .. hardware or "Assign Hardware Control…",
        function()
          Panel.assign_hardware(control)
        end,
        off = not works,
      },
      { "-" },
      {
        "Rename…",
        function()
          Panel.rename(control, "name" .. control.id)
        end,
      },
      {
        "Remove Control",
        function()
          Panel.remove(control)
        end,
      },
      { "-" },
      { block.short, sub = Panel.layout_entries(block) },
    }, x, y)
  end

  -- ---------------- The steps of a switch or menu ----------------

  -- the menu of a control with named steps. Long ones are divided into parts
  function Panel.step_menu(control, x, y)
    local strip, main = Panel.strip, control.main
    local steps = E.steps(strip, main.f.fx, main.p)
    if not steps then
      return
    end
    local present = E.step_at(steps, strip, main.f, main.p)
    local function entries_of(first, last)
      local entries = {}
      for i = first, last do
        entries[#entries + 1] = {
          steps[i].text ~= "" and steps[i].text or "-",
          function()
            if Panel.ready(control.block, control) then
              E.pick(Panel.strip, control, steps[i].v)
            end
          end,
          on = i == present,
        }
      end
      return entries
    end
    if #steps <= STEPS_IN_ONE_MENU then
      U.menu(entries_of(1, #steps), x, y)
      return
    end
    local parts = {}
    for first = 1, #steps, STEPS_PER_PART do
      local last = math.min(first + STEPS_PER_PART - 1, #steps)
      parts[#parts + 1] = {
        steps[first].text .. " … " .. steps[last].text,
        sub = entries_of(first, last),
        on = present >= first and present <= last,
      }
    end
    U.menu(parts, x, y)
  end

  -- One or more steps on, for the wheel. 0: the next one, after the last comes the first, for the
  -- click on a switch
  function Panel.next_step(control, direction)
    local main = control.main
    local steps = E.steps(Panel.strip, main.f.fx, main.p)
    if not steps then
      return
    end
    local i = E.step_at(steps, Panel.strip, main.f, main.p)
    if direction == 0 then
      i = i % #steps + 1
    else
      i = math.max(1, math.min(#steps, i + direction))
    end
    E.pick(Panel.strip, control, steps[i].v)
  end
end
