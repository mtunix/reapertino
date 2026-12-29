-- The mouse on the ruler and the lanes of the Flex Pitch view. A part of reapertino_panel_pitch.lua.
-- What panel.drag can be: see reapertino_pitch_panel_state.lua.
local r = reaper
local max, min, abs = math.max, math.min, math.abs

local WHEEL_STEP = 120 -- one step of a mouse wheel
local FINE = 0.1 -- with Shift the mouse does only so much
-- a note only jumps to another pitch when the mouse has moved so many pixels
local NOT_YET, NOT_YET_FINE = 3, 1

-- What a drag does: the name of the undo step for one note and for several, and how much 40 pixels are
local KINDS = {
  move = { one = "Move note", many = "Move notes" },
  fine = { one = "Fine pitch", many = "Fine pitch" },
  t0 = { one = "Bend beginning of note", many = "Bend beginning of notes", span = 1 },
  t1 = { one = "Bend end of note", many = "Bend end of notes", span = 1 },
  gain = { one = "Loudness of note", many = "Loudness of notes", span = 5 },
  vib = { one = "Vibrato of note", many = "Vibrato of notes", span = 1.2 },
  form = { one = "Formants of note", many = "Formants of notes", span = 2 },
}

return function(panel)
  local U, E, px = panel.ui, panel.engine, panel.ui.px
  local M = U.mouse
  local size, view, see = panel.size, panel.view, panel.see
  local changes, canvas, run = panel.Changes, panel.Canvas, panel.Commands
  local picture, handles, menus = panel.Picture, panel.Handles, panel.Menus
  local mouse = {}

  -- what a field is as long as the user has not changed it
  local function normal(kind)
    return kind == "vib" and 1 or 0
  end

  -- ---------------- The wheel ----------------
  local function use_wheel(x, y)
    local is_over = U.inside(size.side_w, size.y, size.w + size.keys_w, size.h)
    if not is_over or M.wheel == 0 and M.hwheel == 0 then
      return
    end
    local is_on_keys = M.x < size.x
    local steps = M.wheel / WHEEL_STEP
    if M.wheel ~= 0 and M.ctrl and (M.shift or is_on_keys) then
      canvas.zoom_rows(1.15 ^ steps, y - size.lanes_y)
    elseif M.wheel ~= 0 and M.ctrl then
      canvas.zoom(view.scale * 1.25 ^ steps, x)
    elseif M.wheel ~= 0 and (M.shift or is_on_keys) then
      canvas.scroll_rows(steps * 2)
    else
      local wheel = M.wheel ~= 0 and M.wheel or -M.hwheel
      canvas.scroll_time(-wheel / WHEEL_STEP * 0.12)
    end
    M.wheel, M.hwheel, U.dirty = 0, 0, true
    canvas.keep_inside()
  end

  -- ---------------- The ruler ----------------
  local last_cursor -- where the edit cursor was put during this drag

  local function use_ruler(time)
    local answer = U.hit("ruler", size.x, size.y, size.w, size.ruler_h)
    if answer.held then
      time = max(0, time)
      if time ~= last_cursor then
        last_cursor = time
        r.SetEditCurPos2(0, time, false, answer.press or false)
      end
    end
    if answer.release then
      last_cursor = nil
      -- playing goes on from there
      if panel.is_playing() then
        r.SetEditCurPos2(0, r.GetCursorPosition(), false, true)
      end
    end
  end

  -- ---------------- Dragging notes ----------------
  -- The selected notes go along with the one in the hand. is_whole: from note to note, by steps of the
  -- scale: a flat C two higher is a D, and so for all that are selected
  local function move_notes(set, notes, distance, is_whole)
    local semitones = distance / view.row
    local lead, steps = notes[panel.drag.number], 0
    if is_whole then
      steps = E.nearest(set, E.goal(set, lead) + semitones) - E.target(set, lead)
      if abs(distance) < NOT_YET then
        semitones = 0
      end
    end
    if abs(semitones) <= 1e-9 then
      return
    end
    for i in pairs(panel.work.picked) do
      local note = notes[i]
      if is_whole then
        E.put(note, E.nearest(set, E.target(set, note) + steps))
      else
        E.put(note, E.goal(set, note) + semitones)
      end
    end
  end

  local function move_finely(set, notes, distance)
    if abs(distance) < NOT_YET_FINE then
      return
    end
    for i in pairs(panel.work.picked) do
      E.put(notes[i], E.goal(set, notes[i]) + distance / px(120))
    end
  end

  local function change_field(kind, notes, distance)
    for i in pairs(panel.work.picked) do
      local note = notes[i]
      local value = note[kind] or normal(kind)
      E.change(note, kind, value + distance / px(40) * KINDS[kind].span)
    end
  end

  local function drag_notes()
    local drag = panel.drag
    local kind = drag.kind
    if not panel.work then
      local is_one = #changes.selected_notes() == 1
      if not changes.begin(is_one and KINDS[kind].one or KINDS[kind].many) then
        panel.drag = nil
        return
      end
    end
    drag.distance = drag.distance + (drag.y - M.y) * (M.shift and FINE or 1)
    drag.y = M.y
    local snaps = see.snap ~= (M.ctrl or false)
    local is_whole, distance = snaps and not M.shift, drag.distance
    changes.preview(function(set, notes)
      if kind == "move" then
        move_notes(set, notes, distance, is_whole)
      elseif kind == "fine" then
        move_finely(set, notes, distance)
      else
        change_field(kind, notes, distance)
      end
    end)
  end

  -- selects what the band touches
  local function drag_band(x, y)
    local drag = panel.drag
    drag.x2, drag.y2 = x, y
    local left, right = min(drag.x, x), max(drag.x, x)
    local top, bottom = min(drag.y, y), max(drag.y, y)
    panel.selected = panel.copy(drag.before)
    for _, box in ipairs(picture.boxes) do
      local touches = box.x < right
        and box.x + box.w > left
        and box.y < bottom
        and box.y + box.h > top
      if touches then
        panel.selected[box.note] = true
        panel.last = box.note
      end
    end
  end

  -- ---------------- Clicks on the lanes ----------------
  -- a double-click or Alt-click on a handle: takes back what it does
  local function reset_handle(kind)
    changes.once(KINDS[kind].one, function(_, note)
      if kind == "fine" then
        note.to = nil
      else
        E.change(note, kind, normal(kind))
      end
    end)
  end

  -- hover: the box of the note, handle: one of its handles, or nil
  local function press_note(hover, handle, is_double)
    local note, adds = hover.note, M.shift and not handle
    if not panel.selected[note] and not adds then
      panel.selected = { [note] = true }
    end
    panel.last = note
    if M.alt or is_double then
      if handle then
        reset_handle(handle.kind)
      else
        run.reset()
      end
    elseif adds then
      panel.drag = { kind = "toggle", note = note }
    else
      panel.drag = {
        kind = handle and handle.kind or "move",
        number = hover.number,
        round = hover.round,
        distance = 0,
        y = M.y,
      }
    end
  end

  local function press_lanes(x, y)
    local before = M.shift and panel.copy(panel.selected) or {}
    panel.drag = { kind = "band", x = x, y = y, before = before }
  end

  -- the end of a click that has not moved
  local function finish_click()
    local drag = panel.drag
    if drag.kind == "toggle" then
      panel.selected[drag.note] = not panel.selected[drag.note] or nil
    elseif drag.kind == "band" and not M.shift then
      panel.selected = {}
    end
  end

  -- the box and the handle under the mouse. A handle comes first: they lie around the note the mouse
  -- comes from
  local function find_hover(x, y)
    local handle = handles.at(x, y)
    if handle then
      return handles.shown.box, handle
    end
    return handles.note_at(x, y) or handles.note_at(x, y, true)
  end

  local function use_lanes(x, y, time)
    local hover, handle
    local top = size.y + size.lanes_y
    local answer = U.hit("lanes", size.x, top, size.w, size.h - size.lanes_y)
    if answer.over and not panel.drag then
      hover, handle = find_hover(x, y)
    end
    if answer.press then
      U.keep = true
      changes.flush()
      if hover then
        press_note(hover, handle, answer.double)
      else
        press_lanes(x, y)
      end
      U.dirty = true
    elseif answer.right then
      changes.flush()
      if hover then
        menus.open_note(hover.note, time)
      else
        menus.open_lanes()
      end
    end
    local drag = panel.drag
    if answer.held and drag and answer.moved then
      if drag.kind == "band" then
        drag_band(x, y)
      elseif drag.kind ~= "toggle" then
        drag_notes()
      end
    end
    if answer.release and panel.drag and not answer.moved then
      finish_click()
    end
    return mouse.dragged_box() or hover, handle
  end

  -- ---------------- All of it ----------------
  -- the box of the note in the hand, or nil
  function mouse.dragged_box()
    local drag, found = panel.drag, nil
    if drag and drag.number then
      for _, box in ipairs(picture.boxes) do
        if box.number == drag.number and box.round == drag.round then
          found = box
        end
      end
    end
    return found
  end

  -- Gives the box of the note under the mouse or in the hand, and the handle under the mouse
  function mouse.use()
    local x, y = M.x - size.x, M.y - size.y
    use_wheel(x, y)
    local time = canvas.time_at(x)
    use_ruler(time)
    if not panel.current.is_ready then
      handles.shown = nil
      return nil
    end
    return use_lanes(x, y, time)
  end

  return mouse
end
