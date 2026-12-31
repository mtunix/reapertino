-- Bounce Regions in Place: makes the sound of some regions and nothing else, as an audio file.
-- Used by reapertino_bounce.lua, which hands over its helpers.
--
-- Every track with selected regions gets a send, behind its fader or before it, to a track that
-- exists for this moment only, and REAPER renders that one as a stem. So the output with its volume
-- and effects is not in the file, nor are the stacks around the track: the new track goes through
-- them again. All that has to be different while REAPER renders is written down in a journal and
-- taken back from it, also after an error.
--
-- Not to be used here: RENDER_STATS. To read it opens a window when the statistics are switched
-- off. And RENDER_SETTINGS = 2 renders the output as well, stems alone are 3.
local Helpers, Files, Journal = ...
local r = reaper
local live_loops =
  dofile(debug.getinfo(1, "S").source:match("^@(.*[/\\])") .. "reapertino_live_link.lua")
local floor, max, min = math.floor, math.max, math.min
local track_value, item_value, send_value =
  Helpers.track_value, Helpers.item_value, Helpers.send_value
local TO_TRACK, FROM_TRACK = Helpers.TO_TRACK, Helpers.FROM_TRACK
local TINY = Helpers.TINY

local Render = {}

-- Seconds behind the end for reverb and echoes: usually 5 are enough. When the last 2 of them are
-- not silent, once more with 30.
local TAILS, SILENT_REST = { 5, 30 }, 2

-- "File: Render project, using the most recent render settings, auto-close render dialog"
local ACTION_RENDER = 42230

local STOPPED = "The bounce was stopped."
local WRONG_LENGTH = "The file has another length than the regions."

-- ---------------- Settings of REAPER for the render ----------------

-- What counts for each choice "normalize"; bits of RENDER_NORMALIZE
local NORMALIZE_ON, BY_PEAK, ONLY_WHEN_TOO_LOUD = 1, 4, 256
local NORMALIZE = {
  off = 0,
  over = NORMALIZE_ON | BY_PEAK | ONLY_WHEN_TOO_LOUD,
  on = NORMALIZE_ON | BY_PEAK,
}
-- RENDER_SETTINGS: only the stems of the selected tracks. The other bit is left as the user has it:
-- time for plug-ins to load their samples.
local STEMS_ONLY, WAIT_FOR_SAMPLES = 3, 16 << 16
-- RENDER_BOUNDSFLAG and RENDER_TAILFLAG
local BOUNDS_TIME_SELECTION, TAIL_FOR_TIME_SELECTION = 2, 4
-- WAV with 24 bits, as Logic
local WAV_24_BIT = "ZXZhdxgAAQ=="

local function set_time_selection(journal, start, stop)
  local function selection(is_loop)
    return r.GetSet_LoopTimeRange2(0, false, is_loop, 0, 0, false)
  end
  local function set_selection(is_loop, from, to)
    r.GetSet_LoopTimeRange2(0, true, is_loop, from, to, false)
  end
  local old_start, old_stop = selection(false)
  local loop_start, loop_stop = selection(true)
  journal:add(function()
    set_selection(false, old_start, old_stop)
    set_selection(true, loop_start, loop_stop)
  end)
  set_selection(false, start, stop)
end

local function set_render_options(journal, folder, normalize)
  local old_settings = floor(r.GetSetProjectInfo(0, "RENDER_SETTINGS", 0, false))
  for name, value in pairs({
    -- not 0, "as the project": when the project has no rate of its own that is 44100, also when the
    -- audio device runs at 48000
    RENDER_SRATE = Helpers.sample_rate(),
    RENDER_CHANNELS = 2,
    RENDER_ADDTOPROJ = 0,
    RENDER_BOUNDSFLAG = BOUNDS_TIME_SELECTION,
    RENDER_DITHER = 0,
    RENDER_NORMALIZE_TARGET = 1,
    RENDER_NORMALIZE = NORMALIZE[normalize],
    RENDER_SETTINGS = STEMS_ONLY | old_settings & WAIT_FOR_SAMPLES,
  }) do
    journal:set_project(name, value)
  end
  journal:set_project_text("RENDER_FILE", folder)
  journal:set_project_text("RENDER_FORMAT", WAV_24_BIT)
  journal:set_project_text("RENDER_FORMAT2", "")
