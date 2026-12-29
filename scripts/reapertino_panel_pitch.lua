-- Flex Pitch: the notes of a sung or played line, as bars over a piano. The second view of the Flex
-- window, reapertino_panel_flex.lua opens it and gives it the window.
--
-- As in the timing view nothing is written while something is dragged, everything shows what will
-- come. The release writes it as one undo step, Escape takes it back.
--
-- What was sung: reapertino_pitch_ear.lua. Where each note goes: reapertino_pitch_engine.lua. How a
-- region gets it: reapertino_pitch_region.lua. Here it is only shown and asked for.
--
-- The parts of the view, each does one thing with the shared table "panel":
--   reapertino_pitch_panel_state.lua     the table: what is shown, what is going on
--   reapertino_pitch_panel_listen.lua    reads the regions and listens to them
--   reapertino_pitch_panel_changes.lua   from the first move of the mouse to the undo step
--   reapertino_pitch_panel_view.lua      zoom, scrolling, what is where
--   reapertino_pitch_panel_commands.lua  what menus, buttons and keys do
--   reapertino_pitch_panel_picture.lua   draws the piano, the ruler and the notes
--   reapertino_pitch_panel_handles.lua   the handles of a note, and which note is under the mouse
--   reapertino_pitch_panel_card.lua      the numbers of the note under the mouse
--   reapertino_pitch_panel_menus.lua     what stands in the menus
--   reapertino_pitch_panel_bar.lua       the bar at the top
--   reapertino_pitch_panel_tuning.lua    the small picture in the settings
--   reapertino_pitch_panel_settings.lua  the settings at the left
--   reapertino_pitch_panel_overlay.lua   what lies over the picture, and the playhead
--   reapertino_pitch_panel_mouse.lua     the mouse on the ruler and the lanes
local r = reaper
local max, min = math.max, math.min

-- ---------------- Sizes ----------------
-- in pixels at 100%
local BAR_H, MESSAGE_H = 36, 26
local RULER_H, KEYS_W, NUMBERS_H = 22, 34, 17
-- the settings at the left. A window that is less wide has none
local SIDE_W, NARROW_SIDE_W = 250, 220
local FOR_SIDE, FOR_WIDE_SIDE = 520, 760
local SETTING_LINES = 8
local SETTING_LINE_MIN, SETTING_LINE_MAX = 19, 24
local ABOVE_AND_BELOW_LINES = 8 + 25 + 12 -- margin, name and margins
-- below the lines there must be so much room for the small picture, and for the hint
local FOR_TUNING, FOR_TUNING_AND_HINT, FOR_HINT = 62, 86, 22
local WISHED_BELOW_LINES = 90
local NARROWEST_PICTURE = 60

local NUDGE_WAITS = 0.6 -- seconds after the last arrow key it is written
-- the mouse pointers of Windows, REAPER knows them everywhere
local ARROW, UP_DOWN = 0, 32645

