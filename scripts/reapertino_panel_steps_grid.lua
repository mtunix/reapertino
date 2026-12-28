-- The window of the step sequencer: drawing the steps. What the mouse does on them is in
-- reapertino_panel_steps_strokes.lua.
--
-- Loaded by reapertino_panel_steps.lua, which hands over the table `panel`. Every step is drawn in
-- the colours of its row (reapertino_panel_steps_colours.lua): the full colour when it is on, a dark
-- one when it is off. In the lines of values it is filled up to the height of the value.
local panel = ...
local ui, engine, edit = panel.ui, panel.engine, panel.edit
local state, settings, colours = panel.state, panel.settings, panel.colours
local layout, widgets, grid = panel.layout, panel.widgets, panel.grid
local C, px = ui.c, ui.px
local BLACK, WHITE, mix = colours.BLACK, colours.WHITE, colours.mix
local floor, max, min = math.floor, math.max, math.min

local SELECTION = { 244, 244, 244 } -- the frame around selected steps

grid.sounding = {} -- [id of a row] = {first, last} step that sounds now

-- ---------------- One step ----------------

-- the colours of a step. -> fill, above the line of the value, the line, numbers
local function step_colours(row, shades, on, skipped, sounds)
  local fill, above, line, number = shades.off, shades.off, shades.off_line, shades.off_number
  if on then
    fill, above, line, number = shades.on, shades.on_above, shades.on_line, WHITE
  end
  if layout.silent[row.id] then
    fill, above, line =
      mix(fill, C.sq_out, 0.55), mix(above, C.sq_out, 0.55), mix(line, C.sq_out, 0.5)
  end
  if sounds then
    local light = on and 0.22 or 0.05
    fill, above = mix(fill, WHITE, light), mix(above, WHITE, light)
  end
  if skipped then
    fill, above, line =
      mix(fill, C.sq_out, 0.75), mix(above, C.sq_out, 0.75), mix(line, C.sq_out, 0.6)
  end
  return fill, above, line, number
end

-- the signs of tied steps from first to last
local function draw_ties(pattern, first, last, x, y, w, h, on)
  for i = first, last - 1 do
    ui.icon("sq_tied", layout.left_of(i + 1) - px(6), y, px(12), h, on and 0.75 or 0.3)
  end
  if last < pattern.len and w >= px(14) then
    ui.icon("sq_tie", x + w - px(9), y, px(7), h, on and 0.55 or 0.2)
  end
end

-- early or late: only a line, in the middle when the step is on time
local function draw_offset(share, x, y, w, h, radius, fill, line)
  local thickness = max(1, px(2))
  ui.box(x, y, w, h, radius, fill)
  local line_y = y + floor((h - thickness) * (1 - share) + 0.5)
  line_y = max(y + 1, min(y + h - thickness - 1, line_y))
  ui.rect(x + 1, line_y, w - 2, thickness, line)
end

