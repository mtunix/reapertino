-- What the New Tracks window does, without the window: the choices with their names, what is
-- remembered of them, and making the tracks.
--
-- The window is reapertino_panel_newtracks.lua. The track itself comes from L.add_track in
-- reapertino_core.lua, the same one as for the commands "New audio track" and so on.
--
-- Instruments can take long to load. So several tracks with an instrument are made one after the
-- other in rounds, with REAPER in between, and the window shows how far it is. This decides how
-- the undo step is made:
-- - REAPER forgets an undo block between two rounds, and an action (Main_OnCommand) in a round
--   would leave a step of its own. So a round only calls functions, and one step with everything
--   is made at the end.
-- - Without instruments, or for one track, everything happens in one undo block.
-- When an instrument cannot be loaded, or the user stops, all tracks go again and there is no step.
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
local Core = dofile(HERE .. "reapertino_core.lua")
local floor, max, min = math.floor, math.max, math.min

local NewTracks = { core = Core, MAX_TRACKS = 255 }

-- where the last choices are kept (ExtState)
local SETTINGS_SECTION, SETTINGS_KEY = "ReaPertino", "new_tracks"
-- what the library remembers about the sound of a track
local SOUND_MARK_KEY = "P_EXT:reapertino_sound"

-- "Track: Vertical scroll selected tracks into view"
local ACTION_SCROLL_TO_SELECTED_TRACKS = 40913

-- added to a channel number: a stereo pair for I_RECINPUT, but a single channel for I_DSTCHAN
local RECORD_INPUT_STEREO = 1024
local HARDWARE_OUTPUT_MONO = 1024
-- the kind of sends that go to outputs of the interface
local SEND_TO_HARDWARE = 1
-- I_FOLDERDEPTH of a track stack
local STACK_START = 1

-- ---------------- The choices ----------------

NewTracks.KINDS = { "inst", "pattern", "audio", "midi" }

-- The choices of somebody who has not chosen yet. Only what differs from them is remembered.
local DEFAULTS = {
  kind = "inst", -- one of NewTracks.KINDS

  -- "" (none), "fx:" and REAPER's name of the plug-in, or "sound:" and the id of a favorite
  inst = "",
  inst_name = "", -- how it is shown
  library = true, -- open the library afterwards

  input = 0, -- first channel from 0, -1: none
  stereo = false,
  input_up = true, -- each track gets the next input
  monitor = false,
  arm = false,
  audio_library = false,

  out = "main", -- "main", "none" or "hw" (an output of the interface: out_ch)
  out_ch = 0,
  out_stereo = true,
  out_up = false,

  dest = -1, -- MIDI output, -1: none
  dest_name = "", -- its number can change
  channel = 0, -- 0: all
  channel_up = true,

  details = true, -- the lower part of the window is open
}

local function encode_text(text)
  return (text:gsub("[%%;=%c]", function(char)
    return ("%%%02X"):format(char:byte())
  end))
end

local function decode_text(text)
  return (text:gsub("%%(%x%x)", function(hex)
    return string.char(tonumber(hex, 16))
  end))
end

local function read_settings()
  local choices = {}
  for key, default in pairs(DEFAULTS) do
    choices[key] = default
  end
  for key, text in r.GetExtState(SETTINGS_SECTION, SETTINGS_KEY):gmatch("([%w_]+)=([^;]*)") do
    local default = DEFAULTS[key]
    if type(default) == "boolean" then
      choices[key] = text == "1"
    elseif type(default) == "number" then
      choices[key] = floor(tonumber(text) or default)
    elseif default then
      choices[key] = decode_text(text)
    end
  end
  return choices
end

local function is_known_kind(kind)
  for _, known in ipairs(NewTracks.KINDS) do
    if kind == known then
      return true
    end
  end
  return false
end

-- how many channels one track takes besides its first one
local function extra_channel(stereo)
  return stereo and 1 or 0
end

local function channels_per_track(stereo)
  return stereo and 2 or 1
end

-- false when the interface has channels, but not this one
local function channel_exists(channel, stereo, channel_count)
  return channel_count == 0 or channel + extra_channel(stereo) < channel_count
end

