-- The window of the step sequencer: its buttons, pop-up fields and the small window of the dice.
--
-- Loaded by reapertino_panel_steps.lua, which hands over the table `panel`. As everywhere in our
-- windows a widget is drawn and answers the mouse in the same call, see reapertino_ui.lua.
local panel = ...
local ui, engine, edit = panel.ui, panel.engine, panel.edit
local state, changes, colours = panel.state, panel.changes, panel.colours
local widgets = panel.widgets
local C, px = ui.c, ui.px
local WHITE, BLACK = colours.WHITE, colours.BLACK
local floor, max, min = math.floor, math.max, math.min

-- how strong pictures are: on a button, on one that is switched off, small arrows
local ICON, ICON_OFF, ARROW = 0.92, 0.3, 0.75

-- ---------------- Buttons ----------------

-- One box with one or more buttons beside each other. -> its right edge. button:
--   id           for the mouse, unlike all others in the window
--   icon, text   one of them; arrow: a small picture at the right edge
--   width
--   tip          help text
--   colour       when it is switched on
--   disabled     true: grey, does not answer
--   click()      released on it
--   press(x, y)  goes down on it: for menus, which open at x, y
--   right_click(x, y)
--   hold(answer) called in every pass with the answer of ui.hit()
-- back: colour of the box
function widgets.buttons(x, y, h, buttons, back)
  local count, width = #buttons, 0
  for _, button in ipairs(buttons) do
    width = width + button.width
  end
  ui.box(x, y, width, h, px(4), back or C.sq_btn)
  local left = x
  for i, button in ipairs(buttons) do
    local w = button.width
    local answer = {}
    if not button.disabled then
      answer = ui.hit(button.id, left, y, w, h, button.tip)
    end

    -- only the outer corners are round
    local function fill(colour, alpha)
      if count == 1 then
        ui.box(left, y, w, h, px(4), colour, alpha)
      elseif i == 1 then
        ui.box(left, y, w, h, px(4), colour, alpha, "left")
      elseif i == count then
        ui.box(left, y, w, h, px(4), colour, alpha, "right")
      else
        ui.rect(left, y, w, h, colour, alpha)
      end
    end
    if button.colour then
      fill(button.colour)
    end
    if answer.held and answer.over then
      fill(BLACK, 0.25)
    elseif answer.over then
      fill(WHITE, 0.07)
    end
    if i > 1 and not button.colour and not buttons[i - 1].colour then
      ui.rect(left, y + px(5), 1, h - px(10), C.sq_btn_line)
    end

    local inner = button.arrow and w - px(14) or w
    if button.icon then
      ui.icon(button.icon, left, y, inner, h, button.disabled and ICON_OFF or ICON)
    else
      local ink, alpha = C.sq_text, 1
      if button.disabled then
        ink, alpha = C.sq_dim, 0.6
      end
      ui.text(button.text, left + px(4), y, inner - px(7), h, 11, ink, "c", alpha)
    end
    if button.arrow then
      local alpha = button.disabled and ICON_OFF or ARROW
      ui.icon(button.arrow, left + w - px(16), y, px(12), h, alpha)
    end

    if answer.press or answer.click then
      ui.dirty = true
    end
    if answer.press and button.press then
      button.press(left, y + h)
    elseif answer.click and button.click then
      button.click()
    elseif answer.right and button.right_click then
      button.right_click(left, y + h)
    end
    if button.hold then
      button.hold(answer)
    end
    left = left + w
  end
  return x + width
end

function widgets.button(x, y, h, button, back)
  return widgets.buttons(x, y, h, { button }, back)
end

-- A field with two small arrows that opens a menu. field: {id, x, y, w, h, text or icon, tip,
-- open(x, y), disabled, back = colour}
function widgets.popup_field(field)
  local x, y, w, h = field.x, field.y, field.w, field.h
  local answer = {}
  if not field.disabled then
    answer = ui.hit(field.id, x, y, w, h, field.tip)
  end
  ui.box(x, y, w, h, px(4), field.back or C.sq_btn)
  if answer.over then
    ui.box(x, y, w, h, px(4), WHITE, 0.07)
  end
  if field.icon then
    ui.icon(field.icon, x, y, w - px(12), h, field.disabled and ICON_OFF or ICON)
  else
    local ink = field.disabled and C.sq_dim or C.sq_text
    ui.text(field.text, x + px(8), y, w - px(24), h, 11, ink)
  end
  ui.icon("updown", x + w - px(15), y, px(11), h, field.disabled and ICON_OFF or 0.7)
  if answer.press then
    field.open(x, y + h)
  end
end

-- ---------------- Down and up ----------------

-- A drag of the two buttons: the values where it began, {[id of the row] = {[step] = value}}. Empty
-- when the region cannot be changed
local drag_start = nil

local function begin_drag(mode, rows_of, name)
  drag_start = {}
  if not changes.begin(name) then
    return
  end
  local pattern = state.draft.pattern
  for _, row in ipairs(rows_of(pattern)) do
    if edit.has_mode(row, mode) then
      local values = {}
      for i = engine.first_step(row), engine.last_step(pattern, row) do
        values[i] = edit.get_value(pattern, row, mode, i)
      end
      drag_start[row.id] = values
    end
  end
end

local function drag_values(mode, rows_of, dy)
  local pattern = state.draft.pattern
  for _, row in ipairs(rows_of(pattern)) do
    local values = drag_start[row.id]
    if values then
      -- velocities have many values: more of them for the same way
      local pixels = edit.field_of(row, mode) == "vel" and 2 or 6
      edit.shift_values(pattern, row, values, mode, floor(-dy / px(pixels) + 0.5))
      state.bubble = nil
    end
  end
