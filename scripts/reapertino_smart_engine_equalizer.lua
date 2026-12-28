-- Smart Controls, part of the engine: the bands of ReaEQ and their curve. Loaded by
-- reapertino_smart_engine.lua, drawn by reapertino_smart_panel_equalizer.lua.
local r = reaper
local min, max = math.min, math.max
local sin, cos, sqrt, exp, log, pi = math.sin, math.cos, math.sqrt, math.exp, math.log, math.pi

-- ReaEQ's own numbers for the types of a band (its setting BANDTYPE0, BANDTYPE1 ...)
local LOW_SHELF, HIGH_SHELF, LOW_PASS, HIGH_PASS, ALL_PASS, NOTCH, BAND_PASS = 0, 1, 3, 4, 5, 6, 7
local DEFAULT_TYPE = 8
local TYPE_NAMES = {
  [0] = "Low Shelf",
  "High Shelf",
  "Bell",
  "Low Pass",
  "High Pass",
  "All Pass",
  "Notch",
  "Band Pass",
  "Bell",
  "Bell",
  "Bell",
}
local TYPE_WITHOUT_EFFECT = 10 -- drawn as a flat line
local PARAMS_PER_BAND = 3 -- frequency, gain, bandwidth

local SAMPLE_RATE = 96000 -- of the curve
local LOWEST_HZ, HIGHEST_HZ = 20, 20000 -- ends of the curve
local LOWEST_DB = -150 -- what "-inf" counts as

