-- The levels in the track headers. In Logic they run behind the round thumb of the volume, but
-- REAPER draws its meters above everything else. So the theme draws them as a part of the header,
-- and this script tells it how long they are, about 30 times a second. Without this file, or when
-- the helper does not run, the theme shows REAPER's own meters.
--
-- Used by menus/reapertino_control_bar_state.lua. The other half is in
-- theme/rtconfig/8b-with-scripts.txt: three tracks share a parameter, 8 bits each. Only the
-- tracks that can be seen are told, and only when something changes.
local r = reaper
local M = {}

local TRACKS_PER_PARAMETER, BITS_PER_TRACK = 3, 8
local MOST_TRACKS = 96 -- from the first visible one on
local NOBODY_TELLS, SILENT, FULL = 0, 1, 255
local SEARCH_AFTER = 0.15 -- seconds between two searches for the visible tracks
local HOLD = 2 -- seconds that the line at the highest level stays
local METER_IS_OFF = 1 -- bit of I_VUMODE
-- REAPER's own values, when it does not tell them
local LOWEST, HIGHEST, FALL = -72, 18, 24 -- dB, dB, dB per second

-- the theme that was looked at, and where its parameters are: from = index, and in level and peak:
-- [number], master = index
local theme_file, places
local told = {} -- [index of a parameter] = its value
local shown = {} -- [track] = the level in dB that is shown
local highest_of = {} -- [track] = { level = in dB, time = when it was there }
local first, last = 0, -1 -- the visible tracks, from 0
local next_search, last_look = 0, nil
local lowest, highest, fall = LOWEST, HIGHEST, FALL

local function find_parameters()
  local file = r.GetLastColorThemeFile()
  local still_there = not places
    or not places.from
    or r.ThemeLayout_GetParameter(places.from) == "lgLevelFrom"
  if file == theme_file and places and still_there then
    return places.from ~= nil
  end
  theme_file, places, told = file, { level = {}, peak = {} }, {}
  local index = 0
  while true do
    local name, _, value = r.ThemeLayout_GetParameter(index)
    if not name then
      break
    end
    local kind, key = name:match("^lg(%u%l+)(.+)$")
    if name == "lgLevelFrom" then
      places.from = index
      told[index] = value
    elseif kind == "Level" or kind == "Peak" then
      places[kind:lower()][tonumber(key) or key:lower()] = index
      told[index] = value
    end
    index = index + 1
  end
  return places.from ~= nil
end

-- true when it is new
local function tell(index, value)
  if told[index] == value then
    return false
  end
  told[index] = value
  r.ThemeLayout_SetParameter(index, value, false)
  return true
end

local function number_setting(name, default)
  local ok, text = r.get_config_var_string(name)
  return ok and tonumber(text) or default
end

local function find_visible_tracks()
  local _, top, _, bottom = r.my_getViewport(0, 0, 0, 0, 0, 0, 0, 0, false)
  local height = math.abs(bottom - top)
  first, last = 0, -1
  for i = 0, r.CountTracks(0) - 1 do
    local track = r.GetTrack(0, i)
    local y = r.GetMediaTrackInfo_Value(track, "I_TCPY")
    local size = r.GetMediaTrackInfo_Value(track, "I_TCPH")
    if size > 0 and y + size > 0 and y < height then
      first = last < 0 and i or first
      last = i
    end
  end
  last = math.min(last, first + MOST_TRACKS - 1)
end

-- a level in dB as the theme wants it
local function packed(level)
  if level <= lowest then
    return SILENT
  end
  local part = math.min(1, (level - lowest) / (highest - lowest))
  return SILENT + math.floor(part * (FULL - SILENT) + 0.5)
end

-- The length of the bar and the place of the line. The bar jumps up and falls slowly, as REAPER's
-- meters do, the line stays for a while and then goes back to the bar
local function levels_of(track, now, seconds)
  if r.GetMediaTrackInfo_Value(track, "I_VUMODE") & METER_IS_OFF ~= 0 then
    return SILENT, SILENT
  end
  local signal = math.max(r.Track_GetPeakInfo(track, 0), r.Track_GetPeakInfo(track, 1))
  local level = signal > 0 and 20 * math.log(signal, 10) or -math.huge
  level = math.max(level, (shown[track] or -math.huge) - fall * seconds)
  shown[track] = level
  local peak = highest_of[track]
  if not peak then
    peak = { level = level, time = now }
    highest_of[track] = peak
  elseif level >= peak.level or now > peak.time + HOLD then
    peak.level, peak.time = level, now
  end
  return packed(level), packed(peak.level)
end

local function forget_deleted_tracks()
  for track in pairs(shown) do
    if not r.ValidatePtr(track, "MediaTrack*") then
      shown[track], highest_of[track] = nil, nil
    end
  end
end

-- Runs each time REAPER lets scripts run
function M.update(now)
  if not find_parameters() then
    return
  end
  local seconds = last_look and now - last_look or 0
  last_look = now
  if now >= next_search then
    next_search = now + SEARCH_AFTER
    lowest = number_setting("vuminvol", LOWEST)
    highest = math.max(lowest + 1, number_setting("vumaxvol", HIGHEST))
    fall = number_setting("vudecay", FALL)
    find_visible_tracks()
    forget_deleted_tracks()
  end
  local changed = tell(places.from, first + 1)
  local level, peak = levels_of(r.GetMasterTrack(0), now, seconds)
  changed = tell(places.level.master, level) or changed
  changed = tell(places.peak.master, peak) or changed
  local count = r.CountTracks(0)
  for number = 0, MOST_TRACKS // TRACKS_PER_PARAMETER - 1 do
    local all_levels, all_peaks = 0, 0
    for i = 0, TRACKS_PER_PARAMETER - 1 do
      local place = first + number * TRACKS_PER_PARAMETER + i
      local track = place <= last and place < count and r.GetTrack(0, place)
      level, peak = SILENT, SILENT
      if track then
        level, peak = levels_of(track, now, seconds)
      end
      all_levels = all_levels | level << BITS_PER_TRACK * i
      all_peaks = all_peaks | peak << BITS_PER_TRACK * i
    end
    changed = tell(places.level[number], all_levels) or changed
    changed = tell(places.peak[number], all_peaks) or changed
  end
  if changed then
    r.TrackList_AdjustWindows(true)
  end
end

-- the helper ends: back to REAPER's meters
function M.leave()
  if not find_parameters() then
    return
  end
  for _, kind in ipairs({ places.level, places.peak }) do
    for _, index in pairs(kind) do
      tell(index, NOBODY_TELLS)
    end
  end
  r.TrackList_AdjustWindows(true)
end

return M