end

-- ---------------- One file ----------------

-- Lets REAPER render "name".wav.
local function run_render(folder, name)
  -- preferences of REAPER: a copy of the project and a report beside each file
  local extra_files = {}
  for _, ending in ipairs({ ".wav.RPP", ".render_stats.html" }) do
    local path = Files.path(folder, name .. ending)
    if not r.file_exists(path) then
      extra_files[#extra_files + 1] = path
    end
  end
  live_loops.without_cells(function()
    r.Main_OnCommand(ACTION_RENDER, 0)
  end)
  for _, path in ipairs(extra_files) do
    if r.file_exists(path) then
      os.remove(path)
    end
  end
end

-- Returns the length of a file and where its sound ends, or nil and why it cannot be used.
local function examine(path, expected_length)
  local LENGTH_TOLERANCE = 0.001
  if not r.file_exists(path) then
    return nil, STOPPED
  end
  local source = r.PCM_Source_CreateFromFile(path)
  local length = source and r.GetMediaSourceLength(source) or 0
  local is_whole = math.abs(length - expected_length) < LENGTH_TOLERANCE
  local sound_end = is_whole and Files.sound_end(source, length) or 0
  if source then
    r.PCM_Source_Destroy(source)
  end
  if not is_whole then
    return nil, length < expected_length and STOPPED or WRONG_LENGTH
  end
  return length, sound_end
end

-- Cuts the silence at the end off and gives the file its final name. Returns its path.
local function finish_file(path, final_path, length, wanted_length)
  if wanted_length < length and Files.shorten(path, final_path, wanted_length) then
    os.remove(path)
    return final_path
  end
  return os.rename(path, final_path) and final_path or path
end

-- Renders the time selection and tail seconds more into the file "name".wav. Returns its path, its
-- length and where its sound ends, or nil and why.
local function render_once(journal, folder, name, length, tail, made)
  local path = Files.path(folder, name .. ".wav")
  journal:set_project("RENDER_TAILFLAG", tail > 0 and TAIL_FOR_TIME_SELECTION or 0)
  journal:set_project("RENDER_TAILMS", tail * 1000)
  journal:set_project_text("RENDER_PATTERN", name)
  made[#made + 1] = path
  run_render(folder, name)
  local file_length, sound_end = examine(path, length + tail)
  if not file_length then
    local why = sound_end
    return nil, why
  end
  return path, file_length, sound_end
end

-- Renders until the echoes are silent, and cuts the silence off. Returns what render_file returns,
-- without the field front.
local function render_with_tail(journal, folder, name, length, made)
  -- seconds: what is kept behind the last sound, and what is no tail yet
  local MARGIN, SHORTEST_TAIL = 0.05, 0.001
  for i, tail in ipairs(TAILS) do
    local long_name = Files.unused_name(folder, name .. " with tail")
    local path, file_length, sound_end = render_once(journal, folder, long_name, length, tail, made)
    if not path then
      local why = file_length
      return nil, why
    end
    if i == #TAILS or sound_end < file_length - SILENT_REST then
      local wanted_length = max(length, min(file_length, sound_end + MARGIN))
      -- only now: while REAPER was rendering, another program may have written a file of this name
      local final_path = Files.path(folder, Files.unused_name(folder, name) .. ".wav")
      made[#made + 1] = final_path
      return {
        path = finish_file(path, final_path, file_length, wanted_length),
        length = wanted_length,
        has_sound = sound_end > 0,
        has_tail = sound_end > length + SHORTEST_TAIL,
      }
    end
    os.remove(path)
  end
end

-- Renders one file from start to stop (seconds). The paths of all files that may be left behind
-- come into the list made. Returns nil and why, or
--   path
--   length       what has sound
--   front        0 or less: the time from the first sample of the file back to start
--   has_sound
--   has_tail     there is sound behind stop
local function render_file(journal, folder, name, start, stop, options, made)
  -- The bounds of a render are cut to whole milliseconds, those of the time selection are exact. A
  -- region that begins between two samples is heard from the second one on: there the file begins.
  local rate = Helpers.sample_rate()
  local function next_sample(time)
    return math.ceil(time * rate - 1e-3) / rate
  end
  local first_sample, last_sample = next_sample(start), next_sample(stop)
  local length = last_sample - first_sample
  set_time_selection(journal, first_sample, last_sample)
  set_render_options(journal, folder, options.normalize)

  local file, why
  if options.tail then
    file, why = render_with_tail(journal, folder, name, length, made)
  else
    local NO_TAIL = 0
    local unused_name = Files.unused_name(folder, name)
    local path, file_length, sound_end =
      render_once(journal, folder, unused_name, length, NO_TAIL, made)
    if path then
      file = { path = path, length = length, has_sound = sound_end > 0 }
    else
      why = file_length
    end
  end
  if file then
    file.front = min(0, start - first_sample)
  end
  return file, why
end

-- ---------------- The tracks while REAPER renders ----------------

-- Bypasses the effects of a track. The instrument and what stands before it stay.
local function bypass_effects(journal, track)
  for fx = Helpers.instrument_index(track) + 1, r.TrackFX_GetCount(track) - 1 do
    local bypass = r.TrackFX_GetParamFromIdent(track, fx, ":bypass")
    -- automation would switch it on again
    local envelope = bypass >= 0 and r.GetFXEnvelope(track, fx, bypass, false)
    if envelope and Helpers.is_envelope_active(envelope) then
      r.GetSetEnvelopeInfo_String(envelope, "ACTIVE", "0", true)
      journal:add(function()
        r.GetSetEnvelopeInfo_String(envelope, "ACTIVE", "1", true)
      end)
    end
    -- not TrackFX_SetEnabled: that is a step of its own in the history, with the regions as they
    -- are now
    if r.TrackFX_GetEnabled(track, fx) then
      assert(bypass >= 0)
      r.TrackFX_SetParam(track, fx, bypass, 1)
      journal:add(function()
        r.TrackFX_SetParam(track, fx, bypass, 0)
      end)
    end
  end
end

-- What is heard in the file. Each is a table with tracks or regions as keys:
--   has_regions    the tracks with the regions
--   is_heard       those and the tracks with the further outputs of their instruments
--   is_playing     the regions
--   only_outputs   tracks whose instrument is heard through its output tracks only
local function what_is_heard(pass, options)
  local heard = { has_regions = {}, is_heard = {}, is_playing = {}, only_outputs = {} }
  for _, entry in ipairs(pass.tracks) do
    heard.has_regions[entry.track] = true
    heard.is_heard[entry.track] = true
    for _, piece in ipairs(entry.pieces) do
      heard.is_playing[piece.item] = true
    end
  end
  if options.outs then
    for _, entry in ipairs(pass.tracks) do
      local tracks, are_all_outside = Helpers.output_tracks(entry.track)
      heard.only_outputs[entry.track] = are_all_outside or nil
      for _, track in ipairs(tracks) do
        heard.is_heard[track] = true
      end
    end
  end
  return heard
end

-- Mutes the other regions on a track, as far as they would sound in the file.
local function mute_other_regions(journal, track, pass, is_playing)
  local longest_tail = TAILS[#TAILS]
  for i = 0, r.CountTrackMediaItems(track) - 1 do
    local item = r.GetTrackMediaItem(track, i)
    local start = item_value(item, "D_POSITION")
    local stop = start + item_value(item, "D_LENGTH")
    if not is_playing[item] and start < pass.stop + longest_tail and stop > pass.start then
      journal:mute_region(item)
    end
  end
end

-- What other tracks send here is not ours. A side chain stays (channel 3 and up): the compressor
-- hears the same as before.
local function mute_sends_from_others(journal, track, heard, with_outputs)
  for i = 0, r.GetTrackNumSends(track, FROM_TRACK) - 1 do
    local source = send_value(track, FROM_TRACK, i, "P_SRCTRACK")
    local channel = send_value(track, FROM_TRACK, i, "I_SRCCHAN")
    local target_channel = send_value(track, FROM_TRACK, i, "I_DSTCHAN")
    local is_ours = with_outputs
      and heard.has_regions[source]
      and (heard.only_outputs[source] or Helpers.is_further_channel(channel))
    local is_side_chain = channel >= 0 and Helpers.is_further_channel(target_channel)
    if not is_ours and not is_side_chain then
      journal:set_send(track, FROM_TRACK, i, "B_MUTE", 1)
    end
  end
end

-- A track that is rendered and goes nowhere. It stands on top: at the end it would be inside a
-- stack that nobody has closed.
local function add_render_track(journal, all_tracks)
  local master = r.GetMasterTrack(0)
  local was_selected = {}
  for i, track in ipairs(all_tracks) do
    was_selected[i] = r.IsTrackSelected(track)
  end
  local was_master_selected = r.IsTrackSelected(master)
  journal:add(function()
    for i, track in ipairs(all_tracks) do
      r.SetTrackSelected(track, was_selected[i])
    end
    r.SetTrackSelected(r.GetMasterTrack(0), was_master_selected)
  end)
  r.InsertTrackAtIndex(0, false)
  local render_track = r.GetTrack(0, 0)
  journal:add(function()
    r.DeleteTrack(render_track)
  end)
  r.SetMediaTrackInfo_Value(render_track, "B_MAINSEND", 0)
  -- without the pan law of the project: it is in the signal already, and the new track has one
  r.SetMediaTrackInfo_Value(render_track, "D_PANLAW", 1)
  return render_track
end

local function send_to_render_track(track, render_track, is_before_fader)
  local BEHIND_FADER, BEFORE_FADER, NO_MIDI, LIKE_TRACK = 0, 3, 31, -1
  local i = r.CreateTrackSend(track, render_track)
  assert(i >= 0)
  for name, value in pairs({
    I_SENDMODE = is_before_fader and BEFORE_FADER or BEHIND_FADER,
    D_VOL = 1,
    D_PAN = 0,
    D_PANLAW = 1,
    B_MUTE = 0,
    B_PHASE = 0,
    B_MONO = 0,
    I_SRCCHAN = 0,
    I_DSTCHAN = 0,
    I_MIDIFLAGS = NO_MIDI,
    I_AUTOMODE = LIKE_TRACK,
  }) do
    r.SetTrackSendInfo_Value(track, TO_TRACK, i, name, value)
  end
end

-- Everything but the regions of this pass falls silent on the way to our track.
local function isolate(journal, pass, options)
  local THIRD_CHANNEL = 2
  local IGNORE_DELAY = 1
  local all_tracks = Helpers.all_tracks()
  local heard = what_is_heard(pass, options)
  if options.bypass then
    for _, entry in ipairs(pass.tracks) do
      bypass_effects(journal, entry.track)
    end
  end
  for _, track in ipairs(all_tracks) do
    journal:set_track(track, "I_SOLO", 0)
    -- a stack with regions of its own: without what is in it
    local stack = r.GetParentTrack(track)
    if stack and heard.is_heard[stack] then
      if track_value(track, "C_MAINSEND_OFFS") < THIRD_CHANNEL then
        journal:set_track(track, "B_MAINSEND", 0)
      end
    end
  end
  for track in pairs(heard.has_regions) do
    if pass.keeps_delay then
      -- the new track gets it
      local flags = floor(track_value(track, "I_PLAY_OFFSET_FLAG"))
      journal:set_track(track, "I_PLAY_OFFSET_FLAG", flags | IGNORE_DELAY)
    end
    local muted_track = track
    while muted_track do
      journal:set_track(muted_track, "B_MUTE", 0)
      muted_track = r.GetParentTrack(muted_track)
    end
  end
  for track in pairs(heard.is_heard) do
    mute_other_regions(journal, track, pass, heard.is_playing)
    mute_sends_from_others(journal, track, heard, options.outs)
  end

  local render_track = add_render_track(journal, all_tracks)
  for track in pairs(heard.is_heard) do
    if not heard.only_outputs[track] then
      local is_before_fader = heard.has_regions[track] and not options.automation
      send_to_render_track(track, render_track, is_before_fader)
    end
  end
  r.SetTrackSelected(r.GetMasterTrack(0), false)
  r.SetOnlyTrackSelected(render_track)
end

-- Renders the regions of one pass, see passes in reapertino_bounce.lua. Returns what render_file
-- returns. The project is as before, also after an error.
function Render.run(pass, options, folder, made)
  local journal = Journal.new()
  local ok, file, why = xpcall(function()
    isolate(journal, pass, options)
    local name = Files.legal_name(pass.name)
    return render_file(journal, folder, name, pass.start, pass.stop, options, made)
  end, debug.traceback)
  journal:take_back()
  if not ok then
    error(file, 0)
  end
  return file, why
end

-- ---------------- The regions at the edges of a marquee ----------------

-- Pieces of the same region: a list of {item, pieces}.
local function group_by_region(pieces)
  local groups, group_of = {}, {}
  for _, piece in ipairs(pieces) do
    local group = group_of[piece.item]
    if not group then
      group = { item = piece.item, pieces = {} }
      group_of[piece.item] = group
      groups[#groups + 1] = group
    end
    group.pieces[#group.pieces + 1] = piece
  end
  return groups
end

-- Does the sound of a take begin anew behind a cut, not with the next sample? What stretches or shifts
-- it, and its plug-ins, know nothing about the piece in front.
local function does_take_begin_anew(take)
  if not take or r.TakeIsMIDI(take) then
    return false
  end
  local pitch = r.GetTakeEnvelopeByName(take, "Pitch")
  return r.TakeFX_GetCount(take) > 0
    or r.GetTakeNumStretchMarkers(take) > 0
    or r.GetMediaItemTakeInfo_Value(take, "D_PITCH") ~= 0
    or r.GetMediaItemTakeInfo_Value(take, "D_PLAYRATE") ~= 1
    or pitch ~= nil and Helpers.is_envelope_active(pitch)
end

-- The same for a region: of its takes only the active one is heard, or all of them.
local function begins_anew(item)
  if item_value(item, "B_ALLTAKESPLAY") == 0 then
    return does_take_begin_anew(r.GetActiveTake(item))
  end
  for i = 0, r.CountTakes(item) - 1 do
    if does_take_begin_anew(r.GetTake(item, i)) then
      return true
    end
  end
  return false
end

local function cut_region(journal, track, item, pieces)
  local _, old_text = r.GetItemStateChunk(item, "", false)
  local was_selected = r.IsMediaItemSelected(item)
  -- what is cut off, and the part that is still to be cut
  local new_items, rest = {}, item
  -- seconds
  local SHORT_FADE = 0.005
  -- without fades the bounce goes on with the next sample, but two waves that do not fit would click
  local fade = begins_anew(item) and SHORT_FADE or 0

  -- Returns the part behind the cut.
  local function split_rest(time)
    local right = assert(r.SplitMediaItem(rest, time), "split")
    -- a preference of REAPER lets the halves overlap
    r.SetMediaItemInfo_Value(rest, "D_LENGTH", time - item_value(rest, "D_POSITION"))
    if #new_items == 0 then
      -- the way back is the text of the region from before
      journal:add(function()
        for _, new_item in ipairs(new_items) do
          r.DeleteTrackMediaItem(track, new_item)
        end
        r.SetItemStateChunk(item, old_text, false)
        r.SetMediaItemSelected(item, was_selected)
      end)
    end
    r.SetMediaItemInfo_Value(rest, "D_FADEOUTLEN", fade)
    r.SetMediaItemInfo_Value(rest, "D_FADEOUTLEN_AUTO", 0)
    r.SetMediaItemInfo_Value(right, "D_FADEINLEN", fade)
    r.SetMediaItemInfo_Value(right, "D_FADEINLEN_AUTO", 0)
    new_items[#new_items + 1] = right
    return right
  end

  for _, piece in ipairs(pieces) do
    local rest_start = item_value(rest, "D_POSITION")
    if piece.start > rest_start + TINY then
      rest = split_rest(piece.start)
    end
    piece.item = rest
    local rest_stop = item_value(rest, "D_POSITION") + item_value(rest, "D_LENGTH")
    if piece.stop < rest_stop - TINY then
      rest = split_rest(piece.stop)
    end
  end
end

-- Cuts the regions of a track at the edges of a marquee before REAPER renders: what lies beside it
-- must not sound in the tail. entry.cuts is a journal that takes it back.
function Render.cut_regions(entry)
  entry.cuts = Journal.new()
  for _, group in ipairs(group_by_region(entry.pieces)) do
    cut_region(entry.cuts, entry.track, group.item, group.pieces)
  end
end

return Render
