-- The window of the step sequencer: the headers of the rows and subrows, left of the steps.
--
-- Loaded by reapertino_panel_steps.lua, which hands over the table `panel`. From left to right: arrow
-- for the subrows, picture, M and S, name, assignment; at the right side, when there is room, step
-- rate, playback mode, rotating, down and up, dice, x. High rows have them in two lines.
--
-- The functions here get the table `header`, made in rows.draw_header(): where the header is, what
-- it shows and its colours.
local panel = ...
local ui, engine, edit = panel.ui, panel.engine, panel.edit
local state, commands = panel.state, panel.commands
local colours, layout, widgets = panel.colours, panel.layout, panel.widgets
local menus, sound, rows = panel.menus, panel.sound, panel.rows
local C, px, mouse = ui.c, ui.px, ui.mouse
local WHITE, mix = colours.WHITE, colours.mix
local max, min = math.max, math.min

local MOST_SUBROWS = 11 -- one for each edit mode but On/Off
local WIDE = 300 -- headers from this width on have the fields for step rate and playback mode
local MEDIUM = 180 -- ... have M and S
local TEXT_H = 18 -- height of the first line when there are two

-- ---------------- Help ----------------

-- A function that does something to all selected rows when this row is one of them, else only to this
-- row. The selection stays as it is
local function for_row(row, action)
  local rows_to_change = state.selected_rows[row.id] and state.selected_rows or { [row.id] = true }
  return function()
    local selected = state.selected_rows
    state.selected_rows = rows_to_change
    action()
    if state.pattern then
      state.selected_rows = selected
    end
  end
end

-- "Hi-H…osed": a name that is too long loses its middle, its end often makes the difference
local shortened = {} -- [size, width and text] = result
local function shorten(text, size, w)
  local length = utf8.len(text)
  if ui.width(text, size) <= w or not length then
    return text
  end
  local key = size .. "/" .. w .. "/" .. text
  if shortened[key] then
    return shortened[key]
  end
  for letters = length - 1, 3, -1 do
    local front = (letters + 1) // 2
    local back = letters - front
    local short = text:sub(1, utf8.offset(text, front + 1) - 1):gsub(" +$", "")
      .. "…"
      .. text:sub(utf8.offset(text, -back)):gsub("^ +", "")
    if ui.width(short, size) <= w then
      shortened[key] = short
      return short
    end
  end
  return text
end

-- ---------------- The right side: buttons ----------------

-- x, dice, down and up, as many as layout.tools says
local function tools(header)
  local row, mode, id = header.row, header.line.mode, header.id
  local title, back = header.mode_title, mix(header.button_back, WHITE, 0.1)
  local y, h, right = header.button_y, header.button_h, header.right
  if layout.tools >= 1 then
    widgets.button(right - px(18), y, h, {
      id = "x" .. id,
      icon = "sq_clear",
      width = px(18),
      disabled = not edit.has_values(row, mode),
      tip = "Clear " .. title:lower(),
      click = for_row(row, function()
        commands.clear(mode)
      end),
    }, back)
  end
  if layout.tools >= 2 then
    local randomize = for_row(row, function()
      commands.randomize(mode)
    end)
    widgets.button(right - px(41), y, h, {
      id = "d" .. id,
      icon = "sq_dice",
      width = px(18),
      tip = "Randomize " .. title:lower() .. ". Right-click: settings",
      click = randomize,
      right_click = function(menu_x, menu_y)
        if mode ~= "loop" then
          widgets.dice_popup(mode, menu_x, menu_y, randomize)
        end
      end,
    }, back)
  end
  if layout.tools >= 3 then
    local function rows_of(pattern)
      return state.rows_to_change(pattern, row)
    end
    local undo_name = title .. " of the row"
    widgets.down_up(
      "n" .. id,
      right - px(82),
      y,
      px(36),
      h,
      mode,
      rows_of,
      undo_name,
      header.button_back
    )
  end
end

-- to the left and to the right: the steps of the row, in a subrow only its values
local function rotate_buttons(header)
  local row, mode = header.row, nil
  if header.line.sub then
    mode = header.line.mode
  end
  local function button(name, icon, by, tip)
    return {
      id = name .. header.id,
      icon = icon,
      width = px(18),
      disabled = mode == "tie" or mode == "loop", -- they belong to the places of the steps
      tip = tip,
      click = for_row(row, function()
        commands.rotate(by, mode)
      end),
    }
  end
  widgets.buttons(header.right - px(123), header.button_y, header.button_h, {
    button("l", "sq_left", -1, "Rotate to the left"),
    button("r", "sq_right", 1, "Rotate to the right"),
  }, header.button_back)
end