local function check_input_and_output(choices)
  local input_count, output_count = r.GetNumAudioInputs(), r.GetNumAudioOutputs()
  if choices.stereo and input_count == 1 then
    choices.stereo = false
  end
  if choices.input < -1 or not channel_exists(choices.input, choices.stereo, input_count) then
    choices.input = 0
  end
  if choices.out ~= "none" and choices.out ~= "hw" then
    choices.out = "main"
  end
  if choices.out == "hw" then
    local there = channel_exists(choices.out_ch, choices.out_stereo, output_count)
    if choices.out_ch < 0 or not there then
      choices.out, choices.out_ch = "main", 0
    end
  end
end

-- The MIDI output is found by its name: the numbers change when something is plugged in.
local function check_midi_destination(choices)
  if choices.channel < 0 or choices.channel > 16 then
    choices.channel = 0
  end
  if choices.dest < 0 then
    return
  end
  local wanted_name = choices.dest_name
  choices.dest, choices.dest_name = -1, ""
  for _, output in ipairs(NewTracks.midi_outputs()) do
    local number, name = output[1], output[2]
    if name == wanted_name then
      choices.dest, choices.dest_name = number, name
      break
    end
  end
end

-- The last choices. What is no longer there goes back to the first one.
function NewTracks.read()
  local choices = read_settings()
  if not is_known_kind(choices.kind) then
    choices.kind = DEFAULTS.kind
  end
  local inst = choices.inst
  if inst ~= "" and not inst:find("^fx:.") and not inst:find("^sound:.") then
    choices.inst, choices.inst_name = "", ""
  end
  check_input_and_output(choices)
  check_midi_destination(choices)
  return choices
end

