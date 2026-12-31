-- The fields of a dialog: names, menus, choices, sliders, a line of text and the buttons below. Used
-- by the windows Replace or Double Drum Track and Convert to New Sampler Track.
--
--   local dialog = dofile(HERE .. "reapertino_dialog.lua")(ui, {
--     width = 400, height = 300,        before scaling
--     field_x = 118,                    where the fields begin, their names end before it
--     title = "...", command = "DRUM_REPLACE", ok = function, restore = function,
--   })
-- In each drawing: dialog.begin(), the fields in the order of Tab, dialog.finish(can_press_ok).
-- dialog.key is the key function for ui.run.
--
-- Keys: Enter: OK, Escape: Cancel, Tab and Shift+Tab walk through the fields, arrows change the
-- one with the blue ring, Space presses it.
local r = reaper

return function(ui, settings)
  local dialog = {}
  local colors, mouse, KEY, px = ui.c, ui.mouse, ui.KEY, ui.px
  local floor, max, min = math.floor, math.max, math.min
  local DARK = ui.look.variant == "dark13"
  local WHITE = { 255, 255, 255 }
  local KEY_TAB, KEY_SPACE = 9, 32

  -- before scaling
  local MARGIN, LABEL_GAP = 16, 8
  local FIELD_HEIGHT, TEXT_SIZE = 24, 12
  local MARK_SIZE, MARK_GAP = 14, 7 -- the circles of the choices, and from there to their text
  local VALUE_WIDTH = 58 -- the number behind a slider
  local BUTTON_WIDTH = 76

  dialog.MARGIN = MARGIN

  -- the corner of the content in the window
  local origin_x, origin_y = 0, 0
  -- the field with the blue ring
  local focus
  -- the first time the whole text of a line is marked: the next letter replaces it
  local was_typed = {} -- {[id] = true}
  -- The fields in the order of Tab, and what the keys do with each: press() for Space,
  -- turn(distance) for the arrows. Made anew with each drawing
  local fields, press_field, turn_field = {}, {}, {}

  function dialog.x(x)
    return origin_x + px(x)
  end

  function dialog.y(y)
    return origin_y + px(y)
  end

  -- up: what the arrow up means for turn, 1 for numbers, -1 for lists that go down
  local function add_field(id, press, turn, up)
    fields[#fields + 1] = id
    press_field[id] = press
    turn_field[id] = turn and { turn = turn, up = up }
    focus = focus or id
  end

  local function draw_ring(id, x, y, w, h, radius)
    if focus == id then
      local d = max(2, px(2))
      ui.box(x - d, y - d, w + 2 * d, h + 2 * d, radius + d, colors.nt_ring)
    end
  end

  -- the colour of a button under the mouse. hit: see ui.hit
  local function face(color, hit)
    if not hit.over then
      return color
    end
    local change = hit.held and -10 or 9
    return {
      max(0, min(255, color[1] + change)),
      max(0, min(255, color[2] + change)),
      max(0, min(255, color[3] + change)),
    }
  end

  local function draw_label(text, y)
    local w = px(settings.field_x - LABEL_GAP)
    ui.text(text, dialog.x(0), dialog.y(y), w, px(FIELD_HEIGHT), TEXT_SIZE, colors.nt_text, "r")
  end

  local function field_width()
    return px(settings.width - settings.field_x - MARGIN)
  end

  -- ---------------- Fields ----------------
  -- y: where the row begins, before scaling

  function dialog.note(text, y, color)
    local x, w = dialog.x(settings.field_x), field_width()
    ui.text(text, x, dialog.y(y), w, px(FIELD_HEIGHT), TEXT_SIZE, color or colors.nt_text)
  end

  -- A button that shows its value and opens a menu. field: {id, label, y, tip, x and width where it
  -- is not as wide as the others}. choices: {{value, text}, ...}. An entry with sub has choices of
  -- its own in a menu inside. choose(value)
  function dialog.popup(field, choices, value, choose)
    local x = dialog.x(field.x or settings.field_x)
    local w = field.width and px(field.width) or field_width()
    local y, h, radius = dialog.y(field.y), px(FIELD_HEIGHT), px(DARK and 12 or 6)
    if field.label then
      draw_label(field.label, field.y)
    end

    -- all values in one row, for the arrows
    local values, texts, chosen = {}, {}, 1
    local function menu_of(list)
      local menu = {}
      for i, choice in ipairs(list) do
        if choice.sub then
          menu[i] = { choice[2], sub = menu_of(choice.sub) }
        else
          values[#values + 1], texts[#texts + 1] = choice[1], choice[2]
          if choice[1] == value then
            chosen = #values
          end
          menu[i] = {
            choice[2],
            function()
              choose(choice[1])
              ui.dirty = true
            end,
            on = choice[1] == value,
          }
        end
      end
      return menu
    end
    local menu = menu_of(choices)
    local function open()
      ui.menu(menu, x, y + h)
    end
    local function turn(distance)
      choose(values[max(1, min(#values, chosen + distance))])
      ui.dirty = true
    end
    add_field(field.id, open, turn, -1)

    draw_ring(field.id, x, y, w, h, radius)
    local hit = ui.hit(field.id, x, y, w, h, field.tip)
    ui.box(x, y, w, h, radius, face(colors.nt_popup, hit))
    ui.text(texts[chosen] or "", x + px(12), y, w - px(40), h, TEXT_SIZE, colors.nt_text)
    local icon_width = ui.size("updown")
    ui.icon("updown", x + w - px(11) - icon_width, y, icon_width, h, 0.95)
    if hit.press then
      focus = field.id
      mouse.held = nil
      open()
    end
  end

  -- Circles in a row, one is chosen. choices: {{value, text, tip}, ...}
  function dialog.radios(field, choices, value, choose)
    draw_label(field.label, field.y)
    local chosen = 1
    for i, choice in ipairs(choices) do
      if choice[1] == value then
        chosen = i
      end
    end
    local function set(i)
      choose(choices[i][1])
      ui.dirty = true
    end
    add_field(field.id, function()
      set(chosen % #choices + 1)
    end, function(distance)
      set(max(1, min(#choices, chosen + distance)))
    end, -1)

    local x, y, h = dialog.x(settings.field_x), dialog.y(field.y), px(FIELD_HEIGHT)
    local size = px(MARK_SIZE)
    local circle_y = y + (h - size) // 2
    for i, choice in ipairs(choices) do
      local text, tip = choice[2], choice[3]
      local w = size + px(MARK_GAP) + ui.width(text, TEXT_SIZE)
      if i == chosen then
        draw_ring(field.id, x, circle_y, size, size, size // 2)
      end
      local hit = ui.hit(field.id .. i, x, y, w, h, tip)
      local color = i == chosen and colors.nt_accent or colors.nt_check
      ui.box(x, circle_y, size, size, size // 2, face(color, hit))
      if i == chosen then
        -- an even number of pixels must be left around the dot
        local dot = px(6)
        dot = dot + (size - dot) % 2
        local edge = (size - dot) // 2
        ui.box(x + edge, circle_y + edge, dot, dot, dot // 2, WHITE)
      end
      ui.text(text, x + size + px(MARK_GAP), y, w, h, TEXT_SIZE, colors.nt_text)
      if hit.click then
        focus = field.id
        set(i)
      end
      x = x + w + px(18)
    end
  end

  -- limits: {low, high, step, normal}. show(value) -> the text behind it. A double click gives the
  -- normal value
  function dialog.slider(field, limits, value, show, choose)
    draw_label(field.label, field.y)
    local x, y, h = dialog.x(settings.field_x), dialog.y(field.y), px(FIELD_HEIGHT)
    local w = field_width() - px(VALUE_WIDTH)
    local function set(new)
      new = floor(new / limits.step + 0.5) * limits.step
      new = max(limits.low, min(limits.high, new))
      if new ~= value then
        choose(new)
        ui.dirty = true
      end
    end
    local function turn(distance)
      set(value + distance * limits.step)
    end
    add_field(field.id, function() end, turn, 1)

    local knob, line = px(14), max(2, px(4))
    local line_y = y + (h - line) // 2
    local range = limits.high - limits.low
    local knob_x = x + floor((w - knob) * (value - limits.low) / range + 0.5)
    local knob_y = y + (h - knob) // 2
    local hit = ui.hit(field.id, x, y, w, h, field.tip)
    ui.box(x, line_y, w, line, line // 2, colors.nt_check)
    ui.box(x, line_y, knob_x - x + knob // 2, line, line // 2, colors.nt_accent)
    draw_ring(field.id, knob_x, knob_y, knob, knob, knob // 2)
    ui.box(knob_x, knob_y, knob, knob, knob // 2, face(DARK and colors.nt_text or WHITE, hit))
    ui.text(show(value), x + w, y, px(VALUE_WIDTH), h, TEXT_SIZE, colors.nt_text, "r")
    if hit.press then
      focus = field.id
    end
    if hit.double then
      set(limits.normal)
    elseif hit.held and (hit.press or hit.moved) then
      set(limits.low + range * (mouse.x - x - knob / 2) / max(1, w - knob))
    elseif hit.wheel and hit.wheel ~= 0 then
      turn(hit.wheel > 0 and 1 or -1)
    end
  end

  -- A line for a text. It is typed in as long as it has the ring. choose(text): with each letter
  function dialog.text(field, value, choose)
    draw_label(field.label, field.y)
    local x, y, w, h =
      dialog.x(settings.field_x), dialog.y(field.y), field_width(), px(FIELD_HEIGHT)
    local radius = px(6)
    add_field(field.id, function() end)
    local function type_it(mark_all)
      ui.type(field.id, value, choose, choose)
      ui.edit.all = mark_all and value ~= ""
      ui.edit.keys = function(char)
        if char == KEY.enter or char == KEY.escape or char == KEY_TAB then
          return dialog.key(char)
        end
      end
    end
    if focus == field.id then
      draw_ring(field.id, x, y, w, h, radius)
      if not ui.edit and (ui.focused or not was_typed[field.id]) then
        type_it(not was_typed[field.id])
        was_typed[field.id] = true
      end
    else
      ui.box(x - 1, y - 1, w + 2, h + 2, radius + 1, colors.nt_check)
    end
    ui.box(x, y, w, h, radius, colors.nt_field)
    local hit = ui.hit(field.id, x, y, w, h, field.tip)
    if hit.press and focus ~= field.id then
      focus = field.id
      type_it(false)
    elseif hit.double and ui.edit then
      ui.edit.all = value ~= ""
    end
    local text_x, text_w = x + px(8), w - px(16)
    if not ui.typing(field.id, text_x, y, text_w, h, TEXT_SIZE, colors.nt_text) then
      ui.text(value, text_x, y, text_w, h, TEXT_SIZE, colors.nt_text)
    end
  end

  -- style: {color, text_color}. x, w in pixels
  local function draw_button(id, text, x, w, style, is_live, press)
    local y, h, radius = dialog.y(settings.height - 40), px(FIELD_HEIGHT), px(6)
    local hit = {}
    if is_live then
      add_field(id, press)
      hit = ui.hit(id, x, y, w, h)
    end
    draw_ring(id, x, y, w, h, radius)
    ui.box(x, y, w, h, radius, face(style.color, hit))
    ui.text(text, x, y, w, h, TEXT_SIZE, style.text_color, "c")
    if hit.click then
      press()
    end
  end

  -- ---------------- Notes ----------------

  local NOTE_NAMES = { "C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B" }

  -- middle C (60) is C3, as ReaPertino sets it with REAPER's octave offset
  local octave_shift = floor(tonumber((select(2, r.get_config_var_string("midioctoffs")))) or 0) - 2

  function dialog.note_name(note)
    return NOTE_NAMES[note % 12 + 1] .. (note // 12 + octave_shift)
  end

  -- all notes as choices for dialog.popup, with a menu inside for each octave
  function dialog.octaves()
    local octaves = {}
    for first = 0, 127, 12 do
      local last = min(127, first + 11)
      local notes = {}
      for note = first, last do
        notes[#notes + 1] = { note, dialog.note_name(note) }
      end
      local text = dialog.note_name(first) .. " – " .. dialog.note_name(last)
      octaves[#octaves + 1] = { nil, text, sub = notes }
    end
    return octaves
  end

  -- ---------------- Around the fields ----------------

  function dialog.begin()
    origin_x = max(0, (ui.w - px(settings.width)) // 2)
    origin_y = max(0, (ui.h - px(settings.height)) // 2)
    fields, press_field, turn_field = {}, {}, {}
    ui.rect(0, 0, ui.w, ui.h, colors.nt_back)
    local w, h = px(settings.width), px(30)
    ui.bold(settings.title, origin_x, dialog.y(4), w, h, 13, colors.nt_text, "c")
    if ui.said() then
      -- a message lies over the fields: it gets the mouse first
      ui.note_hit(dialog.y(settings.height - 46))
    end
  end

  local can_press_ok = false

  local function press_ok()
    if can_press_ok then
      ui.finish(true)
      ui.say()
      settings.ok()
    end
  end

  function dialog.finish(is_ready)
    can_press_ok = is_ready
    local plain = { color = colors.nt_button, text_color = colors.nt_text }
    local main = { color = colors.nt_button, text_color = colors.nt_off }
    if is_ready then
      main = { color = colors.nt_accent, text_color = WHITE }
    end
    local w, right = px(BUTTON_WIDTH), dialog.x(settings.width - MARGIN)
    draw_button("restore", "Restore Defaults", dialog.x(MARGIN), px(124), plain, true, function()
      ui.edit = nil
      settings.restore()
      ui.dirty = true
    end)
    draw_button("cancel", "Cancel", right - 2 * w - px(8), w, plain, true, ui.close)
    draw_button("ok", "OK", right - w, w, main, is_ready, press_ok)
    ui.note_draw()

    local d, edge = max(1, px(1)), colors.nt_tile_edge
    ui.rect(0, 0, ui.w, d, edge)
    ui.rect(0, ui.h - d, ui.w, d, edge)
    ui.rect(0, 0, d, ui.h, edge)
    ui.rect(ui.w - d, 0, d, ui.h, edge)

    if not press_field[focus] then
      focus = fields[1] -- the field with the ring has gone
    end
  end

  -- Tab: distance 1 or -1
  local function walk(distance)
    ui.finish(true)
    local at = 1
    for i, id in ipairs(fields) do
      if id == focus then
        at = i
      end
    end
    focus = fields[(at - 1 + distance) % #fields + 1]
    ui.dirty = true
  end

  function dialog.key(char)
    local SHIFT = 8 -- a bit of gfx.mouse_cap
    local turn = turn_field[focus]
    if char == KEY.escape and ui.said() then
      ui.say()
    elseif char == KEY.escape or ui.own_key(char, settings.command) then
      ui.close()
    elseif char == KEY.enter then
      -- on Cancel and Restore Defaults it presses what has the ring
      if focus == "cancel" or focus == "restore" then
        press_field[focus]()
      else
        press_ok()
      end
    elseif char == KEY_TAB then
      walk(floor(gfx.mouse_cap) & SHIFT ~= 0 and -1 or 1)
    elseif char == KEY_SPACE then
      if press_field[focus] then
        press_field[focus]()
      end
    elseif turn and (char == KEY.left or char == KEY.right) then
      turn.turn(char == KEY.left and -1 or 1)
    elseif turn and (char == KEY.up or char == KEY.down) then
      turn.turn(char == KEY.up and turn.up or -turn.up)
    end
    return true
  end

  return dialog
end
