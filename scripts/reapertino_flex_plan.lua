-- The plan of Flex: which hit goes where. It writes nothing. A part of the Flex engine
-- (reapertino_flex_engine.lua); the rules it follows are in docs/development/flex.md.
--
-- How a plan is made: every point has a wish (its line, or where it is). The wishes are served in
-- this order: placed by hand, stays, quantised, keeps its distance to another one. Within one of
-- these groups the points get the places with the smallest (weighted) sum of squares of the
-- distances to their wishes that keep all limits. There is always exactly one such answer, and when
-- a wish moves a little the answer moves a little, so nothing jumps while a slider is dragged.
--
-- A point is a hit, or a place set by hand:
--
--   t0, t1        its project time in the base, and in the plan
--   v, w          strength, and how much it counts, both 0 to 1
--   entry, own    what was done to it by hand (from doc.hand), or nil. own: there is no hit
--   n, key        its number in the plan, and a number that it keeps in the next plans
--   grid, goal    the nearest line, and where it should go: the same, or with `feel` beside it
--   off, left     ms late (+) or early (-) of the goal before and after
--   off_line, left_line   the same two to the line
--   how           "hand", "quantise", "near" (within `leave`), "with" (a neighbour took the line)
--                 or "free"
--   second        true: a louder hit has the line, this one goes with it
--   with          the number of that hit, when this one really goes with it, or false
--
-- and only for this file and reapertino_flex_fit.lua:
--
--   quarter, step   t0 in quarters, and the number of its line in the bar
--   leader          the point that has the line instead of this one, or nil
--   rank, wish      when it is served, see RANK, and where it wants to
--   would           by how much it would move if nobody was in its way
--   row_number      its number in plan.row, nil when it is not in there
--   put             where it was put, t1 for the row it is in
--
-- A plan has
--
--   points          those between the edges, in order
--   all             also those beyond a cut edge
--   edges           {t0, t1 of the first edge, t0, t1 of the last one}
--   from, to        t0 and t1 of all points, with the edges as number 0 and #points + 1
--   base_times, plan_times   the map that bends time: also the places behind and before the attacks
--   stats           {n, before, after = the mean distance from the goal in ms, moved = how many}
--   bent            false: nothing is moved, the base sounds
--   hits, heard     the hits it was made of; those of all that was flexed together, see known_hits
--   part            the part of a bigger plan that this one is, or nil
--   row, low, high  the points and pins between the edges and their limits, see new_plan
local r = reaper
local part = ... -- gives another part of the engine, see reapertino_flex_engine.lua
local grid = part("grid")
local maps = part("maps")
local members = part("member")
local fit = part("fit")
local hit_weight = part("memory").hit_weight
local plan = {}
local floor, max, min, abs, huge = math.floor, math.max, math.min, math.abs, math.huge
local SAME, NEAR = maps.SAME, maps.NEAR

-- ---------------- Settings ----------------
-- seconds: the smallest distance of two points
plan.GAP = 0.010
-- the limits of the stretching: a piece may get this many times its length
plan.SQUEEZE, plan.PULL = 0.25, 4
local GAP, SQUEEZE, PULL = plan.GAP, plan.SQUEEZE, plan.PULL
-- Seconds behind each attack that are never stretched, and the part of this that is kept before an
-- attack where the piece in front of it is pulled far. Measured, see flex.md
plan.BEHIND = 0.040
local LEAD = 0.3
-- how far the rest of a piece may be stretched for that, compared with the whole piece
local REST_SQUEEZED, REST_PULLED = 0.6, 0.75
-- Behind a piece of more than twice its length REAPER plays the attack twice, about 12 ms too early
-- the first time. With 10 ms at its own speed before it, it does not. An odd number, because nothing
-- should lie right on it
local HEARD_TWICE = 1.913

-- seconds: points closer than this are one
plan.TWIN = 0.001
local TWIN = plan.TWIN
-- Seconds from the remembered place in which a hit is found again: with other members the ear may
-- take the attack of another microphone
plan.HAND = 0.010
local HAND = plan.HAND
-- seconds: nearer than this to a cut edge a point does nothing any more
plan.CLOSE = 1e-5
local CLOSE = plan.CLOSE
-- seconds: a piece that gets longer by less than this is not stretched
local EVEN = 1e-7

-- the order in which the points are served
local RANK = {
  HAND = 1,
  PIN = 1.5, -- where an edge was before the region was pulled out
  STAYS = 2,
  QUANTISED = 3,
  WITH = 4, -- goes with its leader
  LAST = 5, -- the one that the hand moves now, see `serve`
  LATE_PIN = 6, -- the pins, when there is such a one
}
local TURNS = {
  RANK.HAND,
  RANK.PIN,
  RANK.STAYS,
  RANK.QUANTISED,
  RANK.WITH,
  RANK.LAST,
  RANK.LATE_PIN,
}

