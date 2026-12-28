-- The song in the pictures of the website: "Afterglow", F minor, 118 BPM, 15 tracks. Written for
-- this project. lab/pictures.py puts the drum sounds and the audio takes into RP_OUT/audio first.
local r = reaper
local floor = math.floor

local AUDIO = os.getenv("RP_OUT") .. "/audio/"
local TEMPO = 118
local BAR = 60 / TEMPO * 4 -- seconds
local TICKS_PER_BEAT = 960
local TICKS_PER_BAR = 4 * TICKS_PER_BEAT
local ACTION_BUILD_MISSING_PEAKS = 40047
local CUSTOM_COLOUR = 0x1000000 -- this flag says that a track has a colour

local function from_db(db)
  return 10 ^ (db / 20)
end

-- ---------------- Tracks ----------------

-- step: of the folder (1: begins, -1: ends)
local TRACKS = {
  { name = "Drums", colour = { 232, 150, 32 }, db = -3.2, step = 1, fx = { "ReaComp", "ReaEQ" } },
  { name = "Kick", colour = { 232, 164, 32 }, db = -3.0, drum = true, fx = { "ReaEQ" } },
  {
    name = "Snare",
    colour = { 226, 178, 34 },
    db = -5.5,
    drum = true,
    fx = { "ReaEQ", "ReaComp" },
  },
  {
    name = "Hi-Hat",
    colour = { 214, 190, 36 },
    db = -10.5,
    pan = 0.25,
    drum = true,
    fx = { "ReaEQ" },
  },
  {
    name = "Shaker",
    colour = { 192, 196, 40 },
    db = -13,
    pan = -0.35,
    step = -1,
    drum = true,
    fx = {},
  },
  {
    name = "Sub Bass",
    colour = { 120, 190, 52 },
    db = -8.5,
    fx = { "VST3i: Surge XT", "ReaComp" },
  },
  {
    name = "Electric Piano",
    colour = { 48, 184, 92 },
    db = -12.5,
    pan = -0.2,
    fx = { "VST3i: Dexed", "ReaEQ" },
  },
  { name = "Warm Pad", colour = { 28, 176, 150 }, db = -19, fx = { "VST3i: Vital", "ReaEQ" } },
  {
    name = "Arp Synth",
    colour = { 28, 162, 200 },
    db = -15.5,
    pan = 0.4,
    fx = { "VST3i: Odin2", "ReaDelay" },
  },
  {
    name = "Synth Lead",
    colour = { 62, 124, 232 },
    db = -14.5,
    fx = { "VST3i: Surge XT", "ReaDelay" },
  },
  {
    name = "Strings",
    colour = { 112, 96, 226 },
    db = -17.5,
    pan = -0.3,
    fx = { "VST3i: Six Sines", "ReaEQ" },
  },
  {
    name = "Electric Guitar",
    colour = { 160, 84, 214 },
    db = -7.5,
    pan = 0.55,
    fx = { "ReaEQ", "ReaComp" },
  },
  {
    name = "Lead Vocal",
    colour = { 214, 70, 150 },
    db = -3.5,
    fx = { "ReaEQ", "ReaComp", "ReaDelay" },
  },
  {
    name = "Backing Vocals",
    colour = { 224, 74, 108 },
    db = -8,
    pan = -0.15,
    fx = { "ReaEQ", "ReaComp" },
  },
  { name = "Reverb", colour = { 120, 126, 138 }, db = -8.5, fx = { "ReaVerbate", "ReaEQ" } },
}
local track_of = {} -- name -> track