local function playback_field(header)
  local row = header.row
  widgets.popup_field({
    id = "pm" .. header.id,
    x = header.right - px(165),
    y = header.button_y,
    w = px(38),
    h = header.button_h,
    icon = "sq_" .. engine.row_mode(header.pattern, row),
    tip = "Playback mode of the row",
    back = mix(header.button_back, WHITE, 0.1),
    open = function(x, y)
      local function pick(mode)
        commands.set_row_mode(mode, row)
      end
      ui.menu(menus.playback_modes(row.mode, pick, "As the Pattern"), x, y)
    end,
  })
end

local function rate_field(header)
  local row = header.row
  local x, y, w, h = header.right - px(212), header.button_y, px(43), header.button_h
  widgets.popup_field({
    id = "pr" .. header.id,
    x = x,
    y = y,
    w = w,
    h = h,
    text = "", -- drawn below: there is less room than in other fields
    tip = "Step rate of the row",
    back = mix(header.button_back, WHITE, 0.1),
    open = function(menu_x, menu_y)
      local function pick(rate)
        commands.set_row_rate(rate, row)
      end
      ui.menu(menus.rates(row.rate, pick, "As the Pattern"), menu_x, menu_y)
    end,
  })
  ui.text(engine.RATE_NAME[row.rate], x + px(5), y, w - px(15), h, 10, C.sq_text)
end

-- all of them. -> the left edge of the last one
local function right_side(header)
  tools(header)
  if header.w < px(WIDE) or not (header.two_lines or header.line.sub) then
    return header.right - px(layout.TOOLS_WIDTH[layout.tools])
  end
  rotate_buttons(header)
  if not header.two_lines then
    return header.right - px(129)
  end
  playback_field(header)
  if header.row.rate then
    rate_field(header)
  end
  return header.right - px(171)
end

-- ---------------- Subrows ----------------

local function contains(list, value)
  for _, entry in ipairs(list) do
    if entry == value then
      return true
    end
  end
  return false
end

-- its edit mode, with a menu of all others
local function subrow_title(header)
  local row, mode, number = header.row, header.line.mode, header.line.sub
  local subrows = state.subrows_of(row)
  local text, w = header.mode_title, ui.width(header.mode_title, 11)
  local x, y, h = header.x + px(50), header.text_y, header.h
  if layout.two_lines then
    x, h = header.right - w - px(16), px(TEXT_H)
  end
  local answer = ui.hit("sm" .. header.id, x - px(4), y, w + px(22), h, "Edit mode of this subrow")
  ui.text(text, x, y, w + px(2), h, 11, answer.over and WHITE or C.sq_text)
  ui.icon("updown", x + w + px(3), y, px(11), h, 0.7)
  if not answer.press then
    return
  end
  local list = {}
  for _, entry in ipairs(edit.MODES) do
    if edit.has_mode(row, entry.id) then
      list[#list + 1] = {
        edit.mode_title(row, entry.id),
        function()
          subrows[number] = entry.id
        end,
        on = entry.id == mode,
        off = entry.id ~= mode and contains(subrows, entry.id),
      }
    end
  end
  ui.menu(list, x, y + px(20))
end

local function remove_subrow(row, number)
  local subrows = state.subrows_of(row)
  table.remove(subrows, number)
  if #subrows == 0 then
    state.set_subrows(row, nil)
  end
end

-- a subrow with the first edit mode that has none yet, below this one
local function add_subrow(row, number)
  local subrows = state.subrows_of(row)
  for _, entry in ipairs(edit.MODES) do
    if entry.id ~= "on" and edit.has_mode(row, entry.id) and not contains(subrows, entry.id) then
      table.insert(subrows, number + 1, entry.id)
      return
    end
  end
end

-- plus and x, while the mouse is on the header
local function subrow_buttons(header)
  local x, y, h, size = header.x, header.y, header.h, px(13)
  if not ui.inside(x, y, header.w, h) then
    return
  end
  local row, number = header.row, header.line.sub
  local count = #state.subrows_of(row)
  local hit_x, hit_w, hit_h = x + px(4), size + px(4), size + px(2)
  if ui.hit("st" .. header.id, hit_x, y + px(3), hit_w, hit_h, "Remove this subrow").click then
    remove_subrow(row, number)
    count = count - 1
    ui.dirty = true
  end
  ui.icon("sq_take", x + px(5), y + px(4), size, size)
  if count < MOST_SUBROWS and h >= px(34) then
    local add_y = y + h - size - px(5)
    if ui.hit("sa" .. header.id, hit_x, add_y, hit_w, hit_h, "Add a subrow").click then
      add_subrow(row, number)
      ui.dirty = true
    end
    ui.icon("sq_add", x + px(5), y + h - size - px(4), size, size)
  end
end

-- ---------------- The left side of a row ----------------

