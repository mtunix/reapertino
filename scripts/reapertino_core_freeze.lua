-- Freeze, the snowflake in the track header.
-- Part of reapertino_core.lua.
--
-- REAPER keeps the regions and plug-ins inside the track and gives them back. The tracks in a
-- frozen stack only lose their way to the stack and would still use processing power, so they are
-- muted, with a mark to undo exactly that.
local L, core = ...
local r = reaper
local live_loops -- loaded when it is needed first

local all_tracks = core.all_tracks
local run_action, show_hint = core.run_action, core.show_hint

local alternatives = core.load_script("reapertino_alternatives.lua")

local ACTION_FREEZE_TO_STEREO = 41223
local ACTION_UNFREEZE = 41644

-- I_FREEMODE of a track with lanes, as one with alternatives
local FIXED_LANES = 2

-- at a track that was muted because its stack was frozen
local MUTED_KEY = "P_EXT:reapertino_freeze_mute"

-- the kinds of routing in GetTrackNumSends and GetTrackSendInfo_Value
local SENDS = 0
local HARDWARE_OUTPUTS = 1

-- ---------------- Helpers ----------------

local function freeze_count(track)
  return r.GetMediaTrackInfo_Value(track, "I_FREEZECOUNT")
end

local function is_inside(track, stack)
  local parent = r.GetParentTrack(track)
  while parent do
    if parent == stack then
      return true
    end
    parent = r.GetParentTrack(parent)
  end
  return false
end

