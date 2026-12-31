-- Smart Controls, part of the engine: what a plug-in writes for its values. Texts for the display,
-- the steps of a switch or menu, a typed text as a value, and whether a parameter is a knob,
-- a switch or a menu. Loaded by reapertino_smart_engine.lua.
local r = reaper
local abs = math.abs

-- a parameter with more steps than this is no menu
local MAX_STEPS = 100
-- in how many places the texts are read to find the steps of a parameter, and its kind
local STEP_PROBES, KIND_PROBES = 1024, 40
local MAX_KEPT_KINDS = 4000
-- what "-inf dB" counts as
local INFINITE = 1e9

return function(E)
  -- what the plug-in writes for this value, as it is; nil: nothing
  local function raw_text(track, fx, param, value)
    local ok, text = r.TrackFX_FormatParamValueNormalized(track, fx, param, value, "")
    if ok and text ~= "" then
      return text
    end
    return nil
  end

  -- ---------------- Texts for the display ----------------

  -- "6000.0009766" -> "6000", "0.0899194" -> "0.09". Up to three decimals stay as the plug-in wrote
  -- them
  local function round_number(text)
    if tonumber(text) == 0 then
      text = text:gsub("^%-", "")
    end
    local decimals = text:match("%.(%d+)$")
    if not decimals or #decimals <= 3 then
      return text
    end
    local value = tonumber(text)
    local size = abs(value)
    local format = "%.4f"
    if size >= 100 then
      format = "%.0f"
    elseif size >= 10 then
      format = "%.1f"
    elseif size >= 1 then
      format = "%.2f"
    elseif size >= 0.01 then
      format = "%.3f"
    end
    local rounded = string.format(format, value)
    if rounded:find(".", 1, true) then
      rounded = rounded:gsub("0+$", ""):gsub("%.$", "")
    end
    if tonumber(rounded) == 0 then
      return "0"
    elseif text:sub(1, 1) == "+" then
      return "+" .. rounded
    end
    return rounded
  end

  -- one line without spaces around it, numbers with few decimals
  function E.tidy(text)
    text = text:gsub("[%c]", " "):gsub("^%s+", ""):gsub("%s+$", "")
    return (text:gsub("[+-]?%d+%.%d+", round_number))
  end

  -- the text of a value; of the value it has now when value is left out
  function E.text(track, fx, param, value)
    local text = raw_text(track, fx, param, value or r.TrackFX_GetParamNormalized(track, fx, param))
    if not text and not value then
      local ok, formatted = r.TrackFX_GetFormattedParamValue(track, fx, param, "")
      text = ok and formatted or ""
    end
    if not text then
      text = string.format("%.0f %%", value * 100)
    end
    return E.tidy(text)
  end

  -- the same for a plug-in that may tell REAPER an old value
  function E.text_now(track, plugin, param)
    local value
    if E.is_late(plugin) then
      value = E.value_now(track, plugin, param)
    end
    return E.text(track, plugin.fx, param, value)
  end

  -- ---------------- The steps of a switch or menu ----------------

  -- two steps with the names "0" and "1" are a switch
  local function name_switch(steps)
    if #steps == 2 and tonumber(steps[1].text) == 0 and tonumber(steps[2].text) then
      steps[1].text, steps[2].text = "Off", "On"
    end
    return steps
  end

  -- The steps of a JSFX slider whose values have names; nil for others. Looking for them as
  -- below would find wrong ones: REAPER cuts off the decimals for the text of a value, but the
  -- slider takes the nearest step, so the middle of what is called "1/4" can be the next one already
  local function steps_of_jsfx(track, fx, param)
    if E.config(track, fx, "fx_type") ~= "JS" then
      return nil
    end
    local ok, step = r.TrackFX_GetParameterStepSizes(track, fx, param)
    local _, low, high = r.TrackFX_GetParam(track, fx, param)
    if not ok or step <= 0 or high <= low then
      return nil
    end
    local count = math.floor((high - low) / step + 0.5)
    if count < 1 or count >= MAX_STEPS or abs(count * step - (high - low)) > step / 1000 then
      return nil
    end
    -- a slider with numbers writes another one here
    if raw_text(track, fx, param, 0) ~= raw_text(track, fx, param, 0.25 / count) then
      return nil
    end
    local steps = { are_exact = true }
    for i = 0, count do
      -- a little behind the step, because the decimals are cut off
      local text = raw_text(track, fx, param, math.min(1, (i + 0.25) / count))
      if not text then
        return nil
      end
      steps[i + 1] = { text = E.tidy(text), raw = text, v = i / count }
    end
    return name_switch(steps)
  end

  -- The steps of a parameter: {{text, raw = the text as the plug-in writes it, v = value in the
  -- middle of the step}}. nil when there are too many or the plug-in says nothing
  function E.steps(track, fx, param)
    local steps, last_text = steps_of_jsfx(track, fx, param), nil
    if steps then
      return steps
    end
    steps = {}
    for probe = 0, STEP_PROBES do
      local text = raw_text(track, fx, param, probe / STEP_PROBES)
      if not text then
        break
      end
      if text ~= last_text then
        if last_text then
          steps[#steps].v = (steps[#steps].from + probe - 1) / 2 / STEP_PROBES
        end
        if #steps >= MAX_STEPS then
          return nil
        end
        steps[#steps + 1] = { text = E.tidy(text), raw = text, from = probe }
        last_text = text
      end
    end
    if last_text then
      steps[#steps].v = (steps[#steps].from + STEP_PROBES) / 2 / STEP_PROBES
      if #steps > 1 then
        steps[1].v, steps[#steps].v = 0, 1
      end
      return name_switch(steps)
    end
    -- JSFX and others with numbers only
    local ok, step, _, _, is_toggle = r.TrackFX_GetParameterStepSizes(track, fx, param)
    local _, low, high = r.TrackFX_GetParam(track, fx, param)
    if ok and (is_toggle or high - low == step) then
      return { { text = "Off", raw = "Off", v = 0 }, { text = "On", raw = "On", v = 1 } }
    end
  end

  -- which of the steps is on now
  function E.step_at(steps, track, plugin, param)
    local value = E.value_now(track, plugin, param)
    local text = raw_text(track, plugin.fx, param, value)
    local nearest, distance = 1, math.huge
    for i, step in ipairs(steps) do
      if text and step.raw == text and not steps.are_exact then
        return i
      end
      if abs(step.v - value) < distance then
        nearest, distance = i, abs(step.v - value)
      end
    end
    return nearest
  end

  -- ---------------- A typed text as a value ----------------

  -- "3.36 s" -> 3360, "ms"; "-inf" -> -1e9, "". unit: for a text without one
  function E.number_of(text, unit)
    text = text:gsub(",", "."):lower()
    if text:find("inf") or text:find("∞") then
      if text:find("^%s*%+?inf") then
        return INFINITE, ""
      end
      return -INFINITE, ""
    end
    local digits, written_unit = text:match("([+-]?%d*%.?%d+)%s*([%a%%µ]*)")
    local number = tonumber(digits)
    if not number then
      return nil
    end
    if written_unit ~= "" then
      unit = written_unit
    end
    unit = unit or ""
    if unit == "ms" then
      return number, "ms"
    elseif unit == "s" or unit:find("^sec") then
      return number * 1000, "ms"
    elseif unit == "khz" or unit == "k" then
      return number * 1000, "hz"
    end
    return number, unit
  end
  local number_of = E.number_of

  local function unit_of(text)
    return text:lower():match("[+-]?%d*%.?%d+%s*([%a%%µ]*)")
  end

  -- the value of the step with this name, or whose name begins like this
  local function step_named(steps, name)
    for _, step in ipairs(steps) do
      if step.text:lower() == name then
        return step.v
      end
    end
    for _, step in ipairs(steps) do
      if step.text:lower():sub(1, #name) == name then
        return step.v
      end
    end
  end

  -- The value whose text comes nearest to a number. number_at(value) -> the number that the plug-in
  -- writes there, or nil. Looks in 128 places, then halves between the two around it
  local function search_number(number_at, wanted)
    local PLACES = 128
    local best, distance = nil, math.huge
    local function try(value, number)
      if abs(number - wanted) < distance then
        best, distance = value, abs(number - wanted)
      end
    end

    local left, right -- the places on both sides of the wanted number
    local previous = number_at(0)
    if previous then
      try(0, previous)
    end
    for i = 1, PLACES do
      local number = number_at(i / PLACES)
      if number then
        try(i / PLACES, number)
        if previous and previous ~= number and not left then
          local between = previous <= wanted and wanted <= number
            or number <= wanted and wanted <= previous
          if between then
            left, right = (i - 1) / PLACES, i / PLACES
          end
        end
      end
      previous = number
    end
    if not left or distance == 0 then
      return best
    end

    local rises = (number_at(left) or 0) < (number_at(right) or 0)
    for _ = 1, 30 do
      local middle = (left + right) / 2
      local number = number_at(middle)
      if not number then
        break
      end
      try(middle, number)
      if number == wanted then
        return middle
      end
      if (number < wanted) == rises then
        left = middle
      else
        right = middle
      end
    end
    return best
  end

  -- a typed text -> value from 0 to 1, or nil. Tried out on the plug-in's own texts, so it works
  -- with any scale
  function E.value_of(track, fx, param, typed)
    typed = typed:gsub("^%s+", ""):gsub("%s+$", "")
    if typed == "" then
      return nil
    end
    local lower = typed:lower()
    local present_text = E.text(track, fx, param)
    local is_number = lower:match("^[+-]?%d*[.,]?%d+%s*[%a%%]*$")
    if not is_number then
      local steps = E.steps(track, fx, param)
      local value = steps and step_named(steps, lower)
      if value then
        return value
      end
    end
    local wanted = number_of(typed, unit_of(present_text))
    if not wanted then
      return nil
    end
    local function number_at(value)
      local text = raw_text(track, fx, param, value)
      return text and (number_of(text))
    end
    -- no texts: per cent
    if not number_at(0) then
      if wanted >= 0 and wanted <= 100 then
        return wanted / 100
      end
      return nil
    end
    return search_number(number_at, wanted)
  end

  -- ---------------- Knob, switch or menu ----------------

  local kinds, kind_count = {}, 0

  -- the number at the beginning of the text that belongs to a value
  local function number_in(text)
    return tonumber(text:match("^%s*([+-]?%d+%.?%d*)"))
  end

  -- does the value go to both sides of a middle, like a pan or a tuning?
  local function has_middle(low_text, middle_text, high_text)
    local low, middle, high = number_in(low_text), number_in(middle_text), number_in(high_text)
    if not low or not high or high <= 0 then
      return false
    end
    if low == -high then
      return true
    end
    return middle ~= nil
      and low < 0
      and abs(middle) <= (high - low) * 0.02
      and not low_text:find("dB")
  end

  local function find_kind(track, plugin, param)
    local seen, text_count, word_count = {}, 0, 0
    for probe = 0, KIND_PROBES do
      local text = raw_text(track, plugin.fx, param, probe / KIND_PROBES)
      if text and not seen[text] then
        seen[text] = true
        text_count = text_count + 1
        if not text:find("%d") then
          word_count = word_count + 1
        end
      end
    end
    local _, _, _, _, is_toggle = r.TrackFX_GetParameterStepSizes(track, plugin.fx, param)
    local kind = "knob"
    if text_count == 2 or text_count == 0 and is_toggle then
      kind = "switch"
    elseif text_count > 2 and text_count <= 30 and word_count >= text_count * 0.6 then
      kind = "menu"
    end
    local two_sided = false
    if kind == "knob" then
      two_sided = has_middle(
        raw_text(track, plugin.fx, param, 0) or "",
        raw_text(track, plugin.fx, param, 0.5) or "",
        raw_text(track, plugin.fx, param, 1) or ""
      )
    end
    return { kind = kind, two_sided = two_sided, dead = text_count == 1 }
  end

  -- -> "knob", "switch" or "menu"; true when the value goes to both sides of a middle; true when it
  -- has the same text everywhere, so it does nothing
  function E.kind(track, plugin, param)
    local name = E.scan(track, plugin).name[param] or ""
    local id = plugin.key .. "/" .. plugin.count .. "/" .. param .. "/" .. name
    local found = kinds[id]
    if not found then
      found = find_kind(track, plugin, param)
      if kind_count > MAX_KEPT_KINDS then
        kinds, kind_count = {}, 0
      end
      kinds[id] = found
      kind_count = kind_count + 1
    end
    return found.kind, found.two_sided, found.dead
  end
end
