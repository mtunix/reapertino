-- Transport: playing, recording, the playhead, the cycle and its locators.
-- Part of reapertino_core.lua.
local L, core = ...
local r = reaper

local LIVE = core.LIVE
local run_action, action_is_on = core.run_action, core.action_is_on
local undo_step, without_undo_step, suppress_undo_step =
  core.undo_step, core.without_undo_step, core.suppress_undo_step
local is_playing, playhead = core.is_playing, core.playhead
local bar_at, bar_start, nearest_bar_line = core.bar_at, core.bar_start, core.nearest_bar_line
local time_to_quarters, quarters_to_time = core.time_to_quarters, core.quarters_to_time
local locators, set_locators = core.locators, core.set_locators
local marquee_range, items_range = core.marquee_range, core.items_range
local item_start, item_length = core.item_start, core.item_length
local selected_items = core.selected_items

local ACTION_RECORD = 1013
local ACTION_STOP = 1016
local ACTION_STOP_AND_MOVE_CURSOR = 40328 -- "Play/stop (move edit cursor on stop)"
local ACTION_AUTOPUNCH = 40076
local ACTION_RECORD_MODE_NORMAL = 40252
local ACTION_RECORDING_TRIMS_ITEMS = 41186 -- "tape mode"
local ACTION_RECORDING_ADDS_TAKES = 41330
local ACTION_LINK_LOOP_TO_TIME_SELECTION = 40621
local ACTION_STRETCH_TO_TIME_SELECTION = 41206
local ACTION_INSERT_SILENCE = 40200

-- ---------------- Playing ----------------

local function cycle_is_on()
  return r.GetSetRepeatEx(0, -1) == 1
end

-- does the cycle area repeat? Not while it is skipped: then playing starts at the playhead
local function cycle_repeats()
  local left, right = locators()
  return cycle_is_on() and right > left and not core.skips_cycle()
end

-- while the cycle is on, playing and recording start at the left locator
local function move_to_cycle_start()
  local left = locators()
  if cycle_repeats() then
    r.SetEditCurPos2(0, left, false, false)
  end
end

-- stop_too: the same key stops when it plays
function L.play(stop_too)
  local state = r.GetPlayState()
  if state == 0 then
    local marquee_start = marquee_range()
    if marquee_start then
      r.SetEditCurPos2(0, marquee_start, false, false)
    else
      move_to_cycle_start()
    end
    core.start_playing()
  elseif stop_too then
    run_action(ACTION_STOP_AND_MOVE_CURSOR)
  elseif state & 2 == 2 then -- paused: go on
    core.start_playing()
  end
end

-- first press stops and keeps the playhead, second press returns to the cycle start or the project
-- start
function L.stop()
  if core.is_recording() then
    run_action(ACTION_STOP)
  elseif r.GetPlayState() ~= 0 then
    run_action(ACTION_STOP_AND_MOVE_CURSOR)
  else
    local left = locators()
    local start = cycle_repeats() and left or 0
    r.SetEditCurPos2(0, start, true, false)
  end
end

function L.play_from_selection()
  local start = marquee_range() or items_range(selected_items())
  if start then
    r.SetEditCurPos2(0, start, false, true)
  end
  if not is_playing() then
    core.start_playing()
  end
end

function L.play_from_left_edge()
  local left_edge = r.GetSet_ArrangeView2(0, false, 0, 0, 0, 0)
  r.SetEditCurPos2(0, left_edge, false, true)
  if not is_playing() then
    core.start_playing()
  end
end

-- ---------------- Recording ----------------

-- autopunch records inside the time selection: that is the cycle range here
local function use_cycle_as_punch_range()
  local left, right = locators()
  if right > left and not action_is_on(ACTION_LINK_LOOP_TO_TIME_SELECTION) then
    core.set_time_selection(left, right)
  end
end

