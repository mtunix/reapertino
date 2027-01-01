-- Which regions of a track are there, and which are heard? Only this file reads that from REAPER
-- (C_LANEPLAYS of a region). There are three kinds:
--   hidden      in a track alternative that is not shown. For all commands and panels it is not there.
--               REAPER sees it the same way in most of its own actions, but its "Select all" selects
--               it, and so does a click on a region that is grouped with it
--   not heard   in a lane that is seen, but does not play: another take, or an inactive alternative
--               that is shown. It is there: lists show it and it can be edited
--   heard       all others, also each region of a track without lanes
-- Ask is_heard where silence would be a mistake (bounce, freeze, drums), is_hidden where a region only
-- has to exist (lists, Step Sequencer). See docs/development/track-alternatives.md.
local r = reaper

local M = {}

-- C_LANESCOLLAPSED of a track
local OTHER_LANES_HIDDEN = 2
-- I_FREEMODE of a track
local FIXED_LANES = 2

function M.is_hidden(item)
  return r.GetMediaItemInfo_Value(item, "C_LANEPLAYS") < 0
end

-- Nobody has to ask first whether the track has lanes: without them REAPER says 1 or 2. Muting is
-- another question
function M.is_heard(item)
  return r.GetMediaItemInfo_Value(item, "C_LANEPLAYS") > 0
end

-- the regions of a track without the hidden ones
function M.on_track(track)
  local items = {}
  for i = 0, r.CountTrackMediaItems(track) - 1 do
    local item = r.GetTrackMediaItem(track, i)
    if not M.is_hidden(item) then
      items[#items + 1] = item
    end
  end
  return items
end

-- The lane for a new region that is to be heard: the first one that plays. nil: the track has no lanes,
-- or none of them plays
function M.playing_lane(track)
  if r.GetMediaTrackInfo_Value(track, "I_FREEMODE") ~= FIXED_LANES then
    return nil
  end
  for lane = 0, math.floor(r.GetMediaTrackInfo_Value(track, "I_NUMFIXEDLANES")) - 1 do
    if r.GetMediaTrackInfo_Value(track, "C_LANEPLAYS:" .. lane) > 0 then
      return lane
    end
  end
  return nil
end

-- Before an action of REAPER that works on the selection: its Join would bring hidden regions back
-- into the alternative that is heard
function M.deselect()
  for i = 0, r.CountTracks(0) - 1 do
    local track = r.GetTrack(0, i)
    if r.GetMediaTrackInfo_Value(track, "C_LANESCOLLAPSED") == OTHER_LANES_HIDDEN then
      for k = 0, r.CountTrackMediaItems(track) - 1 do
        local item = r.GetTrackMediaItem(track, k)
        if r.IsMediaItemSelected(item) and M.is_hidden(item) then
          r.SetMediaItemSelected(item, false)
        end
      end
    end
  end
end

-- the selected regions without the hidden ones, `most` at the most
function M.selected(most)
  local items = {}
  for i = 0, r.CountSelectedMediaItems(0) - 1 do
    if #items == most then
      break
    end
    local item = r.GetSelectedMediaItem(0, i)
    if not M.is_hidden(item) then
      items[#items + 1] = item
    end
  end
  return items
end

-- What a track holds: the take of its first region. Hidden ones say it only when no region is shown
function M.first_take(track)
  local first_hidden
  for i = 0, r.CountTrackMediaItems(track) - 1 do
    local item = r.GetTrackMediaItem(track, i)
    local take = r.GetActiveTake(item)
    if take and not M.is_hidden(item) then
      return take
    end
    first_hidden = first_hidden or take
  end
  return first_hidden
end

return M
