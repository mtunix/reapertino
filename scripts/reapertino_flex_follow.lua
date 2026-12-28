-- What happened to a flexed region since Flex wrote it? Takes what is remembered over to the region
-- as it is now. A part of the Flex engine (reapertino_flex_engine.lua); the words are explained in
-- docs/development/flex.md.
--
-- Not the markers are compared but what they do in the region: REAPER adds some that change
-- nothing, at an edge or where the tempo changes. Three things happen to markers without anybody
-- touching them:
--   all are shifted (the region was trimmed or split),
--   all are shifted and scaled (another tempo),
--   each stays on its beat (the tempo changes under the region).
-- Anything else was somebody else's work: then the markers of now are the new base.
--
-- `member` is a region as the engine loads it, `member.memory` what reapertino_flex_memory.lua read
-- from its text. "Then" is the moment when Flex wrote it. Places are places in the region (seconds
-- times play rate), then or now.
local r = reaper
local part = ... -- gives another part of the engine, see reapertino_flex_engine.lua
local maps = part("maps")
local follow = {}
local max, min, abs = math.max, math.min, math.abs
local source_at, place_of, piece_at = maps.source_at, maps.place_of, maps.piece_at
local SAME, NEAR = maps.SAME, maps.NEAR

local PLACE <const> = 1
local SOURCE <const> = 2
local SLOPE <const> = 3

-- is there a tempo marker right at this time?
local function is_tempo_marker(time)
  local i = r.FindTempoTimeSigMarker(0, time + 1e-6)
  return i >= 0 and abs(select(2, r.GetTempoTimeSigMarker(0, i)) - time) <= 1e-6
end

