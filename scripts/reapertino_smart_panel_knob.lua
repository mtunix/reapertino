-- Smart Controls, part of the panel: one control. Its name above, a knob, switch or menu, its value
-- below, and what the mouse does with it. Loaded by reapertino_panel_smart.lua.
--
-- The pictures of the knobs are made by panels/parts/smart.py.
local r = reaper
local floor, ceil, max, min, abs = math.floor, math.ceil, math.max, math.min, math.abs

-- The three sizes of a control, in pixels at 100%:
--   art                  end of the names of its pictures
--   diameter             of the knob, as in panels/parts/smart.py
--   name_h, value_h      height of the lines above and below the knob
--   overlap              how far the value moves up into the open end of the scale
--   text                 size of the letters
--   narrowest, widest    column of such a control
--   switch_w, switch_h, menu_h
local SIZES = {
  large = {
    art = "l",
    diameter = 66,
    name_h = 16,
    value_h = 15,
    overlap = 8,
    text = 11,
    narrowest = 104,
    widest = 132,
    switch_w = 46,
    switch_h = 26,
    menu_h = 22,
  },
  medium = {
    art = "m",
    diameter = 48,
    name_h = 15,
    value_h = 14,
    overlap = 5,
    text = 11,
    narrowest = 86,
    widest = 112,
    switch_w = 38,
    switch_h = 22,
    menu_h = 22,
  },
  small = {
    art = "s",
    diameter = 34,
    name_h = 13,
    value_h = 13,
    overlap = 4,
    text = 10,
    narrowest = 70,
    widest = 96,
    switch_w = 30,
    switch_h = 17,
    menu_h = 19,
  },
}
-- the scale around a knob: number of lines, degrees to both sides of the top. As in
-- panels/parts/smart.py
local TICKS, TURN = 21, 150

-- how far one notch of the mouse wheel (120) turns a knob, and with Shift or Ctrl
local WHEEL_NOTCH, WHEEL_STEP, FINE_WHEEL_STEP = 120, 0.02, 0.002
-- the wheel has no end: a turn is over when it rests this long
local WHEEL_RESTS_AFTER = 0.35 -- seconds

-- colours of the sign for an automation line, by the automation mode
local MODE_COLORS = { [0] = "dim", "read", "touch", "write", "latch", "preview" }
local LAST_MODE = 5

