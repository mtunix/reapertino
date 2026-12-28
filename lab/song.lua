-- The song in the pictures of the website: "Afterglow", F minor, 118 BPM, 15 tracks. Written for
-- this project. lab/pictures.py puts the drum sounds and the audio takes into RP_OUT/audio first.
local r = reaper
local DIR = os.getenv("RP_OUT") .. "/audio/"
local BAR, floor = 60 / 118 * 4, math.floor
math.randomseed(7)
local function soft(v)
  return math.max(20, math.min(127, floor(v + math.random(-7, 7))))
end
r.PreventUIRefresh(1)
r.SetCurrentBPM(0, 118, false)
if r.GetSetProjectInfo_String then
  r.GetSetProjectInfo_String(0, "PROJECT_TITLE", "Afterglow", true)
end
-- name, colour, volume in dB, pan, folder, effects
local TRACKS = {
  { "Drums", 232, 150, 32, -3.2, 0, 1, { "ReaComp", "ReaEQ" } },
  { "Kick", 232, 164, 32, -3.0, 0, 0, { "ReaEQ" } },
  { "Snare", 226, 178, 34, -5.5, 0, 0, { "ReaEQ", "ReaComp" } },
  { "Hi-Hat", 214, 190, 36, -10.5, 0.25, 0, { "ReaEQ" } },
  { "Shaker", 192, 196, 40, -13, -0.35, -1, {} },
  { "Sub Bass", 120, 190, 52, -8.5, 0, 0, { "VST3i: Surge XT", "ReaComp" } },
  { "Electric Piano", 48, 184, 92, -12.5, -0.2, 0, { "VST3i: Dexed", "ReaEQ" } },
  { "Warm Pad", 28, 176, 150, -19, 0, 0, { "VST3i: Vital", "ReaEQ" } },
  { "Arp Synth", 28, 162, 200, -15.5, 0.4, 0, { "VST3i: Odin2", "ReaDelay" } },
  { "Synth Lead", 62, 124, 232, -14.5, 0, 0, { "VST3i: Surge XT", "ReaDelay" } },
  { "Strings", 112, 96, 226, -17.5, -0.3, 0, { "VST3i: Six Sines", "ReaEQ" } },
  { "Electric Guitar", 160, 84, 214, -7.5, 0.55, 0, { "ReaEQ", "ReaComp" } },
  { "Lead Vocal", 214, 70, 150, -3.5, 0, 0, { "ReaEQ", "ReaComp", "ReaDelay" } },
  { "Backing Vocals", 224, 74, 108, -8, -0.15, 0, { "ReaEQ", "ReaComp" } },
  { "Reverb", 120, 126, 138, -8.5, 0, 0, { "ReaVerbate", "ReaEQ" } },
}
local T = {}
for i, d in ipairs(TRACKS) do
  r.InsertTrackAtIndex(i - 1, true)
  local t = r.GetTrack(0, i - 1)
  T[d[1]] = t
  r.GetSetMediaTrackInfo_String(t, "P_NAME", d[1], true)
  r.SetMediaTrackInfo_Value(t, "I_CUSTOMCOLOR", r.ColorToNative(d[2], d[3], d[4]) | 0x1000000)
  r.SetMediaTrackInfo_Value(t, "D_VOL", 10 ^ ((d[5] - (i == 1 and 4 or 2.5)) / 20))
  r.SetMediaTrackInfo_Value(t, "D_PAN", d[6])
  r.SetMediaTrackInfo_Value(t, "I_FOLDERDEPTH", d[7])
  local drum = ({ Kick = 1, Snare = 1, ["Hi-Hat"] = 1, Shaker = 1 })[d[1]] and d[1]
  if drum then
    local x = r.TrackFX_AddByName(t, "ReaSamplOmatic5000", false, -1)
    r.TrackFX_SetNamedConfigParm(t, x, "FILE0", DIR .. drum .. ".wav")
    r.TrackFX_SetNamedConfigParm(t, x, "DONE", "")
    r.TrackFX_SetNamedConfigParm(t, x, "MODE", "0")
  end
  for _, n in ipairs(d[8]) do
    local x = r.TrackFX_AddByName(t, n, false, -1)
    if x < 0 then
      x = r.TrackFX_AddByName(t, "ReaSynth", false, -1)
    end
  end
