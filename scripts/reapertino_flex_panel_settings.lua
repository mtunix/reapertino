-- The settings at the left of the Flex panel, one line for each. A part of
-- reapertino_panel_flex.lua.
local max, min, abs = math.max, math.min, math.abs

-- sizes in pixels at 100%
local LABEL_W, VALUE_W = 74, 46
local LARGEST_PICTURE = 150
local WIDE_WINDOW = 940 -- narrower than this, "1 of 3" stands here and not in the bar
local FINE = 0.1 -- with Shift the slider goes so much slower

-- The lines with a slider: the setting (see memory.defaults in reapertino_flex_memory.lua), its
-- limits, the value of Alt-click, and the name of the undo step
local STRENGTH = {
  setting = "strength",
  label = "Strength",
  tip = "How far the hits go to the grid. Alt-click: 100 %",
  low = 0,
  high = 100,
  normal = 100,
  undo_name = "Flex strength",
}
local LEAVE = {
  setting = "leave",
  label = "Leave alone",
  tip = "A hit that is this close to the grid stays as it was played",
  low = 0,
  high = 60,
  normal = nil, -- F.defaults().leave
  undo_name = "Flex range",
}
local SWING = {
  setting = "swing",
  label = "Swing",
  tip = "Every second line comes later. Alt-click: 50 %",
  low = 50,
  high = 75,
  normal = 50,
  undo_name = "Flex swing",
}
local HITS = {
  setting = "sense",
  label = "Hits",
  tip = "Fewer or more hits. Alt-click: the usual number",
  low = 0,
  high = 100,
  normal = 50,
  undo_name = "Flex hits",
}

