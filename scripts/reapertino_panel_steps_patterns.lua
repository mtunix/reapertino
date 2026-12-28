-- The window of the step sequencer: new pattern regions, from notes to a pattern and back, loading
-- and saving patterns.
--
-- Loaded by reapertino_panel_steps.lua, which hands over the table `panel`. The calculation is in
-- reapertino_pattern_convert.lua, the file of saved patterns in reapertino_pattern_edit.lua, the
-- patterns that come with this program in reapertino_pattern_factory.lua.
local panel = ...
local r = reaper
local ui, engine, edit, factory = panel.ui, panel.engine, panel.edit, panel.factory
local state, changes, patterns = panel.state, panel.changes, panel.patterns
local recording, sound = panel.recording, panel.sound

local MOST_NOTES_TO_CONVERT = 3000

-- buttons and results of REAPER's message boxes
local BOX_OK_CANCEL, BOX_YES_NO = 1, 4
local PRESSED_OK, PRESSED_YES = 1, 6

function patterns.ask_ok(text, title)
  return r.MB(text, title, BOX_OK_CANCEL) == PRESSED_OK
end

function patterns.ask_yes(text)
  return r.MB(text, "Step Sequencer", BOX_YES_NO) == PRESSED_YES
end

-- ---------------- Drums or not ----------------

-- what reapertino_track_names.lua finds in the name of a track
local DRUM_NAMES = {
  kick = true,
  snare = true,
  clap = true,
  hihat = true,
  cymbal = true,
  tom = true,
  drums = true,
  percussion = true,
  shaker = true,
  tambourine = true,
}

-- by its name, or because its instrument has names for many of the notes where drums usually are
function patterns.is_drum_track(track)
  if DRUM_NAMES[panel.track_names.match(state.track_name(track)) or ""] then
    return true
  end
  local named = 0
  for pitch = 35, 60 do
    if state.note_name(pitch, 0) then
      named = named + 1
    end
  end
  return named >= 6
end

-- ---------------- New regions ----------------

-- the user can save templates under these names: new patterns begin with them
local function default_template_name(drums)
  return drums and "Default Drums" or "Default Melodic"
end

local function users_default(drums)
  for _, entry in ipairs(edit.load_all()) do
    if entry.kind == "template" and entry.name == default_template_name(drums) then
      return engine.decode(entry.text)
    end
  end
end

