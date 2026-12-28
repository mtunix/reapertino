-- The window of the step sequencer: the inspector. Three pages with all settings of the pattern, of
-- the selected rows and of the selected steps.
--
-- Loaded by reapertino_panel_steps.lua, which hands over the table `panel`. A page is a list of
-- fields below each other, each one a call of field_popup(), field_check(), field_number() ...: it
-- draws the field, answers the mouse and moves form.y to the next line.
local panel = ...
local ui, engine, edit = panel.ui, panel.engine, panel.edit
local state, settings, changes = panel.state, panel.settings, panel.changes
local colours, layout, widgets = panel.colours, panel.layout, panel.widgets
local commands, menus, inspector = panel.commands, panel.menus, panel.inspector
local C, px, mouse = ui.c, ui.px, ui.mouse
local floor, max, min = math.floor, math.max, math.min

local LINE = 26 -- from one field to the next
local FIELD_H = 20
local LABEL_W = 92
local HEAD_H = 38 -- the tabs
local EIGHTH, SIXTEENTH = 480, 240 -- the grid of the swing, in ticks

-- where the next field goes: x, y of its line, w of the line, label_w, field_x, field_w
local form = {}

-- ---------------- Fields ----------------

local function next_line()
  form.y = form.y + px(LINE)
end

local function label(text, disabled)
  local ink = disabled and C.sq_dim or C.sq_text
  ui.text(text, form.x, form.y, form.label_w, px(FIELD_H), 11, ink, "r")
end

-- open(x, y) shows its menu
local function field_popup(id, title, text, open)
  label(title)
  widgets.popup_field({
    id = "i_" .. id,
    x = form.field_x,
    y = form.y,
    w = form.field_w,
    h = px(FIELD_H),
    text = text,
    back = C.sq_side_box,
    open = open,
  })
  next_line()
end

-- set(on)
local function field_check(id, title, on, set, disabled)
  label(title, disabled)
  local size = px(14)
  local x, y = form.field_x, form.y + px(3)
  local answer = {}
  if not disabled then
    answer = ui.hit("i_" .. id, x - px(2), form.y, form.field_w, px(FIELD_H))
  end
  ui.box(x, y, size, size, px(3), on and C.sq_blue or C.sq_side_box)
  if on then
    ui.icon("check", x, y, size, size)
  end
  if answer.over then
    ui.box(x, y, size, size, px(3), colours.WHITE, 0.1)
  end
  if answer.click then
    set(not on)
  end
  next_line()
end

local drag_start = nil -- the value where a drag of a number began
local drag_refused = false -- the region cannot be changed: said once, not in every pass

-- field: see field_number()
local function drag_number(field, down)
  if not state.draft and not drag_refused and not changes.begin(field.undo_name) then
    drag_refused = true
  end
  if state.draft then
    local span = field.high - field.low
    local by = floor(-down * max(1, span / 90) / px(1.5) + 0.5)
    local value = max(field.low, min(field.high, drag_start + by))
    field.set(changes.restart_draft(), value)
  end
end

local function type_number(field)
  changes.type_in("i_" .. field.id, tostring(field.value), function(text)
    local value = widgets.typed_number(text)
    if value then
      value = max(field.low, min(field.high, floor(value + 0.5)))
      changes.apply(field.undo_name, function(pattern)
        field.set(pattern, value)
      end)
    end
  end)
end

-- A number: drag up or down, double-click to type, Alt-click for the normal value. field: {id, title,
-- value, low, high, normal, unit, undo_name, set(pattern, value)}
local function field_number(field)
  label(field.title)
  local id, x, y, w, h =
    "i_" .. field.id, form.field_x, form.y, min(form.field_w, px(76)), px(FIELD_H)
  ui.box(x, y, w, h, px(4), C.sq_side_box)
  local answer = ui.hit(id, x, y, w, h, "Drag up or down, double-click to type")
  if answer.over then
    ui.box(x, y, w, h, px(4), colours.WHITE, 0.06)
  end
  if answer.press then
    if mouse.alt then
      changes.apply(field.undo_name, function(pattern)
        field.set(pattern, field.normal)
      end)
    else
      drag_start = field.value
    end
  end
  if answer.held and answer.moved and not mouse.alt then
    drag_number(field, answer.dy)
  end
  if answer.release then
    drag_refused = false
  end
  if answer.double and not mouse.alt then
    type_number(field)
  end
  if not ui.typing(id, x + px(6), y, w - px(12), h, 11, C.sq_text, "c") then
    ui.text(tostring(field.value) .. (field.unit or ""), x, y, w, h, 11, C.sq_text, "c")
  end
  next_line()
