-- The levels in the track headers. In Logic they run behind the round thumb of the volume, but
-- REAPER draws its meters above everything else. So the theme draws them as a part of the header,
-- and this script tells it how long they are, up to 30 times a second. Without this file, or when
-- the helper does not run, the theme shows REAPER's own meters.
--
-- Used by menus/reapertino_control_bar_state.lua. The other half is in
-- theme/rtconfig/8b-with-scripts.txt, which explains the parameters: lgLevelFrom is the first track
-- they are about, lgLevelGoOn and lgLevelSkip leave out some behind it, lgLevel... has the lengths of the bars, lgPeak... the places of the lines at the
-- highest level. The master track has two of its own. Nothing is written while nothing changes.
local r = reaper
local M = {}

-- these must be the same in the theme, tests/check_layout.py compares them
local TRACKS_PER_PARAMETER, BITS_PER_TRACK = 3, 8
local MOST_TRACKS = 96 -- from the first visible one on, see find_visible_tracks()
local NOBODY_TELLS, SILENT, FULL = 0, 1, 255

local LOOK_AGAIN_AFTER = 0.15 -- seconds between two looks at the settings and the scroll position
local PEAK_STAYS = 2 -- seconds that the line at the highest level stands still
-- REAPER draws the whole track list anew for each change, and the more tracks the project has the
-- longer that takes: 0.4 ms with 10, 6 ms with 300. Large projects get fewer pictures in a second,
-- so that this never takes more than a tenth of the time that everything else needs too
local MOST_OF_THE_TIME = 0.1
local METER_IS_OFF = 1 -- bit of I_VUMODE

-- the theme that was looked at, and the indices of its parameters: first_track, go_on,
-- skip, master_level, master_peak, and in levels and peaks one for each three tracks, from 0. nil with another theme
local theme_file, parameters
local told = {} -- [index of a parameter] = its value

-- the settings of REAPER's meters: the range in dB, and how many dB a bar falls in a second
local range_bottom, range_top, fall
local first_track, last_track = 0, -1 -- the visible ones, from 0
local go_on, skip = 0, 0 -- from this track on so many are left out before it, from 0
local master_is_visible = false
local next_look, last_update = 0, nil
local has_to_draw, next_drawing = false, 0

local bar_of = {} -- [track] = the level in dB that is shown
local peak_of = {} -- [track] = { level = in dB, time = when it was there }

-- ---------------- The parameters of the theme ----------------

local FIRST_TRACK = "lgLevelFrom"
local SINGLE = {
  [FIRST_TRACK] = "first_track",
  lgLevelGoOn = "go_on",
  lgLevelSkip = "skip",
  lgLevelMaster = "master_level",
  lgPeakMaster = "master_peak",
}

local function look_up_parameters()
  local found = { levels = {}, peaks = {} }
  told = {}
  local index = 0
  while true do
    local name, _, value = r.ThemeLayout_GetParameter(index)
    if not name then
      break
    end
    local kind, number = name:match("^lg(%u%l+)(%d+)$")
    if SINGLE[name] then
      found[SINGLE[name]] = index
      told[index] = value
    elseif kind == "Level" then
      found.levels[tonumber(number)] = index
      told[index] = value
    elseif kind == "Peak" then
      found.peaks[tonumber(number)] = index
      told[index] = value
    end
    index = index + 1
  end
  parameters = found.first_track and found or nil
end

-- false with a theme that does not draw the levels
local function find_parameters()
  local file = r.GetLastColorThemeFile()
  local moved = parameters and r.ThemeLayout_GetParameter(parameters.first_track) ~= FIRST_TRACK
  if file ~= theme_file or moved then
    theme_file = file
    look_up_parameters()
  end
  return parameters ~= nil
end

-- true when the value is a new one
local function tell(index, value)
  if told[index] == value then
    return false
  end
  told[index] = value
  r.ThemeLayout_SetParameter(index, value, false)
  return true
end

-- ---------------- What REAPER knows ----------------

local function number_setting(name, default)
  local ok, text = r.get_config_var_string(name)
  return ok and tonumber(text) or default
end

local function read_meter_settings()
  range_bottom = number_setting("vuminvol", -62)
  range_top = math.max(range_bottom + 1, number_setting("vumaxvol", 18))
  fall = number_setting("vudecay", 120)
end

-- without SWS a script does not know how high the window is
local function window_height()
  if not r.BR_Win32_GetWindowRect then
    return math.huge
  end
  local ok, _, top, _, bottom = r.BR_Win32_GetWindowRect(r.GetMainHwnd())
  -- macOS counts from below
  return ok and math.abs(bottom - top) or math.huge
end

