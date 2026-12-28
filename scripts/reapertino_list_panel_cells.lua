-- Draws what stands in one column of one line. A part of reapertino_panel_lists.lua.
--
-- All functions get: row, column, y and h (the line), ink (its colour), hot (the part of the number
-- under the mouse, nil when the mouse is elsewhere).
return function(panel)
  local r = reaper
  local U, Data, Rows = panel.ui, panel.data, panel.Rows
  local Numbers, Columns, Drag = panel.Numbers, panel.Columns, panel.Drag
  local COLOR, px = U.c, U.px
  local max, min = math.max, math.min
  local Cells = {}

  local TEXT_SIZE = 11
  local HOT_ALPHA = 0.14 -- the light behind a number under the mouse
  local MUTE_LETTER = { 20, 20, 20 }

  -- ---------------- Numbers ----------------

  -- Digits of one width, from the right.
  local function draw_digits(text, right, y, h, color)
    text = tostring(text)
    for i = #text, 1, -1 do
      local letter = text:sub(i, i)
      if letter:find("%d") then
        local width = Columns.digit_width
        U.text(letter, right - width, y, width, h, TEXT_SIZE, color, "c")
        right = right - width
      else
        local width = letter == "." and Columns.point_width or U.width(letter, TEXT_SIZE)
        U.text(letter, right - width, y, width + 1, h, TEXT_SIZE, color)
        right = right - width
      end
    end
  end

  local function draw_hot_box(x, y, w, h, alpha)
    U.box(x, y + px(2), w, h - px(4), px(3), COLOR.hover, alpha or HOT_ALPHA)
  end

  -- A position or a length, its parts side by side.
  local function draw_parts(parts, style, column, y, h, color, hot)
    local x = Columns.numbers_x(column)
    local layout = column.numbers
    for i, slot in ipairs(layout) do
      if hot == i then
        draw_hot_box(x + slot.left - px(1), y, slot.right - slot.left + px(2), h)
      end
      local text = parts[i]
      -- minutes, seconds and frames with a space for the tens
      if style == "clock" and i > 1 and i < 5 then
        text = ("%2d"):format(text)
      end
      draw_digits(text, x + slot.right, y, h, color)
      if i < #layout then
        local sign = style == "clock" and i < 4 and ":" or "."
        U.text(sign, x + slot.right, y, Columns.point_width + px(1), h, TEXT_SIZE, color)
      end
    end
  end

  -- ---------------- Position and length ----------------

  -- Where a line stands while it is dragged.
  local function dragged_start(row)
    local distance = Drag.offset(row, "t")
    if row.k then
      return Data.q(panel.events, row.t + distance)
    elseif panel.page == "signature" and distance ~= 0 then
      -- so many bars
      return Data.step(row.q, 1, distance)
    end
    return row.q + distance
  end

  local function draw_position(row, column, y, h, ink, hot)
    if row.is_key or row.first and panel.page == "signature" then
      return
    end
    local q = dragged_start(row)
    if not row.k then
      q = max(q, 0)
    end
    if row.first and panel.page == "tempo" then
      ink = COLOR.le_quiet
    end
    draw_parts(Numbers.position(q), Numbers.style(), column, y, h, ink, hot)
  end

  local function draw_length(row, column, y, h, ink, hot)
    if row.id and not row.e then
      -- the last marker
      local right = Columns.numbers_x(column) + column.numbers[3].right + px(4)
      U.text("∞", column.x, y, right - column.x, h, 12, COLOR.le_quiet, "r")
      return
    end
    local end_q
    if row.k then
      local distance = Drag.offset(row, "len") + Drag.offset(row, "t")
      end_q = Data.q(panel.events, row.b + distance)
    else
      end_q = row.e + Drag.offset(row, "len") + Drag.offset(row, "t")
    end
    if Columns.meaning(row, column) ~= "len" then
      -- cannot be changed
      ink, hot = COLOR.le_quiet, nil
    end
    local parts = Numbers.length(dragged_start(row), end_q)
    draw_parts(parts, Numbers.style(), column, y, h, ink, hot)
  end

  -- ---------------- The last column of other events ----------------

  local function draw_bend(row, column, y, h, ink, hot)
    local right = Columns.right_edge(column)
    U.text("=", column.x + px(4), y, px(10), h, TEXT_SIZE, COLOR.le_title)
    if hot then
      draw_hot_box(right - px(40), y, px(41), h)
    end
    draw_digits(Data.get(row, "info") + Drag.offset(row, "info"), right, y, h, ink)
  end

  local function draw_content(row, column, y, h, ink)
    U.text(Data.content(row), column.x + px(4), y, column.w - px(8), h, TEXT_SIZE, ink)
  end

  -- The name of a controller, with the arrows of a menu when there is room for both.
  local function draw_controller(row, column, y, h, ink, hot)
    local width = Columns.used_width(column)
    local name = Data.CONTROL[Data.get(row, "num") + Drag.offset(row, "num")] or ""
    local has_arrows = hot or U.width(name, TEXT_SIZE) <= width - px(20)
    local right_margin = has_arrows and px(20) or px(5)
    U.text(name, column.x + px(4), y, width - right_margin, h, TEXT_SIZE, ink)
    if has_arrows then
      U.icon("updown", column.x + width - px(15), y, px(10), h, hot and 1 or 0.45)
    end
  end

  -- Programs count from 1 here, as instruments show them.
  local function draw_program(row, column, y, h)
    local number = Data.get(row, "val") + 1
    local text = "Program " .. number
    if U.width(text, TEXT_SIZE) > column.w - px(7) then
      text = "= " .. number
    end
    U.text(text, column.x + px(4), y, column.w - px(8), h, TEXT_SIZE, COLOR.le_quiet)
  end

  local function draw_length_or_info(row, column, ...)
    local meaning = Columns.meaning(row, column)
    if meaning == "len" or row.e or row.id then
      draw_length(row, column, ...)
    elseif meaning == "info" then
      draw_bend(row, column, ...)
    elseif meaning == "bytes" then
      draw_content(row, column, ...)
    elseif meaning == "controller" then
      draw_controller(row, column, ...)
    elseif row.k == "prog" then
      draw_program(row, column, ...)
    end
  end

  -- ---------------- Other columns of events ----------------

  -- Channel, number and value.
  local function draw_number(row, column, y, h, ink, hot)
    local what = Columns.meaning(row, column)
    if not what then
      return
    end
    local value = Data.get(row, what)
    local distance = Drag.offset(row, what)
    if distance ~= 0 then
      local lowest, highest = Data.limits(panel.events, row, what)
      value = max(lowest, min(highest, value + distance))
    end
    if hot then
      draw_hot_box(column.x + px(2), y, column.w - px(4), h)
    end
    if what == "num" and (row.k == "note" or row.k == "poly") then
      local name = Data.note_name(value)
      U.text(name, column.x, y, column.w - px(5), h, TEXT_SIZE, ink, "r")
    else
      draw_digits(value, column.x + column.w - px(5), y, h, ink)
    end
  end

  local function draw_status(row, column, y, h, ink)
    local name = panel.kind_by_id(row.k).status
    U.text(name, column.x + px(3), y, column.w - px(3), h, TEXT_SIZE, ink)
  end

  local function draw_picture(row, column, y, h, ink)
    local alpha = ink == COLOR.le_quiet and 0.45 or 0.9
    U.icon("le_" .. row.k, column.x, y, column.w, h, alpha)
  end

  local function draw_mute(row, column, y, h, _, hot)
    local x, width = column.x + px(2), px(13)
    if Rows.is_muted(row) then
      U.box(x, y + px(3), width, h - px(6), px(3), COLOR.mute)
      U.text("M", x, y, width, h, 9, MUTE_LETTER, "c")
    elseif hot then
      U.text("M", x, y, width, h, 9, COLOR.le_quiet, "c")
    end
  end

  -- ---------------- Regions and markers ----------------

  local function draw_name(row, column, y, h, ink)
    local name = row.it and Data.region_name(row) or row.name
    if name == "" then
      ink = COLOR.le_quiet
      if row.id then
        name = (row.area and "Arrangement " or "Marker ") .. row.number
      else
        name = "No name"
      end
    end
    U.text(name, column.x + px(5), y, column.w - px(8), h, TEXT_SIZE, ink)
  end

  -- Number and name of the track, in a narrow column only the number.
  local function draw_track(row, column, y, h, ink)
    if not r.ValidatePtr2(0, row.track, "MediaTrack*") then
      return
    end
    if column.w > px(60) then
      local _, name = r.GetSetMediaTrackInfo_String(row.track, "P_NAME", "", false)
      local text = row.track_number .. "  " .. name
      U.text(text, column.x + px(6), y, column.w - px(8), h, TEXT_SIZE, ink)
    else
      draw_digits(row.track_number, column.x + column.w - px(6), y, h, ink)
    end
  end

  -- The arrow that opens a region.
  local function draw_open(row, column, y, h, _, hot)
    if row.is_midi then
      U.icon("le_go", column.x, y, column.w, h, hot and 1 or 0.45)
    end
  end

  -- A wide field for an arrangement marker, a line for a marker.
  local function draw_color(row, column, y, h)
    local red, green, blue = r.ColorFromNative(row.color & 0xFFFFFF)
    local color = { red, green, blue }
    if row.area then
      U.box(column.x + px(4), y + px(5), px(10), h - px(10), px(2), color)
    else
      U.box(column.x + px(7), y + px(4), px(4), h - px(8), px(2), color)
    end
  end

  -- ---------------- Tempo and signature ----------------

  local function draw_bpm(row, column, y, h, ink, hot)
    local digit = Columns.digit_width
    local right = Columns.right_edge(column)
    local bpm = max(Data.SLOWEST, min(Data.FASTEST, row.bpm + Drag.offset(row, "bpm")))
    if hot then
      -- three digits in front of the point, four behind it
      local count, left = 4, right - 4 * digit
      if hot == 1 then
        count, left = 3, left - Columns.point_width - 3 * digit
      end
      draw_hot_box(left - px(1), y, count * digit + px(2), h)
    end
    draw_digits(("%.4f"):format(bpm), right, y, h, ink)
  end

  local function draw_curve(row, column, y, h, _, hot)
    local alpha = 0.4
    if hot then
      alpha = 1
    elseif row.line then
      alpha = 0.9
    end
    U.icon(row.line and "le_ramp" or "le_step", column.x, y, column.w, h, alpha)
  end

  local function draw_clock(row, column, y, h, ink)
    local distance = Drag.offset(row, "t")
    local time = row.t
    if distance ~= 0 then
      time = Data.time(max(0, row.q + distance))
    end
    draw_parts(Data.clock(time), "clock", column, y, h, ink)
  end

  local function draw_type(row, column, y, h, ink)
    local name = row.is_key and "Key" or "Time"
    U.text(name, column.x + px(5), y, column.w - px(6), h, TEXT_SIZE, ink)
  end

  -- The key, or a time signature like 7/8.
  local function draw_value(row, column, y, h, ink, hot)
    local x, width = column.x, Columns.used_width(column)
    if row.is_key then
      U.text(Data.KEYS[Data.key()], x + px(8), y, column.w - px(28), h, TEXT_SIZE, ink)
    else
      if hot then
        draw_hot_box(x + px(3), y, width - px(24), h, 0.10)
      end
      local numerator = max(1, row.n + Drag.offset(row, "value"))
      local numerator_width = max(2, #tostring(numerator)) * Columns.digit_width
      draw_digits(numerator, x + px(8) + numerator_width, y, h, ink)
      U.text("/" .. row.d, x + px(10) + numerator_width, y, px(34), h, TEXT_SIZE, ink)
    end
    U.icon("updown", x + width - px(17), y, px(10), h, 0.6)
  end

  -- ---------------- One cell ----------------

  local DRAW = {
    position = draw_position,
    length = draw_length_or_info,
    number = draw_number,
    status = draw_status,
    picture = draw_picture,
    mute = draw_mute,
    name = draw_name,
    track = draw_track,
    open = draw_open,
    color = draw_color,
    bpm = draw_bpm,
    curve = draw_curve,
    clock = draw_clock,
    type = draw_type,
    value = draw_value,
  }

  -- The field that is typed in. A position needs more room than a narrow column has.
  local function draw_typing(row, column, y, h)
    local meaning = Columns.meaning(row, column)
    local x, width = column.x + px(2), column.w - px(4)
    if (meaning == "t" or meaning == "len") and width < px(74) then
      x = max(px(2), column.x + column.w - px(78))
      width = px(76)
    end
    U.box(x, y + 1, width, h - 2, px(3), COLOR.b_field)
    local is_text = meaning == "name" or meaning == "bytes"
    local side = not is_text and "r" or nil
    U.typing("cell", x + px(3), y, width - px(6), h, TEXT_SIZE, COLOR.text, side)
  end

  function Cells.draw(row, column, y, h, ink, hot)
    if panel.Typing.is_typed(row, column) then
      draw_typing(row, column, y, h)
    else
      DRAW[column.cell](row, column, y, h, ink, hot)
    end
  end

  return Cells
end
