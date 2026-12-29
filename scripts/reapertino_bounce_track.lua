-- Bounce Regions in Place: the new track that plays the file, and the new regions.
-- Used by reapertino_bounce.lua, which hands over its helpers.
local core, Helpers = ...
local r = reaper
local floor, max, min = math.floor, math.max, math.min
local track_value, send_value = Helpers.track_value, Helpers.send_value
local TO_TRACK, TO_HARDWARE = Helpers.TO_TRACK, Helpers.TO_HARDWARE

local Tracks = {}

-- ---------------- Where it stands ----------------

local function is_inside(track, stack)
  local parent = r.GetParentTrack(track)
  while parent do
    if parent == stack then
      return true
    end
    parent = r.GetParentTrack(parent)
  end
  return false
end

local function are_all_inside(entries, stack)
  for _, entry in ipairs(entries) do
    if not is_inside(entry.track, stack) then
      return false
    end
  end
  return true
end

-- Makes a track below the last one of these, in the same stack, so that it is heard the same way.
-- Below all of it when that one is a stack itself; with tracks out of several stacks: below those.
function Tracks.insert(entries)
  local above = entries[#entries].track
  while r.GetParentTrack(above) do
    local stack = r.GetParentTrack(above)
    if are_all_inside(entries, stack) then
      break
    end
    above = stack
  end

  -- how many stacks end with the track above
  local closed_stacks = max(0, -track_value(above, "I_FOLDERDEPTH"))
  local is_stack = track_value(above, "I_FOLDERDEPTH") == 1
  if is_stack then
    above, closed_stacks = core.stack_end(above)
  end
  local index = floor(track_value(above, "IP_TRACKNUMBER"))
  r.InsertTrackAtIndex(index, false)
  local track = r.GetTrack(0, index)
  if closed_stacks > 0 then
    -- it is the last one of the stacks around it now
    local depth = track_value(above, "I_FOLDERDEPTH") + closed_stacks
    r.SetMediaTrackInfo_Value(above, "I_FOLDERDEPTH", depth)
    r.SetMediaTrackInfo_Value(track, "I_FOLDERDEPTH", -closed_stacks)
  end
  local IS_INSTRUMENT = false
  core.dress_track(track, IS_INSTRUMENT)
  return track
end

-- ---------------- Output and sends ----------------

-- What makes two sends alike, and what a new one takes over.
local SEND_VALUES = {
  "D_VOL",
  "D_PAN",
  "D_PANLAW",
  "B_MUTE",
  "B_PHASE",
  "B_MONO",
  "I_SENDMODE",
  "I_AUTOMODE",
  "I_SRCCHAN",
  "I_DSTCHAN",
}
local SEND_ENVELOPES = { "<VOLENV", "<PANENV", "<MUTEENV" }

-- The automation of a send as text, "" when there is none; and the envelope.
local function send_envelope(track, category, i, name)
  local envelope = send_value(track, category, i, "P_ENV:" .. name)
  if type(envelope) ~= "userdata" then
    return ""
  end
  if not Helpers.is_envelope_active(envelope) then
    return "", envelope
  end
  local _, text = r.GetEnvelopeStateChunk(envelope, "", false)
  return Helpers.without_ids(text), envelope
end

-- a, b: {track, category, i}
local function are_sends_alike(a, b)
  for _, name in ipairs(SEND_VALUES) do
    local value_a = send_value(a.track, a.category, a.i, name)
    local value_b = send_value(b.track, b.category, b.i, name)
    if not Helpers.is_near(value_a, value_b) then
      return false
    end
  end
  for _, name in ipairs(SEND_ENVELOPES) do
    local text_a = send_envelope(a.track, a.category, a.i, name)
    local text_b = send_envelope(b.track, b.category, b.i, name)
    if text_a ~= text_b then
      return false
    end
  end
  return true
end

-- Does the track have a send like this one, to the same track?
local function has_send_like(track, send)
  local category = send.category
  for i = 0, r.GetTrackNumSends(track, category) - 1 do
    local has_same_target = category == TO_HARDWARE
      or send_value(track, category, i, "P_DESTTRACK") == send.target
    if has_same_target and are_sends_alike(send, { track = track, category = category, i = i }) then
      return true
    end
  end
  return false
end

-- The sends that all tracks have in the same way: {track, category, i, target} on the first one.
-- Without those of channels that are not in the file, and without the output tracks.
local function shared_sends(entries, output_tracks)
  local first_track, sends = entries[1].track, {}
  for _, category in ipairs({ TO_TRACK, TO_HARDWARE }) do
    for i = 0, r.GetTrackNumSends(first_track, category) - 1 do
      local send = { track = first_track, category = category, i = i }
      if category == TO_TRACK then
        send.target = send_value(first_track, category, i, "P_DESTTRACK")
      end
      local channel = floor(send_value(first_track, category, i, "I_SRCCHAN"))
      local is_shared = channel >= 0
        and not Helpers.is_further_channel(channel)
        and not Helpers.contains(output_tracks, send.target)
      for k = 2, #entries do
        is_shared = is_shared and has_send_like(entries[k].track, send)
      end
      if is_shared then
        sends[#sends + 1] = send
      end
    end
  end
  return sends
end

-- fader: the volume that is in the file already, or nil
local function copy_send(track, send, fader)
  local ALL_MIDI_OFF = 31
  local category = send.category
  local i = r.CreateTrackSend(track, send.target)
  for _, name in ipairs(SEND_VALUES) do
    local value = send_value(send.track, category, send.i, name)
    r.SetTrackSendInfo_Value(track, category, i, name, value)
  end
  if category == TO_TRACK then
    r.SetTrackSendInfo_Value(track, category, i, "I_MIDIFLAGS", ALL_MIDI_OFF)
  end
  for _, name in ipairs(SEND_ENVELOPES) do
    local text = send_envelope(send.track, category, send.i, name)
    if text ~= "" then
      local _, envelope = send_envelope(track, category, i, name)
      if envelope then
        r.SetEnvelopeStateChunk(envelope, text, false)
      end
    end
  end
  local is_before_fader = send_value(send.track, category, send.i, "I_SENDMODE") > 0
  if fader and is_before_fader and fader > 1e-4 then
    local volume = send_value(send.track, category, send.i, "D_VOL")
    r.SetTrackSendInfo_Value(track, category, i, "D_VOL", volume / fader)
  end
end

-- The names of the tracks that got a send which the new track cannot have: a reverb of only one of
-- the tracks, one behind a further output of the instrument, a send of channels that are not in
-- the file. is_reached: the tracks that the new track sends to.
local function lost_targets(entries, with_outputs, is_reached)
  local sources, is_source, names = {}, {}, {}
  local function add_source(track)
    sources[#sources + 1] = track
    is_source[track] = true
  end
  for _, entry in ipairs(entries) do
    add_source(entry.track)
    if with_outputs then
      for _, track in ipairs((Helpers.output_tracks(entry.track))) do
        add_source(track)
      end
    end
  end
  for _, source in ipairs(sources) do
    for i = 0, r.GetTrackNumSends(source, TO_TRACK) - 1 do
      local target = send_value(source, TO_TRACK, i, "P_DESTTRACK")
      local is_heard = send_value(source, TO_TRACK, i, "I_SRCCHAN") >= 0
        and send_value(source, TO_TRACK, i, "B_MUTE") == 0
        and send_value(source, TO_TRACK, i, "D_VOL") > 0
      if is_heard and not is_source[target] and not is_reached[target] then
        is_reached[target] = true
        names[#names + 1] = Helpers.track_name(target)
      end
    end
  end
  return names
end

-- Gives the new track the output and the sends of the old ones: a reverb, a bus, a side chain. With
-- several tracks those that all of them have in the same way. Returns the names of the tracks that
-- got a send which the new one cannot have.
function Tracks.connect(track, entries, options)
  local first_track = entries[1].track
  local has_output, output_tracks = false, {}
  for _, entry in ipairs(entries) do
    has_output = has_output or track_value(entry.track, "B_MAINSEND") > 0
    if options.outs then
      -- what comes back through these is in the file
      local tracks, are_all_outside = Helpers.output_tracks(entry.track)
      if are_all_outside then
        has_output = true
        table.move(tracks, 1, #tracks, #output_tracks + 1, output_tracks)
      end
    end
  end
  r.SetMediaTrackInfo_Value(track, "B_MAINSEND", has_output and 1 or 0)
  if #entries == 1 then
    local offset = track_value(first_track, "C_MAINSEND_OFFS")
    r.SetMediaTrackInfo_Value(track, "C_MAINSEND_OFFS", offset)
  end

  -- a send that takes its signal before the fader gets it louder or softer now: the fader is in the
  -- file
  local fader
  if options.automation and #entries == 1 then
    fader = track_value(first_track, "D_VOL")
  end
  local is_reached = {}
  for _, send in ipairs(shared_sends(entries, output_tracks)) do
    copy_send(track, send, fader)
    if send.target then
      is_reached[send.target] = true
    end
  end
  return lost_targets(entries, options.outs, is_reached)
end

-- ---------------- Volume and pan ----------------

local FADER_VALUES = {
  "D_VOL",
  "I_PANMODE",
  "D_PAN",
  "D_WIDTH",
  "D_DUALPANL",
  "D_DUALPANR",
  "D_PANLAW",
  "I_PANLAW_FLAGS",
  "B_PHASE",
  "I_AUTOMODE",
}
local FADER_ENVELOPES = {
  "VOLENV2",
  "PANENV2",
  "WIDTHENV2",
  "DUALPANENV2",
  "DUALPANENVL2",
  "VOLENV3",
  "MUTEENV",
}

-- The new track follows the same VCA faders.
local function copy_vca_groups(track, source)
  for _, name in ipairs({ "VOLUME_VCA_FOLLOW", "VOLUME_VCA_FOLLOW_ISPREFX" }) do
    for _, membership in ipairs({
      r.GetSetTrackGroupMembership, -- groups 1 to 32
      r.GetSetTrackGroupMembershipHigh, -- groups 33 to 64
    }) do
      local ALL_BITS = -1
      membership(track, name, ALL_BITS, membership(source, name, 0, 0))
    end
  end
end

-- Volume and pan with their automation, when they are not in the file.
function Tracks.copy_fader(track, source)
  copy_vca_groups(track, source)
  for _, name in ipairs(FADER_VALUES) do
    r.SetMediaTrackInfo_Value(track, name, track_value(source, name))
  end
  local envelopes = {}
  for _, name in ipairs(FADER_ENVELOPES) do
    local envelope = r.GetTrackEnvelopeByChunkName(source, "<" .. name)
    if envelope then
      local ok, text = r.GetEnvelopeStateChunk(envelope, "", false)
      if ok and text:find("^<" .. name) then
        envelopes[#envelopes + 1] = Helpers.without_ids(text):gsub("%s+$", "")
      end
    end
  end
  if #envelopes == 0 then
    return
  end
  local _, track_text = r.GetTrackStateChunk(track, "", false)
  track_text = track_text:gsub(">%s*$", function()
    return table.concat(envelopes, "\n") .. "\n>\n"
  end)
  r.SetTrackStateChunk(track, track_text, false)
end

-- ---------------- Regions ----------------

-- Of a take folder: the lane that plays; nil for other tracks.
function Tracks.playing_lane(track)
  local FIXED_LANES = 2
  if track_value(track, "I_FREEMODE") ~= FIXED_LANES then
    return nil
  end
  for lane = 0, floor(track_value(track, "I_NUMFIXEDLANES")) - 1 do
    if track_value(track, "C_LANEPLAYS:" .. lane) > 0 then
      return lane
    end
  end
  return nil
end

local function build_waveform(source)
  local BEGIN, RUN, FINISH = 0, 1, 2
  if r.PCM_Source_BuildPeaks(source, BEGIN) == 0 then
    return
  end
  repeat
    local is_unfinished = r.PCM_Source_BuildPeaks(source, RUN) > 0
  until not is_unfinished
  r.PCM_Source_BuildPeaks(source, FINISH)
end

-- Puts a file that was rendered (see render_file in reapertino_bounce_render.lua) onto a track.
--   start, length   of the region without a tail
--   lane            of a take folder, or nil
--   with_tail       the region is as long as the file
function Tracks.add_region(track, file, start, length, name, lane, with_tail)
  local LONGEST_FADE = 0.01
  local item = r.AddMediaItemToTrack(track)
  local take = r.AddTakeToMediaItem(item)
  local source = assert(r.PCM_Source_CreateFromFile(file.path))
  build_waveform(source)
  r.SetMediaItemTake_Source(take, source)
  r.GetSetMediaItemTakeInfo_String(take, "P_NAME", name, true)
  if lane then
    r.SetMediaItemInfo_Value(item, "I_FIXEDLANE", lane)
  end

  -- what lies before the start of the project is left out
  local before_project = max(0, -start)
  start, length = start + before_project, length - before_project
  local file_offset = before_project + file.front
  r.SetMediaItemTakeInfo_Value(take, "D_STARTOFFS", file_offset)

  local is_tail_shown = with_tail and file.has_tail
  -- a tail that is cut off would click
  local fade = 0
  if file.has_tail and not is_tail_shown then
    fade = min(LONGEST_FADE, length)
  end
  r.SetMediaItemInfo_Value(item, "D_POSITION", start)
  r.SetMediaItemInfo_Value(item, "D_LENGTH", is_tail_shown and file.length - file_offset or length)
  r.SetMediaItemInfo_Value(item, "B_LOOPSRC", 0)
  r.SetMediaItemInfo_Value(item, "D_FADEINLEN", 0)
  r.SetMediaItemInfo_Value(item, "D_FADEOUTLEN", fade)
  return item
end

return Tracks
