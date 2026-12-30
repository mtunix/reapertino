-- Follow Track Stacks: a stack that is opened or closed in the track list does the same in the
-- mixer, and the other way round. reapertino_control_bar_state.lua, which runs in the background,
-- calls look() several times a second; the command in the right-click menu of the mixer
-- (reapertino_core_tracks.lua) calls switch(). Without that helper nothing follows.
--
-- REAPER keeps two states for a folder and has no option that links them:
--   track list   I_FOLDERCOMPACT can be read and set.
--   mixer        stands only in the text of the track (GetTrackStateChunk), as the second number of
--                BUSCOMP. Action 41665 changes it, but makes an undo step, marks the project as
--                changed and works on the selected tracks. The text written back does none of that,
--                and the plug-ins run on. But when REAPER is just working on the stack, one block of
--                its sound is missing: a gap of 12 ms at 512 samples, measured 2 times out of 100, and
--                every second time with a text of 1 MB.
-- So the mixer waits while the project plays, see has_to_wait. The track list follows at once.
--
-- The text of a track with big plug-ins is long, so it is never read just to have a look. What can be
-- asked for next to nothing is how wide a strip is: a subtrack is 0 pixels wide while its stack is
-- closed in the mixer. Only when that, or the state in the track list, is not what it was, is the
-- text of that one stack read.
--
-- Which side counts when the two differ: the one that has changed. The track list, when nobody saw
-- the change: in a project that was just opened, in a new stack, after switching this on. For Undo
-- see mixer_was_first.
local r = reaper

local M = {}

local SAVED, SAVED_SWITCH = "ReaPertino", "follow_stacks"
-- a command of ours has just changed the track list, for the helper in the background
local LIVE, LIVE_COMMAND = "ReaPertinoLive", "StacksByCommand"

-- I_FOLDERCOMPACT. In between is 1, small subtracks: that is open, too
local LIST_OPEN, LIST_CLOSED = 0, 2
local FIRST_TRACK_OF_STACK = 1 -- I_FOLDERDEPTH
local MIXER_STATE = "(\nBUSCOMP %-?%d+ )(%-?%d+)"
local PLAYING = 1 -- bit of GetPlayState, also while it records
local SILENCE = 0.0001 -- -80 dB
local LONGEST_FADE = 5 -- seconds
-- CSurf_OnScroll moves the track list in steps of this many pixels (measured)
local SCROLL_STEP = 8
local PAUSE_BETWEEN_SEARCHES = 2 -- seconds

function M.on()
  return r.GetExtState(SAVED, SAVED_SWITCH) ~= "0"
end

local function track_value(track, name)
  return r.GetMediaTrackInfo_Value(track, name)
end

-- ---------------- What is known ----------------

-- The stacks of the project in front, nil: not looked at yet.
--   [GUID] = { track, subtrack: the first one that the mixer may show, or nil
--     closed     on both sides at the last look
--     confirmed  the mixer side is known to be so, too
--     followed   we have changed one side of it: older undo steps can hold two different ones
--     misleading the width of the subtrack says this, but the text does not (another option of the
--                mixer hides it, or the mixer lies behind another window in the docker)
--     was_visible could the mixer show it at the last look?
--     is_late    the mixer has to follow, but waits
--     waits_since the project stands still, but the stack still sounds since then }
local stacks
local next_search = 0
-- at the last look: project, changes, tracks, undo, redo
local seen = {}
-- the undo steps that changed the mixer side: [name] = true. Learnt, because REAPER translates them
local mixer_steps = {}

local function forget()
  stacks, seen = nil, {}
end

local function set_list(track, open)
  r.SetMediaTrackInfo_Value(track, "I_FOLDERCOMPACT", open and LIST_OPEN or LIST_CLOSED)
end

local function closed_in_list(stack)
  return track_value(stack.track, "I_FOLDERCOMPACT") == LIST_CLOSED
end

-- what the strips say, nil when they cannot: the mixer or the stack itself is hidden
local function looks_closed_in_mixer(stack)
  if not stack.subtrack or track_value(stack.track, "I_MCPW") == 0 then
    return nil
  end
  return track_value(stack.subtrack, "I_MCPW") == 0
end

