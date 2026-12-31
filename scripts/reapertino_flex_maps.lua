-- How stretch markers bend time: from a place in the region to the place in the source and back.
-- A part of the Flex engine (reapertino_flex_engine.lua), used by its other parts as well.
--
-- A map is a list of markers in order. Each marker is {place, source, slope}:
--   place   seconds from the beginning of the region times the play rate of the take, as REAPER
--           counts it
--   source  seconds in the source, where this place takes its sound from
--   slope   how the piece from this marker to the next one is bent, 0 = evenly
-- Outside of the outermost markers the sound runs at 1:1. When a map has no markers at all, `offset`
-- is the source at the place 0.
--
-- In the project these are normal stretch markers of REAPER; docs/development/flex.md says what was
-- measured about them.
local r = reaper
local maps = {}
local floor, max, min, abs, sqrt = math.floor, math.max, math.min, math.abs, math.sqrt

local PLACE <const> = 1
local SOURCE <const> = 2
local SLOPE <const> = 3

-- places that differ by less are the same, a tenth of a sample
maps.SAME = 2e-6
-- the same, after REAPER has written and read it
maps.NEAR = maps.SAME * 4
local NEAR = maps.NEAR

-- ---------------- Places ----------------
-- The number of the last marker that is not behind a value; 0 = before the first one. field: PLACE
-- or SOURCE, what the value is compared with
local function last_marker_before(map, value, field)
  local low, high = 0, #map
  while low < high do
    local middle = (low + high + 1) // 2
    if map[middle][field] <= value then
      low = middle
    else
      high = middle - 1
    end
  end
  return low
end

-- the number of the marker that begins the piece with this place, 0 = before the first marker
function maps.piece_at(map, place)
  return last_marker_before(map, place, PLACE)
end

-- a slope of 1 or more would stop the sound
local function safe_slope(slope)
  return max(-0.9999, min(0.9999, slope or 0))
end

function maps.source_at(map, offset, place)
  if #map == 0 then
    return offset + place
  end
  local i = last_marker_before(map, place, PLACE)
  if i == 0 then
    return map[1][SOURCE] + place - map[1][PLACE]
  end
  local a, b = map[i], map[i + 1]
  if not b then
    return a[SOURCE] + place - a[PLACE]
  end
  local x, slope = (place - a[PLACE]) / (b[PLACE] - a[PLACE]), safe_slope(a[SLOPE])
  return a[SOURCE] + (b[SOURCE] - a[SOURCE]) * x * (1 - slope + slope * x)
end
local source_at = maps.source_at

function maps.place_of(map, offset, source)
  if #map == 0 then
    return source - offset
  end
  local i = last_marker_before(map, source, SOURCE)
  if i == 0 then
    return map[1][PLACE] + source - map[1][SOURCE]
  end
  local a, b = map[i], map[i + 1]
  if not b then
    return a[PLACE] + source - a[SOURCE]
  end
  local y, slope = (source - a[SOURCE]) / (b[SOURCE] - a[SOURCE]), safe_slope(a[SLOPE])
  return a[PLACE]
    + (b[PLACE] - a[PLACE]) * 2 * y / (1 - slope + sqrt((1 - slope) ^ 2 + 4 * slope * y))
end

-- a part of a bent piece is a bent piece again: the slope of the part between two places
function maps.slope_of(map, place1, place2)
  local i = last_marker_before(map, (place1 + place2) / 2, PLACE)
  local a, b = map[i], map[i + 1]
  if not a or not b or a[SLOPE] == 0 then
    return 0
  end
  if abs(place1 - a[PLACE]) < 1e-9 and abs(place2 - b[PLACE]) < 1e-9 then
    return a[SLOPE]
  end
  local width, slope = b[PLACE] - a[PLACE], safe_slope(a[SLOPE])
  local x1 = max(0, min(1, (place1 - a[PLACE]) / width))
  local x2 = max(0, min(1, (place2 - a[PLACE]) / width))
  return slope * (x2 - x1) / (1 - slope + slope * (x1 + x2))
end

-- the same place in a loop, as near to 0 as possible
function maps.wrap(distance, loop_length)
  return distance - floor(distance / loop_length + 0.5) * loop_length
end

-- ---------------- Whole maps ----------------
function maps.copy(map)
  local new = {}
  for i, marker in ipairs(map) do
    new[i] = { marker[PLACE], marker[SOURCE], marker[SLOPE] }
  end
  return new
end

-- the same map in a region that is played `scale` times as long
function maps.scaled(map, scale)
  local new = maps.copy(map)
  for _, marker in ipairs(new) do
    marker[PLACE] = marker[PLACE] * scale
  end
  return new
end