-- U: reapertino_ui.lua
-- shared: what both views share, see reapertino_flex_panel_modes.lua. What this function gives back is
-- described there as well
return function(U, shared)
  local M, px = U.mouse, U.px

  -- ---------------- The parts ----------------
  local panel = dofile(shared.here .. "reapertino_pitch_panel_state.lua")(U, shared)

  -- Each file returns a function that gets the table "panel" and returns the functions of the part
  local function load_part(name)
    return dofile(shared.here .. "reapertino_pitch_panel_" .. name .. ".lua")(panel)
  end

  -- In this order: a part uses those above it
  panel.Listen = load_part("listen")
  panel.Changes = load_part("changes")
  panel.Canvas = load_part("view")
  panel.Commands = load_part("commands")
  panel.Picture = load_part("picture")
  panel.Handles = load_part("handles")
  panel.Card = load_part("card")
  panel.Menus = load_part("menus")
  panel.Bar = load_part("bar")
  panel.Tuning = load_part("tuning")
  panel.Settings = load_part("settings")
  panel.Overlay = load_part("overlay")
  panel.Mouse = load_part("mouse")

  local E, R = panel.engine, panel.region
  local listen, changes, run = panel.Listen, panel.Changes, panel.Commands
  local canvas, picture, overlay = panel.Canvas, panel.Picture, panel.Overlay
  local size, view, see = panel.size, panel.view, panel.see
  local pitch = {} -- what reapertino_flex_panel_modes.lua gets

  -- ---------------- Messages ----------------
  -- a sentence above the ruler: {text, answer = text of a button beside it, fn}, or nil
  local function message()
    local current = panel.current
    if not current then
      return nil
    end
    local why = R.blocked(current.doc)
    if why then
      return { text = why }
    end
    if current.doc.changed and current.is_ready and not panel.work then
      return {
        text = "This region was changed after Flex Pitch. "
          .. "You see the notes, but may hear them beside their place.",
        answer = "Update",
        fn = run.update,
      }
    end
  end

  -- ---------------- Layout ----------------
  -- Writes the sizes of this pass into panel.size:
  --   bar_h, message_h    the bar at the top, and a message below it
  --   side_w              the settings at the left, 0: there are none
  --   line_h              one line of them
  --   has_tuning, has_hint  is there room for the small picture, and for the hint?
  --   keys_w              the keys of the piano, between the settings and the picture
  --   x, y, w, h          the picture in the window. y is nil when there is no picture
  --   ruler_h             in the picture: the ruler
  --   lanes_y, lanes_h    the rows with the notes
  --   foot_y, foot_h      the numbers below them
  --   bottom              the upper edge of the message at the bottom of the window
  --   message             see above
  local function layout()
    local window_w = U.w / U.k
    size.message = message()
    size.bar_h, size.message_h = px(BAR_H), px(MESSAGE_H)
    size.side_w = 0
    if panel.current and see.side and window_w >= FOR_SIDE then
      size.side_w = px(window_w >= FOR_WIDE_SIDE and SIDE_W or NARROW_SIDE_W)
    end
    local room = U.h - px(BAR_H + ABOVE_AND_BELOW_LINES)
    local line_h = (room - px(WISHED_BELOW_LINES)) // SETTING_LINES
    size.line_h = max(px(SETTING_LINE_MIN), min(px(SETTING_LINE_MAX), line_h))
    local below = room - SETTING_LINES * size.line_h - px(6)
    size.has_tuning = below >= px(FOR_TUNING)
    size.has_hint = below >= px(FOR_TUNING_AND_HINT)
      or not size.has_tuning and below >= px(FOR_HINT)

    size.keys_w = panel.current and px(KEYS_W) or 0
    size.x = size.side_w + size.keys_w
    size.w = U.w - size.x
    size.y = size.bar_h + (size.message and size.message_h or 0)
    size.h = max(px(40), U.h - size.y)
    size.ruler_h, size.lanes_y = px(RULER_H), px(RULER_H)
    size.foot_h = see.numbers and px(NUMBERS_H) or 0
    size.foot_y = size.h - size.foot_h
    size.lanes_h = max(1, size.foot_y - size.lanes_y)
  end

  -- ---------------- Drawing ----------------
  -- the box of the same note after the picture was painted again
  local function find_box(old)
    local found
    for _, box in ipairs(picture.boxes) do
      if box.note == old.note and box.round == old.round then
        found = box
      end
    end
    return found
  end

  local sounding -- the note that sounds now, for the keys

  local function draw_picture()
    if size.w < px(NARROWEST_PICTURE) then
      return
    end
    if not panel.current then
      overlay.draw_empty()
      size.y = nil -- there is no place for a playhead
      return
    end
    -- the mouse has to know where the notes are now, and may move them
    canvas.keep_inside()
    picture.update()
    local hover, handle = panel.Mouse.use()
    canvas.keep_inside()
    picture.update()
    picture.draw()
    picture.draw_keys(sounding)

    local is_dragging = panel.drag and panel.drag.number
    if is_dragging then
      hover = panel.Mouse.dragged_box() or hover
    elseif hover then
      hover = find_box(hover)
    end
    overlay.draw(hover, handle)
    shared.pointer((handle or is_dragging) and UP_DOWN or ARROW)
    if size.message then
      overlay.draw_message(size.message)
    end
  end

  function pitch.draw()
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
      panel.work = nil
    end
    if M.released or not M.down then
      panel.drag = nil
    end
    -- the keyboard stays where the last click was: Delete must not reach a region while the hand is on
    -- a note
    U.keep = panel.current and (U.keep or M.pressed or M.right) or nil
    U.note_draw()
    U.over = overlay.draw_playhead
  end

  -- ---------------- Keys ----------------
  -- the characters gfx.getchar gives
  local KEY_CTRL_A, KEY_BACKSPACE = 1, 8
  local KEY_Q, KEY_SHIFT_Q = 113, 81
  -- the bits of gfx.mouse_cap
  local CTRL, SHIFT, ALT, SUPER = 4, 8, 16, 32

  -- takes back what is going on. True when there was something
  local function escape()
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

  -- True when the key was for Flex. Everything else goes to REAPER
  function pitch.key(character)
    local KEYS = U.KEY
    local held = math.floor(gfx.mouse_cap)
    local function is_held(modifiers)
      return held & modifiers ~= 0
    end
    if character == KEYS.escape then
      return escape()
    end
    -- in the middle of a drag
    if panel.work and not panel.work.nudged then
      return true
    end

    local is_q = character == KEY_Q or character == KEY_SHIFT_Q
    if is_q and not is_held(CTRL | ALT | SUPER) and panel.current then
      changes.look_now()
      run.correct()
      return true
    end
    if not panel.is_ready() then
      return false
    end

    local is_shift, is_alt = is_held(SHIFT), is_held(ALT)
    local is_up_or_down = character == KEYS.up or character == KEYS.down
    if is_up_or_down and not is_held(CTRL | SUPER) and #changes.selected_notes() > 0 then
      -- a step of the scale. Alt: a cent, Shift: ten cents
      local by = character == KEYS.up and 1 or -1
      if is_shift and not is_alt then
        by = by * 10
      end
      run.nudge(by, is_alt or is_shift)
      return true
    end
    local is_left_or_right = character == KEYS.left or character == KEYS.right
    if is_left_or_right and not is_held(CTRL | SUPER | ALT | SHIFT) then
      changes.flush()
      run.step(character == KEYS.left and -1 or 1)
      return true
    end
    changes.flush()
    if character == KEYS.delete or character == KEY_BACKSPACE then
      run.reset()
      return true
    end
    if character == KEY_CTRL_A and not is_held(SUPER) then
      run.select_all()
      return true
    end
    return false
  end

  -- ---------------- In the background ----------------
  pitch.signature = listen.look

  -- is the playhead inside of the region?
  local function is_in_region(time)
    local doc = panel.current.doc
    return time >= doc.pos and time < doc.pos + doc.len
  end

  -- the view goes on when the playhead leaves it
  local function catch_playhead()
    if not see.catch or not panel.is_playing() or view.shows_all then
      return
    end
    if panel.drag or panel.work or not size.w then
      return
    end
    local time, length = r.GetPlayPosition2(), size.w / view.scale
    local is_in_view = time >= view.start and time <= view.start + length * 0.97
    if is_in_region(time) and not is_in_view then
      view.start = time - length * 0.04
      U.dirty = true
    end
  end

  -- the key of the piano that sounds now
  local function find_sounding()
    local now
    if panel.is_playing() and panel.current.is_ready then
      local time = r.GetPlayPosition2()
      if is_in_region(time) then
        local doc, notes = panel.current.doc, panel.current.notes
        local number = E.at(notes, doc.fold(doc.place(time)))
        now = number and E.named(doc.set, notes[number])
      end
    end
    if now ~= sounding then
      sounding = now
      U.dirty = true
    end
  end

  -- each round: listening, keys that wait to be written, the playhead
  function pitch.step()
    listen.work(shared.share())
    local pending = panel.pending
    if pending and not listen.is_waiting() then
      panel.pending = nil
      pending.fn()
    end
    changes.write_nudged(NUDGE_WAITS)
    -- the key for Flex on and off, see flex_power in reapertino_core.lua
    if r.GetExtState("ReaPertinoLive", "FlexPower") ~= "" then
      r.DeleteExtState("ReaPertinoLive", "FlexPower", false)
      run.power()
    end
    if not panel.current or U.covered then
      return
    end
    catch_playhead()
    find_sounding()
    overlay.follow_playhead()
  end

  -- ---------------- From and to Flex Time ----------------
  -- Ends what the user is doing and forgets the regions. is_other_file: these regions are gone, there
  -- is nothing to finish
  function pitch.leave(is_other_file)
    if U.edit then
      if is_other_file then
        U.finish(false)
      else
        changes.in_own_project(function()
          U.finish(true)
        end)
      end
    end
    if panel.pending then
      local name = panel.pending.name
      U.say("Not done: " .. name .. ". You went on while Flex was listening.", true, 10)
    end
    local work = panel.work
    if work and not is_other_file and (work.nudged or work.is_changed) then
      changes.in_own_project(changes.commit)
    end
    panel.work, panel.drag, M.held, panel.pending = nil, nil, nil, nil
    listen.forget_all()
    picture.forget()
    panel.Handles.shown = nil
  end

  -- gives the view, or takes it over: project time at the left edge, pixels in a second, all shown?
  function pitch.view(start, scale, shows_all)
    if start then
      view.start, view.scale, view.shows_all = start, scale, shows_all
    end
    return view.start, view.scale, view.shows_all
  end

  return pitch
end
