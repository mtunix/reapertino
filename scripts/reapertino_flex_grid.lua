-- The grid of Flex: its lines, and which one is nearest to a time. A part of the Flex engine
-- (reapertino_flex_engine.lua).
--
-- The lines are counted from the beginning of each bar. So 7/8 and triplets begin anew there, and
-- the last step of a bar may be a short one. Times are project seconds, `quarters` REAPER's quarter
-- notes from the beginning of the project.
local r = reaper
local grid = {}
local floor, max, min, abs = math.floor, math.max, math.min, math.abs

-- in the order of the menu. T: triplets, D: dotted
grid.NAMES = {
  "1/4",
  "1/8",
  "1/16",
  "1/32",
  "1/4T",
  "1/8T",
  "1/16T",
  "1/32T",
  "1/4D",
  "1/8D",
  "1/16D",
  "1/32D",
}

-- [name] = the length of a step in quarters
grid.STEPS = {}
for _, name in ipairs(grid.NAMES) do
  local note, kind = name:match("^1/(%d+)(%a?)$")
  local step = 4 / tonumber(note)
  if kind == "T" then
    step = step * (2 / 3)
  elseif kind == "D" then
    step = step * 1.5
  end
  grid.STEPS[name] = step
end

-- a line gets a number of its own: bar * LINES_PER_BAR + step in the bar
local LINES_PER_BAR = 65536
-- more lines than anybody can see, so a mistake in the tempo map cannot stop REAPER
local MOST_LINES = 200000
-- with more tempo markers REAPER is asked directly, see grid.clock
local MOST_TEMPO_MARKERS = 16

function grid.can_swing(name)
  return name == "1/8" or name == "1/16"
end

-- Of the settings {grid, swing}: a step in quarters, and by how much every second line comes later
function grid.step_and_swing(set)
  local step = grid.STEPS[set.grid] or 0.25
  local late = 0
  if grid.can_swing(set.grid) then
    late = (max(50, min(75, set.swing or 50)) - 50) / 50 * step
  end
  return step, late
end

-- ---------------- Bars ----------------
-- a bar: where it begins and ends, and how long a beat is, all in quarters
function grid.bar(number)
  local _, first, last, _, denominator = r.TimeMap_GetMeasureInfo(0, number)
  local note = denominator and denominator > 0 and denominator or 4
  return first, last, 4 / note
end

-- the number of the bar at a time
function grid.bar_at(time)
  local _, number = r.TimeMap2_timeToBeats(0, time)
  return number
end

-- the number of the step in its bar, of a line that `nearest` gave. The first one is 0
function grid.step_of(line)
  return line % LINES_PER_BAR
end

-- ---------------- All lines between two times ----------------
-- {{time, level}, ...}. level: 1 a bar, 2 a beat, 3 a division
function grid.lines(set, from, to)
  local lines = {}
  local step, late = grid.step_and_swing(set)
  local number = grid.bar_at(from)
  while #lines < MOST_LINES do
    local first, last, beat = grid.bar(number)
    if not first or last <= first or r.TimeMap2_QNToTime(0, first) > to + 1e-9 then
      break
    end
    for i = 0, floor((last - first) / step) + 1 do
      local place = i * step + (i % 2 == 1 and late or 0)
      if place >= last - first - 1e-6 then
        break
      end
      local time = r.TimeMap2_QNToTime(0, first + place)
      if time > to + 1e-9 then
        break
      end
      if time >= from - 1e-9 then
        local beats = place / beat
        local level = 3
        if i == 0 then
          level = 1
        elseif abs(beats - floor(beats + 0.5)) < 1e-6 then
          level = 2
        end
        lines[#lines + 1] = { time, level }
      end
    end
    number = number + 1
  end
  return lines
end

-- ---------------- Time to quarters ----------------
-- Two functions, time to quarters and back, called like REAPER's own: f(0, value). They do not ask
-- REAPER thousands of times: between two tempo markers it is a straight line. Not so with a tempo
-- that glides, then these are REAPER's functions
function grid.clock()
  local count = r.CountTempoTimeSigMarkers(0)
  local to_quarters, to_time = r.TimeMap2_timeToQN, r.TimeMap2_QNToTime
  if count > MOST_TEMPO_MARKERS then
    return to_quarters, to_time
  end
  local times = {}
  for i = 0, count - 1 do
    local _, time, _, _, _, _, _, glides = r.GetTempoTimeSigMarker(0, i)
    if glides then
      return to_quarters, to_time
    end
    if time > (times[#times] or 0) + 1e-9 then
      times[#times + 1] = time
    end
  end
  -- the tempo before the first marker is that of the project
  if (times[1] or 1) > 1e-9 then
    table.insert(times, 1, 0)
  end
  local quarters, speeds = {}, {}
  for i, time in ipairs(times) do
    local next_time = times[i + 1] or time + 60
    quarters[i] = to_quarters(0, time)
    speeds[i] = (to_quarters(0, next_time) - quarters[i]) / (next_time - time)
  end
  local parts = #times
  return function(_, time)
    local i = parts
    while i > 1 and time < times[i] do
      i = i - 1
    end
    return quarters[i] + (time - times[i]) * speeds[i]
  end, function(_, quarter)
    local i = parts
    while i > 1 and quarter < quarters[i] do
      i = i - 1
    end
    return times[i] + (quarter - quarters[i]) / speeds[i]
  end
end

-- ---------------- The nearest line ----------------
-- Gives a function: time -> the time of the nearest line, the number of this line, and the time that
-- was asked for in quarters
function grid.nearest(set)
  local to_quarters, to_time = grid.clock()
  local step, late = grid.step_and_swing(set)
  local number, first, last -- the bar that was asked for last
  local function place_of(i)
    return i % 2 == 1 and i * step + late or i * step
  end
  return function(time)
    local quarter = to_quarters(0, time)
    if not first or quarter < first or quarter >= last then
      number = grid.bar_at(time)
      first, last = grid.bar(number)
    end
    local length, place = last - first, quarter - first
    local i = max(0, place // step | 0)
    if i > 0 and place_of(i) > place then
      i = i - 1
    end
    -- the line before and the one behind, which may be the beginning of the next bar
    local line1, line2 = number * LINES_PER_BAR + i, number * LINES_PER_BAR + i + 1
    local place1, place2 = place_of(i), place_of(i + 1)
    if place2 >= length - 1e-6 then
      place2 = length
      line2 = (number + 1) * LINES_PER_BAR
    end
    if place1 >= length - 1e-6 then
      place1 = length
      line1 = line2
    end
    local time1, time2 = to_time(0, first + place1), to_time(0, first + place2)
    if time - time1 <= time2 - time then
      return time1, line1, quarter
    end
    return time2, line2, quarter
  end
end

return grid