-- Outside of its markers a region runs at its own speed. When the markers move apart with the
-- tempo, its edges `first` and `last` need one too, as REAPER gives them. Changes the map
function maps.add_edges(map, first, last)
  if #map > 0 and last > first then
    if map[1][PLACE] > first + 1e-6 then
      table.insert(map, 1, { first, source_at(map, 0, first), 0 })
    end
    if map[#map][PLACE] < last - 1e-6 then
      map[#map + 1] = { last, source_at(map, 0, last), 0 }
    end
  end
  return map
end

function maps.are_equal(a, b)
  if #a ~= #b then
    return false
  end
  for i, one in ipairs(a) do
    local other = b[i]
    if
      abs(one[PLACE] - other[PLACE]) > NEAR
      or abs(one[SOURCE] - other[SOURCE]) > NEAR
      or abs((one[SLOPE] or 0) - (other[SLOPE] or 0)) > 1e-5
    then
      return false
    end
  end
  return true
end

-- ---------------- The channels of a take ----------------
-- Which channels of its file a take plays, as a list of their numbers: with "Mono (left)", one of
-- two microphones in a stereo file. nil: all of them. An empty list: only channels that are not in
-- the file, so it is silent
function maps.channels_of(take)
  local FIRST_SINGLE, FIRST_PAIR = 3, 67 -- I_CHANMODE. Below: normal, turned round, or mixed
  local mode = floor(r.GetMediaItemTakeInfo_Value(take, "I_CHANMODE"))
  local source = r.GetMediaItemTake_Source(take)
  if mode < FIRST_SINGLE or not source then
    return nil
  end
  local wanted = { mode - FIRST_SINGLE + 1 }
  if mode >= FIRST_PAIR then
    wanted = { mode - FIRST_PAIR + 1, mode - FIRST_PAIR + 2 }
  end
  local count = r.GetMediaSourceNumChannels(source)
  if count == 1 and wanted[1] <= 2 then
    return nil -- a mono file is there on both sides
  end
  local channels = {}
  for _, channel in ipairs(wanted) do
    if channel <= count then
      channels[#channels + 1] = channel
    end
  end
  return #channels < count and channels or nil
end

-- the same as text, for names
function maps.channels_text(channels)
  return channels and "channels " .. table.concat(channels, "+") or ""
end

-- ---------------- The markers of a take ----------------
-- all of them, sorted. Second value: true when there was one that is no number: where a marker is
-- there twice, pulling out the edge of the region makes such a one
local function all_markers(take)
  local found, broken = {}, false
  for i = 0, r.GetTakeNumStretchMarkers(take) - 1 do
    local _, place, source = r.GetTakeStretchMarker(take, i)
    local slope = r.GetTakeStretchMarkerSlope(take, i)
    if place - place == 0 and source - source == 0 then
      found[#found + 1] = { place, source, slope == slope and slope or 0 }
    else
      broken = true
    end
  end
  table.sort(found, function(a, b)
    if a[PLACE] ~= b[PLACE] then
      return a[PLACE] < b[PLACE]
    end
    return a[SOURCE] < b[SOURCE]
  end)
  return found, broken
end

-- The markers of a take as a map, for a region that ends at the place `size`. REAPER itself leaves
-- the same marker twice at times: that is one here.
-- Second value: true when the markers play the sound backwards or not at all somewhere in the
-- region. Outside of it nobody hears that, such markers are left out. Third: true when there is a
-- marker that is no number
function maps.read_take(take, size)
  local found, broken = all_markers(take)
  local map, backwards = {}, false
  for _, marker in ipairs(found) do
    local last = map[#map]
    -- before the region only what fits to the first marker in it counts
    while
      last
      and marker[PLACE] - last[PLACE] >= 1e-6
      and marker[SOURCE] - last[SOURCE] < -1e-6
      and marker[PLACE] <= 0
    do
      map[#map] = nil
      last = map[#map]
    end
    if not last then
      map[1] = marker
    elseif marker[PLACE] - last[PLACE] < 1e-6 then
      if abs(marker[SOURCE] - last[SOURCE]) < 1e-5 then
        last[SLOPE] = marker[SLOPE]
      elseif last[PLACE] <= 0 then
        map[#map] = marker
      elseif last[PLACE] < size then
        backwards = true
      end
    elseif marker[SOURCE] - last[SOURCE] < -1e-6 then
      if last[PLACE] < size then
        backwards = true
      end
    else
      -- a sound that stands still goes on a tiny bit, or places could not be found again
      if marker[SOURCE] - last[SOURCE] < 1e-7 then
        marker[SOURCE] = last[SOURCE] + 1e-7
      end
      map[#map + 1] = marker
    end
  end
  return map, backwards, broken
end

return maps