-- a box in the middle whose area is the chance
local function draw_chance(percent, x, y, w, h, radius, fill, above)
  ui.box(x, y, w, h, radius, above)
  if percent >= 100 then
    ui.box(x, y, w, h, radius, fill)
  elseif percent > 0 then
    local side = (percent / 100) ^ 0.5
    -- as even or odd as the step, so that it is in the middle
    local box_w = floor(w * side / 2) * 2 - w % 2
    local box_h = floor(h * side / 2) * 2 - h % 2
    ui.rect(x + (w - box_w) // 2, y + (h - box_h) // 2, max(1, box_w), max(1, box_h), fill)
  end
end

-- a step that plays several times is divided; once: three short strokes in the middle
local function draw_repeats(count, x, y, w, h, line)
  if count > 1 and w >= 2 * count then
    for n = 1, count - 1 do
      ui.rect(x + floor(w * n / count), y, max(1, px(1)), h, BLACK, 0.75)
    end
  elseif count == 1 and w >= px(14) then
    local left = x + w // 2 - max(1, px(1)) // 2
    for n = -1, 1 do
      ui.rect(left, y + h // 2 + n * px(6) - px(2), max(1, px(1.5)), px(4), line)
    end
  end
end

-- filled up to the value. repeats: how often the step plays, shown as stripes below its velocity
local function draw_bar(mode, share, repeats, x, y, w, h, radius, fill, above, line)
  local thickness = max(1, px(2))
  ui.box(x, y, w, h, radius, above)
  local bar = max(thickness, floor((h - 1) * share + 0.5))
  if bar >= h - radius then
    ui.box(x, y, w, h, radius, fill)
  else
    ui.box(x, y + h - bar, w, bar, radius, fill, 1, "bottom")
  end
  if repeats > 1 and w >= 3 * repeats and bar > thickness + px(2) then
    for n = 1, repeats - 1 do
      local left = x + floor(w * n / repeats)
      ui.rect(left, y + h - bar + thickness, max(1, px(1)), bar - thickness - 1, BLACK, 0.3)
    end
  end
  if mode ~= "rep" then
    ui.rect(x + 1, max(y + 1, y + h - bar), w - 2, thickness, line)
  end
end

local function shows_numbers(row)
  return settings.values == "all"
    or settings.values == "row" and state.selected_rows[row.id]
    or state.bubble and state.bubble.row == row.id
end

-- the value as text, smaller and without its unit when the step is narrow
local function draw_number(pattern, row, mode, i, x, y, w, h, ink)
  local text = edit.value_text(pattern, row, mode, i)
  local size, left = 10, px(4)
  local with_unit = text .. edit.value_unit(mode)
  if ui.width(with_unit, size) <= w - px(6) then
    text = with_unit
  end
  if ui.width(text, size) > w - px(4) then
    size, left = 8, px(2)
  end
  if ui.width(text, size) <= w - px(2) then
    local text_h = px(14)
    local text_y = y + h - text_h - px(1)
    if h < px(30) then
      text_y = y + (h - text_h) // 2
    end
    ui.text(text, x + left, text_y, w, text_h, size, ink)
  end
end

local function draw_value(pattern, row, mode, i, x, y, w, h, radius, shades, on, skipped, sounds)
  local fill, above, line, number = step_colours(row, shades, on, skipped, sounds)
  local value = edit.get_value(pattern, row, mode, i)
  local low, high = edit.value_range(row, mode)
  local share = 0
  if low ~= high then
    share = max(0, min(1, (value - low) / (high - low)))
  end
  local bar = on and fill or shades.off_below
  if mode == "off" then
    draw_offset(share, x, y, w, h, radius, fill, line)
  elseif mode == "chance" then
    if value >= 100 then
      bar = fill
    end
    draw_chance(value, x, y, w, h, radius, bar, above)
  elseif mode == "rep" then
    draw_bar(mode, value == 1 and 1 or share, 1, x, y, w, h, radius, bar, above, line)
    draw_repeats(value, x, y, w, h, line)
  else
    local repeats = 1
    if mode == "vel" and row.kind == "note" then
      repeats = edit.get_value(pattern, row, "rep", i)
    end
    draw_bar(mode, share, repeats, x, y, w, h, radius, bar, above, line)
  end
  if shows_numbers(row) and w >= px(20) and h >= px(18) then
    draw_number(pattern, row, mode, i, x, y, w, h, number)
  end
end

-- One step, or a long one from first to last. outside: it is not in the loop of its row
local function draw_step(pattern, row, mode, first, last, x, y, w, h, shades, outside)
  local step = row.steps[first]
  local on, skipped = step and step.on, step and step.skip
  local radius = px(w < px(24) and 2 or 3)
  ui.box(x, y, w, h, radius, BLACK, colours.STEP_EDGE)
  x, y, w, h = x + 1, y + 1, w - 2, h - 2
  if outside then
    ui.box(x, y, w, h, radius, on and mix(C.sq_out, shades.on, 0.28) or C.sq_out)
    return
  end
  local sounding = grid.sounding[row.id]
  local sounds = sounding and sounding[1] <= last and sounding[2] >= first
  if edit.IS_SWITCH[mode] or mode == "loop" then
    local fill = step_colours(row, shades, on, skipped, sounds)
    ui.box(x, y, w, h, radius, fill)
    if mode == "tie" then
      draw_ties(pattern, first, last, x, y, w, h, on)
    elseif mode == "skip" and skipped then
      ui.icon("b_close", x, y, w, h, 0.7)
    end
  else
    draw_value(pattern, row, mode, first, x, y, w, h, radius, shades, on, skipped, sounds)
  end
  if sounds then
    local frame = on and shades.frame or mix(C.sq_out, shades.frame, 0.7)
    local line = max(1, px(2))
    ui.rect(x, y, w, line, frame)
    ui.rect(x, y + h - line, w, line, frame)
    ui.rect(x, y, line, h, frame)
    ui.rect(x + w - line, y, line, h, frame)
  end
end

-- ---------------- One line ----------------

-- Calls action(i, first, last, x, w) for the steps from..to of the page, a long step once: i is the
-- first step of it that was found, first and last its own ends, also on another page; x and w what
-- is seen of it
local function each_step(pattern, row, from, to, action)
  local page_first, page_last = layout.steps_before + 1, layout.last_step(pattern)
  local i = max(from, page_first)
  while i <= to do
    local first, last = edit.long_step(pattern, row, i)
    local shown_first, shown_last = max(first, page_first), min(last, page_last)
    local x, w = layout.left_of(shown_first), layout.width_of(shown_first, shown_last)
    action(i, first, last, x, w)
    i = last + 1
  end
end

-- a frame around the loop of the row, open where it goes on on another page
local function draw_loop(first, last, last_shown, y, h, colour)
  local from, to = max(first, layout.steps_before + 1), min(last, last_shown)
  local x, w = layout.left_of(from), layout.width_of(from, to)
  local line = max(1, px(2))
  ui.rect(x - line, y - line, w + 2 * line, line, colour)
  ui.rect(x - line, y + h, w + 2 * line, line, colour)
  if from == first then
    ui.rect(x - px(3), y - line, px(3), h + 2 * line, colour)
  end
  if to == last then
    ui.rect(x + w, y - line, px(3), h + 2 * line, colour)
  end
end

function grid.draw_line(pattern, line, y)
  local row, h = pattern.rows[line.place], layout.row_height
  local shades = colours.shades(row)
  local left = layout.left + layout.header_width
  ui.rect(left, y, ui.w - left, h, state.selected_rows[row.id] and C.sq_grid_on or C.sq_grid)
  ui.rect(left, y, 1, h, BLACK, 0.6)

  local step_y, step_h = y + px(2), h - px(4)
  if h >= px(36) then
    step_y, step_h = y + px(3), h - px(7)
  end
  local last_shown = layout.last_step(pattern)
  local loop_first, loop_last = engine.first_step(row), engine.last_step(pattern, row)
  each_step(pattern, row, 1, last_shown, function(i, first, last, x, w)
    local outside = i < loop_first or i > loop_last
    draw_step(pattern, row, line.mode, first, last, x, step_y, w, step_h, shades, outside)
  end)
  ui.rect(left, y + h - 1, ui.w - left, 1, BLACK, 0.35)

  if line.mode == "loop" and loop_last > layout.steps_before and loop_first <= last_shown then
    draw_loop(loop_first, loop_last, last_shown, step_y, step_h, shades.on_line)
  end
  if state.selection and not line.sub then
    local first_row, last_row, first, last = state.selected_block()
    if line.place >= first_row and line.place <= last_row then
      each_step(pattern, row, first, min(last, last_shown), function(_, _, _, x, w)
        widgets.outline(x, step_y, w, step_h, SELECTION, max(1, px(1)))
      end)
    end
  end
end

-- ---------------- Over the lines ----------------

-- the field in which the value of a step is typed after a double-click
function grid.draw_typed_value(pattern)
  local typed = ui.edit
  if not typed or typed.id ~= "cell" then
    return
  end
  local place = edit.find_row(pattern, typed.row)
  for number, line in ipairs(layout.lines) do
    if
      line.place == place
      and line.mode == typed.mode
      and typed.step > layout.steps_before
      and typed.step <= layout.steps_before + layout.steps_shown
    then
      local w, h = max(px(40), layout.width_of(typed.step, typed.step)), px(20)
      local x = min(layout.left_of(typed.step), ui.w - w - px(8))
      local y = layout.y_of_line(number) + (layout.row_height - h) // 2
      ui.box(x, y, w, h, px(4), C.sq_field)
      widgets.outline(x, y, w, h, C.sq_blue, 1)
      ui.typing("cell", x + px(4), y, w - px(8), h, 11, C.sq_text, "c")
      return
    end
  end
end

-- the line that shows where a row goes that is moved with the mouse
function grid.draw_carried_row()
  local carried = state.carried
  if not carried or carried.to == carried.from then
    return
  end
  local first, last = 0, 0 -- lines of the row it is over
  for number, line in ipairs(layout.lines) do
    if line.place == carried.to then
      if not line.sub then
        first = number
      end
      last = number
    end
  end
  local y = layout.y_of_line(carried.to > carried.from and last + 1 or first)
  ui.rect(layout.left, y - px(1), ui.w - layout.left, max(2, px(2)), C.accent)
end

-- the value above the step that is dragged; below it when there is no room
function grid.draw_bubble()
  local bubble = state.bubble
  if not bubble then
    return
  end
  local y = layout.y_of_line(bubble.line)
  local w, h = max(px(40), ui.width(bubble.text, 13) + px(16)), px(26)
  local middle = layout.left_of(bubble.step) + layout.width_of(bubble.step, bubble.step) // 2
  local bubble_x = max(layout.left + px(2), min(ui.w - w - px(2), middle - w // 2))
  local bubble_y = y - px(28)
  if bubble_y < px(38) then
    bubble_y = y + layout.row_height + px(4)
  end
  ui.box(bubble_x - 1, bubble_y - 1, w + 2, h + 2, px(6), { 120, 120, 120 })
  ui.box(bubble_x, bubble_y, w, h, px(5), { 24, 24, 26 })
  ui.text(bubble.text, bubble_x, bubble_y, w, h, 13, WHITE, "c")
end

local drag_start = 0 -- where the scroll bar was when the mouse went down on it

function grid.scroll_bar()
  if layout.overflow == 0 then
    return
  end
  local h = layout.height - px(6)
  local thumb = max(px(24), h * layout.height // (layout.height + layout.overflow))
  local y = layout.top + px(3) + floor((h - thumb) * state.scroll / layout.overflow)
  local x = ui.w - px(9)
  local answer = ui.hit("bar", x, layout.top, px(9), layout.height)
  if answer.press then
    drag_start = state.scroll
  end
  if answer.held then
    local by = answer.dy * layout.overflow / max(1, h - thumb)
    state.scroll = floor(max(0, min(layout.overflow, drag_start + by)) + 0.5)
  end
  ui.box(x + px(1), y, px(6), thumb, px(3), answer.over and C.b_mark or C.b_thumb)
end
