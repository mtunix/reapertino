-- The bar at the top of the Flex Pitch view: menus, switches and the zoom. In a narrower window some of
-- it is left out. A part of reapertino_panel_pitch.lua. The bar of Flex Time is
-- reapertino_flex_panel_bar.lua.
local max, min = math.max, math.min

-- sizes in pixels at 100%
local BUTTON_Y, BUTTON_H = 7, 22
local MARGIN = 9

-- From these widths of the window on there is room for ...
local FOR_SETTINGS, FOR_SNAP = 520, 520
local FOR_SNAP_LABEL = 700
local FOR_WIDE_ZOOM = 900
local FOR_SWITCH = 940 -- "1 of 3", or else it stands in the settings

return function(panel)
  local U, C, px = panel.ui, panel.ui.c, panel.ui.px
  local M = U.mouse
  local shared, see, view, size = panel.shared, panel.see, panel.view, panel.size
  local canvas, menus, run = panel.Canvas, panel.Menus, panel.Commands
  local buttons = shared.group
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
      on = blue(see[name]),
      tip = tip,
      fn = function()
        shared.switch(name)
      end,
    }
  end

  -- ---------------- Several are selected ----------------
  local function switch_text()
    return panel.shown .. " of " .. #panel.entries
  end

  -- does the switch stand in the bar? Or else in the settings
  function bar.has_switch()
    return U.w / U.k >= FOR_SWITCH
  end

  -- so much room it needs in the settings
  function bar.switch_width()
    local count = #panel.entries
    return px(51) + U.width(count .. " of " .. count, 11)
  end

  -- which one is shown, and two arrows to the others. Gives the new x
  function bar.draw_switch(x, y, h)
    local text = switch_text()
    local tip = "The notes of one region are shown. The settings change all " .. #panel.entries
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
      { id = "which", text = text, w = U.width(text, 11) + px(11), tip = tip, still = true },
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

  -- is_on: is Flex Pitch on?
  local function draw_power(x, y, h, is_on)
    return buttons(x, y, h, {
      {
        id = "power",
        pic = "power",
        w = px(27),
        on = blue(is_on),
        off = not panel.current,
        tip = is_on and "Flex Pitch off: hear the region as it was sung" or "Flex Pitch on",
        fn = run.power,
      },
    })
  end

  local function draw_correct(x, y, h, w, is_on)
    local is_corrected = is_on and panel.current.doc.set.correct > 0
    -- while it waits for the ear it looks as if it was done
    local is_pending = panel.pending and panel.pending.id == "correct"
    return buttons(x, y, h, {
      {
        id = "correct",
        text = "Correct",
        w = w,
        on = blue(is_corrected or is_pending),
        off = not panel.current,
        tip = "Move all notes to the scale and calm them a little (Q)",
        fn = run.correct,
      },
    })
  end

  -- without the label beside it the switch says itself what it is
  local function draw_snap(x, y, h, has_label)
    local tip = "A note you drag jumps from note to note. Hold Ctrl for the opposite"
    local button = see_button("snap", "power", 27, tip)
    if not has_label then
      button.pic, button.text, button.w = nil, "Snap", px(42)
    end
    return buttons(x, y, h, { button })
  end

  -- ---------------- The right side ----------------
  -- the slider goes from all of the region to the largest scale, each step by the same factor
  local zoom_time -- the time that stays where it is while the slider is dragged

  local function draw_zoom(x, y, w, h)
    local smallest = canvas.smallest_scale()
    local range = math.log(canvas.largest_scale() / smallest)
    local answer = U.hit("zoom", x - px(5), y, w + px(10), h, "Zoom")
    if answer.press or answer.held then
      local part = max(0, min(1, (M.x - x) / w))
      local fixed_x = zoom_time and max(0, min(size.w, canvas.x_of(zoom_time))) or nil
      canvas.zoom(smallest * math.exp(range * part), fixed_x)
    end
    if answer.press then
      local time = panel.playhead()
      local is_in_view = time > view.start and time < canvas.time_at(size.w)
      zoom_time = is_in_view and time or nil
    elseif answer.release then
      zoom_time = nil
    end
    shared.slider(x, y, w, h, math.log(max(1, view.scale / smallest)) / range)
  end

  -- left: where the buttons at the left end
  local function draw_right_side(left, y, h, window_w)
    local x = U.w - px(MARGIN)
    local zoom_w = px(window_w >= FOR_WIDE_ZOOM and 90 or 56)
    local has_picture = panel.current and size.w > 0 and size.y
    if has_picture and x - zoom_w - px(48) > left + px(8) then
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
          on = view.shows_all and not view.own_row and panel.current and C.sq_blue,
          off = not panel.current,
          tip = "Show the whole region",
          fn = canvas.show_all,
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
    x = shared.modes(x, y, h, window_w) + px(8)
    local is_on = panel.current and panel.current.doc.set.on
    x = draw_power(x, y, h, is_on) + px(12)

    local correct_w = px(66)
    if x + correct_w <= U.w - px(4) then
      x = draw_correct(x, y, h, correct_w, is_on) + px(16)
    end
    local has_label = window_w >= FOR_SNAP_LABEL
    if has_label then
      local w = U.width("Snap:", 11)
      U.text("Snap:", x, y, w + px(2), h, 11, C.sq_dim)
      x = x + w + px(6)
    end
    if window_w >= FOR_SNAP then
      x = draw_snap(x, y, h, has_label) + px(12)
    end
    if #panel.entries > 1 and bar.has_switch() then
      x = bar.draw_switch(x, y, h)
    end
    draw_right_side(x, y, h, window_w)
  end

  return bar
end
