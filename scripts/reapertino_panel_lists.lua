-- List Editors: Event, Marker, Tempo and Signature as lists of exact numbers, as in Logic. This
-- file is the window: it draws the list and passes on what the mouse does in it.
--
-- The event list shows the regions of the project, or the events of one region. Numbers are dragged
-- up and down, each part by itself, or typed after a double-click. A change counts for all selected
-- lines and is one undo step.
--
-- The parts, each does one thing with the shared table "panel":
--   reapertino_list_panel_state.lua    the table: settings, what is shown, what is going on
--   reapertino_list_panel_rows.lua     reads the lines, selects them, follows REAPER
--   reapertino_list_panel_numbers.lua  positions and lengths as bars or as time
--   reapertino_list_panel_edits.lua    what is done with the selected lines, one undo step each
--   reapertino_list_panel_columns.lua  which columns there are and how wide they are
--   reapertino_list_panel_drag.lua     dragging a number
--   reapertino_list_panel_typing.lua   typing a number or a name
--   reapertino_list_panel_menus.lua    what stands in the menus
--   reapertino_list_panel_input.lua    clicks on a line and keys
--   reapertino_list_panel_cells.lua    draws one number or name
--   reapertino_list_panel_bars.lua     draws tabs, menus, buttons and the line at the bottom
-- What the lists contain and how the project is changed: reapertino_list_data.lua. The toolkit for
-- windows: reapertino_ui.lua.
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")

-- ---------------- The parts ----------------

local panel = dofile(HERE .. "reapertino_list_panel_state.lua")

-- Each file returns a function that gets the table "panel" and returns the functions of the part.
local function load_part(name)
  return dofile(HERE .. "reapertino_list_panel_" .. name .. ".lua")(panel)
end

local U = panel.ui
-- letters as large as in the theme, see reapertino_ui.lua
U.em = true

-- In this order: a part uses those above it.
panel.Rows = load_part("rows")
panel.Numbers = load_part("numbers")
panel.Edits = load_part("edits")
panel.Columns = load_part("columns")
panel.Drag = load_part("drag")
panel.Typing = load_part("typing")
panel.Menus = load_part("menus")
panel.Input = load_part("input")
panel.Cells = load_part("cells")
panel.Bars = load_part("bars")

local Data, Rows, Columns, Drag = panel.data, panel.Rows, panel.Columns, panel.Drag
local Typing, Input, Cells, Bars = panel.Typing, panel.Input, panel.Cells, panel.Bars
local Mouse, COLOR, px = U.mouse, U.c, U.px
local floor, max, min, abs = math.floor, math.max, math.min, math.abs

-- ---------------- Sizes ----------------
-- All in pixels at 100 percent.

local PANEL_WIDTH, PANEL_HEIGHT = 300, 900 -- when it opens for the first time
local ROW_HEIGHT = 20
local HEAD_HEIGHT = 21
local SCROLLBAR_WIDTH, SCROLLBAR_THUMB = 10, 5
-- in a panel that is lower than this the filter buttons, then the line at the bottom are left out
local HEIGHT_FOR_FILTERS, HEIGHT_FOR_FOOT = 330, 230

local ROWS_PER_WHEEL_STEP = 3
local WHEEL_STEP = 120 -- what REAPER gives for one step of the wheel
local PLAYHEAD_COLOR = { 255, 255, 255 }

-- ---------------- The list ----------------

local function draw_head(y)
  local h = px(HEAD_HEIGHT)
  U.rect(0, y, U.w, h, COLOR.b_list)
  U.rect(0, y + h - 1, U.w, 1, COLOR.le_under)
  for i, column in ipairs(panel.columns) do
    if i > 1 then
      U.rect(column.x, y + px(4), 1, h - px(8), COLOR.le_sep)
    end
    local width = Columns.used_width(column) - px(3)
    U.text(column.title, column.x + px(2), y, width, h - 1, 10, COLOR.le_title, "c")
  end
  return y + h
end

