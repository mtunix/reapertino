-- Positions and lengths in the parts that the list editors show, as the menu View wants them: bars
-- or time, from the start of the project or of the region. A part of reapertino_panel_lists.lua.
--
-- Style "bar": {bar, beat, division, tick}. Style "clock": {hours, minutes, seconds, frames, 80ths
-- of a frame}. Places are quarter notes from the start of the project (q).
return function(panel)
  local Data = panel.data
  local Numbers = {}

  local PARTS_OF_BAR_STYLE = 4

  function Numbers.style()
    if panel.as_time then
      return "clock"
    end
    return "bar"
  end

  -- The size of one hour, minute, second, frame and 80th of a frame in seconds.
  local function clock_units()
    local rate = reaper.TimeMap_curFrameRate(0)
    if rate <= 0 then
      rate = 30
    end
    return { 3600, 60, 1, 1 / rate, 1 / rate / 80 }
  end

  local function is_relative()
    return panel.relative_position and panel.events ~= nil
  end

  -- ---------------- Positions ----------------

  -- The numbers of a position, and the size of each in quarter notes (nil for style "clock").
  local function position_and_sizes(q)
    if panel.as_time then
      return Data.clock(Data.time(q))
    end
    if is_relative() and q >= panel.events.start_q - 1e-6 then
      -- the region begins at 1 1 1 1
      local parts, sizes = Data.length(panel.events.start_q, q)
      for i = 1, PARTS_OF_BAR_STYLE do
        parts[i] = parts[i] + 1
      end
      return parts, sizes
    end
    return Data.place(q)
  end

  function Numbers.position(q)
    return (position_and_sizes(q))
  end

  -- The position after so many steps of one part.
  function Numbers.step_position(q, part, steps)
    if panel.as_time then
      return Data.qn(math.max(0, Data.time(q) + steps * clock_units()[part]))
    elseif part == 1 and not is_relative() then
      return Data.step(q, 1, steps)
    end
    local _, sizes = position_and_sizes(q)
    return q + steps * sizes[part]
  end

  -- A typed position, nil when it is none.
  function Numbers.parse_position(text)
    if panel.as_time then
      local time = Data.from_clock(text)
      return time and Data.qn(time)
    end
    local parts = Data.numbers(text)
    if not parts then
      return
    end
    if not is_relative() then
      return Data.from_place(parts)
    end
    for i = 1, PARTS_OF_BAR_STYLE do
      parts[i] = (parts[i] or 1) - 1
    end
    local start_q = panel.events.start_q
    return start_q + Data.from_length(start_q, parts)
  end

  -- ---------------- Lengths ----------------
  -- They are given by start and end. The menu View can show the end instead of the length.

  function Numbers.length(start_q, end_q)
    if panel.length_as_position then
      return Numbers.position(end_q)
    elseif panel.as_time then
      return Data.clock(Data.time(end_q) - Data.time(start_q), true)
    end
    return (Data.length(start_q, end_q))
  end

  -- The end after so many steps of one part.
  function Numbers.step_end(start_q, end_q, part, steps)
    if panel.length_as_position then
      return Numbers.step_position(end_q, part, steps)
    elseif panel.as_time then
      return Data.qn(Data.time(end_q) + steps * clock_units()[part])
    end
    local _, sizes = Data.length(start_q, end_q)
    return end_q + steps * sizes[part]
  end

  -- The end that a typed length means, nil when it is none.
  function Numbers.parse_length(start_q, text)
    if panel.length_as_position then
      return Numbers.parse_position(text)
    elseif panel.as_time then
      local time = Data.from_clock(text, true)
      return time and Data.qn(Data.time(start_q) + time)
    end
    local parts = Data.numbers(text)
    return parts and start_q + Data.from_length(start_q, parts)
  end

  return Numbers
end