-- The tempo under a region now: a map from places to quarters, counted from its beginning. from,
-- to: places
function follow.beats_under(member, from, to)
  local pos, speed = member.pos, member.speed
  local first, last = pos + from / speed, pos + to / speed
  local times = { first }
  local tempo_marker = max(0, r.FindTempoTimeSigMarker(0, first))
  for i = tempo_marker, r.CountTempoTimeSigMarkers(0) - 1 do
    local _, time = r.GetTempoTimeSigMarker(0, i)
    if time >= last then
      break
    end
    if time > times[#times] + 1e-9 then
      times[#times + 1] = time
    end
  end
  times[#times + 1] = last

  local start = r.TimeMap2_timeToQN(0, pos)
  local function quarters(time)
    return r.TimeMap2_timeToQN(0, time) - start
  end
  local map = {}
  for i, time in ipairs(times) do
    local slope, next_time = 0, times[i + 1]
    if next_time then
      -- the quarters in the middle tell how much the tempo glides
      local q1, half, q2 = quarters(time), quarters((time + next_time) / 2), quarters(next_time)
      if q2 > q1 then
        slope = (0.5 - (half - q1) / (q2 - q1)) * 4
      end
      if abs(slope) < 1e-9 then
        slope = 0
      end
    end
    map[i] = { (time - pos) * speed, quarters(time), slope }
  end
  return map
end

-- ---------------- Ways from then to now ----------------
-- A way is {go, back, scale, shift}: go is a function from a place then to the place now, back the
-- other direction. scale and shift are there when that is all: now = then * scale + shift.
local function straight_way(scale, shift)
  return {
    go = function(place)
      return scale * place + shift
    end,
    back = function(place)
      return (place - shift) / scale
    end,
    scale = scale,
    shift = shift,
  }
end

-- A marker keeps its place in the source. Pairs {place then, place now} of all written ones that are
-- still there. Second value: how many of them bent something (only for markers with `bent`)
local function pair_markers(written, now)
  local couples, bent, k = {}, 0, 1
  for _, marker in ipairs(written) do
    while now[k] and now[k][SOURCE] < marker[SOURCE] - NEAR do
      k = k + 1
    end
    if now[k] and abs(now[k][SOURCE] - marker[SOURCE]) <= NEAR then
      couples[#couples + 1] = { marker[PLACE], now[k][PLACE] }
      k = k + 1
      if marker.bent then
        bent = bent + 1
      end
    end
  end
  return couples, bent
end

-- Flex wrote no markers: the start in the source tells how far the region was trimmed
local function way_without_markers(member)
  local then_ = member.memory
  if #member.now > 0 then
    return nil
  end
  local shift = then_.start - member.start
  -- In a loop it says only where in the loop. Trimmed at its place on the time line, or else the
  -- nearest one
  if member.loop and member.source_length > 0 then
    local trim = (then_.pos - member.pos) * member.speed
    if abs(maps.wrap(shift - trim, member.source_length)) < 1e-5 then
      shift = trim
    else
      shift = maps.wrap(shift, member.source_length)
    end
  end
  return {
    go = function(place)
      return place + shift
    end,
    back = function(place)
      return place - shift
    end,
    scale = 1,
    shift = shift,
  }
end

-- Where the tempo changes between two of our markers REAPER adds one of its own. When there was a
-- change already, it divides by the quarters, though it had played on evenly. Is this marker one of
-- those? then_place: where it would have been
local function added_at_tempo_change(member, marker, then_place, tolerance)
  if not is_tempo_marker(member.pos + marker[PLACE] / member.speed) then
    return false
  end
  local written, beats = member.memory.written, member.memory.beats
  local i = piece_at(written, then_place)
  local a, b = written[i], written[i + 1]
  if not a or not b then
    return false
  end
  local beat_a, beat_b = source_at(beats, 0, a[PLACE]), source_at(beats, 0, b[PLACE])
  local even_place = a[PLACE]
    + (b[PLACE] - a[PLACE]) * (source_at(beats, 0, then_place) - beat_a) / (beat_b - beat_a)
  return abs(source_at(written, 0, even_place) - marker[SOURCE]) <= tolerance
end

-- Pulled out beyond our outermost markers there is new sound. After another tempo it runs at its own
-- speed there, or REAPER puts a marker at the new edge and goes on as steep as in the last piece:
-- that is no change of ours. Gives a function that tells for a place now whether that is so there
local function new_sound_test(member, way, allowed)
  local written, now = member.memory.written, member.now
  local count, size = #written, member.len * member.speed
  local first, last = way.go(written[1][PLACE]), way.go(written[count][PLACE])
  local moved_apart = abs(way.go(1) - way.go(0) - 1) >= 1e-6
  return function(place)
    local edge, inner, edge_now
    if place > last + 1e-5 then
      edge, inner, edge_now = written[count], written[count - 1], last
    elseif place < first - 1e-5 then
      edge, inner, edge_now = written[1], written[2], first
    else
      return false
    end
    local inside = place > 1e-5 and place < size - 1e-5
    if not allowed or count < 2 or inside or not moved_apart then
      return false
    end
    local distance = place - edge_now
    local as_steep = distance * (inner[SOURCE] - edge[SOURCE]) / (way.go(inner[PLACE]) - edge_now)
    local sound = source_at(now, 0, place) - edge[SOURCE]
    return abs(sound - distance) < 3e-5 or abs(sound - as_steep) < 3e-5
  end,
    first,
    last
end

-- Do the markers of now do what ours did, when the region went this way?
-- options.bends: also between the markers, and at the edges of the region. options.outside: sound
-- from outside of our markers may be there
local function fits(member, way, tolerance, options)
  local written, now = member.memory.written, member.now
  local size = member.len * member.speed
  local go, back = way.go, way.back
  local is_new, first, last = new_sound_test(member, way, options.outside)
  local function inside(place)
    return place >= -SAME and place <= size + SAME
  end
  local function same_as_then(place)
    return abs(source_at(written, 0, back(place)) - source_at(now, 0, place)) <= tolerance
  end

  for _, marker in ipairs(written) do
    local place = go(marker[PLACE])
    if inside(place) and abs(source_at(now, 0, place) - marker[SOURCE]) > tolerance then
      return false
    end
  end
  for i, marker in ipairs(now) do
    local place, next_marker = marker[PLACE], now[i + 1]
    if
      inside(place)
      and not is_new(place)
      and abs(source_at(written, 0, back(place)) - marker[SOURCE]) > tolerance
      and (options.bends or not added_at_tempo_change(member, marker, back(place), tolerance))
    then
      return false
    end
    if options.bends and next_marker and next_marker[PLACE] > 0 and place < size then
      local middle = (max(0, place) + min(size, next_marker[PLACE])) / 2
      if middle > first and middle < last and not same_as_then(middle) then
        return false
      end
    end
  end
  if options.bends then
    return (is_new(0) or same_as_then(0)) and (is_new(size) or same_as_then(size))
  end
  return true
end

-- each marker on its beat, or nil. couple: a marker, then and now
local function way_by_beat(member, couple, outside)
  local beats = member.memory.beats
  if #beats <= 1 then
    return nil
  end
  local pos, speed = member.pos, member.speed
  local start = r.TimeMap2_timeToQN(0, pos + couple[2] / speed) - source_at(beats, 0, couple[1])
  local way = {
    go = function(place)
      return (r.TimeMap2_QNToTime(0, start + source_at(beats, 0, place)) - pos) * speed
    end,
    back = function(place)
      return place_of(beats, 0, r.TimeMap2_timeToQN(0, pos + place / speed) - start)
    end,
  }
  if fits(member, way, 3e-5, { outside = outside }) then
    return way
  end
end

-- One marker alone that lies somewhere else: was the region trimmed, or the marker moved by hand?
-- Trimming changes the start as well
local function moved_by_hand(member, shift)
  local rest = member.memory.start - member.start - shift
  if member.loop and member.source_length > 0 then
    rest = maps.wrap(rest, member.source_length)
  end
  return abs(rest) > 1e-5
end

-- by_beat: rather each on its beat than shifted. outside: see `fits`
local function find_way(member, by_beat, outside)
  local then_ = member.memory
  if #then_.written == 0 then
    return way_without_markers(member)
  end
  local couples = pair_markers(then_.written, member.now)
  if #couples == 0 then
    return nil
  end
  local function straight(scale, shift)
    local way = straight_way(scale, shift)
    if fits(member, way, NEAR, { bends = true, outside = outside }) then
      return way
    end
  end

  -- the marker nearest to the middle of the region
  local size = member.len * member.speed
  local middle = couples[1]
  for _, couple in ipairs(couples) do
    if abs(couple[2] - size / 2) < abs(middle[2] - size / 2) then
      middle = couple
    end
  end
  local shift = middle[2] - middle[1]
  if #then_.written == 1 and abs(shift) > SAME and moved_by_hand(member, shift) then
    return nil
  end
  -- REAPER and the text round a little: that must not add up
  if abs(shift) < 1e-7 then
    shift = 0
  end
  local shifted = straight(1, shift)
  if #couples < 2 then
    return shifted
  end
  if shifted and not by_beat then
    return shifted
  end

  local on_beat = way_by_beat(member, middle, outside)
  if by_beat and (on_beat or shifted) then
    return on_beat or shifted
  end
  local first, last = couples[1], couples[#couples]
  local scale = 0
  if last[1] - first[1] > 1e-6 then
    scale = (last[2] - first[2]) / (last[1] - first[1])
  end
  if scale > 1e-3 and (on_beat or #couples > 2 or abs(size - scale * then_.len) < 1e-4) then
    local scaled = straight(scale, first[2] - scale * first[1])
    if scaled then
      return scaled
    end
  end
  return on_beat
end

-- only when nothing else fits, sound from outside may be there
local function find_any_way(member, by_beat)
  local way = find_way(member, by_beat, false)
  if way or #member.memory.written == 0 then
    return way
  end
  return find_way(member, by_beat, true)
end

-- Somebody changed some of the markers: what most of them did, as scale and shift. Third value: how
-- many of those that bent something are still there. written: with `bent`. straight: the region was
-- not reversed, so without any marker the start tells the shift
local function guess(member, written, straight)
  local couples, bent = pair_markers(written, member.now)
  if #couples == 0 then
    return 1, straight and member.memory.start - member.start or 0, 0
  end
  local function middle(list)
    table.sort(list)
    return list[(#list + 1) // 2]
  end
  local scales, shifts = {}, {}
  for i = 2, #couples do
    local a, b = couples[i - 1], couples[i]
    if b[1] - a[1] > 1e-6 then
      scales[#scales + 1] = (b[2] - a[2]) / (b[1] - a[1])
    end
  end
  local scale = #scales > 0 and middle(scales) or 1
  if scale < 1e-3 or abs(scale - 1) < 1e-4 then
    scale = 1
  end
  for i, couple in ipairs(couples) do
    shifts[i] = couple[2] - scale * couple[1]
  end
  return scale, middle(shifts), bent
end

-- ---------------- The region before Flex ----------------
-- It is {map, off, speed}: its markers; without any, the source at the place 0 and how much of it
-- goes by for each place (1, or less after REAPER put a tempo change into markers of ours).
-- before_flex: when it is known already, else the base is how it was
function follow.original(base, off, scale, before_flex)
  return before_flex or { map = maps.scaled(base, scale), off = off, speed = 1 / scale }
end
local original = follow.original

-- changes it to a region whose places are scaled and shifted
function follow.move_original(before, scale, shift)
  for _, marker in ipairs(before.map) do
    marker[PLACE] = marker[PLACE] * scale + shift
  end
  before.speed = before.speed / scale
  before.off = before.off - before.speed * shift
  return before
end

local function copy_original(before)
  return before and { map = maps.copy(before.map), off = before.off, speed = before.speed }
end

-- did the markers that were written bend anything?
local function was_bent(then_)
  for _, marker in ipairs(then_.written) do
    local without_us = source_at(then_.base, then_.off, marker[PLACE] / then_.scale)
    if abs(without_us - marker[SOURCE]) > NEAR then
      return true
    end
  end
  return false
end

-- does the tempo change inside of the region as it is now?
local function tempo_changes_inside(member, size)
  local answer = false
  for i, marker in ipairs(follow.beats_under(member, 0, size)) do
    if i > 1 and marker[PLACE] > 1e-5 and marker[PLACE] < size - 1e-5 then
      answer = true
    end
  end
  return answer
end

-- The marker that REAPER put at the new end when the region was trimmed before the tempo changed, or
-- nil. Not one at a tempo change, and none of ours
local function marker_at_new_end(member, size)
  local now, written = member.now, member.memory.written
  local function is_ours(marker)
    for _, other in ipairs(written) do
      if abs(other[SOURCE] - marker[SOURCE]) < NEAR then
        return true
      end
    end
    return false
  end
  for i = #now, 1, -1 do
    local marker = now[i]
    if marker[PLACE] < size - 1e-5 then
      return nil
    end
    local at_end = marker[PLACE] < size + 1e-5
    if at_end then
      return marker
    end
    if not is_ours(marker) and not is_tempo_marker(member.pos + marker[PLACE] / member.speed) then
      return marker
    end
  end
end

-- A tempo change inside of a region without markers: REAPER gives all of it one speed, from the
-- edges that it had then. So Remove Flex must know them. They are ours when it was trimmed or split
-- only after that. Was it trimmed before, REAPER has put a marker of its own at the new end. At a
-- new beginning there is none: that one goes with the end, or else it was before.
-- Gives {first, last: the places now, first_then, last_then: those in the region as it was written,
-- trimmed_before: whether it surely was}
local function edges_at_tempo_change(member, way)
  local then_, now = member.memory, member.now
  local written, size = then_.written, member.len * member.speed
  local count = #written
  local function place_now(marker)
    for _, other in ipairs(now) do
      if abs(other[SOURCE] - marker[SOURCE]) < NEAR then
        return other[PLACE]
      end
    end
    return way.go(marker[PLACE])
  end
  local old_first, old_last = way.go(0), way.go(then_.len)
  if count > 1 then
    if abs(written[1][PLACE]) < SAME then
      old_first = place_now(written[1])
    end
    if abs(written[count][PLACE] - then_.len) < SAME then
      old_last = place_now(written[count])
    end
  end

  local edges = {
    first = 0,
    last = size,
    first_then = way.back(0),
    last_then = way.back(size),
    trimmed_before = false,
  }
  -- only where the tempo changes inside of what is left of it, a missing marker says something
  if old_last - size > 1e-5 and tempo_changes_inside(member, size) then
    local marker = marker_at_new_end(member, size)
    if marker then
      edges.last, edges.last_then = marker[PLACE], place_of(written, 0, marker[SOURCE])
      edges.trimmed_before = true
    else
      edges.first, edges.first_then = old_first, 0
      edges.last, edges.last_then = old_last, then_.len
    end
  end
  return edges
end

-- ---------------- Taking over ----------------
-- These set in the member:
--   base, off, scale, rate   the base for the region as it is now. rate: play rate of the base
--   place_now(place)         from a remembered place to the one now
--   base_place_now(place)    the same for a place in the base
--   before_flex              see "The region before Flex"
--   beat_ratio               quarters of the same sound now, divided by those of then
--   on_beat                  true: the tempo changed inside, everything went with its beat

-- The region was only shifted or scaled
local function take_over_straight(member, way)
  local then_ = member.memory
  local scale, shift = way.scale, way.shift
  member.scale = scale * then_.scale
  local base_shift = shift / member.scale
  member.rate = member.speed / member.scale
  member.base = maps.copy(then_.base)
  for _, marker in ipairs(member.base) do
    marker[PLACE] = marker[PLACE] + base_shift
  end
  -- the edges it had when the tempo changed: ours, or if it was trimmed before, where REAPER added
  -- markers
  if abs(scale - 1) > 1e-6 then
    local first, last = shift, scale * then_.len + shift
    local written, k = then_.written, 1
    for _, marker in ipairs(member.now) do
      while written[k] and written[k][SOURCE] < marker[SOURCE] - NEAR do
        k = k + 1
      end
      if not written[k] or written[k][SOURCE] > marker[SOURCE] + NEAR then
        if marker[PLACE] < member.len * member.speed / 2 then
          first = marker[PLACE]
        else
          last = marker[PLACE]
        end
      end
    end
    maps.add_edges(member.base, first / member.scale, last / member.scale)
    if member.before_flex then
      maps.add_edges(member.before_flex.map, (first - shift) / scale, (last - shift) / scale)
    end
  end
  member.off = then_.off - base_shift
  if member.before_flex then
    follow.move_original(member.before_flex, scale, shift)
  end
  member.place_now = function(place)
    return place + base_shift
  end
  member.base_place_now = member.place_now

  -- Another tempo, but the markers did not go along (or another speed): the same place of the sound
  -- is another number of quarters. Measured over 10 ms, then and now
  local start = way.back(0)
  local beats_then = 0
  if #then_.beats > 1 then
    beats_then = source_at(then_.beats, 0, start + 0.01) - source_at(then_.beats, 0, start)
  end
  local beats_now = r.TimeMap2_timeToQN(0, member.pos + 0.01 / member.speed)
    - r.TimeMap2_timeToQN(0, member.pos)
  if beats_then > 0 then
    local ratio = scale * beats_now / beats_then
    if abs(ratio - 1) > 1e-3 then
      member.beat_ratio = ratio
    end
  end
end

-- With auto-stretch REAPER bends a region at each tempo change itself, between two markers of ours
-- in proportion. Adds these places to `list` (see base_by_beat), gives them as places then
local function add_tempo_changes(member, way, add, base_place)
  local then_ = member.memory
  local size, changes = member.len * member.speed, {}
  if r.GetMediaItemInfo_Value(member.it, "C_AUTOSTRETCH") ~= 1 then
    return changes
  end
  for i, beat in ipairs(follow.beats_under(member, 0, size)) do
    local place = beat[PLACE]
    if i > 1 and place < size then
      local then_place = way.back(place)
      local source = source_at(member.now, 0, place)
      local k = piece_at(then_.written, then_place)
      local a, b = then_.written[k], then_.written[k + 1]
      changes[#changes + 1] = then_place
      if a and b then
        local now_a, now_b = way.go(a[PLACE]), way.go(b[PLACE])
        local base_a = way.go(base_place(a[SOURCE]))
        local base_b = way.go(base_place(b[SOURCE]))
        local new_place = base_a + (base_b - base_a) * (place - now_a) / (now_b - now_a)
        add(base_place(source), new_place, source)
      else
        add(base_place(source))
      end
    end
  end
  return changes
end

-- the base goes through the new tempo, bent where our markers are. Second value: see
-- add_tempo_changes
local function base_by_beat(member, way)
  local then_ = member.memory
  -- place then -> source, and back, without us
  local function base_source(place)
    return source_at(then_.base, then_.off, place / then_.scale)
  end
  local function base_place(source)
    return place_of(then_.base, then_.off, source) * then_.scale
  end
  -- {place now, source, slope, place then}
  local THEN <const> = 4
  local found = {}
  local function add(then_place, place, source)
    found[#found + 1] =
      { place or way.go(then_place), source or base_source(then_place), 0, then_place }
  end
  for _, marker in ipairs(then_.written) do
    add(base_place(marker[SOURCE]))
  end
  for _, marker in ipairs(then_.base) do
    add(marker[PLACE] * then_.scale)
  end
  local changes = add_tempo_changes(member, way, add, base_place)
  table.sort(found, function(a, b)
    return a[PLACE] < b[PLACE]
  end)

  local distinct = {}
  for _, marker in ipairs(found) do
    local last = distinct[#distinct]
    if not last or marker[PLACE] - last[PLACE] > 1e-5 and marker[SOURCE] - last[SOURCE] > 1e-5 then
      distinct[#distinct + 1] = marker
    end
  end
  for i, marker in ipairs(distinct) do
    local next_marker = distinct[i + 1]
    if next_marker then
      marker[SLOPE] =
        maps.slope_of(then_.base, marker[THEN] / then_.scale, next_marker[THEN] / then_.scale)
    end
  end
  -- not more bends than there are: one on the straight line between its neighbours is left out
  local base = {}
  for i, marker in ipairs(distinct) do
    local last, next_marker = base[#base], distinct[i + 1]
    local needed = true
    if last and next_marker and last[SLOPE] == 0 and marker[SLOPE] == 0 then
      local line = last[SOURCE]
        + (next_marker[SOURCE] - last[SOURCE])
          * (marker[PLACE] - last[PLACE])
          / (next_marker[PLACE] - last[PLACE])
      needed = not (abs(line - marker[SOURCE]) < 1e-7)
    end
    if needed then
      base[#base + 1] = { marker[PLACE], marker[SOURCE], marker[SLOPE] }
    end
  end
  return base, changes, base_source
end

-- the region before Flex with a marker at each tempo change (places then), as auto-stretch would
-- have made it. Gives its map
local function original_with_changes(before, way, changes, size)
  local THEN <const> = 4
  local places = { way.back(0), table.unpack(changes) }
  places[#places + 1] = way.back(size)
  for _, marker in ipairs(before.map) do
    places[#places + 1] = marker[PLACE]
  end
  table.sort(places)
  local map = {}
  for _, place in ipairs(places) do
    local source
    if #before.map > 0 then
      source = source_at(before.map, 0, place)
    else
      source = before.off + before.speed * place
    end
    local last = map[#map]
    if not last or place - last[THEN] > 1e-5 then
      if last then
        last[SLOPE] = maps.slope_of(before.map, last[THEN], place)
      end
      map[#map + 1] = { way.go(place), source, 0, place }
    end
  end
  return maps.copy(map)
end

-- The tempo changed inside of the region, each marker went with its beat
local function take_over_by_beat(member, way)
  local then_ = member.memory
  local size = member.len * member.speed
  local base, changes, base_source = base_by_beat(member, way)

  local before = original(then_.base, then_.off, then_.scale, member.before_flex)
  if #before.map > 0 then
    local edges = edges_at_tempo_change(member, way)
    if edges.trimmed_before then
      maps.add_edges(before.map, edges.first_then, edges.last_then)
    else
      maps.add_edges(before.map, 0, then_.len)
    end
  end
  if #changes > 0 then
    before.map = original_with_changes(before, way, changes, size)
  elseif #before.map > 0 then
    for _, marker in ipairs(before.map) do
      marker[PLACE] = way.go(marker[PLACE])
    end
  else
    -- one speed for all of it
    local edges = edges_at_tempo_change(member, way)
    if edges.last - edges.first > 1e-4 then
      local source1 = before.off + before.speed * edges.first_then
      local source2 = before.off + before.speed * edges.last_then
      before.speed = (source2 - source1) / (edges.last - edges.first)
      before.off = source1 - before.speed * edges.first
    end
  end

  member.before_flex = before
  member.base, member.off, member.scale, member.rate = base, 0, 1, member.speed
  member.on_beat = true
  member.place_now = function(place)
    return way.go(place * then_.scale)
  end
  member.base_place_now = function(place)
    return place_of(base, 0, base_source(place * then_.scale))
  end
end

-- There was nothing of ours in the region: whatever stands there now is how it is without Flex
local function start_from_now(member, scale, shift)
  local then_ = member.memory
  member.scale, member.rate = 1, member.speed
  member.base, member.off = maps.copy(member.now), member.start
  member.nothing_of_ours = true
  member.place_now = function(place)
    return place * then_.scale * scale + shift
  end
  member.base_place_now = function(place)
    return place_of(member.base, member.off, source_at(then_.base, then_.off, place))
  end
end

-- the written markers of a region that is played backwards now. Second value: how many of them bend
-- something
local function reversed_markers(member, written)
  local length, reversed, bent = member.memory.len, {}, 0
  for i = #written, 1, -1 do
    local marker = written[i]
    reversed[#reversed + 1] = {
      length - marker[PLACE],
      member.source_length - marker[SOURCE],
      bent = marker.bent,
    }
    if marker.bent then
      bent = bent + 1
    end
  end
  return reversed, bent
end

local function reversed_original(member, before)
  local length, map = member.memory.len, {}
  for i = #before.map, 1, -1 do
    local marker, previous = before.map[i], before.map[i - 1]
    map[#map + 1] = {
      length - marker[PLACE],
      member.source_length - marker[SOURCE],
      previous and -(previous[SLOPE] or 0) or 0,
    }
  end
  return {
    map = map,
    off = member.source_length - (before.off + before.speed * length),
    speed = before.speed,
  }
end

-- Somebody else changed the markers. The original stays in the memory beside the new base, and
-- Remove Flex brings it back. Only when none of the markers of Flex is there any more, the region is
-- as somebody made it
local function take_over_foreign(member, written, scale, shift, bent)
  local then_ = member.memory
  local before = original(then_.base, then_.off, then_.scale, member.before_flex)
  if #member.now > 0 and member.source_length > 0 then
    local reversed, all_bent = reversed_markers(member, written)
    local scale2, shift2, bent2 = guess(member, reversed, false)
    if bent2 > bent and bent2 > all_bent / 2 then
      before = reversed_original(member, before)
      scale, shift, bent = scale2, shift2, bent2
    end
  end
  if abs(scale - 1) > 1e-6 then
    maps.add_edges(before.map, 0, then_.len)
  end
  member.before_flex = nil
  if bent > 0 then
    member.before_flex = follow.move_original(before, scale, shift)
  end
  member.all_gone = bent == 0
  -- about where it is now, F.sets asks
  member.place_now = function(place)
    return place * then_.scale * scale + shift
  end
  member.base_place_now = nil
end

-- Takes what is remembered over to the region as it is now, see "Taking over". by_beat: another
-- region of the set went by the beat, so this one too when that fits. False: somebody else changed
-- the markers
function follow.take_over(member, by_beat)
  local then_ = member.memory
  local way = find_any_way(member, by_beat)
  member.is_bent = was_bent(then_)
  member.beat_ratio = 1
  member.before_flex = copy_original(then_.before_flex)
  if way then
    if way.scale then
      take_over_straight(member, way)
    else
      take_over_by_beat(member, way)
    end
    return true
  end

  local written = {}
  for i, marker in ipairs(then_.written) do
    local without_us = source_at(then_.base, then_.off, marker[PLACE] / then_.scale)
    written[i] = { marker[PLACE], marker[SOURCE], bent = abs(without_us - marker[SOURCE]) > NEAR }
  end
  local scale, shift, bent = guess(member, written, true)
  if not member.is_bent and not then_.before_flex then
    start_from_now(member, scale, shift)
    return true
  end
  take_over_foreign(member, written, scale, shift, bent)
  return false
end

return follow