end

local function field_text(title, text)
  label(title)
  ui.text(text, form.field_x + px(8), form.y, form.field_w, px(FIELD_H), 11, C.sq_text)
  next_line()
end

local function button(id, text, click)
  widgets.button(form.field_x, form.y, px(FIELD_H), {
    id = "i_" .. id,
    text = text,
    width = min(form.field_w, px(124)),
    click = click,
  }, C.sq_side_box)
  next_line()
end

local function message(text, y)
  ui.text(text, form.x, y, form.w, px(24), 11, C.sq_dim, "c")
end

-- ---------------- Page: pattern ----------------

local function swing_grid(pattern)
  local function choice(id, text, ticks)
    return {
      id = id,
      text = text,
      width = px(38),
      colour = colours.when(pattern.div == ticks, C.sq_blue),
      click = function()
        changes.apply("Swing", function(new_pattern)
          new_pattern.div = ticks
        end)
      end,
    }
  end
  widgets.buttons(form.field_x, form.y, px(FIELD_H), {
    choice("i_8", "8th", EIGHTH),
    choice("i_16", "16th", SIXTEENTH),
  }, C.sq_side_box)
  next_line()
end

local function show_slide_menu(x, y)
  local function entry(title, slide)
    return {
      title,
      function()
        commands.set_slide(slide)
      end,
      on = (state.pattern.slide or false) == slide,
    }
  end
  ui.menu({
    entry("Latch: the value stays", false),
    entry("Slide: moves to the next value", true),
  }, x, y)
end

local function pattern_page(pattern)
  field_popup("len", "Length:", panel.bars.length_text(pattern), function(x, y)
    ui.menu(menus.lengths(), x, y)
  end)
  field_popup("rate", "Step Rate:", engine.RATE_NAME[pattern.rate], function(x, y)
    ui.menu(menus.rates(pattern.rate, commands.set_rate), x, y)
  end)
  field_popup("mode", "Playback Mode:", engine.MODE_NAME[pattern.mode], function(x, y)
    ui.menu(menus.playback_modes(pattern.mode, commands.set_mode), x, y)
  end)
  field_check("legato", "Legato:", pattern.legato, function(on)
    changes.apply("Legato", function(new_pattern)
      new_pattern.legato = on
    end)
  end)
  field_number({
    id = "swing",
    title = "Swing:",
    value = pattern.swing,
    low = 50,
    high = 75,
    normal = 50,
    unit = "%",
    undo_name = "Swing",
    set = function(new_pattern, value)
      new_pattern.swing = value
    end,
  })
  swing_grid(pattern)
  field_popup("ch", "MIDI Channel:", "Channel " .. pattern.ch, function(x, y)
    ui.menu(menus.channels(pattern.ch, commands.set_channel), x, y)
  end)
  field_popup("slide", "Automation:", pattern.slide and "Slide" or "Latch", show_slide_menu)
  button("roll", "Roll Again", commands.roll_again)
end

-- ---------------- Page: row ----------------

local function loop_fields(pattern, row)
  local function field(id, title, value, normal, set_end)
    field_number({
      id = id,
      title = title,
      value = value,
      low = 1,
      high = pattern.len,
      normal = normal,
      undo_name = "Loop of the row",
      set = function(new_pattern, new_value)
        for _, changed in ipairs(state.rows_to_change(new_pattern, row)) do
          set_end(new_pattern, changed, new_value)
        end
      end,
    })
  end
  field("a", "Loop Start:", engine.first_step(row), 1, function(new_pattern, changed, value)
    edit.set_loop(new_pattern, changed, min(value, engine.last_step(new_pattern, changed)))
  end)
  local last_step = engine.last_step(pattern, row)
  field("b", "Loop End:", last_step, pattern.len, function(new_pattern, changed, value)
    edit.set_loop(new_pattern, changed, nil, max(value, engine.first_step(changed)))
  end)
end

local function show_row_slide_menu(row, x, y)
  local function entry(title, slide)
    return {
      title,
      function()
        commands.set_row_slide(slide)
      end,
      on = row.slide == slide,
    }
  end
  ui.menu({
    entry("As the Pattern", nil),
    { "-" },
    entry("Latch", false),
    entry("Slide", true),
  }, x, y)
end