-- What is armed now, compared with what this command armed for the last recording (their GUIDs in
-- one text): the tracks armed by us, did the user arm any, is any armed
local function armed_tracks(armed_by_us)
  local ours, user_armed, any = {}, false, false
  for _, track in ipairs(core.all_tracks()) do
    if r.GetMediaTrackInfo_Value(track, "I_RECARM") > 0 then
      any = true
      if armed_by_us:find(r.GetTrackGUID(track), 1, true) then
        ours[#ours + 1] = track
      elseif r.GetMediaTrackInfo_Value(track, "B_AUTO_RECARM") == 0 then
        user_armed = true
      end
    end
  end
  return ours, user_armed, any
end

-- Logic records the selected track when you armed none yourself; REAPER would only show a warning.
-- The tracks armed here are remembered: the next recording goes to the tracks that are selected
-- then. No B_AUTO_RECARM for this: it disarms a track, and ends its take, as soon as another one is
-- selected.
-- Returns false when there is nothing to record on.
local function arm_selected_tracks()
  local ours, user_armed, any_armed = armed_tracks(r.GetExtState(LIVE, "Armed"))
  local selected = core.selected_tracks()
  if not any_armed and #selected == 0 then
    return false
  end
  if not user_armed and #selected == 0 then
    return true
  end

  local keep, disarm, arm = {}, {}, {}
  for _, track in ipairs(ours) do
    if r.IsTrackSelected(track) then
      keep[#keep + 1] = r.GetTrackGUID(track)
    else
      disarm[#disarm + 1] = track
    end
  end
  if not user_armed then
    for _, track in ipairs(selected) do
      if r.GetMediaTrackInfo_Value(track, "I_RECARM") == 0 then
        arm[#arm + 1] = track
        keep[#keep + 1] = r.GetTrackGUID(track)
      end
    end
  end
  if #disarm + #arm > 0 then
    undo_step("Record enable", function()
      for _, track in ipairs(disarm) do
        r.SetMediaTrackInfo_Value(track, "I_RECARM", 0)
      end
      for _, track in ipairs(arm) do
        r.SetMediaTrackInfo_Value(track, "I_RECARM", 1)
      end
    end)
  end
  r.SetExtState(LIVE, "Armed", table.concat(keep), false)
  return true
end

function L.record()
  if not core.is_recording() then
    if not arm_selected_tracks() then
      return
    end
    if action_is_on(ACTION_AUTOPUNCH) then
      use_cycle_as_punch_range()
    end
  end
  -- with autopunch the punch range decides
  if r.GetPlayState() == 0 and not action_is_on(ACTION_AUTOPUNCH) then
    move_to_cycle_start()
  end
  core.rest_skip()
  run_action(ACTION_RECORD)
end

function L.toggle_autopunch()
  if action_is_on(ACTION_AUTOPUNCH) then
    run_action(ACTION_RECORD_MODE_NORMAL)
  else
    use_cycle_as_punch_range()
    run_action(ACTION_AUTOPUNCH)
  end
end

function L.toggle_replace()
  if action_is_on(ACTION_RECORDING_TRIMS_ITEMS) then
    run_action(ACTION_RECORDING_ADDS_TAKES)
  else
    run_action(ACTION_RECORDING_TRIMS_ITEMS)
  end
end

-- ---------------- Playhead ----------------

function L.move_bars(count)
  local time = playhead()
  local bar, this_line = bar_at(time)
  -- Going back from inside a bar, its own start counts as one step. While playing, the playhead has
  -- already left the line at the next press: it gets some time for that
  local tolerance = 1e-3
  if is_playing() then
    tolerance = math.min(0.4, (bar_start(bar + 1) - this_line) / 2)
  end
  if count < 0 and time - this_line > tolerance then
    count = count + 1
  end
  r.SetEditCurPos2(0, bar_start(math.max(0, bar + count)), true, true)
end

-- the end of the last item; markers behind it do not count
function L.goto_last_end()
  suppress_undo_step()
  local last_end = 0
  for i = 0, r.CountMediaItems(0) - 1 do
    local item = r.GetMediaItem(0, i)
    if not core.item_hidden(item) then
      last_end = math.max(last_end, core.item_end(item))
    end
  end
  r.SetEditCurPos2(0, last_end, true, true)
end

-- edge: "start" or "end"
function L.goto_selection(edge)
  local first, last = marquee_range()
  if not first then
    first, last = items_range(selected_items())
  end
  if first then
    r.SetEditCurPos2(0, edge == "end" and last or first, true, true)
  end
end

-- REAPER draws the cycle strip as the lowest part of the ruler, this much of its height
local CYCLE_STRIP_HEIGHT = 0.13

local function mouse_on_cycle_strip(time, x, y)
  local left, right = locators()
  if right <= left or time < left or time > right or not r.BR_Win32_WindowFromPoint then
    return false
  end
  local ok, _, top, _, bottom = r.BR_Win32_GetWindowRect(r.BR_Win32_WindowFromPoint(x, y))
  return ok and math.abs(bottom - y) <= (bottom - top) * CYCLE_STRIP_HEIGHT
end

-- a click on the cycle strip: cycle on or off. Everywhere else in the ruler the playhead goes there
function L.ruler_click()
  suppress_undo_step()
  local time, _, x, y = core.time_at_mouse()
  if mouse_on_cycle_strip(time, x, y) then
    r.GetSetRepeatEx(0, 1 - r.GetSetRepeatEx(0, -1))
    -- REAPER moves the playhead before it runs the script of a click; the helper knows its place
    local cursor_before = tonumber(r.GetExtState(LIVE, "Cursor"))
    if cursor_before then
      r.SetEditCurPos2(0, cursor_before, false, false)
    end
    return
  end
  local snapped = core.time_at_mouse(true)
  r.SetEditCurPos2(0, snapped, false, true)
end

-- ---------------- Cycle and locators ----------------

local function selected_notes_range(take)
  local first, last
  for _, note in ipairs(core.read_notes(take)) do
    if note.selected then
      local from = r.MIDI_GetProjTimeFromPPQPos(take, note.from)
      local to = r.MIDI_GetProjTimeFromPPQPos(take, note.to)
      first = math.min(first or from, from)
      last = math.max(last or to, to)
    end
  end
  return first, last
end

-- U and Command-U: locators from the marquee, the selected regions or, in the piano roll, the
-- selected notes. rounded: to the nearest bars
function L.cycle_from_selection(rounded, section)
  without_undo_step(function()
    local first, last
    local take = core.midi_take(section)
    if take then
      first, last = selected_notes_range(take)
    else
      first, last = marquee_range()
      if not first then
        first, last = items_range(selected_items())
      end
    end
    if not first then
      return false
    end
    if rounded then
      local left, right = nearest_bar_line(first), nearest_bar_line(last)
      -- both ends go to the same line: the bar that holds the start
      if right <= left then
        local bar
        bar, left = bar_at(first)
        right = bar_start(bar + 1)
      end
      first, last = left, right
    end
    set_locators(first, last)
    core.unswap_locators()
    r.GetSetRepeatEx(0, 1)
  end)
end

-- which: "in" or "out". The other locator moves along when it would be on the wrong side
function L.set_locator(which, rounded)
  without_undo_step(function()
    local time = playhead()
    if rounded then
      time = nearest_bar_line(time)
    end
    local left, right = locators()
    local length = right - left
    if right <= left then
      length = bar_start(bar_at(time) + 1) - time
    end
    if which == "in" then
      left = time
      if right <= left then
        right = left + length
      end
    else
      right = time
      if right <= left then
        left = math.max(0, right - length)
      end
    end
    set_locators(left, right)
  end)
end

-- the cycle gets longer or shorter by this factor. Lengths count in quarter notes, so bars stay
-- bars when the tempo changes
function L.scale_locators(factor)
  without_undo_step(function()
    local left, right = locators()
    if right <= left then
      return false
    end
    local start = time_to_quarters(left)
    set_locators(left, quarters_to_time(start + (time_to_quarters(right) - start) * factor))
  end)
end

-- the cycle goes on (1) or back (-1) by its own length
function L.shift_locators(direction)
  without_undo_step(function()
    local left, right = locators()
    if right <= left then
      return false
    end
    local start, stop = time_to_quarters(left), time_to_quarters(right)
    local shift = (stop - start) * direction
    if start + shift < -1e-6 then
      return false
    end
    set_locators(quarters_to_time(start + shift), quarters_to_time(stop + shift))
  end)
end

-- Does an edge of the marquee cut an item? If not, REAPER's commands would still leave a step for
-- nothing. True also when it lies on an automation lane, the points there are not looked at
local function marquee_cuts_something()
  for _, track in ipairs(core.all_tracks()) do
    local _, areas = r.GetSetMediaTrackInfo_String(track, "P_RAZOREDITS", "", false)
    for from, to, envelope in areas:gmatch('([%d%.]+) ([%d%.]+) "([^"]*)"') do
      if envelope ~= "" then
        return true
      end
      for _, item in ipairs(core.items_on_track(track)) do
        local first = item_start(item)
        local last = first + item_length(item)
        for _, edge in ipairs({ tonumber(from), tonumber(to) }) do
          if edge > first + 1e-6 and edge < last - 1e-6 then
            return true
          end
        end
      end
    end
  end
  return false
end

-- place and length of all items as one text: the same text later means that nothing was changed
local function places_of_all_items()
  local places = {}
  for i = 0, r.CountMediaItems(0) - 1 do
    local item = r.GetMediaItem(0, i)
    places[#places + 1] = item_start(item) .. " " .. item_length(item)
  end
  return table.concat(places, ",")
end

local function envelope_goes_on(envelope, time)
  local _, last_point = r.GetEnvelopePoint(envelope, r.CountEnvelopePoints(envelope) - 1)
  if last_point and last_point > time then
    return true
  end
  for i = 0, r.CountAutomationItems(envelope) - 1 do
    local first = r.GetSetAutomationItemInfo(envelope, i, "D_POSITION", 0, false)
    if first + r.GetSetAutomationItemInfo(envelope, i, "D_LENGTH", 0, false) > time then
      return true
    end
  end
  return false
end

-- Is there anything behind this place: regions, markers, tempo or automation? Else nothing changes
-- when time is cut out or put in there
function core.project_goes_on(time)
  if r.GetProjectLength(0) > time then
    return true
  end
  local _, last_tempo = r.GetTempoTimeSigMarker(0, r.CountTempoTimeSigMarkers(0) - 1)
  if last_tempo and last_tempo > time then
    return true
  end
  for i = -1, r.CountTracks(0) - 1 do
    local track = i < 0 and r.GetMasterTrack(0) or r.GetTrack(0, i)
    for k = 0, r.CountTrackEnvelopes(track) - 1 do
      if envelope_goes_on(r.GetTrackEnvelope(track, k), time) then
        return true
      end
    end
  end
  return false
end

-- Runs one of REAPER's actions for the time selection on the cycle range. step: name of the undo
-- step; without it there is none. marquee_first: a marquee counts more than the cycle, and without
-- one there must be selected regions, else REAPER would cut the regions of all tracks
function L.cycle_command(action, step, marquee_first)
  if marquee_first and not marquee_range() and not core.has_selection_for_actions() then
    core.show_hint("Select regions or a marquee first")
    return
  end
  -- the others may also change only automation or markers
  local changes_places = marquee_first or action == ACTION_STRETCH_TO_TIME_SELECTION
  local function run()
    if action == ACTION_INSERT_SILENCE and not core.project_goes_on((core.locators())) then
      return false
    end
    local before = changes_places and places_of_all_items()
    if marquee_first and marquee_range() then
      if not marquee_cuts_something() then
        return false
      end
      core.focus_arrange()
      run_action(action)
    else
      local result = core.with_cycle_as_time_selection(function()
        run_action(action)
      end)
      core.renew_skip()
      if result == false then
        return false
      end
    end
    if before == places_of_all_items() then
      return false
    end
  end
  if step then
    undo_step(step, run)
  else
    without_undo_step(run)
  end
end
