-- The small picture of the equalizer in a channel strip: the curve of REAPER's own ReaEQ, calculated
-- from its bands. Other equalizers do not tell their curve, so they are not shown.
-- Formulas: Audio EQ Cookbook by R. Bristow-Johnson.
local r = reaper
local floor, max, min = math.floor, math.max, math.min

return function(inspector)
  local U = inspector.U
  local COLOR, px = U.c, U.px
  local eq = {}

  local SAMPLE_RATE = 96000 -- of the calculation, not of the project
  local LOWEST_HZ, RANGE = 20, 1000 -- the picture goes from 20 Hz to 1000 times that, 20 kHz
  local HALF_HEIGHT_DB = 18
  -- ReaEQ's parameters: frequency, gain and bandwidth of each band, then the output gain and three
  -- that every plug-in has
  local VALUES_PER_BAND, OTHER_VALUES = 3, 4

  -- the kinds of a band as ReaEQ numbers them (BANDTYPE). All others are bells
  local LOW_SHELF, HIGH_SHELF, LOW_PASS, HIGH_PASS = 0, 1, 3, 4
  local ALL_PASS, NOTCH, BAND_PASS, PARALLEL_BAND_PASS = 5, 6, 7, 10
  local BELL = 8

  -- the first ReaEQ of a track, nil when there is none
  function eq.find(track)
    for i = 0, r.TrackFX_GetCount(track) - 1 do
      local _, file = r.TrackFX_GetNamedConfigParm(track, i, "fx_ident")
      if file and file:lower():find("reaeq", 1, true) then
        return i
      end
    end
  end

  local function band_type(track, index, band)
    local _, kind = r.TrackFX_GetNamedConfigParm(track, index, "BANDTYPE" .. band)
    local _, enabled = r.TrackFX_GetNamedConfigParm(track, index, "BANDENABLED" .. band)
    return kind, enabled
  end

  -- everything the curve depends on, as one text
  local function state_of(track, index, points)
    local state = {}
    local parameters = r.TrackFX_GetNumParams(track, index)
    for i = 0, parameters - 1 do
      state[i + 1] = string.format("%.4f", (r.TrackFX_GetParam(track, index, i)))
    end
    local bands = (parameters - OTHER_VALUES) // VALUES_PER_BAND
    for band = 0, bands - 1 do
      local kind, enabled = band_type(track, index, band)
      state[#state + 1] = kind .. "/" .. enabled
    end
    return points .. ":" .. table.concat(state, " "), bands
  end

  -- a parameter as REAPER writes it: "1000.0", "-3,5", "-inf"
  local function shown_value(track, index, parameter)
    local _, text = r.TrackFX_GetFormattedParamValue(track, index, parameter, "")
    local number = tonumber((text:gsub(",", "."):match("-?[%d.]+")))
    if number then
      return number
    end
    return text:match("inf") and -150 or 0
  end

  -- The filter of a band as a biquad: {b0, b1, b2, a0, a1, a2}. nil for a band that does not change
  -- the level.
  local function filter_of(kind, frequency, gain_db, bandwidth)
    local w0 = 2 * math.pi * min(frequency, SAMPLE_RATE * 0.49) / SAMPLE_RATE
    local A, cos, sin = 10 ^ (gain_db / 40), math.cos(w0), math.sin(w0)
    local width = math.log(2) / 2 * bandwidth * w0 / sin
    local alpha = sin * (math.exp(width) - math.exp(-width)) / 2
    if kind == LOW_SHELF or kind == HIGH_SHELF then
      local sign = kind == LOW_SHELF and 1 or -1
      local slope = 2 * math.sqrt(A) * alpha
      return {
        A * ((A + 1) - sign * (A - 1) * cos + slope),
        sign * 2 * A * ((A - 1) - sign * (A + 1) * cos),
        A * ((A + 1) - sign * (A - 1) * cos - slope),
        (A + 1) + sign * (A - 1) * cos + slope,
        sign * -2 * ((A - 1) + sign * (A + 1) * cos),
        (A + 1) + sign * (A - 1) * cos - slope,
      }
    elseif kind == LOW_PASS then
      return { (1 - cos) / 2, 1 - cos, (1 - cos) / 2, 1 + alpha, -2 * cos, 1 - alpha }
    elseif kind == HIGH_PASS then
      return { (1 + cos) / 2, -(1 + cos), (1 + cos) / 2, 1 + alpha, -2 * cos, 1 - alpha }
    elseif kind == NOTCH then
      return { 1, -2 * cos, 1, 1 + alpha, -2 * cos, 1 - alpha }
    elseif kind == BAND_PASS then
      local gain = 10 ^ (gain_db / 20)
      return { alpha * gain, 0, -alpha * gain, 1 + alpha, -2 * cos, 1 - alpha }
    elseif kind == ALL_PASS or kind == PARALLEL_BAND_PASS then
      return nil
    end
    return { 1 + alpha * A, -2 * cos, 1 - alpha * A, 1 + alpha / A, -2 * cos, 1 - alpha / A }
  end

  -- what a filter does at the frequency w (radians per sample), in dB
  local function filter_gain(filter, w)
    local b0, b1, b2, a0, a1, a2 = table.unpack(filter)
    local cos1, cos2 = math.cos(w), math.cos(2 * w)
    local above = b0 * b0 + b1 * b1 + b2 * b2 + 2 * (b0 * b1 + b1 * b2) * cos1 + 2 * b0 * b2 * cos2
    local below = a0 * a0 + a1 * a1 + a2 * a2 + 2 * (a0 * a1 + a1 * a2) * cos1 + 2 * a0 * a2 * cos2
    return 10 * math.log(max(above, 1e-12) / max(below, 1e-12), 10)
  end

  local function filters_of(track, index, bands)
    local filters = {}
    for band = 0, bands - 1 do
      local kind, enabled = band_type(track, index, band)
      if enabled ~= "0" then
        local first = band * VALUES_PER_BAND
        filters[#filters + 1] = filter_of(
          tonumber(kind) or BELL,
          shown_value(track, index, first),
          shown_value(track, index, first + 1),
          max(0.01, shown_value(track, index, first + 2))
        )
      end
    end
    return filters
  end

  -- The curve: gain in dB at so many points from 20 Hz to 20 kHz. Calculated only when the plug-in
  -- has changed.
  local curves = {} -- by the GUID of the plug-in
  local function curve_of(track, index, points)
    local state, bands = state_of(track, index, points)
    local guid = r.TrackFX_GetFXGUID(track, index)
    local known = curves[guid]
    if known and known.state == state then
      return known
    end
    local curve = { state = state }
    local filters = filters_of(track, index, bands)
    local output_gain = shown_value(track, index, bands * VALUES_PER_BAND)
    for point = 1, points do
      local w = 2 * math.pi * LOWEST_HZ * RANGE ^ ((point - 1) / (points - 1)) / SAMPLE_RATE
      local gain = output_gain
      for _, filter in ipairs(filters) do
        gain = gain + filter_gain(filter, w)
      end
      curve[point] = gain
    end
    curves[guid] = curve
    return curve
  end

  -- The curve with a tint between it and the line of 0 dB. gfx has no smooth lines: each column is
  -- drawn by itself, and the pixels at the ends get only a part of the colour.
  function eq.draw(track, index, x, y, width, height)
    local points = max(8, width - px(6))
    local curve = curve_of(track, index, points)
    local is_on = r.TrackFX_GetEnabled(track, index) and not r.TrackFX_GetOffline(track, index)
    local color = is_on and COLOR.curve or COLOR.dim
    local middle = y + height / 2
    local left = x + px(3)
    U.rect(left, floor(middle), points, max(1, px(1)), COLOR.axis)

    local function height_at(point)
      local gain = curve[max(1, min(points, point))]
      local place = middle + 0.5 - gain / HALF_HEIGHT_DB * (height / 2 - px(3))
      return max(y + px(2), min(y + height - px(3), place))
    end

    local half_thickness = 0.75 * U.k
    for point = 1, points do
      local column = left + point - 1
      local here = height_at(point)
      U.rect(column, floor(min(here, middle)), 1, floor(math.abs(here - middle)), color, 0.22)
      -- the line reaches half way to its neighbours
      local before = (height_at(point - 1) + here) / 2
      local after = (here + height_at(point + 1)) / 2
      local top = min(before, after, here) - half_thickness
      local bottom = max(before, after, here) + half_thickness
      for row = floor(top), math.ceil(bottom) - 1 do
        U.rect(column, row, 1, 1, color, min(1, row + 1 - top, bottom - row))
      end
    end
  end

  return eq
end
