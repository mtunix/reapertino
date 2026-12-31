-- Bounce Regions in Place: which regions are selected, and the name of the bounce.
-- Used by reapertino_bounce.lua, which hands over its helpers.
local Helpers = ...
local r = reaper
local floor, max, min = math.floor, math.max, math.min
local track_value, item_value = Helpers.track_value, Helpers.item_value
local TINY = Helpers.TINY

local Selection = {}

-- I_FREEMODE of a track
local FREE_POSITIONING_OFF, FIXED_LANES = 0, 2

-- ---------------- Selected regions ----------------

-- The marquee on this track, without the parts on automation: {start, stop, top, low}. top and low
-- are between 0 and 1, the height of the track.
local function marquee_areas(track)
  local areas = {}
  local _, text = r.GetSetMediaTrackInfo_String(track, "P_RAZOREDITS_EXT", "", false)
  for start, stop, rest in text:gmatch('([%d%.]+) ([%d%.]+) ""([^,]*)') do
    local top, low = rest:match("([%d%.]+) ([%d%.]+)")
    start, stop = tonumber(start), tonumber(stop)
    if stop - start > TINY then
      areas[#areas + 1] =
        { start = start, stop = stop, top = tonumber(top) or 0, low = tonumber(low) or 1 }
    end
  end
  table.sort(areas, function(a, b)
    return a.start < b.start
  end)
  return areas
end

-- Does the area touch the region, also in height (lanes, free positioning)?
local function is_touched(area, item, start, stop, is_free)
  local HEIGHT_TOLERANCE = 1e-3
  local y, h = item_value(item, "F_FREEMODE_Y"), item_value(item, "F_FREEMODE_H")
  if not is_free or h <= 0 then
    y, h = 0, 1
  end
  return min(stop, area.stop) - max(start, area.start) > TINY
    and y < area.low - HEIGHT_TOLERANCE
    and y + h > area.top + HEIGHT_TOLERANCE
end

-- Calls take(item, start, stop) for each part of a region on this track that is selected.
local function each_selected_piece(track, areas, has_marquee, take)
  local is_free = track_value(track, "I_FREEMODE") ~= FREE_POSITIONING_OFF
  for i = 0, r.CountTrackMediaItems(track) - 1 do
    local item = r.GetTrackMediaItem(track, i)
    -- below 0: in an inactive track alternative
    if r.GetActiveTake(item) and item_value(item, "C_LANEPLAYS") >= 0 then
      local start = item_value(item, "D_POSITION")
      local stop = start + item_value(item, "D_LENGTH")
      if has_marquee then
        for _, area in ipairs(areas) do
          if is_touched(area, item, start, stop, is_free) then
            take(item, max(start, area.start), min(stop, area.stop))
          end
        end
      elseif r.IsMediaItemSelected(item) and stop - start > TINY then
        take(item, start, stop)
      end
    end
  end
end

-- What is selected, or nil and why nothing can be bounced:
--   tracks        {{track, areas, pieces = {{item, start, stop}, ...}}, ...}
--   start, stop   of all of it
--   n             number of pieces
--   first         the first piece
-- A marquee comes before selected regions, as everywhere. Locked and muted regions, and those in a
-- take folder that do not play, are not taken.
function Selection.look()
  local entries, has_marquee = {}, false
  for i, track in ipairs(Helpers.all_tracks()) do
    local areas = marquee_areas(track)
    entries[i] = { track = track, pieces = {}, areas = areas }
    has_marquee = has_marquee or #areas > 0
  end

  local selection = { tracks = {}, n = 0 }
  local is_any_there, is_any_locked, is_any_silent = false, false, false
  for _, entry in ipairs(entries) do
    local has_fixed_lanes = track_value(entry.track, "I_FREEMODE") == FIXED_LANES
    each_selected_piece(entry.track, entry.areas, has_marquee, function(item, start, stop)
      is_any_there = true
      if floor(item_value(item, "C_LOCK")) & 1 == 1 then
        is_any_locked = true
        return
      end
      local is_other_take = has_fixed_lanes and item_value(item, "C_LANEPLAYS") <= 0
      if item_value(item, "B_MUTE") > 0 or is_other_take then
        is_any_silent = true
        return
      end
      local piece = { item = item, start = start, stop = stop }
      entry.pieces[#entry.pieces + 1] = piece
      selection.n = selection.n + 1
      if not selection.first or start < selection.first.start - TINY then
        selection.first = piece
      end
    end)
    if #entry.pieces > 0 then
      table.sort(entry.pieces, function(a, b)
        return a.start < b.start
      end)
      selection.tracks[#selection.tracks + 1] = entry
    end
  end

  if selection.n == 0 then
    if not is_any_there then
      return nil, has_marquee and "There is no region in the marquee" or "Select a region first"
    end
    return nil, is_any_locked and "The region is locked" or "The region is muted"
  end
  for _, entry in ipairs(selection.tracks) do
    -- with a marquee all of it, also where it is empty
    for _, part in ipairs(has_marquee and entry.areas or entry.pieces) do
      selection.start = min(selection.start or part.start, part.start)
      selection.stop = max(selection.stop or part.stop, part.stop)
    end
  end
  return selection
end

-- ---------------- The name ----------------

-- Regions are often named after their file. These endings are not part of the name.
local SOUND_ENDINGS = {}
for ending in
  ("wav wave aif aiff aifc flac mp3 ogg opus m4a caf wv w64 rf64 mid midi"):gmatch("%S+")
do
  SOUND_ENDINGS[ending] = true
end

-- As Logic: the name of the first region with _bip behind it.
function Selection.name(selection)
  local item = selection.first.item
  local name = r.GetTakeName(r.GetActiveTake(item)) or ""
  local stem, ending = name:match("^(.+)%.(%w+)$")
  if ending and SOUND_ENDINGS[ending:lower()] then
    name = stem
  end
  if not name:find("%S") then
    name = Helpers.track_name(r.GetMediaItem_Track(item))
  end
  return name:gsub("%c", " ") .. "_bip"
end

return Selection