end
for _, q in ipairs({
  { "Snare", -16 },
  { "Electric Piano", -14 },
  { "Warm Pad", -12 },
  { "Synth Lead", -13 },
  { "Strings", -10 },
  { "Electric Guitar", -14 },
  { "Lead Vocal", -11 },
  { "Backing Vocals", -9 },
}) do
  local s = r.CreateTrackSend(T[q[1]], T.Reverb)
  r.SetTrackSendInfo_Value(T[q[1]], 0, s, "D_VOL", 10 ^ (q[2] / 20))
end
-- a region from bar a, b bars long; draw(bar, note) is called for every bar. note(beat, length, pitch, velocity)
local function region(name, a, b, draw)
  local it = r.CreateNewMIDIItemInProj(T[name], (a - 1) * BAR, (a - 1 + b) * BAR, false)
  local k = r.GetActiveTake(it)
  for bar = 0, b - 1 do
    draw(bar, function(at, len, p, v)
      local s = floor((bar * 4 + at) * 960 + 0.5)
      if s < b * 3840 then
        r.MIDI_InsertNote(
          k,
          false,
          false,
          s,
          math.min(b * 3840, floor(s + len * 960)),
          0,
          p,
          soft(v or 90),
          true
        )
      end
    end)
  end
  r.MIDI_Sort(k)
  r.GetSetMediaItemTakeInfo_String(k, "P_NAME", name, true)
  return it
end
local function audio(name, file, a, b, title)
  local it = r.AddMediaItemToTrack(T[name])
  local k = r.AddTakeToMediaItem(it)
  r.SetMediaItemTake_Source(k, r.PCM_Source_CreateFromFile(DIR .. file .. ".wav"))
  r.SetMediaItemInfo_Value(it, "D_POSITION", (a - 1) * BAR)
  r.SetMediaItemInfo_Value(it, "D_LENGTH", b * BAR)
  r.SetMediaItemInfo_Value(it, "D_FADEINLEN", 0.02)
  r.SetMediaItemInfo_Value(it, "D_FADEOUTLEN", 0.3)
  r.GetSetMediaItemTakeInfo_String(k, "P_NAME", title, true)
  return it
end
-- F minor: Fm9, Dbmaj7, Abmaj7, Eb
local CHORDS =
  { { 53, 60, 63, 67, 68 }, { 49, 56, 60, 65, 68 }, { 56, 60, 63, 67, 70 }, { 51, 58, 63, 67, 70 } }
local ROOTS = { 29, 25, 32, 27 }
local function chord(bar)
  return CHORDS[bar % 4 + 1]
end
local function kick(full)
  return function(b, n)
    for _, x in
      ipairs(full and { 0, 1, 2, 3 } or (b % 2 == 0 and { 0, 1.5, 2.5 } or { 0, 2, 2.75 }))
    do
      n(x, 0.2, 36, 112)
    end
    if full and b % 4 == 3 then
      n(3.5, 0.2, 36, 84)
    end
  end
end
local function snare(fill)
  return function(b, n)
    n(1, 0.2, 38, 110)
    n(3, 0.2, 38, 112)
    if b % 2 == 1 then
      n(2.75, 0.1, 38, 44)
    end
    if fill and b % 8 == 7 then
      for i = 0, 3 do
        n(3 + i / 4, 0.1, 38, 70 + i * 14)
      end
    end
  end
end
local function hat(fast)
  return function(b, n)
    for i = 0, fast and 15 or 7 do
      local s = fast and 0.25 or 0.5
      n(i * s, 0.1, 42, i % 2 == 0 and 92 or 56)
    end
    if b % 4 == 3 then
      n(3.5, 0.3, 42, 110)
    end
  end
end
local function shaker(b, n)
  for i = 0, 15 do
    n(i / 4, 0.1, 70, i % 4 == 2 and 96 or 52)
  end
