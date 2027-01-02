-- The helper: runs in the background as long as REAPER is open and does what neither a theme nor a
-- command can do. Start it once per REAPER session. Starting it again replaces the running copy.
--
-- 1. It shows in the control bar which windows and modes are switched on (metronome and count-in
--    purple, mixer dark, solo yellow ...). A theme cannot ask REAPER for these states, so this
--    script writes them into theme parameters, see STATE. Nothing is saved, and other themes are
--    left alone.
-- 2. It ticks our own entries in the menus and lights our buttons: REAPER knows no state for
--    scripts, somebody has to tell it.
-- 3. It helps where REAPER behaves in another way than Logic: the piano roll shows all notes when
--    it opens, keeps the keys, leaves a track alternative that is hidden and can show the other
--    regions of the track, a range drawn in the ruler switches the cycle on, playing jumps over
--    the cycle area while Skip Cycle is on, new tracks get a name, a recording goes on when another
--    track is selected, track stacks open and close together in the track list and the mixer
--    (reapertino_track_stacks.lua).
-- 4. It notes the place of the mouse and of the playhead for the commands (reapertino_core_*.lua).
-- 5. It keeps every Analyzer right behind its ReaEQ, also when REAPER itself moves plug-ins.
-- 6. At the start it opens the panels that were open when REAPER was closed, with the same ones in
--    front, and starts reapertino_track_icons.lua, which finds the symbols for the tracks.
-- 7. It ends the notes of a MIDI effect of ours that is bypassed: reapertino_midi_quiet.lua.
-- 8. It tells the theme the levels of the tracks: reapertino_header_level.lua.
-- 9. It corrects the new part of a region with Flex Pitch that was made longer, also with the mouse:
--    reapertino_pitch_pulled.lua.
--
-- Each job is one function here; the end of the file says which one runs how often.
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
pcall(dofile, HERE .. "reapertino_compat.lua")
local other_regions = dofile(HERE .. "reapertino_other_regions.lua")
local theme_parameters = dofile(HERE .. "reapertino_theme_parameters.lua")

-- seconds between two looks. Only a few jobs run more often: each time REAPER lets scripts run,
-- about 30 times a second
local PAUSE_BETWEEN_LOOKS = 0.15
local ERRORS_BEFORE_END = 20 -- one after the other
local OPEN_PANELS_AFTER = 0.6 -- seconds after the start, when REAPER's own windows stand

-- what is saved with REAPER's settings, and what counts for this session only
local SAVED, LIVE = "ReaPertino", "ReaPertinoLive"
local LIVE_HELPER = "ControlBarState" -- which copy of this script runs

local ACTION_SNAP = 1157
local ACTION_CATCH_PLAYHEAD = 40036
local ACTION_AUTO_CROSSFADE = 40041
local ACTION_MIXER = 40078
local ACTION_GRID_LINES = 40145
local ACTION_RIPPLE_ONE_TRACK = 40310
local ACTION_RIPPLE_ALL_TRACKS = 40311
local ACTION_METRONOME = 40364
local ACTION_ACTION_LIST = 40605
local ACTION_ITEM_NAMES = 40651
local ACTION_GRID_OF_BARS = 40725
local ACTION_TRIM_BEHIND_ITEMS = 41117
local ACTION_PROJECT_BAY = 41157
local ACTION_TAPE_MODE = 41186
local ACTION_TOOLBAR = 41297
local ACTION_GRID_OF_FRAMES = 41885
local ACTION_MARQUEE_TOOL = 42616 -- mouse modifiers A, see MOUSE in reapertino_core_setup.lua
local ACTION_RAZOR_TOOL = 42618 -- mouse modifiers B

local MIDI_EDITOR = 32060 -- the section of the actions that follow
local EDITOR_PIANO_ROLL_MODE = 40042
local EDITOR_HIGHER_KEYS = 40111
local EDITOR_LOWER_KEYS = 40112
local EDITOR_SHOW_ALL_KEYS = 40452
local EDITOR_ZOOM_TO_CONTENT = 40466
local EDITOR_TIED_TO_ARRANGE = 40640

-- the bits of GetPlayState
local PLAYING, PAUSED, RECORDING = 1, 2, 4

-- ---------------- One copy at a time ----------------

-- started by hand from the action list while it runs: REAPER ends the old copy without asking. Not
-- when __startup.lua runs this file, because the setting would then hold for the user's whole start
-- script
local started_by_hand =
  select(2, r.get_action_context()):match("reapertino_control_bar_state%.lua$")
if r.set_action_options and started_by_hand then
  local END_AND_START_ANEW = 3
  r.set_action_options(END_AND_START_ANEW)
end

local token = tostring(r.time_precise())
r.SetExtState(LIVE, LIVE_HELPER, token, false)

local function another_copy_runs()
  return r.GetExtState(LIVE, LIVE_HELPER) ~= token
end

-- ---------------- Questions to REAPER ----------------

local function number_setting(name)
  local ok, value = r.get_config_var_string(name)
  return ok and math.tointeger(tonumber(value)) or nil
end

local function is_on(action)
  return action ~= 0 and r.GetToggleCommandState(action) == 1
end

-- one of our own commands: "LISTS"
local function own_action(name)
  return r.NamedCommandLookup("_RSREAPERTINO_" .. name)
end

local function is_recording()
  return r.GetPlayState() & RECORDING ~= 0
end

local function current_project()
  return (r.EnumProjects(-1))