return function(Panel)
  local U, E = Panel.ui, Panel.engine
  local C, M, px = U.c, U.mouse, U.px
  Panel.SIZES = SIZES

  -- ---------------- Sizes ----------------

  -- width and height of the picture of a knob with its scale
  local function ring_of(size)
    return (U.size("sc_ticks_" .. size.art))
  end

  function Panel.control_height(size)
    return px(size.name_h) + ring_of(size) - px(size.overlap) + px(size.value_h)
  end

  -- how wide the column of a control wants to be
  function Panel.control_width(control, size)
    local for_label = min(px(size.widest), U.width(control.label, size.text) + px(10))
    if not control.longest then
      return for_label
    end
    local for_steps = min(px(size.widest + 14), U.width(control.longest, size.text) + px(38))
    return max(for_label, for_steps)
  end

  -- ---------------- Drawing ----------------

  -- What is drawn of a control:
  --   works    its parameter can be read and turned
  --   live     ... and its plug-in is on, so it is heard
  --   asleep   why it is not heard, because another parameter is off, or nil
  --   place    from 0 to 1
  --   value    the text below it
  local function state_of(control)
    local strip, main = Panel.strip, control.main
    local state = { place = 0, value = "" }
    if main and E.there(strip, main.f) and E.is_online(main.f) then
      state.works = true
      state.live = main.f.state == "ok"
      state.asleep = state.live and E.asleep(strip, control) or nil
      state.place = E.get(strip, control)
      state.value = E.shown(strip, control)
    elseif not main and E.is_online(control.block) then
      state.value = "Unmapped"
    end
    return state
  end

  -- how strong something is drawn: normal, not heard now, plug-in off
  local function strength(state, normal, asleep, off)
    if not state.live then
      return off
    end
    return state.asleep and asleep or normal
  end

  local function tip_of(control, state)
    local tip = control.label
    if control.main then
      if #control.maps > 1 then
        tip = tip .. " (" .. #control.maps .. " parameters)"
      elseif control.main.name ~= control.label then
        tip = tip .. "\n" .. E.tidy(control.main.name)
      end
    end
    if control.kind == "knob" then
      tip = tip
        .. "\nDrag up and down, with Shift in small steps. Double-click to type, Alt-click for the default"
    end
    if state.asleep then
      tip = tip .. "\nNot heard now: " .. state.asleep
    end
    return tip
  end

  local function draw_name(control, state, x, y, w, size)
    local name_h = px(size.name_h)
    if U.typing("name" .. control.id, x + px(4), y, w - px(8), name_h, size.text, C.text, "c") then
      local line_h = max(1, px(1))
      U.rect(x + px(4), y + name_h - line_h, w - px(8), line_h, C.accent)
    else
      local alpha = strength(state, 0.95, 0.6, 0.5)
      U.text(control.label, x + px(2), y, w - px(4), name_h, size.text, C.sc_label, "c", alpha)
    end
  end

  -- a switch in the middle of the box
  local function draw_switch(control, state, x, y, w, h, size, is_over)
    local main = control.main
    -- asked once per layout: the steps of a parameter do not change
    if not control.steps then
      control.steps = E.steps(Panel.strip, main.f.fx, main.p) or false
    end
    local is_on = state.place >= 0.5
    if control.steps then
      local step = E.step_at(control.steps, Panel.strip, main.f, main.p)
      is_on = step == 2
      state.value = control.steps[step].text
    end
    if main.lo > main.hi then
      is_on = not is_on
    end
    local alpha = strength(state, 1, 0.55, 0.4)
    local switch_w, switch_h = px(size.switch_w), px(size.switch_h)
    local left, top, line = x + (w - switch_w) // 2, y + (h - switch_h) // 2, px(1)
    U.box(
      left - line,
      top - line,
      switch_w + 2 * line,
      switch_h + 2 * line,
      switch_h // 2 + line,
      C.sc_frame,
      0.30 * alpha
    )
    U.box(left, top, switch_w, switch_h, switch_h // 2, is_on and C.on or C.sc_well, alpha)
    if is_on then
      U.box(left, top, switch_w, switch_h, switch_h // 2, C.accent, 0.55 * alpha)
    end
    local gap = px(3)
    local button = switch_h - 2 * gap
    local button_x = left + gap
    if is_on then
      button_x = left + switch_w - button - gap
    end
    local button_alpha = (is_over and 1 or 0.88) * alpha
    U.box(button_x, top + gap, button, button, button // 2, C.sc_label, button_alpha)
  end

  -- a menu in the middle of the box. The value stands inside, not below
  local function draw_menu(state, x, y, w, h, size, is_over)
    local alpha = strength(state, 1, 0.55, 0.4)
    local menu_h, line = px(size.menu_h), px(1)
    local left, top, menu_w = x + px(4), y + (h - menu_h) // 2, w - px(8)
    U.box(
      left - line,
      top - line,
      menu_w + 2 * line,
      menu_h + 2 * line,
      px(6),
      C.sc_frame,
      0.30 * alpha
    )
    U.box(left, top, menu_w, menu_h, px(5), C.sc_well, alpha)
    if is_over then
      U.box(left, top, menu_w, menu_h, px(5), C.hover, 0.08)
    end
    local arrows_w = U.size("updown")
    local text_w = menu_w - px(14) - arrows_w
    U.text(state.value, left + px(7), top, text_w, menu_h, size.text, C.sc_label, nil, alpha)
    U.icon("updown", left + menu_w - arrows_w - px(5), top, arrows_w, menu_h, 0.7 * alpha)
    state.value = ""
  end

  -- The lines of the scale between two places, lit. Each line is copied out of a picture where all
  -- are lit: the smallest box around it. The formula is that of panels/parts/smart.py
  local function draw_lit_lines(size, x, y, from, to)
    local k = U.k
    local art = U.art("sc_lit_" .. size.art)
    local art_x, art_y, art_w = art[1], art[2], art[3]
    local radius = size.diameter / 2 + max(2.2, size.diameter * 0.05)
    local inner = (radius - 0.6) * k
    local outer = (radius + size.diameter * 0.105 + 0.6) * k
    local half_line = 1.4 * k
    gfx.mode = 0
    for i = 0, TICKS - 1 do
      local place = i / (TICKS - 1)
      if place >= from - 1e-6 and place <= to + 1e-6 then
        local angle = math.rad(-TURN + 2 * TURN * place)
        local dx, dy = math.sin(angle), -math.cos(angle)
        local reach_x, reach_y = half_line * abs(dy) + 0.4, half_line * abs(dx) + 0.4
        local left = max(0, floor(art_w / 2 + min(dx * inner, dx * outer) - reach_x))
        local top = max(0, floor(art_w / 2 + min(dy * inner, dy * outer) - reach_y))
        local right = min(art_w, ceil(art_w / 2 + max(dx * inner, dx * outer) + reach_x))
        local bottom = min(art_w, ceil(art_w / 2 + max(dy * inner, dy * outer) + reach_y))
        local w, h = right - left, bottom - top
        gfx.a = 0.92
        gfx.blit(1, 1, 0, art_x + left, art_y + top, w, h, x + left, y + top, w, h)
      end
    end
  end

  local function draw_knob(control, state, x, y, size, answer)
    local ring = ring_of(size)
    local knob = "sc_knob_" .. size.art
    U.image("sc_shadow_" .. size.art, x, y, strength(state, 1, 0.55, 0.4))
    local scale_alpha = 0.5
    if control.main then
      scale_alpha = state.asleep and 0.6 or 1
    end
    U.image("sc_ticks_" .. size.art, x, y, scale_alpha)
    if state.works and not state.asleep then
      local start = control.two and 0.5 or 0
      draw_lit_lines(size, x, y, min(start, state.place), max(start, state.place))
    end
    local knob_w = U.size(knob)
    local pictures = U.art(knob)[5]
    U.image(
      knob,
      x + (ring - knob_w) // 2,
      y + (ring - knob_w) // 2,
      strength(state, 1, 0.6, 0.55),
      floor(state.place * (pictures - 1) + 0.5)
    )
    if state.works and (answer.over or answer.held) then
      local disc = knob_w - 2 * px(1)
      local offset = (ring - disc) // 2
      local alpha = answer.held and 0.07 or 0.04
      U.box(x + offset, y + offset, disc, disc, disc // 2, C.hover, alpha)
    end
  end

  -- the sign for an automation line, in the colour of the automation mode
  local function draw_line_sign(x, y, w, h)
    local _, sign_h = U.size("sc_line")
    local mode = r.GetGlobalAutomationOverride()
    if mode < 0 or mode > LAST_MODE then
      mode = r.GetTrackAutomationMode(Panel.strip)
    end
    local color = C[MODE_COLORS[mode] or "dim"]
    U.box(x, y + (h - sign_h) // 2 - px(2), w, sign_h + px(4), px(3), color, 0.95)
    U.icon("sc_line", x, y, w, h, 1)
  end

  local function draw_value(control, state, x, y, w, size)
    local value_h = px(size.value_h)
    local id = "value" .. control.id
    if U.edit and U.edit.id == id then
      local field_w = min(w, px(96))
      local field_x = x + (w - field_w) // 2
      U.box(field_x, y - px(1), field_w, value_h + px(2), px(4), C.field)
      U.typing(id, field_x + px(4), y, field_w - px(8), value_h, size.text, C.text, "c")
      return
    end
    if state.value == "" and not control.has_line then
      return
    end
    local sign_w = control.has_line and U.size("sc_line") + px(4) or 0
    local value = U.shorten(state.value, size.text, w - px(4) - sign_w)
    local value_w = U.width(value, size.text)
    local left = x + (w - value_w - sign_w) // 2
    if control.has_line then
      draw_line_sign(left - px(2), y, sign_w, value_h)
      left = left + px(2)
    end
    local alpha = strength(state, 1, 0.7, 0.6)
    U.text(value, left + sign_w, y, value_w + 2, value_h, size.text, C.sc_value, nil, alpha)
  end

  -- ---------------- Mouse ----------------

  -- turns a knob with the wheel. Many small turns are one, until the wheel rests
  function Panel.turn_with_wheel(control, step)
    local wheel = Panel.wheel_turn
    if not wheel or wheel.id ~= control.id then
      Panel.finish_wheel()
      wheel = { id = control.id, turn = E.begin(Panel.strip, control.label, { control }) }
      Panel.wheel_turn = wheel
    end
    wheel.till = M.now + WHEEL_RESTS_AFTER
    local place = max(0, min(1, wheel.turn.list[1].now + step))
    if not E.turn(wheel.turn, 1, place) then
      Panel.let_go()
    end
    U.dirty = true
  end

  local function begin_drag(control, place)
    Panel.knob_drag = {
      id = control.id,
      place = place, -- where the control was when the mouse was at y
      y = M.y,
      fine = Panel.is_fine(),
      turn = E.begin(Panel.strip, control.label, { control }),
    }
  end

  local function continue_drag()
    local drag = Panel.knob_drag
    local present = drag.turn.list[1].now
    local fine = Panel.is_fine()
    if fine ~= drag.fine then
      drag.fine, drag.place, drag.y = fine, present, M.y
    end
    local place = Panel.dragged_place(drag.place, drag.y, fine)
    local reached = max(0, min(1, place))
    -- beyond its end nothing is counted, so it turns back at once
    if place ~= reached then
      drag.place, drag.y = reached, M.y
    end
    if reached ~= present then
      if not E.turn(drag.turn, 1, reached) then
        Panel.let_go()
      end
      U.dirty = true
    end
  end

  -- drag, double-click and Alt-click on a knob. true: nothing else happens at this click
  local function use_knob(control, state, answer)
    local drag = Panel.knob_drag
    if answer.press and M.alt then
      M.held = nil
      Panel.set_to_default(control)
    elseif answer.double then
      M.held = nil
      Panel.type_value(control)
      return true
    elseif answer.press then
      begin_drag(control, state.place)
    elseif answer.held and answer.moved and drag and drag.id == control.id then
      continue_drag()
    end
    return false
  end

  local function use_wheel(control)
    local notches = U.take_wheel() / WHEEL_NOTCH
    if not Panel.ready(control.block, control) then
      return
    end
    if control.kind == "knob" then
      local step = Panel.is_fine() and FINE_WHEEL_STEP or WHEEL_STEP
      Panel.turn_with_wheel(control, notches * step)
    else
      Panel.next_step(control, notches > 0 and 1 or -1)
    end
  end

  -- a press on the control. true: that was all
  local function use_press(control, state, answer, knob_y)
    Panel.select(control)
    if Panel.learn then
      return true -- a click only chooses which control learns
    end
    if answer.double and M.y < knob_y then
      M.held = nil
      Panel.rename(control, "name" .. control.id)
      return true
    end
    if not control.main then
      M.held = nil
      Panel.choose_target(control, 1)
      return true
    end
    if not Panel.ready(control.block, control) or not state.works then
      M.held = nil
      return true
    end
    Panel.finish_wheel()
    return false
  end

  -- knob_y: where the name ends; menu_x, menu_y: where the menu of the steps opens
  local function use_mouse(control, state, answer, knob_y, menu_x, menu_y)
    if answer.right then
      Panel.control_menu(control)
      return
    end
    if answer.press and use_press(control, state, answer, knob_y) then
      return
    end
    if Panel.learn or not state.works then
      return
    end
    if control.kind == "switch" then
      if answer.click then
        Panel.next_step(control, 0)
      end
    elseif control.kind == "menu" then
      if answer.press then
        M.held = nil
        Panel.step_menu(control, menu_x, menu_y)
        return
      end
    elseif use_knob(control, state, answer) then
      return
    end
    if answer.release then
      Panel.finish_drag()
    end
    if answer.wheel and not M.held then
      use_wheel(control)
    end
  end

  -- ---------------- The control ----------------

  -- draws a control into a column that is w wide, and answers the mouse
  function Panel.draw_control(control, x, y, w, size)
    control.seen = x + w > 0 and x < U.w
    if not control.seen then
      return
    end
    local ring = ring_of(size)
    local ring_x, ring_y = x + (w - ring) // 2, y + px(size.name_h)
    local state = state_of(control)
    local tip = nil
    if not Panel.knob_drag and not Panel.scroll_drag then
      tip = tip_of(control, state)
    end
    local answer = U.hit(control.id, x, y, w, Panel.control_height(size), tip)

    draw_name(control, state, x, y, w, size)
    if Panel.selected == control.id and (Panel.inspector_open or Panel.learn) then
      local alpha = 0.9
      if Panel.learn then -- it breathes
        alpha = 0.65 + 0.35 * abs(math.sin(M.now * 3))
      end
      U.image("sc_glow_" .. size.art, ring_x, ring_y, alpha)
    end
    if control.kind == "switch" and state.works then
      draw_switch(control, state, x, ring_y, w, ring, size, answer.over)
    elseif control.kind == "menu" and state.works then
      draw_menu(state, x, ring_y, w, ring, size, answer.over)
    else
      draw_knob(control, state, ring_x, ring_y, size, answer)
    end
    draw_value(control, state, x, ring_y + ring - px(size.overlap), w, size)

    use_mouse(control, state, answer, ring_y, x + px(4), ring_y + (ring + px(22)) // 2)
  end
end