-- a document without pins, for when nothing is moved
local STILL = { pins = {}, gap = GAP }

-- ---------------- Places for a row of points ----------------
local function wishes_are_possible(count, stop, wish, low, high)
  local last = 0
  for i = 1, count + 1 do
    local place = i <= count and wish[i] or stop
    local distance = place - last
    if distance < low[i - 1] - 1e-10 or distance > high[i - 1] + 1e-10 then
      return false
    end
    last = place
  end
  return true
end

-- Points 1 to count between two fixed ones at 0 and at stop. The distance between i and i + 1 must
-- be from low[i] to high[i] (0: from the first fixed one). Gives the places x with the smallest sum
-- of weight * (x - wish)^2.
--
-- From left to right: f(x) = the smallest sum so far when point i stands at x. Its derivative rises
-- in straight lines with corners. Those below zero are the left stack, those above the right one.
-- Each stack has a shift for the places, and a straight line (slope * x + base) that is added to all
-- of its values. So a step touches only the corners near zero.
function plan.settle(count, stop, wish, weight, low, high)
  if wishes_are_possible(count, stop, wish, low, high) then
    return table.move(wish, 1, count, 1, {})
  end
  local left_x, left_value, left_count = { low[0] }, { 0 }, 1
  local left_shift, left_slope, left_base = 0, 0, 0
  local right_x, right_value, right_count = { high[0] }, { 0 }, 1
  local right_shift, right_slope, right_base = 0, 0, 0
  local best = {} -- the place where f is smallest, for each point
  for i = 1, count do
    left_slope = left_slope + weight[i]
    left_base = left_base + weight[i] * (left_shift - wish[i])
    right_slope = right_slope + weight[i]
    right_base = right_base + weight[i] * (right_shift - wish[i])
    -- corners change sides until zero is between the two stacks
    while left_count > 0 do
      local x = left_x[left_count]
      local value = left_value[left_count] + left_slope * x + left_base
      if value <= 0 then
        break
      end
      left_count = left_count - 1
      x = x + left_shift - right_shift
      right_count = right_count + 1
      right_x[right_count] = x
      right_value[right_count] = value - right_slope * x - right_base
    end
    while right_count > 0 do
      local x = right_x[right_count]
      local value = right_value[right_count] + right_slope * x + right_base
      if value >= 0 then
        break
      end
      right_count = right_count - 1
      x = x + right_shift - left_shift
      left_count = left_count + 1
      left_x[left_count] = x
      left_value[left_count] = value - left_slope * x - left_base
    end

    local zero
    if left_count == 0 then
      zero = right_x[right_count] + right_shift
    elseif right_count == 0 then
      zero = left_x[left_count] + left_shift
    else
      local x1, x2 = left_x[left_count] + left_shift, right_x[right_count] + right_shift
      local v1 = left_value[left_count] + left_slope * left_x[left_count] + left_base
      local v2 = right_value[right_count] + right_slope * right_x[right_count] + right_base
      zero = x1
      if v2 - v1 > 1e-300 then
        zero = x1 + (x2 - x1) * -v1 / (v2 - v1)
      end
    end
    best[i] = zero
    if i < count then
      left_shift, right_shift = left_shift + low[i], right_shift + high[i]
      left_count = left_count + 1
      local x = zero + low[i] - left_shift
      left_x[left_count] = x
      left_value[left_count] = -left_slope * x - left_base
      right_count = right_count + 1
      x = zero + high[i] - right_shift
      right_x[right_count] = x
      right_value[right_count] = -right_slope * x - right_base
    end
  end

  -- back from right to left: each as near to its best place as the one behind it allows
  local places, behind = {}, stop
  for i = count, 1, -1 do
    local x = max(behind - high[i], min(behind - low[i], best[i]))
    if abs(x - wish[i]) < 1e-10 then
      x = wish[i]
    end
    places[i] = x
    behind = x
  end
  return places
end

