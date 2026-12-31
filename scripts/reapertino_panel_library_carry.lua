-- Carrying a loop from the library panel into the tracks. A panel cannot start a drag of the
-- system, so the panel looks where the mouse is until the button goes up. The picture of the
-- region is the mouse pointer itself: it stands where the region will be, also over the windows of
-- REAPER, with the track and the bar below it. For that the panel writes pointer files (.cur) into
-- the folder Cursors of REAPER's resource path and deletes them afterwards.
--
-- state.carried, while a loop is carried:
--   loop          what is carried
--   since         when it began; nil: carrying has not begun yet
--   is_cancelled  Escape was pressed
--   width, height, rows   the picture of the region, see read_pixels
--   labels        text -> its picture
--   why_not       track -> why the loop cannot go there, or false
--   files         what a pointer shows -> name of its file
--   file_count    how many pointer files were written
--   pointer       name of the file that is shown
local Library = ...
local r = reaper
local ui, Loops = Library.ui, Library.Loops
local state = Library.state
local mouse, px = ui.mouse, ui.px
local floor, max, min = math.floor, math.max, math.min

-- "Options: Toggle snapping"
local ACTION_SNAP = 1157
local CURSOR_NORMAL = 32512 -- for gfx.setcursor

local POINTER_FOLDER = r.GetResourcePath() .. "/Cursors"
local CANVAS = 8 -- gfx picture to draw in

-- size of a pointer in pixels, and where its tip is
local POINTER_WIDTH, TIP_X, TIP_Y = 248, 52, 4
-- the region: its limits, and how solid it is (0 to 255)
local REGION_HEIGHT, LEAST_REGION_WIDTH, MOST_REGION_WIDTH, REGION_ALPHA = 34, 24, 146, 232
-- where the region begins, right of the tip, when it has no place yet
local REGION_OFFSET = 10

local AUDIO_COLOR, MIDI_COLOR = { 52, 120, 212 }, { 58, 166, 85 }
local WHITE = { 255, 255, 255 }

-- X is black, a dot white
local ARROW = {
  "X",
  "XX",
  "X.X",
  "X..X",
  "X...X",
  "X....X",
  "X.....X",
  "X......X",
  "X.......X",
  "X........X",
  "X.....XXXXX",
  "X..X..X",
  "X.X X..X",
  "XX  X..X",
  "X    X..X",
  "     X..X",
  "      XX",
}

-- A pixel is four bytes: blue, green, red, how solid.
local CLEAR_PIXEL, BLACK_PIXEL, WHITE_PIXEL = "\0\0\0\0", "\0\0\0\255", "\255\255\255\255"

-- ---------------- Pictures ----------------

-- Begins a picture of this size. Afterwards gfx.dest has to be set back.
local function begin_picture(w, h)
  gfx.dest = CANVAS
  gfx.setimgdim(CANVAS, -1, -1)
  gfx.setimgdim(CANVAS, w, h)
end

-- The picture as rows of pixels, from row 0 on; its corners are left out.
local function read_pixels(w, h, alpha)
  local rows = {}
  for y = 0, h - 1 do
    local pixels = {}
    for x = 0, w - 1 do
      gfx.x, gfx.y = x, y
      local red, green, blue = gfx.getpixel()
      local is_corner = (x == 0 or x == w - 1) and (y == 0 or y == h - 1)
      pixels[#pixels + 1] = string.char(
        floor(blue * 255 + 0.5),
        floor(green * 255 + 0.5),
        floor(red * 255 + 0.5),
        is_corner and 0 or alpha
      )
    end
    rows[y] = table.concat(pixels)
  end
  return rows
end

