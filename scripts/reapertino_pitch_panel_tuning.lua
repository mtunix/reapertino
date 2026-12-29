-- The small picture in the settings of the Flex Pitch view: how the notes lie around their pitch, faint
-- as sung, strong as they are now. Left is flat, right is sharp. A part of reapertino_panel_pitch.lua.
local floor, ceil, max, min, abs = math.floor, math.ceil, math.max, math.min, math.abs

local WHITE = { 255, 255, 255 }
local EDGE = 50 -- cents: at the left and the right edge
local WIDTH = 4 -- cents: a note is a hill of this width
-- cents beside the pitch: up to here it is close enough, from here on it is amber, and then red
local QUIET_UNTIL, AMBER, RED = 10, 28, 48

return function(panel)
  local U, E, C, px = panel.ui, panel.engine, panel.ui.c, panel.ui.px
  local mix, CALM = panel.mix, panel.shared.calm
  local tuning = {}

  -- one hill for all notes, longer notes count more. values[0] to values[w]. is_now: as they are now.
  -- Gives the values and the highest one
  local function hill(w, is_now)
    local values, highest = {}, 0
    local middle, spread = w / 2, w / 100 * WIDTH
    for i = 0, w do
      values[i] = 0
    end
    for _, note in ipairs(panel.current.notes) do
      local cents = E.beside(panel.current.doc.set, note, is_now) * 100
      local at = middle + max(-EDGE, min(EDGE, cents)) * (middle - 2) / EDGE
      local weight = min(1, note.b - note.a) + 0.05
      for i = max(0, floor(at - 3 * spread)), min(w, ceil(at + 3 * spread)) do
        values[i] = values[i] + weight * math.exp(-(i - at) ^ 2 / (2 * spread * spread))
      end
    end
    for i = 0, w do
      highest = max(highest, values[i])
    end
    return values, highest
  end

  local function colour_at(cents)
    if cents <= QUIET_UNTIL then
      return CALM
    elseif cents < AMBER then
      return mix(CALM, C.fx_off, (cents - QUIET_UNTIL) / (AMBER - QUIET_UNTIL))
    end
    return mix(C.fx_off, C.fx_bad, min(1, (cents - AMBER) / (RED - AMBER)))
  end

  -- base: the y of the line it stands on, room: how high it may be
  local function draw_hills(x, base, w, room, is_moved)
    local sung, highest_sung = hill(w, false)
    local now, highest_now = hill(w, true)
    local highest = max(highest_sung, highest_now, 1e-9)
    local function height(value)
      return room * (value / highest) ^ 0.6 -- so that single notes are seen as well
    end
    if is_moved then
      for i = 0, w do
        local h = height(sung[i])
        U.rect(x + i, base - h, 1, h, WHITE, 0.10)
        U.rect(x + i, base - h, 1, 1, WHITE, 0.3)
      end
    end
    local middle = w / 2
    for i = 0, w do
      local h = height(now[i])
      if h > 0.3 then
        local cents = abs(i - middle) / (middle - 2) * EDGE
        U.rect(x + i, base - h, 1, h, colour_at(cents), 0.82)
      end
    end
  end

  function tuning.draw(x, y, w, h)
    U.box(x, y, w, h, px(5), C.fx_pic)
    if not panel.current.is_ready then
      U.text("Listening … " .. panel.percent .. " %", x, y, w, h, 11, C.sq_dim, "c")
      return
    end
    local set, notes = panel.current.doc.set, panel.current.notes
    local foot_h, head_h = px(15), px(17)
    local inner_x, inner_w, base = x + px(8), w - px(16), y + h - foot_h
    local off_sung, off_now = E.off(set, notes), E.off(set, notes, true)
    local is_moved = set.on and off_now ~= off_sung
    draw_hills(inner_x, base, inner_w, h - foot_h - head_h - px(3), is_moved)

    U.rect(inner_x, base, inner_w, 1, C.fx_pic_line)
    U.rect(inner_x + floor(inner_w / 2), y + head_h, 1, h - foot_h - head_h, WHITE, 0.5)
    local half = inner_w // 2
    U.text("50 cents flat", inner_x, base + 1, half, foot_h, 10, C.sq_dim)
    U.text("50 cents sharp", inner_x + half, base + 1, inner_w - half, foot_h, 10, C.sq_dim, "r")
    local text = panel.round(off_sung) .. ""
    if is_moved then
      text = text .. " → " .. panel.round(off_now)
    end
    text = text .. " cents off on average"
    U.text(text, x, y + px(2), w, px(15), 11, C.sq_text, "c")
    U.hit("picture", x, y, w, h, #notes .. " notes. Faint: as sung, strong: now")
  end

  return tuning
end
