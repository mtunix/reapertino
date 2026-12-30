-- Makes an older REAPER answer like a new one, so that all other files can be written for the
-- present REAPER alone. Loaded first by every module that needs it. It changes the functions of
-- this script only: each script has its own table "reaper". In REAPER 7.78 and newer it does
-- nothing.
--
-- Each function before_7_xx below repairs what was wrong before that version. The list at the end
-- says which ones run. What is wrong in which version was tried out with the real ones
-- (tests/test_old.py); the changes are in https://www.reaper.fm/whatsnew.txt
--
-- Works with reapertino_compat_markers.lua and reapertino_compat_tempo.lua, which are loaded only
-- when needed.
local r = reaper

-- global: once per script is enough
if reapertino_compat then
  return reapertino_compat
end

local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")

local major, minor = r.GetAppVersion():match("^(%d+)%.(%d+)")
local version = (tonumber(major) or 7) * 1000 + (tonumber(minor) or 999) -- 7.02 is 7002

-- version: see above. view: only set by before_7_50, runs a function that is no undo step
local compat = { version = version }
reapertino_compat = compat

local ACTION_INSERT_TRACK = 40001
local ACTION_SPLIT_ITEMS = 40012 -- at the edit cursor
local ACTION_SPLIT_ITEMS_AT_TIME_SELECTION = 40061
local ACTION_TRIM_ITEMS_TO_SELECTED_AREA = 40508
local ACTION_SELECT_ITEMS_IN_TIME_SELECTION = 40717
local ACTION_SHOW_TEMPO_ENVELOPE = 41046

-- ---------------- 7.78: notes and undo ----------------

-- Notes changed by a script made no undo step, and Undo took back what the user had done before
-- that
local function before_7_78()
  local function mark_as_changed(take)
    local item = r.GetMediaItemTake_Item(take)
    r.MarkTrackItemsDirty(r.GetMediaItem_Track(item), item)
  end
  for _, name in ipairs({
    "MIDI_SetNote",
    "MIDI_InsertNote",
    "MIDI_DeleteNote",
    "MIDI_SetAllEvts",
    "MIDI_SetCC",
    "MIDI_InsertCC",
    "MIDI_DeleteCC",
    "MIDI_SetCCShape",
    "MIDI_SetTextSysexEvt",
    "MIDI_InsertTextSysexEvt",
    "MIDI_DeleteTextSysexEvt",
    "MIDI_SetEvt",
    "MIDI_InsertEvt",
    "MIDI_DeleteEvt",
  }) do
    local original = r[name]
    r[name] = function(take, ...)
      local ok = original(take, ...)
      if ok then
        mark_as_changed(take)
      end
      return ok
    end
  end
  -- which notes are selected is part of the step too
  local select_all = r.MIDI_SelectAll
  function r.MIDI_SelectAll(take, on)
    select_all(take, on)
    mark_as_changed(take)
  end
end

-- ---------------- 7.74: values of plug-ins, new tracks below a stack, settings ----------------

local function before_7_74()
  -- It forgot here that the middle of a control may not be the middle of its values: ReaEQ said 6
  -- dB instead of 0
  for _, kind in ipairs({ "TrackFX", "TakeFX" }) do
    local format_value = r[kind .. "_FormatParamValueNormalized"]
    local get_range = r[kind .. "_GetParamEx"]
    r[kind .. "_FormatParamValueNormalized"] = function(owner, plugin, parameter, value, buffer)
      local _, lowest, highest, middle = get_range(owner, plugin, parameter)
      if highest > lowest and middle > lowest and middle < highest then
        local real
        if value <= 0.5 then
          real = lowest + (middle - lowest) * 2 * value
        else
          real = middle + (highest - middle) * (2 * value - 1)
        end
        value = (real - lowest) / (highest - lowest)
      end
      return format_value(owner, plugin, parameter, value, buffer or "")
    end
  end

  -- a new track below the last one of a stack was put outside of it
  local run_action = r.Main_OnCommand
  function r.Main_OnCommand(action, flag)
    local above = action == ACTION_INSERT_TRACK and r.GetLastTouchedTrack()
    run_action(action, flag)
    if not above or above == r.GetMasterTrack(0) then
      return
    end
    local depth = r.GetMediaTrackInfo_Value(above, "I_FOLDERDEPTH")
    local number = math.floor(r.GetMediaTrackInfo_Value(above, "IP_TRACKNUMBER"))
    local new_track = r.GetTrack(0, number)
    if depth < 0 and new_track and r.IsTrackSelected(new_track) then
      r.SetMediaTrackInfo_Value(above, "I_FOLDERDEPTH", 0)
      r.SetMediaTrackInfo_Value(new_track, "I_FOLDERDEPTH", depth)
    end
  end

  -- it did not exist. This one knows only whole numbers. Without SWS it does nothing and returns 0
  -- like REAPER when it fails
  function r.set_config_var_string(name, value, where)
    local number = math.tointeger(tonumber(value))
    if not number or not r.SNM_SetIntConfigVar or not r.SNM_SetIntConfigVar(name, number) then
      return 0
    end
    local IN_FILE_TOO = 1
    if where == IN_FILE_TOO then
      r.BR_Win32_WritePrivateProfileString("reaper", name, value, r.get_ini_file())
    end
    return 1
  end