local function draw_region_peaks(wave, w, top, h)
  local highs, lows, loudest = wave.hi, wave.lo, 0.02
  for i = 1, #highs do
    loudest = max(loudest, highs[i], -lows[i])
  end
  for x = 2, w - 3 do
    local i = floor(x * #highs / w) + 1
    local y1 = floor(top + h / 2 * (1 - highs[i] / loudest))
    local y2 = floor(top + h / 2 * (1 - lows[i] / loudest))
    ui.rect(x, y1, 1, max(1, y2 - y1), WHITE, 0.85)
  end
end

local function draw_region_notes(wave, w, top, h)
  local lowest, highest = 127, 0
  for _, note in ipairs(wave.notes) do
    lowest, highest = min(lowest, note[3]), max(highest, note[3])
  end
  local beats = max(1, wave.beats)
  for _, note in ipairs(wave.notes) do
    local start, length, pitch = note[1], note[2], note[3]
    local x = 1 + floor(start / beats * (w - 2))
    local y = top + floor((h - px(2)) * (highest - pitch) / max(1, highest - lowest))
    local width = max(2, min(w - 1 - x, floor(length / beats * (w - 2))))
    ui.rect(x, y, width, px(1), WHITE, 0.9)
  end
end

-- Draws the region as wide as it will be in the arrange window.
local function make_region_picture(carried)
  local loop = carried.loop
  local _, length = Loops.fit(loop, Loops.playhead())
  local true_width = floor(length * r.GetHZoomLevel() + 0.5)
  local w = max(px(LEAST_REGION_WIDTH), min(MOST_REGION_WIDTH, true_width))
  local h = min(px(REGION_HEIGHT), 60)
  local color = loop.midi and MIDI_COLOR or AUDIO_COLOR
  local function shade(change)
    local shaded = {}
    for i = 1, 3 do
      shaded[i] = max(0, min(255, color[i] + change))
    end
    return shaded
  end
  local old_dest = gfx.dest
  begin_picture(w, h)
  ui.rect(0, 0, w, h, shade(-50))
  ui.rect(1, 1, w - 2, h - 2, color)
  ui.rect(1, 1, w - 2, px(13), shade(-24))
  ui.text(loop.name, px(4), 0, w - px(6), px(14), 10, WHITE)
  local wave, top, wave_height = Loops.wave(loop), px(15), h - px(17)
  if wave and wave.hi then
    draw_region_peaks(wave, w, top, wave_height)
  elseif wave and wave.notes then
    draw_region_notes(wave, w, top, wave_height)
  end
  carried.width, carried.height = w, h
  carried.rows = read_pixels(w, h, REGION_ALPHA)
  gfx.dest = old_dest
end

-- The picture of a text of up to two lines, as rows of pixels.
local function label_picture(carried, text, is_warning)
  local rows = carried.labels[text]
  if rows then
    return rows
  end
  local LINE_HEIGHT = 13
  local lines = ui.wrap(text, 10, POINTER_WIDTH - TIP_X - px(16), 2)
  local w = 0
  for _, line in ipairs(lines) do
    w = max(w, ui.width(line, 10))
  end
  w = min(POINTER_WIDTH - TIP_X - 4, w + px(12))
  local h = #lines * px(LINE_HEIGHT) + px(5)
  local old_dest = gfx.dest
  begin_picture(w, h)
  ui.rect(0, 0, w, h, { 0, 0, 0 })
  ui.rect(1, 1, w - 2, h - 2, is_warning and { 92, 30, 28 } or { 44, 45, 47 })
  for i, line in ipairs(lines) do
    local y = px(2) + (i - 1) * px(LINE_HEIGHT)
    ui.text(line, px(6), y, w - px(8), px(LINE_HEIGHT), 10, { 240, 240, 240 })
  end
  rows = read_pixels(w, h, 255)
  gfx.dest = old_dest
  carried.labels[text] = rows
  return rows
end

-- ---------------- Pointer files ----------------

-- Puts pixels over a row of the pointer, beginning at x.
local function lay_over(row, x, pixels)
  x = max(0, x)
  pixels = pixels:sub(1, 4 * (POINTER_WIDTH - x))
  return row:sub(1, 4 * x) .. pixels .. row:sub(4 * x + #pixels + 1)
end

local function lay_arrow_over(row, arrow_row)
  local pixels = {}
  for i = 1, #arrow_row do
    local letter = arrow_row:sub(i, i)
    if letter == "X" then
      pixels[i] = BLACK_PIXEL
    elseif letter == "." then
      pixels[i] = WHITE_PIXEL
    else
      local start = 4 * (TIP_X + i - 1)
      pixels[i] = row:sub(start + 1, start + 4)
    end
  end
  return lay_over(row, TIP_X, table.concat(pixels))
end

-- The whole pointer as one text; the rows of the file go from the bottom to the top.
local function pointer_pixels(carried, region_x, label, h)
  local label_x = TIP_X + (region_x and max(0, region_x) or 12)
  local label_y = (region_x and carried.height or 20) + 8
  local empty_row = CLEAR_PIXEL:rep(POINTER_WIDTH)
  local rows = {}
  for y = 0, h - 1 do
    local row = empty_row
    if region_x and carried.rows[y - 2] then
      row = lay_over(row, TIP_X + region_x, carried.rows[y - 2])
    end
    if label and label[y - label_y] then
      row = lay_over(row, label_x, label[y - label_y])
    end
    local arrow_row = ARROW[y - TIP_Y + 1]
    if arrow_row then
      row = lay_arrow_over(row, arrow_row)
    end
    rows[h - y] = row
  end
  return table.concat(rows)
end

-- Windows' format of a pointer with one picture. Returns false if it cannot be written.
local function write_pointer(path, pixels, h)
  local HEADER_SIZE, PLANES, BITS = 40, 1, 32
  -- the format has the height of the picture and of its mask together
  local header = string.pack(
    "<I4i4i4I2I2I4I4i4i4I4I4",
    HEADER_SIZE,
    POINTER_WIDTH,
    2 * h,
    PLANES,
    BITS,
    0,
    0,
    0,
    0,
    0,
    0
  )
  -- one bit for each pixel, in groups of 32
  local mask = ("\0"):rep((POINTER_WIDTH + 31) // 32 * 4 * h)
  local picture = header .. pixels .. mask
  local TYPE_POINTER, PICTURE_COUNT, PICTURE_START = 2, 1, 22
  local directory = string.pack(
    "<I2I2I2BBBBI2I2I4I4",
    0,
    TYPE_POINTER,
    PICTURE_COUNT,
    POINTER_WIDTH & 255,
    h & 255,
    0,
    0,
    TIP_X,
    TIP_Y,
    #picture,
    PICTURE_START
  )
  local file = io.open(path, "wb")
  if not file then
    return false
  end
  file:write(directory, picture)
  file:close()
  return true
end

-- The name of the pointer with the region beginning at region_x (from the tip of the arrow; nil:
-- without a region) and a text below it. nil if it cannot be written.
local function pointer_file(carried, region_x, text, is_warning)
  local id = tostring(region_x) .. text
  if carried.files[id] then
    return carried.files[id]
  end
  local label = text ~= "" and label_picture(carried, text, is_warning) or nil
  local h = 8 + carried.height + px(5 + 26)
  local pixels = pointer_pixels(carried, region_x, label, h)
  carried.file_count = carried.file_count + 1
  local milliseconds = floor(carried.since * 1000) % 1000000000
  local name = ("reapertino_loop_%d_%d"):format(milliseconds, carried.file_count)
  if not write_pointer(POINTER_FOLDER .. "/" .. name .. ".cur", pixels, h) then
    return nil
  end
  carried.files[id] = name
  return name
end

local function delete_pointers(carried)
  for _, name in pairs(carried.files or {}) do
    os.remove(POINTER_FOLDER .. "/" .. name .. ".cur")
  end
  os.remove(POINTER_FOLDER) -- only goes when it is empty
end

r.atexit(function()
  if state.carried then
    delete_pointers(state.carried)
  end
end)

-- ---------------- Under the mouse ----------------

-- The arrange window and its left, top, right and bottom, or nothing without SWS.
local function arrange_window()
  if not r.BR_Win32_FindWindowEx then
    return
  end
  local SCROLLBAR = 18
  local main_window = r.BR_Win32_HwndToString(r.GetMainHwnd())
  local window = r.BR_Win32_FindWindowEx(main_window, "0", "REAPERTrackListWindow", "", true, false)
  if not window then
    return
  end
  local ok, left, top, right, bottom = r.BR_Win32_GetWindowRect(window)
  if ok then
    -- top and bottom may be the other way round
    return window, left, min(top, bottom), right - SCROLLBAR, max(top, bottom) - SCROLLBAR
  end
end

-- Is the empty space below the tracks under the mouse, and no other window over it?
local function is_over_empty_arrange(x, y)
  local window, left, top, right, bottom = arrange_window()
  return window
    and x >= left
    and x < right
    and y >= top
    and y < bottom
    and r.BR_Win32_WindowFromPoint(x, y) == window
end

-- Live Loops is another script. It tells where its window is on the screen as "left top right bottom",
-- and takes what is dropped there (reapertino_panel_live_commands.lua)
local LIVE = "ReaPertinoLive"

local function is_over_live_loops(x, y)
  local left, top, right, bottom = r.GetExtState(LIVE, "window"):match("^(%S+) (%S+) (%S+) (%S+)$")
  if not left then
    return false
  end
  return x >= tonumber(left) and x < tonumber(right) and y >= tonumber(top) and y < tonumber(bottom)
end

local function drop_into_live_loops(loop)
  local x, y = r.GetMousePosition()
  local lines = { "x=n:" .. x, "y=n:" .. y }
  for name, value in pairs(loop) do
    local kind = type(value)
    if kind == "string" or kind == "number" or kind == "boolean" then
      lines[#lines + 1] = ("%s=%s:%s"):format(name, kind:sub(1, 1), value)
    end
  end
  r.SetExtState(LIVE, "dropped", table.concat(lines, "\n"), false)
end

-- What is under the mouse, or nil when the loop cannot be dropped there:
--   is_live    the grid of Live Loops, then only why_not and text are there too
--   track      nil: a new track
--   position   where the region would begin
--   x          pixels from the mouse to the place it snaps to; nil over the track list
--   why_not    why the track cannot take the loop
--   text       what the pointer says
local function find_target(carried)
  local is_in_panel = mouse.x >= 0 and mouse.y >= 0 and mouse.x < ui.w and mouse.y < ui.h
  if is_in_panel then
    return nil
  end
  local x, y = r.GetMousePosition()
  if is_over_live_loops(x, y) then
    local why_not = carried.loop.midi and "This is a MIDI loop. Cells play audio." or nil
    return { is_live = true, why_not = why_not, text = why_not or "Cell in Live Loops" }
  end
  local track, what = r.GetThingFromPoint(x, y)
  what = what or ""
  local target = { track = track }
  if track and what:match("^tcp") then
    target.position = Loops.here()
  else
    local is_in_arrange
    if track then
      is_in_arrange = what:match("^arrange") or what:match("^env")
    else
      is_in_arrange = what == "" and is_over_empty_arrange(x, y)
    end
    if not is_in_arrange then
      return nil
    end
    local time = r.GetSet_ArrangeView2(0, false, x, x + 1, 0, 0)
    target.position = max(0, time)
    if r.GetToggleCommandState(ACTION_SNAP) == 1 then
      target.position = max(0, r.SnapToGrid(0, target.position))
    end
    target.x = floor((target.position - time) * r.GetHZoomLevel() + 0.5)
  end
  if track then
    if carried.why_not[track] == nil then
      carried.why_not[track] = Loops.why_not(track, carried.loop) or false
    end
    target.why_not = carried.why_not[track] or nil
  end
  target.text = target.why_not or Library.place_text(track, target.position)
  return target
end

-- ---------------- Carrying ----------------

local function begin(carried)
  carried.since = r.time_precise()
  carried.why_not, carried.files, carried.labels, carried.file_count = {}, {}, {}, 0
  make_region_picture(carried)
  r.RecursiveCreateDirectory(POINTER_FOLDER, 0)
end

-- a loop was dropped: the keyboard goes to the tracks then, Delete removes the new region
local has_dropped = false

local function drop(carried, target)
  state.carried = nil
  ui.dirty = true
  gfx.setcursor(0)
  delete_pointers(carried)
  r.DeleteExtState(LIVE, "carried", false)
  if carried.is_cancelled or not target then
    Library.stop_playing()
  elseif target.why_not then
    Library.stop_playing()
    ui.say(target.why_not, true)
  elseif target.is_live then
    Library.stop_playing()
    drop_into_live_loops(carried.loop)
  elseif Library.drop_loop(carried.loop, target.track, target.position) then
    ui.keep = nil
    has_dropped = true
  end
end

function Library.cancel_carrying()
  state.carried.is_cancelled = true
  mouse.held = nil
  ui.dirty = true
end

-- Shows the pointer; nothing before carrying has begun.
function Library.show_pointer()
  local carried = state.carried
  if carried and carried.since then
    gfx.setcursor(CURSOR_NORMAL, carried.pointer)
  end
end

-- Where the region begins in the pointer, or nil without a region: the track cannot take it.
local function region_offset(target)
  if not target then
    return REGION_OFFSET
  elseif target.why_not then
    return nil
  end
  local x = target.x or REGION_OFFSET
  if x < -TIP_X or x > 120 then
    return 0
  end
  return x
end

-- Goes on carrying, each time the panel runs.
function Library.step_carrying()
  local carried = state.carried
  if not carried then
    return
  end
  if not carried.since then
    begin(carried)
  end
  local target
  if not carried.is_cancelled then
    target = find_target(carried)
  end
  if carried.is_cancelled or not mouse.down then
    drop(carried, target)
    return
  end
  r.SetExtState(LIVE, "carried", target and target.is_live and "1" or "", false)
  local text = target and target.text or ""
  local is_warning = target and target.why_not
  carried.pointer = pointer_file(carried, region_offset(target), text, is_warning)
  Library.show_pointer()
end

function Library.step_dropped()
  if has_dropped then
    local TRACKS = 1
    has_dropped = false
    r.SetCursorContext(TRACKS, nil)
  end
end
