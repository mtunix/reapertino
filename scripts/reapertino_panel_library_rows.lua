-- The rows of the library panel: draws the columns, the one list and the table of loops, and
-- handles the mouse on their entries.
local Library = ...
local r = reaper
local ui, Sounds, Loops = Library.ui, Library.Sounds, Library.Loops
local state = Library.state
local DARK = Library.DARK
local colors, mouse, px = ui.c, ui.mouse, ui.px
local floor, max, min, abs = math.floor, math.max, math.min, math.abs

local ROW_HEIGHT, TEXT_SIZE, SCROLLBAR_WIDTH =
  Library.ROW_HEIGHT, Library.TEXT_SIZE, Library.SCROLLBAR_WIDTH
local SMALL_SIZE = 9 -- of the text at the right
local HEART_WIDTH = 17
-- where the name begins in the one list, behind the symbol
local NAME_X = 29

local CURSOR_LEFT_RIGHT = 32644 -- for gfx.setcursor

-- ---------------- Scrolling ----------------

-- The scroll bar that is pulled: {id, start = its value at the beginning}
local grip

-- Three rows for each notch of the wheel, which counts as 120.
local function scroll_with_wheel(x, y, w, h, scroll)
  if mouse.wheel ~= 0 and ui.inside(x, y, w, h) then
    local steps = max(1, abs(mouse.wheel) // 120)
    scroll = scroll - 3 * (mouse.wheel > 0 and 1 or -1) * steps
    mouse.wheel = 0
    ui.dirty = true
  end
  return scroll
end

-- The groove of the bar beside a column. Returns where the thumb can move: top and height.
local function draw_groove(x, y, w, h)
  if not DARK then
    ui.rect(x, y, w, h, colors.b_track)
    ui.rect(x, y, 1, h, colors.b_line)
    ui.rect(x + w - 1, y, 1, h, colors.b_line)
    return y, h
  end
  local top, height = y + px(3), h - px(6)
  ui.box(x, top, w - 1, height, w // 2, colors.b_track)
  -- the grip at the lower end that changes the width of the column
  height = height - px(12)
  local grip_x = x + (w - 1) // 2 - px(1.5)
  for i = 0, 1 do
    local line_x = grip_x + i * px(2)
    ui.rect(line_x, top + height + px(3), max(1, px(1)), px(4), colors.b_thumb, 0.8)
  end
  return top, height
end

local function thumb_color(hit)
  if hit.held then
    return colors.b_path
  elseif hit.over then
    return colors.b_mark
  end
  return colors.b_thumb
end

-- Draws rows with a scroll bar and handles wheel and bar. Returns the new scroll position.
--   bar    "track": beside a column, "over": at the right edge of the one list
--   draw   draws the rows: function(scroll, width). The last row may be cut off by what is drawn
--          below it.
local function draw_scrolled(id, x, y, w, h, row_count, scroll, bar, draw)
  state.rows_shown = max(1, h // px(ROW_HEIGHT))
  scroll = Library.limit_scroll(row_count, scroll_with_wheel(x, y, w, h, scroll))
  local is_beside = bar == "track"
  local bar_width = px(SCROLLBAR_WIDTH)
  local bar_x = x + w - bar_width
  local rows_width = is_beside and w - bar_width or w
  local top, height = y, h
  if is_beside then
    top, height = draw_groove(bar_x, y, bar_width, h)
  end
  local shown = state.rows_shown
  if row_count <= shown then
    draw(scroll, rows_width)
    return scroll
  end

  local thumb_height = max(px(24), floor(height * shown / row_count))
  local room, hidden = height - thumb_height, row_count - shown
  local function thumb_y()
    return top + floor(room * scroll / hidden + 0.5)
  end
  local hit = ui.hit("bar_" .. id, bar_x, y, bar_width, is_beside and height or h)
  if hit.press then
    local is_on_thumb = mouse.y >= thumb_y() and mouse.y < thumb_y() + thumb_height
    if not is_on_thumb then
      local middle = (mouse.y - top - thumb_height / 2) / max(1, room)
      scroll = Library.limit_scroll(row_count, floor(middle * hidden + 0.5))
    end
    grip = { id = id, start = scroll }
    ui.dirty = true
  elseif hit.held and grip and grip.id == id then
    local moved = hit.dy / max(1, room) * hidden
    scroll = Library.limit_scroll(row_count, floor(grip.start + moved + 0.5))
  end
  draw(scroll, rows_width)
  local thumb_width = px(5)
  local inner_width = is_beside and DARK and bar_width - 1 or bar_width
  ui.box(
    bar_x + (inner_width - thumb_width) // 2,
    thumb_y(),
    thumb_width,
    thumb_height,
    px(2.5),
    thumb_color(hit)
  )
  return scroll
end

-- ---------------- The mouse on an entry ----------------

-- The help of an entry, or of its heart.
local function show_tip(entry, is_on_heart, lines)
  if is_on_heart then
    lines = { Sounds.favorites()[entry.id] and "Remove from Favorites" or "Add to Favorites" }
  end
  ui.tip("item_" .. entry.id, table.concat(lines, "\n"))
end

local function loop_tip(loop)
  local kind = loop.kind and ", " .. Loops.kind[loop.kind] or ""
  local lines = {
    loop.name,
    Loops.type_of(loop) .. kind,
    table.concat(Library.loop_facts(loop), ", "),
  }
  if loop.guess then
    lines[#lines + 1] = "~: worked out from its length"
  end
  if loop.by ~= "" then
    lines[#lines + 1] = loop.by
  end
  return lines
end

local function sound_tip(entry)
  local vendor = entry.by and entry.by ~= "" and ", " .. entry.by or ""
  local lines = { entry.name, Library.type_of(entry) .. vendor }
  if entry.fx then
    lines[3] = table.concat(entry.fx.categories, ", ")
  elseif entry.cat then
    lines[3] = Library.category_title(entry.cat)
  end
  return lines
end

-- The loop that played when it was clicked: it stops when the button goes up, unless it is dragged.
local stop_on_release

-- A click plays a loop, a second one stops it, a double click puts it at the playhead, dragging
-- carries it into the tracks.
local function handle_loop_mouse(loop, hit, is_on_heart)
  local view = Library.view()
  if hit.right then
    ui.keep = nil
    view.chosen = loop.id
    Library.open_loop_menu(loop)
  elseif hit.press then
    ui.keep = true
    ui.dirty = true
    if is_on_heart then
      mouse.held = nil
      Library.toggle_favorite(loop)
    elseif hit.double then
      mouse.held = nil
      view.chosen = loop.id
      Library.put_loop(loop)
    else
      stop_on_release = Loops.playing() == loop and loop or nil
      view.chosen = loop.id
      if stop_on_release then
        return
      end
      if state.play_on_click then
        Library.play(loop)
      else
        ui.say()
      end
    end
  elseif hit.moved and hit.held and not state.carried and mouse.down then
    state.carried = { loop = loop }
  elseif hit.click and stop_on_release == loop then
    stop_on_release = nil
    Library.stop_playing()
  end
end

-- Replace Mode: a click loads a sound; else it only chooses, and a double click makes a new track.
-- An effect is inserted when the button goes up.
local function handle_sound_mouse(entry, hit, is_on_heart)
  local view = Library.view()
  if hit.right then
    ui.keep = nil
    view.chosen = entry.id
    Library.open_sound_menu(entry)
  elseif hit.press then
    ui.keep = true
    ui.dirty = true
    local is_second_click = hit.double or Library.was_just_used(entry)
    if is_on_heart then
      mouse.held = nil
      Library.toggle_favorite(entry)
    elseif entry.fx then
      view.chosen = entry.id
      if is_second_click then
        mouse.held = nil
      end
    elseif is_second_click then
      if not state.replace then
        mouse.held = nil
        Library.new_track(entry)
      end
    elseif state.replace then
      Library.want(entry)
    else
      view.chosen = entry.id
      ui.say()
    end
  elseif hit.click and entry.fx then
    Library.insert_effect(entry)
  end
end

-- heart_x: where the heart is, or nil. Returns true when the mouse is on it.
local function handle_mouse(entry, hit, heart_x)
  local is_on_heart = heart_x
    and hit.over
    and mouse.x >= heart_x
    and mouse.x < heart_x + px(HEART_WIDTH)
  if hit.over then
    show_tip(entry, is_on_heart, entry.au and loop_tip(entry) or sound_tip(entry))
  end
  if entry.au then
    handle_loop_mouse(entry, hit, is_on_heart)
  else
    handle_sound_mouse(entry, hit, is_on_heart)
  end
  return is_on_heart
end

-- ---------------- Parts of a row ----------------

-- A favourite has a heart, the row under the mouse an empty one.
local function draw_heart(entry, x, y, h, is_over, is_on_heart)
  if Sounds.favorites()[entry.id] then
    ui.icon("b_heart", x, y, px(HEART_WIDTH), h, is_on_heart and 1 or 0.6)
  elseif is_over then
    ui.icon("b_hollow", x, y, px(HEART_WIDTH), h, is_on_heart and 1 or 0.5)
  end
end

-- The small text at the right end of a row. The name has priority, but the text gets least_width.
-- Returns the room that is left for the name.
local function draw_small_text(entry, text, right, y, room, h, least_width, color)
  if text == "" then
    return room
  end
  local free = room - ui.width(entry.name, TEXT_SIZE) - px(8)
  local width = min(ui.width(text, SMALL_SIZE), max(free, px(least_width)))
  ui.text(text, right - width, y, width, h, SMALL_SIZE, color, "r")
  return room - width - px(6)
end

local function small_text_of(entry)
  if state.attributes then
    return Library.type_of(entry)
  end
  return state.apart[entry.id] or ""
end

local function draw_current_dot(x, y, h)
  ui.box(x, y + (h - px(3)) // 2, px(3), px(3), px(1.5), colors.text)
end

-- ---------------- Columns ----------------

local function draw_column_folder(row, hit, column, is_open, x, right, y, h)
  local text_x = x + px(12)
  ui.icon("b_more", right - px(6), y, px(6), h, is_open and 0.75 or 0.42)
  ui.text(row.title, text_x, y, right - px(9) - text_x, h, TEXT_SIZE, colors.b_text)
  if not hit.press then
    return
  end
  ui.keep = true
  if is_open then
    local view = Library.view()
    view.column = column
    view.chosen = nil
    Library.close_after(column)
    ui.dirty = true
  else
    Library.open_folder(column, row.key)
  end
end

local function draw_column_entry(entry, hit, is_chosen, x, right, y, h)
  local text_x = x + px(12)
  local is_current = Library.is_current(entry)
  if is_current then
    draw_current_dot(x + px(6), y, h)
  end
  local heart_x
  local can_be_favorite = not entry.fx and not entry.file
  if can_be_favorite and (hit.over or Sounds.favorites()[entry.id]) then
    heart_x = right - px(15)
  end
  local is_on_heart = handle_mouse(entry, hit, heart_x)
  if heart_x then
    draw_heart(entry, heart_x, y, h, hit.over, is_on_heart)
    right = heart_x - px(1)
  end
  local small_color = is_chosen and colors.text or colors.b_small
  local room =
    draw_small_text(entry, small_text_of(entry), right, y, right - text_x, h, 36, small_color)
  local draw_name = is_current and ui.bold or ui.text
  local color = is_current and colors.text or colors.b_text
  draw_name(entry.name, text_x, y, room, h, TEXT_SIZE, color)
end

local function draw_column(column, x, y, w, h)
  local view = Library.view()
  local rows = state.column_rows[column] or {}
  local open_folder = view.path[column]
  local function draw_rows(scroll, rows_width)
    local row_height = px(ROW_HEIGHT)
    local last_visible = -(-h // row_height) -- the last one may be cut off
    for i = 1, min(#rows - scroll, last_visible) do
      local row = rows[i + scroll]
      local entry = row.entry
      local row_y = y + (i - 1) * row_height
      local id = (entry and "item_" or "dir_" .. column) .. row.key
      local hit = ui.hit(id, x, row_y, rows_width, row_height)
      local is_marked
      if entry then
        is_marked = row.key == view.chosen
      else
        is_marked = row.key == open_folder
      end
      local back_x, back_width = x, rows_width
      if DARK then
        back_x, back_width = x + px(4), rows_width - px(5)
      end
      if is_marked then
        local color = column == view.column and colors.chosen or colors.way
        ui.rect(back_x, row_y, back_width, row_height, color)
      elseif hit.over then
        ui.rect(back_x, row_y, back_width, row_height, colors.hover, 0.04)
      end
      local right = x + rows_width
      if entry then
        draw_column_entry(entry, hit, is_marked, x, right - px(2), row_y, row_height)
      else
        draw_column_folder(row, hit, column, is_marked, x, right - px(5), row_y, row_height)
      end
    end
  end
  view.scroll[column] =
    draw_scrolled("col" .. column, x, y, w, h, #rows, view.scroll[column] or 0, "track", draw_rows)
end

-- The grip at the lower end of the bar between two columns changes their widths.
local function handle_divider(x, bottom, total_width)
  local width, height = px(SCROLLBAR_WIDTH), px(18)
  local tip = "Drag to change the width of the columns"
  local hit = ui.hit("divider", x, bottom - height, width, height, tip)
  if hit.over or hit.held then
    gfx.setcursor(CURSOR_LEFT_RIGHT)
  end
  if hit.press then
    grip = { id = "w", start = state.split }
  elseif hit.held and grip and grip.id == "w" then
    state.split = max(0.3, min(0.7, grip.start + hit.dx / max(1, total_width)))
    ui.dirty = true
  end
  if hit.release then
    Library.setting("split", ("%.3f"):format(state.split))
  end
end

-- The bar below the columns moves by whole columns. Returns its thumb: x, width and the mouse; or
-- nothing when all columns fit.
local function handle_columns_bar(view, column_count, shown_count, x, y, w, h)
  local hidden = column_count - shown_count
  if hidden <= 0 then
    return
  end
  local thumb_width = floor(w * shown_count / column_count)
  local thumb_x = x + floor((w - thumb_width) * view.first / hidden + 0.5)
  local hit = ui.hit("bar_h", x, y, w, h)
  if hit.press then
    grip = { id = "h", start = view.first }
  elseif hit.held and grip and grip.id == "h" then
    local moved = hit.dx / max(1, w - thumb_width) * hidden
    view.first = max(0, min(hidden, floor(grip.start + moved + 0.5)))
  end
  return thumb_x, thumb_width, hit
end

-- rest: the width that is left
local function column_width(i, shown_count, w, rest)
  if shown_count == 2 then
    local first_width = floor(w * state.split)
    return i == 1 and first_width or w - first_width
  elseif i == shown_count then
    return rest
  end
  return w // shown_count
end

function Library.draw_columns(x0, y, h)
  local view, w = Library.view(), ui.w - x0
  local column_count = #state.column_rows
  local shown_count = max(2, w // px(146))
  -- a folder was opened: its content is shown
  if view.column_count ~= column_count or view.shown_count ~= shown_count then
    view.first = max(0, column_count - shown_count)
    view.column_count, view.shown_count = column_count, shown_count
  end
  local bar_height = px(10)
  local bar_y = y + h - bar_height - px(1)
  local columns_height = h - bar_height - px(2)
  ui.rect(x0, y, w, h, colors.b_list)
  if mouse.hwheel ~= 0 and ui.inside(x0, y, w, h) then
    view.first = view.first + (mouse.hwheel > 0 and 1 or -1)
    mouse.hwheel = 0
    ui.dirty = true
  end
  view.first = max(0, min(column_count - shown_count, view.first))
  local bar_x, bar_width = x0 + px(4), w - px(8)
  local thumb_x, thumb_width, bar_hit =
    handle_columns_bar(view, column_count, shown_count, bar_x, bar_y, bar_width, bar_height)

  local x = x0
  for i = 1, shown_count do
    local width = column_width(i, shown_count, w, x0 + w - x)
    if i == 1 and shown_count == 2 then
      handle_divider(x + width - px(SCROLLBAR_WIDTH), y + columns_height, w)
    end
    ui.clip(x, y, width, columns_height)
    draw_column(view.first + i, x, y, width, columns_height)
    ui.clip()
    if i > 1 then
      ui.rect(x - 1, y, 1, columns_height, colors.b_list)
    end
    x = x + width
  end

  -- the last row may reach below the columns: the bar is painted over it
  ui.rect(x0, y + columns_height, w, h - columns_height, colors.b_list)
  if DARK then
    ui.box(bar_x, bar_y, bar_width, bar_height - 1, bar_height // 2, colors.b_track)
  else
    ui.rect(x0, bar_y, w, bar_height + px(2), colors.b_track)
    ui.rect(x0, bar_y, w, 1, colors.b_line)
  end
  if thumb_x then
    local thumb_y = bar_y + (bar_height - 1 - px(5)) // 2
    ui.box(thumb_x, thumb_y, thumb_width, px(5), px(2.5), thumb_color(bar_hit))
  end
end

-- ---------------- Loops in the one list ----------------

local LOOP_ICONS = {
  ["Audio Loop"] = "lo_audio",
  ["MIDI Loop"] = "lo_midi",
  ["One-Shot"] = "lo_shot",
}

-- The columns of the table of loops from right to left: {id, title, x, width}; right is where the
-- names end. A narrow panel leaves some away, the name needs its room.
function Library.loop_table_columns(x, w)
  local LEAST_NAME_WIDTH = 84
  -- with less room for the name the hearts and the sign for one's own are in the rows
  local NAME_WIDTH_FOR_SIGNS = 172
  local SIGN_WIDTH = 21
  local wanted = { { "tempo", "Tempo", 48 }, { "bars", "Bars", 40 }, { "key", "Key", 42 } }
  local room = w - px(SCROLLBAR_WIDTH + NAME_X)
  while #wanted > 1 do
    local total = 0
    for _, column in ipairs(wanted) do
      total = total + px(column[3])
    end
    if room - total >= px(LEAST_NAME_WIDTH) then
      break
    end
    table.remove(wanted, 2)
  end
  local columns, right = {}, x + w - px(SCROLLBAR_WIDTH)
  for _, column in ipairs(wanted) do
    local id, title, width = column[1], column[2], px(column[3])
    right = right - width
    room = room - width
    columns[#columns + 1] = { id, title, right, width }
  end
  if room >= px(NAME_WIDTH_FOR_SIGNS) then
    for _, id in ipairs({ "mine", "fav" }) do
      right = right - px(SIGN_WIDTH)
      columns[#columns + 1] = { id, nil, right, px(SIGN_WIDTH) }
    end
  end
  columns.right = right
  return columns
end

local function loop_cell_text(loop, column)
  if column == "tempo" then
    return Loops.tempo_text(loop) or ""
  elseif column == "bars" then
    return Loops.bars_text(loop) or ""
  end
  return Loops.key_name(loop.key) or ""
end

-- Draws tempo, bars and key. Returns where the heart is, or nil without a column for it.
local function draw_loop_cells(loop, columns, y, h, is_chosen, color)
  local heart_x
  for _, column in ipairs(columns) do
    local id, _, x, width = table.unpack(column, 1, 4)
    if id == "fav" then
      heart_x = x + px(2)
    elseif id == "mine" then
      if Library.is_own(loop) then
        ui.icon("b_person", x, y, width, h, 0.6)
      end
    else
      local text = loop_cell_text(loop, id)
      local indent = px(6)
      if id == "key" then
        indent = px(12)
        if text ~= "" then
          ui.icon("lo_chord", x + px(6), y, px(4), h, is_chosen and 0.85 or 0.55)
        end
      end
      ui.text(text, x + indent, y, width - indent, h, TEXT_SIZE, color)
    end
  end
  return heart_x
end

local function draw_loop(loop, hit, is_chosen, x, y, w, h, columns)
  local color = is_chosen and colors.text or colors.b_text
  local small_color = is_chosen and colors.text or colors.lo_small
  if Loops.playing() == loop then
    ui.icon("lo_speaker", x + px(8), y, px(13), h, 0.62)
  else
    ui.icon(LOOP_ICONS[Loops.type_of(loop)], x + px(8), y, px(13), h)
  end
  local right, heart_x
  if columns then
    right = columns.right - px(3)
    heart_x = draw_loop_cells(loop, columns, y, h, is_chosen, small_color)
    if not heart_x and (hit.over or Sounds.favorites()[loop.id]) then
      heart_x = right - px(16)
      right = heart_x - px(2)
    end
  else
    heart_x = x + w - px(44)
    right = heart_x - px(3)
    if Library.is_own(loop) then
      ui.icon("b_person", x + w - px(23), y, px(10), h, 0.6)
    end
  end
  local is_on_heart = handle_mouse(loop, hit, heart_x)
  if heart_x then
    draw_heart(loop, heart_x, y, h, hit.over, is_on_heart)
  end
  local text_x = x + px(NAME_X)
  local small = state.apart[loop.id] or ""
  local room = draw_small_text(loop, small, right, y, right - text_x, h, 36, small_color)
  ui.text(loop.name, text_x, y, room, h, TEXT_SIZE, color)
end

-- ---------------- The one list ----------------

local function draw_sound(entry, hit, is_chosen, x, y, w, h)
  if Library.is_current(entry) then
    draw_current_dot(x + px(3), y, h)
  end
  local icon = "b_tile_sound"
  if entry.fx then
    icon = "b_tile_fx"
  elseif entry.file then
    icon = "b_tile_set"
  end
  ui.icon(icon, x + px(8), y, px(13), h)
  local right, heart_x = x + w - px(27), nil
  if not entry.fx and not entry.file then
    heart_x = x + w - px(44)
  end
  local is_on_heart = handle_mouse(entry, hit, heart_x)
  if heart_x then
    draw_heart(entry, heart_x, y, h, hit.over, is_on_heart)
    right = heart_x - px(3)
  end
  if Library.is_own(entry) then
    ui.icon("b_person", x + w - px(23), y, px(10), h, 0.6)
  end
  local text_x = x + px(NAME_X)
  local small_color = is_chosen and colors.text or colors.b_small
  local room =
    draw_small_text(entry, small_text_of(entry), right, y, right - text_x, h, 44, small_color)
  ui.text(entry.name, text_x, y, room, h, TEXT_SIZE, colors.b_text)
end

function Library.draw_one_list(x, y, w, h)
  local row_height = px(ROW_HEIGHT)
  local columns
  if state.page == "loops" and state.loop_table then
    columns = Library.loop_table_columns(x, w)
  end
  local function draw_rows(scroll)
    for i = 1, -(-h // row_height) do
      local row_y = y + (i - 1) * row_height
      local place = i + scroll
      ui.rect(x, row_y, w, row_height, place % 2 == 1 and colors.row_a or colors.row_b)
      local entry = state.items[place]
      if entry then
        local hit = ui.hit("item_" .. entry.id, x, row_y, w - px(SCROLLBAR_WIDTH), row_height)
        local is_chosen = Library.view().chosen == entry.id
        if is_chosen then
          ui.rect(x, row_y, w, row_height, colors.chosen)
        elseif hit.over then
          ui.rect(x, row_y, w, row_height, colors.hover, 0.04)
        end
        if entry.au then
          draw_loop(entry, hit, is_chosen, x, row_y, w, row_height, columns)
        else
          draw_sound(entry, hit, is_chosen, x, row_y, w, row_height)
        end
      end
    end
  end
  state.list_scroll =
    draw_scrolled("flat", x, y, w, h, #state.items, state.list_scroll, "over", draw_rows)
end
