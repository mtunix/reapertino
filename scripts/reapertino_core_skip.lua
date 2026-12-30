-- Skip Cycle: with swapped locators the cycle area is not repeated, playing jumps over it.
-- Part of reapertino_core.lua.
--
-- REAPER can do the jump itself, exact to the sample: its action "Play (skip time selection)". What
-- was measured stands in docs/development/skip-cycle.md. This file decides when to play that way:
--   - the project remembers that its locators are swapped (SWAPPED),
--   - the area is skipped while the cycle is on, too. Cycle off: everything is played,
--   - REAPER does not say in which of the two ways it plays, so the session remembers it (WAY),
--   - L.follow_skip, called by the helper in every round, puts right what others did: REAPER's own
--     play action, Cycle on or off, locators that moved, recording.
local L, core = ...
local r = reaper

local SAVED, LIVE = core.SAVED, core.LIVE
local run_action = core.run_action
local locators = core.locators

local ACTION_PLAY = 1007
local ACTION_PLAY_SKIPPING = 40317 -- "Play (skip time selection)"

local ACTION_LINK_LOOP_TO_TIME_SELECTION = 40621

local SWAPPED = "skip_cycle" -- "1" in the project: its locators are swapped
local WAY = "SkipPlaying " -- + project, "1": it plays over the area
local RESTING = "SkipResting " -- + project, "1": the cycle is off until the recording ends

-- the bits of GetPlayState
local PLAYING, PAUSED = 1, 2

-- ---------------- State ----------------

-- these texts are for one project tab: others may play at the same time
local function live_key(name)
  return name .. tostring(r.EnumProjects(-1))
end

local function live_flag(name)
  return r.GetExtState(LIVE, live_key(name)) == "1"
end

local function set_live_flag(name, on)
  if live_flag(name) == on then
    return
  end
  if on then
    r.SetExtState(LIVE, live_key(name), "1", false)
  else
    r.DeleteExtState(LIVE, live_key(name), false)
  end
end

local function cycle_is_on()
  return r.GetSetRepeatEx(0, -1) == 1
end

local function is_swapped()
  local _, value = r.GetProjExtState(0, SAVED, SWAPPED)
  return value == "1"
end

local function set_swapped(on)
  if is_swapped() ~= on then
    r.SetProjExtState(0, SAVED, SWAPPED, on and "1" or "")
    r.MarkProjectDirty(0)
  end
end

local function skips_cycle()
  local left, right = locators()
  return right > left and cycle_is_on() and is_swapped()
end
core.skips_cycle = skips_cycle
L.skips_cycle = skips_cycle

-- ---------------- Playing ----------------

-- REAPER skips the time selection. Usually that is the cycle area anyway, but the two can be
-- unlinked in REAPER's options
local function select_area()
  local left, right = locators()
  local from, to = r.GetSet_LoopTimeRange2(0, false, false, 0, 0, false)
  if from ~= left or to ~= right then
    core.set_time_selection(left, right)
  end
end

-- unlinked, the time selection was only ours
local function forget_area()
  local left, right = locators()
  local from, to = r.GetSet_LoopTimeRange2(0, false, false, 0, 0, false)
  if from == left and to == right and not core.action_is_on(ACTION_LINK_LOOP_TO_TIME_SELECTION) then
    core.set_time_selection(0, 0)
  end
end

-- starts, or goes on after a pause
function core.start_playing()
  local skip = skips_cycle()
  if skip then
    select_area()
  end
  run_action(skip and ACTION_PLAY_SKIPPING or ACTION_PLAY)
  set_live_flag(WAY, skip)
end

-- The place where the next block of sound begins, read when a block has just begun: so there is the
-- most time to do something there
local function start_of_next_block()
  local LONGEST_BLOCK = 0.05 -- seconds
  local position = r.GetPlayPosition2()
  local give_up_at = r.time_precise() + LONGEST_BLOCK
  local present = position
  while present == position and r.time_precise() < give_up_at do
    present = r.GetPlayPosition2()
  end
  return present
end

