-- The bar at the top of the Flex panel: menus, switches and the zoom. In a narrower window some of it
-- is left out. A part of reapertino_panel_flex.lua.
local max, min = math.max, math.min

-- sizes in pixels at 100%
local BUTTON_Y, BUTTON_H = 7, 22
local MARGIN = 9

-- From these widths of the window on there is room for ...
local FOR_SETTINGS, FOR_SNAP = 520, 480
local FOR_SNAP_LABEL = 700
local FOR_SNAP_GRID, FOR_WIDE_SNAP_GRID = 620, 860
local FOR_QUANTIZE_TEXT = 760 -- or else only a picture
local FOR_WIDE_ZOOM = 900
local FOR_SWITCH = 940 -- "1 of 3"

return function(panel)
  local U, C, px = panel.ui, panel.ui.c, panel.ui.px
  local M = U.mouse
  local changes, menus, widgets = panel.Changes, panel.Menus, panel.Widgets
  local timeline, view, size = panel.Timeline, panel.view, panel.size
  local run, buttons = panel.Commands.run, widgets.buttons
  local bar = {}

  -- blue when it is on
  local function blue(is_on)
    return is_on and C.sq_blue
  end

  -- a button for one of panel.see
  local function see_button(name, picture, w, tip)
    return {
      id = name,
      pic = picture,
      w = px(w),
      on = blue(panel.see[name]),
      tip = tip,
      fn = function()
        panel.switch(name)
      end,
    }
  end

  -- a grey text, when the window is wide enough. Gives the new x
  local function label(text, x, y, h, is_shown)
    if not is_shown then
      return x
    end
    local w = U.width(text, 11)
    U.text(text, x, y, w + px(2), h, 11, C.sq_dim)
    return x + w + px(6)
  end

  -- does this command wait for the ear? Then its button looks as if it was done
  local function is_pending(id)
    return panel.pending and panel.pending.id == id
  end

  -- ---------------- Several are selected ----------------
  -- which one is shown: "Player 1 of 2", "1 of 3 selected"
  local function switch_text(number, is_short)
    local word = panel.are_players and not is_short and "Player " or ""
    return word .. number .. " of " .. #panel.entries
  end

  local function switch_tip()
    local count = #panel.entries
    local tip = "The hits of one"
    if panel.are_players then
      local names = {}
      for i, lane in ipairs(panel.lanes) do
        names[i] = lane.name
      end
      tip = "Player "
        .. panel.shown
        .. " of "
        .. count
        .. ":\n"
        .. widgets.name_list(names)
        .. "\nThe hits of one player"
    end
    tip = tip .. " are shown. Quantize and the settings change all " .. count
    if panel.left_out then
      tip = tip .. "\nLeft out: " .. panel.left_out
    end
    for _, entry in ipairs(panel.entries) do
      if entry.no then
        return tip .. ('\nLeft out: "%s". %s'):format(entry.name, entry.no)
      end
    end
    return tip
  end

  -- Which one is shown, and two arrows to the others. It stands in the bar, or in the settings of a
  -- narrow window (is_short)
  function bar.draw_switch(x, y, h, is_short)
    local text = switch_text(panel.shown, is_short)
    local widest = switch_text(#panel.entries, is_short) .. ", listening 99 %"
    local w = U.width(widest, 11) + px(8)
    if is_short then
      w = U.width(text, 11) + px(4)
    elseif panel.waiting > 0 and panel.is_ready then
      text = text .. ", listening " .. panel.percent .. " %"
    elseif not panel.are_players then
      text = text .. " selected"
    end
    return buttons(x, y, h, {
      {
        id = "before",
        pic = "fx_before",
        w = px(20),
        tip = "Show the one before",
        fn = function()
          run.show_next(-1)
        end,
      },
      { id = "which", text = text, w = w + px(7), tip = switch_tip(), still = true },
      {
        id = "next",
        pic = "fx_next",
        w = px(20),
        tip = "Show the next one",
        fn = function()
          run.show_next(1)
        end,
      },
    })
  end

  -- ---------------- The left side ----------------
  -- each of these gives the new x
  local function draw_menus(x, y, h)
    return buttons(x, y, h, {
      { id = "m_edit", text = "Edit", menu = true, w = px(54), press = menus.open_edit },
      { id = "m_fn", text = "Functions", menu = true, w = px(86), press = menus.open_functions },
      { id = "m_view", text = "View", menu = true, w = px(56), press = menus.open_view },
    })
  end

  local function draw_power(x, y, h)
    local is_on = changes.is_on("on")
    return buttons(x, y, h, {
      {
        id = "power",
        pic = "power",
        w = px(27),
        on = blue(is_on or is_pending("power")),
        off = not panel.doc,
        tip = is_on and "Flex off: hear the region as it was" or "Flex on",
        fn = run.power,
      },
    })
  end

  local function draw_quantize(x, y, h, w, has_text)
    return buttons(x, y, h, {
      {
        id = "quantize",
        pic = not has_text and "fx_quantize" or nil,
        text = "Quantize",
        w = w,
        on = blue(changes.is_on("quantize") or is_pending("quantize")),
        off = not panel.doc,
        tip = "Move all hits to the grid (Q)",
        fn = run.quantize,
      },
    })
  end

  -- without the label beside it the switch says itself what it is
  local function draw_snap(x, y, h, has_label)
    local tip = "A line you drag jumps to the grid. Hold Ctrl for the opposite"
    local button = see_button("snap", "power", 27, tip)
    if not has_label then
      button.pic, button.text, button.w = nil, "Snap", px(42)
    end
    return buttons(x, y, h, { button })
  end

  local function draw_snap_grid(x, y, h, w)
    local grid = panel.snap_grid
    local text = grid == "" and "As Quantize" or widgets.grid_name(grid)
    widgets.pop_up("snap_grid", x, y, w, h, text, function(menu_x, menu_y)
      U.menu(menus.snap_grids(), menu_x, menu_y)
    end, "Grid for dragging")
    return x + w
  end

  -- ---------------- The right side ----------------
  -- the slider goes from all of the region to the largest scale, each step by the same factor
  local zoom_time -- the time that stays where it is while the slider is dragged

  local function draw_zoom(x, y, w, h)
    local smallest = timeline.smallest_scale()
    local range = math.log(timeline.largest_scale() / smallest)
    local answer = U.hit("zoom", x - px(5), y, w + px(10), h, "Zoom")
    if answer.press or answer.held then
      local part = max(0, min(1, (M.x - x) / w))
      local fixed_x = zoom_time and max(0, min(size.w, timeline.x_of(zoom_time))) or nil
      timeline.zoom(smallest * math.exp(range * part), fixed_x)
    end
    if answer.press then
      local time = panel.playhead()
      local is_in_view = time > view.start and time < timeline.time_at(size.w)
      zoom_time = is_in_view and time or nil
    elseif answer.release then
      zoom_time = nil
    end
    local part = math.log(max(1, view.scale / timeline.smallest_scale())) / range
    widgets.slider(x, y, w, h, part)
  end

  -- left: where the buttons at the left end
  local function draw_right_side(left, y, h, window_w)
    local x = U.w - px(MARGIN)
    local zoom_w = px(window_w >= FOR_WIDE_ZOOM and 90 or 56)
    if panel.doc and size.w and x - zoom_w - px(48) > left + px(8) then
      U.icon("fx_large", x - px(12), y, px(12), h, 0.8)
      x = x - px(20)
      draw_zoom(x - zoom_w, y, zoom_w, h)
      x = x - zoom_w - px(8)
      U.icon("fx_small", x - px(10), y, px(10), h, 0.8)
      x = x - px(18)
    end
    if x - px(58) > left then
      buttons(x - px(58), y, h, {
        {
          id = "fit",
          pic = "fx_fit",
          w = px(29),
          on = view.shows_all and panel.doc and C.sq_blue,
          off = not panel.doc,
          tip = "Show the whole region",
          fn = timeline.show_all,
        },
        see_button("catch", "fx_catch", 29, "Catch playhead: the view follows it"),
      })
    end
  end

  -- ---------------- All of it ----------------
  function bar.draw()
    U.rect(0, 0, U.w, size.bar_h, C.sq_bar)
    U.rect(0, size.bar_h - 1, U.w, 1, C.sq_line)
    local window_w = U.w / U.k
    local x, y, h = px(MARGIN), px(BUTTON_Y), px(BUTTON_H)
    x = draw_menus(x, y, h) + px(8)
    if window_w >= FOR_SETTINGS then
      x = buttons(x, y, h, { see_button("side", "sq_settings", 27, "Settings") }) + px(16)
    end
    x = panel.Modes.draw_switch(x, y, h, window_w) + px(8)
    x = draw_power(x, y, h) + px(12)

    local has_text = window_w >= FOR_QUANTIZE_TEXT
    local quantize_w = px(has_text and 70 or 29)
    if x + quantize_w <= U.w - px(4) then
      x = draw_quantize(x, y, h, quantize_w, has_text) + px(16)
    end
    if window_w >= FOR_SNAP then
      local has_label = window_w >= FOR_SNAP_LABEL
      x = label("Snap:", x, y, h, has_label)
      x = draw_snap(x, y, h, has_label) + px(2)
      if window_w >= FOR_SNAP_GRID then
        x = draw_snap_grid(x, y, h, px(window_w >= FOR_WIDE_SNAP_GRID and 128 or 96))
      end
    end
    if #panel.entries > 1 and window_w >= FOR_SWITCH then
      x = bar.draw_switch(x + px(12), y, h, false)
    end
    draw_right_side(x, y, h, window_w)
  end

  return bar
end