return function(E)
  local function has_gain(band_type)
    return band_type <= 2 or band_type >= 7
  end

  -- a control for one parameter, as in a layout
  local function control_of(track, plugin, param, label, band_number)
    local target = E.describe(track, plugin, param)
    target.f, target.p = plugin, param
    if label:find("Gain") or label:find("Volume") then
      target.def = 0.5
    end
    return {
      id = plugin.guid .. "/eq" .. param,
      label = label,
      kind = "knob",
      curve = 1,
      maps = { target },
      main = target,
      band = band_number,
    }
  end

  -- The bands of a ReaEQ, block: from E.chain or a layout. List of
  --   {name, type, on, level = it has a gain, hz, db, octaves, freq, gain, bandwidth}
  -- with controls as in a layout for the last three. The list also has volume, the control for the
  -- output volume, and db, how loud that is
  function E.bands(track, block)
    local plugin = block.f or block
    local scan = E.scan(track, plugin)
    local bands = {}
    local function control(param, label, band_number)
      local new = control_of(track, plugin, param, label, band_number)
      new.block = block
      return new
    end
    local function number_at(param, unit)
      return E.number_of(E.text(track, plugin.fx, param), unit)
    end

    local count = 0
    while
      (scan.name[count * PARAMS_PER_BAND] or ""):find("^Freq")
      and scan.ident[count * PARAMS_PER_BAND + 2]
    do
      count = count + 1
    end
    for i = 1, count do
      local band_type = tonumber(E.config(track, plugin.fx, "BANDTYPE" .. i - 1)) or DEFAULT_TYPE
      local _, enabled = r.TrackFX_GetNamedConfigParm(track, plugin.fx, "BANDENABLED" .. i - 1)
      local name = TYPE_NAMES[band_type] or "Band"
      local freq_param = (i - 1) * PARAMS_PER_BAND
      local gain_param, bandwidth_param = freq_param + 1, freq_param + 2
      bands[i] = {
        name = name,
        type = band_type,
        on = enabled ~= "0",
        level = has_gain(band_type),
        freq = control(freq_param, name .. " Frequency", i),
        gain = control(gain_param, name .. " Gain", i),
        bandwidth = control(bandwidth_param, name .. " Bandwidth", i),
        hz = number_at(freq_param, "hz") or 1000,
        db = number_at(gain_param, "db") or 0,
        octaves = number_at(bandwidth_param, "") or 1,
      }
    end
    local volume_param = count * PARAMS_PER_BAND
    if (scan.name[volume_param] or ""):find("Gain") then
      bands.volume = control(volume_param, "EQ Volume")
      bands.db = number_at(volume_param, "db") or 0
    end
    return bands
  end

  -- The layout of a ReaEQ: its bands change with what the user builds, so the groups are made from
  -- what is there
  function E.equalizer_groups(track, plugin)
    local bands = E.bands(track, plugin)
    local function kept(control, label)
      local target = E.describe(track, plugin, control.main.p)
      target.def = control.main.def
      return { label = label, curve = 1, maps = { target } }
    end
    local with_name = {}
    for _, band in ipairs(bands) do
      with_name[band.name] = (with_name[band.name] or 0) + 1
    end
    local groups, seen = {}, {}
    for _, band in ipairs(bands) do
      seen[band.name] = (seen[band.name] or 0) + 1
      if band.on then
        local title = band.name
        if with_name[band.name] > 1 then
          title = title .. " " .. seen[band.name]
        end
        local second
        if band.level then
          second = kept(band.gain, "Gain")
        else
          second = kept(band.bandwidth, "Bandwidth")
        end
        groups[#groups + 1] = { title = title, kept(band.freq, "Frequency"), second }
      end
    end
    if bands.volume then
      groups[#groups + 1] = { title = "Output", kept(bands.volume, "Volume") }
    end
    return groups
  end

  -- ---------------- The curve ----------------
  -- Formulas: Audio EQ Cookbook by R. Bristow-Johnson, the same as for the small picture in the
  -- inspector. The names b0 ... a2, w0, A and alpha are those of the Cookbook

  -- the filter of a band: b0, b1, b2, a0, a1, a2, or nothing when it does not change the level
  local function coefficients(band)
    local band_type = band.type
    local w0 = 2 * pi * min(band.hz, SAMPLE_RATE * 0.49) / SAMPLE_RATE
    local cos_w0, sin_w0 = cos(w0), sin(w0)
    local gain_db = max(LOWEST_DB, band.db)
    local A = 10 ^ (gain_db / 40)
    local x = log(2) / 2 * max(0.01, band.octaves) * w0 / sin_w0
    local alpha = sin_w0 * (exp(x) - exp(-x)) / 2
    if band_type == LOW_SHELF or band_type == HIGH_SHELF then
      local s = band_type == LOW_SHELF and 1 or -1
      local v = 2 * sqrt(A) * alpha
      return A * ((A + 1) - s * (A - 1) * cos_w0 + v),
        s * 2 * A * ((A - 1) - s * (A + 1) * cos_w0),
        A * ((A + 1) - s * (A - 1) * cos_w0 - v),
        (A + 1) + s * (A - 1) * cos_w0 + v,
        s * -2 * ((A - 1) + s * (A + 1) * cos_w0),
        (A + 1) + s * (A - 1) * cos_w0 - v
    elseif band_type == LOW_PASS then
      local b = 1 - cos_w0
      return b / 2, b, b / 2, 1 + alpha, -2 * cos_w0, 1 - alpha
    elseif band_type == HIGH_PASS then
      local b = 1 + cos_w0
      return b / 2, -b, b / 2, 1 + alpha, -2 * cos_w0, 1 - alpha
    elseif band_type == NOTCH then
      return 1, -2 * cos_w0, 1, 1 + alpha, -2 * cos_w0, 1 - alpha
    elseif band_type == BAND_PASS then
      local gain = 10 ^ (gain_db / 20)
      return alpha * gain, 0, -alpha * gain, 1 + alpha, -2 * cos_w0, 1 - alpha
    elseif band_type ~= ALL_PASS and band_type ~= TYPE_WITHOUT_EFFECT then
      return 1 + alpha * A, -2 * cos_w0, 1 - alpha * A, 1 + alpha / A, -2 * cos_w0, 1 - alpha / A
    end
  end

  -- The power of a band at frequency w is (p0 + p1 cos w + p2 cos 2w) / (q0 + q1 cos w + q2 cos 2w).
  -- -> {p0, p1, p2, q0, q1, q2}, counted once for the whole curve
  local function power_terms(band)
    local b0, b1, b2, a0, a1, a2 = coefficients(band)
    if not b0 then
      return { 1, 0, 0, 1, 0, 0 }
    end
    return {
      b0 * b0 + b1 * b1 + b2 * b2,
      2 * (b0 * b1 + b1 * b2),
      2 * b0 * b2,
      a0 * a0 + a1 * a1 + a2 * a2,
      2 * (a0 * a1 + a1 * a2),
      2 * a0 * a2,
    }
  end

  local responses = {} -- GUID of the plug-in -> its last curve

  -- the level in dB at a number of places from 20 Hz to 20 kHz
  function E.response(track, block, places)
    local bands = E.bands(track, block)
    local key = { places, block.count }
    for _, band in ipairs(bands) do
      key[#key + 1] = ("%d %s %.6f %.6f %.6f"):format(
        band.type,
        band.on,
        band.hz,
        band.db,
        band.octaves
      )
    end
    key[#key + 1] = bands.db or 0
    key = table.concat(key, "/")
    local last = responses[block.guid]
    if last and last.key == key then
      return last
    end

    local terms = {}
    for _, band in ipairs(bands) do
      if band.on then
        terms[#terms + 1] = power_terms(band)
      end
    end
    local response = { key = key }
    for place = 1, places do
      local hz = LOWEST_HZ * (HIGHEST_HZ / LOWEST_HZ) ^ ((place - 1) / (places - 1))
      local w = 2 * pi * hz / SAMPLE_RATE
      local cos_w, cos_2w = cos(w), cos(2 * w)
      local db = max(LOWEST_DB, bands.db or 0)
      for _, t in ipairs(terms) do
        local above = max(t[1] + t[2] * cos_w + t[3] * cos_2w, 1e-12)
        local below = max(t[4] + t[5] * cos_w + t[6] * cos_2w, 1e-12)
        db = db + 10 * log(above / below, 10)
      end
      response[place] = db
    end
    responses[block.guid] = response
    return response
  end
end
