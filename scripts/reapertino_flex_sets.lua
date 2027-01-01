-- Which regions belong together? A part of the Flex engine (reapertino_flex_engine.lua).
--
-- Those of different tracks that sound at the same time, for more than a tenth of a second or half
-- of the shorter one, and so on through others. Neighbours on one track never do, whatever their
-- crossfade.
-- What was flexed together comes in by itself when only one of them is selected, or it would leave
-- the others behind: the same id in the memory, the same rule. A copy has the same id too, but it
-- is another region: the copies of a set are a set of their own. Those that were moved away from
-- the others or have no marker of Flex left are regions of their own now. The locked ones do come
-- in, F.blocked says it then. Regions of a track alternative that is not shown do not: the one that
-- is shown may hold copies of them, and those go with the others.
-- This only sees the regions. When their hits are known, reapertino_flex_players.lua tells the
-- microphones of one take from other players.
local r = reaper
local part = ... -- gives another part of the engine, see reapertino_flex_engine.lua
local members = part("member")
local memory = part("memory")
local follow = part("follow")
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
local hidden_regions = dofile(HERE .. "reapertino_hidden_regions.lua")
local sets = {}
local max, min, abs = math.max, math.min, math.abs

-- so many seconds from the others a region has been moved away
local MOVED_AWAY = 0.1
-- regions that sound together for longer than this belong together
local LONG_ENOUGH = 0.1

-- ---------------- What the user said ----------------
-- with=X: the regions with the same X are one take. apart=X: they are too, and no other one belongs
-- to them. Stays when Flex is removed
local WORD_KEY = "P_EXT:reapertino_flex_take"

function sets.say(item, word, name)
  r.GetSetMediaItemInfo_String(item, WORD_KEY, word .. "=" .. name, true)
end

local function said_about(item)
  local _, text = r.GetSetMediaItemInfo_String(item, WORD_KEY, "", false)
  return (text or ""):match("^(%a+)=(%w+)$")
end

-- true: the user wants these two together, false: apart, nil: nobody said anything
function sets.wanted_together(a, b)
  if a.said_name and a.said_name == b.said_name then
    return true
  end
  if a.said == "apart" or b.said == "apart" then
    return false
  end
end

-- ---------------- Regions ----------------
-- the name of the set in which a region was flexed, or nil
local function set_id(item)
  local take = r.GetActiveTake(item)
  if not take then
    return nil
  end
  local text = memory.text_in(take)
  return text ~= "" and text:match("[|;]id=(%w+)") or nil
end

-- what matters here of a region. number: its place in the list
function sets.region(item, number)
  local first = r.GetMediaItemInfo_Value(item, "D_POSITION")
  local region = {
    item = item,
    number = number,
    first = first,
    last = first + r.GetMediaItemInfo_Value(item, "D_LENGTH"),
    track = r.GetMediaItemTrack(item),
    id = set_id(item),
  }
  region.said, region.said_name = said_about(item)
  return region
end

-- for how long two regions sound at the same time
local function common_time(a, b)
  return min(a.last, b.last) - max(a.first, b.first)
end

local function shorter_length(a, b)
  return min(a.last - a.first, b.last - b.first)
end

-- are they on different tracks, and do they sound together for long enough?
function sets.sound_together(a, b)
  local both = common_time(a, b)
  return a.track ~= b.track
    and (both > LONG_ENOUGH + 1e-9 or both >= shorter_length(a, b) / 2 - 1e-9)
end

-- ---------------- Copies ----------------
-- how surely a region is the one that was flexed, and no copy: 0 it kept its GUID and its track, 1
-- only the track, 2 only the GUID, 3 neither. On a lane that does not play: 4 more, there the
-- copy that plays takes its place
local function originality(region, text)
  local rank = hidden_regions.is_heard(region.item) and 0 or 4
  if region.guid ~= members.item_guid(region.item) then
    rank = rank + 1
  end
  if text:match(";track=(%w+)") ~= members.track_guid(region.track) then
    rank = rank + 2
  end
  return rank
end

