-- Track alternatives: several sets of regions on one track, of which one is heard. This file knows
-- how they are kept and changes them. It has no window, asks nothing and makes no undo steps; the
-- commands are in reapertino_core_alternatives.lua, how it is meant to work stands in
-- docs/development/track-alternatives.md.
--
-- Each alternative is one of REAPER's fixed lanes and its name is the name of the lane. REAPER can
-- hide the lanes that do not play ("Disable lanes"), so a project needs nothing of ours to open,
-- to play, or to show the others again.
--
-- The active alternative is always in the uppermost lane, because REAPER puts new and pasted
-- regions there. The others follow in a circle: with A B C and B active the lanes are B C A. The
-- track keeps one text of ours, "<place of the uppermost lane> <old lane settings>", for example
-- "2 9". It also says that these lanes are alternatives and no takes for comping.
local r = reaper

local M = {}

local MARK = "P_EXT:reapertino_alternatives"

-- I_FREEMODE
local NORMAL, FREE_POSITIONING, FIXED_LANES = 0, 1, 2
-- C_LANESCOLLAPSED
local ALL_LANES_SHOWN, OTHER_LANES_HIDDEN = 0, 2
-- C_LANESETTINGS: lanes as high as the track. REAPER must not remove empty lanes (1): a new
-- alternative is empty
local LANE_SETTINGS = 8
-- C_LANEPLAYS of a track
local PLAYS_ALONE = 1
-- C_LANEPLAYS of an item in a lane that is hidden
local IN_HIDDEN_LANE = -1

-- ---------------- Reading ----------------

local function track_value(track, key)
  return math.floor(r.GetMediaTrackInfo_Value(track, key))
end

local function item_lane(item)
  return math.floor(r.GetMediaItemInfo_Value(item, "I_FIXEDLANE"))
end

