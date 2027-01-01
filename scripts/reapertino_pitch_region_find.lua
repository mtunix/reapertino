-- Which regions Flex Pitch shows, and has anything changed about them? A part of
-- reapertino_pitch_region.lua.
local part = ... -- gives another part, see reapertino_pitch_region.lua
local effect, sources = part("effect"), part("region_source")
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
local hidden_regions = dofile(HERE .. "reapertino_hidden_regions.lua")
local find = {}
local floor, max = math.floor, math.max

local THIS_PROJECT = -1
-- actions of REAPER with a state: "Options: Toggle locking" and "Locking: Toggle full item locking"
local LOCKING, LOCK_ITEMS = 1135, 40576
-- of more regions than this only the first ones are looked at closely
local MOST = 50
-- seconds: what costs time is not looked at in each round
local LOOK_AGAIN = 0.7
-- of an envelope about so many points are looked at
local POINTS = 200

function find.is_alive(pointer, kind)
  return pointer and r.ValidatePtr2(0, pointer, kind)
end
local is_alive = find.is_alive

local function item_value(item, name)
  return r.GetMediaItemInfo_Value(item, name)
end

function find.guid(item)
  local _, guid = r.GetSetMediaItemInfo_String(item, "GUID", "", false)
  return guid
end

-- the key of the project: root 0 to 11, "major" or "minor". nil: none was set
function find.key()
  local _, text = r.GetProjExtState(0, "ReaPertino", "key")
  local key = tonumber(text)
  if not key then
    return nil
  end
  key = floor(key)
  return key % 12, key >= 12 and "minor" or "major"
end

-- are the regions locked in REAPER's lock settings?
function find.are_all_locked()
  return r.GetToggleCommandState(LOCKING) == 1 and r.GetToggleCommandState(LOCK_ITEMS) == 1
end

-- ---------------- Which regions ----------------
local function is_audio(take)
  return take and not r.TakeIsMIDI(take)
end

local function selected_track()
  local track = r.GetLastTouchedTrack()
  if not (is_alive(track, "MediaTrack*") and r.IsTrackSelected(track)) then
    track = r.GetSelectedTrack2(0, 0, false)
  end
  return track
end

-- the audio region of the selected track at this time, the last one when there are several
local function region_at(time)
  local track = selected_track()
  if not track then
    return nil
  end
  local FIXED_LANES = 2
  local has_lanes = r.GetMediaTrackInfo_Value(track, "I_FREEMODE") == FIXED_LANES
  local found
  for i = 0, r.CountTrackMediaItems(track) - 1 do
    local item = r.GetTrackMediaItem(track, i)
    local start = item_value(item, "D_POSITION")
    if start > time + 1e-7 then
      break
    end
    local is_there = start + item_value(item, "D_LENGTH") > time + 1e-7
    local is_played = not (has_lanes and item_value(item, "C_LANEPLAYS") <= 0)
    if is_there and is_audio(r.GetActiveTake(item)) and is_played then
      found = item
    end
  end
  return found
end