local function find_stacks(project)
  local known = stacks or {}
  stacks = {}
  local around = {} -- the stacks that the present track is in, the innermost at the end
  for i = 0, r.CountTracks(project) - 1 do
    local track = r.GetTrack(project, i)
    local parent = around[#around]
    if parent and not parent.subtrack and track_value(track, "B_SHOWINMIXER") == 1 then
      parent.subtrack = track
    end
    local depth_change = track_value(track, "I_FOLDERDEPTH")
    if depth_change == FIRST_TRACK_OF_STACK then
      local guid = r.GetTrackGUID(track)
      local stack = known[guid] or {}
      -- the same file opened once more
      if stack.track ~= track then
        stack.confirmed = false
      end
      stack.track, stack.subtrack = track, nil
      if stack.closed == nil then
        stack.closed = closed_in_list(stack)
      end
      stacks[guid] = stack
      around[#around + 1] = stack
    end
    for _ = depth_change, -1 do
      around[#around] = nil
    end
  end
end

-- ---------------- Undo ----------------

-- A step holds the project as it was right after the user's click, before the other side has followed.
-- When Undo or Redo go back there, the two sides differ again.

local function undo_is_on()
  local _, megabytes = r.get_config_var_string("undomaxmem")
  return tonumber(megabytes) ~= 0
end

-- Does the present state come out of the undo history? A new step would have ended Redo. Our commands
-- make none, they say so
local function came_with_undo(present)
  if r.HasExtState(LIVE, LIVE_COMMAND) then
    return false
  end
  if present.redo then
    return true
  end
  -- Redo up to the end
  return seen.redo ~= nil and seen.redo == present.undo
end

-- Did the last click change the mixer? present: see look
local function mixer_was_first(stack, list_has_changed, present)
  if present.came_with_undo then
    return mixer_steps[present.undo] == true
  end
  return not list_has_changed and stack.confirmed
end

-- ---------------- The place of the list and the mixer ----------------

-- the track itself, or the outermost stack around it that is closed in the list
local function visible_instead_of(track)
  local visible = track
  local parent = r.GetParentTrack(track)
  while parent do
    if track_value(parent, "I_FOLDERCOMPACT") == LIST_CLOSED then
      visible = parent
    end
    parent = r.GetParentTrack(parent)
  end
  return visible
end

-- the first track of the list that can be seen, and where it stands
local function top_of_list(project)
  for i = 0, r.CountTracks(project) - 1 do
    local track = r.GetTrack(project, i)
    local y, height = track_value(track, "I_TCPY"), track_value(track, "I_TCPH")
    if height > 0 and r.IsTrackVisible(track, false) and y + height > 0 then
      return track, y
    end
  end
end

local function keep_top_of_list(track, y)
  local visible = visible_instead_of(track)
  if visible ~= track then
    y = 0
  end
  local steps = (track_value(visible, "I_TCPY") - y) / SCROLL_STEP
  steps = math.floor(steps + 0.5)
  if steps ~= 0 then
    r.CSurf_OnScroll(0, steps)
  end
end

local function keep_left_of_mixer(track)
  local strip = track
  while strip and track_value(strip, "I_MCPW") == 0 do
    strip = r.GetParentTrack(strip)
  end
  if strip and r.GetMixerScroll() ~= strip then
    r.SetMixerScroll(strip)
  end
end

-- ---------------- Following ----------------

-- The text of the track, and is it closed in the mixer? The flag "for undo" keeps REAPER from
-- setting up the plug-ins again when the text is written back
local FOR_UNDO = true

local function read_mixer_side(stack)
  local ok, text = r.GetTrackStateChunk(stack.track, "", FOR_UNDO)
  local _, state = text:match(MIXER_STATE)
  if not ok or not state then
    return nil
  end
  return text, state ~= "0"
end

local function write_mixer_side(stack, text, closed)
  local new_text = text:gsub(MIXER_STATE, closed and "%11" or "%10", 1)
  return r.SetTrackStateChunk(stack.track, new_text, FOR_UNDO)
end

-- Would a gap in the sound of the stack be heard? Behind the stop its echoes fade out, but somebody
-- may also play through it all the time
local function has_to_wait(stack)
  if r.GetPlayState() & PLAYING ~= 0 then
    stack.waits_since = nil
    return true
  end
  local peak = math.max(r.Track_GetPeakInfo(stack.track, 0), r.Track_GetPeakInfo(stack.track, 1))
  if peak < SILENCE then
    return false
  end
  local now = r.time_precise()
  stack.waits_since = stack.waits_since or now
  return now - stack.waits_since < LONGEST_FADE
end

local function has_to_be_read(stack, present)
  local in_list, looks_closed = closed_in_list(stack), looks_closed_in_mixer(stack)
  if in_list ~= stack.closed then
    if looks_closed ~= in_list or looks_closed == stack.misleading then
      return true
    end
    -- the user has done the same on the other side
    stack.closed = in_list
  end
  local was_visible = stack.was_visible
  stack.was_visible = looks_closed ~= nil
  if looks_closed == nil then
    -- The stack around it was closed in the mixer, and this one maybe with it, when both were
    -- selected. Or Undo has gone back to before we followed
    return stack.is_late
      or was_visible and present.mixer_is_visible
      or present.changed and present.came_with_undo and stack.followed
  end
  if looks_closed == stack.closed then
    stack.confirmed, stack.is_late, stack.misleading = true, nil, nil
    return false
  end
  return looks_closed ~= stack.misleading
end

-- Makes both sides of a stack the same. Returns "list" or "mixer" when that one was changed
local function link(stack, present)
  local in_list = closed_in_list(stack)
  local text, in_mixer = read_mixer_side(stack)
  if not text then
    -- not again and again
    stack.closed, stack.misleading = in_list, looks_closed_in_mixer(stack)
    return nil
  end
  local changed
  if in_list == in_mixer then
    local looks_closed = looks_closed_in_mixer(stack)
    stack.misleading = nil
    if looks_closed ~= in_mixer then
      stack.misleading = looks_closed
    end
  elseif mixer_was_first(stack, in_list ~= stack.closed, present) then
    if present.undo then
      mixer_steps[present.undo] = true
    end
    set_list(stack.track, not in_mixer)
    in_list = in_mixer
    changed = "list"
  else
    write_mixer_side(stack, text, in_list)
    changed = "mixer"
  end
  stack.closed, stack.confirmed = in_list, true
  stack.is_late, stack.waits_since = nil, nil
  stack.followed = stack.followed or changed ~= nil
  return changed
end

local function link_all(project, to_link, present)
  local left_strip = r.GetMixerScroll()
  local top_track, top_y = top_of_list(project)
  local changed = {}
  r.PreventUIRefresh(1)
  local ok, message = pcall(function()
    for _, stack in ipairs(to_link) do
      local side = link(stack, present)
      if side then
        changed[side] = true
      end
    end
  end)
  r.PreventUIRefresh(-1)
  if next(changed) then
    r.TrackList_AdjustWindows(false)
  end
  if changed.list and top_track then
    keep_top_of_list(top_track, top_y)
  end
  if changed.mixer and left_strip then
    keep_left_of_mixer(left_strip)
  end
  if not ok then
    error(message, 0)
  end
end

local function look()
  local project = r.EnumProjects(-1)
  if project ~= seen.project then
    forget()
  end
  local present = {
    project = project,
    changes = r.GetProjectStateChangeCount(project),
    tracks = r.CountTracks(project),
    undo = seen.undo,
    redo = seen.redo,
    mixer_is_visible = r.GetMixerScroll() ~= nil,
  }
  -- every click on an arrow counts "changes" up
  present.changed = not stacks or present.changes ~= seen.changes or present.tracks ~= seen.tracks
  if present.changed then
    present.undo, present.redo = r.Undo_CanUndo2(project), r.Undo_CanRedo2(project)
    present.came_with_undo = came_with_undo(present)
  end
  -- other scripts can make and move tracks without a change of that number
  local now = r.time_precise()
  if present.changed or now >= next_search then
    next_search = now + PAUSE_BETWEEN_SEARCHES
    find_stacks(project)
  end
  -- a click on an arrow is an undo step. Without any, the project was opened just now
  if present.changed and not present.undo and not present.redo and undo_is_on() then
    for _, stack in pairs(stacks) do
      stack.confirmed = false
    end
  end

  local to_link = {}
  for _, stack in pairs(stacks) do
    if has_to_be_read(stack, present) then
      local list_has_changed = closed_in_list(stack) ~= stack.closed
      if mixer_was_first(stack, list_has_changed, present) or not has_to_wait(stack) then
        to_link[#to_link + 1] = stack
      else
        -- the next look comes here again, and the track list still counts then
        stack.confirmed, stack.is_late = false, true
      end
    end
  end
  seen = present
  r.DeleteExtState(LIVE, LIVE_COMMAND, false)
  if #to_link > 0 then
    link_all(project, to_link, present)
  end
end

-- One look at all stacks: 0.05 ms for 500 tracks in 100 stacks
function M.look()
  if not M.on() then
    forget()
    return
  end
  local ok, message = pcall(look)
  if not ok then
    -- a track is gone, for example: the next look begins anew
    forget()
    error(message, 0)
  end
end

-- ---------------- For the commands ----------------

-- Opens or closes stacks (a list of tracks). The mixer follows as after a click
function M.set(tracks, open)
  for _, track in ipairs(tracks) do
    set_list(track, open)
  end
  r.TrackList_AdjustWindows(false)
  r.SetExtState(LIVE, LIVE_COMMAND, "1", false)
end

-- the check mark in the menu
function M.show_switch()
  local command = r.NamedCommandLookup("_RSREAPERTINO_FOLLOW_STACKS")
  local state = M.on() and 1 or 0
  if command ~= 0 and r.GetToggleCommandState(command) ~= state then
    r.SetToggleCommandState(0, command, state)
    r.RefreshToolbar2(0, command)
  end
end

function M.switch()
  r.SetExtState(SAVED, SAVED_SWITCH, M.on() and "0" or "1", true)
  M.show_switch()
end

return M