local function add_track(index, entry)
  r.InsertTrackAtIndex(index, true)
  local track = r.GetTrack(0, index)
  track_of[entry.name] = track
  -- the whole song a little quieter
  local quieter = index == 0 and 4 or 2.5
  r.GetSetMediaTrackInfo_String(track, "P_NAME", entry.name, true)
  local colour = r.ColorToNative(table.unpack(entry.colour)) | CUSTOM_COLOUR
  r.SetMediaTrackInfo_Value(track, "I_CUSTOMCOLOR", colour)
  r.SetMediaTrackInfo_Value(track, "D_VOL", from_db(entry.db - quieter))
  r.SetMediaTrackInfo_Value(track, "D_PAN", entry.pan or 0)
  r.SetMediaTrackInfo_Value(track, "I_FOLDERDEPTH", entry.step or 0)
  if entry.drum then
    local fx = r.TrackFX_AddByName(track, "ReaSamplOmatic5000", false, -1)
    r.TrackFX_SetNamedConfigParm(track, fx, "FILE0", AUDIO .. entry.name .. ".wav")
    r.TrackFX_SetNamedConfigParm(track, fx, "DONE", "")
    r.TrackFX_SetNamedConfigParm(track, fx, "MODE", "0")
  end
  for _, name in ipairs(entry.fx) do
    if r.TrackFX_AddByName(track, name, false, -1) < 0 then
      r.TrackFX_AddByName(track, "ReaSynth", false, -1)
    end
  end
end

-- how much of a track goes to the reverb, in dB
local SENDS = {
  { "Snare", -16 },
  { "Electric Piano", -14 },
  { "Warm Pad", -12 },
  { "Synth Lead", -13 },
  { "Strings", -10 },
  { "Electric Guitar", -14 },
  { "Lead Vocal", -11 },
  { "Backing Vocals", -9 },
}

local function add_sends()
  for _, entry in ipairs(SENDS) do
    local name, db = table.unpack(entry)
    local send = r.CreateTrackSend(track_of[name], track_of.Reverb)
    r.SetTrackSendInfo_Value(track_of[name], 0, send, "D_VOL", from_db(db))
  end
end

-- ---------------- Regions ----------------

-- a little louder or softer, as played by hand
local function by_hand(velocity)
  return math.max(20, math.min(127, floor(velocity + math.random(-7, 7))))
end

-- a region of MIDI notes. first: its first bar, from 1. part(bar, note) is called for every bar,
-- from 0, and calls note(beat, length in beats, pitch, velocity)
local function region(name, first, bars, part)
  local start = (first - 1) * BAR
  local item = r.CreateNewMIDIItemInProj(track_of[name], start, start + bars * BAR, false)
  local take = r.GetActiveTake(item)
  local last_tick = bars * TICKS_PER_BAR
  for bar = 0, bars - 1 do
    part(bar, function(beat, length, pitch, velocity)
      local from = floor((bar * 4 + beat) * TICKS_PER_BEAT + 0.5)
      if from < last_tick then
        local to = math.min(last_tick, floor(from + length * TICKS_PER_BEAT))
        r.MIDI_InsertNote(take, false, false, from, to, 0, pitch, by_hand(velocity), true)
      end
    end)
  end
  r.MIDI_Sort(take)
  r.GetSetMediaItemTakeInfo_String(take, "P_NAME", name, true)
end

local function audio(name, file, first, bars, title)
  local item = r.AddMediaItemToTrack(track_of[name])
  local take = r.AddTakeToMediaItem(item)
  r.SetMediaItemTake_Source(take, r.PCM_Source_CreateFromFile(AUDIO .. file .. ".wav"))
  r.SetMediaItemInfo_Value(item, "D_POSITION", (first - 1) * BAR)
  r.SetMediaItemInfo_Value(item, "D_LENGTH", bars * BAR)
  r.SetMediaItemInfo_Value(item, "D_FADEINLEN", 0.02)
  r.SetMediaItemInfo_Value(item, "D_FADEOUTLEN", 0.3)
  r.GetSetMediaItemTakeInfo_String(take, "P_NAME", title, true)
end

-- ---------------- Drums ----------------

local KICK, SNARE, HIHAT, SHAKER = 36, 38, 42, 70 -- pitches

local function kick(bar, note)
  for _, beat in ipairs(bar % 2 == 0 and { 0, 1.5, 2.5 } or { 0, 2, 2.75 }) do
    note(beat, 0.2, KICK, 112)
  end
end

local function kick_in_chorus(bar, note)
  for beat = 0, 3 do
    note(beat, 0.2, KICK, 112)
  end
  if bar % 4 == 3 then
    note(3.5, 0.2, KICK, 84)
  end
