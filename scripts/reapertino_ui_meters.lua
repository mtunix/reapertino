-- The moving meters of the panels: level meters with a peak line, and gain reduction meters.
--
-- Part of the toolkit reapertino_ui.lua, which loads this file and gives it its own table U.
-- While a panel draws, it registers its meters with U.meter() and U.reduction(). From then on the
-- toolkit reads them at every step and paints them on top of the finished page, so that a moving
-- meter does not make the whole panel draw again.
local floor, max, min = math.floor, math.max, math.min

-- ---------------- Settings ----------------

-- dB -> place from the bottom (0..1), divided like Logic's scale: wide steps down to -24, then narrower
local SCALE = { { 0, 1 }, { -24, 0.467 }, { -50, 0.084 }, { -60, 0 } }
local LOWEST_DB = -60
local SILENT_DB = -150 -- what stands for "nothing", below the scale
local LEVEL_FALLS = 60 -- dB per second
local PEAK_STAYS = 1.2 -- seconds
local REDUCTION_FALLS = 24 -- dB per second
local REDUCTION_FULL = 24 -- dB that fill the whole bar
local REDUCTION_LEAST = 0.1 -- dB, less is shown as nothing
-- the colours of a level bar, as in the mixer: green, from GREEN_UP_TO changing to yellow, from
-- YELLOW_UP_TO changing to the colour of the top (orange at 0 dB)
local GREEN_UP_TO, YELLOW_FROM, YELLOW_UP_TO = -13.6, -4.3, -1.9