end

-- "Down" and "up" beside each other: a click is one step, a drag up or down many. mode: edit mode;
-- rows_of(pattern) -> the rows to change; name: of the undo step
function widgets.down_up(id, x, y, w, h, mode, rows_of, name, back)
  local is_switch = edit.IS_SWITCH[mode]
  local can_drag = not is_switch and mode ~= "loop"
  local function hold(by)
    return function(answer)
      if answer.press then
        drag_start = nil
      end
      if answer.held and answer.moved and can_drag then
        if not state.draft and not drag_start then
          begin_drag(mode, rows_of, name)
        end
        if state.draft then
          drag_values(mode, rows_of, answer.dy)
        end
      elseif answer.click then
        changes.apply(name, function(pattern)
          for _, row in ipairs(rows_of(pattern)) do
            edit.nudge_row(pattern, row, mode, by)
          end
        end)
      end
    end
  end
  local down_tip, up_tip = "Lower the values. Drag for more", "Raise the values. Drag for more"
  if is_switch then
    down_tip = "Off for all steps"
    up_tip = mode == "on" and "All steps on" or "On for all steps"
  end
  local half = w // 2
  widgets.buttons(x, y, h, {
    { id = id .. "-", icon = "sq_down", width = half, hold = hold(-1), tip = down_tip },
    { id = id .. "+", icon = "sq_up", width = w - half, hold = hold(1), tip = up_tip },
  }, back)
end

-- ---------------- Dice ----------------

local dice_drag_start = nil

-- the lowest and highest value that the dice of a mode may be set to
local function dice_limits(mode)
  if mode == "rate" then
    return 1, #edit.RATE_SCALE
  elseif mode == "note" then
    return -24, 24
  end
  local field = engine.FIELD[mode]
  return field and field.low or 0, field and field.high or 127
end

-- a number that is dragged up or down. key: its field in the settings of the dice
local function dice_number(dice, key, x, y, w, h, low, high, text)
  ui.box(x, y, w, h, px(4), C.sq_field)
  local answer = ui.hit("dice_" .. key, x, y, w, h, "Drag up or down")
  if answer.press then
    dice_drag_start = dice[key]
  end
  if answer.held and dice_drag_start then
    local by = floor(-answer.dy * (high - low) / px(120) + 0.5)
    dice[key] = max(low, min(high, dice_drag_start + by))
    ui.dirty = true
  end
  ui.text(text(dice[key]), x, y, w, h, 11, C.sq_text, "c")
end

local function percent(value)
  return value .. "%"
end

-- The small window in which the dice of an edit mode are set. roll(): its button
function widgets.dice_popup(mode, x, y, roll)
  local is_switch = edit.IS_SWITCH[mode]
  local dice = edit.dice[mode]
  local function draw(left, top, w, h)
    local line, next_line = px(20), px(26)
    local field_x, field_w = left + px(100), px(124)
    local function label(text, label_y)
      ui.text(text, left + px(12), label_y, px(82), line, 11, C.sq_dim, "r")
    end
    local title = "Randomize " .. edit.MODE[mode].title
    ui.text(title, left + px(12), top + px(8), w - px(24), line, 12, C.sq_text)
    local line_y = top + px(34)
    if is_switch then
      label("Probability", line_y)
      dice_number(dice, "chance", field_x, line_y, field_w, line, 0, 100, percent)
    else
      label("Mode", line_y)
      local half = field_w // 2
      local function choice(how, text, width)
        return {
          id = "dice_how_" .. how,
          text = text,
          width = width,
          colour = colours.when(dice.how == how, C.sq_blue),
          click = function()
            dice.how = how
          end,
        }
      end
      widgets.buttons(field_x, line_y, line, {
        choice("range", "Range", half),
        choice("near", "Offset", field_w - half),
      })
      line_y = line_y + next_line
      if dice.how == "near" then
        label("Offset", line_y)
        dice_number(dice, "near", field_x, line_y, field_w, line, 1, 100, percent)
      else
        local function text(value)
          if mode == "rate" then
            return engine.RATE_NAME[edit.RATE_SCALE[value]]
          end
          return tostring(value)
        end
        local low, high = dice_limits(mode)
        local width = (field_w - px(6)) // 2
        local second_x = field_x + width + px(6)
        label("Range", line_y)
        dice_number(dice, "low", field_x, line_y, width, line, low, high, text)
        dice_number(dice, "high", second_x, line_y, width, line, low, high, text)
      end
    end
    widgets.button(left + w - px(92), top + h - px(28), line, {
      id = "dice_roll",
      text = "Randomize",
      width = px(80),
      colour = C.sq_blue,
      click = roll,
    })
  end
  ui.popup(x, y, px(236), px(is_switch and 92 or 122), draw)
end

-- ---------------- Typing ----------------

-- a number as a person types it: "50 %", "1,5"
function widgets.typed_number(text)
  return tonumber((text:gsub("%%", ""):gsub(",", ".")))
end

-- a frame inside of a box
function widgets.outline(x, y, w, h, colour, line)
  ui.rect(x, y, w, line, colour)
  ui.rect(x, y + h - line, w, line, colour)
  ui.rect(x, y + line, line, h - 2 * line, colour)
  ui.rect(x + w - line, y + line, line, h - 2 * line, colour)
end
