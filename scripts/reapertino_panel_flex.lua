-- Flex: the timing and the pitch of an audio region. This file is the window. It has two views with a
-- switch in the bar: Time, which this file and its parts draw, and Pitch, the notes of a voice, see
-- reapertino_panel_pitch.lua.
--
-- Time shows how early or late each hit is, and moves the hits by hand or by quantize. It shows the
-- selected audio region, or the one under the playhead on the selected track, with all
-- that belong to it: F.sets of the engine decides that. When several such sets are selected it shows
-- one of them; the settings change all of them, the hand only the shown one. While a slider or a
-- line is dragged everything shows what will come, and nothing is written; the release writes it as
-- one undo step, Escape takes it back.
--
-- Who finds the hits: reapertino_flex_ear.lua. Where each one goes and which stretch markers that
-- makes: reapertino_flex_engine.lua. The toolkit for windows: reapertino_ui.lua.
--
-- The parts of the window, each does one thing with the shared table "panel":
--   reapertino_flex_panel_state.lua     the table: settings, what is shown, what is going on
--   reapertino_flex_panel_regions.lua   which regions, and has anything changed about them?
--   reapertino_flex_panel_listen.lua    reads them, listens to them, makes the plan
--   reapertino_flex_panel_changes.lua   from the first move of the mouse to the undo step
--   reapertino_flex_panel_view.lua      the time line: zoom, scrolling, what is where
--   reapertino_flex_panel_commands.lua  what menus, buttons and keys do
--   reapertino_flex_panel_notes.lua     "Set Hits Where Notes Begin"
--   reapertino_flex_panel_widgets.lua   buttons, sliders, colours, words
--   reapertino_flex_panel_menus.lua     what stands in the menus
--   reapertino_flex_panel_waveform.lua  draws the waveforms
--   reapertino_flex_panel_picture.lua   draws ruler, waveforms, grid, lines and numbers
--   reapertino_flex_panel_timing.lua    the small picture in the settings
--   reapertino_flex_panel_hint.lua      the line below it: what would fit better
--   reapertino_flex_panel_bar.lua       the bar at the top
--   reapertino_flex_panel_settings.lua  the settings at the left
--   reapertino_flex_panel_overlay.lua   what lies over the picture, and the playhead
--   reapertino_flex_panel_mouse.lua     the mouse on the ruler and the lanes
--   reapertino_flex_panel_modes.lua     Time or Pitch, and what Flex Pitch gets from here
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
local max, min = math.max, math.min

-- ---------------- Sizes ----------------
-- in pixels at 100%
local WINDOW_W, WINDOW_H = 900, 300 -- when it is opened for the first time
local BAR_H, MESSAGE_H = 36, 26
local RULER_H, RAIL_H, NUMBERS_H = 22, 14, 17
local SMALLEST_LANE, MOST_LANES = 20, 6
-- the settings at the left. A window that is less wide has none
local SIDE_W, NARROW_SIDE_W = 250, 220
local FOR_SIDE, FOR_WIDE_SIDE = 520, 760
local SETTING_LINES = 7
local SETTING_LINE_MIN, SETTING_LINE_MAX = 19, 24
local ABOVE_AND_BELOW_LINES = 8 + 25 + 6 -- margin, name and margin
-- below the lines there must be so much room for the small picture, and for the hint
local FOR_TIMING, FOR_TIMING_AND_HINT, FOR_HINT = 62, 86, 22
local WISHED_BELOW_LINES = 90
local NARROWEST_PICTURE = 60

-- ---------------- Times ----------------
-- seconds
local NUDGE_WAITS = 0.45 -- so long after the last arrow key it is written
-- the ear works so long in each round: much while nobody waits for REAPER, or little
local LISTEN_LONG, LISTEN_SHORT = 0.03, 0.01
local SLOW_ROUND = 0.09 -- REAPER is busy when the rounds are so far from each other

-- the mouse pointers of Windows, REAPER knows them everywhere
local ARROW, LEFT_RIGHT = 0, 32644

