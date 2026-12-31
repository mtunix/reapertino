-- Tells the theme where the mixer shows the names "MIDI FX" and "Instrument" and the thin line
-- above the Audio FX. Part of the helper: reapertino_control_bar_state.lua loads it and calls look().
-- Which slot belongs to what is decided in reapertino_mixer_slots.lua.
--
-- The names are elements of the theme in front of REAPER's list (theme/rtconfig/7b-slots-...). They
-- do not move with it. So they may only be there while the first row of the list is on top, else
-- they would cover plug-ins. The theme knows how high both lists together are, and this script how
-- the user has divided them, so it writes how much height the names need: the rows above the line
-- and one more when REAPER tells that the first row is on top, else all rows.
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
local slots = dofile(HERE .. "reapertino_plugins.lua").slots

local names = {}

local ACTION_SHOW_PLUGINS = 40549 -- Mixer: Toggle show FX inserts (when size permits)
local ACTION_SHOW_SENDS = 40557 -- Mixer: Toggle show sends (when size permits)
local ACTION_SHOW_PARAMETERS = 40910 -- Mixer: Toggle show FX parameters (when size permits)

-- ---------------- The number of a track ----------------

-- How the number of a track is put together, as in theme/rtconfig/7b-slots-with-scripts.txt: the
-- rows above the line, the two names, the height from this bit on, whether a click on the names
-- opens our menus, whether the list has a scroll bar, and whether MIDI FX is the second row
local MOST_ROWS = 31
local NO_MIDI_EFFECT, NO_INSTRUMENT = 32, 64
local HEIGHT_SHIFT, MOST_HEIGHT = 7, 1023
local CLICKABLE = 131072
local HAS_SCROLL_BAR, BEHIND_CELLS = 262144, 524288
local MOST_TRACKS = 269
local ROW_HEIGHT = 16 -- of the list at 100 %, SLOT_ROW in the theme

-- Reading the names of all plug-ins again at each step of a fader takes too long in a large song. So
-- the places of a track are kept while it has the same plug-ins: [GUID of the track] = {key,
-- places, forget_at}. Each is forgotten from time to time: a container may have got an instrument
-- inside. Not all at once, 300 tracks took 30 ms
local known_places = {}
local FORGET_AFTER = 10 -- seconds, at most

