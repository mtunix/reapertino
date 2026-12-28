-- Markers and arrangement markers (REAPER's regions) as lines of the marker list, and their
-- changes. A part of reapertino_list_data.lua.
--
-- Changes take a list of rows, the first is the one under the mouse, and return true, or false and
-- perhaps a sentence why not. distance and how: see reapertino_list_data_regions.lua.
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
local Places = dofile(HERE .. "reapertino_list_data_places.lua")
local floor, max, min, abs = math.floor, math.max, math.min, math.abs
local Markers = {}

local ACTION_LOCKING_ON = 1135 -- the switch for all locks
local ACTION_LOCK_REGIONS = 40588
local ACTION_LOCK_MARKERS = 40591

local SHORTEST = 1 / 960 -- one tick, in quarter notes
-- places closer together than this are the same, in quarter notes
local SAME_PLACE = 1e-7

-- ---------------- One marker ----------------

local function find_marker(guid)
  return r.GetRegionOrMarker(0, -1, guid)
end

local function get_value(marker, name)
  return r.GetRegionOrMarkerInfo_Value(0, marker, name)
end

local function set_value(marker, name, value)
  r.SetRegionOrMarkerInfo_Value(0, marker, name, value)
end

local function get_text(marker, name)
  return select(2, r.GetSetRegionOrMarkerInfo_String(0, marker, name, "", false))
end

local function set_text(marker, name, text)
  r.GetSetRegionOrMarkerInfo_String(0, marker, name, text, true)
end

-- finish: nil for a marker without an end
local function set_place(marker, start, finish)
  if not finish then
    set_value(marker, "D_STARTPOS", start)
  elseif start > get_value(marker, "D_STARTPOS") then
    -- the end first on the way to the right: REAPER swaps start and end when they cross
    set_value(marker, "D_ENDPOS", finish)
    set_value(marker, "D_STARTPOS", start)
  else
    set_value(marker, "D_STARTPOS", start)
    set_value(marker, "D_ENDPOS", finish)
  end
end

-- ---------------- Reading ----------------

local function by_place(a, b)
  if a.microseconds ~= b.microseconds then
    return a.microseconds < b.microseconds
  end
  if a.area ~= b.area then
    return a.area
  end
  return a.index < b.index
end

local function read_row(index)
  local marker = r.GetRegionOrMarker(0, index, "")
  local is_area = get_value(marker, "B_ISREGION") == 1
  local start, finish = get_value(marker, "D_STARTPOS"), get_value(marker, "D_ENDPOS")
  return {
    id = get_text(marker, "GUID"),
    area = is_area,
    position = start,
    end_position = is_area and finish,
    q = Places.qn(start),
    e = is_area and Places.qn(finish),
    name = get_text(marker, "P_NAME"),
    number = floor(get_value(marker, "I_NUMBER")),
    color = floor(get_value(marker, "I_DISPLAYEDCOLOR")),
    own = get_value(marker, "I_CUSTOMCOLOR") ~= 0,
    selected = get_value(marker, "B_UISEL") == 1,
    index = index,
    microseconds = floor(start * 1e6 + 0.5),
  }
end

-- The rows: id, area (true for an arrangement marker), position and end_position (seconds, the end
-- only for an area), q and e (start and end in quarter notes), name, number, color, own (true when
-- the colour is not that of the theme), selected (in the ruler). A marker reaches to the next one,
-- the last one has no e.
function Markers.markers()
  local rows = {}
  for i = 0, r.GetNumRegionsOrMarkers(0) - 1 do
    rows[#rows + 1] = read_row(i)
  end
  table.sort(rows, by_place)
  local next_q
  for i = #rows, 1, -1 do
    local row = rows[i]
    if not row.area then
      row.e = next_q
      next_q = row.q
    end
  end
  return rows
end

-- ---------------- Locks ----------------
-- These functions return the sentence why markers cannot be changed, nil when they can.

local function is_on(action)
  return r.GetToggleCommandState(action) == 1
end

local function lock_message(is_area)
  local lock = is_area and ACTION_LOCK_REGIONS or ACTION_LOCK_MARKERS
  if is_on(ACTION_LOCKING_ON) and is_on(lock) then
    return (is_area and "Arrangement markers" or "Markers")
      .. " are locked in REAPER's lock settings."
  end
end

local function lock_message_for(rows)
  for _, row in ipairs(rows) do
    local obstacle = lock_message(row.area)
    if obstacle then
      return obstacle
    end
  end
end

-- ---------------- Changes ----------------

function Markers.move_markers(rows, distance, how)
  local obstacle = lock_message_for(rows)
  if obstacle then
    return false, obstacle
  end
  if not how then
    for _, row in ipairs(rows) do
      distance = max(distance, -row.q)
    end
  end
  local changed = false
  for _, row in ipairs(rows) do
    local from = how == "same" and rows[1].q or row.q
    local q = max(0, from + distance)
    if abs(q - row.q) > SAME_PLACE then
      changed = true
      local finish = row.area and Places.time(q + row.e - row.q)
      set_place(find_marker(row.id), Places.time(q), finish)
    end
  end
  return changed
end

-- Only arrangement markers have a length of their own.
function Markers.size_markers(rows, distance, how)
  local areas = {}
  for _, row in ipairs(rows) do
    if row.area then
      areas[#areas + 1] = row
    end
  end
  if #areas == 0 then
    return false
  end
  local obstacle = lock_message_for(areas)
  if obstacle then
    return false, obstacle
  end
  local function length_of(row)
    return row.e - row.q
  end
  if not how then
    for _, row in ipairs(areas) do
      distance = max(distance, min(0, SHORTEST - length_of(row)))
    end
  end
  local changed = false
  for _, row in ipairs(areas) do
    local from = length_of(how == "same" and areas[1] or row)
    local length = max(SHORTEST, from + distance)
    if abs(length - length_of(row)) > SAME_PLACE then
      changed = true
      set_value(find_marker(row.id), "D_ENDPOS", Places.time(row.q + length))
    end
  end
  return changed
end

function Markers.name_marker(row, name)
  if name == row.name then
    return false
  end
  set_text(find_marker(row.id), "P_NAME", name)
  return true
end

-- color: as REAPER keeps it, 0 for the colour of the theme
function Markers.color_markers(rows, color)
  local changed = false
  for _, row in ipairs(rows) do
    local marker = find_marker(row.id)
    if get_value(marker, "I_CUSTOMCOLOR") ~= color then
      set_value(marker, "I_CUSTOMCOLOR", color)
      changed = true
    end
  end
  return changed
end

function Markers.delete_markers(rows)
  local obstacle = lock_message_for(rows)
  if obstacle then
    return false, obstacle
  end
  for _, row in ipairs(rows) do
    local marker = find_marker(row.id)
    if marker then
      r.DeleteProjectMarkerByIndex(0, floor(get_value(marker, "I_INDEX")))
    end
  end
  return #rows > 0
end

-- end_q: makes an arrangement marker up to there. Returns the id of the new marker, or false and
-- perhaps a sentence why not.
function Markers.new_marker(q, end_q)
  local is_area = end_q ~= nil
  local known = {}
  for _, row in ipairs(Markers.markers()) do
    known[row.id] = true
    if not is_area and not row.area and abs(row.q - q) < SHORTEST / 2 then
      return false, "There is already a marker here."
    end
  end
  local obstacle = lock_message(is_area)
  if obstacle then
    return false, obstacle
  end
  local finish = is_area and Places.time(end_q) or 0
  r.AddProjectMarker2(0, is_area, Places.time(q), finish, "", -1, 0)
  for _, row in ipairs(Markers.markers()) do
    if not known[row.id] then
      return row.id
    end
  end
  return false
end

return Markers