end
local function bass(busy)
  return function(b, n)
    local p = ROOTS[b % 4 + 1] + 12
    if busy then
      for i = 0, 7 do
        n(i / 2, 0.42, p + (i % 4 == 3 and 12 or 0), 104)
      end
    else
      n(0, 1.4, p, 104)
      n(1.5, 0.4, p, 88)
      n(2.5, 1.2, p + (b % 2) * 7, 96)
    end
  end
end
local function keys(b, n)
  local c = chord(b)
  for i, p in ipairs(c) do
    n(0 + i * 0.015, 1.35, p + 12, 74 + i * 4)
    if i > 1 then
      n(1.5, 0.4, p + 12, 62)
      n(2.5, 1.3, p + 12, 78)
    end
  end
end
local function pad(b, n)
  for _, p in ipairs(chord(b)) do
    n(0, 3.98, p + 12, 70)
  end
end
local function arp(b, n)
  local c = chord(b)
  local o = { 1, 3, 4, 5, 3, 4, 5, 2 }
  for i = 0, 15 do
    n(i / 4, 0.2, c[o[i % 8 + 1]] + 24 + (i % 8 == 6 and 12 or 0), i % 4 == 0 and 104 or 74)
  end
end
local MELODY = {
  { { 0, 1, 72 }, { 1, 0.5, 75 }, { 1.5, 1, 77 }, { 2.5, 0.5, 75 }, { 3, 1, 72 } },
  { { 0, 1.5, 68 }, { 1.5, 0.5, 70 }, { 2, 2, 72 } },
  { { 0, 0.5, 75 }, { 0.5, 0.5, 77 }, { 1, 1.5, 79 }, { 2.5, 0.5, 77 }, { 3, 0.75, 75 } },
  { { 0, 2, 70 }, { 2, 0.5, 72 }, { 2.5, 0.5, 70 }, { 3, 1, 67 } },
}
local function lead(b, n)
  for _, q in ipairs(MELODY[b % 4 + 1]) do
    n(q[1], q[2] * 0.95, q[3] + (b >= 4 and b % 4 == 2 and 12 or 0), 98)
  end
end
local function strings(b, n)
  local c = chord(b)
  n(0, 3.98, c[3] + 12, 80)
  n(0, 1.98, c[4] + 12, 74)
  n(2, 1.98, c[5] + 12, 84)
  n(0, 3.98, c[1], 76)
end
region("Kick", 5, 4, kick())
region("Kick", 9, 8, kick())
region("Kick", 17, 8, kick(true))
region("Kick", 29, 8, kick(true))
region("Snare", 9, 8, snare(true))
region("Snare", 17, 8, snare(true))
region("Snare", 29, 8, snare(true))
region("Hi-Hat", 5, 4, hat())
region("Hi-Hat", 9, 8, hat())
region("Hi-Hat", 17, 8, hat(true))
region("Hi-Hat", 29, 8, hat(true))
region("Shaker", 13, 4, shaker)
region("Shaker", 17, 8, shaker)
region("Shaker", 29, 8, shaker)
region("Sub Bass", 9, 8, bass())
region("Sub Bass", 17, 8, bass(true))
region("Sub Bass", 29, 8, bass(true))
region("Electric Piano", 1, 8, keys)
region("Electric Piano", 9, 8, keys)
region("Electric Piano", 25, 4, keys)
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
for i, m in ipairs({ { 1, "Intro" }, { 9, "Verse" }, { 17, "Chorus" }, { 25, "Bridge" }, {
  29,
  "Chorus",
} }) do
  r.AddProjectMarker2(0, false, (m[1] - 1) * BAR, 0, m[2], i, 0)
end
r.GetSet_LoopTimeRange(true, true, 16 * BAR, 24 * BAR, false)
r.GetSetRepeat(1)
r.SetProjExtState(0, "ReaPertino", "key", "17") -- F minor in the display
r.SetOnlyTrackSelected(T["Lead Vocal"])
r.SelectAllMediaItems(0, false)
r.SetMediaItemSelected(r.GetTrackMediaItem(T["Lead Vocal"], 1), true)
r.PreventUIRefresh(-1)
r.Main_OnCommand(40047, 0)
r.TrackList_AdjustWindows(false)
r.UpdateArrange()
return r.CountTracks(0) .. " tracks, " .. r.CountMediaItems(0) .. " regions"
