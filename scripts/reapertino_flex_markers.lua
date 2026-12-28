-- The stretch markers that a plan needs in a region. A part of the Flex engine
-- (reapertino_flex_engine.lua).
--
-- The base of the region is sent through the plan. Also beyond its own edges a region gets the
-- markers of the whole set, as far as its file goes: when it is pulled out, what comes to light is
-- in phase already.
local part = ... -- gives another part of the engine, see reapertino_flex_engine.lua
local maps = part("maps")
local members = part("member")
local plans = part("plan")
local markers = {}
local max, min, abs, huge = math.max, math.min, math.abs, math.huge

local PLACE <const> = 1
local SOURCE <const> = 2
local SLOPE <const> = 3

-- seconds: a point that moves by less has not moved
local EVEN = 1e-7
-- markers closer than this are one
local ONE_MARKER = 5e-6

-- The points of the plan and the bends of the base, in order: {place = in the region now,
-- base_place, is_bend = it comes from the base}. Second value: true when the plan changes nothing in
-- this region
local function places_of_plan(member, plan)
  local base_times, plan_times, last = plan.base_times, plan.plan_times, #plan.base_times
  local first, final = member.pos, member.pos + member.len
  local places, is_quiet = {}, true
  local function add(t1, t0)
    places[#places + 1] =
      { place = (t1 - member.pos) * member.rate, base_place = (t0 - member.pos) * member.rate }
  end
  local function stays(i)
    return abs(plan_times[i] - base_times[i]) <= EVEN
  end
  -- nothing happens between i and i + 1
  local function is_plain(i)
    return i < 0 or i >= last or stays(i) and stays(i + 1)
  end

  -- so far there is sound in the file
  local sound_first, sound_final = -huge, huge
  if not member.loop then
    sound_first = members.time_of(member, 0) + plans.CLOSE
    sound_final = members.time_of(member, member.source_length) - plans.CLOSE
  end
  -- At its own speed a piece between two hits that stay is exact without a marker. At another speed
  -- REAPER plays up to 1 % beside the line between two markers: there every hit needs one
  local needs_all = abs(member.rate - 1) > 1e-9 or member.scale ~= 1
  for i = 0, last do
    local t0, t1 = base_times[i], plan_times[i]
    local is_inside = t1 > first and t1 < final
    local is_outside = t1 < first or t1 > final
    if is_inside or is_outside and t0 > sound_first and t0 < sound_final then
      local counts = not (stays(i) and is_plain(i - 1) and is_plain(i))
      if counts then
        is_quiet = false
      end
      -- the edges of the set always: REAPER bends all regions of it alike then
      local is_edge = i == 0 or i == last
      if counts or is_edge or needs_all and is_inside then
        add(t1, t0)
      end
    end
  end

  local first0, final0 = plans.back(plan, first), plans.back(plan, final)
  if is_quiet and abs(first0 - first) <= EVEN and abs(final0 - final) <= EVEN then
    return nil, true
  end
  add(first, first0)
  add(final, final0)
  local from, to = min(first0, base_times[0]), max(final0, base_times[last])
  for _, marker in ipairs(member.base) do
    local t0 = member.pos + marker[PLACE] / member.rate
    if t0 > from and t0 < to then
      places[#places + 1] = {
        place = (plans.forth(plan, t0) - member.pos) * member.rate,
        base_place = marker[PLACE],
        is_bend = true,
      }
    end
  end
  table.sort(places, function(a, b)
    if a.place ~= b.place then
      return a.place < b.place
    end
    return a.base_place < b.base_place
  end)
  return places, false
end

-- a bend of the base right on a point or an edge is the same marker
local function without_twins(places)
  local list = {}
  for _, one in ipairs(places) do
    local last = list[#list]
    if
      last
      and (one.place - last.place < ONE_MARKER or one.base_place - last.base_place < ONE_MARKER)
    then
      if last.is_bend and not one.is_bend then
        list[#list] = one
      end
    else
      list[#list + 1] = one
    end
  end
  return list
end

-- a map from the places, with the source and the slopes of the base
local function map_of(member, places)
  local map = {}
  for i, one in ipairs(places) do
    local next_one = places[i + 1]
    map[i] = {
      one.place,
      maps.source_at(member.base, member.off, one.base_place),
      next_one and maps.slope_of(member.base, one.base_place, next_one.base_place) or 0,
    }
  end
  return map
end

-- may the piece between two markers be stretched like this?
local function fits(marker, next_marker)
  local length = next_marker[PLACE] - marker[PLACE]
  local sound = next_marker[SOURCE] - marker[SOURCE]
  return length > 1e-4
    and sound > 0
    and length / sound <= plans.PULL
    and length / sound >= plans.SQUEEZE
end

-- Markers further out that are there now, heard only when somebody pulls the edge out again, stay as
-- they are, as long as they fit
local function with_outer_markers(map, now)
  local before, nearest = {}, map[1]
  for i = #now, 1, -1 do
    local marker = now[i]
    if marker[PLACE] < nearest[PLACE] - 1e-4 and fits(marker, nearest) then
      before[#before + 1] =
        { marker[PLACE], marker[SOURCE], maps.slope_of(now, marker[PLACE], nearest[PLACE]) }
      nearest = marker
    end
  end
  local all, last_place = {}, map[#map][PLACE]
  for i = #before, 1, -1 do
    all[#all + 1] = before[i]
  end
  for _, marker in ipairs(map) do
    all[#all + 1] = marker
  end
  for _, marker in ipairs(now) do
    local last = all[#all]
    if marker[PLACE] > last_place + 1e-4 and fits(last, marker) then
      last[SLOPE] = maps.slope_of(now, last[PLACE], marker[PLACE])
      all[#all + 1] = { marker[PLACE], marker[SOURCE], 0 }
    end
  end
  return all
end

-- is the middle one of three markers on the straight line between the others?
local function is_on_line(a, middle, b)
  if a[SLOPE] ~= 0 or middle[SLOPE] ~= 0 then
    return false
  end
  local difference = (middle[PLACE] - a[PLACE]) * (b[SOURCE] - a[SOURCE])
    - (middle[SOURCE] - a[SOURCE]) * (b[PLACE] - a[PLACE])
  return abs(difference) < 1e-7 * (b[PLACE] - a[PLACE])
end

-- takes away the marker at an edge that changes nothing, because one outside does its work
local function drop_idle_edge(map, edge)
  for i = 2, #map - 1 do
    if abs(map[i][PLACE] - edge) < 1e-9 and is_on_line(map[i - 1], map[i], map[i + 1]) then
      table.remove(map, i)
      return
    end
  end
end

-- The stretch markers of a member for this plan, a map. Second value: true when the base is all it
-- needs
function markers.of_plan(member, plan)
  local places, is_quiet = places_of_plan(member, plan)
  if is_quiet then
    return maps.scaled(member.base, member.scale), true
  end
  local now = {}
  for i, marker in ipairs(member.now) do
    now[i] = { marker[PLACE] / member.scale, marker[SOURCE], marker[SLOPE] }
  end
  local map = with_outer_markers(map_of(member, without_twins(places)), now)
  drop_idle_edge(map, 0)
  drop_idle_edge(map, member.len * member.rate)
  for _, marker in ipairs(map) do
    marker[PLACE] = marker[PLACE] * member.scale
  end
  return map, false
end

-- ---------------- Is it there already? ----------------
-- seconds: two samples. The sound may be beside its place by this
local HARDLY_ANY = 4e-5

-- places where two maps could differ: the edges, all markers and the middle between them
local function places_to_compare(map1, map2, size)
  local places = { 0, size }
  for _, map in ipairs({ map1, map2 }) do
    for i, marker in ipairs(map) do
      local next_marker = map[i + 1]
      places[#places + 1] = marker[PLACE]
      if next_marker then
        places[#places + 1] = (marker[PLACE] + next_marker[PLACE]) / 2
      end
    end
  end
  return places
end

-- Does the region sound already like it would with these markers, whatever markers it has? Only
-- inside of it. everywhere: also where it could be pulled out to
function markers.is_there(member, map, everywhere)
  if #map > 0 and maps.are_equal(map, member.now) then
    return true
  end
  local size = member.len * member.speed
  for _, place in ipairs(places_to_compare(map, member.now, size)) do
    if everywhere or place >= 0 and place <= size then
      local wanted
      if #map == 0 then
        wanted = member.off + place / member.scale
      else
        wanted = maps.source_at(map, 0, place)
      end
      local difference = wanted - maps.source_at(member.now, member.start, place)
      if member.loop then
        difference = maps.wrap(difference, member.source_length)
      end
      if abs(difference) > HARDLY_ANY then
        return false
      end
    end
  end
  return true
end

return markers
