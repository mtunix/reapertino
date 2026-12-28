-- The window of the step sequencer: what the mouse does on the steps.
--
-- Loaded by reapertino_panel_steps.lua, which hands over the table `panel`. What a click or a drag
-- means depends on the keys and on the edit mode of the line, see start_stroke():
--   click, drag            On/Off, Skip: the steps the mouse passes. Values: up and down
--   Shift                  selects a block
--   Ctrl, or mode Tie      ties steps
--   Alt                    deletes steps
--   Ctrl+Alt               draws a ramp of values; with Shift the steps stay on or off as they are
--   mode Loop              moves the nearer end of the loop
--   double-click           types the value
--   right-click            the menu
--
-- A stroke is what happens from the press to the release: {move(number of the line, step, pixels
-- down), stop(), after() when the pattern is written, selects = true}. It works on
-- state.draft.pattern, always from state.draft.original on: so it can also go back.
local panel = ...
local ui, engine, edit = panel.ui, panel.engine, panel.edit
local state, changes, layout = panel.state, panel.changes, panel.layout
local sound, strokes = panel.sound, panel.strokes
local mouse, px = ui.mouse, ui.px
local floor, max, min = math.floor, math.max, math.min

strokes.current = nil -- the stroke, while the mouse is down

local function is_block()
  local first_row, last_row, first, last = state.selected_block()
  return first_row ~= last_row or first ~= last
end

local function show_bubble(row, line, step, mode)
  local text = edit.value_text(state.draft.pattern, row, mode, step) .. edit.value_unit(mode)
  state.bubble = { row = row.id, line = line, step = step, text = text }
end

-- ---------------- The strokes ----------------

-- Shift: from the step that was selected to this one
local function select_block(line, i)
  if not state.selection then
    state.selection = { row1 = line.place, step1 = i }
  end
  state.selection.row2, state.selection.step2 = line.place, i
  state.select_rows_of_block()
  return { selects = true }
end

-- Changes each step that the mouse passes, also in other lines of the same mode. change(pattern,
-- row, i, place)
local function paint(line, i, name, change)
  if not changes.begin(name) then
    return
  end
  local mode = line.mode
  local before = i
  local function change_steps(from, to)
    local pattern = state.draft.pattern
    for step = min(from, to), max(from, to) do
      change(pattern, pattern.rows[line.place], step, line.place)
    end
  end
  change_steps(i, i)
  return {
    move = function(number, step)
      local new_line = layout.lines[number]
      -- deleting in mode Loop goes over lines of any mode
      if new_line.mode ~= mode and mode ~= "loop" then
        return
      end
      if new_line.place ~= line.place or new_line.sub ~= line.sub then
        line, before = new_line, step
      end
      change_steps(before, step)
      before = step
    end,
  }
end

-- the long step that i belonged to when the stroke began. -> its first and its last step
local function original_long_step(place, i)
  local original = state.draft.original
  return edit.long_step(original, original.rows[place], i)
end

local function delete_steps(line, i)
  return paint(line, i, "Delete steps", function(_, row, step, place)
    local first, last = original_long_step(place, step)
    for k = first, last do
      row.steps[k] = nil
    end
  end)
end

-- On/Off and Skip: all steps get the state that the first one gets
local function switch_steps(line, i)
  local mode, row = line.mode, state.pattern.rows[line.place]
  local first = edit.long_step(state.pattern, row, i)
  local on = not engine.get(row, first, mode)
  local name = "Skip steps"
  if mode == "on" then
    name = on and "Add steps" or "Remove steps"
  end
  local stroke = paint(line, i, name, function(pattern, painted_row, step, place)
    step = original_long_step(place, step)
    engine.put(painted_row, step, mode, on)
    if on and mode == "on" then
      edit.silence_other_rows(pattern, painted_row, step)
    end
  end)
  if on and mode == "on" then
    sound.play_step(row, first)
  end
  return stroke
end

-- Values from the first step to the one under the mouse, in a straight line
local function draw_ramp(line, number, i)
  local mode = line.mode
  if not changes.begin("Ramp of " .. edit.MODE[mode].title:lower()) then
    return
  end
  local only_values = mouse.shift
  local low, high = edit.value_range(state.pattern.rows[line.place], mode)
  local function value_at_mouse()
    local h = layout.row_height
    local above_bottom = layout.y_of_line(number) + h - px(4) - mouse.y
    return low + (high - low) * max(0, min(1, above_bottom / max(1, h - px(8))))
  end
  local start = value_at_mouse()
  return {
    move = function(_, step)
      local pattern = changes.restart_draft()
      local row = pattern.rows[line.place]
      local stop = value_at_mouse()
      for k = min(i, step), max(i, step) do
        local value = stop
        if step ~= i then
          value = start + (stop - start) * (k - i) / (step - i)
        end
        edit.set_value(pattern, row, mode, k, value)
        if not only_values then
          engine.put(row, k, "on", true)
        end
      end
      show_bubble(row, number, step, mode)
    end,
  }