end

local function snare(bar, note)
  note(1, 0.2, SNARE, 110)
  note(3, 0.2, SNARE, 112)
  if bar % 2 == 1 then
    note(2.75, 0.1, SNARE, 44)
  end
  if bar % 8 == 7 then
    for i = 0, 3 do
      note(3 + i / 4, 0.1, SNARE, 70 + i * 14)
    end
  end
end

local function hihat(count)
  return function(bar, note)
    for i = 0, count - 1 do
      note(i * 4 / count, 0.1, HIHAT, i % 2 == 0 and 92 or 56)
    end
    if bar % 4 == 3 then
      note(3.5, 0.3, HIHAT, 110)
    end
  end
end

local function shaker(_, note)
  for i = 0, 15 do
    note(i / 4, 0.1, SHAKER, i % 4 == 2 and 96 or 52)
  end
end

-- ---------------- Harmony ----------------

-- F minor: Fm9, Dbmaj7, Abmaj7, Eb, one for each bar
local CHORDS = {
  { 53, 60, 63, 67, 68 },
  { 49, 56, 60, 65, 68 },
  { 56, 60, 63, 67, 70 },
  { 51, 58, 63, 67, 70 },
}
local BASS_NOTES = { 41, 37, 44, 39 }

local function chord(bar)
  return CHORDS[bar % 4 + 1]
end

local function bass(bar, note)
  local pitch = BASS_NOTES[bar % 4 + 1]
  note(0, 1.4, pitch, 104)
  note(1.5, 0.4, pitch, 88)
  note(2.5, 1.2, pitch + (bar % 2) * 7, 96)
end

local function bass_in_chorus(bar, note)
  local pitch = BASS_NOTES[bar % 4 + 1]
  for i = 0, 7 do
    note(i / 2, 0.42, pitch + (i % 4 == 3 and 12 or 0), 104)
  end
end

local function piano(bar, note)
  for i, pitch in ipairs(chord(bar)) do
    note(i * 0.015, 1.35, pitch + 12, 74 + i * 4)
    if i > 1 then
      note(1.5, 0.4, pitch + 12, 62)
      note(2.5, 1.3, pitch + 12, 78)
    end
  end
end

local function pad(bar, note)
  for _, pitch in ipairs(chord(bar)) do
    note(0, 3.98, pitch + 12, 70)
  end
end

local ARP_ORDER = { 1, 3, 4, 5, 3, 4, 5, 2 }

local function arp(bar, note)
  for i = 0, 15 do
    local pitch = chord(bar)[ARP_ORDER[i % 8 + 1]] + 24
    if i % 8 == 6 then
      pitch = pitch + 12
    end
    note(i / 4, 0.2, pitch, i % 4 == 0 and 104 or 74)
  end
end

local function strings(bar, note)
  local pitches = chord(bar)
  note(0, 3.98, pitches[3] + 12, 80)
  note(0, 1.98, pitches[4] + 12, 74)
  note(2, 1.98, pitches[5] + 12, 84)
  note(0, 3.98, pitches[1], 76)
end

-- ---------------- Melody ----------------

-- for each bar: beat, length, pitch
local MELODY = {
  { { 0, 1, 72 }, { 1, 0.5, 75 }, { 1.5, 1, 77 }, { 2.5, 0.5, 75 }, { 3, 1, 72 } },
  { { 0, 1.5, 68 }, { 1.5, 0.5, 70 }, { 2, 2, 72 } },
  { { 0, 0.5, 75 }, { 0.5, 0.5, 77 }, { 1, 1.5, 79 }, { 2.5, 0.5, 77 }, { 3, 0.75, 75 } },
  { { 0, 2, 70 }, { 2, 0.5, 72 }, { 2.5, 0.5, 70 }, { 3, 1, 67 } },
}

local function lead(bar, note)
  -- the second time its third bar is an octave higher
  local higher = bar >= 4 and bar % 4 == 2 and 12 or 0
  for _, entry in ipairs(MELODY[bar % 4 + 1]) do
    local beat, length, pitch = table.unpack(entry)
    note(beat, length * 0.95, pitch + higher, 98)
  end
