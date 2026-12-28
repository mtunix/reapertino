-- The list of settings in the upper part of the inspector: sections, groups that open and close, and
-- the lines in them (check box, choice, number, colour). It knows nothing about regions and tracks:
-- reapertino_inspector_region.lua and reapertino_inspector_track.lua say which lines there are.
--
-- Two looks:
--   Dark 13  (Logic 13): a rounded box per section, in it groups that open and close.
--   Classic  (Logic 11 and 12): one list with stripes, the names end in the middle, and "More" at
--            the end opens the rest.
--
-- One drawing begins with settings.begin(top). Every heading and line stands below the one before.
-- Sizes are pixels at 100%, U.px() turns them into real ones.
local r = reaper
local floor, max, min = math.floor, math.max, math.min

return function(inspector)
  local U, common = inspector.U, inspector.common
  local COLOR, mouse, px = U.c, U.mouse, U.px
  local DARK = U.look.variant == "dark13"
  local settings = {}

  -- ---------------- Sizes ----------------
  local ROW = DARK and 30 or 24 -- height of a line
  local HEADING = DARK and 41 or 40 -- the title of a section
  local TALL = DARK and 33 or 34 -- a line with a picture or a colour; in Dark 13 also a closed group
  local BOX = DARK and 8 or 0 -- from the edge of the panel to the box
  local INDENT = 7 -- from the edge of the box to the words
  local FIELD_HEIGHT = 20
  local FIELD_WIDTH, FIELD_WIDTH_MIN = 64, 40 -- a number field, narrower in a narrow panel
  local LABEL_ROOM = 130 -- what a number field leaves for its name in a narrow panel
  local ARROWS = 10 -- from the edge of the box to the right end of the small arrows
  local ARROWS_CLASSIC = 11 -- the same from the edge of the panel
  local ARROWS_ZONE = 18 -- a number field with arrows behind it stands this much further left
  local MIDDLE = 0.545 -- Classic: where the names end, as a part of the width
  settings.ROW, settings.TALL = ROW, TALL

  -- ---------------- The place of the next line ----------------
  local row_y = 0 -- upper edge of the line that is drawn now, in real pixels
  local row_height = 0
  local stripe = false -- Classic: every second line is darker
  local field_width = FIELD_WIDTH

  function settings.begin(top)
    row_y = top
    field_width = max(FIELD_WIDTH_MIN, min(FIELD_WIDTH, floor(U.w / U.k) - LABEL_ROOM))
  end

  -- where the list ends that was drawn so far
  function settings.bottom()
    return row_y
  end

  -- the background of the line that is drawn now
  function settings.row_color()
    -- "stripe" already stands for the next line
    if DARK or stripe then
      return COLOR.box
    end
    return COLOR.stripe
  end

  local function draw_row_background(height)
    U.rect(0, row_y, U.w, height, stripe and COLOR.stripe or COLOR.box)
    stripe = not stripe
  end

  -- ---------------- Which sections and groups are open ----------------
  local EXT = "ReaPertino" -- REAPER remembers it under this name, as "inspector_..."
  local open = {}

  -- by_default: as long as nobody has opened or closed it
  function settings.is_open(name, by_default)
    if open[name] == nil then
      local saved = r.GetExtState(EXT, "inspector_" .. name)
      if saved == "" then
        open[name] = by_default or false
      else
        open[name] = saved == "1"
      end
    end
    return open[name]
  end

  local function toggle(name)
    open[name] = not open[name]
    r.SetExtState(EXT, "inspector_" .. name, open[name] and "1" or "0", true)
    U.dirty = true
  end

  -- ---------------- Headings, groups, messages ----------------
  -- Dark 13: the small arrow at the right end
  local function draw_chevron(is_open, right, y, height, alpha)
    local name = is_open and "down" or "right"
    local width = U.size(name)
    U.icon(name, right - width, y, width, height, alpha)
  end

  -- The title of a section, for example "Region: Piano". rename: what a double-click on the name
  -- does, or nil
  function settings.heading(id, label, name, is_open, rename)
    local height, right = px(HEADING), U.w - px(17)
    U.rect(0, row_y, U.w, height, COLOR.head)
    local size = DARK and 13 or 12
    local label_x = px(DARK and 13 or 36)
    local text_y = row_y + (DARK and px(1) or 0)
    local write = DARK and U.bold or U.text
    write(label, label_x, text_y, U.w - px(40), height - 1, size, COLOR.title)

    local name_x = label_x + U.width(label, size) + px(DARK and 5 or 6)
    local name_width = right - px(DARK and 16 or 0) - name_x
    local typing_height = height - px(16)
    if
      not U.typing(
        "name_" .. id,
        name_x,
        row_y + px(8),
        name_width,
        typing_height,
        size,
        COLOR.text
      )
    then
      U.text(name, name_x, text_y, name_width, height - 1, size, COLOR.sub)
    end

    local hit = U.hit("head_" .. id, 0, row_y, U.w, height)
    if DARK then
      local arrow_right = right + (is_open and px(1) or 0)
      draw_chevron(is_open, arrow_right, text_y, height - 1, hit.over and 0.9 or 0.66)
    else
      local arrow = is_open and "down" or "right"
      U.icon(arrow, px(12), row_y, px(12), height - 1, hit.over and 1 or 0.85)
    end
    if hit.click then
      toggle(id)
    end
    local on_name = mouse.x > name_x - px(4) and mouse.x < right - px(14)
    if hit.double and rename and on_name then
      mouse.held = nil
      toggle(id) -- the first of the two clicks has closed or opened it
      rename()
    end

    row_y = row_y + height
    if not DARK or not is_open then
      U.rect(0, row_y - 1, U.w, 1, COLOR.seam)
    end
  end

  -- the line under a section
  function settings.section_end()
    U.rect(0, row_y - 1, U.w, 1, COLOR.seam)
  end

  -- one line of text in place of the settings
  function settings.message(text)
    if DARK then
      local x = px(BOX + INDENT)
      U.box(px(BOX), row_y, U.w - 2 * px(BOX), px(TALL), px(8), COLOR.box)
      U.text(text, x, row_y, U.w - 2 * x, px(TALL), 11, COLOR.value)
      row_y = row_y + px(TALL + 12)
    else
      U.rect(0, row_y, U.w, px(ROW), COLOR.box)
      U.text(text, 0, row_y, U.w, px(ROW), 11, COLOR.sub, "c")
      row_y = row_y + px(ROW)
    end
  end

  local function height_of(rows)
    local height = 0
    for _, row in ipairs(rows) do
      height = height + px(row.height or ROW)
    end
    return height
  end

  -- line_below: something follows below the last line
  local function draw_rows(rows, line_below)
    for i, row in ipairs(rows) do
      row_height = px(row.height or ROW)
      if not DARK then
        draw_row_background(row_height)
      end
      row.draw(row_y, row_height)
      if DARK and (line_below or i < #rows) then
        local x = px(BOX) + px(INDENT)
        U.rect(x, row_y + row_height - 1, U.w - 2 * x, 1, COLOR.rowline)
      end
      row_y = row_y + row_height
    end
  end

  -- ---------------- The groups of a section, Dark 13 ----------------
  local function has_more(group)
    return group.more ~= nil and #group.more > 0
  end

  -- The name of a group, or "More" inside of one. indent: the name stands further right, drop:
  -- further down
  local function draw_group_title(name, label, is_open, height, indent, drop)
    local x, width = px(BOX), U.w - 2 * px(BOX)
    local hit = U.hit("group_" .. name, x, row_y, width, height)
    local text_y = row_y + px(drop)
    local color = hit.over and COLOR.text or COLOR.value
    U.text(label, x + px(INDENT + indent), text_y, width - px(40), height - 1, 11, color)
    local arrow_right = x + width - px(is_open and 8 or 7)
    draw_chevron(is_open, arrow_right, text_y, height - 1, hit.over and 0.9 or 0.62)
    if hit.click then
      toggle(name)
    end
    row_y = row_y + height
    if is_open then
      U.rect(x + px(INDENT), row_y - 1, width - 2 * px(INDENT), 1, COLOR.rowline)
    end
  end

  local function boxed_height(section, groups)
    local height = 0
    for _, group in ipairs(groups) do
      local name = section .. "_" .. group.id
      if settings.is_open(name, group.open) then
        height = height + px(ROW) + height_of(group.rows)
        if has_more(group) then
          height = height + px(ROW)
          if settings.is_open(name .. "_more") then
            height = height + height_of(group.more)
          end
        end
      else
        height = height + px(TALL)
      end
    end
    return height
  end

  local function draw_boxed_groups(section, groups)
    local x, width = px(BOX), U.w - 2 * px(BOX)
    U.box(x, row_y, width, boxed_height(section, groups), px(8), COLOR.box)
    for i, group in ipairs(groups) do
      if i > 1 then
        U.rect(x, row_y - 1, width, 1, COLOR.group)
      end
      local name = section .. "_" .. group.id
      local is_open = settings.is_open(name, group.open)
      local drop = i == 1 and is_open and 2 or 0
      draw_group_title(name, group.name, is_open, px(is_open and ROW or TALL), 0, drop)
      if is_open then
        draw_rows(group.rows, has_more(group))
        if has_more(group) then
          local more_open = settings.is_open(name .. "_more")
          draw_group_title(name .. "_more", "More", more_open, px(ROW), 11, 0)
          if more_open then
            draw_rows(group.more)
          end
        end
      end
    end
    row_y = row_y + px(12)
  end

  -- ---------------- The groups of a section, Classic ----------------
  local function draw_more_title(name, is_open)
    local height = px(ROW)
    local hit = U.hit("group_" .. name, px(BOX), row_y, U.w - 2 * px(BOX), height)
    draw_row_background(height)
    local arrow = is_open and "down" or "right"
    U.icon(arrow, px(9), row_y, px(12), height, hit.over and 1 or 0.7)
    local color = hit.over and COLOR.text or COLOR.title
    U.text("More", px(27), row_y, U.w - 2 * px(BOX) - px(40), height, 11, color)
    if hit.click then
      toggle(name)
    end
    row_y = row_y + height
  end

  local function draw_list(section, groups)
    stripe = false
    local more = {}
    local function add_to_more(rows)
      for _, row in ipairs(rows) do
        more[#more + 1] = row
      end
    end
    for _, group in ipairs(groups) do
      if group.hidden then
        add_to_more(group.rows)
      else
        draw_rows(group.rows)
      end
      add_to_more(group.more or {})
    end
    if #more > 0 then
      local name = section .. "_more"
      local is_open = settings.is_open(name)
      draw_more_title(name, is_open)
      if is_open then
        draw_rows(more)
      end
    end
  end

  -- The settings of a section. groups: a list of
  --   id, name     REAPER remembers under the id whether the group is open; the name is shown
  --   rows, more   lines {draw = function(y, height), height}; "more" are behind a line "More".
  --                Without a height a line is as high as a line of text
  --   open         Dark 13: open as long as nobody has changed it
  --   hidden       Classic: its rows are behind "More" as well
  function settings.section(section, groups)
    if DARK then
      draw_boxed_groups(section, groups)
    else
      draw_list(section, groups)
    end
  end

  -- ---------------- Names and arrows of a line ----------------
  -- Writes the name of a line. Returns the left and right edge of its value, and where the name ends.
  local function draw_label(label, faint)
    if DARK then
      local x = px(BOX + INDENT)
      local room = U.w - 2 * x - px(field_width + 8)
      local color = faint and COLOR.faint or COLOR.text
      local width = U.text(label, x, row_y, room, row_height - 1, 11, color)
      return U.w - x - px(field_width), U.w - x, x + width
    end
    local middle = floor(U.w * MIDDLE)
    local color = faint and COLOR.faint or COLOR.title
    U.text(label .. ":", px(8), row_y, middle - px(8), row_height, 11, color, "r")
    return middle + px(6), U.w - px(26), middle
  end
  settings.draw_label = draw_label

  local function arrows_right()
    if DARK then
      return U.w - px(BOX + ARROWS)
    end
    return U.w - px(ARROWS_CLASSIC)
  end

  -- the small arrows that stand for a menu
  local function draw_arrows(right, is_over)
    local width, height = U.size("updown")
    U.image(
      "updown",
      right - width,
      row_y + (row_height - 1 - height) // 2,
      is_over and 0.95 or 0.62
    )
  end

  -- upper edge of something that stands in the middle of the line
  local function centered(height)
    return row_y + (row_height - 1 - height) // 2
  end

  -- ---------------- Check box ----------------
  -- on: true, false, or "mixed" when the regions differ
  function settings.check(id, label, on, click, tip)
    local x, right = draw_label(label)
    local size = px(14)
    if DARK then
      x = right - size
    end
    local y = centered(size)
    local hit = U.hit(id, px(BOX), row_y, U.w - 2 * px(BOX), row_height, tip)
    U.box(x, y, size, size, px(3.5), on and COLOR.accent or COLOR.button)
    if hit.over then
      U.box(x, y, size, size, px(3.5), COLOR.hover, 0.10)
    end
    if on == "mixed" then
      U.rect(x + px(3), y + size // 2 - px(1), size - px(6), px(2), COLOR.text)
    elseif on then
      U.icon("check", x, y, size, size)
    end
    if hit.click then
      click()
    end
  end

  -- ---------------- Choice from a menu ----------------
  -- open_menu(x, y) gets the place for the menu
  function settings.choice(id, label, value, open_menu, tip)
    local x, right, label_end = draw_label(label)
    if DARK then
      -- a long value may use the room that the name leaves
      right = U.w - px(BOX + 25)
      x = min(x, max(label_end + px(10), right - px(130)))
    else
      right = arrows_right() - px(12)
    end
    local hit = U.hit(id, x - px(4), row_y, U.w - px(BOX) - x + px(4), row_height, tip)
    local color = hit.over and COLOR.text or COLOR.value
    U.text(value, x, row_y, right - x, row_height - 1, 11, color, DARK and "r" or nil)
    draw_arrows(arrows_right(), hit.over)
    if hit.press then
      mouse.held = nil
      open_menu(x, row_y + row_height)
    end
  end

  -- ---------------- Number field ----------------
  -- Drag it up and down, double-click to type, Alt-click for the normal value. Several regions keep
  -- their distance while they are dragged, as in Logic. A field is a table with
  --   things, pointer_type   what it changes: a list, and "MediaItem*" or "MediaTrack*"
  --   get(thing), set(thing, value)   get may return nil. set returns false when nothing changed
  --   to_text(value)         what is shown, without the unit
  --   unit                   "%", "ms" ..., or nil
  --   step, round            change per pixel of the mouse, and the smallest one
  --   low, high, normal      the limits, and the value for an Alt-click
  --   menu                   nil, or values behind the small arrows: {number, text}, or "-" for a line
  --   undo                   the text of the undo step
  --   on_release             true: the value is set only when the mouse lets go
  --   tip                    the help text
  --   is_faint               nil, or a function: true while the setting has no effect

  -- the value of the first thing, and whether others have a different one
  local function shared_value(field)
    local first = field.get(field.things[1])
    if first then
      for i = 2, min(#field.things, common.MOST_COMPARED) do
        local other = field.get(field.things[i])
        if other and math.abs(other - first) > 1e-6 then
          return first, true
        end
      end
    end
    return first, false
  end

  local function clamp(field, value)
    return max(field.low, min(field.high, value))
  end

  local function still_there(field, thing)
    return r.ValidatePtr2(0, thing, field.pointer_type)
  end

  -- false when it has this value already
  local function set_if_new(field, thing, old, new)
    if not old or not still_there(field, thing) then
      return false
    end
    new = clamp(field, new)
    if math.abs(new - old) < 1e-9 then
      return false
    end
    return field.set(thing, new)
  end

  local function set_all(field, value)
    common.change_each(field.undo, field.things, function(thing)
      if not still_there(field, thing) then
        return false
      end
      return set_if_new(field, thing, field.get(thing), value)
    end)
  end

  local function draw_number_boxed(field, text, x, y, width, height, faint)
    local edge = px(field.unit and 6 or 9)
    local unit_width = field.unit and U.width(field.unit, 11) + px(4) or 0
    -- no room for both: the number counts
    if unit_width > 0 and U.width(text, 11) > width - px(4) - edge - unit_width then
      unit_width = 0
    end
    if unit_width > 0 then
      U.text(field.unit, x, y, width - edge, height, 11, COLOR.value, "r")
    end
    local room = width - px(4) - edge - unit_width
    U.text(text, x + px(4), y, room, height, 11, faint and COLOR.value or COLOR.text, "r")
  end

  local function draw_number_plain(field, text, x, width, faint)
    if text == "" then
      return
    end
    local color = faint and COLOR.faint or COLOR.text
    local used = U.text(text, x, row_y, width, row_height, 11, color)
    if field.unit then
      U.text(field.unit, x + used + px(4), row_y, width - used - px(4), row_height, 11, COLOR.dim)
    end
  end

  local function draw_number(id, field, text, x, width, hit, faint)
    local height = px(FIELD_HEIGHT)
    local y = centered(height)
    if DARK then
      U.box(x, y, width, height, px(5), COLOR.entry)
      if hit.over or hit.held then
        U.box(x, y, width, height, px(5), COLOR.hover, 0.05)
      end
    end
    local margin = px(DARK and 6 or 0)
    local typing_width = width - px(DARK and 12 or 0)
    local align = DARK and "r" or nil
    if U.typing(id, x + margin, y, typing_width, height, 11, COLOR.text, align) then
      return
    end
    if DARK then
      draw_number_boxed(field, text, x, y, width, height, faint)
    else
      draw_number_plain(field, text, x, width, faint)
    end
  end

  -- the arrows behind a number, for the usual values. value: nil when the things differ
  local function number_menu(id, field, value, x, right)
    local menu_x = right + px(1)
    local hit = U.hit(id .. "_menu", menu_x, row_y, U.w - px(BOX) - menu_x, row_height, field.tip)
    draw_arrows(arrows_right(), hit.over)
    if not hit.press then
      return
    end
    mouse.held = nil
    local menu = {}
    for i, entry in ipairs(field.menu) do
      if entry == "-" then
        menu[i] = { "-" }
      else
        local new, text = entry[1], entry[2]
        menu[i] = {
          text,
          function()
            set_all(field, new)
          end,
          on = value and math.abs(value - new) < 1e-6,
        }
      end
    end
    U.menu(menu, x, row_y + row_height)
  end

  local function start_number_drag(id, field)
    local start = {}
    for _, thing in ipairs(field.things) do
      start[thing] = field.get(thing)
    end
    common.drag = { id = id, undo = field.undo, start = start, offset = 0, moved = false }
  end

  local function drag_number(field, hit)
    local drag = common.drag
    local offset = -hit.dy / U.k * field.step * (mouse.shift and 0.1 or 1)
    if field.round then
      offset = floor(offset / field.round + 0.5) * field.round
    end
    if offset == drag.offset then
      return
    end
    drag.offset, drag.moved = offset, true
    if not field.on_release then
      r.PreventUIRefresh(1)
      for _, thing in ipairs(field.things) do
        if drag.start[thing] and still_there(field, thing) then
          field.set(thing, clamp(field, drag.start[thing] + offset))
        end
      end
      r.PreventUIRefresh(-1)
      r.UpdateArrange()
    end
    U.dirty = true
  end

  -- Sets all values once more, now as one undo step.
  local function end_number_drag(field)
    local drag = common.drag
    common.drag = nil
    if not drag.moved then
      return
    end
    common.change_each(field.undo, field.things, function(thing)
      local start = drag.start[thing]
      if set_if_new(field, thing, start, (start or 0) + drag.offset) ~= false then
        return true
      end
      -- pulled back to where it was
      if not field.on_release and start and still_there(field, thing) then
        field.set(thing, start)
      end
      return false
    end)
  end

  function settings.number(id, label, field)
    local faint = field.is_faint and field.is_faint()
    local x, right = draw_label(label, faint)
    if DARK and field.menu then
      x, right = x - px(ARROWS_ZONE), right - px(ARROWS_ZONE)
    end
    local value, mixed = shared_value(field)
    if field.on_release and value and common.is_dragging(id) and common.drag.moved then
      value = clamp(field, value + common.drag.offset)
    end
    local text = ""
    if mixed then
      text = "*"
    elseif value then
      text = field.to_text(value)
    end

    local hit = U.hit(id, x, row_y, right - x, row_height, field.tip)
    draw_number(id, field, text, x, right - x, hit, faint)
    if field.menu then
      number_menu(id, field, not mixed and value, x, right)
    end

    if hit.press and mouse.alt then
      mouse.held = nil
      set_all(field, field.normal)
    elseif hit.double then
      local old = mixed and "" or text:gsub("^%+", "")
      common.ask(id, old, function(typed)
        local new = common.parse_number(typed)
        if new then
          set_all(field, new)
        end
      end)
      mouse.held = nil
    elseif hit.press then
      start_number_drag(id, field)
    elseif hit.held and hit.moved and common.is_dragging(id) then
      drag_number(field, hit)
    end
    if hit.release and common.is_dragging(id) then
      end_number_drag(field)
    end
  end

  -- ---------------- Colour ----------------
  -- The colours to choose from: 24 hues in four strengths like the colour window of Logic, one half
  -- of the hues above the other.
  local HUES_PER_LINE = 12
  local STRENGTHS = { { 0.92, 0.8 }, { 0.84, 0.64 }, { 0.76, 0.49 }, { 0.68, 0.34 } } -- saturation, value
  local FIRST_HUE, HUE_STEP = 0.035, 0.0363
  local TILE, TILE_GAP = 15, 2
  local POPUP_MARGIN, POPUP_BUTTONS = 8, 26

  local function from_hsv(hue, saturation, value)
    local sector = floor(hue * 6)
    local fraction = hue * 6 - sector
    local low = value * (1 - saturation)
    local falling = value * (1 - fraction * saturation)
    local rising = value * (1 - (1 - fraction) * saturation)
    local rgb = ({
      { value, rising, low },
      { falling, value, low },
      { low, value, rising },
      { low, falling, value },
      { rising, low, value },
      { value, low, falling },
    })[sector % 6 + 1]
    for i = 1, 3 do
      rgb[i] = floor(rgb[i] * 255 + 0.5)
    end
    return rgb
  end

  local PALETTE = {}
  for half = 0, 1 do
    for _, strength in ipairs(STRENGTHS) do
      for i = 0, HUES_PER_LINE - 1 do
        local hue = FIRST_HUE + (half * HUES_PER_LINE + i) * HUE_STEP
        PALETTE[#PALETTE + 1] = from_hsv(hue, strength[1], strength[2])
      end
    end
  end
  local PALETTE_LINES = #PALETTE // HUES_PER_LINE

  local HAS_COLOR = 0x1000000 -- REAPER's flag for "this thing has a colour of its own"

  local function same_color(a, b)
    return a[1] == b[1] and a[2] == b[2] and a[3] == b[3]
  end

  local function draw_palette(left, top, color, pick)
    local size, step = px(TILE), px(TILE) + px(TILE_GAP)
    for i, tile in ipairs(PALETTE) do
      local x = left + (i - 1) % HUES_PER_LINE * step
      local y = top + (i - 1) // HUES_PER_LINE * step
      local hit = U.hit("color" .. i, x, y, step, step)
      if color and same_color(tile, color) then
        U.box(x - px(1), y - px(1), size + 2 * px(1), size + 2 * px(1), px(4), COLOR.text)
      end
      U.box(x, y, size, size, px(3), tile)
      if hit.over then
        U.box(x, y, size, size, px(3), COLOR.hover, 0.35)
      end
      if hit.click then
        U.pop = nil
        pick(r.ColorToNative(tile[1], tile[2], tile[3]) | HAS_COLOR)
      end
    end
  end

  local function pick_other_color(color, pick)
    local old = color and r.ColorToNative(color[1], color[2], color[3]) or 0
    local ok, new = r.GR_SelectColor(r.GetMainHwnd(), old)
    if ok ~= 0 then
      pick(new | HAS_COLOR)
    end
  end

  -- "No Color" and "Other…" below the colours
  local function draw_palette_buttons(left, y, width, color, pick)
    local function button(id, text, x)
      local hit = U.hit(id, x, y, width, px(20))
      U.box(x, y, width, px(20), px(5), COLOR.button)
      if hit.over then
        U.box(x, y, width, px(20), px(5), COLOR.hover, 0.08)
      end
      U.text(text, x, y, width, px(20), 11, COLOR.button_text, "c")
      if hit.click then
        U.pop = nil
        return true
      end
      return false
    end
    if button("colorb1", "No Color", left) then
      pick(0)
    end
    if button("colorb2", "Other…", left + width + px(4)) then
      pick_other_color(color, pick)
    end
  end

  -- right, y: the upper right corner
  local function open_palette(right, y, color, pick)
    local margin = px(POPUP_MARGIN)
    local size, gap = px(TILE), px(TILE_GAP)
    local width = HUES_PER_LINE * size + (HUES_PER_LINE - 1) * gap + px(2 * POPUP_MARGIN)
    local height = PALETTE_LINES * size
      + (PALETTE_LINES - 1) * gap
      + px(2 * POPUP_MARGIN + POPUP_BUTTONS)
    U.popup(right - width, y, width, height, function(left, top, popup_width, popup_height)
      draw_palette(left + margin, top + margin, color, pick)
      local buttons_y = top + popup_height - px(POPUP_BUTTONS)
      local button_width = (popup_width - px(20)) // 2
      draw_palette_buttons(left + margin, buttons_y, button_width, color, pick)
    end)
  end

  -- color: {red, green, blue} or nil. pick(REAPER's colour number, or 0 for none)
  function settings.color(id, label, color, pick)
    local x, right = draw_label(label)
    local width = DARK and right - x or px(56)
    local height = px(DARK and 20 or 16)
    local radius = px(DARK and 5 or 3)
    local y = centered(height)
    U.box(x, y, width, height, radius, color or COLOR.button)
    if not color then -- only an outline
      U.box(x + 1, y + 1, width - 2, height - 2, radius - 1, COLOR.box)
      U.text("None", x, y, width, height, 11, COLOR.value, "c")
    end
    local hit = U.hit(id, x, row_y, width, row_height, "Color: click to choose")
    if hit.over then
      U.box(x, y, width, height, radius, COLOR.hover, 0.12)
    end
    if hit.click then
      open_palette(x + width, y + height + px(4), color, pick)
    end
  end

  -- ---------------- Several numbers in one field ----------------
  -- For the position and the length of a region: bars, beats, sixteenths and ticks. Each number is
  -- dragged by itself, a double-click types all of them. A field is a table with
  --   numbers              the four numbers
  --   mixed                true when the regions differ: "*" is shown
  --   undo, tip            the text of the undo step, the help text
  --   moved(part, steps)   the time when this number is changed by so many steps
  --   numbers_at(time)     the four numbers for another time
  --   typed(numbers)       the time that was typed
  --   set(time)            changes the regions
  local PART_WIDTHS = { 30, 17, 17, 25 }
  local TICKS = 4 -- the last part. A pixel is one tick, the others need more than that
  local STEPS_PER_PIXEL, TICKS_PER_PIXEL, TICKS_PER_PIXEL_FINE = 0.15, 1, 0.25

  local function steps_of(hit, part)
    local speed = STEPS_PER_PIXEL
    if part == TICKS then
      speed = mouse.shift and TICKS_PER_PIXEL_FINE or TICKS_PER_PIXEL
    end
    return floor(-hit.dy / U.k * speed + 0.5)
  end

  local function type_position(id, field)
    common.ask(id, table.concat(field.numbers, " "), function(text)
      local numbers = {}
      for number in text:gmatch("%d+") do
        numbers[#numbers + 1] = tonumber(number)
      end
      if #numbers > 0 then
        field.set(field.typed(numbers))
      end
    end)
  end

  function settings.position(id, label, field)
    local _, right = draw_label(label)
    local width = px(8)
    for _, part_width in ipairs(PART_WIDTHS) do
      width = width + px(part_width)
    end
    local height = px(FIELD_HEIGHT)
    local x = right - width
    if not DARK then
      x = min(floor(U.w * MIDDLE), x)
    end
    local y = centered(height)

    local drag = common.is_dragging(id) and common.drag or nil
    local numbers = field.numbers
    if drag and drag.steps ~= 0 then
      numbers = field.numbers_at(field.moved(drag.part, drag.steps))
    end
    if DARK then
      U.box(x, y, width, height, px(5), COLOR.entry)
    end
    local hit = U.hit(id, x, row_y, width, row_height, field.tip)
    if U.typing(id, x + px(6), y, width - px(12), height, 11, COLOR.text, "r") then
      return
    end

    local part_x = x + px(2)
    for part, part_width in ipairs(PART_WIDTHS) do
      part_width = px(part_width)
      local on_part = mouse.x >= part_x and mouse.x < part_x + part_width
      if (hit.over and not common.drag and on_part) or (drag and drag.part == part) then
        U.box(
          part_x + px(1),
          y + px(2),
          part_width - px(1),
          height - px(4),
          px(3),
          COLOR.hover,
          0.10
        )
      end
      local text = field.mixed and "*" or numbers[part]
      U.text(text, part_x, y, part_width - px(3), height, 11, COLOR.text, "r")
      if hit.press and not hit.double and on_part then
        common.drag = { id = id, undo = field.undo, part = part, steps = 0 }
        drag = common.drag
      end
      part_x = part_x + part_width
    end

    if hit.double then
      common.drag, mouse.held = nil, nil
      type_position(id, field)
      return
    end
    if drag and hit.held and hit.moved then
      local steps = steps_of(hit, drag.part)
      if steps ~= drag.steps then
        drag.steps = steps
        U.dirty = true
      end
    end
    if drag and hit.release then
      common.drag = nil
      if drag.steps ~= 0 then
        field.set(field.moved(drag.part, drag.steps))
      end
    end
  end

  return settings
end