end

-- Ties the steps from the first one to the one under the mouse; back again makes it shorter. A
-- click ties or cuts at this step
local function tie_steps(line, i)
  if not changes.begin("Tie steps") then
    return
  end
  local shown = state.pattern
  local first, last = edit.long_step(shown, shown.rows[line.place], i)
  local loop_last = engine.last_step(shown, shown.rows[line.place])
  local moved = false
  return {
    move = function(_, step)
      moved = moved or step ~= i
      if not moved then
        return
      end
      local row = changes.restart_draft().rows[line.place]
      local stop = max(first, min(loop_last, step))
      for k = first, stop - 1 do
        engine.put(row, k, "tie", true)
      end
      -- shorter than it was: cut here, and the rest of it is not tied any more
      if stop <= last then
        for k = stop, max(stop, last - 1) do
          engine.put(row, k, "tie", false)
        end
      end
      if mouse.ctrl or stop > first then
        engine.put(row, first, "on", true)
      end
    end,
    stop = function()
      if moved then
        return
      end
      local row = state.draft.pattern.rows[line.place]
      if i < last then
        engine.put(row, i, "tie", false)
      elseif first < last then
        engine.put(row, last - 1, "tie", false)
      elseif i < shown.len and line.mode == "tie" then
        engine.put(row, i, "tie", true)
      end
    end,
  }
end

-- the end of the loop that is nearer to the click, in all rows that the mouse passes
local function move_loop(line, number, i)
  if not changes.begin("Loop of the row") then
    return
  end
  local row = state.pattern.rows[line.place]
  local to_start = math.abs(i - engine.first_step(row))
  local to_end = math.abs(i - engine.last_step(state.pattern, row))
  local at_end = to_start >= to_end
  local passed = {} -- [place] = true
  local function move(new_number, step)
    passed[layout.lines[new_number].place] = true
    local pattern, original = state.draft.pattern, state.draft.original
    for place in pairs(passed) do
      local moved = pattern.rows[place]
      moved.a, moved.b = original.rows[place].a, original.rows[place].b
      if at_end then
        edit.set_loop(pattern, moved, min(step, engine.first_step(moved)), step)
      else
        edit.set_loop(pattern, moved, step, max(step, engine.last_step(pattern, moved)))
      end
    end
  end
  move(number, i)
  return { move = move }
end

-- Up and down; in a selected block all steps together, by the same amount
local function drag_value(line, number, i, in_block)
  local mode, place = line.mode, line.place
  local row = state.pattern.rows[place]
  local first = edit.long_step(state.pattern, row, i)
  if not changes.begin(edit.mode_title(row, mode)) then
    return
  end
  local low, high = edit.value_range(row, mode)
  local pixels = max(px(1), high - low > 90 and px(1.4) or px(110) / (high - low))
  local first_row, last_row, first_step, last_step = state.selected_block()
  if not in_block then
    first_step, last_step = first, first
  end
  local shown = state.pattern
  local changed = false
  local stroke = {}

  local function change_step(pattern, k, step, by)
    local changed_row = pattern.rows[k]
    -- a long step has its values at its first step
    if step ~= edit.long_step(shown, shown.rows[k], step) then
      return
    end
    local original = state.draft.original
    local value = edit.get_value(original, original.rows[k], mode, step)
    edit.set_value(pattern, changed_row, mode, step, value + by)
    engine.put(changed_row, step, "on", true)
    edit.silence_other_rows(pattern, changed_row, step)
  end

  function stroke.move(_, _, down)
    if not mouse.moved then
      return
    end
    local pattern = changes.restart_draft()
    local by = floor(-down / pixels + 0.5)
    for k = first_row, last_row do
      if edit.has_mode(pattern.rows[k], mode) then
        for step = first_step, last_step do
          change_step(pattern, k, step, by)
        end
      end
    end
    changed = true
    show_bubble(pattern.rows[place], number, first, mode)
  end
  function stroke.stop()
    if changed then
      stroke.after = function()
        sound.play_step(select(2, edit.find_row(state.pattern, row.id)), first)
      end
    end
  end
  return stroke
end

