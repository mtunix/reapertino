-- "Create MIDI Track from Notes" of Flex Pitch. A part of reapertino_pitch_region.lua.
local part, E = ... -- gives another part; the engine
local read = part("region_read")
local r = reaper
local midi = {}
local floor, max, min = math.floor, math.max, math.min

local SHORTEST = 0.01 -- seconds
local SILENCE = -90 -- dB
-- the loudest note gets this velocity, the others so much less for each dB
local LOUDEST_VELOCITY, VELOCITY_IN_A_DB = 110, 2.2
local SOFTEST, HIGHEST = 20, 127

local function loudest(track, from, to)
  local level = SILENCE
  for i = max(1, from), min(track.n, to) do
    level = max(level, track.e[i] or SILENCE)
  end
  return level
end

-- a new track below that of the region
local function add_track(doc)
  local track = r.GetMediaItemTrack(doc.it)
  local number = floor(r.GetMediaTrackInfo_Value(track, "IP_TRACKNUMBER"))
  r.InsertTrackAtIndex(number, true)
  local new = r.GetTrack(0, number)
  r.GetSetMediaTrackInfo_String(new, "P_NAME", read.name(doc) .. " Notes", true)
  return new
end

-- A new track with a MIDI region of these notes, as they are heard now. True, or false and why not
function midi.make(doc, notes, track)
  local item = r.CreateNewMIDIItemInProj(add_track(doc), doc.pos, doc.pos + doc.len, false)
  if not item then
    return false, "The MIDI region could not be made."
  end
  local take = r.GetActiveTake(item)
  local top = loudest(track, 1, track.n)
  local function frame(time)
    return floor((time - track.t0) / track.dt) + 1
  end
  for _, round in ipairs(doc.rounds) do
    for _, note in ipairs(notes) do
      local first, last = doc.heard(note)
      local from = max(doc.pos, doc.time(first + round))
      local to = min(doc.pos + doc.len, doc.time(last + round))
      if to - from > SHORTEST then
        local level = loudest(track, frame(note.a), frame(note.b)) + (note.gain or 0)
        local velocity = floor(LOUDEST_VELOCITY + (level - top) * VELOCITY_IN_A_DB)
        r.MIDI_InsertNote(
          take,
          false, -- selected
          false, -- muted
          r.MIDI_GetPPQPosFromProjTime(take, from),
          r.MIDI_GetPPQPosFromProjTime(take, to),
          0, -- channel
          max(0, min(HIGHEST, E.named(doc.set, note))),
          max(SOFTEST, min(HIGHEST, velocity)),
          true -- sorted later
        )
      end
    end
  end
  r.MIDI_Sort(take)
  return true
end

return midi
