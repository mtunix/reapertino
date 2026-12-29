-- What the user does by hand: move a point, set it free, add one, take one away. A part of the Flex
-- engine (reapertino_flex_engine.lua).
--
-- It is kept in doc.hand, and the next plan is made with it. An entry has
--
--   t      where the point is in the base
--   to     where it was put, nil: nowhere
--   own    true: a place that was added, there is no hit
--   gone   true: the hit there is not looked at any more
--
-- Both times are seconds from the beginning of the document (doc.pos).
local part = ... -- gives another part of the engine, see reapertino_flex_engine.lua
local plans = part("plan")
local hand = {}
local abs = math.abs
local GAP, HAND = plans.GAP, plans.HAND
-- seconds: a hit so near is the beginning of this note, the ear for hits knows it better
local SAME_NOTE = 0.07

local function delete_entry(doc, entry)
  for i, other in ipairs(doc.hand) do
    if other == entry then
      table.remove(doc.hand, i)
      return true
    end
  end
  return false
end

-- the entry of a point, a new one when there is none
local function entry_of(doc, point)
  if not point.entry then
    point.entry = { t = point.t0 - doc.pos }
    doc.hand[#doc.hand + 1] = point.entry
  end
  return point.entry
end

-- the point at the same place of the base in another plan
local function same_point(plan, point)
  local found
  for _, other in ipairs(plan.points) do
    if other.t0 == point.t0 then
      found = other
    end
  end
  return found
end

-- Puts point i at t1, or as near as its neighbours let it: they stay where they are. Gives the place
-- it got, or false
function hand.move(doc, plan, i, t1)
  local point = plan.points[i]
  if not point then
    return false
  end
  -- the first one that is placed: from now on the edges count as they are
  if not plan.bent then
    plan = plans.make(doc, plan.hits, true)
    point = same_point(plan, point)
    if not point then
      return false
    end
  end
  local number = point.row_number
  local place = plans.places_with(plan, number, t1)[number]
  local entry = entry_of(doc, point)
  entry.to = place - doc.pos
  entry.gone = nil
  return place
end

-- Forgets where the hand put it. A place that was added by hand stays a point, like a hit
function hand.free(doc, plan, i)
  local point = plan.points[i]
  local entry = point and point.entry
  if not entry or not entry.to then
    return false
  end
  entry.to = nil
  if not (entry.own and point.own) then
    delete_entry(doc, entry)
  end
  return true
end

local function is_hit_at(hits, time)
  for _, hit in ipairs(hits) do
    if abs(hit.t - time) < HAND then
      return true
    end
  end
  return false
end

-- A new point at t1 in the plan. False when there is one already, or an edge
function hand.add(doc, plan, t1)
  local t0 = plans.back(plan, t1)
  for i = 0, #plan.points + 1 do
    if abs(plan.from[i] - t0) < GAP or abs(plan.to[i] - t1) < GAP then
      return false
    end
  end
  if t1 < plan.edges[2] or t1 > plan.edges[4] then
    return false
  end
  for _, entry in ipairs(doc.hand) do
    local time = doc.pos + entry.t
    if entry.gone and abs(time - t0) < HAND then
      delete_entry(doc, entry)
      if is_hit_at(plan.hits, time) then
        return true -- this hit was taken away: it comes back
      end
      break
    end
  end
  doc.hand[#doc.hand + 1] = { t = t0 - doc.pos, to = t1 - doc.pos, own = true }
  return true
end

local function is_near_point(plan, time)
  for _, point in ipairs(plan.points) do
    if abs(point.t0 - time) < SAME_NOTE then
      return true
    end
  end
  return false
end

local function is_near_entry(doc, time)
  for _, entry in ipairs(doc.hand) do
    if abs(doc.pos + entry.t - time) < SAME_NOTE then
      return true
    end
  end
  return false
end

-- Places where the singer goes to another note, project times in the base. They become points like
-- hits: Quantize moves them. Not where there is a hit already, or where one was taken away. Gives how
-- many there are now
function hand.mark(doc, plan, times)
  local count = 0
  for _, time in ipairs(times) do
    local is_inside = time > doc.pos + SAME_NOTE and time < doc.stop - SAME_NOTE
    if is_inside and not is_near_point(plan, time) and not is_near_entry(doc, time) then
      doc.hand[#doc.hand + 1] = { t = time - doc.pos, own = true }
      count = count + 1
    end
  end
  return count
end

-- Takes a point away: a hit is not looked at any more, a place added by hand is gone
function hand.remove(doc, plan, i)
  local point = plan.points[i]
  if not point then
    return false
  end
  if point.own then
    return delete_entry(doc, point.entry)
  end
  local entry = entry_of(doc, point)
  entry.gone, entry.to, entry.own = true, nil, nil
  return true
end

return hand