local function subrows_arrow(header)
  local row, x, y, w, h = header.row, header.x, header.y, px(16), header.h
  local is_open = state.subrows_of(row) ~= nil
  local tip = is_open and "Hide subrows" or "Show subrows"
  local answer = ui.hit("o" .. header.id, x, y, w, h, tip)
  ui.icon(is_open and "b_chev" or "b_more", x, y, w, h, answer.over and 1 or 0.75)
  if answer.click then
    if is_open then
      state.set_subrows(row, nil)
    else
      commands.open_subrows(row)
    end
    ui.dirty = true
  end
end

local function picture(header)
  local symbol = colours.symbol(header.row)
  local name = "g_" .. symbol
  if symbol == "note" or symbol == "auto" then
    name = "sq_" .. symbol
  end
  local w, h = ui.size(name)
  if h > header.h - px(2) then
    return
  end
  local colour = colours.shades(header.row).on
  if layout.silent[header.row.id] then
    colour = mix(header.back, colour, 0.45)
  end
  local middle = header.x + px(header.w >= px(MEDIUM) and 31 or 27)
  ui.tinted(name, middle - w // 2, header.y + (header.h - h) // 2, colour, header.back)
end

-- a click on M or S works on all selected rows when this one is selected; else this row is selected
local function toggle_mute_or_solo(row, name)
  local selected = state.selected_rows
  if not selected[row.id] then
    state.select_row(row)
  end
  commands.toggle_mute_or_solo(name)
  if selected[row.id] then
    state.selected_rows = selected
  end
end

local function mute_and_solo(header, x)
  local row, y, w, h = header.row, header.button_y, px(17), header.button_h
  local function button(name, letter, colour, tip, left, side)
    local answer = ui.hit(name .. header.id, left, y, w, h, tip)
    local on = row[name]
    if on then
      ui.box(left, y, w, h, px(4), colour, 1, side)
    elseif answer.over then
      ui.box(left, y, w, h, px(4), WHITE, 0.08, side)
    end
    ui.text(letter, left, y, w, h, 11, on and { 18, 18, 18 } or C.sq_text, "c")
    if answer.click then
      toggle_mute_or_solo(row, name)
    end
  end
  ui.box(x, y, px(34), h, px(4), header.button_back)
  if not row.mute and not row.solo then
    ui.rect(x + w, y + px(4), 1, h - px(8), C.sq_btn_line)
  end
  button("mute", "M", C.mute, "Mute", x, "left")
  button("solo", "S", C.solo, "Solo", x + w, "right")
end

-- behind the name: that the row has its own step rate or playback mode
local function rate_and_mode_tag(header, x, w)
  local row, y, h = header.row, header.text_y, header.text_h
  local rate = row.rate and engine.RATE_NAME[row.rate]
  local parts = {}
  if rate then
    parts[1] = "Step rate " .. rate
  end
  if row.mode then
    parts[#parts + 1] = engine.MODE_NAME[row.mode]
  end
  local tip = table.concat(parts, ", ") .. ". Only for this row"
  local answer = ui.hit("tg" .. header.id, x, y, w, h, tip)
  if rate then
    ui.text(rate, x + px(2), y, w, h, 10, answer.over and WHITE or C.sq_dim)
  end
  if row.mode then
    local alpha = answer.over and 1 or 0.7
    ui.icon("sq_" .. row.mode, x + w - px(18), y, px(16), h, alpha)
  end
  if answer.press then
    menus.show_row(header.line.place)
  end
end

-- the name, or the line in which it is typed
local function name_text(header, text, x, w)
  local row, y, h = header.row, header.text_y, header.text_h
  if not ui.typing("row" .. row.id, x, y, w + px(10), h, 12, C.sq_text) then
    ui.text(text, x, y, w, h, 12, layout.silent[row.id] and C.sq_dim or C.sq_text)
  end
end

-- the two small arrows behind the name: which note or controller the row plays
local function assignment_button(header, x)
  local y, h = header.text_y, header.text_h
  local answer = ui.hit(
    "as" .. header.id,
    x + px(1),
    y + (h - px(18)) // 2,
    px(15),
    px(18),
    "Assignment of the row"
  )
  ui.icon("updown", x + px(3), y, px(11), h, answer.over and 1 or 0.7)
  if answer.press then
    state.select_row(header.row)
    menus.show_sounds(header.row, x, y + h)
  end
end

-- everything between the arrow and the buttons at the right side, which begin at right_edge. -> x
-- and width of the name
local function left_side(header, right_edge)
  subrows_arrow(header)
  picture(header)
  local row, two_lines = header.row, header.two_lines
  local is_medium = header.w >= px(MEDIUM)
  local buttons_x = header.x + px(is_medium and 49 or 44)
  local name_x, name_w = buttons_x, nil
  if two_lines then
    local title = header.mode_title
    name_w = header.right - ui.width(title, 10) - px(12) - name_x - px(18)
    ui.text(title, header.right - px(70), header.text_y, px(70), px(TEXT_H), 10, C.sq_dim, "r")
  else
    if is_medium then
      name_x = buttons_x + px(42)
    end
    name_w = right_edge - name_x - px(16)
  end
  local tag_w = layout.tag_width(row)
  name_w = name_w - tag_w
  local name = shorten(edit.row_name(header.pattern, row, state.note_name), 12, name_w)
  if tag_w > 0 and name_w > px(8) then
    rate_and_mode_tag(header, name_x + name_w + px(16), tag_w)
  end
  if is_medium then
    mute_and_solo(header, buttons_x)
  end
  local text_w = min(ui.width(name, 12), name_w)
  name_text(header, name, name_x, name_w)
  if name_w > px(20) then
    assignment_button(header, name_x + text_w)
  end
  return name_x, name_w
end

-- ---------------- The mouse on the header ----------------

-- a click selects; with Ctrl one row more or less, with Shift all rows up to this one
local function press_header(header)
  local row, place = header.row, header.line.place
  ui.keep = true
  if mouse.ctrl then
    state.selected_rows[row.id] = not state.selected_rows[row.id] or nil
    if not next(state.selected_rows) then
      state.select_row(row)
    end
  elseif mouse.shift then
    local _, first = state.first_selected_row()
    first = first or place
    for k = min(first, place), max(first, place) do
      state.selected_rows[header.pattern.rows[k].id] = true
    end
  elseif not state.selected_rows[row.id] then
    state.select_row(row)
  end
  local selection = state.selection
  if selection and not state.selected_rows[state.pattern.rows[selection.row2].id] then
    state.selection = nil
  end
  if not mouse.shift and not mouse.ctrl then
    sound.play_step(row)
  end
  ui.dirty = true
end

-- select, hear, move, rename: everywhere on the header where no button is
local function header_mouse(header, name_x, name_w)
  local row, place = header.row, header.line.place
  local answer = ui.hit("h" .. header.id, header.x + px(16), header.y, header.w - px(16), header.h)
  if answer.press then
    press_header(header)
  end
  if answer.double and mouse.x >= name_x and mouse.x < name_x + name_w then
    commands.rename_row(row)
  elseif answer.right then
    menus.show_row(place)
  end
  local no_key = not mouse.ctrl and not mouse.shift
  if answer.held and answer.moved and math.abs(answer.dy) > px(5) and not ui.edit and no_key then
    state.carried = { from = place, to = layout.lines[layout.line_at(mouse.y)].place }
  end
  if answer.release then
    local carried = state.carried
    if carried then
      state.carried = nil
      commands.move_row(carried.from, carried.to)
    elseif answer.click and no_key then
      state.select_row(row)
    end
  end
end

-- ---------------- One header ----------------

local function draw_ground(header, selected)
  local x, y, w, h = header.x, header.y, header.w, header.h
  ui.rect(x, y, w, h, header.back)
  if header.line.sub then
    x, w = x + px(48), w - px(48) -- subrows hang together with their row
  end
  ui.rect(x, y + h - 1, w, 1, selected and mix(header.back, WHITE, 0.1) or C.sq_rowline)
end

function rows.draw_header(pattern, line, y)
  local row, h = pattern.rows[line.place], layout.row_height
  local selected = state.selected_rows[row.id]
  local button_h = min(px(18), h - px(8))
  local header = {
    pattern = pattern,
    row = row,
    line = line,
    id = row.id .. (line.sub and "s" .. line.sub or ""), -- for ui.hit()
    x = layout.left,
    y = y,
    w = layout.header_width,
    h = h,
    right = layout.left + layout.header_width - px(10),
    mode_title = edit.mode_title(row, line.mode),
    two_lines = layout.two_lines and not line.sub,
    -- the name, and the buttons; in the same line or in the second one
    text_y = y,
    text_h = h,
    button_y = y + (h - button_h) // 2,
    button_h = button_h,
    back = selected and C.sq_head_on or C.sq_head,
    button_back = selected and mix(C.sq_head_on, WHITE, 0.06) or C.sq_btn,
  }
  if layout.two_lines then
    header.text_y = y + (h - px(42)) // 2
    header.button_y = header.text_y + px(24)
  end
  if header.two_lines then
    header.text_h = px(TEXT_H)
  end
  draw_ground(header, selected)
  local right_edge = right_side(header)
  if line.sub then
    subrow_title(header)
    subrow_buttons(header)
    return
  end
  local name_x, name_w = left_side(header, right_edge)
  header_mouse(header, name_x, name_w)
end
