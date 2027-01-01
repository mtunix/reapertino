-- Smart Controls: the most important knobs of the selected track without opening a plug-in, as in
-- Logic. Above is the header: inspector, Track or Master, Compare, Controls or EQ. Below it, one
-- part per plug-in with its groups of controls. At the left, when it is open, the inspector: which
-- parameters the selected control turns, and how far.
--
-- This is the window. Which controls there are, what they turn and where that is kept:
-- reapertino_smart_engine.lua, where the words control, target, group, block and plug-in are
-- explained as well. It is drawn with reapertino_ui.lua.
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
local max, min = math.max, math.min

-- sizes in pixels at 100%
local WINDOW_W, WINDOW_H = 900, 300 -- when it is opened for the first time
local INSPECTOR_W_MIN, INSPECTOR_W_MAX = 236, 300 -- in between it has 42 % of the window
local BESIDE_INSPECTOR = 120 -- without so much room beside it there is no inspector

local KEY_ESCAPE = 27
-- while a knob is held it is sent again after so many seconds, see E.again
local SEND_AGAIN_AFTER = 0.1

local U = dofile(HERE .. "reapertino_ui.lua")
U.em = true

-- What all parts of the panel share. A strip is the track whose controls are shown
local Panel = {
  ui = U,
  engine = dofile(HERE .. "reapertino_smart_engine.lua"),
  -- where the setting "inspector is open" is kept: "1" or "0"
  EXT_SECTION = "ReaPertino",
  EXT_INSPECTOR = "smart_inspector",

  track = nil, -- the selected track
  strip = nil, -- the selected track, or the second strip of the header
  show_second = false, -- the second strip is shown: Master, or another one the track plays through
  second_of = {}, -- track -> its second strip, nil: the master
  layout = { blocks = {} }, -- of the strip, from E.layout

  view = "controls", -- or "eq"
  inspector_open = false,
  scroll = 0, -- how far the controls are scrolled to the right
  selected = nil, -- id of the selected control
  mapping_row = 1, -- the selected line of its mapping
  eq_guid = nil, -- the equalizer that was chosen when there are several
  eq_band = nil, -- number of the selected band
  learn = nil, -- see reapertino_smart_panel_learn.lua

  -- What the mouse turns or drags now, nil: nothing. Those with a field "turn" have a turn of the
  -- engine (E.begin), which must be ended with E.finish
  knob_drag = nil, -- {id, place, y, fine, turn}
  wheel_turn = nil, -- {id, turn, till = time when it is over}
  eq_drag = nil, -- a number: like knob_drag; a point: {point, x, y, hz, db, turn}
  range_drag = nil, -- one end of a range in the inspector: {id, value, from, y}
  scroll_drag = nil, -- the scroll bar below the controls: {from}
}
local E = Panel.engine
Panel.inspector_open = r.GetExtState(Panel.EXT_SECTION, Panel.EXT_INSPECTOR) == "1"

-- The parts, each in a file of its own. Each one adds its functions to Panel
local PARTS = {
  "state", -- which strip is shown, its layout, what the mouse turns now
  "changes", -- what a click may change: undo steps, names, values, windows of plug-ins
  "parts", -- buttons, frames, the background, messages
  "chooser", -- the list where a parameter is chosen
  "learn", -- a knob that is moved in a plug-in window gets a control
  "menus", -- of plug-ins and controls, hardware controls
  "knob", -- one control: knob, switch or menu
  "controls", -- the view "controls"
  "analyzer", -- the live spectrum behind the curve of the view "eq"
  "equalizer", -- the view "eq"
  "inspector", -- at the left
  "header", -- the bar above
}
for _, part in ipairs(PARTS) do
  dofile(HERE .. "reapertino_smart_panel_" .. part .. ".lua")(Panel)
end
r.atexit(Panel.let_go)

-- ---------------- Drawing ----------------

