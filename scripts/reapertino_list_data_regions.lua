-- The regions of the project (REAPER's media items) as lines of the event list, and their changes.
-- A part of reapertino_list_data.lua.
--
-- Changes take a list of rows, the first is the one under the mouse, and return true, or false and
-- perhaps a sentence why not. distance: in quarter notes, for the first row.
-- how: nil = all keep their distance and stop together, "past" = each stops at its own limit,
-- "same" = all get the value of the first.
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
local Places = dofile(HERE .. "reapertino_list_data_places.lua")
local hidden_regions = dofile(HERE .. "reapertino_hidden_regions.lua")
local floor, max, min, abs = math.floor, math.max, math.min, math.abs
local Regions = {}

local ACTION_ITEM_GROUPING = 1156
local ACTION_LOCKING_ON = 1135 -- the switch for all locks
local ACTION_LOCK_ITEMS = 40576
local SHORTEST = 1 / 960 -- one tick, in quarter notes
-- places closer together than this are the same, in quarter notes
local SAME_PLACE = 1e-7

-- What r.ApplyNudge changes, with the name of that value of an item.
local NUDGE_POSITION = { what = 0, property = "D_POSITION" }
local NUDGE_END = { what = 3, property = "D_LENGTH" }
local NUDGE_BY_SECONDS = 1

-- ---------------- Reading ----------------

local function by_place_and_track(a, b)
  if a.microseconds ~= b.microseconds then
    return a.microseconds < b.microseconds
  end
  if a.track_number ~= b.track_number then
    return a.track_number < b.track_number
  end
  return a.index < b.index
end

-- The rows: it (the media item), take, track, track_number, position (seconds), q and e (start and
-- end in quarter notes), is_midi.
function Regions.regions(selected_tracks_only)
  local rows = {}
  for i = 0, r.CountMediaItems(0) - 1 do
    local item = r.GetMediaItem(0, i)
    local track = r.GetMediaItem_Track(item)
    local is_there = not hidden_regions.is_hidden(item)
    if is_there and (not selected_tracks_only or r.IsTrackSelected(track)) then
      local take = r.GetActiveTake(item)
      local position = r.GetMediaItemInfo_Value(item, "D_POSITION")
      local length = r.GetMediaItemInfo_Value(item, "D_LENGTH")
      rows[#rows + 1] = {
        it = item,
        take = take,
        track = track,
        track_number = floor(r.GetMediaTrackInfo_Value(track, "IP_TRACKNUMBER")),
        position = position,
        q = Places.qn(position),
        e = Places.qn(position + length),
        is_midi = take and r.TakeIsMIDI(take) or false,
        index = i,
        microseconds = floor(position * 1e6 + 0.5),
      }
    end
  end
  table.sort(rows, by_place_and_track)
  return rows
end

-- The name of the take; an empty item shows the first line of its notes.
function Regions.region_name(row)
  if row.take and r.ValidatePtr2(0, row.take, "MediaItem_Take*") then
    return r.GetTakeName(row.take)
  end
  local _, notes = r.GetSetMediaItemInfo_String(row.it, "P_NOTES", "", false)
  return notes:match("^[^\r\n]*")
end

-- ---------------- Locks ----------------

local function is_on(action)
  return r.GetToggleCommandState(action) == 1
end

local function is_locked(item)
  local has_own_lock = floor(r.GetMediaItemInfo_Value(item, "C_LOCK")) & 1 == 1
  return has_own_lock or is_on(ACTION_LOCKING_ON) and is_on(ACTION_LOCK_ITEMS)
end

-- The sentence why a region cannot be changed, nil when it can.
function Regions.item_lock_message(item)
  if is_locked(item) then
    return "This region is locked. Take the tick from Lock Time Position first."
  end
end

local function lock_message_for(rows)
  for _, row in ipairs(rows) do
    local obstacle = Regions.item_lock_message(row.it)
    if obstacle then
      return obstacle
    end
  end
end

-- ---------------- Moving with REAPER's nudge ----------------

local function selected_items()
  local items = {}
  for i = 0, r.CountSelectedMediaItems(0) - 1 do
    items[#items + 1] = r.GetSelectedMediaItem(0, i)
  end
  return items
end

local function select_items(items)
  r.SelectAllMediaItems(0, false)
  for _, item in ipairs(items) do
    r.SetMediaItemSelected(item, true)
  end
end

local function nudge_selected(nudge, seconds)
  if abs(seconds) > 1e-10 then
    r.ApplyNudge(0, 0, nudge.what, NUDGE_BY_SECONDS, abs(seconds), seconds < 0, 0)
  end
end

-- Each item by itself, without its group.
local function nudge_one_by_one(goals, nudge)
  local grouping = is_on(ACTION_ITEM_GROUPING)
  if grouping then
    r.Main_OnCommand(ACTION_ITEM_GROUPING, 0)
  end
  for _, goal in ipairs(goals) do
    select_items({ goal.item })
    nudge_selected(nudge, goal.shift)
  end
  if grouping then
    r.Main_OnCommand(ACTION_ITEM_GROUPING, 0)
  end
end

-- Moves items or their ends by the steps of REAPER's nudge: automation goes along where REAPER is
-- set so. goals: list of {item, value (the new position or length, in seconds)}
local function apply(goals, nudge)
  local function current(goal)
    return r.GetMediaItemInfo_Value(goal.item, nudge.property)
  end
  local all_the_same_way = true
  local items = {}
  for i, goal in ipairs(goals) do
    goal.before = current(goal)
    goal.shift = goal.value - goal.before
    if abs(goal.shift - goals[1].shift) > 1e-9 then
      all_the_same_way = false
    end
    items[i] = goal.item
  end

  local selected = selected_items()
  if all_the_same_way then
    select_items(items)
    nudge_selected(nudge, goals[1].shift)
  else
    -- a tempo change lies between them: the same way in bars is not the same in seconds
    nudge_one_by_one(goals, nudge)
  end
  -- the nudge comes close, this is exact
  for _, goal in ipairs(goals) do
    if abs(current(goal) - goal.value) < 1e-4 then
      r.SetMediaItemInfo_Value(goal.item, nudge.property, goal.value)
    end
  end
  select_items(selected)

  for _, goal in ipairs(goals) do
    if abs(current(goal) - goal.before) > 1e-9 then
      return true
    end
  end
  return false, "Nothing has changed: the region is in a group with a locked one."
end

-- ---------------- Changes ----------------

function Regions.move_regions(rows, distance, how)
  local obstacle = lock_message_for(rows)
  if obstacle then
    return false, obstacle
  end
  if not how then
    for _, row in ipairs(rows) do
      distance = max(distance, -row.q)
    end
  end
  local goals = {}
  for _, row in ipairs(rows) do
    local from = how == "same" and rows[1].q or row.q
    local q = max(0, from + distance)
    if abs(q - row.q) > SAME_PLACE then
      goals[#goals + 1] = { item = row.it, value = Places.time(q) }
    end
  end
  if #goals == 0 then
    return false
  end
  return apply(goals, NUDGE_POSITION)
end

function Regions.size_regions(rows, distance, how)
  local obstacle = lock_message_for(rows)
  if obstacle then
    return false, obstacle
  end
  local function length_of(row)
    return row.e - row.q
  end
  if not how then
    for _, row in ipairs(rows) do
      distance = max(distance, min(0, SHORTEST - length_of(row)))
    end
  end
  local goals = {}
  for _, row in ipairs(rows) do
    local from = length_of(how == "same" and rows[1] or row)
    local length = max(SHORTEST, from + distance)
    if abs(length - length_of(row)) > SAME_PLACE then
      goals[#goals + 1] = {
        item = row.it,
        value = Places.time(row.q + length) - row.position,
      }
    end
  end
  if #goals == 0 then
    return false
  end
  return apply(goals, NUDGE_END)
end

function Regions.name_region(row, name)
  if name == Regions.region_name(row) then
    return false
  end
  if row.take then
    r.GetSetMediaItemTakeInfo_String(row.take, "P_NAME", name, true)
  else
    r.GetSetMediaItemInfo_String(row.it, "P_NOTES", name, true)
  end
  return true
end

-- mute: 1 or 0
function Regions.mute_regions(rows, mute)
  local changed = false
  for _, row in ipairs(rows) do
    if r.GetMediaItemInfo_Value(row.it, "B_MUTE") ~= mute then
      r.SetMediaItemInfo_Value(row.it, "B_MUTE", mute)
      changed = true
    end
  end
  return changed
end

function Regions.delete_regions(rows)
  local obstacle = lock_message_for(rows)
  if obstacle then
    return false, obstacle
  end
  for _, row in ipairs(rows) do
    r.DeleteTrackMediaItem(row.track, row.it)
  end
  return #rows > 0
end

return Regions
