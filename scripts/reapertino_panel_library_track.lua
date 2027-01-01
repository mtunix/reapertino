-- The selected track in the library panel: loads sounds, settings and effects onto it, makes new
-- tracks, saves channel strip settings.
local Library = ...
local r = reaper
local ui, Sounds, Plugins = Library.ui, Library.Sounds, Library.Plugins
local state = Library.state
local is_track, is_instrument_track, is_master =
  Library.is_track, Library.is_instrument_track, Library.is_master
local track_name = Library.track_name
local say = ui.say
local floor = math.floor

-- seconds after a click until the sound is loaded, see Library.want
local CLICK_DELAY = 0.12
Library.KEY_DELAY = 0.18
-- seconds in which a click still counts as the second one of a double click
local DOUBLE_CLICK_TIME = 0.5
-- seconds in which the panel takes the keyboard back after a sound was loaded
local REGAIN_TIME = 0.5

-- for TrackFX_Show
local CLOSE_WINDOW, OPEN_WINDOW = 2, 3
local ANSWER_YES = 6
local BUTTONS_YES_NO = 4

local SETTING_KEY = "P_EXT:reapertino_setting" -- name of the setting the track was loaded from

local function setting_of_track(track)
  local _, name = r.GetSetMediaTrackInfo_String(track, SETTING_KEY, "", false)
  return name ~= "" and name or nil
end

-- ---------------- What the track plays ----------------

function Library.find_track()
  local track = r.GetLastTouchedTrack()
  if is_track(track) and r.IsTrackSelected(track) then
    return track
  end
  return r.GetSelectedTrack2(0, 0, true)
end

-- Reads into state.current what the track plays now.
local function read_sound()
  state.current = {}
  if is_instrument_track(state.track) then
    state.current.setting = setting_of_track(state.track)
    state.current.id, state.current.name = Sounds.current(state.track)
  end
end
Library.read_sound = read_sound

-- Is this the sound or setting of the track?
function Library.is_current(entry)
  local current = state.current
  return entry.id == current.id or entry.file and not current.id and current.setting == entry.name
end

-- ---------------- Loading a sound ----------------

-- A click or an arrow key only says what is wanted. It is loaded a moment later, so a quick run
-- through the list loads the last sound only and leaves one undo step.
local wanted -- {entry, track, time, how, is_shown}

-- What a setting has cost is said for some seconds, also when the next one is chosen at once
local HINT_TIME = 4
local hint_until = 0

-- how: for a setting, see Plugins.load
function Library.want(entry, delay, how)
  local track = state.track
  if not is_track(track) then
    say("Select a track first, or right-click the sound: New Track with Patch.", true)
    return
  elseif is_master(track) then
    say("The stereo output cannot play an instrument. Select a track.", true)
    return
  end
  local why_not = Sounds.why_not(track, entry.file)
  if why_not then
    say(why_not, true)
    return
  end
  local time = r.time_precise() + (delay or CLICK_DELAY)
  wanted = { entry = entry, track = track, time = time, how = how }
  Library.view().chosen = entry.id
  if r.time_precise() > hint_until then
    say()
  end
end

function Library.forget_wanted()
  wanted = nil
end

-- The entry that is being loaded right now, or nil.
function Library.loading()
  if wanted and wanted.is_shown then
    return wanted.entry
  end
end

-- Puts a sound or setting onto a track, in one undo step. how: for a setting, see Plugins.load.
-- Returns true and, when there is something to tell, a hint; or false and why.
local function put_on_track(track, entry, how)
  local why = Sounds.why_not(track, entry.file)
  if why then
    return false, why
  end
  local ok, hint = false, nil
  local what = entry.file and "Channel strip setting " or "Sound "
  ui.change(what .. entry.name, function()
    if not entry.file then
      ok, why = Sounds.load(track, entry)
      return ok
    end
    local keeps_instrument
    ok, keeps_instrument, hint = Plugins.load(track, entry.file, how)
    if ok then
      if not keeps_instrument then
        Sounds.mark(track, nil)
      end
      if not is_master(track) then
        Sounds.listen(track)
      end
    else
      why = "REAPER cannot read this setting: " .. entry.file
    end
    return ok
  end)
  return ok, not ok and why or hint
