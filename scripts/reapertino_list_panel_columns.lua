-- The columns of the list editors: which there are, how wide they are, and which number stands
-- under the mouse. A part of reapertino_panel_lists.lua. What is drawn in them:
-- reapertino_list_panel_cells.lua.
--
-- A narrow panel leaves out what can be missed: the first plan that fits is taken.
return function(panel)
  local U, Data = panel.ui, panel.data
  local Numbers = panel.Numbers
  local px = U.px
  local max, min = math.max, math.min
  local Columns = {}

  local TEXT_SIZE = 11
  -- left and right of the numbers in a column
  local MARGIN = 4
  -- under this width of the panel only two digits for the bars, if the project does not need more
  local NARROW_PANEL = 250

  -- The width of a digit and of the point between numbers. All digits are as wide as the widest, so
  -- that they stand below each other.
  Columns.digit_width = 0
  Columns.point_width = 0
  -- how many digits the number of a bar gets
  local bar_digits = 3

  -- ---------------- Numbers with several parts ----------------

  local measured_scale
  local function measure_digits()
    if measured_scale == U.k then
      return
    end
    measured_scale = U.k
    local widest = 0
    for digit = 0, 9 do
      widest = max(widest, U.width(tostring(digit), TEXT_SIZE))
    end
    Columns.digit_width = widest
    Columns.point_width = max(U.width(".", TEXT_SIZE), U.width(":", TEXT_SIZE))
  end

  -- Where the parts of a position or a length stand: a list of {left, right}, and width.
  -- first_digits: digits of the first part, when it is not as usual. tight: closer together
  local function number_layout(style, first_digits, tight)
    local digits, gap
    if style == "clock" then
      digits, gap = { first_digits or 2, 2, 2, 2, 2 }, 1
    else
      local needed = panel.digits
      digits, gap = { first_digits or bar_digits, needed.beat, needed.division, 3 }, 2
    end
    local layout, x = {}, 0
    for i, count in ipairs(digits) do
      if i > 1 then
        x = x + Columns.point_width
        if not tight then
          x = x + px(gap)
        end
      end
      local right = x + count * Columns.digit_width
      layout[i] = { left = x, right = right }
      x = right
    end
    layout.width = x
    return layout
  end

  local function width_with_margins(layout)
    return layout.width + 2 * px(MARGIN)
  end

  -- ---------------- One plan for each list ----------------
  -- A column: {key, title, cell (how it is drawn), width, numbers (its layout), most (it does not
  -- use more of its width)}. The last one has no width, it gets the rest.

  local function position_column(layout, width)
    return {
      key = "t",
      title = "Position",
      cell = "position",
      width = width or width_with_margins(layout),
      numbers = layout,
    }
  end

  -- How wide the columns of the event list are, from the most comfortable plan to the narrowest.
  -- The status is a word or only a picture.
  local function event_plans()
    local style, margin = Numbers.style(), px(MARGIN)
    local digit = Columns.digit_width
    local first_digits, shortest_first_digits
    if not panel.length_as_position then
      first_digits = panel.as_time and 1 or 2
      shortest_first_digits = 1
    end
    local position = number_layout(style)
    local length = number_layout(style, first_digits)
    local short_length = number_layout(style, shortest_first_digits)
    local tight_position = number_layout(style, nil, true)
    local tight_length = number_layout(style, shortest_first_digits, true)

    local word = U.width("Program", TEXT_SIZE) + margin
    local picture = px(18)
    local channel = 2 * digit + margin + px(3)

    -- changes: widths that are not as in the narrow plans
    local function plan(position_layout, length_layout, changes)
      local widths = {
        mute = 0,
        position = width_with_margins(position_layout),
        status = picture,
        channel = 0,
        number = max(U.width("G#-2", TEXT_SIZE), 3 * digit) + margin + px(2),
        value = 3 * digit + 2 * margin,
        length = length_layout and width_with_margins(length_layout) or 0,
      }
      for name, width in pairs(changes or {}) do
        widths[name] = width
      end
      widths.has_word = widths.status > picture
      widths.position_numbers, widths.length_numbers = position_layout, length_layout
      return widths
    end

    return {
      plan(position, length, { mute = px(17), status = word, channel = channel }),
      plan(position, length, { status = word, channel = channel }),
      -- everything a little closer together
      plan(position, length, {
        position = width_with_margins(position) - px(2),
        status = word - px(1),
        channel = channel - px(2),
        length = width_with_margins(length) - px(3),
      }),
      plan(position, length, { channel = channel }),
      plan(position, length),
      plan(position, short_length),
      plan(tight_position, tight_length),
      plan(tight_position, nil), -- without the length
    }
  end

  local function plan_width(plan)
    return plan.mute
      + plan.position
      + plan.status
      + plan.channel
      + plan.number
      + plan.value
      + plan.length
  end

  local function event_columns(width)
    local plans = event_plans()
    local plan = plans[#plans]
    for _, candidate in ipairs(plans) do
      if plan_width(candidate) <= width then
        plan = candidate
        break
      end
    end
    -- what is left over is shared out
    local extra = min(max(0, width - plan_width(plan)) // 6, px(16))
    local has_length = plan.length > 0

    local columns = {}
    local function add(column)
      columns[#columns + 1] = column
    end
    if plan.mute > 0 then
      add({ key = "mute", title = "M", cell = "mute", width = plan.mute })
    end
    add(position_column(plan.position_numbers, plan.position + extra))
    if plan.has_word then
      add({ key = "kind", title = "Status", cell = "status", width = plan.status + extra })
    else
      add({ key = "kind", title = "", cell = "picture", width = plan.status + extra })
    end
    if plan.channel > 0 then
      add({ key = "ch", title = "Ch", cell = "number", width = plan.channel + extra // 2 })
    end
    add({ key = "num", title = "Num", cell = "number", width = plan.number + extra })
    if has_length then
      add({ key = "val", title = "Val", cell = "number", width = plan.value + extra })
      add({
        key = "len",
        title = "Length/Info",
        cell = "length",
        numbers = plan.length_numbers,
        most = plan.length + px(26),
      })
    else
      add({ key = "val", title = "Val", cell = "number" })
    end
    return columns
  end

  local function region_columns(width)
    local position, length = number_layout(Numbers.style()), number_layout(Numbers.style())
    local length_width = width_with_margins(length)
    local open_width, mute_width = px(17), px(17)
    local has_track_names = U.w / U.k >= 460
    local track_width = 2 * Columns.digit_width + 2 * px(MARGIN)
    if has_track_names then
      track_width = px(110)
    end
    local name_width = width - width_with_margins(position) - length_width - open_width

    local columns = {}
    if name_width - track_width > px(110) then
      columns[1] = { key = "mute", title = "M", cell = "mute", width = mute_width }
      name_width = name_width - mute_width
    end
    columns[#columns + 1] = position_column(position)
    local has_track = name_width - track_width >= px(58)
    if has_track then
      name_width = name_width - track_width
    end
    columns[#columns + 1] = { key = "name", title = "Name", cell = "name", width = name_width }
    if has_track then
      local title = track_width > px(60) and "Track" or "Trk"
      columns[#columns + 1] = { key = "track", title = title, cell = "track", width = track_width }
    end
    columns[#columns + 1] =
      { key = "len", title = "Length", cell = "length", width = length_width, numbers = length }
    columns[#columns + 1] = { key = "open", title = "", cell = "open" }
    return columns
  end

  local function marker_columns(width)
    local position, length = number_layout(Numbers.style()), number_layout(Numbers.style())
    local color_width = px(17)
    return {
      { key = "color", title = "", cell = "color", width = color_width },
      position_column(position),
      {
        key = "name",
        title = U.w / U.k >= 280 and "Marker Name" or "Name",
        cell = "name",
        width = width - color_width - width_with_margins(position) - width_with_margins(length),
      },
      { key = "len", title = "Length", cell = "length", numbers = length },
    }
  end

  local function tempo_columns(width)
    local digit = Columns.digit_width
    local tempo_width = 7 * digit + Columns.point_width + 2 * px(MARGIN)
    local curve_width = px(24)
    local position, clock = number_layout(Numbers.style()), number_layout("clock")
    local rest = width - width_with_margins(position) - tempo_width
    -- hours with one digit, then without the curve, then closer together, then without the time
    if rest < curve_width + width_with_margins(clock) then
      clock = number_layout("clock", 1)
    end
    if rest < curve_width + width_with_margins(clock) then
      curve_width = 0
    end
    if rest < width_with_margins(clock) then
      position = number_layout(Numbers.style(), nil, true)
      clock = number_layout("clock", 1, true)
      rest = width - width_with_margins(position) - tempo_width
    end

    local columns = {
      position_column(position),
      { key = "bpm", title = "Tempo", cell = "bpm", width = tempo_width },
    }
    if curve_width > 0 then
      columns[3] = { key = "curve", title = "", cell = "curve", width = curve_width }
    end
    if rest < width_with_margins(clock) then
      columns[#columns + 1] = { key = "curve", title = "", cell = "curve" }
    else
      columns[#columns + 1] = {
        key = "clock",
        title = rest >= px(130) and "SMPTE Position" or "SMPTE",
        cell = "clock",
        numbers = clock,
        most = width_with_margins(clock) + px(30),
      }
    end
    return columns
  end

  local function signature_columns()
    return {
      position_column(number_layout(Numbers.style())),
      { key = "type", title = "Type", cell = "type", width = px(52) },
      { key = "value", title = "Value", cell = "value", most = px(130) },
    }
  end

  local PLANS = {
    events = event_columns,
    regions = region_columns,
    marker = marker_columns,
    tempo = tempo_columns,
    signature = signature_columns,
  }

  -- Puts the columns of the shown list into panel.columns, with x and w.
  function Columns.lay_out(width)
    measure_digits()
    bar_digits = max(width < px(NARROW_PANEL) and 2 or 3, panel.digits.bar)
    local columns = PLANS[panel.list()](width)
    local x = 0
    for _, column in ipairs(columns) do
      column.x = x
      column.w = column.width or width - x
      x = x + column.w
    end
    panel.columns = columns
  end

  -- ---------------- Finding a column ----------------

  -- Returns the column and its place.
  function Columns.find(key)
    for i, column in ipairs(panel.columns) do
      if column.key == key then
        return column, i
      end
    end
  end

  function Columns.at(x)
    for _, column in ipairs(panel.columns) do
      if x >= column.x and x < column.x + column.w then
        return column
      end
    end
  end

  -- The last column does not spread over a wide window.
  function Columns.used_width(column)
    return min(column.w, column.most or column.w)
  end

  -- The numbers stand at the right side.
  function Columns.right_edge(column)
    return column.x + Columns.used_width(column) - px(MARGIN)
  end

  function Columns.numbers_x(column)
    return Columns.right_edge(column) - column.numbers.width
  end

  -- ---------------- What stands in a column ----------------

  -- the last column of an event
  local LENGTH_OR_INFO = {
    note = "len",
    bend = "info",
    sysex = "bytes",
    text = "bytes",
    ctrl = "controller",
  }

  -- What a column means in this line, nil when there is nothing to change. Mostly the key of the
  -- column, but the last column of the events is the length of a note, the value of a bend
  -- ("info"), the bytes of a SysEx message or a text, or the name of a controller.
  function Columns.meaning(row, column)
    local key = column.key
    if row.k then
      if key == "len" then
        return LENGTH_OR_INFO[row.k]
      elseif (key == "ch" or key == "num" or key == "val") and not Data.get(row, key) then
        return
      end
    elseif key == "len" then
      -- the length of a marker is only the way to the next one
      if not row.e or row.id and not row.area then
        return
      end
    elseif key == "t" then
      -- the first signature and the key belong to the start of the project
      if row.is_key or row.first and panel.page == "signature" then
        return
      end
    end
    return key
  end

  -- What can be typed in.
  local CAN_BE_TYPED = {
    t = true,
    len = true,
    ch = true,
    num = true,
    val = true,
    info = true,
    name = true,
    bpm = true,
    clock = true,
    value = true,
    bytes = true,
  }

  function Columns.can_be_typed(row, meaning)
    -- the key of the project comes from a menu
    if meaning == "value" and row.is_key then
      return false
    end
    return CAN_BE_TYPED[meaning] == true
  end

  function Columns.can_be_dragged(row, meaning)
    if meaning == "name" or meaning == "clock" or meaning == "bytes" then
      return false
    end
    return Columns.can_be_typed(row, meaning)
  end

  local function part_under(layout, x)
    for i = #layout, 2, -1 do
      if x >= (layout[i].left + layout[i - 1].right) // 2 then
        return i
      end
    end
    return 1
  end

  -- Which part of the number is under the mouse: of a position and a length one of its parts, of a
  -- tempo 1 is in front of the point and 2 behind it.
  function Columns.part_at(row, column, x)
    local meaning = Columns.meaning(row, column)
    if meaning == "t" or meaning == "len" then
      return part_under(column.numbers, x - Columns.numbers_x(column))
    elseif meaning == "bpm" then
      local point = Columns.right_edge(column) - 4 * Columns.digit_width - Columns.point_width // 2
      return x >= point and 2 or 1
    end
    return 1
  end

  return Columns
end