local function rows_of_note_names(pattern)
  local pitches = {}
  for pitch = 0, 127 do
    if state.note_name(pitch, 0) and #pitches < 16 then
      pitches[#pitches + 1] = pitch
    end
  end
  if #pitches >= 4 then
    pattern.rows = {}
    for _, pitch in ipairs(pitches) do
      engine.add_row(pattern, "note", pitch)
    end
  end
end

-- what a new pattern on this track has
local function start_pattern(track)
  local drums = patterns.is_drum_track(track)
  local pattern = users_default(drums)
  if pattern then
    pattern.seed = engine.new_seed()
    return pattern
  end
  pattern = factory.build(engine, drums and factory.default_drums or factory.default_melodic)
  if drums then
    rows_of_note_names(pattern)
  end
  return pattern
end

-- A new region at the playhead. All arguments may be nil: the usual pattern, name and track
function patterns.create_region(pattern, name, track)
  track = track or state.track
  if not state.exists(track, "MediaTrack*") then
    ui.say("Select an instrument track first.", true, 6)
    return
  end
  if r.GetMediaTrackInfo_Value(track, "I_FREEZECOUNT") > 0 then
    ui.say("This track is frozen. Unfreeze it first.", true, 6)
    return
  end
  local problem
  ui.change("Create pattern region", function()
    pattern = pattern or start_pattern(track)
    local item, why = engine.create_region(track, state.time_here(), pattern, name)
    if not item then
      problem = why
      return false
    end
    r.SelectAllMediaItems(0, false)
    r.SetMediaItemSelected(item, true)
  end)
  if problem then
    ui.say(problem .. ".", true, 6)
  end
  state.load_again()
end

-- ---------------- From notes to a pattern and back ----------------

-- -> why the notes of a take cannot become a pattern, nil when they can; seconds for the message
local function why_no_pattern(take)
  local notes = engine.events(take)
  if not notes or #notes == 0 then
    return "There are no notes in this region.", 6
  end
  if #notes > MOST_NOTES_TO_CONVERT then
    return "This region has too many notes for a pattern (" .. #notes .. ").", 6
  end
  local _, own_tempo = engine.ticks_per_quarter(take)
  if own_tempo then
    return "This region has a tempo of its own, a pattern cannot follow it.", 8
  end
end

-- The notes of the region become a pattern. Says first what that does to them. old: the pattern it
-- had, when its notes were changed elsewhere
local function convert(old)
  local take = state.take
  recording.write_waiting()
  local problem, seconds = why_no_pattern(take)
  if problem then
    ui.say(problem, true, seconds)
    return
  end
  local drums = state.track and patterns.is_drum_track(state.track)
  local pattern, result, phase, lead = engine.from_region(take, old, drums)
  if not pattern then
    ui.say("These notes do not make a pattern.", true, 6)
    return
  end
  if not old and drums then
    pattern.drums = true
  end

  local report, nothing_lost = edit.conversion_report(result, engine.foreign_events(take, pattern))
  if not nothing_lost then
    local rate = engine.RATE_NAME[pattern.rate]
    local size = "The pattern has " .. pattern.len .. " steps of " .. rate .. "."
    local title = old and "Take Over the Changes" or "Convert to Pattern Region"
    if not patterns.ask_ok(report .. "\n\n" .. size .. " Go on?", title) then
      return
    end
  end
  -- it may have been deleted while the question was open
  if not state.exists(take, "MediaItem_Take*") then
    return
  end

  local undo_name = old and "Take over notes into the pattern" or "Convert to pattern region"
  changes.undo_step(undo_name, function()
    local _, _, stop = engine.events(take)
    engine.keep_parameters(take)
    if not engine.write(take, pattern, phase, lead, true) then
      return false
    end
    if not old and not engine.has_silent_end(take, stop.t) then
      -- pulled longer, REAPER repeats it even while the window is closed
      r.SetMediaItemInfo_Value(r.GetMediaItemTake_Item(take), "B_LOOPSRC", 1)
    end
  end)
  ui.say(report, false, 6)
  state.load_again()
end

function patterns.convert_to_pattern()
  if changes.is_region_free() then
    convert(nil)
  end
end

-- the notes were changed elsewhere, and they count
function patterns.take_over_changes()
  if changes.is_region_free() then
    convert(state.pattern)
  end
end

-- the notes were changed elsewhere, and the pattern counts
function patterns.write_again()
  if not changes.is_region_free() then
    return
  end
  if state.check == "stretch" then
    local ticks = engine.ticks_per_quarter(state.take)
    state.phase = math.floor(state.phase * ticks / state.pattern.w.eff + 0.5)
  end
  changes.write(engine.copy(state.pattern), "Write the pattern again", true)
end

function patterns.convert_to_midi()
  recording.write_waiting()
  if not changes.is_region_free() then
    return
  end
  sound.stop_preview()
  changes.undo_step("Convert to MIDI region", function()
    engine.free(state.take)
  end)
  state.load_again()
end

-- ---------------- Loading and saving ----------------

-- a pattern of the browser: into the region that is shown, or a new one where there is none
function patterns.use(pattern, name)
  if state.kind == "none" then
    patterns.create_region(pattern, name)
    return
  end
  if state.kind ~= "pattern" then
    ui.say("Select a pattern region, or a place without a region.", true, 6)
    return
  end
  if not changes.is_ready() then
    return
  end
  pattern.seed = engine.new_seed()
  state.selection, state.selected_rows = nil, {}
  changes.write(pattern, "Load pattern " .. name)
  if pattern.rows[1] then
    state.select_row(pattern.rows[1])
  end
end

local saved = nil -- the user's own patterns, read from their file when they are needed
function patterns.saved()
  saved = saved or edit.load_all()
  return saved
end

local function is_name_free(kind, name)
  for _, entry in ipairs(edit.load_all()) do
    if entry.kind == kind and entry.name == name then
      return false
    end
  end
  return true
end

-- kind: "pattern" or "template" (its rows without steps)
function patterns.save(kind)
  if not state.pattern then
    return
  end
  local title = kind == "template" and "Save Template" or "Save Pattern"
  local suggestion = "Pattern"
  if state.exists(state.take, "MediaItem_Take*") then
    suggestion = r.GetTakeName(state.take):gsub(",", " ") -- a comma would begin a second field
  end
  local ok, name = r.GetUserInputs(title, 1, "Name:,extrawidth=160", suggestion)
  name = ok and edit.clean_name(name) or nil
  if not name then
    return
  end
  if
    not is_name_free(kind, name)
    and not patterns.ask_yes('"' .. name .. '" exists already. Replace it?')
  then
    return
  end
  local saved_well, why = edit.save(kind, name, state.pattern)
  if saved_well then
    ui.say('Saved: "' .. name .. '"', false, 4)
  else
    ui.say("The pattern cannot be saved: " .. tostring(why), true)
  end
  saved = nil
end

function patterns.delete_saved(kind, name)
  if patterns.ask_yes('Delete "' .. name .. '"?') then
    local ok, why = edit.delete(kind, name)
    if not ok then
      ui.say("It cannot be deleted: " .. tostring(why), true)
    end
    saved = nil
  end
end

-- new patterns on tracks of this kind begin with the rows of this one
function patterns.store_default()
  if not state.pattern then
    return
  end
  local drums = state.pattern.drums or patterns.is_drum_track(state.track)
  local ok, why = edit.save("template", default_template_name(drums), state.pattern)
  if ok then
    local kind = drums and "drum" or "melodic"
    ui.say("New patterns on " .. kind .. " tracks begin with these rows.", false, 6)
  else
    ui.say("It cannot be saved: " .. tostring(why), true, 6)
  end
  saved = nil
end

function patterns.revert_default()
  local drums = state.track and patterns.is_drum_track(state.track)
  edit.delete("template", default_template_name(drums))
  saved = nil
  ui.say("New patterns begin with the rows of this program again.", false, 5)
end