end

-- The entry that was used last, and until when: the second click of a double click may come when
-- the first has done its work.
local last_used, last_used_until

local function remember_use(entry)
  last_used, last_used_until = entry.id, r.time_precise() + DOUBLE_CLICK_TIME
end
function Library.was_just_used(entry)
  return last_used == entry.id and r.time_precise() < last_used_until
end

-- until then the panel takes the keyboard back: another instrument may open its window
local regain_until = 0

local function load_wanted()
  local entry, track, how = wanted.entry, wanted.track, wanted.how
  wanted = nil
  if not is_track(track) then
    return
  end
  local had_keyboard = ui.focused
  local ok, message = put_on_track(track, entry, how)
  remember_use(entry)
  if had_keyboard then
    regain_until = r.time_precise() + REGAIN_TIME
  end
  if not ok then
    say(entry.name .. ": " .. (message or "this sound cannot be loaded."), true)
    hint_until = 0
  elseif message then
    say(message, false, HINT_TIME)
    hint_until = r.time_precise() + HINT_TIME
  end
  if track == state.track then
    read_sound()
    if ok then
      Library.view().chosen = entry.id
    end
  end
end

-- Loads the wanted sound when it is time. First the panel shows what is coming, the next time it
-- is loaded: a large piano takes a second. Returns "shown", "loaded" or nil.
function Library.step_loading(now)
  if not wanted or now < wanted.time then
    return nil
  end
  ui.dirty = true
  if not wanted.is_shown then
    wanted.is_shown = true
    return "shown"
  end
  load_wanted()
  return "loaded"
end

function Library.step_keyboard(now)
  if now < regain_until and ui.keep then
    ui.grab()
  end
end

-- The sound of the track in the list, or nil: then it cannot be loaded again.
function Library.sound_to_revert()
  local id = state.current.id
  if is_instrument_track(state.track) and id then
    return Sounds.find(id)
  end
end

-- Loads the sound of the track again.
function Library.revert()
  local id = state.current.id
  local sound = id and Sounds.find(id)
  if sound then
    Library.want(sound, 0)
  end
end

-- Adds a setting to the plug-ins that the track has.
function Library.add_setting(entry)
  if not is_track(state.track) then
    return
  end
  local ok, why = put_on_track(state.track, entry, "add")
  if not ok then
    say(why, true)
  end
end

-- ---------------- New track, effects ----------------

-- Makes a track with this sound below the selected one.
function Library.new_track(entry)
  local ok, why
  ui.change("New track with " .. entry.name, function()
    local place = r.CountTracks(0)
    if is_instrument_track(state.track) then
      place = floor(r.GetMediaTrackInfo_Value(state.track, "IP_TRACKNUMBER"))
    end
    r.InsertTrackAtIndex(place, true)
    local track = r.GetTrack(0, place)
    r.GetSetMediaTrackInfo_String(track, "P_NAME", entry.name, true)
    if entry.file then
      ok = Plugins.load(track, entry.file)
      why = "REAPER cannot read this setting: " .. entry.file
      Sounds.listen(track)
    else
      ok, why = Sounds.load(track, entry)
    end
    if not ok then
      r.DeleteTrack(track)
      return false
    end
    r.SetOnlyTrackSelected(track)
  end)
  if ok then
    r.TrackList_AdjustWindows(false)
  else
    say(why, true)
  end
end