-- the mouse goes down on step i of a line. -> the stroke, nil when nothing goes on
local function start_stroke(number, i)
  local line = layout.lines[number]
  local mode = line.mode
  local is_switch = edit.IS_SWITCH[mode]
  ui.keep = true
  if mouse.shift and not mouse.ctrl then
    return select_block(line, i)
  end
  local in_block = state.is_step_selected(line.place, i) and is_block()
  if not in_block then
    state.select_step(line.place, i)
    state.select_row(state.pattern.rows[line.place])
  end
  if not changes.is_ready() then
    return
  end
  if mouse.ctrl and mouse.alt and not is_switch and mode ~= "loop" then
    return draw_ramp(line, number, i)
  elseif mouse.alt then
    return delete_steps(line, i)
  elseif mouse.ctrl or mode == "tie" then
    return tie_steps(line, i)
  elseif mode == "loop" then
    return move_loop(line, number, i)
  elseif mode == "on" and in_block then
    panel.commands.toggle_steps()
  elseif is_switch then
    return switch_steps(line, i)
  else
    return drag_value(line, number, i, in_block)
  end
end

-- ---------------- Typing a value ----------------

local SEMITONES = { C = 0, D = 2, E = 4, F = 5, G = 7, A = 9, B = 11 }

-- the value of the mode "note" for "C#3" on step i of a row, nil when the text is no name of a note
local function note_from_name(text, row, i)
  local letter, accidental, octave = text:match("^%s*([A-Ga-g])([#b]?)(%-?%d+)%s*$")
  if not letter then
    return
  end
  local pitch = SEMITONES[letter:upper()] + (tonumber(octave) + 2 - engine.octave_offset()) * 12
  if accidental == "#" then
    pitch = pitch + 1
  elseif accidental == "b" then
    pitch = pitch - 1
  end
  return pitch - row.num - 12 * engine.get(row, i, "oct")
end

-- the value of the mode "rate" for "1/16" or "1/16t"
local function rate_from_name(text)
  local function short(name)
    return name:gsub("/", ""):lower()
  end
  local found
  for place, ticks in ipairs(edit.RATE_SCALE) do
    if short(engine.RATE_NAME[ticks]) == short(text) then
      found = place
    end
  end
  return found
end

local function type_value(line, i)
  local mode, row = line.mode, state.pattern.rows[line.place]
  i = edit.long_step(state.pattern, row, i)
  local typed = false
  changes.type_in("cell", edit.value_text(state.pattern, row, mode, i), function(text)
    -- the click beside it that ends a look: an empty step stays empty
    if not typed then
      return
    end
    local value
    if mode == "rate" then
      value = rate_from_name(text)
    elseif mode == "note" then
      value = note_from_name(text, row, i) or tonumber(text)
    else
      value = panel.widgets.typed_number(text)
    end
    if not value then
      return
    end
    changes.apply(edit.mode_title(row, mode), function(pattern)
      local _, changed = edit.find_row(pattern, row.id)
      if changed then
        edit.set_value(pattern, changed, mode, i, value)
        engine.put(changed, i, "on", true)
      end
    end)
  end, function()
    typed = true
  end)
  -- for grid.draw_typed_value()
  ui.edit.row, ui.edit.step, ui.edit.mode = row.id, i, mode
end

-- ---------------- In every pass ----------------

local function extend_selection(line, i)
  if state.pattern.rows[line.place] then
    state.selection.row2, state.selection.step2 = line.place, i
    state.select_rows_of_block()
  end
end

-- a click or a drag on the grid
function strokes.update()
  local left = layout.left + layout.header_width + 1
  local w = layout.steps_left + layout.steps_width - left
  local h = min(layout.height, #layout.lines * layout.row_height - state.scroll)
  local answer = ui.hit("grid", left, layout.top, w, h)
  if not (answer.press or answer.right or answer.held or answer.double) then
    return
  end
  local number, i = layout.line_at(mouse.y), layout.step_at(mouse.x)
  local line = layout.lines[number]
  local has_value = not edit.IS_SWITCH[line.mode] and line.mode ~= "loop"
  local with_key = mouse.shift or mouse.alt or mouse.ctrl
  if answer.double and has_value and not with_key then
    type_value(line, i)
    strokes.current = nil
  elseif answer.press then
    strokes.current = nil
    strokes.current = start_stroke(number, i)
  elseif answer.right then
    panel.menus.show_step(line, i)
  end
  local stroke = strokes.current
  if answer.held and stroke then
    if stroke.selects then
      extend_selection(layout.lines[number], i)
    elseif stroke.move and state.draft then
      stroke.move(number, i, answer.dy)
    end
  end
  if answer.release and stroke and stroke.stop and state.draft then
    stroke.stop()
  end
end

-- the end of every drag, wherever the mouse is
function strokes.finish()
  if state.draft and (mouse.released or not mouse.held and not mouse.down) then
    changes.finish()
    state.bubble = nil
    local stroke = strokes.current
    strokes.current = nil
    if stroke and stroke.after then
      stroke.after()
    end
  end
  if mouse.released then
    strokes.current, state.carried = nil, nil
  end
end

-- Escape. -> true when there was something to stop
function strokes.cancel()
  if not state.draft then
    return false
  end
  state.draft, strokes.current, mouse.held = nil, nil, nil
  ui.dirty = true
  return true
end