end

-- ---------------- The position display ----------------

-- What it shows, for the parameter lgShortPosition of theme/rtconfig/8-transport.txt
local DISPLAY_TWO_UNITS = 0 -- or the state of the transport behind it
local DISPLAY_BAR_AND_BEAT = 1 -- "128.4.99", of which the theme shows "128.4"
local DISPLAY_ALL_OF_BARS = 2 -- Show Divisions in the menu of the display
local DISPLAY_OF_TIME_MODE = { [0] = 3, [3] = 4, [4] = 5, [5] = 6 } -- [REAPER's setting] = another unit

local function shows_divisions()
  return r.GetExtState(SAVED, "lcd_divisions") == "1"
end

local function display_unit()
  local time_mode = number_setting("projtimemode2")
  if time_mode == -1 then -- the same as the ruler
    time_mode = number_setting("projtimemode")
  end
  local shows_one_unit = (number_setting("transflags") or 0) & 2 ~= 0
  if not shows_one_unit then
    return DISPLAY_TWO_UNITS
  end
  local BARS_AND_BEATS = 2
  if time_mode == BARS_AND_BEATS then
    return shows_divisions() and DISPLAY_ALL_OF_BARS or DISPLAY_BAR_AND_BEAT
  end
  return DISPLAY_OF_TIME_MODE[time_mode] or DISPLAY_TWO_UNITS
end

-- How many characters has the bar number there, has it a minus, has the beat two digits? The theme
-- moves the text so that the bar always ends at the same place, and puts dim zeros in front of it.
-- These values change so rarely that the project can play without the theme being laid out again
-- all the time.
local bar_text, beat_text = "1", "1"

local function read_position()
  bar_text, beat_text = "1", "1"
  local unit = display_unit()
  if unit ~= DISPLAY_BAR_AND_BEAT and unit ~= DISPLAY_ALL_OF_BARS then
    return
  end
  local is_playing = r.GetPlayState() & PLAYING ~= 0
  local position = is_playing and r.GetPlayPosition() or r.GetCursorPosition()
  local BARS_AND_BEATS = 2
  local text = r.format_timestr_pos(position, "", BARS_AND_BEATS)
  local bar, beat = text:match("^([^.]*)%.([^.]*)")
  bar_text, beat_text = bar or "1", beat or "1"
end

-- ---------------- The values in the row above the tracks ----------------

-- The grid: [part of a whole note] = its number for the parameter lgGrid of theme/rtconfig/8-transport.txt
local GRID_PLACE = {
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
local GRID_UNKNOWN, GRID_BAR, GRID_FRAMES, GRID_OTHER = 0, 1, 15, 16

local function grid()
  if is_on(ACTION_GRID_OF_BARS) then
    return GRID_BAR
  elseif is_on(ACTION_GRID_OF_FRAMES) then
    return GRID_FRAMES
  end
  local _, division = r.GetSetProjectGrid(0, false)
  if not division then
    return GRID_UNKNOWN
  end
  for value, place in pairs(GRID_PLACE) do
    if math.abs(value - division) < 1e-6 then
      return place
    end
  end
  return GRID_OTHER
end

-- what happens when a region is dragged over others
local function drag_mode()
  local OVERLAP, NO_OVERLAP, CROSSFADE, SHUFFLE, SHUFFLE_ALL = 0, 1, 2, 3, 4
  if is_on(ACTION_RIPPLE_ALL_TRACKS) then
    return SHUFFLE_ALL
  elseif is_on(ACTION_RIPPLE_ONE_TRACK) then
    return SHUFFLE
  elseif is_on(ACTION_TRIM_BEHIND_ITEMS) then
    return NO_OVERLAP
  elseif is_on(ACTION_AUTO_CROSSFADE) then
    return CROSSFADE
  end
  return OVERLAP
end

-- ---------------- Other values for the theme ----------------

-- the key of the song, 0 to 23
local function song_key()
  local _, text = r.GetProjExtState(0, SAVED, "key")
  local key = math.tointeger(tonumber(text))
  return key and key >= 0 and key < 24 and key or 0
end

-- Height of the scroll bar below the strips of the mixer: only the master is higher then. Its rows
-- go up by as much (theme/rtconfig/7-mixer.txt)
local function mixer_scroll_bar()
  local master_height = r.GetMediaTrackInfo_Value(r.GetMasterTrack(0), "I_MCPH")
  for i = 0, r.CountTracks(0) - 1 do
    local track = r.GetTrack(0, i)
    if
      r.GetMediaTrackInfo_Value(track, "B_SHOWINMIXER") > 0
      and r.GetMediaTrackInfo_Value(track, "I_MCPW") > 0
    then
      local difference = math.floor(master_height - r.GetMediaTrackInfo_Value(track, "I_MCPH"))
      -- more: the strips stand in several rows
      return difference > 0 and difference <= 40 and difference or 0
    end
  end
  return 0
end

-- not while it is behind the mixer
local function piano_roll_visible()
  local editor = r.MIDIEditor_GetActive()
  return editor ~= nil and (not r.BR_Win32_IsWindowVisible or r.BR_Win32_IsWindowVisible(editor))
end

-- found by look_at_project
local has_tuner = false

-- the commands, loaded when they are needed
local commands

local function load_commands()
  commands = commands or dofile(HERE .. "reapertino_core.lua")
  return commands
end

-- Skip Cycle: does playing jump over the cycle area? (reapertino_core_skip.lua). Most projects
-- never use it
local function skips_cycle()
  local _, swapped = r.GetProjExtState(0, SAVED, "skip_cycle")
  return swapped == "1" and load_commands().skips_cycle()
end

-- the functions below for STATE: is this action, this command of ours on?
local function action(id)
  return function()
    return is_on(id)
  end
end
local function command(name)
  return function()
    return is_on(own_action(name))
  end
end

local ACTION_COUNT_IN = r.NamedCommandLookup("_SWS_AWCOUNTRECTOG")

-- What the theme gets: [theme parameter] = function that returns a number, or true or false
local STATE = {
  -- windows
  lgInspector = command("INSPECTOR"),
  lgLibrary = command("LIBRARY"),
  lgSmart = command("SMART"),
  lgLists = command("LISTS"),
  lgLoops = command("LOOPS"),
  lgActions = action(ACTION_ACTION_LIST),
  lgToolbar = action(ACTION_TOOLBAR),
  lgMixer = action(ACTION_MIXER),
  lgBay = action(ACTION_PROJECT_BAY),
  lgEditor = piano_roll_visible,
  lgNotes = function()
    return is_on(r.NamedCommandLookup("_S&M_SHOWNOTESHELP"))
  end,

  -- transport and modes
  lgCountIn = action(ACTION_COUNT_IN),
  lgMetronome = action(ACTION_METRONOME),
  lgReplace = action(ACTION_TAPE_MODE),
  lgSolo = function()
    return r.AnyTrackSolo(0)
  end,
  lgSkip = skips_cycle,
  lgPaused = function()
    return r.GetPlayState() & PAUSED ~= 0
  end,
  lgTuner = function()
    return has_tuner
  end,

  -- the display
  lgShortPosition = display_unit,
  lgBarDigits = function()
    return math.max(1, math.min(6, #bar_text)) -- 6: six or more
  end,
  lgBarMinus = function()
    return bar_text:sub(1, 1) == "-"
  end,
  lgBeatDigits = function()
    return #beat_text > 1
  end,
  lgKey = song_key,
  lgTimebase = function()
    return number_setting("itemtimelock") == 0 and 1 or 0
  end,

  -- the row above the tracks
  lgGridLines = action(ACTION_GRID_LINES),
  lgNames = action(ACTION_ITEM_NAMES),
  lgAutomation = command("AUTOMATION_VIEW"),
  lgCrossfade = action(ACTION_AUTO_CROSSFADE),
  lgCatch = action(ACTION_CATCH_PLAYHEAD),
  lgSnap = action(ACTION_SNAP),
  lgMarquee = action(ACTION_MARQUEE_TOOL),
  lgRazor = action(ACTION_RAZOR_TOOL),
  lgPointer = function()
    return not is_on(ACTION_MARQUEE_TOOL) and not is_on(ACTION_RAZOR_TOOL)
  end,
  lgWave = function()
    local _, gain = r.get_config_var_string("projpeaksgain")
    return (tonumber(gain) or 1) > 1.01
  end,
  lgGrid = grid,
  lgDrag = drag_mode,

  -- the mixer
  lgBar = mixer_scroll_bar,
}

-- ---------------- Writing them into the theme ----------------

local names_of_state = {}
for name in pairs(STATE) do
  names_of_state[#names_of_state + 1] = name
end
local theme = theme_parameters.of(names_of_state)
local theme_is_ours = false -- as far as the last look told

local function write_parameters()
  if not theme_is_ours then
    return
  end
  local changed = false
  for name, state in pairs(STATE) do
    local value = state()
    if type(value) ~= "number" then
      value = value and 1 or 0
    end
    changed = theme.tell(name, value) or changed
  end
  if changed then
    r.ThemeLayout_RefreshAll()
  end
end

-- The cycle strip in the ruler is yellow while the cycle is on and grey while it is off, as in
-- Logic. REAPER has one colour for both. The handle of the playhead takes the same colour for its
-- outline. Skip Cycle: the strip is orange, and what is skipped is dark on all tracks
local COLOUR_OF_THEME = -1
local STRIP_OFF = r.ColorToNative(104, 104, 104)
local STRIP_SKIP = r.ColorToNative(226, 112, 46)
local SHADE_COLOUR = r.ColorToNative(0, 0, 0)
local SHADE_MODE = 0x20000 | 115 << 8 -- as the theme writes it: normal, 115 of 256
local strip_colour, area_is_dark
-- what REAPER answered right after they were set. With its own colour controls for the theme that is
-- another number than the one it got
local strip_answer, area_answer

local function colour_cycle_strip()
  local colour = COLOUR_OF_THEME
  local skip = false
  if theme_is_ours then
    skip = skips_cycle()
    if skip then
      colour = STRIP_SKIP
    elseif r.GetSetRepeat(-1) == 0 then
      colour = STRIP_OFF
    end
  end
  -- loading the same theme again brings its colours back
  local strip_is_lost = colour ~= COLOUR_OF_THEME
    and r.GetThemeColor("col_tl_bgsel2", 0) ~= strip_answer
  if colour ~= strip_colour or strip_is_lost then
    strip_colour = colour
    r.SetThemeColor("col_tl_bgsel2", colour, 0)
    strip_answer = r.GetThemeColor("col_tl_bgsel2", 0)
    r.UpdateTimeline()
  end
  local shade_is_lost = skip and r.GetThemeColor("col_tl_bgsel", 0) ~= area_answer
  if skip ~= area_is_dark or shade_is_lost then
    area_is_dark = skip
    r.SetThemeColor("col_tl_bgsel", skip and SHADE_COLOUR or COLOUR_OF_THEME, 0)
    area_answer = r.GetThemeColor("col_tl_bgsel", 0)
    r.SetThemeColor("timesel_drawmode", skip and SHADE_MODE or COLOUR_OF_THEME, 0)
    r.UpdateArrange()
    r.UpdateTimeline()
  end
end

-- ---------------- Ticks in menus, lights of buttons ----------------

-- section: 0 = main window, or MIDI_EDITOR. true when that was a change
local function set_light(section, command_id, on)
  local state = on and 1 or 0
  if command_id == 0 or r.GetToggleCommandStateEx(section, command_id) == state then
    return false
  end
  r.SetToggleCommandState(section, command_id, state)
  return true
end

-- the menus of the display
local function tick_menus()
  local item_timebase = number_setting("itemtimelock")
  set_light(0, own_action("LCD_DIVISIONS"), shows_divisions())
  set_light(0, own_action("TIMEBASE_BEATS"), item_timebase ~= 0)
  set_light(0, own_action("TIMEBASE_TIME"), item_timebase == 0)
  set_light(0, own_action("SKIP_CYCLE"), skips_cycle())
end

local function an_automation_lane_is_visible()
  local master = r.GetMasterTrack(0)
  for i = -1, r.CountTracks(0) - 1 do
    local track = i < 0 and master or r.GetTrack(0, i)
    for k = 0, r.CountTrackEnvelopes(track) - 1 do
      local envelope = r.GetTrackEnvelope(track, k)
      local _, visible = r.GetSetEnvelopeInfo_String(envelope, "VISIBLE", "", false)
      if visible == "1" then
        return true
      end
    end
  end
  return false
end

-- L.tuner puts it among the input effects
local function a_track_has_a_tuner()
  local FIRST_INPUT_EFFECT = 0x1000000
  for i = 0, r.CountTracks(0) - 1 do
    local track = r.GetTrack(0, i)
    for k = 0, r.TrackFX_GetRecCount(track) - 1 do
      local _, name = r.TrackFX_GetNamedConfigParm(track, FIRST_INPUT_EFFECT + k, "renamed_name")
      if name == "Tuner" then
        return true
      end
    end
  end
  return false
end

-- Is any automation lane visible (that is what key A looks at too), is there a tuner? Asked again
-- only after a change in the project, and every two seconds
local looked_at = { project = nil, changes = nil }
local next_look_at_project = 0

local function look_at_project(now)
  local automation = own_action("AUTOMATION_VIEW")
  if automation == 0 then
    return
  end
  local project = current_project()
  local changes = r.GetProjectStateChangeCount(project)
  local is_known = project == looked_at.project and changes == looked_at.changes
  if is_known and now < next_look_at_project then
    return
  end
  looked_at = { project = project, changes = changes }
  next_look_at_project = now + 2
  has_tuner = a_track_has_a_tuner()
  if set_light(0, automation, an_automation_lane_is_visible()) then
    r.RefreshToolbar2(0, automation)
  end
end

-- ---------------- Piano roll: what it shows ----------------

-- does most of this region lie beside the part that is shown?
local function is_out_of_sight(editor, take)
  if not r.BR_Win32_GetWindowRect then
    return false
  end
  local view = other_regions.editor_view(take)
  local ok, window_left, _, window_right = r.BR_Win32_GetWindowRect(editor)
  if not view or not ok or view.pixels_per_ppq <= 0 then
    return false
  end
  local item = r.GetMediaItemTake_Item(take)
  local start = r.GetMediaItemInfo_Value(item, "D_POSITION")
  local stop = start + r.GetMediaItemInfo_Value(item, "D_LENGTH")
  local from = r.MIDI_GetPPQPosFromProjTime(take, start)
  local to = r.MIDI_GetPPQPosFromProjTime(take, stop)
  local KEYBOARD_WIDTH = 180
  local view_width = (window_right - window_left - KEYBOARD_WIDTH) / view.pixels_per_ppq
  local view_from, view_to = view.left, view.left + view_width
  local seen = math.min(to, view_to) - math.max(from, view_from)
  return seen < math.min(to - from, view_to - view_from) * 0.4
end

-- The piano roll opens somewhere in the middle of the keys, and in a low window most notes are
-- outside. So when it opens on a region for the first time in this session, it shows all notes: the
-- keys at least 5 and at most 10 pixels high (Logic's are 9). Selecting another region takes the
-- view along when that region would lie outside.
local LOWEST_KEY, HIGHEST_KEY = 5, 10
local editor_was_open = false
local last_editor_take
local fitted_takes = {} -- [GUID] = true

local function fit_piano_roll()
  local editor = r.MIDIEditor_GetActive()
  local just_opened = editor and not editor_was_open
  editor_was_open = editor ~= nil
  local take = editor and r.MIDIEditor_GetTake(editor)
  if not take or not just_opened and take == last_editor_take then
    return
  end
  last_editor_take = take
  if not r.ValidatePtr(take, "MediaItem_Take*") then
    return
  end
  local is_piano_roll = r.GetToggleCommandStateEx(MIDI_EDITOR, EDITOR_PIANO_ROLL_MODE) == 1
  local is_tied = r.GetToggleCommandStateEx(MIDI_EDITOR, EDITOR_TIED_TO_ARRANGE) == 1
  if not is_piano_roll or is_tied then
    return
  end

  local _, guid = r.GetSetMediaItemTakeInfo_String(take, "GUID", "", false)
  local _, note_count = r.MIDI_CountEvts(take)
  local opens_first_time = just_opened and not fitted_takes[guid] and note_count > 0
  if not opens_first_time and not is_out_of_sight(editor, take) then
    return
  end
  fitted_takes[guid] = true
  r.MIDIEditor_OnCommand(editor, EDITOR_ZOOM_TO_CONTENT)
  local view = other_regions.editor_view(take)
  if not view then
    return
  end
  -- one pixel each time
  for _ = view.key_height, LOWEST_KEY - 1 do
    r.MIDIEditor_OnCommand(editor, EDITOR_HIGHER_KEYS)
  end
  for _ = HIGHEST_KEY + 1, math.min(view.key_height, 60) do
    r.MIDIEditor_OnCommand(editor, EDITOR_LOWER_KEYS)
  end
end

-- ---------------- Piano roll: the other regions of the track ----------------

local function keep_other_regions()
  other_regions.hold_score()
  other_regions.leave_hidden()
  if other_regions.is_on() then
    other_regions.look()
  end
end

-- ---------------- Piano roll: its buttons ----------------

local function light_editor_button(name, on)
  local command_id = own_action("MIDI_" .. name .. "_MIDI")
  if set_light(MIDI_EDITOR, command_id, on) then
    r.RefreshToolbar2(MIDI_EDITOR, command_id)
  end
end

-- is a lane for velocity or controllers open below the keys? Their height is only in the state of
-- the region
local function has_open_lane(take)
  local NEXT_TAKE = "\nTAKE[ \n]"
  local LANE_WITH_REGIONS = "-2"
  local _, state = r.GetItemStateChunk(r.GetMediaItemTake_Item(take), "", false)
  for _ = 1, r.GetMediaItemTakeInfo_Value(take, "IP_TAKENUMBER") do
    state = state:sub((state:find(NEXT_TAKE) or 0) + 1)
  end
  local state_of_take = state:sub(1, state:find(NEXT_TAKE) or -1)
  for lane, height in state_of_take:gmatch("\nVELLANE (%S+) (%d+)") do
    if lane ~= LANE_WITH_REGIONS and tonumber(height) > 20 then
      return true
    end
  end
  return false
end

-- Collapse Mode and MIDI Draw run scripts, so their light is switched here
local lanes_of = { take = nil, changes = nil }
local next_look_at_lanes = 0

local function light_editor_buttons(now)
  local editor = r.MIDIEditor_GetActive()
  local take = editor and r.MIDIEditor_GetTake(editor)
  if not take or not r.ValidatePtr(take, "MediaItem_Take*") then
    return
  end
  local shows_all_keys = r.GetToggleCommandStateEx(MIDI_EDITOR, EDITOR_SHOW_ALL_KEYS) ~= 0
  light_editor_button("COLLAPSE", not shows_all_keys)
  light_editor_button("OTHER_REGIONS", other_regions.is_on())

  local changes = r.GetProjectStateChangeCount(0)
  if take == lanes_of.take then
    if now < next_look_at_lanes then
      return
    end
    -- the state of a region with many notes is long
    local note_count = select(2, r.MIDI_CountEvts(take))
    if changes == lanes_of.changes and note_count > 5000 then
      return
    end
  end
  lanes_of = { take = take, changes = changes }
  next_look_at_lanes = now + 1
  light_editor_button("DRAW", has_open_lane(take))
end

-- ---------------- Piano roll: the keys stay with it ----------------

local function is_inside(window, outer)
  for _ = 1, 9 do
    if not window then
      return false
    end
    if window == outer then
      return true
    end
    window = r.BR_Win32_GetParent(window)
  end
  return false
end

-- Keys go to the docked piano roll as long as it is on top and nothing else was clicked. Two cases
-- need help: a click in the control bar (Play, Stop ...) takes the keys away, and closing the mixer
-- brings the piano roll back without giving them to it. In both the next Delete would take the
-- whole region instead of the notes.
local main_window = r.GetMainHwnd()
local editor_had_keys, editor_was_visible = false, false

local function keep_keys_in_editor()
  local editor = r.MIDIEditor_GetActive()
  if not editor or not r.BR_Win32_GetFocus or r.DockIsChildOfDock(editor) < 0 then
    editor_had_keys, editor_was_visible = false, false
    return
  end
  local visible = r.BR_Win32_IsWindowVisible(editor)
  local focus = r.BR_Win32_GetFocus()
  local has_keys = is_inside(focus, editor)
  if visible and not has_keys then
    -- not when a text field has the keys, for example the tempo
    local _, title = r.BR_Win32_GetWindowText(focus or main_window)
    local nothing_else_has_them = focus == nil
      or focus == main_window
      or title == "Transport"
      or title == "REAPER_dock"
      or not r.BR_Win32_IsWindowVisible(focus)
    local came_back = not editor_was_visible
    if
      nothing_else_has_them
      and (came_back or editor_had_keys and r.BR_GetMouseCursorContext() == "transport")
    then
      r.BR_Win32_SetFocus(editor)
      has_keys = true
    end
  end
  editor_had_keys, editor_was_visible = has_keys, visible
end

-- ---------------- New tracks ----------------

-- The round + below the tracks and a double click there make a track without name and colour. It
-- gets both, like those of our own commands (L.dress_track). That is no undo step of its own: Undo
-- takes the track away as before.
local last_tracks = { project = nil, changes = nil, guids = nil } -- at the last look; guids: [GUID] = true
local dressed = {} -- [GUID] = true: tracks that got their name here

local function is_bare(track)
  local _, name = r.GetSetMediaTrackInfo_String(track, "P_NAME", "", false)
  return name == ""
    and r.GetTrackColor(track) == 0
    and r.CountTrackMediaItems(track) == 0
    and r.TrackFX_GetCount(track) == 0
end

-- after every change, also when you undo back to this step: REAPER stored it before the track got
-- its name
local function dress_new_track()
  local project, changes = current_project(), r.GetProjectStateChangeCount(0)
  local same_project = project == last_tracks.project
  if same_project and changes == last_tracks.changes then
    return
  end
  local guids_before = same_project and last_tracks.guids
  -- first, so that an error is not repeated
  last_tracks = { project = project, changes = changes }
  local guids = {}
  for i = 0, r.CountTracks(0) - 1 do
    guids[r.GetTrackGUID(r.GetTrack(0, i))] = true
  end
  last_tracks.guids = guids

  if not guids_before or r.Undo_CanUndo2(0) ~= "Add new track" then
    return
  end
  local track = r.GetSelectedTrack(0, 0)
  if not track or r.CountSelectedTracks(0) ~= 1 then
    return
  end
  local guid = r.GetTrackGUID(track)
  local was_there = guids_before[guid] and not dressed[guid]
  if was_there or not is_bare(track) then
    return -- another track without a name, selected later
  end
  load_commands().dress_track(track, false)
  dressed[guid] = true
end

-- ---------------- Automation off for all tracks ----------------

-- "All tracks to automation off" bypasses all automation and moves the faders to the level of the
-- curves. Undo and Redo move the faders only: the bypass follows here. L.automation_all writes the
-- mark into the master track
local last_bypass = { project = nil, changes = nil, mark = nil }

local function follow_bypass()
  local project, changes = current_project(), r.GetProjectStateChangeCount(0)
  local same_project = project == last_bypass.project
  if same_project and changes == last_bypass.changes then
    return
  end
  local _, mark =
    r.GetSetMediaTrackInfo_String(r.GetMasterTrack(0), "P_EXT:reapertino_all_off", "", false)
  local BYPASS, NO_OVERRIDE = 6, -1
  local is_bypassed = r.GetGlobalAutomationOverride() == BYPASS
  local should_be_bypassed = mark == "1"
  if same_project and mark ~= last_bypass.mark and is_bypassed ~= should_be_bypassed then
    r.SetGlobalAutomationOverride(should_be_bypassed and BYPASS or NO_OVERRIDE)
  end
  last_bypass = { project = project, changes = changes, mark = mark }
end

-- ---------------- The Analyzers of the equalizers ----------------

local analyzer -- reapertino_analyzer.lua, false: it cannot be loaded

local function keep_analyzers()
  if analyzer == nil then
    local ok, loaded = pcall(dofile, HERE .. "reapertino_analyzer.lua")
    analyzer = ok and loaded
  end
  if analyzer then
    analyzer.keep_settled()
  end
end

-- ---------------- Flex Pitch in regions that were made longer ----------------

local pitch_is_there, pulled_regions = pcall(dofile, HERE .. "reapertino_pitch_pulled.lua")

local function look_for_pulled_regions()
  if pitch_is_there then
    pulled_regions.look()
  end
end

local function correct_pulled_regions()
  if pitch_is_there then
    pulled_regions.work()
  end
end

-- ---------------- Places for the commands ----------------

-- The place of the mouse, for the right-click menus "Create Empty MIDI Region", "Create Marker"
-- ...: the place where the menu was opened, not that of the entry
local mouse_x, mouse_y
local mouse_moved_at = 0

local function a_menu_is_open()
  return r.BR_Win32_FindWindowEx
    and r.BR_Win32_FindWindowEx("0", "0", "__SWELL_MENU", "", true, false)
end

local function note_mouse(now)
  local x, y = r.GetMousePosition()
  if x == mouse_x and y == mouse_y or a_menu_is_open() then
    return
  end
  mouse_x, mouse_y, mouse_moved_at = x, y, now
  r.SetExtState(LIVE, "Mouse", math.floor(x) .. " " .. math.floor(y), false)
end

-- the place of the playhead, for a click on the cycle strip: see L.ruler_click
local last_cursor

local function note_cursor()
  local cursor = r.GetCursorPosition()
  if cursor ~= last_cursor then
    last_cursor = cursor
    r.SetExtState(LIVE, "Cursor", tostring(cursor), false)
  end
end

-- ---------------- The cycle ----------------

-- Dragging a range in the ruler switches the cycle on, as in Logic. And the cycle always has a
-- range there: switched on without one it gets the first four bars.
-- commands: a text that our own commands change when they set the locators
local last_cycle =
  { project = nil, file = nil, from = nil, to = nil, commands = nil, repeats = nil }

local function mouse_is_over_ruler()
  return r.BR_GetMouseCursorContext and r.BR_GetMouseCursorContext() == "ruler"
end

local function follow_ruler(now)
  local project, file = r.EnumProjects(-1)
  local from, to = r.GetSet_LoopTimeRange2(0, false, true, 0, 0, false)
  local last = last_cycle
  local present = {
    project = project,
    file = file,
    from = from,
    to = to,
    commands = r.GetExtState(LIVE, "Locators"),
    repeats = r.GetSetRepeatEx(0, -1),
  }
  last_cycle = present

  local same_project = project == last.project and file == last.file
  local switched_on = same_project and last.repeats == 0 and present.repeats == 1
  if switched_on and to <= from and not is_recording() then
    local four_bars = r.TimeMap2_beatsToTime(0, 0, 4)
    r.GetSet_LoopTimeRange2(0, true, true, 0, four_bars, false)
  end

  -- not by a command or another project
  local moved_by_mouse = same_project
    and (from ~= last.from or to ~= last.to)
    and present.commands == last.commands
    and now - mouse_moved_at < 0.6
  if moved_by_mouse and to > from and r.GetSetRepeatEx(0, -1) == 0 and mouse_is_over_ruler() then
    r.GetSetRepeatEx(0, 1)
  end
end

-- Skip Cycle, as soon as it was used once in this session: also when it was just switched off
local function follow_skip()
  if commands or skips_cycle() then
    load_commands().follow_skip()
  end
end

-- ---------------- Recording ----------------

-- Software instrument tracks are armed while they are selected (REAPER's automatic record arm).
-- REAPER disarms them at once when another track is selected, also while it records, and the take
-- ends there. So the automatic is off as long as a recording runs.
local without_automatic = {} -- [GUID] = true: tracks whose automatic was switched off here
local recording_project
local changes_at_repair

local function is_armed(track)
  return r.GetMediaTrackInfo_Value(track, "I_RECARM") == 1
end

local function is_recording_in(project)
  return r.GetPlayStateEx(project) & RECORDING ~= 0
end

local function switch_automatic_off(project)
  for i = 0, r.CountTracks(project) - 1 do
    local track = r.GetTrack(project, i)
    if r.GetMediaTrackInfo_Value(track, "B_AUTO_RECARM") == 1 and is_armed(track) then
      r.SetMediaTrackInfo_Value(track, "B_AUTO_RECARM", 0)
      if r.GetMediaTrackInfo_Value(track, "I_RECARM") == 0 then
        r.SetMediaTrackInfo_Value(track, "I_RECARM", 1)
      end
      without_automatic[r.GetTrackGUID(track)] = true
    end
  end
end

local function switch_automatic_on(project)
  for i = 0, r.CountTracks(project) - 1 do
    local track = r.GetTrack(project, i)
    if
      without_automatic[r.GetTrackGUID(track)]
      and r.GetMediaTrackInfo_Value(track, "B_AUTO_RECARM") == 0
      and is_armed(track)
    then
      if not r.IsTrackSelected(track) then
        r.SetMediaTrackInfo_Value(track, "I_RECARM", 0)
      end
      r.SetMediaTrackInfo_Value(track, "B_AUTO_RECARM", 1)
    end
  end
end

local function keep_recording()
  local project = current_project()
  if not recording_project and is_recording_in(project) then
    recording_project = project
    switch_automatic_off(project)
    return
  end
  if recording_project then
    local is_open = r.ValidatePtr(recording_project, "ReaProject*")
    if is_open and is_recording_in(recording_project) then
      return
    end
    recording_project, changes_at_repair = nil, nil
  end
  -- on again after the recording, and after an Undo back to a step from the time of the recording
  if not next(without_automatic) then
    return
  end
  local changes = r.GetProjectStateChangeCount(project)
  if changes == changes_at_repair or changes_at_repair and not r.Undo_CanRedo2(project) then
    return
  end
  changes_at_repair = changes
  switch_automatic_on(project)
end

-- ---------------- Follow Track Stacks ----------------

local stacks_loaded, track_stacks = pcall(dofile, HERE .. "reapertino_track_stacks.lua")

local function follow_stacks()
  if stacks_loaded then
    track_stacks.show_switch()
    track_stacks.look()
  end
end

-- ---------------- Levels in the track headers ----------------

-- the file is missing when the setup left it out: then the theme shows REAPER's own meters
local levels
if r.file_exists(HERE .. "reapertino_header_level.lua") then
  local loaded, module = pcall(dofile, HERE .. "reapertino_header_level.lua")
  levels = loaded and module or nil
end

local level_errors = 0
local MOST_LEVEL_ERRORS = 5 -- one after the other

-- nobody tells the levels from now on, and the last ones would stand still
local function end_levels()
  if levels then
    pcall(levels.leave)
    levels = nil
  end
end

local function tell_levels(now)
  if not levels then
    return
  end
  local ok = pcall(levels.update, now)
  level_errors = ok and 0 or level_errors + 1
  if level_errors >= MOST_LEVEL_ERRORS then
    end_levels()
  end
end

r.atexit(function()
  if not another_copy_runs() then -- that one tells them now
    end_levels()
  end
end)

-- ---------------- Hints ----------------

-- A short hint of our commands ("Select a MIDI region first") goes after three seconds, REAPER
-- would leave it until the mouse moves. The command writes when it was shown
local HINT_SECONDS = 3

local function clear_hint(now)
  local shown_at = tonumber(r.GetExtState(LIVE, "Tip"))
  if not shown_at or now >= shown_at and now < shown_at + HINT_SECONDS then
    return
  end
  r.DeleteExtState(LIVE, "Tip", false)
  r.TrackCtl_SetToolTip("", 0, 0, true)
end

-- ---------------- At the start ----------------

-- {name, open when nothing was saved, its action when that has another name}. The inspector is open
-- until it is closed for the first time, as in Logic
local PANELS = {
  { "inspector", true },
  { "library", false },
  { "lists", false },
  { "smart", false },
  { "steps", false },
  { "flex", false },
  { "live", false, "LIVE_LOOPS" },
}

-- opens the panels that were open when REAPER was closed. covered: those that were behind another
-- tab of their docker then, or the others
local function open_panels_again(covered)
  for _, panel in ipairs(PANELS) do
    local name, open_by_default = panel[1], panel[2]
    local panel_command = own_action(panel[3] or name:upper())
    local saved = r.GetExtState(SAVED, "panel_" .. name)
    local should_be_open = saved == "1" or saved == "" and open_by_default
    local was_covered = r.GetExtState(SAVED, "covered_" .. name) == "1"
    if
      panel_command ~= 0
      and should_be_open
      and was_covered == covered
      and not is_on(panel_command)
    then
      r.Main_OnCommand(panel_command, 0)
    end
  end
end

local function is_docked(window)
  return window ~= nil and r.DockIsChildOfDock(window) >= 0
end

-- A window that covers another tab has taken the keyboard, and in the library the arrow keys would put
-- a sound onto the track. before: the window that had it
local function return_keyboard(before)
  if r.BR_Win32_GetFocus and is_docked(r.BR_Win32_GetFocus()) then
    r.BR_Win32_SetFocus(before and not is_docked(before) and before or main_window)
  end
end

-- once per session: a copy of this script that is started later must not close them again. Each
-- panel comes to the front of its docker when it opens, so those that were in front come last
local function open_panels()
  if r.GetExtState(LIVE, "PanelsOpened") ~= "" then
    return
  end
  r.SetExtState(LIVE, "PanelsOpened", "1", false)
  -- the library asks for it: only now it shows the loops again
  r.SetExtState(LIVE, "PanelsOpening", "1", false)
  local focus = r.BR_Win32_GetFocus and r.BR_Win32_GetFocus()
  -- REAPER has opened the mixer already. Behind another tab its action is off, and brings it back
  local mixer_was_seen = is_on(ACTION_MIXER)
  open_panels_again(true)
  if mixer_was_seen and not is_on(ACTION_MIXER) then
    r.Main_OnCommand(ACTION_MIXER, 0)
  end
  open_panels_again(false)
  r.DeleteExtState(LIVE, "PanelsOpening", false)
  return_keyboard(focus)
end

-- ---------------- Names in the mixer ----------------

local mixer_names

local function show_slot_names()
  mixer_names = mixer_names or dofile(HERE .. "reapertino_mixer_names.lua")
  mixer_names.update()
end

local function follow_wheel_in_mixer()
  if mixer_names then
    mixer_names.follow_wheel()
  end
end

-- ---------------- What runs when ----------------

local next_look = 0
local open_panels_at = r.time_precise() + OPEN_PANELS_AFTER -- nil: it is done

local function look(now)
  -- an error in one job does not stop the others
  if open_panels_at and now > open_panels_at then
    open_panels_at = nil
    pcall(open_panels)
  end
  pcall(clear_hint, now)
  pcall(follow_bypass)
  pcall(keep_analyzers)
  pcall(look_for_pulled_regions)
  pcall(look_at_project, now)
  pcall(tick_menus)
  pcall(follow_stacks)
  pcall(fit_piano_roll)
  pcall(light_editor_buttons, now)
  pcall(follow_ruler, now)
  if theme_is_ours then
    pcall(dress_new_track)
    pcall(show_slot_names)
  end

  local is_new
  theme_is_ours, is_new = theme.find()
  if is_new then
    strip_colour, area_is_dark = nil, nil
  end
  read_position()
  pcall(colour_cycle_strip)
  write_parameters()
end

local there, end_notes_of_bypassed_effects = pcall(dofile, HERE .. "reapertino_midi_quiet.lua")

-- true to go on
local function update()
  if another_copy_runs() then
    return false
  end
  local now = r.time_precise()
  pcall(note_mouse, now)
  pcall(note_cursor)
  pcall(keep_keys_in_editor)
  pcall(keep_other_regions)
  pcall(keep_recording)
  if there then
    pcall(end_notes_of_bypassed_effects, now)
  end
  pcall(follow_skip)
  pcall(follow_wheel_in_mixer)
  pcall(correct_pulled_regions)
  tell_levels(now)
  if now >= next_look then
    next_look = now + PAUSE_BETWEEN_LOOKS
    look(now)
  end
  return true
end

-- __startup.lua may start other scripts too, and all of them share one Lua state: an error in here
-- must never leave this function. After an error it goes on, but not for ever
local errors = 0

-- REAPER's file has only the user's own settings
if other_regions.is_on() then
  pcall(other_regions.start)
end

local function loop()
  local ok, go_on = pcall(update)
  errors = ok and 0 or errors + 1
  if ok and go_on or not ok and errors < ERRORS_BEFORE_END then
    r.defer(loop)
  elseif not ok then
    end_levels() -- the script goes on with the track icons, so atexit does not come yet
  end
end
loop()

pcall(function()
  dofile(HERE .. "reapertino_track_icons.lua").run()
end)