-- ---------------- The parts ----------------
local panel = dofile(HERE .. "reapertino_flex_panel_state.lua")

-- Each file returns a function that gets the table "panel" and returns the functions of the part
local function load_part(name)
  return dofile(HERE .. "reapertino_flex_panel_" .. name .. ".lua")(panel)
end

local U, F = panel.ui, panel.engine
local M, px = U.mouse, U.px
-- sizes of letters as in the theme; the toolkit wants to know this before it loads its fonts
U.em = true

-- seconds of a round for the ear: little while REAPER plays or records, or something is dragged
local function share()
  local PLAYING, RECORDING = 1, 4
  local is_running = r.GetPlayState() & (PLAYING | RECORDING) ~= 0
  local is_busy = is_running or M.down or (M.gap or 0) > SLOW_ROUND
  return is_busy and LISTEN_SHORT or LISTEN_LONG
end
panel.listening_time = share

local pointer_now
function panel.set_pointer(shape)
  if shape ~= pointer_now then
    pointer_now = shape
    gfx.setcursor(shape)
  end
end

-- Flex Pitch keeps its curves in the time of the region. When the timing changes they go along, in
-- the same undo step
local pitch_engine = dofile(HERE .. "reapertino_pitch_engine.lua")
local curves = dofile(HERE .. "reapertino_pitch_region.lua")(pitch_engine, F)

local function with_curves(change)
  return function(doc, ...)
    local items = {}
    for i, member in ipairs(doc.members) do
      items[i] = member.it
    end
    local before = curves.before(items)
    local ok, why = change(doc, ...)
    if ok then
      curves.follow(before)
    end
    return ok, why
  end
end
F.write, F.clear = with_curves(F.write), with_curves(F.clear)

-- In this order: a part uses those above it
panel.Regions = load_part("regions")
panel.Listen = load_part("listen")
panel.Changes = load_part("changes")
panel.Timeline = load_part("view")
panel.Commands = load_part("commands")
panel.Notes = load_part("notes")
panel.Widgets = load_part("widgets")
panel.Menus = load_part("menus")
panel.Waveform = load_part("waveform")
panel.Picture = load_part("picture")
panel.Timing = load_part("timing")
panel.Hint = load_part("hint")
panel.Bar = load_part("bar")
panel.Settings = load_part("settings")
panel.Overlay = load_part("overlay")
panel.Mouse = load_part("mouse")
panel.Modes = load_part("modes")

local listen, changes, timeline = panel.Listen, panel.Changes, panel.Timeline
local notes, modes = panel.Notes, panel.Modes
local view, size, run = panel.view, panel.size, panel.Commands.run

-- ---------------- Messages ----------------
-- a sentence above the ruler: {text, answer = text of a button beside it, fn}, or nil
local function message()
  local doc = panel.doc
  if not doc then
    return nil
  end
  if panel.blocked then
    return { text = panel.blocked }
  end
  if doc.foreign and not panel.calm then
    return {
      text = "These stretch markers were not set by Flex. It keeps them and starts from there.",
      answer = "OK",
      fn = function()
        panel.calm = true
      end,
    }
  end
  if not panel.is_stale or not panel.is_ready or panel.work then
    return nil
  end
  if doc.mixed then
    return {
      text = "These regions have different Flex settings. You see those of the first one.",
      answer = "Use for All",
      fn = panel.Commands.update,
    }
  end
  return {
    text = "The region or the tempo has changed. You see the new fit, but still hear the old one.",
    answer = "Update",
    fn = panel.Commands.update,
  }
end