-- The selected audio regions, or the one at this time on the selected track. Second value, when there
-- are none: a sentence
function find.pick(time)
  local items, has_midi = {}, false
  local selected = hidden_regions.selected()
  for _, item in ipairs(selected) do
    local take = r.GetActiveTake(item)
    if is_audio(take) and r.GetMediaItemTake_Source(take) then
      items[#items + 1] = item
    elseif take then
      has_midi = true
    end
  end
  if #items == 0 and has_midi then
    return items, "This is a MIDI region. Flex Pitch works with audio regions."
  end
  if #selected == 0 then
    items[1] = region_at(time)
  end
  if #items == 0 then
    return items, "Select a recording of one voice or one instrument to see its notes."
  end
  return items
end

-- Which sound this is, as text. The address alone does not tell: REAPER gives that of a deleted region
-- to the next one
function find.who(doc)
  local _, guid = r.GetSetMediaItemTakeInfo_String(doc.tk, "GUID", "", false)
  local root = doc.src and sources.root(doc.src)
  return table.concat({
    tostring(doc.tk),
    tostring(doc.src),
    guid,
    root and r.GetMediaSourceFileName(root, "") or "",
    doc.size,
    table.concat(doc.channels or { "all" }, "+"),
  }, " ")
end

-- ---------------- Has anything changed? ----------------
-- one number for many
local function mix(hash, value)
  return (hash * 31 + value) % 1e9
end

-- what costs time: the source, the stretch markers and the envelope of the shift, as a number
local function hash_of(take)
  local hash = 0
  local source = r.GetMediaItemTake_Source(take)
  if source then
    local words = tostring(source)
      .. sources.part_text(sources.part(source))
      .. r.GetMediaSourceFileName(source, "")
    for i = 1, #words do
      hash = mix(hash, words:byte(i))
    end
  end
  for i = 0, r.GetTakeNumStretchMarkers(take) - 1 do
    local _, place, source_time = r.GetTakeStretchMarker(take, i)
    local slope = r.GetTakeStretchMarkerSlope(take, i)
    hash = mix(hash, place * 7 + source_time * 13 + slope)
  end
  local fx = effect.find(take)
  if fx then
    local envelope = effect.envelope(take, fx, effect.SHIFT)
    local count = envelope and r.CountEnvelopePoints(envelope) or -1
    hash = mix(hash, count)
    for i = 0, count - 1, max(1, count // POINTS) do
      local _, place, value = r.GetEnvelopePoint(envelope, i)
      hash = mix(hash, place * 7 + value * 13)
    end
  end
  return hash
end

-- all of a region that matters here, as text. is_close: with what costs time
local function look_at(item, is_close)
  local take = r.GetActiveTake(item)
  if not is_audio(take) then
    return "-"
  end
  local hash, memory = 0, ""
  if is_close then
    local _, text = r.GetSetMediaItemTakeInfo_String(take, sources.MEMORY, "", false)
    hash, memory = hash_of(take), text .. r.GetTakeName(take)
  end
  local function take_value(name)
    return r.GetMediaItemTakeInfo_Value(take, name)
  end
  return ("%s %s %.9g %.9g %.9g %.9g %.9g %g %g %g %g %g %d %d %.6f %s"):format(
    tostring(item),
    tostring(take),
    item_value(item, "D_POSITION"),
    item_value(item, "D_LENGTH"),
    take_value("D_PLAYRATE"),
    take_value("D_STARTOFFS"),
    take_value("D_PITCH"),
    take_value("B_PPITCH"),
    take_value("I_CHANMODE"),
    item_value(item, "C_LOCK"),
    item_value(item, "B_LOOPSRC"),
    r.GetMediaTrackInfo_Value(r.GetMediaItemTrack(item), "I_FREEZECOUNT"),
    r.GetDisplayedMediaItemColor2(item, take),
    r.TakeFX_GetCount(take),
    hash,
    memory
  )
end

-- A text with all that is shown at this time: it changes when something has changed. The close look is
-- taken only when something else was changed, and now and then
local close_look, looked_at, looked_time = "", nil, 0
function find.sign(time)
  local items = find.pick(time)
  local words = { tostring(r.EnumProjects(THIS_PROJECT, "")) }
  for _, action in ipairs({ LOCKING, LOCK_ITEMS }) do
    words[#words + 1] = r.GetToggleCommandState(action)
  end
  for i, item in ipairs(items) do
    words[#words + 1] = i <= MOST and look_at(item) or tostring(item)
  end
  local quick_look = table.concat(words, "\n")

  local now, state = r.time_precise(), quick_look .. r.GetProjectStateChangeCount(0)
  if looked_at ~= state or now > looked_time + LOOK_AGAIN then
    looked_at, looked_time = state, now
    local root, scale = find.key()
    local close = { root or "-", scale or "" }
    for i = 1, math.min(MOST, #items) do
      close[#close + 1] = look_at(items[i], true)
    end
    close_look = table.concat(close, "\n")
  end
  return quick_look .. "\n" .. close_look
end

return find
