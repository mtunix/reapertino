-- ReaPertino: shows in the control bar which windows and modes are switched on (metronome and
-- count-in purple, mixer dark, solo yellow ...), the cycle strip in the ruler too,
-- and picks the big position digits while the transport shows bars and beats only.
-- A theme cannot ask REAPER for these states, so this script writes them into theme parameters.
-- Nothing is saved, and other themes are left alone.
-- It also ticks "Automation" in the View menu and lights its toolbar button: REAPER knows no state
-- for scripts, somebody has to tell it.
-- It also starts reapertino_track_icons.lua, which finds the symbols for the tracks, and opens the
-- panels that were open when REAPER was closed.
-- Runs in the background: start it once per REAPER session. Starting it again replaces the running copy.
local r = reaper
pcall(dofile, debug.getinfo(1, "S").source:match("^@(.*[/\\])") .. "reapertino_compat.lua")
local SECTION, KEY = "ReaPertinoLive", "ControlBarState"
-- started by hand from the action list while it runs: REAPER ends the old copy without asking. Not
-- when __startup.lua runs this file,
-- because the setting would then hold for the user's whole start script.
if
  r.set_action_options
  and select(2, r.get_action_context()):match("reapertino_control_bar_state%.lua$")
then
  r.set_action_options(3)
end
local token = tostring(r.time_precise())
r.SetExtState(SECTION, KEY, token, false)

local function num(name)
  local ok, v = r.get_config_var_string(name)
  return ok and math.tointeger(tonumber(v)) or nil
end
local function on(id)
  return id ~= 0 and r.GetToggleCommandState(id) == 1
end
local countin = r.NamedCommandLookup("_SWS_AWCOUNTRECTOG")

-- what the position display shows, UNITS in theme/parts/transport.py: 1 = "128.4.99" of which the
-- theme shows "128.4", 2 = all of that (Show Divisions in the menu
-- of the display), 3 to 6 = another unit, 0 = two units, or the state of the transport behind it
local UNIT = { [0] = 3, [3] = 4, [4] = 5, [5] = 6 }
local function short_position()
  local transport, flags = num("projtimemode2"), num("transflags") or 0
  if transport == -1 then
    transport = num("projtimemode")
  end
  if flags & 2 == 0 then
    return 0
  end
  return transport == 2 and (r.GetExtState("ReaPertino", "lcd_divisions") == "1" and 2 or 1)
    or UNIT[transport]
    or 0
end
-- how many characters has the bar number there (6 = six or more), has it a minus, has the beat two
-- digits? The theme moves the text so that the bar always ends at the
-- same place, and puts dim zeros in front of it. These values change so rarely that the project can
-- play without the theme being laid out again all the time.
local bar_text, beat_text = "1", "1"
local function read_position()
  local unit = short_position()
  if unit ~= 1 and unit ~= 2 then
    bar_text, beat_text = "1", "1"
    return
  end
  local pos = r.GetPlayState() & 1 ~= 0 and r.GetPlayPosition() or r.GetCursorPosition()
  bar_text, beat_text = r.format_timestr_pos(pos, "", 2):match("^([^.]*)%.([^.]*)")
  bar_text, beat_text = bar_text or "1", beat_text or "1"
end

-- the values that the row above the tracks shows: 0 = "Grid", then the names in GRIDS of theme/parts/transport.py
local GRID = {
  [1] = 2,
  [1 / 2] = 3,
  [1 / 4] = 4,
  [1 / 8] = 5,
  [1 / 16] = 6,
  [1 / 32] = 7,
  [1 / 64] = 8,
  [1 / 128] = 9,
  [1 / 3] = 10,
  [1 / 6] = 11,
  [1 / 12] = 12,
  [1 / 24] = 13,
  [1 / 48] = 14,
}
local function grid()
  if on(40725) then
    return 1
  elseif on(41885) then
    return 15
  end
  local _, division = r.GetSetProjectGrid(0, false)
  if not division then
    return 0
  end
  for v, n in pairs(GRID) do
    if math.abs(v - division) < 1e-6 then
      return n
    end
  end
  return 16