-- Which ones with the same id are the regions themselves, and which are copies? Two that come from
-- the same region and sound at the same time: one is a copy. The one that kept its GUID and its
-- track is the region itself. The other pieces of a split sound at another time, so they are not
-- copies. Several copies: the first one of each region is one set, the second ones the next, in the
-- order of the tracks. Writes kin into each region: the same kin, the same set.
-- Also guid: that of the region it comes from
function sets.find_kin(regions)
  local sorted = {}
  for _, region in ipairs(regions) do
    if region.id then
      local text = memory.text_in(r.GetActiveTake(region.item))
      region.guid = text:match(";me=(%w+)")
      region.rank = originality(region, text)
      region.track_number = r.GetMediaTrackInfo_Value(region.track, "IP_TRACKNUMBER")
      sorted[#sorted + 1] = region
    end
  end
  table.sort(sorted, function(a, b)
    if a.rank ~= b.rank then
      return a.rank < b.rank
    end
    if a.track_number ~= b.track_number then
      return a.track_number < b.track_number
    end
    if a.first ~= b.first then
      return a.first < b.first
    end
    return a.number < b.number
  end)

  local by_kin = {}
  -- is there a region in this set that comes from the same one and sounds at the same time?
  local function has_twin(kin, region)
    for _, other in ipairs(by_kin[kin] or {}) do
      if
        region.guid
        and other.guid == region.guid
        and common_time(region, other) > shorter_length(region, other) / 2
      then
        return true
      end
    end
    return false
  end
  for _, region in ipairs(sorted) do
    local copy = 0
    while has_twin(region.id .. "/" .. copy, region) do
      copy = copy + 1
    end
    region.kin = region.id .. "/" .. copy
    by_kin[region.kin] = by_kin[region.kin] or {}
    table.insert(by_kin[region.kin], region)
  end
end

-- the time at which the set of a region begins, and how many regions there were when it was flexed.
-- nil when it is a region of its own now
local function beginning_of_set(item)
  local m = members.load(item)
  if not m or not m.memory or not m.memory.ends then
    return nil
  end
  local is_ours = follow.take_over(m)
  if m.all_gone then
    return nil
  end
  local first = m.memory.ends[1]
  if is_ours then
    return m.pos + m.base_place_now(first) / m.rate, m.memory.of
  end
  return m.pos + m.place_now(first) / m.speed, m.memory.of
end

-- ---------------- Frozen tracks ----------------
-- one region of a frozen track, as REAPER keeps it in the state of the track: is it one of this set?
-- One that sounds at another time, or comes from a region that is here, is only a copy
local function belongs_to(chunk, id, set)
  if not chunk:find("id=" .. id, 1, true) then
    return false
  end
  local pos = tonumber(chunk:match("POSITION ([%d%.%-]+)"))
  local length = tonumber(chunk:match("LENGTH ([%d%.]+)"))
  local guid = chunk:match(";me=(%w+)")
  return pos
    and length
    and pos < set.last
    and pos + length > set.first
    and not (guid and set.guids[guid])
end

-- is one more of this set in the frozen part of a track? Only asked when one is missing
local function has_frozen_one(set)
  local id = set.kin:match("^%w+")
  for i = 0, r.CountTracks(0) - 1 do
    local track = r.GetTrack(0, i)
    if r.GetMediaTrackInfo_Value(track, "I_FREEZECOUNT") > 0 then
      local _, state = r.GetTrackStateChunk(track, "", false)
      local at = state:find("id=" .. id, 1, true) and state:find("<ITEM", 1, true)
      while at do
        local next_one = state:find("<ITEM", at + 5, true)
        if belongs_to(state:sub(at, (next_one or #state + 1) - 1), id, set) then
          return true
        end
        at = next_one
      end
    end
  end
  return false
end

-- ---------------- Sets ----------------
-- the last answer: {stamp, sets, why}. It is the same one as long as nothing changed
local last_answer

-- after somebody changed something without an undo step yet
function sets.forget()
  last_answer = nil
end

-- the values that the answer depends on
local function stamp_of(items, answer)
  local stamp = { r.EnumProjects(-1), r.GetProjectStateChangeCount(0) }
  local function add(item)
    if r.ValidatePtr2(0, item, "MediaItem*") then
      stamp[#stamp + 1] = item
      stamp[#stamp + 1] = r.GetMediaItemInfo_Value(item, "D_POSITION")
      stamp[#stamp + 1] = r.GetMediaItemInfo_Value(item, "D_LENGTH")
      stamp[#stamp + 1] = hidden_regions.is_hidden(item)
      stamp[#stamp + 1] = hidden_regions.is_heard(item)
      stamp[#stamp + 1] = r.GetActiveTake(item) or false
    end
  end
  for _, item in ipairs(items or {}) do
    add(item)
  end
  for _, set in ipairs(answer or {}) do
    for _, item in ipairs(set.added) do
      add(item)
    end
  end
  return stamp
end

function sets.same_values(a, b)
  if #a ~= #b then
    return false
  end
  for i, value in ipairs(a) do
    if b[i] ~= value then
      return false
    end
  end
  return true
end

-- The selected regions that can be flexed, and behind them those with the same ids, but none in a
-- track alternative that is hidden: its copy that is heard stands for it. Second value: why the
-- first one left out cannot be flexed
local function gather(items)
  local regions, seen, ids, why = {}, {}, {}, nil
  local function take(item, chosen)
    local region = sets.region(item, #regions + 1)
    region.chosen = chosen
    regions[#regions + 1] = region
    return region
  end
  for _, item in ipairs(items or {}) do
    if not seen[item] and r.ValidatePtr2(0, item, "MediaItem*") then
      seen[item] = true
      local reason = members.why_not(item)
      if reason then
        why = why or reason
      else
        local region = take(item, true)
        if region.id then
          ids[region.id] = true
        end
      end
    end
  end
  if next(ids) then
    for i = 0, r.CountMediaItems(0) - 1 do
      local item = r.GetMediaItem(0, i)
      if not seen[item] and not hidden_regions.is_hidden(item) then
        local id = set_id(item)
        if id and ids[id] and not members.why_not(item) then
          take(item, false)
        end
      end
    end
  end
  return regions, why
end

-- do these two belong to one set?
local function belong_together(a, b)
  if not sets.sound_together(a, b) or sets.wanted_together(a, b) == false then
    return false
  end
  if a.chosen and b.chosen then
    return true
  end
  return a.set_begins
    and b.set_begins
    and a.kin == b.kin
    and abs(a.set_begins - b.set_begins) < MOVED_AWAY
end

-- Puts regions together, also through others. Gives a function: number of a region -> the number of
-- the first one of its set
local function join(regions)
  local leader = {}
  for i = 1, #regions do
    leader[i] = i
  end
  local function leader_of(i)
    while leader[i] ~= i do
      leader[i] = leader[leader[i]]
      i = leader[i]
    end
    return i
  end

  local by_time = { table.unpack(regions) }
  table.sort(by_time, function(a, b)
    if a.first ~= b.first then
      return a.first < b.first
    end
    return a.number < b.number
  end)
  local sounding = {} -- those that still sound where the next one begins
  for _, region in ipairs(by_time) do
    local still = { region }
    for _, other in ipairs(sounding) do
      if other.last > region.first then
        still[#still + 1] = other
        if belong_together(region, other) then
          -- the first selected one leads
          local i, j = leader_of(region.number), leader_of(other.number)
          leader[max(i, j)] = min(i, j)
        end
      end
    end
    sounding = still
  end
  return leader_of
end

-- A set is a list of regions with
--   added         those that came in by themselves
--   frozen        true when one more is on a frozen track
--   first, last   the time it covers
--   kin, of       see find_kin; how many regions there were when it was flexed
--   guids         [GUID] = true, of the regions that were flexed
local function new_set(region)
  return { added = {}, frozen = false, first = region.first, last = region.last, guids = {} }
end

local function put_into(set, region)
  set[#set + 1] = region.item
  set.first, set.last = min(set.first, region.first), max(set.last, region.last)
  if not region.chosen then
    set.added[#set.added + 1] = region.item
  end
  if region.set_size and region.kin then
    set.kin = set.kin or region.kin
    if region.guid then
      set.guids[region.guid] = true
    end
    set.of = max(set.of or 0, region.set_size)
  end
end

-- The sets of these regions, in the order of the selection: a list of lists of regions. Second
-- value: why the first one left out cannot be flexed. As long as nothing changed it is the very same
-- list again: ask as often as you like
function sets.find(items)
  if last_answer then
    if sets.same_values(stamp_of(items, last_answer.sets), last_answer.stamp) then
      return last_answer.sets, last_answer.why
    end
  end

  local regions, why = gather(items)
  sets.find_kin(regions)
  for _, region in ipairs(regions) do
    if region.id then
      region.set_begins, region.set_size = beginning_of_set(region.item)
    end
  end
  local leader_of = join(regions)
  local found, by_leader = {}, {}
  -- the selected ones come first in the list
  for i, region in ipairs(regions) do
    local leader = leader_of(i)
    if not by_leader[leader] and region.chosen then
      by_leader[leader] = new_set(region)
      found[#found + 1] = by_leader[leader]
    end
    if by_leader[leader] then
      put_into(by_leader[leader], region)
    end
  end
  for _, set in ipairs(found) do
    if set.kin and #set < set.of then
      set.frozen = has_frozen_one(set)
    end
  end
  last_answer = { stamp = stamp_of(items, found), sets = found, why = why }
  return found, why
end

return sets
