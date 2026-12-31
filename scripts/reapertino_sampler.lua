-- What Convert to New Sampler Track does, without the window: audio regions become zones of a
-- sampler on a new instrument track, and a MIDI region plays them where they were. The window is
-- reapertino_panel_sampler.lua. The options are those of Logic (User Guide, "Convert regions to a
-- new sampler track").
--
-- Each zone is one ReaSamplOmatic5000 with one note. It plays the file of the region itself, from
-- where the region begins to where it ends. What a sampler cannot do (another speed, stretch
-- markers, automation or effects of the region, long fades ...) is written into a new file first.
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
local floor, max, min = math.floor, math.max, math.min

local L = dofile(HERE .. "reapertino_core.lua")
local Hits = dofile(HERE .. "reapertino_region_hits.lua")
local hidden_regions = dofile(HERE .. "reapertino_hidden_regions.lua")

local Sampler = { core = L, Hits = Hits }

local ACTION_GLUE = 40362 -- "Item: Glue items, ignoring time selection"
local PLUGIN = "ReaSamplOmatic5000"

-- ---------------- Choices ----------------

local C1, HIGHEST_NOTE = 36, 127

-- zones: "regions": one for each region, "transients": one for each hit in them
function Sampler.normal()
  return { zones = "regions", low = C1, high = HIGHEST_NOTE }
end

-- ---------------- What is selected ----------------

local function has_sound(take)
  local source = r.GetMediaItemTake_Source(take)
  return r.GetMediaSourceSampleRate(source) > 0 and r.GetMediaSourceLength(source) > 0
end

-- muted or locked, or on a lane that does not play
local function is_out(item)
  local LOCKED = 1
  return r.GetMediaItemInfo_Value(item, "B_MUTE") > 0
    or floor(r.GetMediaItemInfo_Value(item, "C_LOCK")) & LOCKED ~= 0
    or r.GetMediaItemInfo_Value(item, "C_LANEPLAYS") == 0
end

-- {items = the selected audio regions in the order of time, name}, or nil and why
function Sampler.look()
  local items, some_are_out = {}, false
  for _, item in ipairs(hidden_regions.selected()) do
    local take = r.GetActiveTake(item)
    if take and not r.TakeIsMIDI(take) then
      if is_out(item) then
        some_are_out = true
      elseif not has_sound(take) then
        return nil, "A file is missing or offline"
      else
        items[#items + 1] = item
      end
    end
  end
  if #items == 0 then
    return nil, some_are_out and "These regions are muted or locked" or "Select audio regions first"
  end
  local function start(item)
    return r.GetMediaItemInfo_Value(item, "D_POSITION")
  end
  local function track_number(item)
    return r.GetMediaTrackInfo_Value(r.GetMediaItem_Track(item), "IP_TRACKNUMBER")
  end
  table.sort(items, function(a, b)
    if start(a) ~= start(b) then
      return start(a) < start(b)
    end
    return track_number(a) < track_number(b)
  end)
  local name = r.GetTakeName(r.GetActiveTake(items[1])):gsub("%.%w+$", "")
  return { items = items, name = name ~= "" and name or "Sampler" }
end

-- ---------------- Zones ----------------

local SHORTEST_ZONE = 0.01 -- seconds

-- Notes stand on ticks, half a millisecond apart at 120 bpm. A zone begins on one, so that its sound
-- is not a bit early or late. first: where the MIDI region will begin
local function tick_near(time, first, round)
  local TICKS_PER_QUARTER = 960
  local start = r.TimeMap2_timeToQN(0, first)
  local ticks = round((r.TimeMap2_timeToQN(0, time) - start) * TICKS_PER_QUARTER)
  return r.TimeMap2_QNToTime(0, start + ticks / TICKS_PER_QUARTER)
end

local function not_before(ticks)
  return math.ceil(ticks - 1e-4)
end

-- The zones in the order of their notes: {{item, from, to}, ...}, times in the song. hits:
-- listener.hits, see reapertino_region_hits.lua; needed only for "transients"
function Sampler.zones(selection, options, hits)
  local zones = {}
  local first = r.GetMediaItemInfo_Value(selection.items[1], "D_POSITION")
  for i, item in ipairs(selection.items) do
    local start = r.GetMediaItemInfo_Value(item, "D_POSITION")
    local stop = start + r.GetMediaItemInfo_Value(item, "D_LENGTH")
    local from = tick_near(start, first, not_before)
    if options.zones == "transients" then
      -- what sounds before the first hit is a zone as well: nothing may get lost
      for _, hit in ipairs(hits[i]) do
        local time = tick_near(hit.time, first, floor)
        if time - from >= SHORTEST_ZONE and stop - time >= SHORTEST_ZONE then
          zones[#zones + 1] = { item = item, from = from, to = time }
          from = time
        end
      end
    end
    zones[#zones + 1] = { item = item, from = from, to = stop }
  end
  return zones
end

function Sampler.room(options)
  return max(0, options.high - options.low + 1)
end

-- ---------------- Files ----------------

local LONGEST_FADE = 0.02 -- seconds: up to here the sampler fades in a straight line instead
-- seconds: silence around a region while it is written into a file. REAPER leaves the fades at both
-- ends out of the file and puts them on the new region
local SILENCE = 1

local function fade(item, side)
  local automatic = r.GetMediaItemInfo_Value(item, "D_FADE" .. side .. "LEN_AUTO")
  return automatic > 0 and automatic or r.GetMediaItemInfo_Value(item, "D_FADE" .. side .. "LEN")
end

local function file_of(source)
  local kind = r.GetMediaSourceType(source, "")
  -- a part of a file, or one that plays backwards
  if kind == "SECTION" or r.GetMediaSourceParent(source) then
    return nil
  end
  local file = r.GetMediaSourceFileName(source, "")
  return file ~= "" and file or nil
end

local function plays_all_takes(item)
  return r.GetMediaItemInfo_Value(item, "B_ALLTAKESPLAY") > 0 and r.CountTakes(item) > 1
end

local function is_simple(item)
  local take = r.GetActiveTake(item)
  local function item_value(name)
    return r.GetMediaItemInfo_Value(item, name)
  end
  local function take_value(name)
    return r.GetMediaItemTakeInfo_Value(take, name)
  end
  local source = r.GetMediaItemTake_Source(take)
  local offset = take_value("D_STARTOFFS")
  local is_inside_file = offset >= 0
    and offset + item_value("D_LENGTH") <= r.GetMediaSourceLength(source) + 1e-6
  return file_of(source) ~= nil
    and is_inside_file
    and take_value("D_PLAYRATE") == 1
    and take_value("D_PITCH") == 0
    and take_value("D_PAN") == 0
    and take_value("I_CHANMODE") == 0
    and take_value("D_VOL") > 0
    and not plays_all_takes(item)
    and r.GetTakeNumStretchMarkers(take) == 0
    and r.CountTakeEnvelopes(take) == 0
    and r.TakeFX_GetCount(take) == 0
    and fade(item, "IN") <= LONGEST_FADE
    and fade(item, "OUT") <= LONGEST_FADE
end

-- the state of the region without its takes that are not played
local function copy_to(track, item)
  local copy = r.AddMediaItemToTrack(track)
  local _, state = r.GetItemStateChunk(item, "", false)
  state = state:gsub("{%x+%-%x+%-%x+%-%x+%-%x+}", function()
    return r.genGuid("")
  end)
  r.SetItemStateChunk(copy, state, false)
  -- on its own: a group would take others along
  r.SetMediaItemInfo_Value(copy, "I_GROUPID", 0)
  r.SetMediaItemInfo_Value(copy, "B_MUTE", 0)
  return copy
end

local function has_effects(item)
  for i = 0, r.CountTakes(item) - 1 do
    local take = r.GetTake(item, i)
    if take and r.TakeFX_GetCount(take) > 0 then
      return true
    end
  end
  return false
end

-- Takes the gain of a region away and tells how much it was. In a file, more than 0 dB is cut off.
-- Before effects it stays: they would sound different without it
local function remove_gain(item)
  if has_effects(item) then
    return 1
  end
  local gain = r.GetMediaItemInfo_Value(item, "D_VOL")
  r.SetMediaItemInfo_Value(item, "D_VOL", 1)
  -- other takes have a gain of their own
  if not plays_all_takes(item) then
    local take = r.GetActiveTake(item)
    local take_gain = r.GetMediaItemTakeInfo_Value(take, "D_VOL")
    gain = gain * math.abs(take_gain)
    r.SetMediaItemTakeInfo_Value(take, "D_VOL", take_gain < 0 and -1 or 1)
  end
  return gain
end

-- writes a region into a new file, with everything that belongs to it but its gain. -> the region
-- with that file, the gain. track: an empty one
local function write_file(item, track)
  local copy = copy_to(track, item)
  local gain = remove_gain(copy)
  local length = r.GetMediaItemInfo_Value(copy, "D_LENGTH")
  r.SetMediaItemInfo_Value(copy, "D_POSITION", SILENCE)
  r.SelectAllMediaItems(0, false)
  r.SetMediaItemSelected(copy, true)
  for _, position in ipairs({ 0, SILENCE + length }) do
    local silence = r.AddMediaItemToTrack(track)
    r.SetMediaItemInfo_Value(silence, "D_POSITION", position)
    r.SetMediaItemInfo_Value(silence, "D_LENGTH", SILENCE)
    r.SetMediaItemSelected(silence, true)
  end
  r.Main_OnCommand(ACTION_GLUE, 0)
  return r.GetTrackMediaItem(track, 0), gain
end

local function remove_items(track)
  for i = r.CountTrackMediaItems(track) - 1, 0, -1 do
    r.DeleteTrackMediaItem(track, r.GetTrackMediaItem(track, i))
  end
end

-- What the sampler has to play for a region: {file, start = seconds in the file where the region
-- begins, length = of the file, volume, fade_in, fade_out}, or nil when a file cannot be written.
-- track: the new one, for the copy that REAPER writes into a file
local function sound_of(item, track)
  local is_written = not is_simple(item)
  local gain = 1
  if is_written then
    item, gain = write_file(item, track)
  end
  local take = item and r.GetActiveTake(item)
  local source = take and r.GetMediaItemTake_Source(take)
  local file = source and file_of(source)
  local sound = file
    and {
      file = file,
      start = r.GetMediaItemTakeInfo_Value(take, "D_STARTOFFS") + (is_written and SILENCE or 0),
      length = r.GetMediaSourceLength(source),
      volume = gain
        * r.GetMediaItemInfo_Value(item, "D_VOL")
        * r.GetMediaItemTakeInfo_Value(take, "D_VOL"),
      -- the file has them already
      fade_in = is_written and 0 or fade(item, "IN"),
      fade_out = is_written and 0 or fade(item, "OUT"),
    }
  if is_written then
    remove_items(track)
  end
  return sound
end

-- ---------------- The sampler ----------------

-- parameters of ReaSamplOmatic5000
local VOLUME = 0
local VELOCITY_GAIN = 2 -- the volume at the lowest velocity
local NOTE_START, NOTE_END = 3, 4
local VOICES = 8
local ATTACK, RELEASE = 9, 10
local OBEY_NOTE_OFFS = 11
local SAMPLE_START, SAMPLE_END = 13, 14

local LOUDEST = 2 -- the highest volume that the parameter allows, +6 dB

-- A louder zone than that: all zones get softer, and the fader of the track goes up by as much. ->
-- how much
local function make_room(sounds)
  local loudest = LOUDEST
  for _, sound in pairs(sounds) do
    loudest = max(loudest, sound.volume)
  end
  local more = loudest / LOUDEST
  for _, sound in pairs(sounds) do
    sound.volume = sound.volume / more
  end
  return more
end

local function add_zone(track, zone, sound, name)
  local index = r.TrackFX_AddByName(track, PLUGIN, false, -1)
  if index < 0 then
    return false
  end
  local function set(parameter, value)
    r.TrackFX_SetParam(track, index, parameter, value)
  end
  r.TrackFX_SetNamedConfigParm(track, index, "FILE0", sound.file)
  r.TrackFX_SetNamedConfigParm(track, index, "DONE", "")
  local PLAY_AS_SAMPLE = "1" -- at its own pitch, whatever the note
  r.TrackFX_SetNamedConfigParm(track, index, "MODE", PLAY_AS_SAMPLE)
  r.TrackFX_SetNamedConfigParm(track, index, "renamed_name", name)
  set(VOLUME, sound.volume)
  set(VELOCITY_GAIN, 1)
  set(NOTE_START, zone.note / 127)
  set(NOTE_END, zone.note / 127)
  set(VOICES, 0)
  local item_start = r.GetMediaItemInfo_Value(zone.item, "D_POSITION")
  local item_stop = item_start + r.GetMediaItemInfo_Value(zone.item, "D_LENGTH")
  local start = sound.start + zone.from - item_start
  set(SAMPLE_START, start / sound.length)
  set(SAMPLE_END, min(1, (start + zone.to - zone.from) / sound.length))
  -- the parameters run to 2 seconds. Only the borders of the region have its fades
  local LONGEST = 2
  local is_first = zone.from - item_start < SHORTEST_ZONE
  set(ATTACK, is_first and sound.fade_in / LONGEST or 0)
  set(RELEASE, zone.to == item_stop and sound.fade_out / LONGEST or 0)
  set(OBEY_NOTE_OFFS, 1)
  return true
end

local function add_notes(track, zones, name)
  local start, stop = math.huge, 0
  for _, zone in ipairs(zones) do
    start, stop = min(start, zone.from), max(stop, zone.to)
  end
  local item = r.CreateNewMIDIItemInProj(track, start, stop, false)
  local take = r.GetActiveTake(item)
  r.SetMediaItemInfo_Value(item, "B_LOOPSRC", 0)
  r.GetSetMediaItemTakeInfo_String(take, "P_NAME", name, true)
  local VELOCITY = 100
  for _, zone in ipairs(zones) do
    local from = r.MIDI_GetPPQPosFromProjTime(take, zone.from)
    local to = r.MIDI_GetPPQPosFromProjTime(take, zone.to)
    r.MIDI_InsertNote(take, false, false, from, to, 0, zone.note, VELOCITY, true)
  end
  r.MIDI_Sort(take)
  return item
end

local function lowest_track(items)
  local lowest = r.GetMediaItem_Track(items[1])
  for _, item in ipairs(items) do
    local track = r.GetMediaItem_Track(item)
    local NUMBER = "IP_TRACKNUMBER"
    if r.GetMediaTrackInfo_Value(track, NUMBER) > r.GetMediaTrackInfo_Value(lowest, NUMBER) then
      lowest = track
    end
  end
  return lowest
end

-- what belongs to the sound of a track beside its plug-ins and automation
local FADERS = {
  "D_VOL",
  "I_PANMODE", -- before the pans, it says which of them count
  "D_PAN",
  "D_WIDTH",
  "D_DUALPANL",
  "D_DUALPANR",
  "D_PANLAW",
  "B_PHASE",
  "I_PLAY_OFFSET_FLAG",
  "D_PLAY_OFFSET", -- the delay
}

-- the fader, the pan ... of the track where the regions were, when it is only one
local function copy_faders(items, track)
  local source = r.GetMediaItem_Track(items[1])
  for _, item in ipairs(items) do
    if r.GetMediaItem_Track(item) ~= source then
      return
    end
  end
  for _, name in ipairs(FADERS) do
    r.SetMediaTrackInfo_Value(track, name, r.GetMediaTrackInfo_Value(source, name))
  end
end

-- zones: from Sampler.zones. -> nil, or why it did not work; then nothing has changed
function Sampler.go(selection, zones, options, name)
  if #zones == 0 or #zones > Sampler.room(options) then
    return "There are not enough notes for all zones"
  end
  local problem
  L.edit("Convert to new sampler track", function()
    local track = L.add_track("inst", lowest_track(selection.items))
    r.GetSetMediaTrackInfo_String(track, "P_NAME", name, true)
    local sounds = {}
    for _, item in ipairs(selection.items) do
      sounds[item] = sound_of(item, track)
      if not sounds[item] then
        problem = "REAPER could not write a region into a file"
      end
    end
    local more = problem and 1 or make_room(sounds)
    for i, zone in ipairs(zones) do
      zone.note = options.low + i - 1
      if not problem and not add_zone(track, zone, sounds[zone.item], name .. " " .. i) then
        problem = "REAPER does not have its sampler " .. PLUGIN
      end
    end
    if problem then
      r.DeleteTrack(track)
      r.SelectAllMediaItems(0, false)
      for _, item in ipairs(selection.items) do
        r.SetMediaItemSelected(item, true)
      end
      return false
    end
    copy_faders(selection.items, track)
    r.SetMediaTrackInfo_Value(track, "D_VOL", more * r.GetMediaTrackInfo_Value(track, "D_VOL"))
    local notes = add_notes(track, zones, name)
    for _, item in ipairs(selection.items) do
      r.SetMediaItemInfo_Value(item, "B_MUTE", 1)
    end
    r.SelectAllMediaItems(0, false)
    r.SetMediaItemSelected(notes, true)
    r.UpdateArrange()
  end)
  return problem
end

return Sampler
