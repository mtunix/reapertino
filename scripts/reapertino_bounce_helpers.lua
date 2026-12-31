-- Small helpers for Bounce Regions in Place: values of tracks, regions and sends, and what the
-- instrument of a track does. Used by reapertino_bounce.lua and its parts.
local r = reaper
local floor = math.floor

local Helpers = {}

-- category of a send, as REAPER counts them
local TO_TRACK, FROM_TRACK, TO_HARDWARE = 0, -1, 1
Helpers.TO_TRACK, Helpers.FROM_TRACK, Helpers.TO_HARDWARE = TO_TRACK, FROM_TRACK, TO_HARDWARE

-- Two times (seconds) or places that are nearer than this are the same.
Helpers.TINY = 1e-6

function Helpers.is_near(a, b)
  return math.abs(a - b) < Helpers.TINY
end

-- ---------------- Values ----------------

local function track_value(track, name)
  return r.GetMediaTrackInfo_Value(track, name)
end
Helpers.track_value = track_value

function Helpers.item_value(item, name)
  return r.GetMediaItemInfo_Value(item, name)
end

local function send_value(track, category, i, name)
  return r.GetTrackSendInfo_Value(track, category, i, name)
end
Helpers.send_value = send_value

function Helpers.track_name(track)
  local _, name = r.GetTrackName(track)
  return name
end

function Helpers.all_tracks()
  local tracks = {}
  for i = 0, r.CountTracks(0) - 1 do
    tracks[i + 1] = r.GetTrack(0, i)
  end
  return tracks
end

function Helpers.contains(list, wanted)
  for _, value in ipairs(list) do
    if value == wanted then
      return true
    end
  end
  return false
end

function Helpers.is_envelope_active(envelope)
  local _, active = r.GetSetEnvelopeInfo_String(envelope, "ACTIVE", "", false)
  return active == "1"
end

-- The text of an envelope without its own ids, so that it can be compared and used again.
function Helpers.without_ids(envelope_text)
  return (envelope_text:gsub("EGUID {[^}]*}\r?\n", ""))
end

-- ---------------- Time ----------------

-- The sample rate of the project, else that of the audio device.
local function find_sample_rate()
  if r.GetSetProjectInfo(0, "PROJECT_SRATE_USE", 0, false) > 0 then
    return r.GetSetProjectInfo(0, "PROJECT_SRATE", 0, false)
  end
  local _, device_rate = r.GetAudioDeviceInfo("SRATE", "")
  return tonumber(device_rate) or 44100
end

-- Asked once for each bounce: after a render REAPER may name another rate of the device, and the
-- files that come next would differ from the first one.
local sample_rate
function Helpers.look_up_sample_rate()
  sample_rate = find_sample_rate()
end

function Helpers.sample_rate()
  return sample_rate or find_sample_rate()
end

-- The playback offset of a track in seconds.
function Helpers.track_delay(track)
  local IS_OFF, IS_IN_SAMPLES = 1, 2
  local flags, offset =
    floor(track_value(track, "I_PLAY_OFFSET_FLAG")), track_value(track, "D_PLAY_OFFSET")
  if flags & IS_OFF ~= 0 then
    return 0
  elseif flags & IS_IN_SAMPLES ~= 0 then
    return offset / Helpers.sample_rate()
  end
  return offset
end

-- ---------------- Instruments ----------------

-- Does this plug-in play notes? A container does when something in it does.
local function plays_notes(track, fx)
  local _, kind = r.TrackFX_GetNamedConfigParm(track, fx, "fx_type")
  if kind:find("i$") then
    return true
  elseif kind ~= "Container" then
    return false
  end
  local _, count = r.TrackFX_GetNamedConfigParm(track, fx, "container_count")
  for i = 0, (tonumber(count) or 0) - 1 do
    local ok, id = r.TrackFX_GetNamedConfigParm(track, fx, "container_item." .. i)
    if ok and tonumber(id) and plays_notes(track, floor(tonumber(id))) then
      return true
    end
  end
  return false
end

-- The place of the last instrument on the track, counted from 0; -1: there is none. What stands
-- before it are MIDI effects.
local function instrument_index(track)
  local index = r.TrackFX_GetInstrument(track)
  for fx = index + 1, r.TrackFX_GetCount(track) - 1 do
    if plays_notes(track, fx) then
      index = fx
    end
  end
  return index
end
Helpers.instrument_index = instrument_index

function Helpers.has_instrument(track)
  return instrument_index(track) >= 0
end

-- The channel of a send holds the first channel in its lower bits. True for all but the first two.
local function is_further_channel(channel)
  local CHANNEL_BITS = 1023
  channel = floor(channel)
  return channel >= 0 and channel & CHANNEL_BITS >= 2
end
Helpers.is_further_channel = is_further_channel

-- The tracks that get the other outputs of the instrument on this track. The second value is true
-- when the first two channels have a track of their own as well: then nothing goes from the
-- instrument to the output itself.
function Helpers.output_tracks(track)
  local further, first_two = {}, {}
  if not Helpers.has_instrument(track) then
    return further, false
  end
  for i = 0, r.GetTrackNumSends(track, TO_TRACK) - 1 do
    local channel = send_value(track, TO_TRACK, i, "I_SRCCHAN")
    local arrives_first = not is_further_channel(send_value(track, TO_TRACK, i, "I_DSTCHAN"))
    local is_heard = send_value(track, TO_TRACK, i, "B_MUTE") == 0
    if channel >= 0 and arrives_first and is_heard then
      local list = is_further_channel(channel) and further or first_two
      list[#list + 1] = send_value(track, TO_TRACK, i, "P_DESTTRACK")
    end
  end
  local are_all_outside = #further > 0 and #first_two > 0 and track_value(track, "B_MAINSEND") == 0
  if are_all_outside then
    table.move(first_two, 1, #first_two, #further + 1, further)
  end
  return further, are_all_outside
end

return Helpers