-- Goes on playing in the way that is right now. At the next block no sample is lost or repeated.
-- offset: so many seconds later in the project
local function play_on(offset)
  local time = start_of_next_block() + (offset or 0)
  local cursor = r.GetCursorPosition()
  r.PreventUIRefresh(1)
  r.SetEditCurPos2(0, time, false, false)
  core.start_playing()
  r.SetEditCurPos2(0, cursor, false, false)
  r.PreventUIRefresh(-1)
end

local function is_only_playing()
  return r.GetPlayState() == PLAYING
end

-- for commands that touch the time selection or the cycle: while it plays, REAPER is told again
function core.renew_skip()
  if is_only_playing() and (skips_cycle() or live_flag(WAY)) then
    play_on()
  end
end

-- ---------------- Commands ----------------

-- the locators are in their usual order again: every command that sets a new area and switches the
-- cycle on does this
function core.unswap_locators()
  set_swapped(false)
end

function L.skip_cycle()
  if core.is_recording() then
    core.show_hint("Skip Cycle: not while recording")
    return
  end
  local left, right = locators()
  if right <= left then
    core.show_hint("Skip Cycle: set the locators first")
    return
  end
  core.without_undo_step(function()
    local skip = not skips_cycle()
    set_swapped(skip)
    r.GetSetRepeatEx(0, 1)
    if skip then
      select_area()
    else
      forget_area()
    end
    core.renew_skip()
  end)
  core.show_hint(skips_cycle() and "Skip Cycle: on" or "Skip Cycle: off, the cycle repeats")
end

-- ---------------- Recording ----------------

-- A recording runs through the area. With the cycle on REAPER would jump back at its end and record
-- a second round, so the cycle is off for that time
function core.rest_skip()
  if skips_cycle() then
    r.GetSetRepeatEx(0, 0)
    set_live_flag(RESTING, true)
  end
end

local function wake_skip()
  if live_flag(RESTING) then
    set_live_flag(RESTING, false)
    r.GetSetRepeatEx(0, 1)
  end
end

-- ---------------- For the helper ----------------

-- Locators that are dragged: wait until they stand still, because each time notes that are held
-- begin again
local SETTLED_AFTER = 0.2

-- position: where it played in the last round, nil when it stood still
local last = { project = nil, area = nil, area_changed_at = 0, moved = false, position = nil }

-- did the playhead run into the area although it should jump? Then something else has started
-- REAPER's normal playing in the meantime
local function ran_into_area(position, left, right)
  local LONGEST_ROUND = 0.5 -- seconds; more is a jump of the playhead
  return last.position < left
    and position >= left
    and position < right
    and position - last.position < LONGEST_ROUND
end

function L.follow_skip()
  local project = r.EnumProjects(-1)
  if core.is_recording() then
    core.rest_skip()
    set_live_flag(WAY, false)
    return
  end
  wake_skip()

  local now = r.time_precise()
  local left, right = locators()
  local area = left .. " " .. right
  local position = r.GetPlayPosition2()
  if project ~= last.project then
    last = { project = project, area = area, area_changed_at = 0, moved = false }
  elseif area ~= last.area then
    last.area = area
    last.area_changed_at = now
    last.moved = true
    if skips_cycle() then
      select_area() -- it is what looks dark
    end
  end

  local state = r.GetPlayState()
  if state & PAUSED ~= 0 then
    set_live_flag(WAY, false) -- after a pause REAPER goes on in the normal way
    position = nil
  elseif state == 0 then
    set_live_flag(WAY, false)
    last.moved = false
    position = nil
  elseif last.position and position > last.position then -- not in the first moment, it would stumble
    local skip = skips_cycle()
    if skip ~= live_flag(WAY) then
      play_on()
      last.moved = false
    elseif last.moved and now - last.area_changed_at > SETTLED_AFTER then
      last.moved = false
      core.renew_skip()
    elseif skip and not last.moved and ran_into_area(position, left, right) then
      play_on(right - left)
      position = position + right - left
    end
  end
  last.position = position
end
