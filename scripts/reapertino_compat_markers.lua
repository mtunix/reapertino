-- The functions for one region or marker, which REAPER has since 7.62, made from the older ones.
-- Loaded by reapertino_compat.lua.
-- What was impossible before stays so: markers cannot be selected in the ruler.
local r = reaper
local function guid(i)
  return select(2, r.GetSetProjectInfo_String(0, "MARKER_GUID:" .. i, "", false))
end
local function count()
  return (r.CountProjectMarkers(0))
end
-- a marker is {its place in REAPER's list, its id}. The place changes when markers move past each
-- other. The id is asked when it is needed for the first time:
-- the lists ask in every round which markers are selected
local function place(m)
  if not m.id then
    m.id = guid(m.i)
    return m.i
  end
  if guid(m.i) == m.id then
    return m.i
  end
  for i = 0, count() - 1 do
    if guid(i) == m.id then
      m.i = i
      return i
    end
  end
end
local function get(m)
  local i = place(m)
  if not i then
    return
  end
  local _, area, a, b, name, n, c = r.EnumProjectMarkers3(0, i)
  return {
    i = i,
    area = area,
    a = a,
    b = area and b or a,
    name = name,
    n = n,
    c = c & 0x1000000 ~= 0 and c or 0,
  }
end
local function put(x)
  return r.SetProjectMarkerByIndex2(
    0,
    x.i,
    x.area,
    x.a,
    x.area and x.b or 0,
    x.n,
    x.name,
    x.c,
    x.name == "" and 1 or 0
  )
end

function r.GetNumRegionsOrMarkers()
  return count()
end
function r.GetRegionOrMarker(_, i, id)
  if id ~= "" then
    local m = { i = 0, id = id }
    return place(m) and m or nil
  end
  return i >= 0 and i < count() and { i = i } or nil
end
function r.GetRegionOrMarkerInfo_Value(_, m, k)
  if k == "B_UISEL" then
    return 0.0
  end
  local x = get(m)
  if not x then
    return 0.0
  end
  local v
  if k == "D_STARTPOS" then
    v = x.a
  elseif k == "D_ENDPOS" then
    v = x.b
  elseif k == "B_ISREGION" then
    v = x.area and 1 or 0
  elseif k == "I_NUMBER" then
    v = x.n
  elseif k == "I_INDEX" then
    v = x.i
  elseif k == "I_CUSTOMCOLOR" then
    v = x.c
  elseif k == "I_DISPLAYEDCOLOR" then
    v = x.c ~= 0 and x.c or r.GetThemeColor(x.area and "region" or "marker", 0)
  end
  return (v or 0) + 0.0
end
function r.SetRegionOrMarkerInfo_Value(_, m, k, v)
  local x = get(m)
  if not x then
    return false
  end
  if k == "D_STARTPOS" then
    x.a = v
  elseif k == "D_ENDPOS" and x.area then
    x.b = v
  -- 0 would mean "leave the colour". One without the flag 0x1000000 is none
  elseif k == "I_CUSTOMCOLOR" then
    x.c = v ~= 0 and math.floor(v) or 1
  else
    return false
  end
  return put(x)
end
function r.GetSetRegionOrMarkerInfo_String(_, m, k, v, set)
  local x = get(m)
  if not x then
    return false, ""
  end
  if k == "GUID" then
    return not set, m.id
  elseif k ~= "P_NAME" then
    return false, ""
  end
  if set then
    x.name = v
    return put(x), v
  end
  return true, x.name
end
