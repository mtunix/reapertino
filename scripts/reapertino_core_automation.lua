-- Automation: showing and hiding its lanes, the modes, points, deleting.
-- Part of reapertino_core.lua. Adds to core, for reapertino_core_tracks.lua:
--   FADERS_KEY, faders_at_playhead, empty_envelope, set_envelope_flag
local L, core = ...
local r = reaper

local run_action, undo_step = core.run_action, core.undo_step
local all_tracks, selected_tracks = core.all_tracks, core.selected_tracks
local item_start, item_end = core.item_start, core.item_end

local ACTION_UNSELECT_ALL_POINTS = 40331
local ACTION_TOGGLE_VOLUME_ENVELOPE = 40406
local ACTION_OVERRIDE_NONE = 40876 -- global automation override
local ACTION_OVERRIDE_BYPASS = 40885
local ACTION_SHOW_ACTIVE_ENVELOPES = 40926
local ACTION_HIDE_ALL_ENVELOPES = 41150
local ACTION_DELETE_AUTOMATION_ITEMS = 42086

local OVERRIDE_BYPASS = 6 -- what GetGlobalAutomationOverride says then
local MODE = { off = 0, read = 1, touch = 2, latch = 4 }

-- where the faders were before "all tracks to automation off": text of the track, "D_VOL=1.0
-- D_PAN=0.0"
local FADERS_KEY = "P_EXT:reapertino_faders"
core.FADERS_KEY = FADERS_KEY
-- On the master track while all automation is off. REAPER's Undo leaves the bypass as it is; by
-- this mark the helper (reapertino_control_bar_state.lua) sees that it has to change
local ALL_OFF_KEY = "P_EXT:reapertino_all_off"

-- ---------------- Helpers ----------------

-- flag: "VISIBLE" or "ACTIVE"
local function envelope_flag(envelope, flag)
  local _, value = r.GetSetEnvelopeInfo_String(envelope, flag, "", false)
  return value == "1"
end

local function set_envelope_flag(envelope, flag, on)
  r.GetSetEnvelopeInfo_String(envelope, flag, on and "1" or "0", true)
end
core.set_envelope_flag = set_envelope_flag

