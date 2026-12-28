-- Moves whole regions on the time line, for a take that lies beside the grid as a whole. A part of
-- the Flex engine (reapertino_flex_engine.lua).
local r = reaper
local part = ... -- gives another part of the engine, see reapertino_flex_engine.lua
local maps = part("maps")
local members = part("member")
local document = part("document")
local shift = {}
local max, min, abs = math.max, math.min, math.abs
local SAME, NEAR = maps.SAME, maps.NEAR

-- REAPER's actions
local LOCK_MOVING = 40579 -- Locking: Toggle left/right item locking mode
local RIPPLE_OFF = 40309 -- Set ripple editing off
local RIPPLE_PER_TRACK = 40310 -- Set ripple editing per-track
local RIPPLE_ALL_TRACKS = 40311 -- Set ripple editing all tracks
local TOGGLE_GROUPING = 1156 -- Options: Toggle item grouping and track media/razor edit grouping

-- I_FREEMODE of a track
local ONE_AFTER_THE_OTHER = 0
local FIXED_LANES = 2

local function is_on(action)
  return r.GetToggleCommandState(action) == 1
end

-- ---------------- Neighbours ----------------
-- can these two regions of one track lie side by side, or do they have their own lanes?
local function share_a_lane(track, a, b)
  local mode = r.GetMediaTrackInfo_Value(track, "I_FREEMODE")
  if mode == ONE_AFTER_THE_OTHER then
    return true
  end
  return mode == FIXED_LANES
    and r.GetMediaItemInfo_Value(a, "I_FIXEDLANE") == r.GetMediaItemInfo_Value(b, "I_FIXEDLANE")
end

local function first_and_last(item)
  local first = r.GetMediaItemInfo_Value(item, "D_POSITION")
  return first, first + r.GetMediaItemInfo_Value(item, "D_LENGTH")
end

-- Two regions of one track that sound one after the other without a pause: moved alone, one of them
-- would leave a gap or a broken crossfade. Second value: they overlap
function shift.beside(a, b)
  local track = r.GetMediaItemTrack(a)
  if a == b or track ~= r.GetMediaItemTrack(b) or not share_a_lane(track, a, b) then
    return false
  end
  local first_a, last_a = first_and_last(a)
  local first_b, last_b = first_and_last(b)
  local common = min(last_a, last_b) - max(first_a, first_b)
  return common > -NEAR, common > NEAR
end

-- why this member cannot be moved by so many seconds beside another region, or nil
local function in_the_way(member, other, seconds)
  local advice = "Select both, then they move together."
  if members.why_not(other) then
    advice = "Move them by hand."
  end
  local touches, overlaps = shift.beside(member.it, other)
  if overlaps then
    return "It is crossfaded with the region next to it. " .. advice
  end
  if touches then
    return "It touches the region next to it, and one of them alone would leave a gap or an overlap. "
      .. advice
  end
  local first, last = first_and_last(other)
  local common = min(member.pos + member.len, last) - max(member.pos, first)
  -- so much longer they would sound together, or shorter
  local change = first < member.pos and -seconds or seconds
  if common + change > SAME then
    return "It would lie over the region next to it. " .. advice
  end
end

-- why the regions of this document cannot be moved by so many seconds, or nil
local function why_not(doc, seconds)
  local is_mine = {}
  for _, member in ipairs(doc.members) do
    is_mine[member.it] = true
  end
  for _, member in ipairs(doc.members) do
    if member.pos + seconds < 0 then
      return #doc.members > 1 and "One of the regions would begin before the start of the project."
        or "The region would begin before the start of the project."
    end
    local track = r.GetMediaItemTrack(member.it)
    for i = 0, r.CountTrackMediaItems(track) - 1 do
      local other = r.GetTrackMediaItem(track, i)
      if
        not is_mine[other]
        and r.GetActiveTake(other)
        and share_a_lane(track, other, member.it)
      then
        local why = in_the_way(member, other, seconds)
        if why then
          return why
        end
      end
    end
  end
end

-- ---------------- Moving ----------------
local function selected_items()
  local selected = {}
  for i = 0, r.CountMediaItems(0) - 1 do
    local item = r.GetMediaItem(0, i)
    if r.IsMediaItemSelected(item) then
      selected[#selected + 1] = item
    end
  end
  return selected
end

-- selects these regions and no others
local function select_only(items)
  r.SelectAllMediaItems(0, false)
  for _, item in ipairs(items) do
    r.SetMediaItemSelected(item, true)
  end
end

-- REAPER's own nudge takes the automation along when it should. It moves what is selected
local function nudge(seconds)
  local NUDGE_BY, POSITION, SECONDS, COPIES = 0, 0, 1, 0
  local is_back = seconds < 0
  r.ApplyNudge(0, NUDGE_BY, POSITION, SECONDS, abs(seconds), is_back, COPIES)
end

-- With ripple editing or grouping switched on, REAPER would also move all regions behind these, or
-- the others of their group. So both are off while `move` runs
local function without_ripple_and_groups(move)
  local ripple
  if is_on(RIPPLE_ALL_TRACKS) then
    ripple = RIPPLE_ALL_TRACKS
  elseif is_on(RIPPLE_PER_TRACK) then
    ripple = RIPPLE_PER_TRACK
  end
  local has_groups = is_on(TOGGLE_GROUPING)
  if ripple then
    r.Main_OnCommand(RIPPLE_OFF, 0)
  end
  if has_groups then
    r.Main_OnCommand(TOGGLE_GROUPING, 0)
  end
  move()
  if has_groups then
    r.Main_OnCommand(TOGGLE_GROUPING, 0)
  end
  if ripple then
    r.Main_OnCommand(ripple, 0)
  end
end

local function move_members(doc, seconds)
  local items = {}
  for i, member in ipairs(doc.members) do
    items[i] = member.it
  end
  r.PreventUIRefresh(1)
  local selected = selected_items()
  without_ripple_and_groups(function()
    select_only(items)
    nudge(seconds)
    select_only(selected)
  end)
  -- where the nudge did not go exactly there
  for _, member in ipairs(doc.members) do
    local wanted = member.pos + seconds
    if abs(r.GetMediaItemInfo_Value(member.it, "D_POSITION") - member.pos - seconds) > 1e-10 then
      r.SetMediaItemInfo_Value(member.it, "D_POSITION", wanted)
    end
  end
  r.PreventUIRefresh(-1)
  r.UpdateArrange()
end

-- Moves all these regions together so many ms earlier (less than 0: later). True, or false and why
function shift.shift(items, ms)
  local doc, why = document.read(items)
  if not doc then
    return false, why
  end
  why = document.blocked(doc)
  if why then
    return false, why
  end
  if document.is_locked(LOCK_MOVING) then
    return false, "Moving regions is locked in REAPER's lock settings."
  end
  local seconds = -(ms or 0) / 1000
  if abs(seconds) < SAME then
    return false, "There is nothing to move."
  end
  why = why_not(doc, seconds)
  if why then
    return false, why
  end
  move_members(doc, seconds)
  return true
end

return shift