local function row_page(pattern)
  local _, place = state.first_selected_row()
  local row = place and pattern.rows[place]
  if not row then
    message("Select a row", form.y)
    return
  end
  local is_note = row.kind == "note"
  local inherit = "As the Pattern"
  -- without the name that the user has given to the row
  local sound_only = { kind = row.kind, num = row.num, ch = row.ch }
  local sound_name = edit.row_name(pattern, sound_only, state.note_name)
  field_popup("as", "Assignment:", sound_name, function(x, y)
    menus.show_sounds(row, x, y)
  end)
  if is_note then
    field_text("Pitch:", engine.pitch_name(row.num) .. "  (" .. row.num .. ")")
  end
  loop_fields(pattern, row)
  local rate = "Pattern (" .. engine.RATE_NAME[pattern.rate] .. ")"
  if row.rate then
    rate = engine.RATE_NAME[row.rate]
  end
  field_popup("rrate", "Step Rate:", rate, function(x, y)
    ui.menu(menus.rates(row.rate, commands.set_row_rate, inherit), x, y)
  end)
  local mode = row.mode and engine.MODE_NAME[row.mode] or "Pattern"
  field_popup("rmode", "Playback Mode:", mode, function(x, y)
    ui.menu(menus.playback_modes(row.mode, commands.set_row_mode, inherit), x, y)
  end)
  local channel = row.ch and "Channel " .. row.ch or "Pattern"
  field_popup("rch", "MIDI Channel:", channel, function(x, y)
    ui.menu(menus.channels(row.ch, commands.set_row_channel, inherit), x, y)
  end)
  if not is_note then
    local slide = "Pattern"
    if row.slide ~= nil then
      slide = row.slide and "Slide" or "Latch"
    end
    field_popup("rs", "Automation:", slide, function(x, y)
      show_row_slide_menu(row, x, y)
    end)
  end
  field_check("mel", "Melodic:", row.melodic and true or false, function()
    commands.assign_row(row.id, "note", row.num, not row.melodic)
  end, not is_note)
end

-- ---------------- Page: step ----------------

-- A field for one value of the selected steps. name: of the field of a step, see engine.FIELDS
local function field_step_value(row, i, name, title, unit)
  local limits = engine.FIELD[name]
  -- repeats have fields that are no edit modes: rows have them that have a velocity
  local mode = edit.MODE[name] and name or "vel"
  field_number({
    id = name,
    title = title .. ":",
    value = engine.get(row, i, name),
    low = limits.low,
    high = limits.high,
    normal = limits.normal,
    unit = unit,
    undo_name = title,
    set = function(pattern, value)
      changes.each_selected_step(pattern, function(changed, step)
        if edit.has_mode(changed, mode) then
          -- a long step has its values at its first step
          local shown = state.pattern
          local shown_row = shown.rows[edit.find_row(pattern, changed.id)]
          engine.put(changed, edit.long_step(shown, shown_row, step), name, value)
        end
      end)
    end,
  })
end

-- ... for "note" and "oct", whose limits depend on the note of the row
local function field_step_pitch(row, i, mode, title, limit)
  field_number({
    id = mode,
    title = title .. ":",
    value = engine.get(row, i, mode),
    low = -limit,
    high = limit,
    normal = 0,
    undo_name = title,
    set = function(pattern, value)
      changes.each_selected_step(pattern, function(changed, step)
        if changed.kind == "note" then
          edit.set_value(pattern, changed, mode, step, value)
        end
      end)
    end,
  })
end

local function condition_fields(row, i)
  local current = engine.get(row, i, "cond")
  local text
  for _, condition in ipairs(engine.CONDITIONS) do
    if condition.id == (current or "always") then
      text = condition.title
    end
  end
  field_popup("cond", "Condition:", text, function(x, y)
    ui.menu(menus.conditions(current), x, y)
  end)
  if current == "cycle" then
    field_step_value(row, i, "it", "Play Loop")
    field_step_value(row, i, "cyc", "Of Every")
  end
end

local function step_rate_field(pattern, row, i)
  local rate = engine.get(row, i, "rate")
  local text = "Row (" .. engine.RATE_NAME[engine.row_rate(pattern, row)] .. ")"
  if rate then
    text = engine.RATE_NAME[rate]
  end
  field_popup("srate", "Step Rate:", text, function(x, y)
    local function pick(new_rate)
      changes.apply_to_steps("Step rate", function(_, changed, step)
        engine.put(changed, step, "rate", new_rate)
      end)
    end
    ui.menu(menus.rates(rate, pick, "As the Row"), x, y)
  end)
end