function NewTracks.write(choices)
  local parts = {}
  for key, default in pairs(DEFAULTS) do
    local value = choices[key]
    if value ~= default then
      local text
      if type(value) == "boolean" then
        text = value and "1" or "0"
      else
        text = encode_text(tostring(value))
      end
      parts[#parts + 1] = key .. "=" .. text
    end
  end
  table.sort(parts)
  r.SetExtState(SETTINGS_SECTION, SETTINGS_KEY, table.concat(parts, ";"), true)
end

-- ---------------- Names of inputs and outputs ----------------

-- "Input 3" or "Input 3-4". REAPER counts from 0, people from 1
function NewTracks.channel_name(word, channel, stereo)
  if stereo then
    return ("%s %d-%d"):format(word, channel + 1, channel + 2)
  end
  return word .. " " .. channel + 1
end

-- A list of {channel, name}. get_name is REAPER's function for the name of a channel.
local function list_channels(word, channel_count, get_name, stereo)
  local list = {}
  local step = channels_per_track(stereo)
  for channel = 0, min(channel_count, 256) - step, step do
    local name = NewTracks.channel_name(word, channel, stereo)
    local left = get_name(channel) or ""
    local right = stereo and get_name(channel + 1) or ""
    if left ~= "" then
      name = name .. ": " .. left
      if right ~= "" then
        name = name .. " / " .. right
      end
    end
    list[#list + 1] = { channel, name }
  end
  return list
end

function NewTracks.inputs(stereo)
  return list_channels("Input", r.GetNumAudioInputs(), r.GetInputChannelName, stereo)
end

function NewTracks.outputs(stereo)
  return list_channels("Output", r.GetNumAudioOutputs(), r.GetOutputChannelName, stereo)
end

-- A list of {number, name}: only those that are there now.
function NewTracks.midi_outputs()
  local list = {}
  for i = 0, r.GetNumMIDIOutputs() - 1 do
    local ok, name = r.GetMIDIOutputName(i, "")
    if ok then
      if name == "" then
        name = "MIDI " .. i + 1
      end
      list[#list + 1] = { i, name }
    end
  end
  return list
end

local function name_in(list, number)
  for _, entry in ipairs(list) do
    if entry[1] == number then
      return entry[2]
    end
  end
end

function NewTracks.input_name(choices)
  if choices.input < 0 then
    return "No Input"
  end
  return name_in(NewTracks.inputs(choices.stereo), choices.input)
    or NewTracks.channel_name("Input", choices.input, choices.stereo)
end

-- The new tracks go below this one, the same as for the command New audio track. nil: there is none.
local function track_above()
  local track = r.GetLastTouchedTrack()
  local touched_is_selected = track and r.IsTrackSelected(track)
  if r.CountSelectedTracks(0) > 0 and not touched_is_selected then
    track = r.GetSelectedTrack(0, 0)
  end
  if track and track ~= r.GetMasterTrack(0) then
    return track
  end
  return r.GetTrack(0, r.CountTracks(0) - 1)
end

-- The stack that will hold the new tracks, or nil.
function NewTracks.stack()
  local track = track_above()
  if not track then
    return nil
  end
  if Core.closed_stack(track) then
    -- below all of it, and outside of the stacks that end with it
    local _, stacks_that_end = Core.stack_end(track)
    local stack = r.GetParentTrack(track)
    while stack and stacks_that_end > 0 do
      stack = r.GetParentTrack(stack)
      stacks_that_end = stacks_that_end - 1
    end
    return stack
  end
  if r.GetMediaTrackInfo_Value(track, "I_FOLDERDEPTH") == STACK_START then
    return track
  end
  return r.GetParentTrack(track)
end

function NewTracks.output_name(choices)
  if choices.out == "none" then
    return "No Output"
  end
  if choices.out == "hw" then
    return name_in(NewTracks.outputs(choices.out_stereo), choices.out_ch)
      or NewTracks.channel_name("Output", choices.out_ch, choices.out_stereo)
  end
  local stack = NewTracks.stack()
  if stack then
    local _, name = r.GetTrackName(stack)
    return name .. " (its stack)"
  end
  return "Stereo Out"
end

-- The name of the audio interface, or nil.
function NewTracks.device()
  local ok, name = r.GetAudioDeviceInfo("IDENT_IN", "")
  if not ok or name == "" then
    ok, name = r.GetAudioDeviceInfo("IDENT_OUT", "")
  end
  if ok and name ~= "" then
    return name
  end
  return nil
end

-- How many of so many tracks get an input of their own: the interface may have fewer.
function NewTracks.enough(choices, track_count)
  local input_count = r.GetNumAudioInputs()
  if choices.kind == "audio" and choices.input >= 0 and choices.input_up and input_count > 0 then
    local left = input_count - choices.input
    return min(track_count, left // channels_per_track(choices.stereo))
  end
  return track_count
end

-- ---------------- Settings of a new track ----------------

local function set_value(track, name, value)
  r.SetMediaTrackInfo_Value(track, name, value)
end

-- index: which one of the new tracks, from 0
local function set_audio_input(track, choices, index)
  local input = choices.input
  if input >= 0 then
    if choices.input_up then
      input = input + index * channels_per_track(choices.stereo)
    end
    -- no input is left: none at all, not the same one twice
    if not channel_exists(input, choices.stereo, r.GetNumAudioInputs()) then
      input = -1
    end
  end
  if input < 0 then
    input = -1
  elseif choices.stereo then
    input = input | RECORD_INPUT_STEREO
  end
  set_value(track, "I_RECINPUT", input)
  set_value(track, "I_RECMON", choices.monitor and 1 or 0)
  if choices.arm then
    set_value(track, "I_RECARM", 1)
  end
end

local function set_midi_output(track, choices, index)
  if choices.dest < 0 then
    return
  end
  local channel = choices.channel
  if channel > 0 and choices.channel_up then
    channel = (channel - 1 + index) % 16 + 1
  end
  set_value(track, "I_MIDIHWOUT", choices.dest << 5 | channel)
end

local function set_audio_output(track, choices, index)
  if choices.out == "main" then
    return
  end
  set_value(track, "B_MAINSEND", 0)
  if choices.out ~= "hw" then
    return
  end
  local channel = choices.out_ch
  if choices.out_up then
    channel = channel + index * channels_per_track(choices.out_stereo)
  end
  if not channel_exists(channel, choices.out_stereo, r.GetNumAudioOutputs()) then
    return
  end
  if not choices.out_stereo then
    channel = channel | HARDWARE_OUTPUT_MONO
  end
  local send = r.CreateTrackSend(track, nil)
  r.SetTrackSendInfo_Value(track, SEND_TO_HARDWARE, send, "I_DSTCHAN", channel)
end

local function apply_choices(track, choices, index)
  if choices.kind == "audio" then
    set_audio_input(track, choices, index)
  end
  if choices.kind == "midi" then
    set_midi_output(track, choices, index)
  else
    set_audio_output(track, choices, index)
  end
end

-- ---------------- The instrument as text ----------------

-- The part of a track's state that holds its plug-ins, and the state without that part. nil when
-- there are no plug-ins.
local function split_state(track)
  local _, state = r.GetTrackStateChunk(track, "", false)
  local newline = state:find("\n<FXCHAIN[ \n]")
  if not newline then
    return nil
  end
  -- up to the line with the ">" that closes it
  local line_start, depth = newline + 1, 0
  repeat
    local line_end = state:find("\n", line_start, true) or #state
    local first_char = state:match("^%s*(.)", line_start)
    if first_char == "<" then
      depth = depth + 1
    elseif first_char == ">" then
      depth = depth - 1
    end
    line_start = line_end + 1
  until depth == 0 or line_start > #state
  local plugins = state:sub(newline + 1, line_start - 1)
  local rest = state:sub(1, newline) .. state:sub(line_start)
  return plugins, rest
end

-- Puts the plug-ins of another track on this one. Each of them gets an id of its own.
local function insert_plugins(track, plugins)
  local _, rest = split_state(track)
  if not rest then
    _, rest = r.GetTrackStateChunk(track, "", false)
  end
  plugins = plugins:gsub("FXID {[^}]*}", function()
    return "FXID " .. r.genGuid("")
  end)
  local state = rest:gsub(">%s*$", function()
    return plugins .. ">\n"
  end)
  return r.SetTrackStateChunk(track, state, false) and r.TrackFX_GetCount(track) > 0
end

-- ---------------- The job: tracks that are being made ----------------
-- A job has these fields:
--   choices, count          what was chosen, how many tracks
--   sounds                  reapertino_sounds.lua, for a favorite of the library
--   project                 where the tracks go
--   in_rounds               one track per round, see the top of this file
--   tracks, guids, state    of each track by its number from 1. state: MADE, DELETED or nil
--   done                    how many tracks are made (or were made and deleted by the user)
--   unfinished              the track that is being made right now
--   plugins, sound_mark, sound_name   what the first round has found out about the instrument
--   selection               before the first track: a list of {track, guid}
--   anchor, anchor_guid     the track above the new ones
--   history                 what the undo history looked like after the last round
--   in_history              a step of the user holds some of our tracks
--   waiting                 another project is in front
--   over                    nothing is left to do. Then:
--   fault                     a sentence for the user when something went wrong
--   raw_fault                 what Lua said about it
--   none_left                 the user has deleted all of them
local MADE, DELETED = "made", "deleted"

local PROJECT_CLOSED = "The project was closed, so loading has stopped."

local function is_alive(track, project)
  return track and r.ValidatePtr2(project or 0, track, "MediaTrack*")
end

local function is_project_open(job)
  return r.ValidatePtr(job.project, "ReaProject*")
end

local function is_project_in_front(job)
  return r.EnumProjects(-1) == job.project
end

local function find_track(job, guid)
  for i = 0, r.CountTracks(job.project) - 1 do
    local track = r.GetTrack(job.project, i)
    if r.GetTrackGUID(track) == guid then
      return track
    end
  end
end

local function undo_text(choices, count)
  local text = Core.NEW[choices.kind]
  if choices.kind == "pattern" then
    text = "New pattern track"
  end
  if count > 1 then
    return text .. "s (" .. count .. ")"
  end
  return text
end

-- Does something have to be loaded?
function NewTracks.heavy(choices)
  return (choices.kind == "inst" or choices.kind == "pattern") and choices.inst ~= ""
end

local function could_not_load(choices)
  return choices.inst_name .. " could not be loaded."
end

-- The number of changes and the names of Undo and Redo.
local function read_history(project)
  return {
    changes = r.GetProjectStateChangeCount(project),
    undo = r.Undo_CanUndo2(project) or false,
    redo = r.Undo_CanRedo2(project) or false,
  }
end

-- sounds: reapertino_sounds.lua, for a favorite of the library.
function NewTracks.start(choices, count, sounds)
  count = max(1, min(NewTracks.MAX_TRACKS, floor(count)))
  local job = {
    choices = choices,
    count = count,
    sounds = sounds,
    done = 0,
    tracks = {},
    guids = {},
    state = {},
    project = r.EnumProjects(-1),
    in_rounds = count > 1 and NewTracks.heavy(choices),
  }
  job.history = read_history(job.project)
  return job
end

-- The new tracks that are there, in their order.
local function present_tracks(job)
  local list = {}
  for i = 1, job.count do
    if job.state[i] == MADE and is_alive(job.tracks[i], job.project) then
      list[#list + 1] = job.tracks[i]
    end
  end
  return list
end

local function count_done(job)
  job.done = 0
  for i = 1, job.count do
    if job.state[i] then
      job.done = job.done + 1
    end
  end
end

-- ---------------- Between two rounds ----------------
-- The user and REAPER can do anything between two rounds. Undo and Redo bring back a state from
-- before: the tracks that went with it are made again. What the user deletes stays away. The number
-- of changes and the names of Undo and Redo tell the two apart: a new step always clears Redo.

-- Was another project opened in the place of this one, or the same one again? Nothing else leaves
-- neither Undo nor Redo.
local function is_project_replaced(job, before, now)
  if now.undo or now.redo then
    return false
  end
  local made, gone = 0, 0
  for i = 1, job.count do
    if job.state[i] == MADE then
      made = made + 1
      if not is_alive(job.tracks[i], job.project) then
        gone = gone + 1
      end
    end
  end
  if before.undo or before.redo or made > 0 and gone == made then
    return true
  end
  if made > 0 or not job.selection then
    return false
  end
  local anchor = job.anchor
  if not anchor then
    return r.CountTracks(job.project) > 0
  end
  -- the guid too: REAPER may use the place of a track in the memory again
  return not (is_alive(anchor, job.project) and r.GetTrackGUID(anchor) == job.anchor_guid)
end

-- Finds the tracks again whose pointers are no longer valid.
local function update_tracks(job, changed, by_undo_or_redo)
  for i = 1, job.count do
    local lost = job.state[i] == MADE and not is_alive(job.tracks[i], job.project)
    if lost or changed and job.state[i] == DELETED then
      local track = find_track(job, job.guids[i])
      if track then
        job.tracks[i], job.state[i] = track, MADE
      elseif lost and by_undo_or_redo then
        job.state[i] = nil
      elseif lost then
        job.state[i] = DELETED
      end
    end
  end
end

-- Looks at what has happened since the last round. false: it is another project now.
local function catch_up(job)
  if not is_project_open(job) then
    return false
  end
  local before, now = job.history, read_history(job.project)
  local changed = before.changes ~= now.changes
  if changed and is_project_replaced(job, before, now) then
    return false
  end
  local redone = changed and before.redo and not now.redo and now.undo == before.redo
  local undone = changed and now.redo
  update_tracks(job, changed, undone or redone)

  -- A new step holds our tracks: Undo and Redo can bring them back
  local redone_without_tracks = redone and #present_tracks(job) == 0
  local same_steps = now.undo == before.undo and now.redo == before.redo
  local only_moved_in_history = now.redo and (now.redo == before.undo or same_steps)
  if changed and not redone_without_tracks and not only_moved_in_history then
    job.in_history = true
  end
  job.history = now
  count_done(job)
  return true
end

-- ---------------- Making the tracks ----------------

-- Loads the instrument on a track. true, or false and why.
local function load_instrument(job, track)
  local choices = job.choices
  local sound_id = choices.inst:match("^sound:(.+)$")
  if not sound_id then
    local plugin_name = choices.inst:sub(#"fx:" + 1)
    local position = r.TrackFX_AddByName(track, plugin_name, false, -1)
    if position < 0 or r.TrackFX_GetCount(track) == 0 then
      return false, could_not_load(choices)
    end
    dofile(HERE .. "reapertino_plugins.lua").slots.settle(track)
    return true
  end
  local sound = job.sounds and job.sounds.find(sound_id)
  if not sound then
    return false, choices.inst_name .. " is no longer in the " .. Core.library_name() .. "."
  end
  job.sound_name = sound.name -- like New Track with Patch in the Library
  return job.sounds.load(track, sound)
end

-- The first round loads the instrument on a track that goes again at once, and keeps it as text.
-- REAPER makes a step "Add FX" whenever a plug-in is added, unless it is gone at the end of the
-- block. Text makes none.
local function load_instrument_as_text(job)
  local ok, why
  r.Undo_BeginBlock2(0)
  local position = r.CountTracks(0)
  r.InsertTrackAtIndex(position, true)
  local track = r.GetTrack(0, position)
  local ran, fault = xpcall(function()
    ok, why = load_instrument(job, track)
    if ok then
      job.plugins = split_state(track)
      local _, mark = r.GetSetMediaTrackInfo_String(track, SOUND_MARK_KEY, "", false)
      if mark ~= "" then
        job.sound_mark = mark
      end
    end
  end, debug.traceback)
  r.DeleteTrack(track)
  r.Undo_EndBlock2(0, "", 0)
  if not ran then
    error(fault, 0)
  end
  return ok and job.plugins ~= nil, why or could_not_load(job.choices)
end

-- The track that the next new one goes below. nil or false when there is none, see L.add_track
local function track_before(job, number)
  local above
  for i = 1, number - 1 do
    if job.state[i] == MADE then
      above = job.tracks[i]
    end
  end
  if not above then
    if is_alive(job.anchor) then
      above = job.anchor
    else
      above = job.anchor_guid and find_track(job, job.anchor_guid) or track_above()
    end
  end
  if job.in_rounds and not above then
    return false
  end
  return above
end

-- true, or false and why
local function add_instrument(job, track)
  if job.in_rounds then
    if not insert_plugins(track, job.plugins) then
      return false, could_not_load(job.choices)
    end
    if job.sound_mark then
      r.GetSetMediaTrackInfo_String(track, SOUND_MARK_KEY, job.sound_mark, true)
    end
    return true
  end
  if NewTracks.heavy(job.choices) then
    return load_instrument(job, track)
  end
  return true
end

-- The next track. true, or false and why when its instrument cannot be loaded.
local function add_track(job)
  local number = 1
  while job.state[number] do
    number = number + 1
  end
  local kind = job.choices.kind
  if kind == "pattern" then
    kind = "inst"
  end
  local track = Core.add_track(kind, track_before(job, number))
  job.unfinished = track
  apply_choices(track, job.choices, number - 1)
  -- it is selected while the next ones load: a recording that runs would go on this one too
  if job.in_rounds then
    set_value(track, "I_RECARM", 0)
    set_value(track, "B_AUTO_RECARM", 0)
  end
  -- made again: the same one for Undo and Redo
  if job.guids[number] then
    r.GetSetMediaTrackInfo_String(track, "GUID", job.guids[number], true)
  end
  local ok, why = add_instrument(job, track)
  if not ok then
    return false, why
  end
  if job.sound_name then
    r.GetSetMediaTrackInfo_String(track, "P_NAME", job.sound_name, true)
  end
  job.unfinished = nil
  job.tracks[number], job.guids[number] = track, r.GetTrackGUID(track)
  job.state[number] = MADE
  count_done(job)
  return true
end

local function select_first_new_track(job)
  r.SetOnlyTrackSelected(present_tracks(job)[1])
  r.TrackList_AdjustWindows(false)
end

-- The first round has disarmed the tracks. Now they are as L.add_track makes them, the first one is
-- the selected one.
local function arm_tracks(job)
  if not job.in_rounds then
    return
  end
  for i, track in ipairs(present_tracks(job)) do
    set_value(track, "I_RECARM", i == 1 and 1 or 0)
    set_value(track, "B_AUTO_RECARM", 1)
  end
end

-- All of them in view when there is room, the first one always.
local function scroll_into_view(job)
  local tracks = present_tracks(job)
  r.SetOnlyTrackSelected(tracks[#tracks])
  r.Main_OnCommand(ACTION_SCROLL_TO_SELECTED_TRACKS, 0)
  r.SetOnlyTrackSelected(tracks[1])
  r.Main_OnCommand(ACTION_SCROLL_TO_SELECTED_TRACKS, 0)
end

-- ---------------- Taking them back ----------------

local function delete_track(job, track)
  if not is_alive(track, job.project) then
    return
  end
  local depth = r.GetMediaTrackInfo_Value(track, "I_FOLDERDEPTH")
  local number = floor(r.GetMediaTrackInfo_Value(track, "IP_TRACKNUMBER"))
  local above = r.GetTrack(job.project, number - 2)
  r.DeleteTrack(track)
  -- it was the last one of a stack: the end of the stack goes back to the track above
  if depth < 0 and above then
    set_value(above, "I_FOLDERDEPTH", depth)
  end
end

-- Does the project file on the disk hold our tracks?
local function is_saved_with_tracks(job)
  local i, project, path = 0, nil, nil
  repeat
    project, path = r.EnumProjects(i)
    i = i + 1
  until not project or project == job.project
  if not project or path == "" or not next(job.guids) then
    return false
  end
  local file = io.open(path, "rb")
  if not file then
    return false
  end
  local text = file:read("a")
  file:close()
  for _, guid in pairs(job.guids) do
    if text:find(guid, 1, true) then
      return true
    end
  end
  return false
end

local function restore_selection(job)
  for i = 0, r.CountTracks(job.project) - 1 do
    r.SetTrackSelected(r.GetTrack(job.project, i), false)
  end
  for _, selected in ipairs(job.selection or {}) do
    local track, guid = selected[1], selected[2]
    if not is_alive(track, job.project) then
      track = find_track(job, guid)
    end
    if track then
      r.SetTrackSelected(track, true)
    end
  end
end

-- Everything as it was before. The project may be behind another tab by now.
local function remove_everything(job)
  delete_track(job, job.unfinished)
  local tracks = present_tracks(job)
  for i = #tracks, 1, -1 do
    delete_track(job, tracks[i])
  end
  job.state = {}
  restore_selection(job)
  if r.IsProjectDirty(job.project) == 0 and is_saved_with_tracks(job) then
    r.MarkProjectDirty(job.project)
  end
  if is_project_in_front(job) then
    r.TrackList_AdjustWindows(false)
  end
end

local function without_redrawing(action)
  r.PreventUIRefresh(1)
  local ok, result, why = xpcall(action, debug.traceback)
  r.PreventUIRefresh(-1)
  if not ok then
    error(result, 0)
  end
  return result, why
end

-- Something went wrong inside: the user gets a sentence, raw_fault is for us.
local function unexpected_fault(job, raw_fault)
  job.raw_fault = raw_fault
  return "The tracks could not be made."
end

-- The tracks that are ready stay, as an undo step of their own.
local function keep_ready_tracks(job, why)
  without_redrawing(function()
    delete_track(job, job.unfinished)
  end)
  local tracks = present_tracks(job)
  for i = 0, r.CountTracks(job.project) - 1 do
    local track = r.GetTrack(job.project, i)
    r.SetTrackSelected(track, track == tracks[1])
  end
  arm_tracks(job)
  local step = "ReaPertino: " .. undo_text(job.choices, #tracks)
  r.Undo_OnStateChangeEx2(job.project, step, -1, -1)

  local what_stays = " The track that is ready stays."
  if #tracks > 1 then
    what_stays = " The " .. #tracks .. " tracks that are ready stay."
  end
  job.fault = (why or "The project was changed while the instruments were loading.") .. what_stays
end

-- Ends before all tracks are made. Tracks that a step of the user holds already would come back
-- with Undo or Redo: then the ready ones stay.
local function give_up(job, why)
  job.over = true
  if not catch_up(job) then
    job.fault = PROJECT_CLOSED
    return
  end
  -- Undo has just taken all of them, Redo would bring them back: one is made again
  local all_undone = job.in_history and #present_tracks(job) == 0 and next(job.guids)
  if all_undone and job.plugins and not why and is_project_in_front(job) then
    pcall(without_redrawing, function()
      return add_track(job)
    end)
  end
  if job.in_history and #present_tracks(job) > 0 then
    keep_ready_tracks(job, why)
    return
  end
  without_redrawing(function()
    remove_everything(job)
  end)
  if why then
    job.fault = why .. " Nothing was created."
  end
end

-- ---------------- Rounds ----------------

local function remember_selection(job)
  job.anchor = track_above()
  job.anchor_guid = job.anchor and r.GetTrackGUID(job.anchor)
  job.selection = {}
  for i = 0, r.CountSelectedTracks(0) - 1 do
    local track = r.GetSelectedTrack(0, i)
    job.selection[i + 1] = { track, r.GetTrackGUID(track) }
  end
end

-- true, or false and why
local function add_all_tracks(job)
  repeat
    local ok, why = add_track(job)
    if not ok then
      return false, why
    end
  until job.done >= job.count
  select_first_new_track(job)
  return true
end

-- The usual case: all tracks in one undo block.
local function make_at_once(job)
  local made, why
  local block_ok = pcall(Core.edit, undo_text(job.choices, job.count), function()
    local ran
    ran, made, why = pcall(add_all_tracks, job)
    if not ran then
      made, why = false, unexpected_fault(job, made)
    end
    if not made then
      remove_everything(job)
      return false
    end
  end)
  job.over = true
  if not (block_ok and made) then
    job.fault = (why or unexpected_fault(job)) .. " Nothing was created."
    return
  end
  scroll_into_view(job)
end

-- What one round does: the instrument, or one track. true, or false and why.
local function do_round(job)
  if not job.plugins then
    return load_instrument_as_text(job)
  end
  if job.done < job.count then
    local ok, why = add_track(job)
    if not ok then
      return false, why
    end
  end
  if job.done >= job.count and #present_tracks(job) > 0 then
    job.over = true
    select_first_new_track(job)
  end
  return true
end

-- true: goes on
local function make_next(job)
  local ran, ok, why = pcall(without_redrawing, function()
    return do_round(job)
  end)
  if not ran then
    ok, why = false, unexpected_fault(job, ok)
  end
  if not ok then
    give_up(job, why)
    return false
  end
  if job.over then
    scroll_into_view(job)
    arm_tracks(job)
    local step = "ReaPertino: " .. undo_text(job.choices, #present_tracks(job))
    r.Undo_OnStateChangeEx2(0, step, -1, -1)
    return false
  end
  job.history = read_history(job.project)
  if job.done < job.count then
    return true
  end
  job.over, job.none_left = true, true
  return false
end

-- One round. true: goes on. After it returned false, job.fault says what went wrong, or the tracks
-- are there.
function NewTracks.step(job)
  if job.over then
    return false
  end
  if not is_project_open(job) then
    job.over, job.fault = true, PROJECT_CLOSED
    return false
  end
  -- until its project is in front again
  job.waiting = not is_project_in_front(job) or nil
  if job.waiting then
    return true
  end
  if not catch_up(job) then
    job.over, job.fault = true, PROJECT_CLOSED
    return false
  end
  if not job.selection then
    remember_selection(job)
  end
  if job.in_rounds then
    return make_next(job)
  end
  make_at_once(job)
  return false
end

function NewTracks.stop(job)
  if not job.over then
    give_up(job)
  end
end

-- ---------------- Afterwards ----------------

-- Opens what the settings want to be open.
function NewTracks.after(choices)
  local plays_instrument = choices.kind == "inst" or choices.kind == "pattern"
  if choices.kind == "audio" and choices.audio_library then
    Core.open_library("fx")
  elseif plays_instrument and choices.library then
    Core.open_library()
  end
  -- the step sequencer goes to the selected track. When it is open already it only gets the wish
  if choices.kind == "pattern" then
    r.SetExtState("ReaPertinoLive", "StepsNew", "1", false)
    local id = r.NamedCommandLookup("_RSREAPERTINO_STEPS")
    if id ~= 0 and r.GetToggleCommandState(id) ~= 1 then
      r.Main_OnCommand(id, 0)
    end
  end
end

return NewTracks
