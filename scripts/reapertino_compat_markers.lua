-- The functions for one project region or marker, which REAPER has since 7.62, made from the older
-- ones. Loaded by reapertino_compat.lua.
-- What was impossible before stays so: markers cannot be selected in the ruler.
--
-- What REAPER hands out as "RegionOrMarker" is a table here: {index = its place in REAPER's list,
-- guid = ...}
local r = reaper

local COLOUR_IS_SET = 0x1000000

local function guid_at(index)
  return select(2, r.GetSetProjectInfo_String(0, "MARKER_GUID:" .. index, "", false))
end

local function count_markers()
  return (r.CountProjectMarkers(0))
end

-- The place in the list changes when markers move past each other: the GUID finds it again. It is
-- asked when it is needed for the first time, because the lists ask in every round which markers
-- are selected. nil: deleted
local function find_index(marker)
  if not marker.guid then
    marker.guid = guid_at(marker.index)
    return marker.index
  end
  if guid_at(marker.index) == marker.guid then
    return marker.index
  end
  for i = 0, count_markers() - 1 do
    if guid_at(i) == marker.guid then
      marker.index = i
      return i
    end
  end
end

-- everything about a marker or region, or nil when it is gone
local function read_marker(marker)
  local index = find_index(marker)
  if not index then
    return
  end
  local _, is_region, from, to, name, number, colour = r.EnumProjectMarkers3(0, index)
  return {
    index = index,
    is_region = is_region,
    from = from,
    to = is_region and to or from,
    name = name,
    number = number,
    colour = colour & COLOUR_IS_SET ~= 0 and colour or 0,
  }
end

local function write_marker(data)
  local CLEAR_NAME = 1
  return r.SetProjectMarkerByIndex2(
    0,
    data.index,
    data.is_region,
    data.from,
    data.is_region and data.to or 0,
    data.number,
    data.name,
    data.colour,
    data.name == "" and CLEAR_NAME or 0
  )
end

-- ---------------- The functions of REAPER 7.62 ----------------

function r.GetNumRegionsOrMarkers()
  return count_markers()
end

function r.GetRegionOrMarker(_, index, guid)
  if guid ~= "" then
    local marker = { index = 0, guid = guid }
    return find_index(marker) and marker or nil
  end
  if index >= 0 and index < count_markers() then
    return { index = index }
  end
  return nil
end

function r.GetRegionOrMarkerInfo_Value(_, marker, key)
  if key == "B_UISEL" then
    return 0.0
  end
  local data = read_marker(marker)
  if not data then
    return 0.0
  end
  local value = 0
  if key == "D_STARTPOS" then
    value = data.from
  elseif key == "D_ENDPOS" then
    value = data.to
  elseif key == "B_ISREGION" then
    value = data.is_region and 1 or 0
  elseif key == "I_NUMBER" then
    value = data.number
  elseif key == "I_INDEX" then
    value = data.index
  elseif key == "I_CUSTOMCOLOR" then
    value = data.colour
  elseif key == "I_DISPLAYEDCOLOR" then
    value = data.colour
    if value == 0 then
      value = r.GetThemeColor(data.is_region and "region" or "marker", 0)
    end
  end
  return value + 0.0
end

function r.SetRegionOrMarkerInfo_Value(_, marker, key, value)
  local data = read_marker(marker)
  if not data then
    return false
  end
  if key == "D_STARTPOS" then
    data.from = value
  elseif key == "D_ENDPOS" and data.is_region then
    data.to = value
  elseif key == "I_CUSTOMCOLOR" then
    -- 0 would mean "leave the colour". One without the flag COLOUR_IS_SET is none
    data.colour = value ~= 0 and math.floor(value) or 1
  else
    return false
  end
  return write_marker(data)
end

function r.GetSetRegionOrMarkerInfo_String(_, marker, key, value, set)
  local data = read_marker(marker)
  if not data then
    return false, ""
  end
  if key == "GUID" then
    return not set, marker.guid
  elseif key ~= "P_NAME" then
    return false, ""
  end
  if set then
    data.name = value
    return write_marker(data), value
  end
  return true, data.name
end