-- The places of all points in a row, one group after the other: what stands already does not move
-- any more, and leaves room for the rest. late: the number of a point that comes last, with the wish
-- `late_wish`
local function serve(row_plan, late, late_wish)
  local row, edges = row_plan.row, row_plan.edges
  local low, high = row_plan.low, row_plan.high -- the limits, added up to each point
  local count = #row
  local places = { [0] = edges[2], [count + 1] = edges[4] }
  local ranks, used = {}, {}
  for i = 1, count do
    local rank = row[i].rank
    if i == late then
      rank = RANK.LAST
    elseif late and rank == RANK.PIN then
      rank = RANK.LATE_PIN
    end
    ranks[i] = rank
    used[rank] = true
  end

  local function wish_of(i)
    local point = row[i]
    if i == late then
      return late_wish
    end
    local leader = point.leader
    if not leader then
      return point.wish
    end
    -- One outside of the region has no place of its own, and one that the hand moves pulls nobody
    -- along
    local number = leader.row_number
    if leader.rank == RANK.HAND or not number or number == late then
      return point.t0 + leader.would
    end
    return point.t0 + (places[number] - leader.t0)
  end

  -- one alone between two that stand, the usual case
  local function place_one(i, from, to)
    local low1, low2 = low[i] - low[from], low[to] - low[i]
    local high1, high2 = high[i] - high[from], high[to] - high[i]
    places[i] = max(
      places[from] + low1,
      places[to] - high2,
      min(places[from] + high1, places[to] - low2, wish_of(i))
    )
  end

  local function place_many(numbers, from, to)
    local start, last = places[from], from
    local wishes, weights, lows, highs = {}, {}, {}, {}
    for k, i in ipairs(numbers) do
      wishes[k], weights[k] = wish_of(i) - start, 0.25 + row[i].w
      lows[k - 1], highs[k - 1] = low[i] - low[last], high[i] - high[last]
      last = i
    end
    lows[#numbers], highs[#numbers] = low[to] - low[last], high[to] - high[last]
    local got = plan.settle(#numbers, places[to] - start, wishes, weights, lows, highs)
    local new = {}
    for k, i in ipairs(numbers) do
      new[k] = got[k] == wishes[k] and wish_of(i) or start + got[k]
    end
    for k, i in ipairs(numbers) do
      places[i] = new[k]
    end
  end

  for _, rank in ipairs(TURNS) do
    local from = used[rank] and 0 or count + 1
    while from <= count do
      -- up to the next one that stands
      local to, numbers = from + 1, {}
      while to <= count and not places[to] do
        if ranks[to] == rank then
          numbers[#numbers + 1] = to
        end
        to = to + 1
      end
      if #numbers == 1 then
        place_one(numbers[1], from, to)
      elseif #numbers > 1 then
        place_many(numbers, from, to)
      end
      from = to
    end
  end
  return places
end

-- The places of a row when point number `number` wants to go to t1 and all others make room last: they
-- stay where they are
function plan.places_with(row_plan, number, t1)
  return serve(row_plan, number, t1)
end

-- ---------------- The hits ----------------
-- What the ear finds may change: another version, a region that is alone now. So the hits of the time
-- when it was written count, and new ones only beyond the edges of then.
-- Gives the hits, what is to be remembered of them ({list, ends}), and the edges of all that was
-- flexed together, or nil when nothing is known
local function known_hits(doc, hits)
  local then_ = doc.heard
  local ends = { doc.edges[1], doc.pos, doc.edges[3], doc.stop }
  local function between_ends(list)
    local inside = {}
    for _, hit in ipairs(list) do
      if hit.t > ends[1] + TWIN and hit.t < ends[3] - TWIN then
        inside[#inside + 1] = hit
      end
    end
    return inside
  end
  if not then_ or then_.sense ~= doc.set.sense then
    return hits, { list = between_ends(hits), ends = ends }
  end
  if doc.cut[1] then
    ends[1], ends[2] = then_.ends[1], then_.ends[2]
  end
  if doc.cut[2] then
    ends[3], ends[4] = then_.ends[3], then_.ends[4]
  end
  local all = {}
  for _, hit in ipairs(hits) do
    if hit.t < then_.ends[1] - TWIN then
      all[#all + 1] = hit
    end
  end
  for _, hit in ipairs(then_.list) do
    all[#all + 1] = hit
  end
  for _, hit in ipairs(hits) do
    if hit.t > then_.ends[3] + TWIN then
      all[#all + 1] = hit
    end
  end
  return all, { list = between_ends(all), ends = ends }, ends
end

-- by time, the more important one first
local function in_order(hits)
  local last, is_sorted = -huge, true
  for _, hit in ipairs(hits) do
    if hit.t < last then
      is_sorted = false
      break
    end
    last = hit.t
  end
  if is_sorted then
    return hits
  end
  local sorted = { table.unpack(hits) }
  table.sort(sorted, function(a, b)
    if a.t ~= b.t then
      return a.t < b.t
    end
    return hit_weight(a) > hit_weight(b)
  end)
  return sorted
end

-- the number of the first hit that is not before this time
local function first_hit_from(hits, time)
  local low, high = 1, #hits + 1
  while low < high do
    local middle = (low + high) // 2
    if hits[middle].t < time then
      low = middle + 1
    else
      high = middle
    end
  end
  return low
end

-- Which hit does each entry of doc.hand mean? The nearest pairs first. [number of the entry] =
-- number of the hit
local function match_hand(doc, hits)
  local couples = {}
  for n, entry in ipairs(doc.hand) do
    local time = doc.pos + entry.t
    local h = first_hit_from(hits, time - HAND)
    while hits[h] and hits[h].t <= time + HAND do
      couples[#couples + 1] = { distance = abs(hits[h].t - time), entry = n, hit = h }
      h = h + 1
    end
  end
  table.sort(couples, function(a, b)
    if a.distance ~= b.distance then
      return a.distance < b.distance
    end
    if a.entry ~= b.entry then
      return a.entry < b.entry
    end
    return a.hit < b.hit
  end)
  local hit_of, is_taken = {}, {}
  for _, couple in ipairs(couples) do
    if not hit_of[couple.entry] and not is_taken[couple.hit] then
      hit_of[couple.entry] = couple.hit
      is_taken[couple.hit] = true
    end
  end
  return hit_of
end

-- The points that the hand made, in order. Second value: [number of a hit] = true when it does not
-- become a point by itself
local function points_by_hand(doc, hits)
  local hit_of, made, used = match_hand(doc, hits), {}, {}
  for n, entry in ipairs(doc.hand) do
    local hit = hits[hit_of[n]]
    if entry.gone then
      if hit then
        used[hit_of[n]] = true
      end
    elseif entry.to or entry.own then
      if hit then
        used[hit_of[n]] = true
      end
      made[#made + 1] = {
        time = doc.pos + entry.t,
        strength = hit and hit.v or 1,
        weight = hit and hit_weight(hit) or 1,
        entry = entry,
        own = not hit,
        number = n,
      }
    end
  end
  table.sort(made, function(a, b)
    if a.time ~= b.time then
      return a.time < b.time
    end
    return a.number < b.number
  end)
  return made, used
end

-- as it is remembered: a finer difference must not decide today and be gone tomorrow
local function in_thousandths(v)
  return floor(v * 1000 + 0.5) / 1000
end

-- All points from the hits and the hand, in order, none twice, between the times `first` and `last`
local function points_of(doc, hits, first, last)
  hits = in_order(hits)
  local made, used = {}, {}
  if #doc.hand > 0 then
    made, used = points_by_hand(doc, hits)
  end
  local points, count, before = {}, 0, nil
  local function add(time, strength, weight, entry, own)
    if time <= first or time >= last then
      return
    end
    strength = in_thousandths(max(0, min(1, strength)))
    weight = in_thousandths(weight)
    if before and time - before.t0 < TWIN then
      -- of two at one place the one set by hand counts, or the louder one
      if before.entry or not entry and weight <= before.w then
        return
      end
    else
      count = count + 1
    end
    before = {
      t0 = time,
      t1 = time,
      v = strength,
      w = weight,
      entry = entry,
      own = own,
      quarter = false,
      grid = time,
      off = 0,
      left = 0,
      how = "free",
      rank = RANK.STAYS,
      wish = time,
      would = 0,
      with = false,
      key = 0,
    }
    points[count] = before
  end

  local next_made = 1
  local function add_made(up_to)
    local one = made[next_made]
    while one and one.time <= up_to do
      add(one.time, one.strength, one.weight, one.entry, one.own)
      next_made = next_made + 1
      one = made[next_made]
    end
  end
  for i = 1, #hits do
    local hit = hits[i]
    add_made(hit.t)
    if not used[i] then
      add(hit.t, hit.v or 1, hit_weight(hit), nil, false)
    end
  end
  add_made(huge)
  return points
end

-- ---------------- Lines and wishes ----------------
-- does `point` get the line instead of `leader`, which has it now?
local function is_more_important(point, leader)
  if point.w ~= leader.w then
    return point.w > leader.w
  elseif point.v ~= leader.v then
    return point.v > leader.v
  end
  return abs(point.off) < abs(leader.off) - 0.001
end

-- Each point gets its nearest line. Several at one line: the most important one leads
local function find_lines(points, nearest)
  local leader, line = nil, nil
  -- the points come in order, so it is one line after the other
  for i = 1, #points do
    local point = points[i]
    local time, number, quarter = nearest(point.t0)
    local off = (point.t0 - time) * 1000
    point.quarter = quarter
    point.grid, point.goal, point.step = time, time, grid.step_of(number)
    point.off, point.off_line = off, off
    if number ~= line then
      leader, line = point, number
    elseif is_more_important(point, leader) then
      leader.leader = point
      leader = point
    else
      point.leader = leader
    end
  end
  -- the one that has the line in the end
  for i = #points, 1, -1 do
    local point = points[i]
    while point.leader and point.leader.leader do
      point.leader = point.leader.leader
    end
  end
end

-- moves the goals beside the lines, by what is usual for each step (keep the feel)
local function keep_feel(points, usual_offset)
  for _, point in ipairs(points) do
    if not point.leader then
      local offset = usual_offset(point)
      point.goal = point.grid + offset / 1000
      point.off = point.off - offset
    end
  end
  for _, point in ipairs(points) do
    local leader = point.leader
    if leader then
      point.goal = point.grid + leader.goal - leader.grid
      point.off = (point.t0 - point.goal) * 1000
    end
  end
end

-- how each point is treated, and where it wants to go
local function make_wishes(doc, points, quantize)
  local set = doc.set
  local strength = (set.strength or 100) / 100
  -- a thousandth more: so exactly are the hits remembered
  local leave = (set.leave or 0) + 0.001
  for _, point in ipairs(points) do
    point.would = 0
    if quantize and abs(point.off) > leave then
      point.would = (point.goal - point.t0) * strength
    end
    point.wish = point.t0
    if set.on and point.entry and point.entry.to then
      point.how, point.rank, point.wish = "hand", RANK.HAND, doc.pos + point.entry.to
    elseif not quantize then
      point.how, point.rank = "free", RANK.STAYS
    elseif point.leader then
      point.how, point.rank = "with", RANK.WITH
    elseif abs(point.off) <= leave then
      point.how, point.rank = "near", RANK.STAYS
    else
      point.how, point.rank, point.wish = "quantise", RANK.QUANTISED, point.t0 + point.would
    end
  end
  for _, point in ipairs(points) do
    point.second = point.leader ~= nil
    if point.rank ~= RANK.WITH then
      point.leader = nil
    end
  end
end

-- ---------------- A row of points with its limits ----------------
-- Does this point want to where a pin is, from the other side? side: that of the pin
local function wants_past(point, pin, gap)
  if not point or point.rank == RANK.PIN then
    return false
  end
  local way = point.leader and point.leader.would or point.wish - point.t0
  return way * pin.side < -1e-6 and (point.t0 + way - pin.t1) * pin.side < gap
end

-- The points and the pins of the document between the edges, in order. A pin holds its place like
-- the edge it once was, for the hits that were in the region then. The hand pushes it away, and so
-- does a hit that came to light behind it and wants to its line
local function with_pins(doc, points, edges)
  local row, next_pin = {}, 1
  local function add_pins(time, point)
    while doc.pins[next_pin] and doc.pins[next_pin].t0 < time do
      local pin = doc.pins[next_pin]
      next_pin = next_pin + 1
      local before = row[#row]
      local beyond = point -- the one on the other side of the old edge
      if pin.side < 0 then
        beyond = before
      end
      local first = before and before.t0 + TWIN or edges[1] + CLOSE
      local last = time - (time == edges[3] and CLOSE or TWIN)
      if pin.t0 > first and pin.t0 < last and not wants_past(beyond, pin, doc.gap) then
        row[#row + 1] = { t0 = pin.t0, wish = pin.t1, rank = RANK.PIN, w = 1 }
      end
    end
  end
  for _, point in ipairs(points) do
    add_pins(point.t0, point)
    row[#row + 1] = point
  end
  add_pins(edges[3], nil)
  return row
end

-- The shortest that a piece may get. Two hits that are closer than the gap already may stay so, they
-- only may not come closer. is_part: it is only a part of a piece, so the gap does not count
local function shortest(length, gap, is_part)
  if is_part or length * SQUEEZE > gap then
    return length * SQUEEZE
  end
  return min(length, gap)
end

-- multiplies the limits so that the last one is `size`
local function fit_limits(limits, count, size)
  local factor = size / limits[count]
  for i = 1, count do
    limits[i] = limits[i] * factor
  end
end

-- A new plan: where the points may go when the edges are these. cut1, cut2: that edge is no hit, up
-- to there it is only a part of a piece. low, high: the limits of the pieces, added up from the first
-- edge to each number of the row
local function new_plan(doc, points, edges, cut1, cut2)
  local row = with_pins(doc, points, edges)
  local count = #row
  local low, high = { [0] = 0 }, { [0] = 0 }
  local before = edges[1]
  for i = 1, count + 1 do
    local time = i <= count and row[i].t0 or edges[3]
    local length = time - before
    before = time
    local is_part = i == 1 and cut1 or i > count and cut2
    low[i] = low[i - 1] + shortest(length, doc.gap, is_part)
    high[i] = high[i - 1] + length * PULL
    if i <= count then
      row[i].row_number = i
    end
  end
  -- only when an edge has the sound of another place there can be too little room
  local size = edges[4] - edges[2]
  if low[count + 1] > size then
    fit_limits(low, count + 1, size)
  end
  if high[count + 1] < size then
    fit_limits(high, count + 1, size)
  end
  return {
    row = row,
    edges = edges,
    low = low,
    high = high,
    base_times = { [0] = edges[1] },
    plan_times = { [0] = edges[2] },
  }
end

-- ---------------- Bending time ----------------
-- An attack is never stretched: from a little before each hit until a little behind it the sound
-- runs as it is, only the rest of the piece gets longer or shorter. REAPER stretches each region by
-- itself, and at a stretched attack two microphones of one take come out up to 6 ms apart.

-- How much of a piece is kept as it is behind the hit at its beginning and before the one at its
-- end. In a short piece, or in one that is stretched far, there is less room for it, or the rest
-- would have to do too much. All in quarters: a tempo change afterwards must not give another answer
local function kept_at_hits(size, new_size, begins_with_hit, ends_with_hit, behind)
  local ratio = new_size / size
  local limit = ratio < 1 and ratio * REST_SQUEEZED or ratio / REST_PULLED
  local room = size * (ratio - limit) / (1 - limit)
  local after, before = 0, 0
  if begins_with_hit then
    after = min(room, behind)
  end
  if after < behind * 0.1 then
    after = 0
  end
  local ratio_of_rest = (ratio * size - after) / (size - after)
  if ends_with_hit and ratio_of_rest > HEARD_TWICE then
    before = min(room, behind * LEAD)
    after = min(after, room - before)
  end
  return after, before
end

-- how the sound runs beside a hit
local STRETCHED <const> = 0
local NOT_AT_ALL <const> = 1 -- the whole piece is as it was
local KEPT <const> = 2 -- the piece is stretched, but not at the hit

local function kind_of_piece(kept, change)
  if kept > 0 then
    return KEPT
  elseif abs(change) <= EVEN then
    return NOT_AT_ALL
  end
  return STRETCHED
end

-- Puts the row at these places and makes the map that bends time: base_times and plan_times
local function bend(row_plan, places, doc)
  local row, edges = row_plan.row, row_plan.edges
  local base_times, plan_times = row_plan.base_times, row_plan.plan_times
  local behind = doc.behind or 0 -- in quarters
  local protects = behind > 0
  local to_quarters, to_time = grid.clock()
  local count = 0
  local function add(t0, t1)
    count = count + 1
    base_times[count], plan_times[count] = t0, t1
  end

  -- where the piece begins: its time and its quarters, before (0) and after (1)
  local begin0, begin1 = edges[1], edges[2]
  local begin_quarter0 = protects and to_quarters(0, begin0)
  local begin_quarter1 = protects and to_quarters(0, begin1)
  local begins_with_hit, kind_before = false, NOT_AT_ALL
  for i = 1, #row + 1 do
    local point = row[i]
    local end0, end1 = edges[3], edges[4]
    if point then
      end0, end1 = point.t0, places[i]
    end
    local ends_with_hit = point and point.rank ~= RANK.PIN
    local size, new_size = end0 - begin0, end1 - begin1
    local end_quarter0, end_quarter1
    local after, before = 0, 0
    if protects then
      end_quarter0 = point and point.quarter or to_quarters(0, end0)
      end_quarter1 = abs(end1 - end0) < 1e-12 and end_quarter0 or to_quarters(0, end1)
      if size > 1e-4 and new_size > 1e-4 and abs(new_size - size) > EVEN then
        after, before = kept_at_hits(
          end_quarter0 - begin_quarter0,
          end_quarter1 - begin_quarter1,
          begins_with_hit,
          ends_with_hit,
          behind
        )
      end
    end

    local after0, after1 = begin0, begin1
    if after > 0 then
      after0 = to_time(0, begin_quarter0 + after)
      after1 = to_time(0, begin_quarter1 + after)
    end
    -- No marker at an attack that runs through as it is: REAPER would fade there. In seconds, not
    -- in quarters: beside a tempo change the same quarters are not the same time
    local kind = kind_of_piece(after, new_size - size)
    local runs_through = kind ~= STRETCHED
      and kind_before ~= STRETCHED
      and (kind == KEPT or kind_before == KEPT)
      and abs(after1 - begin1 - (after0 - begin0)) <= EVEN
      and abs(begin1 - plan_times[count] - (begin0 - base_times[count])) <= EVEN
    if i > 1 and not runs_through then
      add(begin0, begin1)
    end
    -- both on their beats, or a hit right at a tempo change would get another answer once the tempo
    -- changes
    if after > 0 then
      add(after0, after1)
    end
    if before > 0 then
      add(to_time(0, end_quarter0 - before), to_time(0, end_quarter1 - before))
    end
    if point then
      point.put = places[i]
    end
    begin0, begin1 = end0, end1
    begin_quarter0, begin_quarter1 = end_quarter0, end_quarter1
    begins_with_hit, kind_before = ends_with_hit, kind_of_piece(before, new_size - size)
  end
  add(edges[3], edges[4])
end

-- A row placed and bent
local function finish(row_plan, doc)
  bend(row_plan, serve(row_plan), doc)
  return row_plan
end

-- ---------------- A part of something bigger ----------------
-- the points between two edges. At a cut edge a point counts until right beside it
local function points_between(points, edges, cut1, cut2)
  local first = edges[1] + (cut1 and CLOSE or TWIN)
  local last = edges[3] - (cut2 and CLOSE or TWIN)
  local inside = {}
  for _, point in ipairs(points) do
    point.row_number = nil
    if point.t0 > first and point.t0 < last then
      inside[#inside + 1] = point
    end
  end
  return inside
end

-- A region that was split or trimmed is a part of something that was flexed as a whole. As long as
-- the plan of the whole still has this sound at the edges, it is a part of that plan, whatever pushes
-- from beyond the cut: then this gives that plan, and which part it was when it was written. Or else
-- nil: the edges hold, and the points between them are planned alone; those beyond still take their
-- lines
local function plan_of_whole(doc, points, whole, edges)
  local function try(piece)
    local inside = points_between(points, piece.edges, piece.cut1, piece.cut2)
    local bigger = finish(new_plan(doc, inside, piece.edges, piece.cut1, piece.cut2), doc)
    if
      abs(plan.back(bigger, edges[2]) - edges[1]) < NEAR
      and abs(plan.back(bigger, edges[4]) - edges[3]) < NEAR
    then
      for _, point in ipairs(bigger.row) do
        point.t1 = point.put
      end
      return bigger
    end
  end
  local bigger = try({ edges = whole, cut1 = false, cut2 = false })
  if bigger then
    return bigger, nil
  end
  -- what was flexed at first, or its part that was flexed last
  for _, name in ipairs({ "part", "last" }) do
    local piece = doc[name]
    bigger = piece and try(piece)
    if bigger then
      return bigger, piece
    end
  end
end

-- takes exactly the piece between the edges out of a bigger plan
local function cut_out(row_plan, bigger)
  local edges, base_times, plan_times = row_plan.edges, row_plan.base_times, row_plan.plan_times
  for i = 0, #bigger.base_times do
    local t0, t1 = bigger.base_times[i], bigger.plan_times[i]
    if
      t0 > edges[1] + CLOSE
      and t0 < edges[3] - CLOSE
      and t1 > edges[2] + CLOSE
      and t1 < edges[4] - CLOSE
    then
      base_times[#base_times + 1], plan_times[#plan_times + 1] = t0, t1
    end
  end
  base_times[#base_times + 1], plan_times[#plan_times + 1] = edges[3], edges[4]
  for _, point in ipairs(row_plan.row) do
    point.put = point.t1
  end
end

-- the edges of the whole, or nil when it is no bigger than the regions of now
local function bigger_edges(doc, whole, edges)
  if not whole or not (doc.cut[1] or doc.cut[2]) then
    return nil
  end
  for i, time in ipairs(whole) do
    if abs(time - edges[i]) > NEAR then
      return whole
    end
  end
end

-- ---------------- The plan ----------------
-- fills in what others read of a point and of the plan
local function sum_up(doc, row_plan, nearest, usual_offset)
  local points, edges, lead = row_plan.points, row_plan.edges, doc.order[1]
  local from, to = { [0] = edges[1] }, { [0] = edges[2] }
  for i, point in ipairs(points) do
    point.n = i
  end
  local moved, counted, before, after = 0, 0, 0, 0
  for i, point in ipairs(points) do
    local t0, t1 = point.t0, point.put
    local line, goal = point.grid, point.goal
    if point.rank == RANK.HAND then
      local number
      line, number = nearest(t1)
      goal = line
      if usual_offset then
        goal = line + usual_offset({ step = grid.step_of(number), t0 = t1 }) / 1000
      end
    end
    point.t1 = t1
    point.left = (t1 - goal) * 1000
    point.left_line = (t1 - line) * 1000
    point.with = point.leader and point.leader.n or false
    point.key = floor(members.source_at(lead, t0) * 10000 + 0.5)
    if not point.second or point.rank == RANK.HAND then
      counted, before, after = counted + 1, before + abs(point.off), after + abs(point.left)
    end
    if abs(t1 - t0) > SAME then
      moved = moved + 1
    end
    from[i], to[i] = t0, t1
  end
  from[#points + 1], to[#points + 1] = edges[3], edges[4]
  row_plan.from, row_plan.to = from, to
  counted = max(1, counted)
  row_plan.stats =
    { n = #points, before = before / counted, after = after / counted, moved = moved }
end

local function is_anything_placed(doc)
  for _, entry in ipairs(doc.hand) do
    if entry.to and not entry.gone then
      return true
    end
  end
  return false
end

-- hits: of all members, as F.hits gives them. placing: a point is about to be placed by hand
function plan.make(doc, hits, placing)
  local set = doc.set
  local bent = set.on and (set.quantize or placing or is_anything_placed(doc))
  -- not bent: the base sounds, also at the edges
  local edges = { doc.pos, doc.pos, doc.stop, doc.stop }
  local cut1, cut2, rules = false, false, STILL
  if bent then
    edges = { table.unpack(doc.edges) }
    cut1, cut2, rules = doc.cut[1], doc.cut[2], doc
  end
  local heard, whole
  hits, heard, whole = known_hits(doc, hits)
  whole = bent and bigger_edges(doc, whole, edges)

  local points
  if whole then
    points = points_of(doc, hits, whole[1] + TWIN, whole[3] - TWIN)
  else
    points =
      points_of(doc, hits, edges[1] + (cut1 and CLOSE or TWIN), edges[3] - (cut2 and CLOSE or TWIN))
  end
  local nearest, usual_offset = grid.nearest(set), nil
  local quantize = set.on and set.quantize
  find_lines(points, nearest)
  if quantize and set.feel then
    usual_offset = fit.usual_offsets(points)
    keep_feel(points, usual_offset)
  end
  make_wishes(doc, points, quantize)

  local inside, bigger, part_of = points, nil, nil
  if whole then
    bigger, part_of = plan_of_whole(doc, points, whole, edges)
    inside = points_between(points, edges, cut1, cut2)
  end
  local new = new_plan(rules, inside, edges, cut1, cut2)
  if bigger then
    cut_out(new, bigger)
  else
    finish(new, rules)
  end
  new.points, new.all = inside, points
  new.bent = bent
  new.hits, new.heard = hits, heard
  new.part = part_of -- must be remembered, or the same plan could not be made again
  sum_up(doc, new, nearest, usual_offset)
  return new
end

-- ---------------- Times through a plan ----------------
-- from one row of times (0 to count) to the other one, outside of them at the same speed
local function through(from, to, count, time)
  if time <= from[0] then
    return to[0] + time - from[0]
  elseif time >= from[count] then
    return to[count] + time - from[count]
  end
  local low, high = 0, count - 1
  while low < high do
    local middle = (low + high + 1) // 2
    if from[middle] <= time then
      low = middle
    else
      high = middle - 1
    end
  end
  if time == from[low] then
    return to[low]
  end
  return to[low] + (time - from[low]) * (to[low + 1] - to[low]) / (from[low + 1] - from[low])
end

-- a time in the base -> in the plan
function plan.forth(row_plan, t0)
  return through(row_plan.base_times, row_plan.plan_times, #row_plan.base_times, t0)
end

-- and back
function plan.back(row_plan, t1)
  return through(row_plan.plan_times, row_plan.base_times, #row_plan.base_times, t1)
end

-- how many times its length the piece behind point i gets. 0: the one behind the first edge
function plan.ratio(row_plan, i)
  local from, to = row_plan.from, row_plan.to
  return (to[i + 1] - to[i]) / (from[i + 1] - from[i])
end

-- Would the attack at the end of piece i be heard twice (see HEARD_TWICE)? Only in regions that have
-- another speed or got another tempo later: the whole stretching counts, that of the speed too
function plan.is_heard_twice(doc, row_plan, i)
  if doc.set.sound ~= "precise" and doc.set.sound ~= "tonal" then
    return false
  end
  local ratio, slowest = plan.ratio(row_plan, i), doc.lead.rate
  for _, member in ipairs(doc.members) do
    slowest = min(slowest, member.rate)
  end
  -- up to 1.9 times the attack is protected where there is something to protect
  return ratio / slowest > 2.1 and (doc.behind == 0 or ratio < 1.9)
end

return plan