local function track_envelopes(track)
  local list = {}
  for i = 0, r.CountTrackEnvelopes(track) - 1 do
    list[#list + 1] = r.GetTrackEnvelope(track, i)
  end
  return list
end

local function tracks_and_master()
  local list = all_tracks()
  list[#list + 1] = r.GetMasterTrack(0)
  return list
end

-- the automation item at this time, -1: the line itself
local function automation_item_at(envelope, time)
  local found = -1
  for i = 0, r.CountAutomationItems(envelope) - 1 do
    local from = r.GetSetAutomationItemInfo(envelope, i, "D_POSITION", 0, false)
    local length = r.GetSetAutomationItemInfo(envelope, i, "D_LENGTH", 0, false)
    if from <= time and time < from + length then
      found = i
    end
  end
  return found
end

-- selects the automation items of this envelope and no others. Returns the others that were
-- selected: {envelope, index}
local function select_only_automation_items_of(envelope)
  local others = {}
  local tracks = all_tracks()
  table.insert(tracks, 1, r.GetMasterTrack(0))
  for _, track in ipairs(tracks) do
    for _, candidate in ipairs(track_envelopes(track)) do
      for i = 0, r.CountAutomationItems(candidate) - 1 do
        if candidate == envelope then
          r.GetSetAutomationItemInfo(candidate, i, "D_UISEL", 1, true)
        elseif r.GetSetAutomationItemInfo(candidate, i, "D_UISEL", 0, false) > 0 then
          others[#others + 1] = { candidate, i }
          r.GetSetAutomationItemInfo(candidate, i, "D_UISEL", 0, true)
        end
      end
    end
  end
  return others
end

-- REAPER's command takes all selected automation items, also those of other lanes, and does nothing
-- in a hidden lane
local function delete_automation_items(envelope)
  local focused_envelope = r.GetSelectedEnvelope(0)
  local others = select_only_automation_items_of(envelope)
  local context = r.GetCursorContext()
  local _, visible = r.GetSetEnvelopeInfo_String(envelope, "VISIBLE", "", false)
  r.GetSetEnvelopeInfo_String(envelope, "VISIBLE", "1", true)
  r.SetCursorContext(2, envelope)
  run_action(ACTION_DELETE_AUTOMATION_ITEMS)
  for _, other in ipairs(others) do
    r.GetSetAutomationItemInfo(other[1], other[2], "D_UISEL", 1, true)
  end
  r.GetSetEnvelopeInfo_String(envelope, "VISIBLE", visible, true)
  -- the keys stay where they were. 2 (envelopes) is only possible with an envelope
  if not focused_envelope and context ~= 0 then
    context = 1
  end
  r.SetCursorContext(context, focused_envelope)
end

-- Takes all points and automation items out of an envelope. REAPER leaves one point behind, at the
-- default (0 dB). keep_level: that one gets the level at the playhead, so nothing jumps
local function empty_envelope(envelope, keep_level)
  local _, level = r.Envelope_Evaluate(envelope, core.playhead(), 0, 0)
  if r.CountAutomationItems(envelope) > 0 then
    delete_automation_items(envelope)
  end
  r.DeleteEnvelopePointRange(envelope, -1e9, 1e9)
  if keep_level and r.CountEnvelopePoints(envelope) > 0 then
    r.SetEnvelopePoint(envelope, 0, 0, level, 0, 0, false, true)
  end
  r.Envelope_SortPoints(envelope)
end
core.empty_envelope = empty_envelope

-- Volume, pan, width and mute of a track as heard at the playhead, {D_VOL = 0.5, ...}: only those
-- that have automation. In the mode trim/read the line counts on top of the fader
local function faders_at_playhead(track)
  local heard = {}
  local override = r.GetGlobalAutomationOverride()
  if override == OVERRIDE_BYPASS then
    return heard
  end
  local mode = override >= 0 and override or r.GetTrackAutomationMode(track)
  local trim = mode == MODE.off
  local time = core.playhead()
  local names = { D_VOL = "Volume", D_PAN = "Pan", D_WIDTH = "Width", B_MUTE = "Mute" }
  for parameter, name in pairs(names) do
    local envelope = r.GetTrackEnvelopeByName(track, name)
    if envelope and envelope_flag(envelope, "ACTIVE") then
      local fader = r.GetMediaTrackInfo_Value(track, parameter)
      local _, value = r.Envelope_Evaluate(envelope, time, 0, 0)
      value = r.ScaleFromEnvelopeMode(r.GetEnvelopeScalingMode(envelope), value)
      if parameter == "D_PAN" then
        -- a pan line is positive to the left
        heard[parameter] = math.max(-1, math.min(1, (trim and fader or 0) - value))
      elseif parameter == "B_MUTE" then
        -- a mute line is 1 when the track is heard
        local muted = value < 0.5 or trim and fader > 0
        heard[parameter] = muted and 1 or 0
      else
        heard[parameter] = trim and fader * value or value
      end
    end
  end
  return heard
end
core.faders_at_playhead = faders_at_playhead

-- ---------------- Modes ----------------

-- Bypasses all automation: Logic's "Off" ignores the curves. The fader below a curve stands at 0
-- dB: it gets the level at the playhead, and its own one again together with the curves
local function switch_all_automation_off()
  if r.GetGlobalAutomationOverride() == OVERRIDE_BYPASS then
    return false
  end
  for _, track in ipairs(tracks_and_master()) do
    local old = {}
    for parameter, value in pairs(faders_at_playhead(track)) do
      old[#old + 1] = parameter .. "=" .. r.GetMediaTrackInfo_Value(track, parameter)
      r.SetMediaTrackInfo_Value(track, parameter, value)
    end
    -- still there when the bypass was ended in another way: those are the real ones
    local _, remembered = r.GetSetMediaTrackInfo_String(track, FADERS_KEY, "", false)
    if #old > 0 and remembered == "" then
      r.GetSetMediaTrackInfo_String(track, FADERS_KEY, table.concat(old, " "), true)
    end
  end
  r.GetSetMediaTrackInfo_String(r.GetMasterTrack(0), ALL_OFF_KEY, "1", true)
  run_action(ACTION_OVERRIDE_BYPASS)
end

-- mode: a name in MODE
function L.automation_all(mode)
  undo_step("Set all tracks to automation " .. mode, function()
    if mode == "off" then
      return switch_all_automation_off()
    end
    r.GetSetMediaTrackInfo_String(r.GetMasterTrack(0), ALL_OFF_KEY, "", true)
    run_action(ACTION_OVERRIDE_NONE)
    for _, track in ipairs(tracks_and_master()) do
      local _, remembered = r.GetSetMediaTrackInfo_String(track, FADERS_KEY, "", false)
      for parameter, value in remembered:gmatch("(%S+)=(%S+)") do
        r.SetMediaTrackInfo_Value(track, parameter, tonumber(value))
      end
      r.GetSetMediaTrackInfo_String(track, FADERS_KEY, "", true)
      r.SetTrackAutomationMode(track, MODE[mode])
    end
  end)
end

-- the first selected track decides
function L.automation_toggle(mode)
  undo_step("Toggle automation " .. mode .. "/read", function()
    local tracks = selected_tracks()
    if #tracks == 0 then
      return false
    end
    local new_mode = MODE[mode]
    if r.GetTrackAutomationMode(tracks[1]) == new_mode then
      new_mode = MODE.read
    end
    for _, track in ipairs(tracks) do
      r.SetTrackAutomationMode(track, new_mode)
    end
  end)
end

-- ---------------- Showing and hiding lanes ----------------

-- Showing and hiding is an undo step: REAPER notes the change in any case, and without a step of
-- our own its next one would be "(Unknown action)", also for a command that changes nothing.

-- shows the volume of the selected tracks that show no lane at all. true when there was such a
-- track
local function show_volume_where_nothing_is_shown()
  local selected = selected_tracks()
  local changed = false
  for _, track in ipairs(selected) do
    local any_visible = false
    for _, envelope in ipairs(track_envelopes(track)) do
      any_visible = any_visible or envelope_flag(envelope, "VISIBLE")
    end
    if not any_visible then
      changed = true
      r.SetOnlyTrackSelected(track)
      run_action(ACTION_TOGGLE_VOLUME_ENVELOPE)
    end
  end
  if changed then
    r.SetOnlyTrackSelected(selected[1])
    for _, track in ipairs(selected) do
      r.SetTrackSelected(track, true)
    end
  end
  return changed
end

-- A: hides all lanes when any is visible, else shows the used ones; a selected track without any
-- shows its volume. With REAPER's commands: they put the level of a line with a single point on the
-- fader, too, when they hide it
function L.toggle_automation_view()
  undo_step("Show/hide automation", function()
    -- the tempo track is no track automation: it stays as it is
    local tempo = r.GetTrackEnvelopeByName(r.GetMasterTrack(0), "Tempo map")
    local tempo_visible = tempo and envelope_flag(tempo, "VISIBLE")
    local function run_on_all_envelopes(action)
      run_action(action)
      if tempo_visible then
        set_envelope_flag(tempo, "VISIBLE", true)
        r.TrackList_AdjustWindows(false)
      end
    end

    local any_used = false
    for _, track in ipairs(tracks_and_master()) do
      for _, envelope in ipairs(track_envelopes(track)) do
        if envelope ~= tempo then
          if envelope_flag(envelope, "VISIBLE") then
            run_on_all_envelopes(ACTION_HIDE_ALL_ENVELOPES)
            return
          end
          any_used = any_used or envelope_flag(envelope, "ACTIVE")
        end
      end
    end
    if any_used then
      run_on_all_envelopes(ACTION_SHOW_ACTIVE_ENVELOPES)
    end
    local volume_shown = show_volume_where_nothing_is_shown()
    r.TrackList_AdjustWindows(false)
    return any_used or volume_shown
  end)
end

-- one lane per selected track: the used curve after the one that is visible now
function L.cycle_automation()
  undo_step("Cycle through used automation", function()
    local changed = false
    for _, track in ipairs(selected_tracks()) do
      -- only the lines that are switched on: "duplicate settings" leaves empty ones that are off
      local used, visible_index = {}, 0
      for _, envelope in ipairs(track_envelopes(track)) do
        if envelope_flag(envelope, "ACTIVE") then
          used[#used + 1] = envelope
          if envelope_flag(envelope, "VISIBLE") then
            visible_index = #used
          end
        end
      end
      for i, envelope in ipairs(used) do
        local show = i == visible_index % #used + 1
        if envelope_flag(envelope, "VISIBLE") ~= show then
          set_envelope_flag(envelope, "VISIBLE", show)
          changed = true
        end
      end
    end
    r.TrackList_AdjustWindows(false)
    return changed
  end)
end

-- ---------------- Points ----------------

function L.delete_automation(only_visible)
  undo_step("Delete automation on selected tracks", function()
    local changed = false
    for _, track in ipairs(selected_tracks()) do
      for _, envelope in ipairs(track_envelopes(track)) do
        if not only_visible or envelope_flag(envelope, "VISIBLE") then
          -- a single point is what is left of a line anyway
          if r.CountEnvelopePoints(envelope) > 1 or r.CountAutomationItems(envelope) > 0 then
            changed = true
            empty_envelope(envelope, true)
          end
        end
      end
    end
    return changed
  end)
end

-- double click on an automation line: a new point on it
function L.point_here()
  if not r.APIExists("BR_GetMouseCursorContext_Envelope") then
    return
  end
  r.BR_GetMouseCursorContext()
  local envelope, is_take_envelope = r.BR_GetMouseCursorContext_Envelope()
  local time = r.BR_GetMouseCursorContext_Position()
  if not envelope or is_take_envelope or time < 0 then
    return
  end
  undo_step("Create automation point", function()
    local _, value = r.Envelope_Evaluate(envelope, time, 0, 0)
    local automation_item = automation_item_at(envelope, time)
    -- shape and tension of the point before it: the rest of the line keeps its form
    local before = r.GetEnvelopePointByTimeEx(envelope, automation_item, time)
    local found, _, _, shape, tension = r.GetEnvelopePointEx(envelope, automation_item, before)
    if not found then
      shape, tension = 0, 0
    end
    -- no other point stays selected, else they all move together
    run_action(ACTION_UNSELECT_ALL_POINTS)
    r.InsertEnvelopePointEx(envelope, automation_item, time, value, shape, tension, true, false)
  end)
end

-- Points on the line at these times, where there is none yet. true when there are new ones
local function add_points_on_line(envelope, times)
  -- all are looked up before the first one is inserted
  local new = {}
  for _, time in ipairs(times) do
    if time >= 0 then
      local automation_item = automation_item_at(envelope, time)
      local before = r.GetEnvelopePointByTimeEx(envelope, automation_item, time + 1e-4)
      local found, point_time, _, shape, tension =
        r.GetEnvelopePointEx(envelope, automation_item, before)
      if not found or math.abs(time - point_time) > 1e-4 then
        local _, value = r.Envelope_Evaluate(envelope, time, 0, 0)
        new[#new + 1] = {
          automation_item = automation_item,
          time = time,
          value = value,
          shape = found and shape or 0,
          tension = found and tension or 0,
        }
      end
    end
  end
  for _, point in ipairs(new) do
    r.InsertEnvelopePointEx(
      envelope,
      point.automation_item,
      point.time,
      point.value,
      point.shape,
      point.tension,
      false,
      true
    )
  end
  for _, point in ipairs(new) do
    r.Envelope_SortPointsEx(envelope, point.automation_item)
  end
  return #new > 0
end

-- Points on the visible automation lines at both borders of the regions.
-- per_border: 1, or 2 (one on each side, 5 ms apart)
-- whole_tracks: all regions of the selected tracks, else the selected regions
function L.border_points(per_border, whole_tracks)
  undo_step("Automation points at region borders", function()
    local items = {}
    if whole_tracks then
      for _, track in ipairs(selected_tracks()) do
        for _, item in ipairs(core.items_on_track(track)) do
          items[#items + 1] = item
        end
      end
    else
      items = core.selected_items()
    end

    local changed, any_visible = false, false
    for _, item in ipairs(items) do
      local from, to = item_start(item), item_end(item)
      local times = { from, to }
      if per_border ~= 1 then
        times = { from - 0.005, from, to, to + 0.005 }
      end
      for _, envelope in ipairs(track_envelopes(r.GetMediaItem_Track(item))) do
        if envelope_flag(envelope, "VISIBLE") then
          any_visible = true
          if add_points_on_line(envelope, times) then
            changed = true
          end
        end
      end
    end
    if #items == 0 then
      core.show_hint("Select regions first")
    elseif not any_visible then
      core.show_hint("Show an automation line of the track first")
    end
    return changed
  end)
end
