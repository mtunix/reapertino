-- Time and Pitch are two views of one window, with a switch in the bar. reapertino_panel_pitch.lua is
-- the other one; it is loaded when it is opened for the first time. A part of
-- reapertino_panel_flex.lua.
--
-- modes.shared is what Flex Pitch gets from Flex Time, so that both look and work the same:
--   here      the folder of the scripts
--   flex      the engine of Flex Time (reapertino_flex_engine.lua)
--   voice()   the ear for notes (reapertino_pitch_ear.lua), one for both views
--   see, switch(name)      what the user has switched on: side, catch, snap, numbers, ghosts
--   setting(name[, value]) reads or saves a setting, a text: ReaPertino/flex_<name>
--   share()   seconds the ear may work in this round
--   home(fn)  does it in the project the regions belong to
--   pointer(shape)         the mouse pointer
--   modes(x, y, h, window_w)  draws the switch Time / Pitch, gives the new x
--   group, slider, pop     buttons, slider and pop_up of reapertino_flex_panel_widgets.lua
--   calm      the colour for "close enough"
--
-- And Flex Pitch gives back a table with draw, key(character), step, signature, as U.run wants them,
-- and with
--   view()                      the view: project time at the left edge, pixels in a second, all shown?
--   view(start, scale, shows_all)  takes it over from Flex Time
--   leave(is_other_file)        ends what the user is doing and forgets the regions
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")

local THIS_PROJECT = -1
-- in pixels at 100%: the buttons, and in a window narrower than this the smaller ones
local BUTTON_W, SMALL_BUTTON_W, FOR_BUTTONS = 46, 40, 600

return function(panel)
  local U, C, px = panel.ui, panel.ui.c, panel.ui.px
  local changes, widgets, view = panel.Changes, panel.Widgets, panel.view
  local modes = {}

  local shown = panel.setting("mode") == "pitch" and "pitch" or "time"
  local pitch -- the table of reapertino_panel_pitch.lua once it is loaded

  function modes.name()
    return shown
  end

  -- Flex Pitch when it is shown, or nil
  function modes.pitch()
    if shown ~= "pitch" then
      return nil
    end
    pitch = pitch or dofile(HERE .. "reapertino_panel_pitch.lua")(U, modes.shared)
    return pitch
  end

  -- Another project came to the front, or another file into this tab: Pitch takes nothing along
  function modes.watch_project()
    changes.watch_project(function()
      pitch.leave()
    end, function()
      pitch.leave(true)
    end)
  end

  -- shows "time" or "pitch". The view stays where it is
  function modes.show(name)
    if name == shown then
      return
    end
    local start, scale, shows_all = view.start, view.scale, view.shows_all
    if shown == "time" then
      changes.settle()
      changes.leave_project("The notes were opened")
    else
      start, scale, shows_all = pitch.view()
      pitch.leave()
    end
    shown = name
    panel.setting("mode", name)
    panel.Picture.forget()
    if modes.pitch() then
      pitch.view(start, scale, shows_all)
    else
      view.start, view.scale = start, scale
      view.is_handed_over = not shows_all
    end
    U.dirty = true
  end

  -- the switch in the bar. window_w: at 100%. Gives the new x
  function modes.draw_switch(x, y, h, window_w)
    local w = px(window_w < FOR_BUTTONS and SMALL_BUTTON_W or BUTTON_W)
    local function button(name, text, tip)
      return {
        id = "mode_" .. name,
        text = text,
        w = w,
        on = shown == name and C.sq_blue,
        tip = tip,
        fn = function()
          modes.show(name)
        end,
      }
    end
    return widgets.buttons(x, y, h, {
      button("time", "Time", "Flex Time: move the hits"),
      button("pitch", "Pitch", "Flex Pitch: move the notes"),
    })
  end

  modes.shared = {
    here = HERE,
    flex = panel.engine,
    voice = panel.Notes.ear,
    see = panel.see,
    switch = panel.switch,
    setting = panel.setting,
    share = panel.listening_time,
    home = changes.in_own_project,
    pointer = panel.set_pointer,
    modes = modes.draw_switch,
    group = widgets.buttons,
    slider = widgets.slider,
    pop = widgets.pop_up,
    calm = widgets.CALM,
  }

  -- is the project of the shown regions in front?
  function modes.is_project_in_front()
    return panel.project == r.EnumProjects(THIS_PROJECT, "")
  end

  -- the window is closed in the middle of something: it counts
  r.atexit(function()
    if shown == "pitch" and pitch then
      pcall(pitch.leave)
    end
  end)

  return modes
end