local function items_of(track)
  local items = {}
  for i = 0, r.CountTrackMediaItems(track) - 1 do
    items[#items + 1] = r.GetTrackMediaItem(track, i)
  end
  return items
end

-- the place of the uppermost lane and the old settings, or nil when the lanes are not ours
local function read_mark(track)
  local _, mark = r.GetSetMediaTrackInfo_String(track, MARK, "", false)
  local place, settings = mark:match("^(%d+) (%d+)$")
  return tonumber(place), tonumber(settings)
end

local function write_mark(track, place, settings)
  r.GetSetMediaTrackInfo_String(track, MARK, place .. " " .. settings, true)
end

-- an item can be in a lane that the track does not count: somebody made the number smaller
local function count_lanes(track)
  if track_value(track, "I_FREEMODE") ~= FIXED_LANES then
    return 1
  end
  local count = track_value(track, "I_NUMFIXEDLANES")
  for _, item in ipairs(items_of(track)) do
    count = math.max(count, item_lane(item) + 1)
  end
  return count
end

local function lane_name(track, lane)
  local _, name = r.GetSetMediaTrackInfo_String(track, "P_LANENAME:" .. lane, "", false)
  return name
end

-- the names A to Z, then AA, AB ...
local function letters(number)
  local text = ""
  while number > 0 do
    local rest = (number - 1) % 26
    text = string.char(65 + rest) .. text
    number = (number - 1 - rest) // 26
  end
  return text
end

local function free_name(names)
  local is_used = {}
  for _, name in ipairs(names) do
    is_used[name] = true
  end
  local number = 1
  while is_used[letters(number)] do
    number = number + 1
  end
  return letters(number)
end

-- The alternatives of a track, or nil when it has none:
--   names       in their order
--   lanes       [place] = the lane of each, 0 is the uppermost
--   active      place of the one that is heard
--   are_shown   are the inactive ones seen below it?
--   settings    the settings of the lanes before there were alternatives
function M.read(track)
  local uppermost, settings = read_mark(track)
  local count = uppermost and count_lanes(track) or 1
  if count < 2 then
    return nil
  end
  local alternatives = { names = {}, lanes = {}, active = nil, settings = settings }
  for place = 1, count do
    local lane = (place - uppermost) % count
    local name = lane_name(track, lane)
    alternatives.names[place] = name ~= "" and name or letters(place)
    alternatives.lanes[place] = lane
  end
  -- REAPER's own buttons can play any lane, also several or none: then the uppermost one counts
  local active_lane
  for lane = count - 1, 0, -1 do
    if track_value(track, "C_LANEPLAYS:" .. lane) > 0 then
      active_lane = lane
    end
  end
  alternatives.active = ((active_lane or 0) + uppermost - 1) % count + 1
  alternatives.are_shown = track_value(track, "C_LANESCOLLAPSED") ~= OTHER_LANES_HIDDEN
  return alternatives
end

-- the name of the active one, or nil. Asked for every track again and again, so a track without
-- alternatives costs one question
function M.active_name(track)
  if not read_mark(track) then
    return nil
  end
  local all = M.read(track)
  return all and all.names[all.active]
end

-- is this region in an inactive alternative, and not to be seen?
function M.is_hidden(item)
  return r.GetMediaItemInfo_Value(item, "C_LANEPLAYS") == IN_HIDDEN_LANE
end

-- the regions of one alternative
local function items_in_lane(track, lane)
  local items = {}
  for _, item in ipairs(items_of(track)) do
    if item_lane(item) == lane then
      items[#items + 1] = item
    end
  end
  return items
end

function M.items(track, place)
  local alternatives = M.read(track)
  return items_in_lane(track, alternatives and alternatives.lanes[place] or 0)
end

-- a region in one of these alternatives is locked. places: {[place] = true}
function M.has_locked_region(track, places)
  for place in pairs(places) do
    for _, item in ipairs(M.items(track, place)) do
      if math.floor(r.GetMediaItemInfo_Value(item, "C_LOCK")) & 1 == 1 then
        return true
      end
    end
  end
  return false
end

-- Why the alternatives of this track cannot be changed now, or nil. The text is short: it is shown
-- beside the mouse
function M.refusal(track)
  if track == r.GetMasterTrack(0) then
    return "The Stereo Out has no alternatives"
  end
  if r.GetMediaTrackInfo_Value(track, "I_FREEZECOUNT") > 0 then
    return "This track is frozen. Unfreeze it first."
  end
  local mode = track_value(track, "I_FREEMODE")
  if mode == FREE_POSITIONING then
    return "This track uses REAPER's free item positioning"
  end
  if mode ~= FIXED_LANES then
    return nil
  end
  if not read_mark(track) and count_lanes(track) > 1 then
    return "This track uses REAPER's fixed lanes for something else"
  end
  -- a comp area names the lanes it takes its sound from by their number
  local _, text = r.GetTrackStateChunk(track, "", false)
  if text:find("\nLINKEDLANE ") then
    return "This track has a comp in its lanes. Remove the comp areas first."
  end
  return nil
end

-- ---------------- Changing the lanes ----------------

-- Puts the lanes into the circle that begins with the active alternative, and plays only that one.
--   names    the names in the new order
--   lanes    [place] = the lane where its regions are now, false for a new one without regions
--   active   place
-- Every region has to have a place, else nothing is changed.
local function arrange(track, names, lanes, active, settings)
  local count = #names
  local new_lane_of = {}
  for place = 1, count do
    if lanes[place] then
      new_lane_of[lanes[place]] = (place - active) % count
    end
  end
  local items = items_of(track)
  local targets = {}
  for i, item in ipairs(items) do
    targets[i] = assert(new_lane_of[item_lane(item)], "a region would lose its alternative")
  end

  r.SetMediaTrackInfo_Value(track, "I_NUMFIXEDLANES", count)
  for i, item in ipairs(items) do
    r.SetMediaItemInfo_Value(item, "I_FIXEDLANE", targets[i])
    if targets[i] > 0 then
      r.SetMediaItemSelected(item, false)
    end
  end
  for place, name in ipairs(names) do
    local lane = (place - active) % count
    r.GetSetMediaTrackInfo_String(track, "P_LANENAME:" .. lane, name, true)
  end
  r.SetMediaTrackInfo_Value(track, "C_LANEPLAYS:0", PLAYS_ALONE)
  write_mark(track, active, settings)
  r.UpdateTimeline()
end

local function show_lanes(track, are_shown)
  local state = are_shown and ALL_LANES_SHOWN or OTHER_LANES_HIDDEN
  r.SetMediaTrackInfo_Value(track, "C_LANESCOLLAPSED", state)
  r.UpdateTimeline()
end

-- the first alternative: what is on the track now. Hands back what M.read would, with one place
local function begin(track)
  local settings = track_value(track, "C_LANESETTINGS")
  r.SetMediaTrackInfo_Value(track, "C_LANESETTINGS", LANE_SETTINGS)
  r.SetMediaTrackInfo_Value(track, "I_FREEMODE", FIXED_LANES)
  r.UpdateTimeline()
  -- REAPER puts regions that overlap into several lanes
  for _, item in ipairs(items_of(track)) do
    r.SetMediaItemInfo_Value(item, "I_FIXEDLANE", 0)
  end
  return {
    names = { letters(1) },
    lanes = { 0 },
    active = 1,
    are_shown = false,
    settings = settings,
  }
end

-- one alternative is left: a normal track again
local function finish(track, settings)
  r.GetSetMediaTrackInfo_String(track, "P_LANENAME:0", "", true)
  r.SetMediaTrackInfo_Value(track, "C_LANESCOLLAPSED", ALL_LANES_SHOWN)
  r.SetMediaTrackInfo_Value(track, "I_FREEMODE", NORMAL)
  r.SetMediaTrackInfo_Value(track, "C_LANESETTINGS", settings)
  r.GetSetMediaTrackInfo_String(track, MARK, "", true)
  r.UpdateTimeline()
end

-- a new one without regions, at the end of the list. It is active
function M.new(track)
  local all = M.read(track) or begin(track)
  local place = #all.names + 1
  all.names[place] = free_name(all.names)
  all.lanes[place] = false
  arrange(track, all.names, all.lanes, place, all.settings)
  show_lanes(track, all.are_shown)
end

-- place is another one that becomes active
function M.activate(track, place)
  local all = M.read(track)
  if not all or not all.names[place] then
    return false
  end
  if place == all.active and all.lanes[place] == 0 then
    return false
  end
  arrange(track, all.names, all.lanes, place, all.settings)
  -- the lanes stay hidden only as long as one of them plays alone
  show_lanes(track, all.are_shown)
end

-- direction: 1 the next one, -1 the one before. After the last comes the first
function M.step(track, direction)
  local all = M.read(track)
  if not all then
    return false
  end
  return M.activate(track, (all.active - 1 + direction) % #all.names + 1)
end

-- REAPER writes the names in quotation marks and knows three of them. A name with all three takes
-- the names behind it along
function M.rename(track, place, name)
  local all = M.read(track)
  name = name:gsub("%c", " "):gsub("`", "'"):match("^%s*(.-)%s*$")
  if not all or not all.names[place] or name == "" or name == all.names[place] then
    return false
  end
  r.GetSetMediaTrackInfo_String(track, "P_LANENAME:" .. all.lanes[place], name, true)
end

function M.show(track, are_shown)
  local all = M.read(track)
  if not all or all.are_shown == are_shown then
    return false
  end
  -- hiding follows what plays, so that has to be one lane
  arrange(track, all.names, all.lanes, all.active, all.settings)
  show_lanes(track, are_shown)
end

-- deletes these alternatives with their regions. places: {[place] = true}. When the active one is
-- among them, the next one that stays becomes active. One always stays
function M.delete(track, places)
  local all = M.read(track)
  if not all then
    return false
  end
  local names, lanes, active = {}, {}, nil
  for place, name in ipairs(all.names) do
    if not places[place] then
      names[#names + 1] = name
      lanes[#lanes + 1] = all.lanes[place]
      if place >= all.active then
        active = active or #names
      end
    end
  end
  if #names == 0 or #names == #all.names then
    return false
  end
  for place, lane in ipairs(all.lanes) do
    if places[place] then
      for _, item in ipairs(items_in_lane(track, lane)) do
        r.DeleteTrackMediaItem(track, item)
      end
    end
  end
  arrange(track, names, lanes, active or #names, all.settings)
  if #names > 1 then
    show_lanes(track, all.are_shown)
  else
    finish(track, all.settings)
  end
end

-- ---------------- Copies of regions ----------------

-- The lines in the text of a region that hold an identity. A copy with the same one would be the
-- same thing twice for REAPER: with the same POOLEDEVTS a change of one region changes the other
local IDENTITIES = { "IGUID", "GUID", "POOLEDEVTS", "EGUID", "FXID", "POOLEDENVINST_GUID" }

local function with_new_identities(text, new_id_of)
  for _, word in ipairs(IDENTITIES) do
    text = text:gsub("(\n%s*" .. word .. " )(%b{})", function(before, id)
      new_id_of[id] = new_id_of[id] or r.genGuid("")
      return before .. new_id_of[id]
    end)
  end
  return text
end

-- groups for the copies: regions that are grouped with each other are so in the copy too, but never
-- with their originals. One table for all tracks that are duplicated together
function M.new_groups()
  local highest = 0
  for i = 0, r.CountMediaItems(0) - 1 do
    local group = r.GetMediaItemInfo_Value(r.GetMediaItem(0, i), "I_GROUPID")
    highest = math.max(highest, math.floor(group))
  end
  return { highest = highest, of = {} }
end

local function group_of_copy(groups, group)
  if group == 0 then
    return 0
  end
  if not groups.of[group] then
    groups.highest = groups.highest + 1
    groups.of[group] = groups.highest
  end
  return groups.of[group]
end

-- a new one with copies of the regions that are heard now. groups: see M.new_groups
function M.duplicate(track, groups)
  local all = M.read(track)
  local copies = {}
  local new_id_of = {}
  for _, item in ipairs(items_in_lane(track, all and all.lanes[all.active] or 0)) do
    local ok, text = r.GetItemStateChunk(item, "", false)
    assert(ok, "a region could not be read")
    copies[#copies + 1] = {
      text = with_new_identities(text, new_id_of),
      group = group_of_copy(groups, math.floor(r.GetMediaItemInfo_Value(item, "I_GROUPID"))),
    }
  end
  M.new(track)
  for _, copy in ipairs(copies) do
    local item = r.AddMediaItemToTrack(track)
    assert(r.SetItemStateChunk(item, copy.text, false), "a region could not be copied")
    r.SetMediaItemInfo_Value(item, "I_GROUPID", copy.group)
    r.SetMediaItemInfo_Value(item, "I_FIXEDLANE", 0)
  end
  r.UpdateTimeline()
end

-- ---------------- For the other commands ----------------

-- A region that a script makes gets into the lowest lane, and would not be heard or seen. Call this
-- for each new one
function M.put_into_active(item)
  local track = r.GetMediaItemTrack(item)
  local all = M.read(track)
  if all then
    r.SetMediaItemInfo_Value(item, "I_FIXEDLANE", all.lanes[all.active])
    r.UpdateTimeline()
  end
end

-- REAPER joins regions of several lanes into one. So while the inactive ones are shown, one
-- alternative of each track is joined: the uppermost with a region in this list. Returns the others
function M.other_lanes(items)
  local all_of, uppermost, others = {}, {}, {}
  for _, item in ipairs(items) do
    local track = r.GetMediaItemTrack(item)
    if all_of[track] == nil then
      all_of[track] = M.read(track) or false
    end
    if all_of[track] then
      uppermost[track] = math.min(uppermost[track] or item_lane(item), item_lane(item))
    end
  end
  for _, item in ipairs(items) do
    local track = r.GetMediaItemTrack(item)
    if all_of[track] and item_lane(item) > uppermost[track] then
      others[#others + 1] = item
    end
  end
  return others
end

-- a copy of a track without its regions is a normal track
function M.forget(track)
  local _, settings = read_mark(track)
  if settings and r.CountTrackMediaItems(track) == 0 then
    finish(track, settings)
  end
end

return M
