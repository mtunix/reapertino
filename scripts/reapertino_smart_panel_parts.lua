-- Smart Controls, part of the panel: small things to draw that several views use. Loaded by
-- reapertino_panel_smart.lua. Everything else is in reapertino_ui.lua.
local r = reaper
local floor, max, min = math.floor, math.max, math.min

local CUSTOM_COLOR = 0x1000000 -- bit of I_CUSTOMCOLOR: the track has a colour of its own

return function(Panel)
  local U = Panel.ui
  local C, px = U.c, U.px

  -- Text or name of a picture on a button. look: "on", "off" (grey, cannot be clicked) or nil. side:
  -- which corners are round, as in U.box. -> the answer of U.hit
  function Panel.button(id, x, y, w, h, text, look, tip, side)
    local answer = {}
    local color, ink = C.b_button, C.b_text
    if look == "off" then
      color, ink = C.b_dead, C.off_text
    else
      answer = U.hit(id, x, y, w, h, tip)
      if look == "on" then
        color, ink = C.on, C.on_text
      end
    end
    U.box(x, y, w, h, px(5), color, 1, side)
    if answer.over then
      U.box(x, y, w, h, px(5), C.hover, answer.held and 0.16 or 0.08, side)
    end
    if U.art(text) then
      U.icon(text, x, y, w, h, look == "off" and 0.3 or 0.9)
    else
      U.text(text, x + px(4), y, w - px(8), h, 11, ink, "c")
    end
    return answer
  end

  -- a thin mark at the right edge of a list or page that is longer than its place. offset: how much
  -- is scrolled away, visible: how much is seen, total: how much there is
  function Panel.scroll_thumb(right, y, h, offset, visible, total)
    local thumb_h = max(px(20), h * visible // total)
    local thumb_y = y + (h - thumb_h) * offset // (total - visible)
    U.box(right - px(5), thumb_y, px(3), thumb_h, px(1), C.hover, 0.3)
  end

  -- one corner of a line around a box: list of {x, y, how much of this pixel is covered}. Counted
  -- once per radius and thickness
  local corners = {}
  local function corner_of(radius, thickness)
    local key = radius * 100 + thickness
    if corners[key] then
      return corners[key]
    end
    local SAMPLES = 8 -- per pixel in each direction
    local outer, inner = radius * radius, (radius - thickness) * (radius - thickness)
    local pixels = {}
    for y = 0, radius - 1 do
      for x = 0, radius - 1 do
        local covered = 0
        for i = 0, SAMPLES - 1 do
          for j = 0, SAMPLES - 1 do
            local dx = radius - x - (i + 0.5) / SAMPLES
            local dy = radius - y - (j + 0.5) / SAMPLES
            local distance = dx ^ 2 + dy ^ 2
            if distance <= outer and distance >= inner then
              covered = covered + 1
            end
          end
        end
        if covered > 0 then
          pixels[#pixels + 1] = { x, y, covered / (SAMPLES * SAMPLES) }
        end
      end
    end
    corners[key] = pixels
    return pixels
  end

  -- a frame with round corners. gap: free width in the middle of the upper line, for a title
  function Panel.frame(x, y, w, h, alpha, gap)
    local color, radius, thickness = C.sc_frame, px(6), px(1)
    gap = gap or 0
    local line_w = w - 2 * radius
    local left_w = (line_w - gap) // 2
    U.rect(x + radius, y, left_w, thickness, color, alpha)
    U.rect(x + radius + left_w + gap, y, line_w - left_w - gap, thickness, color, alpha)
    U.rect(x + radius, y + h - thickness, line_w, thickness, color, alpha)
    U.rect(x, y + radius, thickness, h - 2 * radius, color, alpha)
    U.rect(x + w - thickness, y + radius, thickness, h - 2 * radius, color, alpha)
    local right, bottom = x + w - 1, y + h - 1
    for _, pixel in ipairs(corner_of(radius, thickness)) do
      local dx, dy = pixel[1], pixel[2]
      gfx.a = alpha * pixel[3]
      gfx.rect(x + dx, y + dy, 1, 1, 1)
      gfx.rect(right - dx, y + dy, 1, 1, 1)
      gfx.rect(x + dx, bottom - dy, 1, 1, 1)
      gfx.rect(right - dx, bottom - dy, 1, 1, 1)
    end
  end

  -- ---------------- The background ----------------

  local function brightness(color)
    return 0.299 * color[1] + 0.587 * color[2] + 0.114 * color[3]
  end

  -- the colour of a track with the brightness of another one and less of its strength, so white
  -- stands well on it. strength: 0 is grey, 1 the full colour
  local function shade(track_color, like, strength)
    local wanted, present = brightness(like), brightness(track_color)
    local shaded = {}
    for i = 1, 3 do
      -- black has no colour that could be made brighter
      local value = present > 4 and track_color[i] / present * wanted or wanted
      shaded[i] = max(0, min(255, wanted + (value - wanted) * strength))
    end
    local reached = max(1, brightness(shaded))
    for i = 1, 3 do
      shaded[i] = min(255, shaded[i] * wanted / reached)
    end
    return shaded
  end

  -- behind the knobs: from light above to dark below, in the colour of the track
  function Panel.draw_background(x, y, w, h)
    local top, bottom = C.sc_back1, C.sc_back2
    local strip = Panel.strip
    if strip and strip ~= r.GetMasterTrack(0) then
      local color = floor(r.GetMediaTrackInfo_Value(strip, "I_CUSTOMCOLOR"))
      if color & CUSTOM_COLOR ~= 0 then
        local track_color = { r.ColorFromNative(color & 0xFFFFFF) }
        top, bottom = shade(track_color, top, 0.44), shade(track_color, bottom, 0.42)
      end
    end
    local per_line = 255 * h
    gfx.gradrect(
      x,
      y,
      w,
      h,
      top[1] / 255,
      top[2] / 255,
      top[3] / 255,
      1,
      0,
      0,
      0,
      0,
      (bottom[1] - top[1]) / per_line,
      (bottom[2] - top[2]) / per_line,
      (bottom[3] - top[3]) / per_line,
      0
    )
  end

  -- ---------------- Nothing to show: why, and what can be done ----------------

  -- A title and a text in the middle, with a button when there is something to do. action(x, y) gets
  -- the place below the button
  function Panel.draw_message(x, y, w, h, title, text, button_text, action)
    local lines = U.wrap(text, 11, min(w - px(40), px(420)), 4)
    local text_h = #lines * px(16)
    local button_space = button_text and px(36) or 0
    local top = y + (h - (px(26) + text_h + button_space)) // 2
    U.text(title, x + px(10), top, w - px(20), px(22), 14, C.sc_title, "c")
    for i, line in ipairs(lines) do
      local line_y = top + px(24) + (i - 1) * px(16)
      U.text(line, x + px(10), line_y, w - px(20), px(16), 11, C.sc_value, "c")
    end
    if button_text then
      local button_w = U.width(button_text, 11) + px(28)
      local button_x = x + (w - button_w) // 2
      local answer =
        Panel.button("does", button_x, top + px(34) + text_h, button_w, px(22), button_text)
      if answer.press then
        U.mouse.held = nil
        action(button_x, top + px(56) + text_h)
      end
    end
  end

  -- why a plug-in has no controls: text, and when something can be done: name of a button and what
  -- it does
  local function why_empty(block)
    if block.state == "offline" then
      return "This plug-in is offline.",
        "Set Online",
        function()
          Panel.set_offline(block, false)
        end
    elseif block.state == "missing" then
      return "This plug-in is not installed here, or it could not be loaded."
    elseif block.container then
      return "A container. The plug-ins inside follow."
    elseif #Panel.engine.scan(Panel.strip, block.f).name > 3 then
      return "No controls yet.",
        "Add Control…",
        function()
          Panel.choose_parameter("Parameter for a new control", block, function(chosen, param)
            Panel.change("Add control", function()
              return Panel.engine.add_control(Panel.strip, block, chosen.f, param)
            end)
          end)
        end
    end
    return "It has no parameters for a knob."
  end

  -- a frame in the place of the controls of a plug-in
  function Panel.draw_empty_block(block, x, y, w, h)
    Panel.frame(x, y, w, h, 0.35)
    local text, button_text, action = why_empty(block)
    local lines = U.wrap(text, 11, w - px(24), 4)
    local text_h = #lines * px(16)
    local top = y + (h - (text_h + (button_text and px(32) or 0))) // 2
    for i, line in ipairs(lines) do
      local line_y = top + (i - 1) * px(16)
      U.text(line, x + px(12), line_y, w - px(24), px(16), 11, C.sc_value, "c")
    end
    if button_text then
      local button_w = U.width(button_text, 11) + px(24)
      local button_x = x + (w - button_w) // 2
      local id = "state" .. block.guid
      local answer = Panel.button(id, button_x, top + text_h + px(8), button_w, px(22), button_text)
      if answer.click and Panel.thawed() then
        action()
      end
    end
  end
end