end
-- what happens when a region is dragged over others: 0 Overlap, 1 No Overlap, 2 X-Fade, 3 Shuffle, 4 Shuffle All
local function drag()
  return on(40311) and 4 or on(40310) and 3 or on(41117) and 1 or on(40041) and 2 or 0
end
local function key()
  local _, v = r.GetProjExtState(0, "ReaPertino", "key")
  v = math.tointeger(tonumber(v))
  return v and v >= 0 and v < 24 and v or 0
end
local tuner = false -- is there a tuner on any track? See show_automation

-- height of the scroll bar below the strips of the mixer: only the master is higher then. Its rows
-- go up by as much (theme/rtconfig/7-mixer.txt)
local function mixer_bar()
  local m = r.GetMediaTrackInfo_Value(r.GetMasterTrack(0), "I_MCPH")
  for i = 0, r.CountTracks(0) - 1 do
    local t = r.GetTrack(0, i)
    if
      r.GetMediaTrackInfo_Value(t, "B_SHOWINMIXER") > 0
      and r.GetMediaTrackInfo_Value(t, "I_MCPW") > 0
    then
      -- more: the strips stand in several rows
      local d = math.floor(m - r.GetMediaTrackInfo_Value(t, "I_MCPH"))
      return d > 0 and d <= 40 and d or 0
    end
  end
  return 0
end
local function panel(name)
  return function()
    return on(r.NamedCommandLookup("_RSREAPERTINO_" .. name))
  end
