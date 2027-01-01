-- The regions of inactive track alternatives, as long as these are not shown: for all commands and
-- panels they are not there. REAPER sees it the same way in most of its own actions, but its "Select
-- all" selects them, and so does a click on a region that is grouped with one. See
-- docs/development/track-alternatives.md.
local r = reaper

local M = {}

-- C_LANESCOLLAPSED of a track
local OTHER_LANES_HIDDEN = 2

function M.is_hidden(item)
  return r.GetMediaItemInfo_Value(item, "C_LANEPLAYS") < 0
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