end

-- ---------------- The song ----------------

-- bar where it begins, name
local PARTS = {
  { 1, "Intro" },
  { 9, "Verse" },
  { 17, "Chorus" },
  { 25, "Bridge" },
  { 29, "Chorus" },
}

math.randomseed(7)
r.PreventUIRefresh(1)
r.SetCurrentBPM(0, TEMPO, false)
if r.GetSetProjectInfo_String then
  r.GetSetProjectInfo_String(0, "PROJECT_TITLE", "Afterglow", true)
end
for i, entry in ipairs(TRACKS) do
  add_track(i - 1, entry)
end
add_sends()

region("Kick", 5, 4, kick)
region("Kick", 9, 8, kick)
region("Kick", 17, 8, kick_in_chorus)
region("Kick", 29, 8, kick_in_chorus)
region("Snare", 9, 8, snare)
region("Snare", 17, 8, snare)
region("Snare", 29, 8, snare)
region("Hi-Hat", 5, 4, hihat(8))
region("Hi-Hat", 9, 8, hihat(8))
region("Hi-Hat", 17, 8, hihat(16))
region("Hi-Hat", 29, 8, hihat(16))
region("Shaker", 13, 4, shaker)
region("Shaker", 17, 8, shaker)
region("Shaker", 29, 8, shaker)
region("Sub Bass", 9, 8, bass)
region("Sub Bass", 17, 8, bass_in_chorus)
region("Sub Bass", 29, 8, bass_in_chorus)
region("Electric Piano", 1, 8, piano)
region("Electric Piano", 9, 8, piano)
region("Electric Piano", 25, 4, piano)
region("Warm Pad", 1, 8, pad)
region("Warm Pad", 17, 8, pad)
region("Warm Pad", 25, 4, pad)
region("Warm Pad", 29, 8, pad)
region("Arp Synth", 13, 4, arp)
region("Arp Synth", 17, 8, arp)
region("Arp Synth", 29, 8, arp)
region("Synth Lead", 5, 4, lead)
region("Synth Lead", 17, 8, lead)
region("Synth Lead", 29, 8, lead)
region("Strings", 17, 8, strings)
region("Strings", 25, 4, strings)
region("Strings", 29, 8, strings)
audio("Electric Guitar", "guitar1", 9, 8, "Guitar Verse")
audio("Electric Guitar", "guitar2", 17, 8, "Guitar Chorus")
audio("Electric Guitar", "guitar2", 29, 8, "Guitar Chorus")
audio("Lead Vocal", "vocal1", 9, 8, "Verse 1")
audio("Lead Vocal", "vocal2", 17, 8, "Chorus")
audio("Lead Vocal", "vocal3", 25, 4, "Bridge")
audio("Lead Vocal", "vocal2", 29, 8, "Chorus")
audio("Backing Vocals", "back", 17, 8, "Chorus Harmonies")
audio("Backing Vocals", "back", 29, 8, "Chorus Harmonies")

for number, part in ipairs(PARTS) do
  local bar, name = table.unpack(part)
  r.AddProjectMarker2(0, false, (bar - 1) * BAR, 0, name, number, 0)
end
r.GetSet_LoopTimeRange(true, true, 16 * BAR, 24 * BAR, false)
r.GetSetRepeat(1)
r.SetProjExtState(0, "ReaPertino", "key", "17") -- F minor in the display

local lead_vocal = track_of["Lead Vocal"]
r.SetOnlyTrackSelected(lead_vocal)
r.SelectAllMediaItems(0, false)
r.SetMediaItemSelected(r.GetTrackMediaItem(lead_vocal, 1), true)
r.PreventUIRefresh(-1)
r.Main_OnCommand(ACTION_BUILD_MISSING_PEAKS, 0)
r.TrackList_AdjustWindows(false)
r.UpdateArrange()
return r.CountTracks(0) .. " tracks, " .. r.CountMediaItems(0) .. " regions"
