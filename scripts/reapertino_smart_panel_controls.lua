-- Smart Controls, part of the panel: the view "controls". All plug-ins of the strip beside each
-- other, each with its name and its groups of controls. Loaded by reapertino_panel_smart.lua.
local floor, max, min = math.floor, math.max, math.min

-- all sizes are pixels at 100%
local SIDE = 14 -- left and right of everything
local GROUP_PAD, GROUP_GAP = 10, 10 -- inside the frame of a group at both sides, between two frames
local BLOCK_GAP = 22 -- between two plug-ins, with a line in the middle
local ROW_GAP = 8 -- between two rows of controls
local EMPTY_BLOCK_W = 230 -- of a plug-in without controls

-- Heights: name_h of the line with the plug-ins, title_h of the titles of the groups, inner_h inside
-- a frame above and below together, rest_h what must stay free below.
-- In a low window the title of a group stands in the line of its frame
local NORMAL = { name_h = 24, title_h = 22, inner_h = 12, rest_h = 14, is_low = false }
local LOW = { name_h = 20, title_h = 6, inner_h = 8, rest_h = 10, is_low = true }
local MOST_ROWS = 3
local THREE_ROWS_FROM = 480 -- height of the window
local SCROLL_BAR_H = 12

local STATE_NOTES = { bypassed = "Bypassed", offline = "Offline", missing = "Missing" }

