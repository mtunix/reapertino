-- What Bounce Regions in Place does, without the window: what is remembered, what a selection
-- allows, and the bounce itself. The window is reapertino_panel_bounce.lua. The options and their
-- meaning are those of Logic (User Guide, "Bounce regions in place").
--
-- This file puts the steps together. Its parts:
--   reapertino_bounce_selection.lua   which regions are selected, the name of the bounce
--   reapertino_bounce_render.lua      makes the sound: other tracks fall silent, REAPER renders
--   reapertino_bounce_journal.lua     what is changed for the render, and the way back
--   reapertino_bounce_files.lua       names of the files, where their sound ends, cutting it there
--   reapertino_bounce_track.lua       the new track and the new regions
--   reapertino_bounce_helpers.lua     small helpers
--
-- The regions are touched at the very end, when all files are there, as long as they have to be and
-- with sound in them. REAPER leaves a file that is too short when somebody presses Cancel, and may
-- offer to keep it. A file gets a name that no file has, so REAPER never asks and an older bounce
-- stays as it is. When something goes wrong, our files go, the project is as before and there is no
-- undo step.
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
local floor, max, min = math.floor, math.max, math.min

local core = dofile(HERE .. "reapertino_core.lua")
local Helpers = dofile(HERE .. "reapertino_bounce_helpers.lua")
local Files = dofile(HERE .. "reapertino_bounce_files.lua")
local hidden_regions = dofile(HERE .. "reapertino_hidden_regions.lua")

local function load_part(name, ...)
  return assert(loadfile(HERE .. "reapertino_bounce_" .. name .. ".lua"))(...)
end
local Selection = load_part("selection", Helpers, hidden_regions)
local Journal = load_part("journal", Helpers)
local Render = load_part("render", Helpers, Files, Journal)
local Tracks = load_part("track", core, Helpers)

local track_value, send_value = Helpers.track_value, Helpers.send_value
local has_instrument, track_delay = Helpers.has_instrument, Helpers.track_delay
local TO_TRACK = Helpers.TO_TRACK

local Bounce = {
  core = core,
  look = Selection.look,
  name = Selection.name,
  -- after Bounce.go: the names of the tracks that got a send which the new track cannot have
  lost = {},
  -- after Bounce.go: the error itself, for the tests. The user gets a sentence
  raw = nil,
}

-- where the choices are remembered
local EXT_SECTION, EXT_KEY = "ReaPertino", "bounce_regions"

local UNABLE = "The regions could not be bounced."
local NOT_WRITABLE = "No file can be written into the recording folder of the project."

-- ---------------- Choices ----------------

-- What is chosen as long as nobody has changed it:
local DEFAULTS = {
  -- "new" track, or "sel": the selected one
  dest = "new",
  -- "one" file, or one for each "track" or "region"
  files = "one",
  -- what happens to the old regions: "leave", "mute", "delete"
  source = "mute",
  -- the other outputs of an instrument are in the file
  outs = true,
  -- without the effects of the track
  bypass = false,
  -- the file goes on until the echoes are silent; the new region too
  tail = true,
  tail_region = false,
  -- fader, pan and their automation are in the file
  automation = true,
  -- "off", "over": only when it is too loud, "on"
  normalize = "over",
}
local ALLOWED = {
  dest = { new = true, sel = true },
  files = { one = true, track = true, region = true },
  source = { leave = true, mute = true, delete = true },
  normalize = { off = true, over = true, on = true },
}

local function copy(options)
  local result = {}
  for name, value in pairs(options) do
    result[name] = value
  end
  return result
end

function Bounce.normal()
  return copy(DEFAULTS)
end

-- The choices of the last time.
function Bounce.read()
  local options = Bounce.normal()
  for name, value in r.GetExtState(EXT_SECTION, EXT_KEY):gmatch("([%w_]+)=([%w_]*)") do
    if type(DEFAULTS[name]) == "boolean" then
      options[name] = value == "1"
    elseif ALLOWED[name] and ALLOWED[name][value] then
      options[name] = value
    end
  end
  return options
end

