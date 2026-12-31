-- The waveforms in the picture of the Flex panel. A part of reapertino_panel_flex.lua.
--
-- What is read of a file is kept in its lane (see reapertino_flex_panel_listen.lua):
--
--   high, low        the highest and the lowest sample of each column
--   read_from, read_to   the seconds of the source they are for
--   resolution       columns in a second, count: how many
--   gain             a quiet recording is drawn larger
--   ask_again        the time to read it again, because REAPER is still making the peaks
local r = reaper
local floor, ceil, max, min = math.floor, math.ceil, math.max, math.min

local FINEST = 48000 -- columns in a second
local LARGEST_GAIN = 12
local COLUMNS_FOR_GAIN = 800
local ASK_AGAIN_AFTER = 0.1 -- seconds
local INK = 0.94 -- how strong it is drawn

return function(panel)
  local U, F, ear, px = panel.ui, panel.engine, panel.ear, panel.ui.px
  local timeline, view, size = panel.Timeline, panel.view, panel.size
  local waveform = {}

  -- ear.wave, and remembers in the lane when the answer is not the last word
  local function read_wave(lane, member, from, to, count)
    local high, low, is_final = ear.wave(member.src, from, to, count, member.channels)
    if is_final == false then
      lane.ask_again = r.time_precise() + ASK_AGAIN_AFTER
    end
    return high, low
  end

  -- brings the waveform between two times of the source, with some room for scrolling
  local function read_columns(lane, member, from, to)
    local wanted = min(FINEST, view.scale * 2 / max(0.05, member.rate))
    if
      lane.high
      and lane.read_from <= from
      and lane.read_to >= to
      and lane.resolution >= wanted * 0.8
      and lane.resolution <= wanted * 3.2
    then
      return
    end
    local room = (to - from) * 0.4
    local first = min(from, max(lane.from - 0.05, from - room))
    local last = max(to, min(lane.to + 0.05, to + room))
    local count = max(2, ceil((last - first) * min(FINEST, wanted * 1.25)))
    local resolution = count / (last - first)
    local high, low = {}, {}

    -- `columns` of them behind number `before`, from here to there in the source
    local function read_piece(piece_from, piece_to, before, columns)
      if columns < 1 then
        return
      end
      local piece_high, piece_low = read_wave(lane, member, piece_from, piece_to, columns)
      for k = 1, columns do
        high[before + k], low[before + k] = piece_high[k] or 0, piece_low[k] or 0
      end
    end

    local loop_length = lane.loop_length
    if loop_length then
      local column, time = 0, first
      while time < last - 1e-9 and column < count do
        local round = floor(time / loop_length + 1e-9)
        local round_end = min(last, (round + 1) * loop_length)
        local next_column = count
        if round_end < last - 1e-9 then
          next_column = min(count, panel.round((round_end - first) * resolution))
        end
        local shift = round * loop_length
        read_piece(time - shift, round_end - shift, column, next_column - column)
        column, time = next_column, round_end
      end
    else
      -- silence before and behind the file
      local before = max(0, min(count, ceil(-first * resolution)))
      local till = max(0, min(count, floor((member.source_length - first) * resolution)))
      for k = 1, count do
        if k <= before or k > till then
          high[k], low[k] = 0, 0
        end
      end
      if till > before then
        read_piece(first + before / resolution, first + till / resolution, before, till - before)
      end
    end
    lane.high, lane.low = high, low
    lane.read_from, lane.read_to = first, last
    lane.resolution, lane.count = resolution, count
  end

  local function gain_of(lane, member)
    if lane.gain then
      return lane.gain
    end
    local from, to = max(0, lane.from), min(member.source_length, lane.to)
    if lane.loop_length then
      from, to = 0, lane.loop_length
    end
    local high, low = read_wave(lane, member, from, max(from + 0.01, to), COLUMNS_FOR_GAIN)
    local loudest = 0
    for i = 1, #high do
      loudest = max(loudest, high[i], -low[i])
    end
    lane.gain = loudest > 0 and min(LARGEST_GAIN, 1 / loudest) or 1
    return lane.gain
  end

  -- base_at[x] = the time in the base at the left edge of column x
  function waveform.draw(lane, member, base_at, y, h)
    local doc = panel.doc
    local first = max(0, floor(timeline.x_of(max(doc.pos, member.pos))))
    local last = min(size.w, ceil(timeline.x_of(min(doc.stop, member.pos + member.len))))
    if last <= first then
      return
    end
    local source_at = F.src
    read_columns(lane, member, source_at(member, base_at[first]), source_at(member, base_at[last]))
    -- locals, because this runs for every column of the window
    local high, low = lane.high, lane.low
    local read_from, resolution, count = lane.read_from, lane.resolution, lane.count
    local middle, half = y + h / 2, (h / 2 - px(2)) * gain_of(lane, member)
    local top, bottom = y + 1, y + h - 1
    local rect = gfx.rect

    U.set(lane.ink, 0.45)
    rect(first, floor(middle), last - first, 1, 1)
    U.set(lane.ink)
    local i = floor((source_at(member, base_at[first]) - read_from) * resolution) + 1
    i = max(1, min(count, i))
    for x = first, last - 1 do
      local next_i = floor((source_at(member, base_at[x + 1]) - read_from) * resolution) + 1
      next_i = max(1, min(count, next_i))
      local highest, lowest = high[i], low[i]
      for k = i + 1, next_i do
        local a, b = high[k], low[k]
        if a > highest then
          highest = a
        end
        if b < lowest then
          lowest = b
        end
      end
      -- a column with soft ends: at 100 % this makes the outline smooth
      local y1, y2 = max(top, middle - highest * half), min(bottom, middle - lowest * half)
      local full1, full2 = ceil(y1), floor(y2)
      if full2 > full1 then
        gfx.a = INK
        rect(x, full1, 1, full2 - full1, 1)
        gfx.a = INK * (full1 - y1)
        rect(x, full1 - 1, 1, 1, 1)
        gfx.a = INK * (y2 - full2)
        rect(x, full2, 1, 1, 1)
      elseif y2 > y1 then
        gfx.a = INK * min(1, y2 - y1)
        rect(x, floor(y1), 1, 1, 1)
      end
      i = next_i
    end
  end

  -- True when REAPER may have finished the peaks of a file meanwhile: it is read again then
  function waveform.forget_unfinished()
    local is_any = false
    for _, lane in ipairs(panel.lanes) do
      if lane.ask_again and r.time_precise() > lane.ask_again then
        lane.ask_again, lane.high, lane.gain = nil, nil, nil
        is_any = true
      end
    end
    return is_any
  end

  return waveform
end