return function(U)
  local C, px = U.c, U.px
  local Meters = {}

  -- the meters of the page that is shown
  local registered = {}
  -- meter id -> what it shows now. It stays when the page is drawn again
  local states = {}

  -- ---------------- Registering ----------------

  -- a level meter: two bars of the width bar with a gap between them. read() returns left, right in
  -- dB. top: rows above it are covered by something else
  function U.meter(id, x, y, bar, gap, h, read, top)
    registered[#registered + 1] =
      { id = id, x = x, y = y, bar = bar, gap = gap, h = h, read = read, top = top or y }
  end

  -- a gain reduction meter: a bar that grows from the right. read() returns the reduction in dB (0 to 24)
  function U.reduction(id, x, y, w, h, read, top)
    registered[#registered + 1] =
      { id = id, x = x, y = y, w = w, h = h, read = read, top = top or y, is_reduction = true }
  end

  -- before the page is drawn again, which registers its meters anew
  function Meters.clear()
    registered = {}
  end

  -- ---------------- Scale and colours ----------------

  -- the place of a level on the scale: 0 at the bottom, 1 at the top
  function U.level(db)
    if db >= 0 then
      return 1
    elseif db <= LOWEST_DB then
      return 0
    end
    for i = 2, #SCALE do
      local above, below = SCALE[i - 1], SCALE[i]
      if db >= below[1] then
        return below[2] + (above[2] - below[2]) * (db - below[1]) / (above[1] - below[1])
      end
    end
    return 0
  end

  local function mix(a, b, t)
    return { a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t, a[3] + (b[3] - a[3]) * t }
  end

  -- height of a bar -> its colours as {from, to (rows from the bottom), colour}, rows of one colour together
  local ramps = {}
  local function colour_ramp(h)
    local ramp = ramps[h]
    if ramp then
      return ramp
    end
    local green_end = floor(U.level(GREEN_UP_TO) * h)
    local yellow_start = floor(U.level(YELLOW_FROM) * h)
    local yellow_end = floor(U.level(YELLOW_UP_TO) * h)
    ramp = { { 0, green_end, C.green } }
    for row = green_end, h - 1 do
      local colour
      if row < yellow_start then
        colour = mix(C.green, C.yellow, (row - green_end) / max(1, yellow_start - green_end))
      elseif row < yellow_end then
        colour = C.yellow
      else
        colour = mix(C.yellow, C.top, (row - yellow_end) / max(1, h - 1 - yellow_end))
      end
      local last = ramp[#ramp]
      if colour == last[3] then
        last[2] = row + 1
      else
        ramp[#ramp + 1] = { row, row + 1, colour }
      end
    end
    ramps[h] = ramp
    return ramp
  end

  -- ---------------- Moving ----------------
  -- Levels fall slowly, the peak line stays a moment.

  local function new_state()
    return {
      level = { SILENT_DB, SILENT_DB }, -- dB, left and right
      peak = { SILENT_DB, SILENT_DB },
      peak_since = { 0, 0 },
      level_rows = {}, -- the same in pixels, as they are painted
      peak_rows = {},
      reduction = 0, -- dB
      reduction_width = nil, -- pixels
      time = nil, -- when it was read last
    }
  end

  local function step_reduction(meter, state, now)
    local elapsed = now - (state.time or now)
    local reduction = max(meter.read(), state.reduction - REDUCTION_FALLS * elapsed)
    if reduction < REDUCTION_LEAST then
      reduction = 0
    end
    state.reduction = reduction
    local width = floor(min(1, reduction / REDUCTION_FULL) * meter.w + 0.5)
    if width == state.reduction_width then
      return false
    end
    state.reduction_width = width
    return true
  end

  local function step_levels(meter, state, now)
    local moved = false
    local elapsed = now - (state.time or now)
    for i, db in ipairs({ meter.read() }) do
      local level = max(db, state.level[i] - LEVEL_FALLS * elapsed)
      if level < LOWEST_DB then
        level = SILENT_DB
      end
      if db >= state.peak[i] then
        state.peak[i], state.peak_since[i] = db, now
      elseif now - state.peak_since[i] > PEAK_STAYS then
        state.peak[i] = SILENT_DB
      end
      state.level[i] = level
      local level_rows = floor(U.level(level) * meter.h + 0.5)
      local peak_rows = floor(U.level(state.peak[i]) * meter.h + 0.5)
      if level_rows ~= state.level_rows[i] or peak_rows ~= state.peak_rows[i] then
        state.level_rows[i], state.peak_rows[i] = level_rows, peak_rows
        moved = true
      end
    end
    return moved
  end

  -- reads all meters; true when one of them looks different now
  function Meters.step(now)
    local moved = false
    for _, meter in ipairs(registered) do
      local state = states[meter.id]
      if not state then
        state = new_state()
        states[meter.id] = state
      end
      local step = meter.is_reduction and step_reduction or step_levels
      if step(meter, state, now) then
        moved = true
      end
      state.time = now
      meter.state = state
    end
    return moved
  end

  -- ---------------- Painting ----------------

  -- the rows from y1 to y2, without what is covered above top and below bottom
  local function visible_rect(x, y1, y2, w, c, top, bottom)
    y1, y2 = max(top, y1), min(bottom, y2)
    if y2 > y1 then
      U.rect(x, y1, w, y2 - y1, c)
    end
  end

  local function draw_levels(meter, state, bottom)
    local foot = meter.y + meter.h
    for i = 1, 2 do
      local x = meter.x + (i - 1) * (meter.bar + meter.gap)
      local level, peak = state.level_rows[i] or 0, state.peak_rows[i] or 0
      for _, part in ipairs(colour_ramp(meter.h)) do
        local from, to, colour = part[1], part[2], part[3]
        if level > from then
          visible_rect(x, foot - min(level, to), foot - from, meter.bar, colour, meter.top, bottom)
        end
        if peak > from and peak <= to then
          local y = foot - peak
          visible_rect(x, y, y + max(1, px(1)), meter.bar, colour, meter.top, bottom)
        end
      end
    end
  end

  -- bottom: a message covers what is below
  function Meters.draw(bottom)
    for _, meter in ipairs(registered) do
      local state = meter.state
      if state and meter.is_reduction then
        local width = state.reduction_width or 0
        local x = meter.x + meter.w - width
        visible_rect(x, meter.y, meter.y + meter.h, width, C.gain, meter.top, bottom)
      elseif state then
        draw_levels(meter, state, bottom)
      end
    end
  end

  return Meters
end