return function(Panel)
  local U = Panel.ui
  local C, M, px = U.c, U.mouse, U.px
  local SIZES = Panel.SIZES

  local function divide_round_up(value, divisor)
    return -(-value // divisor)
  end

  -- ---------------- Where everything goes ----------------

  -- Gives every block its x and w, and every group its x, w, columns and column_w, for this size of
  -- the controls and so many rows. -> the width of all together
  local function arrange(size, rows)
    local x = px(SIDE)
    for _, block in ipairs(Panel.layout.blocks) do
      local groups_w = 0
      for _, group in ipairs(block.groups) do
        group.columns = divide_round_up(#group, rows)
        group.column_w = px(size.narrowest)
        for _, control in ipairs(group) do
          group.column_w = max(group.column_w, Panel.control_width(control, size))
        end
        group.x = x + groups_w
        group.w = max(
          group.columns * group.column_w + 2 * px(GROUP_PAD),
          min(px(200), U.width(group.title, 13) + px(8))
        )
        groups_w = groups_w + group.w + px(GROUP_GAP)
      end
      if #block.groups == 0 then
        groups_w = px(EMPTY_BLOCK_W) + px(GROUP_GAP)
      end
      -- room for the name of the plug-in, the arrow and a note beside it
      local beside_name = block.source == "automatic" and 110 or 50
      local name_w = min(px(260), U.width(block.name, 12) + px(beside_name))
      block.x = x
      block.w = max(groups_w - px(GROUP_GAP), name_w)
      x = x + block.w + px(BLOCK_GAP)
    end
    return x - px(BLOCK_GAP) + px(SIDE)
  end

  -- does a group use so many rows? Four controls stand as 2 x 2 in three rows too
  local function uses_rows(rows)
    for _, block in ipairs(Panel.layout.blocks) do
      for _, group in ipairs(block.groups) do
        local columns = divide_round_up(#group, rows)
        if divide_round_up(#group, columns) >= rows then
          return true
        end
      end
    end
    return false
  end

  local function sum_of_heights(heights)
    return px(heights.name_h + heights.title_h + heights.inner_h + heights.rest_h)
  end

  -- Chooses how large the controls are and in how many rows they stand, and arranges them. As many
  -- rows as fit, then the largest controls that need no scrolling.
  -- -> {heights = NORMAL or LOW, size, rows, w}
  local function make_plan(w, h)
    local heights = NORMAL
    if h < sum_of_heights(NORMAL) + Panel.control_height(SIZES.small) then
      heights = LOW
    end
    local function plan(size, rows)
      return { heights = heights, size = size, rows = rows, w = arrange(size, rows) }
    end
    local function is_possible(size, rows)
      local rows_h = rows * Panel.control_height(size) + (rows - 1) * px(ROW_GAP)
      if sum_of_heights(heights) + rows_h > h then
        return false
      end
      return rows < MOST_ROWS or h > px(THREE_ROWS_FROM) and uses_rows(rows)
    end

    local first_size, first_rows
    for rows = MOST_ROWS, 1, -1 do
      for _, size in ipairs({ SIZES.large, SIZES.medium, SIZES.small }) do
        if is_possible(size, rows) then
          if not first_size then
            first_size, first_rows = size, rows
          end
          local fits = arrange(size, rows) <= w
          -- too much for the window: it scrolls, but the controls stay large enough
          local is_small_enough = size == SIZES.medium
            or size == SIZES.small and first_size == SIZES.small
          if fits or is_small_enough then
            return plan(size, rows)
          end
        end
      end
    end
    return plan(first_size or SIZES.small, first_rows or 1)
  end

  -- ---------------- A plug-in ----------------

  -- what stands beside the name of a plug-in, or nil
  local function note_of(block)
    if block.state ~= "ok" then
      return STATE_NOTES[block.state]
    elseif block.source == "automatic" and #block.groups > 0 then
      return "Automatic"
    end
  end

  -- The line above the controls: switch, name, arrow. The name stays in sight while its controls are
  -- scrolled. left: edge of the view. true: a menu was opened
  local function draw_block_name(block, x, y, h, left)
    local is_on = block.state == "ok"
    local name_x = max(x, min(left + px(8), x + block.w - px(120)))
    local name_w = min(U.width(block.name, 12), max(px(30), x + block.w - name_x - px(46)))

    local tip = is_on and "Bypass this plug-in" or "Turn this plug-in on"
    local power = U.hit("power" .. block.guid, name_x - px(3), y, px(20), h, tip)
    local power_alpha = power.over and 0.7 or 0.35
    if is_on then
      power_alpha = power.over and 1 or 0.85
    end
    U.icon("power", name_x, y, px(14), h, power_alpha)
    if power.click and Panel.ready(block) then
      Panel.toggle_bypass(block)
    end

    local menu_x = name_x + px(18)
    local answer = U.hit(
      "block" .. block.guid,
      menu_x,
      y,
      name_w + px(24),
      h,
      block.name .. "\nClick: menu. Double-click: open its window"
    )
    U.bold(block.name, name_x + px(20), y, name_w, h, 12, C.sc_title, nil)
    local arrow_x = name_x + px(20) + name_w + px(6)
    U.icon("b_chev", arrow_x, y, px(8), h, answer.over and 1 or 0.6)
    if answer.press or answer.right then
      M.held = nil
      Panel.block_menu(block, menu_x, y + h)
      return true
    end

    local note = note_of(block)
    local note_x = name_x + name_w + px(44)
    if note and note_x + U.width(note, 10) <= x + block.w then
      U.text(note, note_x, y, x + block.w - note_x, h, 10, C.sc_value, nil, 0.75)
    end
    return false
  end

  -- a group: frame, title and controls. y, h: of the frame, title_y: of the line above it
  local function draw_group(group, is_on, plan, x, y, h, title_y)
    local frame_alpha, title_alpha = 0.62, 0.95
    if not is_on then
      frame_alpha, title_alpha = 0.31, 0.55
    end
    if plan.heights.is_low then
      local title_w = group.w - px(30)
      local gap = U.width(U.shorten(group.title, 10, title_w), 10) + px(10)
      Panel.frame(x, y, group.w, h, frame_alpha, gap)
      local left, top = x + px(15), y - px(6)
      U.text(group.title, left, top, title_w, px(13), 10, C.sc_title, "c", title_alpha)
    else
      Panel.frame(x, y, group.w, h, frame_alpha)
      local title_h = px(plan.heights.title_h)
      U.text(group.title, x, title_y, group.w, title_h, 13, C.sc_title, "c", title_alpha)
    end

    local control_h = Panel.control_height(plan.size)
    local rows = divide_round_up(#group, group.columns)
    local rows_h = rows * control_h + (rows - 1) * px(ROW_GAP)
    local top = y + (h - rows_h) // 2
    if plan.heights.is_low then
      top = top + px(2)
    end
    local left = x + (group.w - group.columns * group.column_w) // 2
    for i, control in ipairs(group) do
      local column, row = (i - 1) % group.columns, (i - 1) // group.columns
      Panel.draw_control(
        control,
        left + column * group.column_w,
        top + row * (control_h + px(ROW_GAP)),
        group.column_w,
        plan.size
      )
    end
  end

  local function hide_block(block)
    for _, group in ipairs(block.groups) do
      for _, control in ipairs(group) do
        control.seen = false
      end
    end
  end

  -- ---------------- Scrolling ----------------

  -- the bar at the lower edge. all_w: width of all controls, w: of the view
  local function draw_scroll_bar(x, bottom, w, all_w)
    local hidden_w = all_w - w
    local bar_w, bar_y = w - px(16), bottom - px(8)
    local thumb_w = max(px(40), bar_w * w // all_w)
    local way = bar_w - thumb_w
    local thumb_x = x + px(8) + floor(way * Panel.scroll / hidden_w + 0.5)
    local answer = U.hit("bar", x, bottom - px(SCROLL_BAR_H), w, px(SCROLL_BAR_H))
    local thumb_alpha = (answer.over or answer.held) and 0.6 or 0.38
    U.box(x + px(8), bar_y, bar_w, px(4), px(2), { 0, 0, 0 }, 0.25)
    U.box(thumb_x, bar_y, thumb_w, px(4), px(2), C.hover, thumb_alpha)
    if answer.press then
      if M.x < thumb_x or M.x >= thumb_x + thumb_w then
        -- beside the thumb: its middle comes to the mouse
        Panel.scroll = (M.x - x - px(8) - thumb_w / 2) / way * hidden_w
      end
      Panel.scroll_drag = { from = max(0, min(hidden_w, Panel.scroll)) }
      U.dirty = true
    end
    if answer.held and Panel.scroll_drag and answer.moved then
      local moved = answer.dx * hidden_w / way
      Panel.scroll = max(0, min(hidden_w, Panel.scroll_drag.from + moved))
      U.dirty = true
    end
    if answer.release then
      Panel.scroll_drag = nil
    end
  end

  local function scroll_with_wheel(hidden_w)
    local step = M.hwheel
    if step == 0 then
      step = -U.take_wheel()
    end
    Panel.scroll = max(0, min(hidden_w, Panel.scroll + step * U.k * 0.8))
    U.dirty = true
  end

  -- ---------------- The view ----------------

  -- the menu of a right-click beside everything
  local function open_view_menu()
    local entries = {
      { "Open FX Chain", Panel.toggle_chain },
      {
        Panel.inspector_open and "Hide Inspector" or "Show Inspector",
        function()
          Panel.open_inspector(not Panel.inspector_open)
        end,
      },
      { "-" },
    }
    for _, block in ipairs(Panel.layout.blocks) do
      entries[#entries + 1] = { block.name, sub = Panel.layout_entries(block) }
    end
    U.menu(entries)
  end

  -- the mouse beside all controls
  local function use_background(hidden_w)
    if hidden_w > 0 and (M.wheel ~= 0 or M.hwheel ~= 0) then
      scroll_with_wheel(hidden_w)
    end
    if M.pressed and not M.taken then
      M.taken = true
      Panel.selected = nil
    end
    if M.right and not M.taken then
      M.taken = true
      open_view_menu()
    end
  end

  function Panel.draw_controls(x, y, w, h)
    local plan = make_plan(w, h)
    local heights = plan.heights
    local hidden_w = max(0, plan.w - w) -- how far it can be scrolled
    Panel.scroll = max(0, min(Panel.scroll, hidden_w))
    local origin = x - Panel.scroll
    if plan.w < w then
      origin = x + (w - plan.w) // 2
    end

    local frame_h = plan.rows * Panel.control_height(plan.size)
      + (plan.rows - 1) * px(ROW_GAP)
      + px(heights.inner_h)
    local below = hidden_w > 0 and px(10) or px(4)
    local free_h = h - px(heights.name_h + heights.title_h) - frame_h - below
    local top = y + max(0, min(free_h // 2, px(90)))
    local title_y = top + px(heights.name_h)
    local frame_y = title_y + px(heights.title_h)

    U.clip(x, y, w, h)
    for i, block in ipairs(Panel.layout.blocks) do
      local block_x = origin + block.x
      if block_x + block.w > x and block_x < x + w then
        if i > 1 then
          local line_x, line_y = block_x - px(BLOCK_GAP / 2), top + px(4)
          U.rect(line_x, line_y, px(1), frame_y + frame_h - line_y, C.sc_frame, 0.16)
        end
        if draw_block_name(block, block_x, top, px(heights.name_h), x) then
          U.clip()
          return
        end
        if #block.groups == 0 then
          Panel.draw_empty_block(block, block_x, frame_y, block.w, frame_h)
        end
        for _, group in ipairs(block.groups) do
          local is_on = block.state == "ok"
          draw_group(group, is_on, plan, origin + group.x, frame_y, frame_h, title_y)
        end
      else
        hide_block(block)
      end
    end
    if hidden_w > 0 then
      draw_scroll_bar(x, y + h, w, plan.w)
    end
    if U.inside(x, y, w, h) then
      use_background(hidden_w)
    end
    U.clip()
  end
end
