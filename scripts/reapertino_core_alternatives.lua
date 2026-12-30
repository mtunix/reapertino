-- Track alternatives: the commands. What an alternative is and how it is kept stands in
-- reapertino_alternatives.lua.
-- Part of reapertino_core.lua.
--
-- A command works on all selected tracks, each with its own alternatives: so the microphones of a
-- drum kit change together. The button in the track header works on the track it belongs to.
local L, core = ...
local r = reaper

local alternatives = core.load_script("reapertino_alternatives.lua")
local undo_step, show_hint = core.undo_step, core.show_hint

local NONE = "This track has no alternatives"
local SWITCH = "Switch track alternative" -- the undo step

-- ---------------- Helpers ----------------

-- the letter in the track header changes at once
local function update_headers()
  r.TrackList_AdjustWindows(false)
  core.load_script("reapertino_track_icons.lua").update()
end

-- Those of the tracks whose alternatives may be changed now, and why others may not
local function changeable(tracks)
  local list, reason = {}, nil
  for _, track in ipairs(tracks) do
    local refusal = alternatives.refusal(track)
    if refusal then
      reason = reason or refusal
    else
      list[#list + 1] = track
    end
  end
  return list, reason
end

-- Says beside the mouse which one is active now: the header has only room for a letter
local function show_active_name(step, tracks)
  local names, is_named = {}, {}
  for _, track in ipairs(tracks) do
    local name = alternatives.active_name(track)
    if name and not is_named[name] then
      is_named[name] = true
      names[#names + 1] = name
    end
  end
  if step == SWITCH and #names > 0 then
    show_hint("Alternative: " .. table.concat(names, ", "))
  end
end

-- Runs change(track) for each track as one undo step. It returns false when it did nothing, and
-- perhaps a text that says why. When nothing at all was changed there is no step and the first such
-- text is shown
local function change_tracks(step, tracks, change)
  if core.is_recording() then
    show_hint("Not while recording")
    return
  end
  if #tracks == 0 then
    show_hint("Select a track first")
    return
  end
  local list, reason = changeable(tracks)
  local any_changed = false
  if #list > 0 then
    undo_step(step, function()
      for _, track in ipairs(list) do
        local result, text = change(track)
        if result == false then
          reason = reason or text
        else
          any_changed = true
        end
      end
      return any_changed
    end)
  end
  if any_changed then
    update_headers()
    show_active_name(step, list)
  elseif reason then
    show_hint(reason)
  else
    core.suppress_undo_step()
  end
end

local function other_places(all)
  local places = {}
  for place in ipairs(all.names) do
    if place ~= all.active then
      places[place] = true
    end
  end
  return places
end

-- which(all) chooses the places. Locked regions are there to stay
local function delete_places(step, tracks, which)
  change_tracks(step, tracks, function(track)
    local all = alternatives.read(track)
    if not all then
      return false, NONE
    end
    local places = which(all)
    if alternatives.has_locked_region(track, places) then
      return false, "There are locked regions in it. Unlock them first."
    end
    return alternatives.delete(track, places)
  end)
end

-- ---------------- What can be done, for some tracks ----------------

local actions = {}

function actions.new(tracks)
  change_tracks("New track alternative", tracks, alternatives.new)
end

function actions.duplicate(tracks)
  local groups = alternatives.new_groups()
  change_tracks("Duplicate track alternative", tracks, function(track)
    alternatives.duplicate(track, groups)
  end)
end

-- direction: 1 or -1
function actions.step(tracks, direction)
  change_tracks(SWITCH, tracks, function(track)
    if not alternatives.read(track) then
      return false, NONE
    end
    return alternatives.step(track, direction)
  end)
end

function actions.activate(tracks, place)
  change_tracks(SWITCH, tracks, function(track)
    return alternatives.activate(track, place)
  end)
end

function actions.delete(tracks)
  delete_places("Delete track alternative", tracks, function(all)
    return { [all.active] = true }
  end)
end

function actions.delete_inactive(tracks)
  delete_places("Delete inactive track alternatives", tracks, other_places)
end

-- shows or hides the inactive ones. The first track that has some decides
function actions.toggle_inactive(tracks)
  local show
  for _, track in ipairs(tracks) do
    local all = alternatives.read(track)
    if all and show == nil then
      show = not all.are_shown
    end
  end
  local step = show and "Show inactive track alternatives" or "Hide inactive track alternatives"
  change_tracks(step, tracks, function(track)
    if not alternatives.read(track) then
      return false, NONE
    end
    return alternatives.show(track, show)
  end)
end

local function rename_active(tracks, name)
  change_tracks("Rename track alternative", tracks, function(track)
    local all = alternatives.read(track)
    -- a window was open for a while
    return all ~= nil and alternatives.rename(track, all.active, name)
  end)
end

local function first_with_alternatives(tracks)
  for _, track in ipairs(tracks) do
    local all = alternatives.read(track)
    if all then
      return track, all
    end
  end
end

-- asks for a name
function actions.rename(tracks)
  local list, reason = changeable(tracks)
  local _, all = first_with_alternatives(list)
  if not all then
    show_hint(reason or #tracks == 0 and "Select a track first" or NONE)
    return
  end
  local old_name = all.names[all.active]
  local options = "Name:,extrawidth=180,separator=\n"
  local ok, name = r.GetUserInputs("Rename track alternative", 1, options, old_name)
  if not ok then
    core.suppress_undo_step()
    return
  end
  local still_there = {}
  for _, track in ipairs(list) do
    if r.ValidatePtr2(0, track, "MediaTrack*") then
      still_there[#still_there + 1] = track
    end
  end
  rename_active(still_there, name)
end

-- takes the name of the first region, a selected one before all others
function actions.rename_by_region(tracks)
  local track, all = first_with_alternatives(tracks)
  if not all then
    show_hint(NONE)
    return
  end
  local take
  for _, item in ipairs(alternatives.items(track, all.active)) do
    local is_first_choice = r.IsMediaItemSelected(item)
    if r.GetActiveTake(item) and (is_first_choice or not take) then
      take = r.GetActiveTake(item)
      if is_first_choice then
        break
      end
    end
  end
  if not take then
    show_hint("There is no region with a name")
    return
  end
  rename_active(tracks, r.GetTakeName(take))
end

-- ---------------- The commands ----------------

-- what: the name of one of the actions above. For the keys and the menus: the selected tracks
function L.alternative(what, value)
  actions[what](core.selected_tracks(), value)
end

-- a "|" begins a new entry, and some signs at the start have a meaning
local function menu_text(name)
  return (name:gsub("|", "/"):gsub("^([#!<>])", " %1"):gsub("&", "&&"))
end

-- Shows the menu of one track at the mouse and does what is chosen for all the tracks
local function show_menu(track, tracks)
  local all = alternatives.read(track)
  local entries, choices = {}, {}
  local function add(title, choice, value)
    entries[#entries + 1] = title
    choices[#choices + 1] = { choice, value }
  end
  add("New", "new")
  add("Duplicate", "duplicate")
  if all then
    add("Rename...", "rename")
    add("Rename by Region|", "rename_by_region")
    for place, name in ipairs(all.names) do
      local tick = place == all.active and "!" or ""
      local line = place == #all.names and "|" or ""
      add(tick .. menu_text(name) .. line, "activate", place)
    end
    add((all.are_shown and "!" or "") .. "Show Inactive|", "toggle_inactive")
    add("Delete Active", "delete")
    add("Delete Inactive", "delete_inactive")
  end
  gfx.x, gfx.y = r.GetMousePosition()
  local choice = choices[math.floor(gfx.showmenu(table.concat(entries, "|")))]
  if not choice then
    core.suppress_undo_step()
    return
  end
  actions[choice[1]](tracks, choice[2])
end

-- the button with the letter in the track header: the track under the mouse, and all selected ones
-- when it is one of them, as with Mute
function L.alternatives_click()
  local track, place = r.GetThingFromPoint(r.GetMousePosition())
  if not track or not place:find("^tcp") then
    core.suppress_undo_step()
    return
  end
  local tracks = r.IsTrackSelected(track) and core.selected_tracks() or { track }
  show_menu(track, tracks)
end

-- the same menu for the selected tracks, for a list that is too narrow for the button
function L.alternatives_menu()
  local tracks = core.selected_tracks()
  if #tracks == 0 then
    show_hint("Select a track first")
    return
  end
  local track = first_with_alternatives(tracks) or tracks[1]
  show_menu(track, tracks)
end
