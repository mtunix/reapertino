-- The sound of a track, for the library: which one it is, whether the track can take another one,
-- and loading it. Used by reapertino_sounds.lua.
--
-- What was chosen is kept with the track as "P_EXT:reapertino_sound": id and name of the sound, the
-- name that the plug-in showed then, and the ident of the plug-in, a line for each. It counts as
-- long as the same plug-in is there and shows the same name: after another patch was chosen in the
-- plug-in's own window, or another instrument, it is forgotten.
--
-- This file is called with the other parts and adds its functions to Sounds:
--   loadfile("reapertino_sounds_track.lua")(Sounds, SoundPlugins)
local Sounds, SoundPlugins = ...
local r = reaper
local floor = math.floor
local Plugins, KINDS = Sounds.plugins, SoundPlugins.KINDS
local is_plugin = SoundPlugins.is_plugin

local MARK = "P_EXT:reapertino_sound"

-- I_RECINPUT: a MIDI input has this bit; 63 is all MIDI inputs, channel 0 all channels
local MIDI_INPUT = 4096
local ALL_MIDI_INPUTS = MIDI_INPUT | 63 << 5

local RECORDING = 4 -- a bit of GetPlayState
local OPEN_WINDOW = 3 -- for TrackFX_Show

-- Modes of automation above these write curves: 1 is Read. For the whole project, -1 is no
-- override and 1 is Read.
local TRIM, READ = 0, 1
local NO_OVERRIDE = -1

-- Seconds to wait after each look at the name that the plug-in shows: some take a moment.
local WAIT_TIMES = { 0.06, 0.1, 0.2, 0.4, 0 }

-- ---------------- The instrument of a track ----------------

local function is_instrument(track, i)
  local ok, name = r.TrackFX_GetNamedConfigParm(track, i, "original_name")
  return ok and select(4, Plugins.parse(name))
end

-- The place of the instrument, -1: none. REAPER does not count one that is offline.
local function place(track)
  local i = r.TrackFX_GetInstrument(track)
  if i >= 0 then
    return i
  end
  for n = 0, r.TrackFX_GetCount(track) - 1 do
    if is_instrument(track, n) then
      return n
    end
  end
  return -1
end
Sounds.place = place