local function step_page(pattern)
  local selection = state.selection
  local row = selection and pattern.rows[selection.row2]
  if not row then
    message("Select a step", form.y)
    return
  end
  local i = edit.long_step(pattern, row, selection.step2)
  local is_note = row.kind == "note"
  field_check("on", "On:", engine.get(row, i, "on"), commands.toggle_steps)
  if is_note then
    field_step_value(row, i, "vel", "Velocity")
    field_step_value(row, i, "gate", "Gate", "%")
    field_step_pitch(row, i, "note", "Note", 24)
    field_step_pitch(row, i, "oct", "Octave", 4)
  else
    field_step_value(row, i, "val", "Value")
  end
  field_step_value(row, i, "chance", "Chance", "%")
  field_step_value(row, i, "off", "Offset", "%")
  condition_fields(row, i)
  step_rate_field(pattern, row, i)
  field_check("tie", "Tie:", engine.get(row, i, "tie"), function(on)
    changes.apply_to_steps("Tie steps", function(new_pattern, changed, step)
      if step < new_pattern.len then
        engine.put(changed, step, "tie", on)
      end
    end)
  end)
  field_check("skip", "Skip:", engine.get(row, i, "skip"), function(on)
    changes.apply_to_steps("Skip steps", function(_, changed, step)
      engine.put(changed, step, "skip", on)
    end)
  end)
  if is_note then
    field_step_value(row, i, "rep", "Repeat")
    if engine.get(row, i, "rep") >= 2 then
      field_step_value(row, i, "ramp", "Velocity Ramp", "%")
      field_step_value(row, i, "curve", "Curve", "%")
      field_step_value(row, i, "dist", "Distribution", "%")
    end
  end
end

-- ---------------- The whole inspector ----------------

local PAGES = { Pattern = pattern_page, Row = row_page, Step = step_page }
local scrolled = { Pattern = 0, Row = 0, Step = 0 } -- how far each page is, in pixels

-- answers: false when they are only drawn once more, over a page that is scrolled
local function tabs(y, answers)
  local third = form.w // 3
  local function tab(id, name, width)
    return {
      id = id,
      text = name,
      width = width,
      colour = colours.when(settings.tab == name, C.sq_blue),
      click = answers and function()
        settings.set("tab", name)
      end,
    }
  end
  widgets.buttons(form.x, y, px(21), {
    tab("tab1", "Pattern", third),
    tab("tab2", "Row", third),
    tab("tab3", "Step", form.w - 2 * third),
  }, C.sq_side_box)
end

function inspector.draw()
  local left, top, w = layout.inspector_left, px(layout.BAR), layout.inspector_width
  local page_top = top + px(HEAD_H)
  local page_h = ui.h - page_top
  ui.rect(left, top, w, ui.h - top, C.sq_side)
  ui.rect(left + w - 1, top, 1, ui.h - top, C.sq_side_edge)
  form.x, form.w = left + px(10), w - px(20)
  form.label_w = px(LABEL_W)
  form.field_x = form.x + form.label_w + px(8)
  form.field_w = left + w - px(10) - form.field_x
  tabs(top + px(8), true)

  local tab = settings.tab
  local offset = scrolled[tab]
  form.y = page_top - offset
  ui.clip(left, page_top, w, page_h)
  if ui.inside(left, page_top, w, page_h) and mouse.wheel ~= 0 then
    scrolled[tab] = offset - (mouse.wheel > 0 and 1 or -1) * px(26)
    mouse.wheel = 0
    ui.dirty = true
  end
  local pattern = state.shown_pattern()
  if pattern then
    PAGES[tab](pattern)
  else
    local has_notes = state.kind == "plain" or state.kind == "newer"
    message(has_notes and "No pattern" or "No region", page_top)
  end

  local content_h = form.y + offset - page_top + px(8)
  scrolled[tab] = max(0, min(scrolled[tab], content_h - page_h))
  ui.clip()
  if content_h > page_h then
    local thumb = max(px(20), page_h * page_h // content_h)
    local thumb_y = floor((page_h - thumb) * scrolled[tab] / (content_h - page_h))
    ui.box(left + w - px(7), page_top + thumb_y, px(4), thumb, px(2), C.b_thumb)
  end
  -- texts are cut only below: what is scrolled above the page lies over the tabs
  ui.rect(left, top, w - 1, px(8), C.sq_side)
  if offset > 0 then
    ui.rect(left, top + px(8), w - 1, px(30), C.sq_side)
    tabs(top + px(8), false)
  end
end