local function insert_menu(x, y)
  local strip = Panel.strip
  local function insert(plugin)
    Panel.change("Insert " .. plugin.short, function()
      if not E.plugins.slots.add(strip, plugin.name) then
        return false, plugin.short .. " could not be loaded."
      end
    end)
  end
  local entries = {}
  local has_instrument = r.TrackFX_GetInstrument(strip) >= 0
  if strip ~= r.GetMasterTrack(0) and not has_instrument then
    entries = { { "Instrument", sub = E.plugins.menu(true, insert) }, { "-" } }
  end
  for _, entry in ipairs(E.plugins.menu(false, insert)) do
    entries[#entries + 1] = entry
  end
  U.menu(entries, x, y)
end

local function draw_view(x, y, w, h)
  if not Panel.has_strip() then
    Panel.draw_message(
      x,
      y,
      w,
      h,
      "Select a track",
      "Its most important knobs appear here, ready to turn."
    )
  elseif Panel.frozen() then
    Panel.draw_message(
      x,
      y,
      w,
      h,
      "“" .. Panel.name_of(Panel.strip) .. "” is frozen",
      "Unfreeze the track to turn its knobs. The snowflake button in the track header does that."
    )
  elseif Panel.view == "eq" then
    Panel.draw_equalizer(x, y, w, h)
  elseif #Panel.layout.blocks == 0 then
    Panel.draw_message(
      x,
      y,
      w,
      h,
      "No plug-ins on “" .. Panel.name_of(Panel.strip) .. "”",
      "Choose a sound in the "
        .. U.look.library
        .. " or insert a plug-in. Its most important knobs appear here.",
      "Insert Plug-in",
      insert_menu
    )
  else
    Panel.draw_controls(x, y, w, h)
  end
end

local function inspector_width()
  if not Panel.inspector_open or Panel.view ~= "controls" then
    return 0
  end
  local w = min(U.px(INSPECTOR_W_MAX), max(U.px(INSPECTOR_W_MIN), U.w * 42 // 100))
  if w > U.w - U.px(BESIDE_INSPECTOR) then
    return 0
  end
  return w
end

local function draw()
  Panel.find_strip()
  if not Panel.has_layout() then
    Panel.refresh(true)
  end
  local top, inspector_w = U.px(Panel.HEADER_H), inspector_width()
  local w, h = U.w - inspector_w, U.h - top
  U.note_hit(U.h) -- the message lies above everything, so the mouse asks it first
  Panel.draw_background(inspector_w, top, w, h)
  Panel.each_control(function(control)
    control.seen = false
  end)
  draw_view(inspector_w, top, w, h)
  if inspector_w > 0 then
    Panel.draw_inspector(top, inspector_w, h)
  end
  Panel.draw_header()
  U.note_draw()
end

-- ---------------- Between the drawing ----------------

-- While a knob is held: after half a second of rest REAPER thinks that the turn is over and makes an
-- undo step, so it is sent again and again
local function keep_turns_alive()
  for _, drag in pairs({ Panel.knob_drag, Panel.eq_drag }) do
    local turn = drag.turn
    if turn.moved and U.mouse.now - turn.set > SEND_AGAIN_AFTER and not E.again(turn) then
      Panel.let_go()
      return
    end
  end
end

local function step()
  keep_turns_alive()
  Panel.step_analyzer()
  -- another tab of the docker covers the panel
  if U.covered and (Panel.knob_drag or Panel.scroll_drag or Panel.eq_drag) then
    Panel.let_go()
  end
  if not U.mouse.held then
    Panel.finish_drag()
    Panel.finish_eq_drag()
    Panel.scroll_drag, Panel.range_drag = nil, nil
  end
  if Panel.wheel_turn and U.mouse.now > Panel.wheel_turn.till then
    Panel.finish_wheel()
  end
  if Panel.learn then
    if not Panel.has_strip() then
      Panel.learn = nil
    else
      Panel.step_learn()
      if Panel.selected_control() then
        U.dirty = true -- the light around it breathes
      end
    end
  end
end

-- true: the key was for the panel
local function key(code)
  if code ~= KEY_ESCAPE then
    return false
  end
  if U.pop then
    U.pop = nil
    U.dirty = true
    return true
  elseif Panel.learn then
    Panel.stop_learn()
    return true
  end
  return false
end

U.run({
  name = "smart",
  title = "Smart Controls",
  command = "SMART",
  w = WINDOW_W,
  h = WINDOW_H,
  dock = 0,
  draw = draw,
  signature = Panel.signature,
  step = step,
  key = key,
})