local function uhe_folders()
  local folders = {}
  for _, root in ipairs(Sounds.roots()) do
    local path, arrangement = root[1], root[2]
    if arrangement == "uhe" then
      folders[#folders + 1] = path
    end
  end
  return folders
end

-- What the instrument of this track shows now: the kind of its files ("plugin" if it is none of
-- ours), the name, and its place. nil without an instrument.
function Sounds.playing(track)
  local i = place(track)
  if i < 0 then
    return nil
  end
  local kind = SoundPlugins.kind_of(track, i, uhe_folders) or "plugin"
  return kind, KINDS[kind].label(track, i), i
end

-- ---------------- Which sound it is ----------------

-- Id and name of the sound; the id is nil when it did not come from here.
function Sounds.current(track)
  local i = place(track)
  if i < 0 then
    return nil
  end
  local kind, label = Sounds.playing(track)
  local _, mark = r.GetSetMediaTrackInfo_String(track, MARK, "", false)
  local id, name, old_label, ident = mark:match("^([^\n]*)\n([^\n]*)\n([^\n]*)\n([^\n]*)$")
  if id and is_plugin(track, i, ident) then
    if id:sub(1, 7) == "plugin|" or old_label == (label or "") then
      return id, name
    end
  end
  -- a new Vital or Dexed shows no name
  if label and label ~= "" and kind ~= "plugin" then
    return nil, label
  end
  return nil, Plugins.slot_name(track, i)
end

-- Remembers the sound of a track; sound nil: forgets it.
function Sounds.mark(track, sound, label, ident)
  local mark = ""
  if sound then
    label = (label or ""):gsub("\n", " ")
    mark = table.concat({ sound.id, sound.name, label, ident }, "\n")
  end
  r.GetSetMediaTrackInfo_String(track, MARK, mark, true)
end

-- ---------------- Can the track take a sound? ----------------

local function has_midi_input(track)
  local input = floor(r.GetMediaTrackInfo_Value(track, "I_RECINPUT"))
  return input >= 0 and input & MIDI_INPUT ~= 0
end

-- Is there an instrument in container i?
local function contains_instrument(track, i)
  local ok, count = r.TrackFX_GetNamedConfigParm(track, i, "container_count")
  if not ok then
    return false
  end
  for n = 0, (tonumber(count) or 0) - 1 do
    local _, item = r.TrackFX_GetNamedConfigParm(track, i, "container_item." .. n)
    item = tonumber(item)
    if item and (is_instrument(track, item) or contains_instrument(track, item)) then
      return true
    end
  end
  return false
end

local function has_audio(track)
  for i = 0, r.CountTrackMediaItems(track) - 1 do
    local take = r.GetActiveTake(r.GetTrackMediaItem(track, i))
    local source = take and r.GetMediaItemTake_Source(take)
    while source and r.GetMediaSourceParent(source) do
      source = r.GetMediaSourceParent(source)
    end
    local source_type = source and r.GetMediaSourceType(source) or ""
    local is_silent = source_type == "" or source_type == "EMPTY" or source_type == "VIDEOEFFECT"
    if not is_silent and not source_type:find("^MIDI") then
      return true
    end
  end
  return false
end

-- Why this track cannot take a sound now, or nil. is_setting: only what stops a channel strip
-- setting too.
function Sounds.why_not(track, is_setting)
  local why = Plugins.frozen(track)
  if why then
    return why
  end
  -- a new input would cut the recording
  local is_recording = r.GetPlayState() & RECORDING ~= 0
    and r.GetMediaTrackInfo_Value(track, "I_RECARM") == 1
  if is_recording and not has_midi_input(track) then
    return "This track records audio. Stop the recording first."
  end
  if is_setting or place(track) >= 0 then
    return nil
  end
  for i = 0, r.TrackFX_GetCount(track) - 1 do
    if contains_instrument(track, i) then
      return "The instrument of this track is in a container. "
        .. "Right-click the sound: New Track with Patch."
    end
  end
  -- some instruments let no audio through: the recording would be silent
  if has_audio(track) then
    return "This track has audio regions. Right-click the sound: New Track with Patch."
  end
end

-- A track with an instrument gets all MIDI, unless it has a MIDI input already.
function Sounds.listen(track)
  if place(track) >= 0 and not has_midi_input(track) then
    r.SetMediaTrackInfo_Value(track, "I_RECINPUT", ALL_MIDI_INPUTS)
  end
end

-- ---------------- Loading ----------------

-- REAPER's audio goes on meanwhile.
local function wait(seconds)
  local deadline = r.time_precise() + seconds
  repeat
  until r.time_precise() >= deadline
end

-- The first place behind the MIDI effects at the top.
local function place_for_instrument(track)
  local i = 0
  while i < r.TrackFX_GetCount(track) do
    local _, name = r.TrackFX_GetFXName(track, i, "")
    local short_name = Plugins.parse(name)
    if Plugins.category(short_name, false) ~= "MIDI" then
      break
    end
    i = i + 1
  end
  return i
end

-- Loads the data into plug-in i and looks whether the plug-in agrees. Returns true and the name
-- that it shows, or false. old_chunk: the state of the plug-in before, if it is known.
local function put(track, i, sound, data, old_chunk)
  local kind = KINDS[sound.kind]
  local wanted_name = kind.want(data, sound)
  if r.TrackFX_GetOffline(track, i) then
    r.TrackFX_SetOffline(track, i, false)
  end
  if not r.TrackFX_GetEnabled(track, i) then
    r.TrackFX_SetEnabled(track, i, true)
  end
  if not kind.put(track, i, data, sound, old_chunk) then
    return false
  end
  if not wanted_name then
    return true
  end
  for _, seconds in ipairs(WAIT_TIMES) do
    local label = kind.label(track, i)
    if label == wanted_name or kind.agrees and kind.agrees(track, i, data) then
      return true, label
    end
    wait(seconds)
  end
  return false
end

-- The track has this plug-in already: it only gets the sound. If it refuses, it is as before.
local function put_into_same(track, i, sound, data)
  local old_chunk = SoundPlugins.get_chunk(track, i)
  local was_enabled, was_offline = r.TrackFX_GetEnabled(track, i), r.TrackFX_GetOffline(track, i)
  local ok, label = put(track, i, sound, data, old_chunk)
  if ok then
    return true, label
  end
  if old_chunk then
    SoundPlugins.restore(sound.kind, track, i, old_chunk)
  end
  r.TrackFX_SetEnabled(track, i, was_enabled)
  r.TrackFX_SetOffline(track, i, was_offline)
  return false
end

-- Adds the plug-in with the sound and moves it to the place of the old instrument, which goes.
-- old_place -1: there was none. Returns true and the name that the plug-in shows, or false and why
-- (nil: it did not take the sound).
local function put_into_new(track, old_place, sound, data, plugin)
  local ALWAYS_NEW = -1
  local i = r.TrackFX_AddByName(track, plugin.name, false, ALWAYS_NEW)
  if i < 0 then
    return false, "REAPER cannot start " .. plugin.short .. "."
  end
  local ok, label = put(track, i, sound, data, nil)
  if not ok then
    r.TrackFX_Delete(track, i)
    return false
  end
  local has_old = old_place >= 0
  local new_place = has_old and old_place or place_for_instrument(track)
  local was_open = has_old and r.TrackFX_GetFloatingWindow(track, old_place) ~= nil
  if new_place < i then
    r.TrackFX_CopyToTrack(track, i, track, new_place, true)
  end
  if has_old then
    r.TrackFX_Delete(track, new_place + 1)
  end
  if was_open then
    r.TrackFX_Show(track, new_place, OPEN_WINDOW)
  end
  Sounds.listen(track)
  return true, label
end

-- The plug-in of a sound as SoundPlugins.instrument gives it, and the data of its file; or nil and
-- why not.
local function read_sound(sound)
  local kind = KINDS[sound.kind]
  local is_file = sound.kind ~= "plugin"
  local plugin = sound.plug
  if is_file then
    plugin = SoundPlugins.instrument(kind.plugin(sound))
  end
  if not plugin then
    return nil, kind.plugin(sound) .. " is not installed (as VST3)."
  end
  if is_file and not r.file_exists(sound.path) then
    return nil, "The file is gone: " .. sound.path
  end
  local data, why = kind.read(sound)
  if not data then
    return nil, why or "The file cannot be read: " .. sound.path
  end
  return plugin, data
end

local function load_sound(track, sound)
  local plugin, data = read_sound(sound)
  if not plugin then
    local why = data
    return false, why
  end
  local i = place(track)
  -- an instrument without a preset is always started anew
  local can_keep = sound.kind ~= "plugin" or sound.preset
  local ok, label
  if i >= 0 and can_keep and is_plugin(track, i, plugin.ident) then
    ok, label = put_into_same(track, i, sound, data)
  else
    ok, label = put_into_new(track, i, sound, data, plugin)
  end
  if not ok then
    local why = label
    return false, why or plugin.short .. " did not take this sound."
  end
  Sounds.mark(track, sound, label, plugin.ident)
  return true
end

-- Puts a sound on a track. Returns true, or false and why; then the track is as it was. The caller
-- makes the undo step.
function Sounds.load(track, sound)
  if not track or not r.ValidatePtr2(0, track, "MediaTrack*") then
    return false, "Select a track first."
  end
  if track == r.GetMasterTrack(0) then
    return false, "The stereo output cannot play an instrument. Select a track."
  end
  local why_not = Sounds.why_not(track)
  if why_not then
    return false, why_not
  end
  -- while automation is written, switching the plug-in off and on would write a Bypass curve into
  -- the song
  local track_mode = r.GetTrackAutomationMode(track)
  local project_mode = r.GetGlobalAutomationOverride()
  if track_mode > READ then
    r.SetTrackAutomationMode(track, TRIM)
  end
  if project_mode > READ then
    r.SetGlobalAutomationOverride(NO_OVERRIDE)
  end
  local has_run, ok, why = pcall(load_sound, track, sound)
  if project_mode > READ then
    r.SetGlobalAutomationOverride(project_mode)
  end
  if track_mode > READ then
    r.SetTrackAutomationMode(track, track_mode)
  end
  if not has_run then
    local fault = ok
    error(fault, 0)
  end
  return ok, why
end
