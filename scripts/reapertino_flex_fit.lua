-- What the hits say about the grid: does it fit, and is something played late or early on purpose?
-- A part of the Flex engine (reapertino_flex_engine.lua). What was measured, and on what, stands in
-- docs/development/flex.md under "Does the grid fit?" and "Keep the feel".
--
-- `points` are those of a plan (see reapertino_flex_plan.lua). Offsets are in ms, late is more than 0.
local r = reaper
local part = ... -- gives another part of the engine, see reapertino_flex_engine.lua
local grid = part("grid")
local fit = {}
local floor, max, min, abs, sqrt = math.floor, math.max, math.min, math.abs, math.sqrt

-- ---------------- Settings ----------------
-- a grid fits up to this, see fit.of. The panel says "no grid" above it
local FITS = 0.6

-- when is it a habit that 2 and 4 come late or early?
local BACKBEAT = {
  around = 2, -- quarters around a 2 or 4 that it is compared with
  neighbours = 3, -- so many hits must be there
  least = 8, -- ms
  most = 40,
  hits = 12, -- so many it needs,
  hits_in_part = 8, -- and so many in one part of a long take
  same_side = 0.75, -- so many of them late, or so many of them early
  sure = 3.5, -- times what chance would give
}
-- And any other step? There are many of them, and one is always beside the others by chance or by a
-- wrong grid. So here it must be very clear
local SINGLE_STEP = {
  around = 4,
  neighbours = 4,
  least = 8,
  most = 25,
  hits = 16,
  same_side = 0.9,
  sure = 7,
  -- ms: half of all hits are closer than this to the usual place of their step, so one step beside
  -- the others can only be meant
  tight = 4,
}
-- quarters: in a take longer than twice this, what is usual is that of so many to each side
local LONG_TAKE = 64
local FEWEST_FOR_FEEL = 24 -- hits: with fewer nothing is offered

-- the grids that are tried when the present one does not fit
local TRY = { "1/4", "1/8", "1/16", "1/32", "1/4T", "1/8T", "1/16T" }
local FEWEST_FOR_FIT = 8 -- hits: with fewer everything could be chance
local MOST_LOOKED_AT = 400 -- hits: of more only every second one counts, and so on
-- Seconds: a softer hit so near to a louder one belongs to it and says nothing about the grid. Not
-- point.second: that is what the present grid makes of it, and beside 1/4 most sixteenths are second
local FLAM = 0.035
-- ms: a shift of the whole take. More than that is no shift but another place in the bar
local LEAST_SHIFT, MOST_SHIFT = 8, 50