local function tracks_inside(stack)
  local list = {}
  for _, track in ipairs(all_tracks()) do
    if is_inside(track, stack) then
      list[#list + 1] = track
    end
  end
  return list
end

-- Does it, or a track in it, also feed a track outside of the stack, a reverb for example? Muting
-- would take that away
local function feeds_tracks_outside(track, stack)
  for _, source in ipairs(all_tracks()) do
    if source == track or is_inside(source, track) then
      if r.GetTrackNumSends(source, HARDWARE_OUTPUTS) > 0 then
        return true
      end
      for i = 0, r.GetTrackNumSends(source, SENDS) - 1 do
        local target = r.GetTrackSendInfo_Value(source, SENDS, i, "P_DESTTRACK")
        if target ~= stack and not is_inside(target, stack) then
          return true
        end
      end
    end
  end
  return false
end

local function has_items(track)
  if #core.items_on_track(track) > 0 then
    return true
  end
  for _, child in ipairs(tracks_inside(track)) do
    if #core.items_on_track(child) > 0 then
      return true
    end
  end
  return false
end

local function is_muted(track)
  return r.GetMediaTrackInfo_Value(track, "B_MUTE") ~= 0
end

local function direct_children(stack)
  local children = {}
  for _, track in ipairs(tracks_inside(stack)) do
    if r.GetParentTrack(track) == stack then
      children[#children + 1] = track
    end
  end
  return children
end

-- Would a region of the track, or of a track in it, be in the frozen file? Without one REAPER shows a
-- window "Nothing to render!"
local function has_something_to_play(track)
  if is_muted(track) then
    return false
  end
  local has_lanes = r.GetMediaTrackInfo_Value(track, "I_FREEMODE") == FIXED_LANES
  for _, item in ipairs(core.items_on_track(track)) do
    local plays = not has_lanes or r.GetMediaItemInfo_Value(item, "C_LANEPLAYS") > 0
    if plays and r.GetMediaItemInfo_Value(item, "B_MUTE") == 0 then
      return true
    end
  end
  for _, child in ipairs(direct_children(track)) do
    if has_something_to_play(child) then
      return true
    end
  end
  return false
end

local function is_muted_by_us(track)
  local _, mark = r.GetSetMediaTrackInfo_String(track, MUTED_KEY, "", false)
  return mark ~= ""
end

-- ---------------- Freezing and unfreezing ----------------

local function mute_children(stack)
  for _, child in ipairs(direct_children(stack)) do
    if not is_muted(child) and not feeds_tracks_outside(child, stack) then
      r.SetMediaTrackInfo_Value(child, "B_MUTE", 1)
      r.GetSetMediaTrackInfo_String(child, MUTED_KEY, "1", true)
    end
  end
end

local function unmute_children(stack)
  local children = direct_children(stack)
  local all_muted, any_marked = true, false
  for _, child in ipairs(children) do
    all_muted = all_muted and is_muted(child)
    any_marked = any_marked or is_muted_by_us(child)
  end
  -- no marks and every one muted: muted by hand after freezing, or the frozen file would be silent
  local unmute_all = all_muted and not any_marked
  for _, child in ipairs(children) do
    if unmute_all or is_muted_by_us(child) then
      r.SetMediaTrackInfo_Value(child, "B_MUTE", 0)
    end
    r.GetSetMediaTrackInfo_String(child, MUTED_KEY, "", true)
  end
end

-- false when REAPER did nothing
local function freeze_track(track)
  local before = freeze_count(track)
  r.SetOnlyTrackSelected(track)
  live_loops = live_loops or core.load_script("reapertino_live_link.lua")
  live_loops.without_cells(function()
    run_action(ACTION_FREEZE_TO_STEREO)
  end)
  if freeze_count(track) == before then
    return false
  end
  -- REAPER 7.18 puts the frozen region into the lane of an inactive track alternative
  if r.CountTrackMediaItems(track) > 0 then
    alternatives.put_into_active(r.GetTrackMediaItem(track, 0))
  end
  mute_children(track)
  return true
end

local function unfreeze_track(track)
  local before = freeze_count(track)
  r.SetOnlyTrackSelected(track)
  run_action(ACTION_UNFREEZE)
  local after = freeze_count(track)
  if after == before then
    return false
  end
  -- a track may be frozen several times
  if after == 0 then
    unmute_children(track)
  end
  return true
end

-- those of the tracks where there is something to do; also: was one left out because it has no
-- regions, or because none is heard?
local function tracks_to_change(tracks, unfreeze)
  local chosen = {}
  for _, track in ipairs(tracks) do
    chosen[track] = true
  end
  local function is_inside_chosen_stack(track)
    local parent = r.GetParentTrack(track)
    while parent do
      if chosen[parent] then
        return true
      end
      parent = r.GetParentTrack(parent)
    end
    return false
  end

  local list, any_empty, any_silent = {}, false, false
  for _, track in ipairs(tracks) do
    local is_frozen = freeze_count(track) > 0
    if unfreeze then
      if is_frozen then
        list[#list + 1] = track
      end
    -- the stack around it freezes it as well
    elseif not is_frozen and not is_inside_chosen_stack(track) then
      if has_something_to_play(track) then
        list[#list + 1] = track
      elseif has_items(track) then
        any_silent = true
      else
        any_empty = true
      end
    end
  end
  return list, any_empty, any_silent
end

-- unfreeze: false freezes the selected tracks, true unfreezes them. nil is the button in the track
-- header: the track under the mouse, or all selected ones when it is one of them (as with Mute),
-- and the state of that track decides
function L.freeze(unfreeze)
  local clicked
  if unfreeze == nil then
    -- REAPER does not say which button of the theme it is
    local place
    clicked, place = r.GetThingFromPoint(r.GetMousePosition())
    if not clicked or not place:find("^tcp") then
      core.suppress_undo_step()
      return
    end
  end
  if core.is_recording() then
    show_hint("Not while recording")
    return
  end
  local selected = core.selected_tracks()
  local tracks = selected
  if clicked and not r.IsTrackSelected(clicked) then
    tracks = { clicked }
  end
  if #tracks == 0 then
    show_hint("Select a track first")
    return
  end
  if clicked then
    unfreeze = freeze_count(clicked) > 0
  end

  local to_change, any_empty, any_silent = tracks_to_change(tracks, unfreeze)
  if #to_change == 0 then
    if any_silent then
      show_hint("There is nothing to freeze: the track or its regions are muted")
    elseif any_empty then
      show_hint("There are no regions to freeze")
    elseif unfreeze then
      show_hint("This track is not frozen")
    else
      show_hint("This track is frozen already")
    end
    return
  end

  core.undo_step(unfreeze and "Unfreeze track" or "Freeze track", function()
    local changed = false
    for _, track in ipairs(to_change) do
      local done
      if unfreeze then
        done = unfreeze_track(track)
      else
        done = freeze_track(track)
      end
      changed = changed or done
    end
    for _, track in ipairs(all_tracks()) do
      r.SetTrackSelected(track, false)
    end
    for _, track in ipairs(selected) do
      r.SetTrackSelected(track, true)
    end
    return changed
  end)
  -- the button changes at once
  core.load_script("reapertino_track_icons.lua").update()
end