end
local STATE = {
  lgInspector = panel("INSPECTOR"),
  lgLibrary = panel("LIBRARY"),
  lgSmart = panel("SMART"),
  lgActions = function()
    return on(40605)
  end,
  lgToolbar = function()
    return on(41297)
  end,
  lgMixer = function()
    return on(40078)
  end,
  -- not while it is behind the mixer
  lgEditor = function()
    local ed = r.MIDIEditor_GetActive()
    return ed ~= nil and (not r.BR_Win32_IsWindowVisible or r.BR_Win32_IsWindowVisible(ed))
  end,
  lgPreroll = function()
    return on(41819)
  end,
  lgSolo = function()
    return r.AnyTrackSolo(0)
  end,
  lgCountIn = function()
    return on(countin)
  end,
  lgMetronome = function()
    return on(40364)
  end,
  lgLists = panel("LISTS"),
  lgLoops = panel("LOOPS"),
  lgBay = function()
    return on(41157)
  end,
  lgPaused = function()
    return r.GetPlayState() & 2 ~= 0
  end,
  lgShortPosition = short_position,
  lgBarDigits = function()
    return math.max(1, math.min(6, #bar_text))
  end,
  lgBarMinus = function()
    return bar_text:sub(1, 1) == "-"
  end,
  lgBeatDigits = function()
    return #beat_text > 1
  end,
  lgKey = key,
  lgTimebase = function()
    return num("itemtimelock") == 0 and 1 or 0
  end,
  lgReplace = function()
    return on(41186)
  end,
  lgTuner = function()
    return tuner
  end,
  lgNotes = function()
    return on(r.NamedCommandLookup("_S&M_SHOWNOTESHELP"))
  end,
  lgGridLines = function()
    return on(40145)
  end,
  lgNames = function()
    return on(40651)
  end,
  lgAutomation = function()
    return on(r.NamedCommandLookup("_RSREAPERTINO_AUTOMATION_VIEW"))
  end,
  lgCrossfade = function()
    return on(40041)
  end,
  lgCatch = function()
    return on(40036)
  end,
  lgPointer = function()
    return not on(42616) and not on(42618)
  end,
  lgMarquee = function()
    return on(42616)
  end,
  lgRazor = function()
    return on(42618)
  end,
  lgSnap = function()
    return on(1157)
  end,
  lgWave = function()
    return (tonumber((select(2, r.get_config_var_string("projpeaksgain")))) or 1) > 1.01
  end,
  lgGrid = grid,
  lgDrag = drag,
  lgBar = mixer_bar,
}

local theme, index
local function find_parameters()
  index = {}
  for i = 0, 499 do
    local name = r.ThemeLayout_GetParameter(i)
    if not name then
      break
    end
    if STATE[name] then
      index[name] = i
    end
  end
end

-- is any automation lane visible? That is what key A looks at too. Asked again only after a change
-- in the project, and every two seconds
local project, count, again = nil, nil, 0
local function lanes_visible()
  local master = r.GetMasterTrack(0)
  for n = -1, r.CountTracks(0) - 1 do
    local t = n < 0 and master or r.GetTrack(0, n)
    for i = 0, r.CountTrackEnvelopes(t) - 1 do
      local _, v = r.GetSetEnvelopeInfo_String(r.GetTrackEnvelope(t, i), "VISIBLE", "", false)
      if v == "1" then
        return true
      end
    end
  end
  return false
end
local function tuner_there()
  for n = 0, r.CountTracks(0) - 1 do
    local t = r.GetTrack(0, n)
    for i = 0, r.TrackFX_GetRecCount(t) - 1 do
      local _, name = r.TrackFX_GetNamedConfigParm(t, 0x1000000 + i, "renamed_name")
      if name == "Tuner" then
        return true
      end
    end
  end
  return false
end
-- ticks for scripts of ours in the menus of the display
local TICKS = {
  LCD_DIVISIONS = function()
    return r.GetExtState("ReaPertino", "lcd_divisions") == "1"
  end,
  TIMEBASE_BEATS = function()
    return num("itemtimelock") ~= 0
  end,
  TIMEBASE_TIME = function()
    return num("itemtimelock") == 0
  end,
}
local function ticks()
  for name, f in pairs(TICKS) do
    local id, v = r.NamedCommandLookup("_RSREAPERTINO_" .. name), f() and 1 or 0
    if id ~= 0 and r.GetToggleCommandState(id) ~= v then
      r.SetToggleCommandState(0, id, v)
    end
  end
end
local function show_automation(now) -- and look for a tuner
  local id = r.NamedCommandLookup("_RSREAPERTINO_AUTOMATION_VIEW")
  if id == 0 then
    return
  end
  local p = r.EnumProjects(-1)
  local c = r.GetProjectStateChangeCount(p)
  if p == project and c == count and now < again then
    return
  end
  project, count, again = p, c, now + 2
  tuner = tuner_there()
  local want = lanes_visible() and 1 or 0
  if r.GetToggleCommandState(id) ~= want then
    r.SetToggleCommandState(0, id, want)
    r.RefreshToolbar2(0, id)
  end
end

-- the inspector is open until it is closed for the first time, as in Logic. Once per session: a
-- copy of this script that is started later must not close them again
local function open_panels()
  if r.GetExtState(SECTION, "PanelsOpened") ~= "" then
    return
  end
  r.SetExtState(SECTION, "PanelsOpened", "1", false)
  for _, p in ipairs({
    { "inspector", "1" },
    { "library", "0" },
    { "lists", "0" },
    { "smart", "0" },
    { "steps", "0" },
    { "flex", "0" },
  }) do
    local id, state =
      r.NamedCommandLookup("_RSREAPERTINO_" .. p[1]:upper()),
      r.GetExtState("ReaPertino", "panel_" .. p[1])
    if id ~= 0 and (state == "" and p[2] or state) == "1" and not on(id) then
      r.Main_OnCommand(id, 0)
    end
  end
end

-- The piano roll opens somewhere in the middle of the keys, and in a low window most notes are
-- outside. So when it opens on a region for the first
-- time in this session, it shows all notes: the keys at least 5 and at most 10 pixels high (Logic's
-- are 9). Selecting another region
-- takes the view along when that region would lie outside.
local ed_open, ed_take, ed_seen = false, nil, {}
-- numbers of the view, from the state of the region
local function editor_view(tk, name, n)
  local _, s = r.GetItemStateChunk(r.GetMediaItemTake_Item(tk), "", false)
  local k, v = r.GetMediaItemTakeInfo_Value(tk, "IP_TAKENUMBER"), nil
  for x in s:gmatch("\n" .. name .. " ([^\n]+)") do
    v = x
    if k == 0 then
      break
    end
    k = k - 1
  end
  local t = {}
  for x in (v or ""):gmatch("%S+") do
    t[#t + 1] = tonumber(x)
  end
  return t[n or 4] and t
end
-- another region was selected and it lies beside the part that is shown
local function out_of_sight(ed, tk)
  if not r.BR_Win32_GetWindowRect then
    return false
  end
  local v = editor_view(tk, "CFGEDITVIEW")
  local ok, x1, _, x2 = r.BR_Win32_GetWindowRect(ed)
  if not v or not ok or v[2] <= 0 then
    return false
  end
  local it = r.GetMediaItemTake_Item(tk)
  local p = r.GetMediaItemInfo_Value(it, "D_POSITION")
  local a, b =
    r.MIDI_GetPPQPosFromProjTime(tk, p),
    r.MIDI_GetPPQPosFromProjTime(tk, p + r.GetMediaItemInfo_Value(it, "D_LENGTH"))
  local from, to = v[1], v[1] + (x2 - x1 - 180) / v[2]
  return math.min(b, to) - math.max(a, from) < math.min(b - a, to - from) * 0.4
end
local function fit_piano_roll()
  local ed = r.MIDIEditor_GetActive()
  local new = ed and not ed_open
  ed_open = ed ~= nil
  local tk = ed and r.MIDIEditor_GetTake(ed)
  if not tk or not new and tk == ed_take then
    return
  end
  ed_take = tk
  if not r.ValidatePtr(tk, "MediaItem_Take*") then
    return
  end
  -- other views, or tied to the arrange window
  if
    r.GetToggleCommandStateEx(32060, 40042) ~= 1 or r.GetToggleCommandStateEx(32060, 40640) == 1
  then
    return
  end
  local _, id = r.GetSetMediaItemTakeInfo_String(tk, "GUID", "", false)
  local _, n = r.MIDI_CountEvts(tk)
  if not (new and not ed_seen[id] and n > 0) and not out_of_sight(ed, tk) then
    return
  end
  ed_seen[id] = true
  r.MIDIEditor_OnCommand(ed, 40466)
  local v = editor_view(tk, "CFGEDITVIEW")
  if not v then
    return
  end
  for _ = v[4], 4 do
    r.MIDIEditor_OnCommand(ed, 40111)
  end
  for _ = 11, math.min(v[4], 60) do
    r.MIDIEditor_OnCommand(ed, 40112)
  end
end

-- The buttons Collapse Mode and MIDI Draw of the piano roll run scripts, so their light is switched
-- here. The height of the lanes is only in the state of the region
local lane_take, lane_count, lane_again, lane_open = nil, nil, 0, false
local function light(name, want)
  local id = r.NamedCommandLookup("_RSREAPERTINO_MIDI_" .. name .. "_MIDI")
  want = want and 1 or 0
  if id ~= 0 and r.GetToggleCommandStateEx(32060, id) ~= want then
    r.SetToggleCommandState(32060, id, want)
    r.RefreshToolbar2(32060, id)
  end
end
local function show_editor(now)
  local ed = r.MIDIEditor_GetActive()
  local tk = ed and r.MIDIEditor_GetTake(ed)
  if not tk or not r.ValidatePtr(tk, "MediaItem_Take*") then
    return
  end
  light("COLLAPSE", r.GetToggleCommandStateEx(32060, 40452) == 0)
  local c = r.GetProjectStateChangeCount(0)
  if
    tk == lane_take
    and (now < lane_again or c == lane_count and select(2, r.MIDI_CountEvts(tk)) > 5000)
  then
    return
  end
  lane_take, lane_count, lane_again, lane_open = tk, c, now + 1, false
  local _, s = r.GetItemStateChunk(r.GetMediaItemTake_Item(tk), "", false)
  for _ = 1, r.GetMediaItemTakeInfo_Value(tk, "IP_TAKENUMBER") do
    s = s:sub((s:find("\nTAKE[ \n]") or 0) + 1)
  end
  -- -2 is the lane with the regions
  for kind, h in s:sub(1, s:find("\nTAKE[ \n]") or -1):gmatch("\nVELLANE (%S+) (%d+)") do
    lane_open = lane_open or kind ~= "-2" and tonumber(h) > 20
  end
  light("DRAW", lane_open)
end

-- The round + below the tracks and a double click there make a track without name and colour. It
-- gets both, like those of our own commands (L.dress_track).
-- That is no undo step of its own: Undo takes the track away as before.
local here, of_project, core = debug.getinfo(1, "S").source:match("^@(.*[/\\])"), nil, nil
-- known: the tracks at the last look; ours: tracks that were dressed here
local state_of, known, ours = nil, nil, {}
-- after every change, also when you undo back to this step: REAPER stored it before the track got
-- its name
local function dress_new_track()
  local p, n = r.EnumProjects(-1), r.GetProjectStateChangeCount(0)
  if p == of_project and n == state_of then
    return
  end
  -- first, so that an error is not repeated
  local old = p == of_project and known
  of_project, state_of, known = p, n, nil
  local all = {}
  for i = 0, r.CountTracks(0) - 1 do
    all[r.GetTrackGUID(r.GetTrack(0, i))] = true
  end
  known = all
  if not old or r.Undo_CanUndo2(0) ~= "Add new track" then
    return
  end
  local t = r.GetSelectedTrack(0, 0)
  if not t or r.CountSelectedTracks(0) ~= 1 then
    return
  end
  -- another track without a name, selected later
  local g = r.GetTrackGUID(t)
  if old[g] and not ours[g] then
    return
  end
  local _, name = r.GetSetMediaTrackInfo_String(t, "P_NAME", "", false)
  if
    name ~= ""
    or r.GetTrackColor(t) ~= 0
    or r.CountTrackMediaItems(t) > 0
    or r.TrackFX_GetCount(t) > 0
  then
    return
  end
  core = core or dofile(here .. "reapertino_core.lua")
  core.dress_track(t, false)
  ours[g] = true
end

-- "All tracks to automation off" bypasses all automation and moves the faders to the level of the
-- curves. Undo and Redo move the faders only: the bypass follows here
local off_of, off_state, off_was = nil, nil, nil
local function follow_bypass()
  local p, n = r.EnumProjects(-1), r.GetProjectStateChangeCount(0)
  if p == off_of and n == off_state then
    return
  end
  local _, off =
    r.GetSetMediaTrackInfo_String(r.GetMasterTrack(0), "P_EXT:reapertino_all_off", "", false)
  if p == off_of and off ~= off_was and (r.GetGlobalAutomationOverride() == 6) ~= (off == "1") then
    r.SetGlobalAutomationOverride(off == "1" and 6 or -1)
  end
  off_of, off_state, off_was = p, n, off
end

-- The place of the mouse, for the right-click menus "Create Empty MIDI Region", "Create Marker"
-- ...: the place where the menu was opened, not that of the entry
local mx, my, moved = nil, nil, 0
local function note_mouse(now)
  local x, y = r.GetMousePosition()
  if x == mx and y == my then
    return
  end
  -- a menu is open
  if
    r.BR_Win32_FindWindowEx and r.BR_Win32_FindWindowEx("0", "0", "__SWELL_MENU", "", true, false)
  then
    return
  end
  mx, my, moved = x, y, now
  r.SetExtState(SECTION, "Mouse", math.floor(x) .. " " .. math.floor(y), false)
end

-- the place of the playhead, for a click on the cycle strip: see L.ruler_click
local cursor_at
local function note_cursor()
  local c = r.GetCursorPosition()
  if c ~= cursor_at then
    cursor_at = c
    r.SetExtState(SECTION, "Cursor", tostring(c), false)
  end
end

-- Keys go to the docked piano roll as long as it is on top and nothing else was clicked. Two cases
-- need help: a click in the control bar (Play, Stop ...) takes the keys
-- away, and closing the mixer brings the piano roll back without giving them to it. In both the
-- next Delete would take the whole region instead of the notes.
local ed_focus, ed_visible, main_window = false, false, r.GetMainHwnd()
local function keep_editor_focus()
  local ed = r.MIDIEditor_GetActive()
  if not ed or not r.BR_Win32_GetFocus or r.DockIsChildOfDock(ed) < 0 then
    ed_focus, ed_visible = false, false
    return
  end
  local visible, f = r.BR_Win32_IsWindowVisible(ed), r.BR_Win32_GetFocus()
  local inside, h = false, f
  for _ = 1, 9 do
    if not h then
      break
    end
    if h == ed then
      inside = true
      break
    end
    h = r.BR_Win32_GetParent(h)
  end
  if visible and not inside then
    -- not when a text field has the keys, for example the tempo
    local _, title = r.BR_Win32_GetWindowText(f or main_window)
    local free = f == nil
      or f == main_window
      or title == "Transport"
      or title == "REAPER_dock"
      or not r.BR_Win32_IsWindowVisible(f)
    if free and (not ed_visible or ed_focus and r.BR_GetMouseCursorContext() == "transport") then
      r.BR_Win32_SetFocus(ed)
      inside = true
    end
  end
  ed_focus, ed_visible = inside, visible
end

-- Dragging a range in the ruler switches the cycle on, as in Logic. And the cycle always has a
-- range there: switched on without one it gets the first four bars
local loop_a, loop_b, loop_project, loop_file, loop_set, loop_on
local function cycle_by_ruler(now)
  local p, file = r.EnumProjects(-1)
  local a, b = r.GetSet_LoopTimeRange2(0, false, true, 0, 0, false)
  local set = r.GetExtState(SECTION, "Locators")
  -- not by a command or another project
  local new = p == loop_project
    and file == loop_file
    and (a ~= loop_a or b ~= loop_b)
    and set == loop_set
    and now - moved < 0.6
  local cycle = r.GetSetRepeatEx(0, -1)
  local switched = p == loop_project and file == loop_file and loop_on == 0 and cycle == 1
  loop_project, loop_file, loop_a, loop_b, loop_set, loop_on = p, file, a, b, set, cycle
  if switched and b <= a and r.GetPlayState() & 4 == 0 then
    r.GetSet_LoopTimeRange2(0, true, true, 0, r.TimeMap2_beatsToTime(0, 0, 4), false)
  end
  if
    new
    and b > a
    and r.GetSetRepeatEx(0, -1) == 0
    and r.BR_GetMouseCursorContext
    and r.BR_GetMouseCursorContext() == "ruler"
  then
    r.GetSetRepeatEx(0, 1)
  end
end

-- The cycle strip in the ruler is yellow while the cycle is on and grey while it is off, as in
-- Logic. REAPER has one colour for both. -1 = the colour of the theme.
-- The handle of the playhead takes the same colour for its outline
local strip
local function cycle_colour(ours)
  local want = ours and r.GetSetRepeat(-1) == 0 and r.ColorToNative(104, 104, 104) or -1
  if want ~= strip then
    strip = want
    r.SetThemeColor("col_tl_bgsel2", want, 0)
    r.UpdateTimeline()
  end
end

-- Software instrument tracks are armed while they are selected (REAPER's automatic record arm).
-- REAPER disarms them at once when another track is selected, also
-- while it records, and the take ends there. So the automatic is off as long as a recording runs.
-- autos: tracks whose automatic was switched off here
local autos, rec_project, rec_state = {}, nil, nil
local function keep_recording()
  local p = r.EnumProjects(-1)
  if not rec_project and r.GetPlayStateEx(p) & 4 == 4 then
    rec_project = p
    for i = 0, r.CountTracks(p) - 1 do
      local t = r.GetTrack(p, i)
      if
        r.GetMediaTrackInfo_Value(t, "B_AUTO_RECARM") == 1
        and r.GetMediaTrackInfo_Value(t, "I_RECARM") == 1
      then
        r.SetMediaTrackInfo_Value(t, "B_AUTO_RECARM", 0)
        if r.GetMediaTrackInfo_Value(t, "I_RECARM") == 0 then
          r.SetMediaTrackInfo_Value(t, "I_RECARM", 1)
        end
        autos[r.GetTrackGUID(t)] = true
      end
    end
    return
  end
  if
    rec_project
    and (not r.ValidatePtr(rec_project, "ReaProject*") or r.GetPlayStateEx(rec_project) & 4 == 0)
  then
    rec_project, rec_state = nil, nil
  elseif rec_project then
    return
  end
  -- on again after the recording, and after an Undo back to a step from the time of the recording
  if not next(autos) then
    return
  end
  local n = r.GetProjectStateChangeCount(p)
  if n == rec_state or rec_state and not r.Undo_CanRedo2(p) then
    return
  end
  rec_state = n
  for i = 0, r.CountTracks(p) - 1 do
    local t = r.GetTrack(p, i)
    if
      autos[r.GetTrackGUID(t)]
      and r.GetMediaTrackInfo_Value(t, "B_AUTO_RECARM") == 0
      and r.GetMediaTrackInfo_Value(t, "I_RECARM") == 1
    then
      if not r.IsTrackSelected(t) then
        r.SetMediaTrackInfo_Value(t, "I_RECARM", 0)
      end
      r.SetMediaTrackInfo_Value(t, "B_AUTO_RECARM", 1)
    end
  end
end

-- a short hint of our commands ("Select a MIDI region first") goes after three seconds, REAPER
-- would leave it until the mouse moves
local function clear_hint(now)
  local t = tonumber(r.GetExtState(SECTION, "Tip"))
  if not t or now >= t and now < t + 3 then
    return
  end
  r.DeleteExtState(SECTION, "Tip", false)
  r.TrackCtl_SetToolTip("", 0, 0, true)
end

local due, panels = 0, r.time_precise() + 0.6 -- when REAPER's own windows stand
local function update() -- returns true to go on
  if r.GetExtState(SECTION, KEY) ~= token then
    return false
  end
  local now = r.time_precise()
  pcall(note_mouse, now)
  pcall(note_cursor)
  pcall(keep_editor_focus)
  pcall(keep_recording)
  if now >= due then
    due = now + 0.15
    if panels and now > panels then
      panels = nil
      pcall(open_panels)
    end
    pcall(clear_hint, now)
    pcall(follow_bypass)
    pcall(show_automation, now)
    pcall(ticks)
    pcall(fit_piano_roll)
    pcall(show_editor, now)
    pcall(cycle_by_ruler, now)
    if next(index or {}) then
      pcall(dress_new_track)
    end
    local file = r.GetLastColorThemeFile()
    if file ~= theme then
      theme, strip = file, nil
      find_parameters()
    end
    read_position()
    pcall(cycle_colour, next(index) ~= nil)
    local changed = false
    for name, i in pairs(index) do
      local want = STATE[name]()
      if type(want) ~= "number" then
        want = want and 1 or 0
      end
      local found, _, value = r.ThemeLayout_GetParameter(i)
      if found ~= name then
        theme = nil
        break
      end
      if value ~= want then
        r.ThemeLayout_SetParameter(i, want, false)
        changed = true
      end
    end
    if changed then
      r.ThemeLayout_RefreshAll()
    end
  end
  return true
end
-- __startup.lua may start other scripts too, and all of them share one Lua state: an error in here
-- must never leave this function.
-- After an error it goes on, but not for ever.
local bad = 0
local function loop()
  local ok, go_on = pcall(update)
  bad = ok and 0 or bad + 1
  if ok and go_on or not ok and bad < 20 then
    r.defer(loop)
  end
end
loop()
pcall(function()
  dofile(debug.getinfo(1, "S").source:match("^@(.*[/\\])") .. "reapertino_track_icons.lua").run()
end)