-- A track that nobody sees is not told: each change has its price, see MOST_OF_THE_TIME.
-- When the levels do not reach from the first visible track to the last one, the largest number of
-- tracks that nobody sees is left out: between a pinned track and those that the list was scrolled
-- to, or in a large stack that is closed
local function find_visible_tracks()
  local lower_edge = window_height()
  local function is_visible(track)
    local top = r.GetMediaTrackInfo_Value(track, "I_TCPY")
    local height = r.GetMediaTrackInfo_Value(track, "I_TCPH") -- 0 when it is hidden
    return height > 0 and top + height > 0 and top < lower_edge
  end

  local SHOWN_IN_LIST = 1 -- without it the place of the master track is an old one
  master_is_visible = r.GetMasterTrackVisibility() & SHOWN_IN_LIST ~= 0
    and is_visible(r.GetMasterTrack(0))

  -- all tracks, also behind the first one below the window: a pinned one can stand anywhere
  local first, last
  local widest, behind_it = 0, 0
  for i = 0, r.CountTracks(0) - 1 do
    if is_visible(r.GetTrack(0, i)) then
      first = first or i
      local unseen = last and i - last - 1 or 0
      if i - first - math.max(widest, unseen) >= MOST_TRACKS then
        break
      elseif unseen > widest then
        widest, behind_it = unseen, i
      end
      last = i
    end
  end
  first_track, last_track = first or 0, last or -1
  go_on, skip = behind_it, widest
end

local function forget_deleted_tracks()
  for track in pairs(bar_of) do
    if not r.ValidatePtr(track, "MediaTrack*") then
      bar_of[track], peak_of[track] = nil, nil
    end
  end
end

-- ---------------- The bars and the lines ----------------

-- a level in dB as the theme wants it
local function as_length(level)
  if level <= range_bottom then
    return SILENT
  end
  local part = math.min(1, (level - range_bottom) / (range_top - range_bottom))
  return SILENT + math.floor(part * (FULL - SILENT) + 0.5)
end

-- The length of the bar and the place of the line. The bar jumps up and falls slowly, as REAPER's
-- meters do. The line stands still for a while and then goes back to the bar
local function bar_and_line(track, now, seconds)
  if r.GetMediaTrackInfo_Value(track, "I_VUMODE") & METER_IS_OFF ~= 0 then
    return SILENT, SILENT
  end
  local signal = math.max(r.Track_GetPeakInfo(track, 0), r.Track_GetPeakInfo(track, 1))
  local level = signal > 0 and 20 * math.log(signal, 10) or -math.huge
  level = math.max(level, (bar_of[track] or -math.huge) - fall * seconds)
  bar_of[track] = level
  local peak = peak_of[track]
  if not peak then
    peak = { level = level, time = now }
    peak_of[track] = peak
  elseif level >= peak.level or now > peak.time + PEAK_STAYS then
    peak.level, peak.time = level, now
  end
  return as_length(level), as_length(peak.level)
end

local function tell_master_track(now, seconds)
  local bar, line = SILENT, SILENT
  if master_is_visible then
    bar, line = bar_and_line(r.GetMasterTrack(0), now, seconds)
  end
  local bar_changed = tell(parameters.master_level, bar)
  local line_changed = tell(parameters.master_peak, line)
  return bar_changed or line_changed
end

local function tell_tracks(now, seconds)
  local changed = tell(parameters.first_track, first_track + 1)
  changed = tell(parameters.go_on, go_on + 1) or changed
  changed = tell(parameters.skip, skip) or changed
  local count = math.min(r.CountTracks(0), last_track + 1)
  for number = 0, MOST_TRACKS // TRACKS_PER_PARAMETER - 1 do
    local bars, lines = 0, 0
    for i = 0, TRACKS_PER_PARAMETER - 1 do
      local place = first_track + number * TRACKS_PER_PARAMETER + i
      if place >= go_on - skip then
        place = place + skip
      end
      local bar, line = SILENT, SILENT
      if place < count then
        bar, line = bar_and_line(r.GetTrack(0, place), now, seconds)
      end
      bars = bars | bar << BITS_PER_TRACK * i
      lines = lines | line << BITS_PER_TRACK * i
    end
    changed = tell(parameters.levels[number], bars) or changed
    changed = tell(parameters.peaks[number], lines) or changed
  end
  return changed
end

-- ---------------- For the helper ----------------

-- Each time REAPER lets scripts run
function M.update(now)
  if not find_parameters() then
    return
  end
  local seconds = last_update and now - last_update or 0
  last_update = now
  if now >= next_look then
    next_look = now + LOOK_AGAIN_AFTER
    read_meter_settings()
    find_visible_tracks()
    forget_deleted_tracks()
  end
  local master_changed = tell_master_track(now, seconds)
  local tracks_changed = tell_tracks(now, seconds)
  has_to_draw = has_to_draw or master_changed or tracks_changed
  if has_to_draw and now >= next_drawing then
    has_to_draw = false
    local begin = r.time_precise()
    r.TrackList_AdjustWindows(true)
    next_drawing = now + (r.time_precise() - begin) / MOST_OF_THE_TIME
  end
end

-- When nobody calls M.update() any more: back to REAPER's meters
function M.leave()
  if not find_parameters() then
    return
  end
  tell(parameters.master_level, NOBODY_TELLS)
  tell(parameters.master_peak, NOBODY_TELLS)
  for _, indices in ipairs({ parameters.levels, parameters.peaks }) do
    for _, index in pairs(indices) do
      tell(index, NOBODY_TELLS)
    end
  end
  r.TrackList_AdjustWindows(true)
end

return M