-- ---------------- Small helpers ----------------
-- the median, 0 of nothing. Sorts the list
local function median(list)
  table.sort(list)
  local count = #list
  if count == 0 then
    return 0
  end
  return (list[(count + 1) // 2] + list[count // 2 + 1]) / 2
end

local function median_of_copy(list)
  return median({ table.unpack(list) })
end

-- how far the values usually lie from a centre, at least 1 ms
local function spread(list, centre)
  local distances = {}
  for i, v in ipairs(list) do
    distances[i] = abs(v - centre)
  end
  return max(1, 1.48 * median(distances))
end

local function is_whole(v)
  return abs(v - floor(v + 0.5)) < 1e-3
end

-- ---------------- The feel: habits of single steps ----------------
-- A drummer who lays back plays 2 and 4 a little behind the others, always: that is no mistake. So 2
-- and 4 are looked at together: how far are they beside what is played around them? Not beside the
-- line: a take that is late as a whole or drifts away has no feel by that. It counts when it is
-- always the same side, however loose the take is. Every other step of the bar can have its habit
-- too, see SINGLE_STEP.
-- Only the hit that took a line counts, the others go with it.

-- is this place in a bar a 2 or a 4? In 12/8 and 6/8 a beat has three eighths. All in quarters
local function is_backbeat(place, bar_length)
  local beat
  if bar_length == 4 or bar_length == 2 then
    beat = 1
  elseif bar_length == 6 or bar_length == 3 then
    beat = 1.5
  else
    return false
  end
  -- 6/8 is as long as 3/4, and that has no backbeat
  if bar_length == 3 then
    local _, _, length_of_beat = grid.bar(grid.bar_at(0))
    if floor(length_of_beat) == 1 then
      return false
    end
  end
  local number = floor(place / beat + 0.5)
  return is_whole(place / beat) and number % 2 == 1
end

-- What matters of the points: {quarter, offset, step, is_backbeat, is_firm}. Firm are eighths and
-- triplets. What is played around a 2 or 4 is measured on those: the sixteenths between are often
-- swung
local function describe(points)
  local hits = {}
  local first, last
  for i, point in ipairs(points) do
    local line = r.TimeMap2_timeToQN(0, point.grid)
    if not first or line < first - 1e-4 or line >= last - 1e-4 then
      first, last = grid.bar(grid.bar_at(point.grid + 1e-6))
    end
    local place = line - first
    hits[i] = {
      quarter = point.quarter or line,
      offset = point.off_line,
      step = point.step,
      is_backbeat = is_backbeat(place, last - first),
      is_firm = is_whole(place * 2) or is_whole(place * 3),
    }
  end
  return hits
end

-- The median of a value of the hits around a time, and how many they were. value(hit): nil or false
-- for one that does not count
local function median_around(hits, quarter, reach, value)
  local low, high = 1, #hits + 1
  while low < high do
    local middle = (low + high) // 2
    if hits[middle].quarter < quarter - reach - 1e-4 then
      low = middle + 1
    else
      high = middle
    end
  end
  local values = {}
  local i = low
  while hits[i] and hits[i].quarter <= quarter + reach + 1e-4 do
    local v = value(hits[i])
    if v then
      values[#values + 1] = v
    end
    i = i + 1
  end
  return median(values), #values
end

-- For a long take: a function of the time that asks measure(quarter) only once in each four quarters
local function by_bar(hits, measure)
  local known = {}
  return function(quarter)
    local first = hits[1].quarter
    local number = floor((quarter - first) / 4 + 0.5)
    if not known[number] then
      known[number] = measure(first + number * 4)
    end
    return known[number]
  end
end

-- the usual offset of all steps, a function of the time in quarters
local function usual_of_all(hits, is_long)
  if is_long then
    return by_bar(hits, function(quarter)
      return (
        median_around(hits, quarter, LONG_TAKE, function(hit)
          return hit.offset
        end)
      )
    end)
  end
  local offsets = {}
  for i, hit in ipairs(hits) do
    offsets[i] = hit.offset
  end
  local common = median(offsets)
  return function()
    return common
  end
end

-- the median of these offsets when that is a habit (see BACKBEAT and SINGLE_STEP), else nil
local function habit_in(offsets, limits)
  local ms = median_of_copy(offsets)
  if #offsets < limits.hits or abs(ms) < limits.least or abs(ms) > limits.most then
    return nil
  end
  local same_side = 0
  for _, v in ipairs(offsets) do
    if v * ms > 0 then
      same_side = same_side + 1
    end
  end
  local sure = abs(ms) * sqrt(#offsets) / (1.25 * spread(offsets, ms))
  if same_side / #offsets >= limits.same_side and sure > limits.sure then
    return ms
  end
end

-- the habit of 2 and 4 together: {ms, at(quarter) = the same at a time}, or nil
local function backbeat_habit(hits, is_long)
  local offsets = {}
  for _, hit in ipairs(hits) do
    if hit.is_backbeat then
      local around, count = median_around(hits, hit.quarter, BACKBEAT.around, function(other)
        return other.is_firm and not other.is_backbeat and other.offset
      end)
      if count >= BACKBEAT.neighbours then
        hit.beside = hit.offset - around
        offsets[#offsets + 1] = hit.beside
      end
    end
  end
  local ms = habit_in(offsets, BACKBEAT)
  if not ms then
    return nil
  end
  local function at()
    return ms
  end
  if is_long then
    at = by_bar(hits, function(quarter)
      local here, count = median_around(hits, quarter, LONG_TAKE, function(hit)
        return hit.beside
      end)
      if count < BACKBEAT.hits_in_part or here * ms <= 0 then
        return ms
      end
      return here
    end)
  end
  return { ms = ms, at = at }
end

-- adds the habits of the other steps to `steps`
local function add_single_steps(steps, hits)
  local by_step = {}
  for _, hit in ipairs(hits) do
    if not hit.is_backbeat then
      by_step[hit.step] = by_step[hit.step] or {}
      table.insert(by_step[hit.step], hit)
    end
  end

  local distances = {} -- of each hit from the usual place of its step
  for _, same in pairs(by_step) do
    local offsets = {}
    for i, hit in ipairs(same) do
      offsets[i] = hit.offset
    end
    local usual = median_of_copy(offsets)
    for _, v in ipairs(offsets) do
      distances[#distances + 1] = abs(v - usual)
    end
  end
  if median(distances) > SINGLE_STEP.tight then
    return
  end

  for step, same in pairs(by_step) do
    local offsets = {}
    for _, hit in ipairs(same) do
      local around, count = median_around(hits, hit.quarter, SINGLE_STEP.around, function(other)
        return not other.is_backbeat and other.step ~= hit.step and other.offset
      end)
      if count >= SINGLE_STEP.neighbours then
        offsets[#offsets + 1] = hit.offset - around
      end
    end
    local ms = habit_in(offsets, SINGLE_STEP)
    if ms then
      steps[step] = { ms = ms, n = #offsets }
    end
  end
end

-- The habits of a list of points, in order:
--   usual(quarter)   the usual offset of all steps
--   backbeat         {ms, at(quarter)} or nil: what sets 2 and 4 apart from the others
--   steps            [step] = {ms, n = hits, is_backbeat}: all steps with a habit
-- The very same table for the same points: it is asked for while the hand drags
local last_habits = {}
local function habits_of(points)
  local leaders, sum = {}, 0
  for _, point in ipairs(points) do
    if not point.second and not point.own and not point.leader then
      leaders[#leaders + 1] = point
      sum = (sum * 31 + point.t0 * 1e5 + point.step + point.off_line) % 1e9
    end
  end
  if last_habits.sum == sum and last_habits.count == #leaders then
    return last_habits.answer
  end

  local hits = describe(leaders)
  local is_long = #hits > 0 and hits[#hits].quarter - hits[1].quarter > 2 * LONG_TAKE
  local answer = {
    usual = usual_of_all(hits, is_long),
    backbeat = backbeat_habit(hits, is_long),
    steps = {},
  }
  if answer.backbeat then
    for _, hit in ipairs(hits) do
      if hit.is_backbeat then
        local known = answer.steps[hit.step]
        local count = known and known.n or 0
        answer.steps[hit.step] = { ms = answer.backbeat.ms, n = count + 1, is_backbeat = true }
      end
    end
  end
  add_single_steps(answer.steps, hits)
  last_habits = { sum = sum, count = #leaders, answer = answer }
  return answer
end

-- gives a function: a point {t0, step} -> its usual offset in ms
function fit.usual_offsets(points)
  local habits = habits_of(points)
  return function(point)
    local quarter = r.TimeMap2_timeToQN(0, point.t0)
    local usual, step = habits.usual(quarter), habits.steps[point.step]
    if not step then
      return usual
    elseif step.is_backbeat then
      return usual + habits.backbeat.at(quarter)
    end
    return usual + step.ms
  end
end

-- Is there a feel that is worth keeping? {steps = {{step (1 = the beginning of the bar), ms, n},
-- ...}, ms = the largest} or nil. answer_of_fit: what F.fit says about this plan. Only when the grid
-- fits: beside the wrong grid everything looks like feel
local last_feel = {}
function fit.feel(plan, answer_of_fit)
  local fits = answer_of_fit
  if last_feel.fits == fits then
    return last_feel.answer
  end
  local answer
  if fits.n >= FEWEST_FOR_FEEL and fits.fit and fits.fit <= FITS and not fits.better then
    local steps, most = {}, 0
    for step, habit in pairs(habits_of(plan.all).steps) do
      steps[#steps + 1] = { step = step + 1, ms = habit.ms, n = habit.n }
      if abs(habit.ms) > abs(most) then
        most = habit.ms
      end
    end
    if #steps > 0 then
      table.sort(steps, function(a, b)
        return a.step < b.step
      end)
      answer = { steps = steps, ms = most }
    end
  end
  last_feel = { fits = fits, answer = answer }
  return answer
end

-- ---------------- Does the grid fit? ----------------
-- How far the hits lie from the lines, measured by how far they would lie if they had nothing to do
-- with them: 0 = all right on them, 1 = like chance. A finer grid comes nearer to everything, but by
-- chance as well, so it gains nothing. Of the places as played, whatever is quantised.
-- Most takes lie some milliseconds early or late as a whole: the way through the computer, or a
-- player who pushes. That is no question of the grid, so it is taken out first.

-- is this point only a softer hit beside `other`? comes_first: at the same loudness it is
local function belongs_to(point, other, comes_first)
  if not other or other.own or abs(other.t0 - point.t0) >= FLAM then
    return false
  end
  return other.w > point.w or other.w == point.w and comes_first
end

-- What matters of the points: {place = in its bar, in quarters, bar = the length of that bar,
-- weight, per_ms = quarters in a millisecond}. Second value: how many hits there are. Third: a
-- number that is the same for the same hits
local function hits_for_fit(points)
  local hits, count, sum = {}, 0, 0
  local every = max(1, #points // MOST_LOOKED_AT + 1)
  local first, last
  for i, point in ipairs(points) do
    if
      not point.own
      and not belongs_to(point, points[i - 1], true)
      and not belongs_to(point, points[i + 1], false)
    then
      count = count + 1
      if (count - 1) % every == 0 then
        local quarter = r.TimeMap2_timeToQN(0, point.t0)
        if not first or quarter < first or quarter >= last then
          first, last = grid.bar(grid.bar_at(point.t0))
        end
        hits[#hits + 1] = {
          place = quarter - first,
          bar = last - first,
          weight = 0.25 + point.w,
          per_ms = (r.TimeMap2_timeToQN(0, point.t0 + 0.01) - quarter) / 10,
        }
        sum = (sum * 31 + (quarter - first) * 1e5 + (last - first) + point.w) % 1e9
      end
    end
  end
  return hits, count, sum
end

-- how far a hit is from its line, in quarters, when the whole take is moved back by so many ms.
-- step, late: see grid.step_and_swing
local function beside_line(hit, step, late, shift)
  local place = hit.place - shift * hit.per_ms
  local i = place // step
  local before = i % 2 == 1 and i * step + late or i * step
  if before > place then
    i = i - 1
    before = i % 2 == 1 and i * step + late or i * step
  end
  local behind = (i + 1) % 2 == 1 and (i + 1) * step + late or (i + 1) * step
  if place < hit.bar and behind > hit.bar then
    behind = hit.bar
  end
  if place - before < behind - place then
    return place - before
  end
  return place - behind
end

-- Where the hits gather on a circle of one step, as a part of it. With swing half of the lines lie
-- later, so there it is only about right
local function gathering_place(hits, step)
  local x, y = 0, 0
  for _, hit in ipairs(hits) do
    local angle = 2 * math.pi * hit.place / step
    x = x + math.cos(angle) * hit.weight
    y = y + math.sin(angle) * hit.weight
  end
  return math.atan(y, x) / 2 / math.pi
end

-- How these hits fit to a grid: {fit, distance = the mean one in quarters, shift = what all have in
-- common in ms, step, late}. per_ms: quarters in a millisecond, of all hits. quick: only about
local function measure(hits, name, swing, per_ms, quick)
  local step, late = grid.step_and_swing({ grid = name, swing = swing })
  local weights = 0
  for _, hit in ipairs(hits) do
    weights = weights + hit.weight
  end
  local function mean_distance(shift)
    local sum = 0
    for _, hit in ipairs(hits) do
      sum = sum + abs(beside_line(hit, step, late, shift)) * hit.weight
    end
    return sum / weights
  end

  local best_shift, distance = 0, mean_distance(0)
  local most = min(MOST_SHIFT, 0.4 * step / per_ms)
  -- two guesses, and from there to the median beside the lines
  local guesses = { gathering_place(hits, step) * step / per_ms - late / 2 / per_ms, 0 }
  for _, guess in ipairs(guesses) do
    local shift = guess
    if not quick then
      for _ = 1, 2 do
        local offsets = {}
        for i, hit in ipairs(hits) do
          offsets[i] = beside_line(hit, step, late, shift) / hit.per_ms
        end
        shift = shift + median(offsets)
      end
    end
    if abs(shift) <= most then
      local new_distance = mean_distance(shift)
      if new_distance < distance then
        best_shift, distance = shift, new_distance
      end
    end
  end
  return {
    fit = distance * 4 * step / (step * step + late * late),
    distance = distance,
    shift = best_shift,
    step = step,
    late = late,
  }
end

-- the swing that seems to fit best for a grid, and how well: only about
local function rough_swing(few, name, per_ms)
  local best, best_swing = measure(few, name, 50, per_ms, true).fit, 50
  if grid.can_swing(name) then
    for swing = 52, 74, 2 do
      local v = measure(few, name, swing, per_ms, true).fit
      if v < best then
        best, best_swing = v, swing
      end
    end
  end
  return best_swing, best
end

-- How well a grid fits with its best swing: {grid, swing, fit, distance}, or nil when it cannot be
-- the better one. few: some of the hits, enough to look for the swing. good: what the fit must reach
local function best_with(name, hits, few, per_ms, good)
  local swing, rough_fit = rough_swing(few, name, per_ms)
  if rough_fit > 1.5 * good + 0.05 then
    return nil
  end
  local straight = measure(hits, name, 50, per_ms)
  local best = { grid = name, swing = 50, fit = straight.fit, distance = straight.distance }
  if swing == 50 then
    return best
  end

  local swung = measure(hits, name, swing, per_ms)
  if swung.distance <= 0.7 * straight.distance then
    for other = max(50, swing - 1), min(75, swing + 1), 2 do
      local v = measure(hits, name, other, per_ms)
      if v.fit < swung.fit then
        swung, swing = v, other
      end
    end
  end
  if swung.distance > 0.6 * straight.distance then
    return best
  end
  -- a swing near two thirds is a triplet, and those are in the list themselves
  if swing >= 64 and swing <= 69 then
    local triplets = measure(hits, name .. "T", 50, per_ms)
    if triplets.fit <= 0.3 and triplets.distance <= swung.distance * 1.2 then
      return nil
    end
  end
  return { grid = name, swing = swing, fit = swung.fit, distance = swung.distance }
end

-- Another grid, only when it is clearly better: half of the number, and the hits really lie nearer
-- to its lines (or the present one is no better than chance). For a take that is merely loose no
-- other one is. {grid, swing, fit} or nil. present: how the present grid fits
local function better_grid(hits, per_ms, present)
  local few = {}
  for i = 1, #hits, #hits // 100 + 1 do
    few[#few + 1] = hits[i]
  end
  local limit = min(0.4, 1 - 2.4 / sqrt(#hits))
  local best
  for _, name in ipairs(TRY) do
    local found = best_with(name, hits, few, per_ms, min(limit, 0.5 * present.fit))
    if
      found
      and found.fit <= limit
      and found.fit <= 0.5 * present.fit
      and (found.distance <= 0.6 * present.distance or present.fit > 0.75)
      and (not best or found.fit < best.fit)
    then
      best = { grid = found.grid, swing = found.swing, fit = found.fit }
    end
  end
  return best
end

-- What all hits have in common, in ms, or nil when it could be chance or is not worth to be moved
-- back. It is one shift whenever one listens: in each quarter of the take most of it is there
local function common_shift(hits, present)
  local offsets = {}
  for i, hit in ipairs(hits) do
    offsets[i] = beside_line(hit, present.step, present.late, present.shift) / hit.per_ms
      + present.shift
  end
  local count, usual = #offsets, median_of_copy(offsets)
  if abs(usual) < LEAST_SHIFT then
    return nil
  end
  if abs(usual) <= 5 * 1.25 * spread(offsets, usual) / sqrt(count) then
    return nil
  end
  for k = 0, 3 do
    local quarter = median({ table.unpack(offsets, count * k // 4 + 1, count * (k + 1) // 4) })
    if quarter * usual <= 0 or abs(quarter) <= 0.5 * abs(usual) then
      return nil
    end
  end
  return usual
end

-- Do the hits gather anywhere around the lines? By chance this number is above 12 once in more than
-- a hundred thousand takes
local function gathers(hits, step)
  local x, y = 0, 0
  for _, hit in ipairs(hits) do
    local angle = 2 * math.pi * beside_line(hit, step, 0, 0) / step
    x = x + math.cos(angle)
    y = y + math.sin(angle)
  end
  return (x * x + y * y) / #hits > 12
end

-- {n, fit, better, shift, loose}:
--   n       how many hits it looked at
--   fit     see above, nil when there are too few hits
--   better  {grid, swing, fit}: another grid that is clearly better, or nil
--   shift   ms by which the whole take is late (more than 0) or early, or nil
--   loose   true: far from the lines, but no chance either. It was played to this grid, and some of
--           its hits are nearer to a wrong line
-- Quick enough to ask after each plan, and the very same table for the same hits
local last_fit = {}
function fit.of(doc, plan)
  local set = doc.set
  local hits, count, sum = hits_for_fit(plan.points)
  if
    last_fit.sum == sum
    and last_fit.count == count
    and last_fit.grid == set.grid
    and last_fit.swing == set.swing
  then
    return last_fit.answer
  end

  local answer = { n = count }
  if count >= FEWEST_FOR_FIT then
    local per_ms = 0
    for _, hit in ipairs(hits) do
      per_ms = per_ms + hit.per_ms / #hits
    end
    local present = measure(hits, set.grid, set.swing, per_ms)
    answer.fit = present.fit
    if present.fit > 0.3 then
      answer.better = better_grid(hits, per_ms, present)
    end
    if present.fit > FITS and not answer.better then
      answer.loose = gathers(hits, present.step) or nil
    end
    if present.fit <= FITS or answer.loose then
      answer.shift = common_shift(hits, present)
    end
  end
  last_fit = { sum = sum, count = count, grid = set.grid, swing = set.swing, answer = answer }
  return answer
end

return fit