-- ---------------- Layout ----------------
-- Writes the sizes of this pass into panel.size:
--   bar_h, message_h    the bar at the top, and a message below it
--   side_w              the settings at the left, 0: there are none
--   line_h              one line of them
--   has_timing, has_hint  is there room for the small picture, and for the hint?
--   x, y, w, h          the picture in the window
--   ruler_h             in the picture: the ruler, and from its lower edge on the rail
--   lanes_y, lanes_h    the lanes, lane_count of them, each lane_h high
--   foot_y, foot_h      the numbers below them
--   bottom              the upper edge of the message at the bottom of the window
--   message             see above
-- reapertino_flex_panel_picture.lua adds is_far, first_point, last_point and points_per_second
local function layout()
  local doc, window_w = panel.doc, U.w / U.k
  size.message = message()
  size.bar_h, size.message_h = px(BAR_H), px(MESSAGE_H)
  size.side_w = 0
  if doc and panel.see.side and window_w >= FOR_SIDE then
    size.side_w = px(window_w >= FOR_WIDE_SIDE and SIDE_W or NARROW_SIDE_W)
  end
  local room = U.h - px(BAR_H + ABOVE_AND_BELOW_LINES)
  local line_h = (room - px(WISHED_BELOW_LINES)) // SETTING_LINES
  size.line_h = max(px(SETTING_LINE_MIN), min(px(SETTING_LINE_MAX), line_h))
  local below = room - SETTING_LINES * size.line_h
  size.has_timing = below >= px(FOR_TIMING)
  size.has_hint = below >= px(FOR_TIMING_AND_HINT) or not size.has_timing and below >= px(FOR_HINT)

  size.x, size.w = size.side_w, U.w - size.side_w
  size.y = size.bar_h + (size.message and size.message_h or 0)
  size.h = max(px(40), U.h - size.y)
  size.ruler_h = px(RULER_H)
  size.foot_h = panel.see.numbers and px(NUMBERS_H) or 0
  size.lanes_y = size.ruler_h + px(RAIL_H)
  size.foot_y = size.h - size.foot_h
  size.lanes_h = max(1, size.foot_y - size.lanes_y)
  size.lane_count = 1
  if doc then
    local for_height = max(1, size.lanes_h // px(SMALLEST_LANE))
    size.lane_count = max(1, min(MOST_LANES, #doc.members, for_height))
  end
  size.lane_h = size.lanes_h // size.lane_count
end

-- ---------------- Drawing ----------------
local function draw_picture()
  if size.w < px(NARROWEST_PICTURE) then
    return
  end
  if not panel.doc then
    panel.Overlay.draw_empty()
    size.y = nil -- there is no place for a playhead
    return
  end
  timeline.keep_inside()
  local hover = panel.Mouse.use()
  timeline.keep_inside()
  panel.Picture.draw()
  local is_dragging = panel.drag and panel.drag.kind == "point"
  panel.set_pointer((hover or is_dragging) and LEFT_RIGHT or ARROW)
  panel.Overlay.draw(hover)
end

local function draw()
  panel.is_drawing = true
  size.bottom = U.note_hit(U.h)
  layout()
  draw_picture()
  if size.side_w > 0 then
    panel.Settings.draw()
  end
  panel.Bar.draw()
  -- the end of every drag, wherever the mouse is
  local is_over = M.released or not M.held and not M.down
  if panel.work and not panel.work.nudged and is_over then
    changes.in_own_project(changes.commit)
  end
  if M.released or not M.down then
    panel.drag = nil
  end
  -- the keyboard stays where the last click was: Delete must not reach a region while the hand is
  -- on a hit
  U.keep = panel.doc and (U.keep or M.pressed or M.right) or nil
  U.note_draw()
  U.over = panel.Overlay.draw_playhead
  panel.is_drawing = false
end

-- ---------------- Keys ----------------
-- the characters gfx.getchar gives
local KEY_CTRL_A, KEY_BACKSPACE = 1, 8
local KEY_Q, KEY_SHIFT_Q = 113, 81
-- the bits of gfx.mouse_cap
local CTRL, SHIFT, ALT, SUPER = 4, 8, 16, 32

-- True when the key was for Flex. Everything else goes to REAPER
local function key(character)
  local KEYS = U.KEY
  local held = math.floor(gfx.mouse_cap)
  local function is_held(modifiers)
    return held & modifiers ~= 0
  end
  if character == KEYS.escape then
    if panel.note_search then
      notes.stop()
      return true
    end
    if panel.work or panel.drag then
      changes.cancel()
      return true
    end
    if next(panel.selected) then
      panel.selected = {}
      U.dirty = true
      return true
    end
    return false
  end
  -- in the middle of a drag
  if panel.work and not panel.work.nudged then
    return true
  end

  local is_arrow = character == KEYS.left or character == KEYS.right
  changes.look_now(is_held(ALT) and is_arrow)
  local is_q = character == KEY_Q or character == KEY_SHIFT_Q
  if is_q and not is_held(CTRL | ALT | SUPER) and panel.doc then
    run.quantize()
    return true
  end
  if panel.is_empty() then
    return false
  end
  if is_arrow then
    if is_held(CTRL | SUPER) then
      changes.flush()
      return false
    end
    local direction = character == KEYS.left and -1 or 1
    if is_held(ALT) then
      run.nudge(direction * (is_held(SHIFT) and 10 or 1)) -- ms
    else
      run.step(direction)
    end
    return true
  end
  changes.flush()
  if character == KEYS.delete or character == KEY_BACKSPACE then
    run.delete_points()
    return true
  end
  if character == KEY_CTRL_A and not is_held(SUPER) then
    run.select_all()
    return true
  end
  return false
end

-- ---------------- In the background ----------------
-- the view goes on when the playhead leaves it
local function catch_playhead()
  if not panel.see.catch or not panel.is_playing() or view.shows_all then
    return
  end
  if panel.drag or panel.work or not size.w then
    return
  end
  local time, doc, length = r.GetPlayPosition2(), panel.doc, timeline.length()
  local is_in_region = time >= doc.pos and time < doc.stop
  local is_in_view = time >= view.start and time <= view.start + length * 0.97
  if is_in_region and not is_in_view then
    view.start = time - length * 0.04
    U.dirty = true
  end
end

-- each round: listening, keys that wait to be written, the playhead
local function step()
  -- another project is in front: changes.look finishes here first
  if not modes.is_project_in_front() then
    return
  end
  panel.is_drawing = false
  -- what is pressed now belongs to what is selected now
  if M.pressed or M.right then
    changes.look_now()
  end
  listen.work(share())
  changes.sort_players()
  notes.work(share())
  -- the key for Flex on and off, see flex_power in reapertino_core.lua
  if r.GetExtState("ReaPertinoLive", "FlexPower") ~= "" then
    r.DeleteExtState("ReaPertinoLive", "FlexPower", false)
    run.power()
  end
  local pending = panel.pending
  if pending and panel.is_ready and panel.waiting == 0 and not panel.comparing then
    panel.pending = nil
    pending.fn()
  end
  local work = panel.work
  if work and work.nudged and r.time_precise() - work.time > NUDGE_WAITS then
    changes.commit()
  end
  if not panel.doc or U.covered then
    return
  end
  if panel.Waveform.forget_unfinished() then
    panel.Picture.forget()
    U.dirty = true
  end
  catch_playhead()
  panel.Overlay.follow_playhead()
end

-- ---------------- The window ----------------
-- closed in the middle of something: it counts
r.atexit(function()
  if panel.work then
    pcall(changes.settle)
  end
end)

U.run({
  name = "flex",
  title = "Flex",
  command = "FLEX",
  w = WINDOW_W,
  h = WINDOW_H,
  dock = 0,
  draw = function()
    local pitch = modes.pitch()
    if pitch then
      pitch.draw()
    else
      draw()
    end
  end,
  signature = function()
    local pitch = modes.pitch()
    if pitch then
      modes.watch_project()
      return modes.name() .. pitch.signature()
    end
    return modes.name() .. changes.look()
  end,
  key = function(character)
    local pitch = modes.pitch()
    if pitch then
      return pitch.key(character)
    end
    return key(character)
  end,
  step = function()
    local pitch = modes.pitch()
    if not pitch then
      step()
    elseif modes.is_project_in_front() then
      pitch.step()
    end
  end,
})