-- Remembers the choices; only those that are not the defaults are written.
function Bounce.write(options)
  local parts = {}
  for name, default in pairs(DEFAULTS) do
    local value = options[name]
    if value ~= default then
      if type(value) == "boolean" then
        value = value and "1" or "0"
      end
      parts[#parts + 1] = name .. "=" .. value
    end
  end
  table.sort(parts)
  r.SetExtState(EXT_SECTION, EXT_KEY, table.concat(parts, ";"), true)
end

-- ---------------- What the selection allows ----------------

-- Where the files can go when the selected track is the destination: the track of the regions when
-- that one is selected itself, else the first selected one. An instrument would not let audio
-- through, so such a track is none, as in Logic. entry: see Selection.look; may be nil.
function Bounce.target(entry)
  local track = r.GetSelectedTrack(0, 0)
  if entry and r.IsTrackSelected(entry.track) then
    track = entry.track
  end
  if not track or has_instrument(track) then
    return nil
  end
  return track
end

-- The entries that Bounce.target is asked for, one for each group of files. false: a file out of
-- several tracks.
local function target_entries(options, selection)
  if options.files ~= "one" then
    return selection.tracks
  end
  return { #selection.tracks == 1 and selection.tracks[1] or false }
end

-- Do all files go to the tracks that their regions are on?
local function replaces_itself(entries, selection)
  for i, entry in ipairs(selection.tracks) do
    if Bounce.target(entries[1] and entries[i] or nil) ~= entry.track then
      return false
    end
  end
  return true
end

local function has_output_tracks(selection)
  for _, entry in ipairs(selection.tracks) do
    if #Helpers.output_tracks(entry.track) > 0 then
      return true
    end
  end
  return false
end

-- A copy of the choices with the values that count for this selection. Its field no says what
-- cannot be changed: {[name of the choice] = true}, and no.sel for the selected track.
function Bounce.fit(options, selection)
  local fitting, no = copy(options), {}
  fitting.no = no
  if selection.n == 1 then
    fitting.files = "one"
    no.files = true
  end

  local entries = target_entries(fitting, selection)
  for _, entry in ipairs(entries) do
    if not Bounce.target(entry or nil) then
      no.sel = true
    end
  end
  if no.sel then
    fitting.dest = "new"
  end
  -- what lies on the destination is always replaced
  if fitting.dest == "sel" and replaces_itself(entries, selection) then
    fitting.source = "delete"
    no.source = true
  end

  if not has_output_tracks(selection) then
    fitting.outs = false
    no.outs = true
  end
  if not fitting.tail then
    fitting.tail_region = false
    no.tail_region = true
  end
  -- one track cannot have the faders of several
  if fitting.files == "one" and #selection.tracks > 1 or fitting.outs then
    fitting.automation = true
    no.automation = true
  end
  return fitting
end

local function has_plain_midi(pieces)
  for _, piece in ipairs(pieces) do
    local take = r.GetActiveTake(piece.item)
    if r.TakeIsMIDI(take) and r.TakeFX_GetCount(take) == 0 then
      return true
    end
  end
  return false
end

-- MIDI regions that play an instrument on another track, or a device: their own track is silent,
-- and what they play would be lost.
local function plays_elsewhere(entry)
  local NO_MIDI = 31 -- in I_MIDIFLAGS
  local track = entry.track
  if has_instrument(track) or not has_plain_midi(entry.pieces) then
    return false
  end
  if track_value(track, "I_MIDIHWOUT") >= 0 then
    return true
  end
  for i = 0, r.GetTrackNumSends(track, TO_TRACK) - 1 do
    local sends_midi = floor(send_value(track, TO_TRACK, i, "I_MIDIFLAGS")) & NO_MIDI ~= NO_MIDI
    if
      sends_midi
      and send_value(track, TO_TRACK, i, "B_MUTE") == 0
      and has_instrument(send_value(track, TO_TRACK, i, "P_DESTTRACK"))
    then
      return true
    end
  end
  -- the stacks around it
  while track_value(track, "B_MAINSEND") > 0 do
    track = r.GetParentTrack(track)
    if not track then
      return false
    elseif has_instrument(track) then
      return true
    end
  end
  return false
end

-- ---------------- One pass for each file ----------------

-- All regions in one file. Tracks with different delays: it has to be in the file, which gets
-- longer by that.
local function single_pass(selection, name)
  local first_delay = track_delay(selection.tracks[1].track)
  local least, most, are_all_same = 0, 0, true
  for _, entry in ipairs(selection.tracks) do
    local delay = track_delay(entry.track)
    least, most = min(least, delay), max(most, delay)
    are_all_same = are_all_same and Helpers.is_near(delay, first_delay)
  end
  if are_all_same then
    least, most = 0, 0
  end
  return {
    tracks = selection.tracks,
    start = max(0, selection.start + least),
    stop = selection.stop + most,
    name = name,
    track_name = name,
    keeps_delay = are_all_same,
  }
end

-- What has to be rendered, one pass for each file:
--   tracks        the entries of Selection.look that are heard, maybe with fewer pieces
--   start, stop   seconds
--   name          of the file and the region
--   track_name    of the new track
--   keeps_delay   the delay of the old track is not in the file, the new track gets it
--   group         passes with the same group share a new track; nil: a track of its own
-- Later file, target, target_start, lane and item are added.
local function plan_passes(selection, options, name)
  if options.files == "one" then
    return { single_pass(selection, name) }
  end
  local passes = {}
  for _, entry in ipairs(selection.tracks) do
    local own_name = name
    if #selection.tracks > 1 then
      own_name = name .. "_" .. Helpers.track_name(entry.track)
    end
    if options.files == "track" then
      passes[#passes + 1] = {
        tracks = { entry },
        start = selection.start,
        stop = selection.stop,
        name = own_name,
        track_name = own_name,
        keeps_delay = true,
      }
    else
      for i, piece in ipairs(entry.pieces) do
        passes[#passes + 1] = {
          tracks = { { track = entry.track, pieces = { piece } } },
          start = piece.start,
          stop = piece.stop,
          name = #entry.pieces > 1 and own_name .. "_" .. i or own_name,
          track_name = own_name,
          keeps_delay = true,
          group = entry,
        }
      end
    end
  end
  return passes
end

-- ---------------- The marquee ----------------

local function set_marquee(track, text)
  r.GetSetMediaTrackInfo_String(track, "P_RAZOREDITS_EXT", text, true)
end

-- The marquee on all tracks: a list of {track, text}.
local function read_marquee()
  local marquee = {}
  for _, track in ipairs(Helpers.all_tracks()) do
    local _, text = r.GetSetMediaTrackInfo_String(track, "P_RAZOREDITS_EXT", "", false)
    if text ~= "" then
      marquee[#marquee + 1] = { track = track, text = text }
    end
  end
  return marquee
end

-- ---------------- The bounce ----------------

-- Renders all files. Without an undo block: at the end of one REAPER may write "(Unknown action)"
-- into the history, although everything is as before. Returns the passes with their files, or nil
-- and why. made: gets the paths of all files that may be left behind, also after an error.
local function make_files(selection, options, name, made)
  local folder = Files.folder()
  if not Files.is_writable(folder) then
    return nil, NOT_WRITABLE
  end
  for _, entry in ipairs(selection.tracks) do
    Render.cut_regions(entry)
  end
  local passes = plan_passes(selection, options, name)
  local has_sound = false
  for _, pass in ipairs(passes) do
    local file, why = Render.run(pass, options, folder, made)
    if not file then
      return nil, why
    end
    pass.file = file
    has_sound = has_sound or file.has_sound
  end
  if not has_sound then
    return nil, "The bounce would be silent."
  end
  return passes
end

-- The new track is heard when the old ones were heard.
local function copy_solo(track, entries)
  for _, entry in ipairs(entries) do
    for _, name in ipairs({ "I_SOLO", "B_SOLO_DEFEAT" }) do
      local value = track_value(entry.track, name)
      if value > track_value(track, name) then
        r.SetMediaTrackInfo_Value(track, name, value)
      end
    end
  end
end

local function make_track(pass, options)
  local track = Tracks.insert(pass.tracks)
  local first_track = pass.tracks[1].track
  r.GetSetMediaTrackInfo_String(track, "P_NAME", pass.track_name, true)
  local lost = Tracks.connect(track, pass.tracks, options)
  table.move(lost, 1, #lost, #Bounce.lost + 1, Bounce.lost)
  if options.automation then
    -- the pan law is in the file
    r.SetMediaTrackInfo_Value(track, "D_PANLAW", 1)
  else
    Tracks.copy_fader(track, first_track)
  end
  if pass.keeps_delay then
    for _, name in ipairs({ "D_PLAY_OFFSET", "I_PLAY_OFFSET_FLAG" }) do
      r.SetMediaTrackInfo_Value(track, name, track_value(first_track, name))
    end
  end
  copy_solo(track, pass.tracks)
  return track
end

-- Finds or makes the track for each pass. Returns them as {[track] = true}.
local function choose_targets(passes, options)
  local track_of_group, is_target = {}, {}
  for _, pass in ipairs(passes) do
    if options.dest == "sel" then
      local entry = #pass.tracks == 1 and pass.tracks[1] or nil
      pass.target = Bounce.target(entry)
      -- a track with another delay than the old one
      local old_delay = pass.keeps_delay and track_delay(pass.tracks[1].track) or 0
      pass.target_start = pass.start + old_delay - track_delay(pass.target)
    else
      local group = pass.group or pass
      track_of_group[group] = track_of_group[group] or make_track(pass, options)
      pass.target = track_of_group[group]
      pass.target_start = pass.start
    end
    pass.lane = hidden_regions.playing_lane(pass.target)
    is_target[pass.target] = true
  end
  return is_target
end

local function treat_old_regions(entry, what)
  for _, piece in ipairs(entry.pieces) do
    if what == "delete" then
      r.DeleteTrackMediaItem(entry.track, piece.item)
    elseif what == "mute" then
      r.SetMediaItemInfo_Value(piece.item, "B_MUTE", 1)
    end
  end
  if what == "leave" then
    entry.cuts:take_back()
  end
end

-- All files are there: now the project is changed.
local function put_into_project(selection, options, passes, marquee)
  local is_target = choose_targets(passes, options)
  -- before the old ones go: an empty lane would vanish
  for _, pass in ipairs(passes) do
    pass.item = Tracks.add_region(
      pass.target,
      pass.file,
      pass.target_start,
      pass.stop - pass.start,
      pass.name,
      pass.lane,
      options.tail_region
    )
  end
  for _, entry in ipairs(selection.tracks) do
    local is_replaced = options.dest == "sel" and is_target[entry.track]
    treat_old_regions(entry, is_replaced and "delete" or options.source)
  end
  for _, area in ipairs(marquee) do
    set_marquee(area.track, "")
  end

  -- the new regions and their tracks are selected
  r.SelectAllMediaItems(0, false)
  for _, track in ipairs(Helpers.all_tracks()) do
    r.SetTrackSelected(track, is_target[track] or false)
  end
  for _, pass in ipairs(passes) do
    r.SetMediaItemSelected(pass.item, true)
  end
  r.TrackList_AdjustWindows(false)
end

-- One undo step. Returns true, or false and the error; then everything is as before again.
local function change_project(selection, options, passes, marquee)
  local STEP, HALF_A_STEP =
    "ReaPertino: Bounce regions in place", "ReaPertino: Bounce regions in place, not finished"
  r.Undo_BeginBlock2(0)
  local ok, problem = xpcall(put_into_project, debug.traceback, selection, options, passes, marquee)
  r.Undo_EndBlock2(0, ok and STEP or HALF_A_STEP, -1)
  if ok then
    return true
  end
  -- Undo takes back what is done. When nothing was changed yet there is no step of ours, and Undo
  -- would take back what the user did before
  if r.Undo_CanUndo2(0) == HALF_A_STEP then
    r.Undo_DoUndo2(0)
  end
  for _, area in ipairs(marquee) do
    if r.ValidatePtr2(0, area.track, "MediaTrack*") then
      set_marquee(area.track, area.text)
    end
  end
  return false, problem
end

-- Calls make_files at normal speed. Returns the passes, or nil, a sentence for the user and, when
-- there was one, the error.
local function make_files_safely(selection, options, name, made)
  local play_rate = r.Master_GetPlayRate(0)
  if play_rate ~= 1 then
    r.CSurf_OnPlayRateChange(1)
  end
  local ok, passes, why = xpcall(make_files, debug.traceback, selection, options, name, made)
  -- before the undo block: after it there would be a second step "Set project playspeed"
  if play_rate ~= 1 then
    r.CSurf_OnPlayRateChange(play_rate)
  end
  if not ok then
    local problem = passes
    return nil, UNABLE, problem
  end
  return passes, why
end

-- Why the bounce cannot begin, or nil.
local function find_obstacle(selection)
  for _, entry in ipairs(selection.tracks) do
    if plays_elsewhere(entry) then
      return (
        "The notes of “%s” play an instrument that is not on this track, so they cannot be "
        .. "bounced. Nothing was changed."
      ):format(Helpers.track_name(entry.track))
    end
  end
end

-- options: the choices, name: of the bounce. Returns true, or false and why; then nothing has
-- changed.
function Bounce.go(options, name)
  local RECORDING = 4 -- a bit of GetPlayState
  Bounce.lost = {}
  if r.GetPlayState() & RECORDING ~= 0 then
    return false, "Not while recording."
  end
  local selection, why = Bounce.look()
  if not selection then
    return false, why .. "."
  end
  local obstacle = find_obstacle(selection)
  if obstacle then
    return false, obstacle
  end
  if not name:find("%S") then
    name = Bounce.name(selection)
  end
  options = Bounce.fit(options, selection)
  Helpers.look_up_sample_rate()

  r.PreventUIRefresh(1)
  if r.GetPlayState() ~= 0 then
    r.OnStopButton()
  end
  local marquee, made = read_marquee(), {}
  local passes, fault, problem = make_files_safely(selection, options, name, made)
  if passes then
    local ok
    ok, problem = change_project(selection, options, passes, marquee)
    fault = not ok and UNABLE or nil
  else
    for _, entry in ipairs(selection.tracks) do
      if entry.cuts then
        entry.cuts:take_back()
      end
    end
  end
  if fault then
    for _, path in ipairs(made) do
      if r.file_exists(path) then
        os.remove(path)
      end
    end
  end
  r.PreventUIRefresh(-1)
  r.UpdateArrange()

  Bounce.raw = problem
  if fault then
    return false, fault .. " Nothing was changed."
  end
  return true
end

return Bounce