-- Mouse and wheel on the lines. Returns the line under the mouse (its index, it may lie below the
-- last one) and the column, both nil when the mouse is elsewhere.
local function handle_mouse(y, w, h)
  local mouse = U.hit("list", 0, y, w, h)
  if Mouse.wheel ~= 0 and U.inside(0, y, U.w, h) then
    local direction = Mouse.wheel > 0 and 1 or -1
    local steps = max(1, abs(Mouse.wheel) // WHEEL_STEP)
    Rows.scroll_to(Rows.scroll() - ROWS_PER_WHEEL_STEP * direction * steps)
    Mouse.wheel = 0
  end
  -- the window may have another height now
  Rows.scroll_to(Rows.scroll())

  local index = 0
  if mouse.over or mouse.press then
    index = (Mouse.y - y) // px(ROW_HEIGHT) + 1 + Rows.scroll()
  end
  local column = Columns.at(Mouse.x)

  if mouse.press or mouse.right then
    if U.edit then
      U.finish(true)
    end
    if panel.rows[index] then
      if mouse.press then
        Input.press(index, column, mouse.double)
      else
        Input.right_click(index)
      end
    end
  elseif mouse.held and mouse.moved and panel.drag then
    Drag.move(mouse.dy)
  end
  if mouse.release then
    if panel.drag and panel.drag.steps ~= 0 then
      Drag.drop()
    else
      panel.drag = nil
      if mouse.click then
        Input.click(panel.rows[index], column)
      end
    end
  end
  if mouse.over then
    return index, column
  end
end

-- The part of a number that is lit: the dragged one, else the one under the mouse.
local function hot_part(row, column, is_under_mouse)
  local drag = panel.drag
  if drag then
    local is_dragged = column.key == drag.what or drag.what == "info" and column.key == "len"
    return row == drag.row and is_dragged and drag.part or nil
  end
  if is_under_mouse and not U.edit and Columns.meaning(row, column) then
    return Columns.part_at(row, column, Mouse.x)
  end
end

-- Muted lines and events that the region does not play are grey.
local function ink_of(row, is_selected)
  local is_quiet = Rows.is_muted(row) or row.k and not Data.heard(panel.events, row.t)
  if not is_quiet then
    return COLOR.le_value
  elseif is_selected then
    return COLOR.b_path
  end
  return COLOR.le_quiet
end

local function draw_rows(y, w, h, index_under_mouse, column_under_mouse)
  local row_height, first = px(ROW_HEIGHT), Rows.scroll()
  U.clip(0, y, w, h)
  for i = 0, h // row_height do
    local index, row_y = first + i + 1, y + i * row_height
    local row = panel.rows[index]
    local is_selected = row and Rows.is_selected(row)
    local color = index % 2 == 1 and COLOR.row_a or COLOR.row_b
    if is_selected then
      color = COLOR.le_pick
    end
    U.rect(0, row_y, U.w, min(row_height, y + h - row_y), color)
    if row then
      local ink = ink_of(row, is_selected)
      for _, column in ipairs(panel.columns) do
        local is_under_mouse = index == index_under_mouse and column == column_under_mouse
        local hot = hot_part(row, column, is_under_mouse)
        Cells.draw(row, column, row_y, row_height, ink, hot)
      end
    end
  end
  local playhead_row = panel.playhead_row
  if playhead_row and playhead_row >= first and playhead_row <= first + panel.visible_rows then
    local line_y = max(y, y + (playhead_row - first) * row_height - 1)
    U.rect(0, line_y, U.w, max(1, px(1)), PLAYHEAD_COLOR)
  end
  U.clip()
end

-- Tells why the list is empty.
local function draw_empty_hint(y)
  local list = panel.list()
  local text = "No markers. + creates one at the playhead."
  if list == "events" then
    text = "No events in this region. + creates one at the playhead."
    if #panel.events.rows > 0 then
      text = "All events of this region are filtered out."
    end
  elseif list == "regions" then
    text = "No regions in this project."
    if panel.selected_tracks_only then
      text = "No regions on the selected tracks."
    end
  end
  local width = U.w - px(40)
  for i, line in ipairs(U.wrap(text, 11, width, 4)) do
    local line_y = y + px(14) + (i - 1) * px(16)
    U.text(line, px(20), line_y, width, px(16), 11, COLOR.b_hint, "c")
  end
end

-- the first line shown when the scroll bar was pressed
local scroll_at_press

local function draw_scrollbar(y, h)
  local count, visible = #panel.rows, panel.visible_rows
  local x, w = U.w - px(SCROLLBAR_WIDTH), px(SCROLLBAR_WIDTH)
  local thumb_height = max(px(24), floor(h * visible / count))
  local room, hidden_rows = h - thumb_height, count - visible
  local function thumb_y()
    return y + floor(room * Rows.scroll() / hidden_rows + 0.5)
  end
  local function scroll_by_pixels(from, pixels)
    Rows.scroll_to(floor(from + pixels / max(1, room) * hidden_rows + 0.5))
  end

  local before = Rows.scroll()
  local mouse = U.hit("bar", x, y, w, h)
  if mouse.press then
    -- beside the thumb: it jumps there
    if Mouse.y < thumb_y() or Mouse.y >= thumb_y() + thumb_height then
      scroll_by_pixels(0, Mouse.y - y - thumb_height / 2)
      U.dirty = true
    end
    scroll_at_press = Rows.scroll()
  elseif mouse.held and scroll_at_press then
    scroll_by_pixels(scroll_at_press, mouse.dy)
    if Rows.scroll() ~= before then
      U.dirty = true
    end
  end

  local color = COLOR.b_thumb
  if mouse.held then
    color = COLOR.b_path
  elseif mouse.over then
    color = COLOR.b_mark
  end
  local thumb = px(SCROLLBAR_THUMB)
  local thumb_x = x + (w - thumb) // 2
  U.box(thumb_x, thumb_y() + px(1), thumb, thumb_height - px(2), px(2.5), color)
end

local function draw_list(y, h)
  local w = U.w - px(SCROLLBAR_WIDTH)
  panel.visible_rows = max(1, h // px(ROW_HEIGHT))
  local index, column = handle_mouse(y, w, h)
  draw_rows(y, w, h, index, column)
  if #panel.rows == 0 then
    draw_empty_hint(y)
  elseif #panel.rows > panel.visible_rows then
    draw_scrollbar(y, h)
  end
end

-- ---------------- The window ----------------

local function draw()
  -- a click anywhere in the panel leaves it the keyboard: after a filter button, Ctrl+A and Delete
  -- are for the list, never for the regions
  if Mouse.pressed then
    U.keep = true
  end
  gfx.setcursor(0)
  Typing.check()
  Drag.check()
  if not panel.contents then
    Rows.load()
  end

  local y = Bars.tabs(0)
  y = Bars.menus(y)
  if panel.page == "event" and panel.show_filters and U.h >= px(HEIGHT_FOR_FILTERS) then
    y = Bars.filters(y)
  elseif panel.list() == "events" then
    y = Bars.hidden_kinds(y)
  end
  y = Bars.create(y)
  -- a button may have changed what is shown
  if not panel.contents then
    Rows.load()
  end

  local foot_height = 0
  if U.h >= px(HEIGHT_FOR_FOOT) then
    foot_height = px(Bars.FOOT_HEIGHT)
  end
  U.note_hit(U.h - foot_height)
  Columns.lay_out(U.w - px(SCROLLBAR_WIDTH))
  y = draw_head(y)
  local list_height = U.h - foot_height - y
  if list_height > 0 then
    draw_list(y, list_height)
  end
  if foot_height > 0 then
    Bars.foot()
  end
  U.note_draw()
  if not panel.contents then
    U.dirty = true
  end
end

-- ---------------- What goes on elsewhere ----------------

local next_load_time = 0

-- A long list is not read again and again while faders move: after reading it rests six times as
-- long as the reading took. started: when this round began
local function load_when_changed(started)
  local may_load = not panel.contents or started >= next_load_time
  if may_load and panel.contents ~= Rows.contents_now() then
    Rows.load()
    local finished = r.time_precise()
    next_load_time = finished + 6 * (finished - started)
  end
end

local function follow_playhead()
  local row = Rows.count_before(panel.Edits.playhead())
  if row == panel.playhead_row then
    return
  end
  panel.playhead_row = row
  local is_playing = r.GetPlayState() & 1 == 1
  local is_busy = panel.drag or U.edit
  if panel.follow_playhead and is_playing and row and row > 0 and not is_busy then
    -- out of sight: into the middle of the list
    local first = Rows.scroll()
    Rows.reveal(row, row <= first or row > first + panel.visible_rows)
  end
end

-- Called in every round. The window is drawn again when the returned text is another one.
local function look_around()
  local started = r.time_precise()
  if panel.drag and panel.drag.project ~= r.EnumProjects(-1) then
    Drag.cancel()
  end
  if not panel.drag then
    Rows.follow_reaper()
    Rows.pass_selection_to_editor()
    load_when_changed(started)
  end
  follow_playhead()
  return (panel.contents or "") .. " " .. tostring(panel.playhead_row)
end

-- L.lists in reapertino_core.lua leaves the name of a page here when its action was called.
local function show_requested_page()
  local page = r.GetExtState("ReaPertinoLive", "ListsPage")
  if page == "" then
    return
  end
  r.DeleteExtState("ReaPertinoLive", "ListsPage", false)
  Rows.show_page(page)
  U.focus()
  U.keep = true
  U.dirty = true
end

-- ---------------- Start ----------------

Rows.load()
U.run({
  name = "lists",
  title = "List Editors",
  command = "LISTS",
  w = PANEL_WIDTH,
  h = PANEL_HEIGHT,
  dock = 2,
  draw = draw,
  signature = look_around,
  key = Input.key,
  step = show_requested_page,
})