end

-- ---------------- 7.62: muted output, locked items, markers ----------------

local function item_locked(item)
  return math.floor(r.GetMediaItemInfo_Value(item, "C_LOCK")) & 1 == 1
end

local function there_is_a_marquee()
  for i = 0, r.CountTracks(0) - 1 do
    local track = r.GetTrack(0, i)
    if select(2, r.GetSetMediaTrackInfo_String(track, "P_RAZOREDITS", "", false)) ~= "" then
      return true
    end
  end
end

-- Locked items were split and cropped like all others. They leave the selection meanwhile, but not
-- with a marquee: that one does it right, and would be gone when the selection changes
local function keep_locked_items_whole()
  local split_item = r.SplitMediaItem
  function r.SplitMediaItem(item, time)
    if not item_locked(item) then
      return split_item(item, time)
    end
  end

  local cuts_items = {
    [ACTION_SPLIT_ITEMS] = true,
    [ACTION_SPLIT_ITEMS_AT_TIME_SELECTION] = true,
    [ACTION_TRIM_ITEMS_TO_SELECTED_AREA] = true,
  }
  local run_action = r.Main_OnCommand
  function r.Main_OnCommand(action, flag)
    if not cuts_items[action] or action ~= ACTION_SPLIT_ITEMS and there_is_a_marquee() then
      return run_action(action, flag)
    end
    local count, locked = r.CountSelectedMediaItems(0), {}
    for i = 0, count - 1 do
      local item = r.GetSelectedMediaItem(0, i)
      if item_locked(item) then
        locked[#locked + 1] = item
      end
    end
    if #locked > 0 and #locked == count then
      return
    end
    for _, item in ipairs(locked) do
      r.SetMediaItemSelected(item, false)
    end
    run_action(action, flag)
    -- after a split at the cursor the new parts are the selection
    if action ~= ACTION_SPLIT_ITEMS then
      for _, item in ipairs(locked) do
        r.SetMediaItemSelected(item, true)
      end
    end
  end
end

local function before_7_62()
  -- the output was never muted when asked
  local get_track_value = r.GetMediaTrackInfo_Value
  function r.GetMediaTrackInfo_Value(track, key)
    if key == "B_MUTE" and track == r.GetMasterTrack(0) then
      return (r.GetMasterMuteSoloFlags() & 1) + 0.0
    end
    return get_track_value(track, key)
  end

  keep_locked_items_whole()

  -- there were no functions for one project region or marker
  if not r.GetRegionOrMarker then
    dofile(HERE .. "reapertino_compat_markers.lua")
  end
end

-- ---------------- 7.50: undo blocks, showing envelopes ----------------

-- The end of every undo block, also of one without a name, made an empty step when other items were
-- selected than before, and Redo was gone. So what is no undo step goes without a block. A script
-- that is still there for a moment (reaper.defer) gets no step "ReaScript: Run"
local function run_without_undo_block(fn)
  r.PreventUIRefresh(1)
  local ok, result = xpcall(fn, debug.traceback)
  r.PreventUIRefresh(-1)
  r.defer(function() end)
  if not ok then
    error(result, 0)
  end
end

-- REAPER's own "select what lies between the locators" made such a step, too
local function select_items_in_time_selection()
  local from, to = r.GetSet_LoopTimeRange2(0, false, false, 0, 0, false)
  if to <= from then
    return
  end
  for i = 0, r.CountMediaItems(0) - 1 do
    local item = r.GetMediaItem(0, i)
    local start = r.GetMediaItemInfo_Value(item, "D_POSITION")
    local length = r.GetMediaItemInfo_Value(item, "D_LENGTH")
    r.SetMediaItemSelected(item, start < to and start + length > from)
  end
end

-- It made no undo step when a line was shown, hidden, switched on or off with
-- GetSetEnvelopeInfo_String, and before 7.19 that function did not know these settings at all.
-- Written into the text of the line it makes one
local function switch_envelopes_by_their_text()
  local word_in_text = { VISIBLE = "VIS", ACTIVE = "ACT", ARM = "ARM" }
  local get_set_info = r.GetSetEnvelopeInfo_String
  function r.GetSetEnvelopeInfo_String(envelope, key, value, set)
    local word = word_in_text[key]
    if not word or not set and version >= 7019 then
      return get_set_info(envelope, key, value, set)
    end
    local ok, text = r.GetEnvelopeStateChunk(envelope, "", false)
    local present = ok and text:match("\n" .. word .. " (%d)")
    if not present then
      return false, ""
    end
    if set and present ~= value then
      local new_text = text:gsub("(\n" .. word .. " )%d", "%1" .. value, 1)
      return r.SetEnvelopeStateChunk(envelope, new_text, false), value
    end
    -- the text of the tempo track says 1 also when it was never shown
    if key == "VISIBLE" and not set and text:match("^<TEMPOENVEX") then
      present = r.GetToggleCommandState(ACTION_SHOW_TEMPO_ENVELOPE) == 1 and "1" or "0"
    end
    return true, present
  end
end

local function before_7_50()
  compat.view = run_without_undo_block

  local run_action = r.Main_OnCommand
  function r.Main_OnCommand(action, flag)
    if action ~= ACTION_SELECT_ITEMS_IN_TIME_SELECTION then
      return run_action(action, flag)
    end
    select_items_in_time_selection()
  end

  switch_envelopes_by_their_text()
end

-- ---------------- 7.46: points of automation items ----------------

-- the flag "count the points of the whole loop" of an automation item meant the opposite
local function before_7_46()
  local WHOLE_LOOP = 0x10000000
  local get_point = r.GetEnvelopePointByTimeEx
  function r.GetEnvelopePointByTimeEx(envelope, automation_item, time)
    if automation_item >= 0 then
      automation_item = automation_item ~ WHOLE_LOOP
    end
    return get_point(envelope, automation_item, time)
  end
end

-- ---------------- 7.43: frozen tracks ----------------

-- It did not say how often a track is frozen, but the text of the track does. With big plug-ins
-- that text is long, so it is read only when the first item, or the number of items or plug-ins, is
-- another one
local function before_7_43()
  local known = {} -- [GUID of the track] = {key, count}

  local function count_in_text(track)
    local _, text = r.GetTrackStateChunk(track, "", true)
    local count = 0
    for _ in text:gmatch("\n<FREEZE") do
      count = count + 1
    end
    return count
  end

  local get_track_value = r.GetMediaTrackInfo_Value
  function r.GetMediaTrackInfo_Value(track, name)
    if name ~= "I_FREEZECOUNT" then
      return get_track_value(track, name)
    end
    local first_item = r.GetTrackMediaItem(track, 0)
    local item_guid = ""
    if first_item then
      item_guid = select(2, r.GetSetMediaItemInfo_String(first_item, "GUID", "", false))
    end
    local guid = r.GetTrackGUID(track)
    local key = r.CountTrackMediaItems(track)
      .. "/"
      .. r.TrackFX_GetCount(track)
      .. "/"
      .. item_guid
    if not known[guid] or known[guid].key ~= key then
      known[guid] = { key = key, count = count_in_text(track) + 0.0 }
    end
    return known[guid].count
  end
end

-- ---------------- 7.23: tempo changes ----------------

local function before_7_23()
  dofile(HERE .. "reapertino_compat_tempo.lua")
end

-- ---------------- 7.10: settings of the project ----------------

local function before_7_10()
  -- it knew only the settings of REAPER, not those of the project. SWS knows both
  local get_setting = r.get_config_var_string
  function r.get_config_var_string(name)
    local UNKNOWN = -987654
    local ok, text = get_setting(name)
    if ok or not r.APIExists("SNM_GetIntConfigVar") then
      return ok, text
    end
    local integer = r.SNM_GetIntConfigVar(name, UNKNOWN)
    if integer ~= UNKNOWN then
      return true, tostring(integer)
    end
    local number = r.SNM_GetDoubleConfigVar(name, UNKNOWN)
    if number ~= UNKNOWN then
      return true, ("%.14f"):format(number)
    end
    return false, ""
  end

  -- before 7.03 a script could not say what happens when it is started again while it runs: REAPER
  -- asks
  if not r.set_action_options then
    r.set_action_options = function() end
  end
end

-- ---------------- Which ones run ----------------

-- From the newest to the oldest: a later one may wrap the function that an earlier one has put
-- there
local REPAIRS = {
  { 7078, before_7_78 },
  { 7074, before_7_74 },
  { 7062, before_7_62 },
  { 7050, before_7_50 },
  { 7046, before_7_46 },
  { 7043, before_7_43 },
  { 7023, before_7_23 },
  { 7010, before_7_10 },
}
for _, repair in ipairs(REPAIRS) do
  local fixed_in, apply = repair[1], repair[2]
  if version < fixed_in then
    apply()
  end
end
return compat