return function(panel)
  local U, F, C, px = panel.ui, panel.engine, panel.ui.c, panel.ui.px
  local M = U.mouse
  local changes, menus, widgets = panel.Changes, panel.Menus, panel.Widgets
  local round, size = panel.round, panel.size
  local settings = {}
  LEAVE.normal = F.defaults().leave

  -- ---------------- A line with a slider ----------------
  -- the mouse moves the slider. slider_x, slider_w: its place
  local function drag_slider(line, slider_x, slider_w)
    local drag, range = panel.drag, line.high - line.low
    drag.place = drag.place + (M.x - drag.mouse_x) * (M.shift and FINE or 1)
    drag.mouse_x = M.x
    local value = round(line.low + (drag.place - slider_x) * range / slider_w)
    value = max(line.low, min(line.high, value))
    if value == panel.doc.set[line.setting] then
      return
    end
    if panel.work or changes.begin(line.undo_name, true) then
      panel.work.options = { takes_over = changes.NEEDS_QUANTIZE[line.setting] }
      changes.preview(function(doc)
        doc.set[line.setting] = value
        if line ~= HITS then
          doc.set.quantize = true
        end
      end)
    end
  end

  local function type_value(line, id, value)
    changes.type_in(id, tostring(value), function(text)
      local typed = tonumber((text:gsub("[^%d,.-]", ""):gsub(",", ".")))
      if typed and panel.doc then
        typed = max(line.low, min(line.high, round(typed)))
        if typed ~= panel.doc.set[line.setting] then
          changes.set(line.setting, typed, line.undo_name)
        end
      end
    end)
  end

  -- show: fn(value) gives the text behind the slider
  local function draw_slider_line(line, x, y, w, h, show, is_dim)
    local setting, is_off = line.setting, panel.must_wait()
    local range = line.high - line.low
    local label_w, value_w = px(LABEL_W), px(VALUE_W)
    local slider_x, slider_w = x + label_w + px(5), w - label_w - value_w - px(10)
    local alpha = is_dim and 0.6 or 1
    U.text(line.label, x, y, label_w, h, 11, C.sq_text, nil, alpha)

    local slider_id, answer = "s_" .. setting, {}
    if not is_off then
      answer = U.hit(slider_id, slider_x - px(6), y, slider_w + px(12), h, line.tip)
    end
    if answer.press and M.alt then
      changes.set(setting, line.normal, line.undo_name)
      M.held = nil
    elseif answer.press then
      local knob = slider_x + (panel.doc.set[setting] - line.low) * slider_w / range
      changes.flush()
      -- beside the knob it jumps to the mouse
      local place = abs(M.x - knob) <= px(6) and knob or M.x
      panel.drag = { kind = "slider", id = setting, place = place, mouse_x = M.x }
    end
    if answer.held and panel.drag and panel.drag.id == setting then
      drag_slider(line, slider_x, slider_w)
    end
    local value = panel.doc.set[setting]
    widgets.slider(slider_x, y, slider_w, h, (value - line.low) / range, is_dim or is_off)

    local value_id, value_x = "t_" .. setting, x + w - value_w
    if U.typing(value_id, value_x + px(4), y, value_w - px(6), h, 11, C.sq_text, "r") then
      return
    end
    answer = is_off and {} or U.hit(value_id, value_x, y, value_w, h, "Double-click to type")
    local ink = answer.over and widgets.WHITE or C.sq_text
    U.text(show(value), value_x, y, value_w - px(2), h, 11, ink, "r", alpha)
    if answer.double then
      type_value(line, value_id, value)
    end
  end

  -- ---------------- The other lines ----------------
  local function draw_name(x, y, w)
    local doc, lanes, h = panel.doc, panel.lanes, px(20)
    local count, entries = #doc.members, #panel.entries
    U.box(x, y + px(2), px(4), px(16), px(2), lanes[1].ink)
    local name_x, name_w = x + px(11), w - px(11)
    local has_switch = entries > 1 and U.w / U.k < WIDE_WINDOW
    if has_switch then
      name_w = name_w - (px(44) + U.width(entries .. " of " .. entries, 11) + px(7))
    end

    local text = lanes[1].name
    if count > 1 and doc.added > 0 then
      text = ("%d selected, %d more move%s along"):format(
        count - doc.added,
        doc.added,
        doc.added == 1 and "s" or ""
      )
    elseif count > 1 then
      text = count .. " regions as one"
    end
    U.text(text, name_x, y, name_w, h, 12, C.sq_text)
    if has_switch then
      panel.Bar.draw_switch(name_x + name_w, y, h, true)
    end

    -- a click on the switch may have changed what is shown
    local selected, added = {}, {}
    for i, member in ipairs(panel.doc and panel.doc.members or {}) do
      table.insert(member.added and added or selected, panel.lanes[i].name)
    end
    local tip = widgets.name_list(selected)
    if #added > 0 then
      tip = tip .. "\nNot selected, but flexed together with it:\n" .. widgets.name_list(added)
    end
    U.hit("name", x, y, px(11) + name_w, h, tip)
  end

  -- field: {x, y, w, h}, the place for what is not a slider
  local function draw_quantize(x, y, h, field)
    local set = panel.doc.set
    local text = "Off (" .. set.grid .. ")"
    if set.quantize then
      text = widgets.grid_name(set.grid)
    end
    U.text("Quantize", x, y, px(LABEL_W), h, 11, C.sq_text)
    widgets.pop_up(
      "q_grid",
      field.x,
      y + field.y,
      field.w,
      field.h,
      text,
      function(menu_x, menu_y)
        U.menu(menus.quantize(), menu_x, menu_y)
      end,
      "The grid for the hits",
      { off = panel.must_wait(), dim = not set.quantize, back = C.sq_side_box }
    )
  end

  local function draw_feel(x, y, h, field, is_dim)
    local set, feel = panel.doc.set, panel.feel
    U.text("Keep the feel", x, y, px(LABEL_W) + px(4), h, 11, C.sq_text, nil, is_dim and 0.6 or 1)
    widgets.buttons(field.x, y + field.y, field.h, {
      {
        id = "feel",
        text = set.feel and "On" or "Off",
        w = px(42),
        on = set.feel and C.sq_blue,
        off = panel.must_wait(),
        tip = "Beats that are always a little late or early stay so. Quantize only takes away what is loose",
        fn = function()
          changes.set("feel", not set.feel, "Flex feel")
        end,
      },
    }, C.sq_side_box)
    if feel then
      local _, sentence = widgets.feel_in_words()
      local text = round(abs(feel.ms)) .. " ms " .. (feel.ms > 0 and "late" or "early")
      U.text(text, field.x + px(48), y, field.w - px(50), h, 10, C.sq_dim, "r")
      U.hit("felt", field.x + px(48), y, field.w - px(48), h, sentence)
    end
  end

  local function draw_no_swing(x, y, h, field)
    U.text(SWING.label, x, y, px(LABEL_W), h, 11, C.sq_dim, nil, 0.6)
    U.text("only 1/8 and 1/16", field.x, y, field.w, h, 10, C.sq_dim, "r", 0.7)
  end

  local function draw_sound(x, y, h, field)
    local sound = panel.doc.set.sound
    U.text("Sound", x, y, px(LABEL_W), h, 11, C.sq_text)
    widgets.pop_up(
      "sound",
      field.x,
      y + field.y,
      field.w,
      field.h,
      widgets.sound_name(sound),
      function(menu_x, menu_y)
        U.menu(menus.sounds(), menu_x, menu_y)
      end,
      "How REAPER stretches. " .. menus.sound_text(sound),
      { off = panel.must_wait(), back = C.sq_side_box }
    )
  end

  -- ---------------- All of it ----------------
  function settings.draw()
    local x, y, w = px(12), size.bar_h, size.side_w - px(24)
    U.rect(0, y, size.side_w, U.h - y, C.sq_side)
    U.rect(size.side_w - 1, y, 1, U.h - y, C.sq_side_edge)
    if not panel.doc then
      return
    end
    y = y + px(8)
    draw_name(x, y, w)
    y = y + px(25)

    local h = size.line_h
    local field_h = min(h - px(3), px(20))
    local field = {
      x = x + px(LABEL_W) + px(5) - px(2),
      y = (h - field_h) // 2,
      w = w - px(LABEL_W) - px(3),
      h = field_h,
    }
    local set = panel.doc.set
    local no_quantize = not set.quantize
    draw_quantize(x, y, h, field)
    y = y + h
    draw_slider_line(STRENGTH, x, y, w, h, widgets.in_percent, no_quantize)
    y = y + h
    draw_slider_line(LEAVE, x, y, w, h, function(ms)
      return ms == 0 and "Off" or widgets.in_ms(ms)
    end, no_quantize)
    y = y + h
    draw_feel(x, y, h, field, no_quantize)
    y = y + h
    if F.can_swing(set.grid) then
      draw_slider_line(SWING, x, y, w, h, widgets.in_percent, no_quantize)
    else
      draw_no_swing(x, y, h, field)
    end
    y = y + h
    -- here the number of hits says more than the value
    draw_slider_line(HITS, x, y, w, h, function()
      return panel.is_ready and tostring(panel.plan and #panel.plan.points or 0) or ""
    end, false)
    y = y + h
    draw_sound(x, y, h, field)
    y = y + h + px(6)

    local picture_h = 0
    if size.has_timing then
      local room = U.h - y - px(9)
      picture_h = min(px(LARGEST_PICTURE), size.has_hint and room - px(24) or room)
      panel.Timing.draw(x, y, w, picture_h)
      picture_h = picture_h + px(4)
    end
    -- its place is always kept, so that nothing jumps
    if size.has_hint then
      panel.Hint.draw(x, y + picture_h, w, px(20))
    end
  end

  return settings
end