local function places_of(track)
  local now = r.time_precise()
  local parts = { r.GetMediaTrackInfo_Value(track, "I_RECINPUT"), r.TrackFX_GetInstrument(track) }
  for index = 0, r.TrackFX_GetCount(track) - 1 do
    parts[#parts + 1] = r.TrackFX_GetFXGUID(track, index) or ""
  end
  local key, id = table.concat(parts, " "), r.GetTrackGUID(track)
  local known = known_places[id]
  if not known or known.key ~= key or now > known.forget_at then
    local forget_at = now + FORGET_AFTER * (1 + math.random()) / 2
    known = { key = key, places = slots.places(track), forget_at = forget_at }
    known_places[id] = known
  end
  return known.places
end

-- What a track shows: rows (above the line), midi and instrument (is that slot empty?), first (the
-- slot for MIDI FX, from 0), and used, the rows that a plug-in can stand in. nil: neither names nor
-- line
local function describe(track)
  if r.GetMediaTrackInfo_Value(track, "I_FREEZECOUNT") > 0 then
    return nil
  end
  local places = places_of(track)
  if places.above == 0 or places.above > MOST_ROWS then
    return nil
  end
  local count = r.TrackFX_GetCount(track)
  local taken = {}
  local last = -1
  for index = 0, count - 1 do
    last = slots.slot_of(track, index)
    taken[last] = true
  end

  local rows = places.above
  local first_effect = places.midi_effects
  if places.instrument then
    -- where it is, also when nobody has sorted yet
    rows = slots.slot_of(track, places.instrument) + 1
    first_effect = places.instrument + 1
  end
  local is_sorted = first_effect >= count or slots.slot_of(track, first_effect) >= rows
  if rows > MOST_ROWS or not is_sorted then
    return nil
  end
  return {
    rows = rows,
    first = places.first,
    midi = not taken[places.first],
    instrument = not places.instrument and not taken[rows - 1],
    -- behind the last plug-in REAPER adds a free row
    used = math.max(rows, last + 2),
  }
end

-- how much of the height of both lists the plug-ins have
local function share_of_plugins(track, sends_are_shown)
  if not sends_are_shown then
    return 1
  end
  return 1 - r.GetMediaTrackInfo_Value(track, "F_MCP_SENDRGN_SCALE")
end

-- list: see look_at_list()
local function number_of(place, share, list)
  local is_on_top = list and list.has_scroll_bar and list.first_row == 0
  -- one more than the names have: over a button the wheel does not scroll the list
  local rows = is_on_top and math.min(place.rows + 1, place.used) or place.used
  -- one pixel goes to the space between the lists, measured
  local height = share > 0 and math.ceil((rows * ROW_HEIGHT + 1) / share) or math.huge
  if height > MOST_HEIGHT then
    return 0
  end
  return place.rows
    | (place.midi and NO_MIDI_EFFECT or 0)
    | (place.instrument and NO_INSTRUMENT or 0)
    | (place.first > 0 and BEHIND_CELLS or 0)
    | (is_on_top and HAS_SCROLL_BAR or 0)
    | height << HEIGHT_SHIFT
end

-- ---------------- Which row is on top? ----------------

-- What REAPER told about the lists: [track] = {first_row (from 0), has_scroll_bar}
local lists = {}

-- Asks for the thing in the first and in the last pixel of the upper edge of a list. The buttons of
-- the names leave both free. Behind another window nobody can tell: then nothing has changed, because
-- the wheel does not reach the list there either
local function look_at_list(track)
  local _, place = r.GetSetMediaTrackInfo_String(track, "P_UI_RECT:mcp.custom.slotPlace", "", false)
  local x, y, width = place:match("^(%-?%d+) (%-?%d+) (%d+)")
  if not x or width == "0" then
    lists[track] = nil
    return
  end
  local there, thing = r.GetThingFromPoint(x, y)
  local row = there == track and thing:match("^mcp%.fxlist (%d+)")
  if row then
    local _, last = r.GetThingFromPoint(x + width - 1, y)
    lists[track] = { first_row = tonumber(row), has_scroll_bar = last == "mcp.fxlist" }
  end
end

-- ---------------- Writing them into the theme ----------------

-- the theme that was looked at, and where its parameters are: [number of the track] = index
local theme_file
local parameter_index = {}

local function find_parameters()
  local file = r.GetLastColorThemeFile()
  local first = parameter_index[1]
  local still_there = not first or r.ThemeLayout_GetParameter(first) == "lgSlots1"
  if file == theme_file and still_there then
    return
  end
  theme_file, parameter_index = file, {}
  local index = 0
  while true do
    local name = r.ThemeLayout_GetParameter(index)
    if not name then
      break
    end
    local number = name:match("^lgSlots(%d+)$")
    if number then
      parameter_index[tonumber(number)] = index
    end
    index = index + 1
  end
end

-- What was found at the last look: [number of the track] = see describe(), or false. New after each
-- change of the project, and every two seconds, because scripts may change it without a note
local found = { project = nil, changes = nil, at = -99 }
local LOOK_AGAIN_AFTER = 2 -- seconds

local function look_at_tracks()
  local project = r.EnumProjects(-1)
  local changes = r.GetProjectStateChangeCount(project)
  local now = r.time_precise()
  if
    project == found.project
    and changes == found.changes
    and now - found.at < LOOK_AGAIN_AFTER
  then
    return
  end
  if project ~= found.project then
    lists = {}
  end
  found = { project = project, changes = changes, at = now }
  for number = 1, math.min(MOST_TRACKS, r.CountTracks(0)) do
    found[number] = describe(r.GetTrack(0, number - 1)) or false
  end
end

-- ---------------- The mouse ----------------

-- A click on a name opens our menu: the theme has buttons for that. But REAPER cannot drop a
-- plug-in on a button, it would be lost. So there are buttons only on the strip under the mouse, and
-- none while a plug-in may be dragged. A script cannot ask for the mouse button. But a drag begins on a
-- plug-in or in the FX browser, and while it lasts REAPER shows no tooltip.
local SHOW_FX_BROWSER = 40271 -- View: Show FX browser window
local RESTS_WITHOUT_DRAG = 1 -- seconds, where nobody can tell whether there is a tooltip
local mouse = { x = 0, y = 0, rests_since = 0, may_drag = false, tooltip_before = false }
local last_strip -- the number of the track whose strip the mouse was on last, 0: Stereo Out

-- true, false, or nil when it is unknown: without SWS, or when tooltips are switched off
local function sees_tooltip()
  local NOT_FOR_CONTROLS = 2
  local _, setting = r.get_config_var_string("tooltips")
  if not r.BR_Win32_IsWindowVisible or (tonumber(setting) or 0) & NOT_FOR_CONTROLS ~= 0 then
    return nil
  end
  local window = r.GetTooltipWindow()
  return window ~= nil and r.BR_Win32_IsWindowVisible(window)
end

-- Can a drag begin where the mouse is?
local function is_source(thing)
  return thing:find(" fx:", 1, true) ~= nil
    or thing:find("^fx_") ~= nil -- the window of a plug-in or of all plug-ins of a track
    or thing == "" and r.GetToggleCommandState(SHOW_FX_BROWSER) == 1
end

-- the number of the track whose names can be clicked, nil for none
local function find_clickable_track(now)
  local x, y = r.GetMousePosition()
  local track, thing = r.GetThingFromPoint(x, y)
  if x ~= mouse.x or y ~= mouse.y then
    mouse.x, mouse.y, mouse.rests_since, mouse.tooltip_before = x, y, now, false
  end
  if is_source(thing) then
    mouse.may_drag = true
  elseif mouse.may_drag then
    local tooltip = sees_tooltip()
    if tooltip == nil then
      mouse.may_drag = now - mouse.rests_since < RESTS_WITHOUT_DRAG
    else
      -- the tooltip of the plug-in goes a moment after the drag has begun, so look twice
      mouse.may_drag = not (tooltip and mouse.tooltip_before)
      mouse.tooltip_before = tooltip
    end
  end
  if track and thing:find("^mcp") then
    last_strip = math.floor(r.GetMediaTrackInfo_Value(track, "IP_TRACKNUMBER"))
    return not mouse.may_drag and last_strip or nil
  end
end

-- Only the wheel over a strip and its scroll bar scroll a list. So the strip where the mouse was last
-- is asked often, and the others now and then: another height of the mixer changes them all
local LOOK_AT_LISTS_AFTER = 0.5 -- seconds
local lists_seen_at = -99

-- anew: also when nothing seems to have changed
function names.update(anew)
  find_parameters()
  if not parameter_index[1] then
    return -- another theme
  end
  local lists_fit = slots.on()
    and r.GetToggleCommandState(ACTION_SHOW_PLUGINS) == 1
    and r.GetToggleCommandState(ACTION_SHOW_PARAMETERS) ~= 1
  if lists_fit then
    if anew then
      found.project = nil
    end
    look_at_tracks()
  end
  local now = r.time_precise()
  local clickable = lists_fit and find_clickable_track(now)
  local looks_at_all = anew or now - lists_seen_at > LOOK_AT_LISTS_AFTER
  if looks_at_all then
    lists_seen_at = now
  end
  local sends_are_shown = r.GetToggleCommandState(ACTION_SHOW_SENDS) == 1
  local count = r.CountTracks(0)
  local changed = false
  for number, index in pairs(parameter_index) do
    local value = 0
    local place = lists_fit and number <= count and found[number]
    if place then
      local track = r.GetTrack(0, number - 1)
      if looks_at_all or number == last_strip then
        look_at_list(track)
      end
      value = number_of(place, share_of_plugins(track, sends_are_shown), lists[track])
      if value ~= 0 and number == clickable then
        value = value | CLICKABLE
      end
    end
    local _, _, present = r.ThemeLayout_GetParameter(index)
    if present ~= value then
      r.ThemeLayout_SetParameter(index, value, false)
      changed = true
    end
  end
  if changed then
    r.TrackList_AdjustWindows(false)
  end
end

-- Called about 30 times a second, so that no name stays on a plug-in when the wheel turns
function names.follow_wheel()
  local track = last_strip and last_strip > 0 and r.GetTrack(0, last_strip - 1)
  local before = track and lists[track]
  if not before or not before.has_scroll_bar then
    return
  end
  look_at_list(track)
  local after = lists[track]
  if not after or (after.first_row == 0) ~= (before.first_row == 0) then
    names.update()
  end
end

return names