function Library.insert_effect(entry)
  local track = state.track
  if not is_track(track) then
    say("Select a track first.", true)
    return
  end
  local why_not = Plugins.frozen(track)
  if why_not then
    say(why_not, true)
    return
  end
  local ok = false
  ui.change("Insert " .. entry.name, function()
    local ALWAYS_NEW = -1
    local slot = r.TrackFX_AddByName(track, entry.fx.name, false, ALWAYS_NEW)
    if slot < 0 then
      return false
    end
    -- a MIDI effect plays into the instrument
    local instrument = Sounds.place(track)
    if Plugins.is_midi_effect(entry.fx) and instrument >= 0 and instrument < slot then
      r.TrackFX_CopyToTrack(track, slot, track, instrument, true)
      slot = instrument
    end
    Plugins.slots.settle(track)
    r.TrackFX_Show(track, slot, OPEN_WINDOW)
    ok = true
  end)
  remember_use(entry)
  if ok then
    say(entry.name .. " inserted on " .. track_name(track) .. ".", false, 4)
  else
    say("REAPER cannot start " .. entry.name .. ".", true)
  end
end

-- ---------------- The instrument ----------------

-- The place of the instrument among the plug-ins, or nil.
function Library.instrument_slot()
  if is_instrument_track(state.track) then
    local slot = Sounds.place(state.track)
    return slot >= 0 and slot or nil
  end
end

function Library.toggle_instrument_window(slot)
  local is_open = r.TrackFX_GetFloatingWindow(state.track, slot)
  r.TrackFX_Show(state.track, slot, is_open and CLOSE_WINDOW or OPEN_WINDOW)
end

function Library.remove_instrument()
  local why_not = is_track(state.track) and Plugins.frozen(state.track)
  if why_not then
    say(why_not, true)
    return
  end
  ui.change("Remove instrument", function()
    local slot = is_track(state.track) and Sounds.place(state.track) or -1
    if slot < 0 then
      return false
    end
    r.TrackFX_Delete(state.track, slot)
    Plugins.slots.settle(state.track)
    Sounds.mark(state.track, nil)
  end)
end

-- ---------------- Channel strip settings ----------------

function Library.can_save()
  return is_track(state.track) and r.TrackFX_GetCount(state.track) > 0
end

-- Asks for a name until it is free or the file may be replaced.
function Library.save_setting()
  local TITLE = "Save Channel Strip Setting"
  local TRACK_CHANGED = 1 -- an undo flag
  local track = state.track
  local suggestion = setting_of_track(track) or state.current.name or track_name(track)
  while true do
    -- a comma would begin the next field
    local default = suggestion:gsub(",", " ")
    local ok, name = r.GetUserInputs(TITLE, 1, "Name:,extrawidth=160", default)
    if not ok then
      return
    end
    local file = Plugins.valid(name)
    local may_write = not file
      or not Plugins.exists(file)
      or r.MB('"' .. file .. '" exists already. Replace it?', TITLE, BUTTONS_YES_NO) == ANSWER_YES
    if may_write then
      -- without a valid name this only says why
      local saved, why = Plugins.save(track, name)
      if not saved then
        say(why, true)
        return
      end
      r.Undo_OnStateChangeEx2(0, "ReaPertino: Save channel strip setting", TRACK_CHANGED, -1)
      Library.read_settings()
      Library.lists_changed()
      say('Saved in My Settings: "' .. file .. '"', false, 5)
      return
    end
    suggestion = file
  end
end

function Library.delete_setting(entry)
  if not entry then
    return
  end
  local question = 'Delete the setting "' .. entry.name .. '"? This cannot be undone.'
  if r.MB(question, "Delete Channel Strip Setting", BUTTONS_YES_NO) ~= ANSWER_YES then
    return
  end
  if not os.remove(Library.setting_path(entry)) then
    say("This setting cannot be deleted: " .. entry.file, true)
  end
  Library.view().chosen = nil
  Library.read_settings()
  Library.lists_changed()
end

function Library.setting_path(entry)
  return r.GetResourcePath() .. "/FXChains/" .. entry.file
end
