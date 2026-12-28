-- Demo project: 12 tracks (one folder), coloured regions, one audio region, FX, sends, an envelope,
-- markers and a loop. The tests know its tracks, positions and lengths: do not change them.
-- lab.py and ci/smoke.py run it inside REAPER
local r = reaper

local ACTION_SHOW_MIXER = 40078
local ACTION_ZOOM_TO_TIME_SELECTION = 40031
local ACTION_BUILD_MISSING_PEAKS = 40047
local CUSTOM_COLOUR = 0x1000000 -- this flag says that a track has a colour
local AUTOMATION_READ = 1

-- name, red, green, blue, step of the folder (1: begins, -1: ends)
local TRACKS = {
  { "Doing Science", 204, 167, 25 },
  { "Massive 808 Bass", 204, 204, 19 },
  { "Chill Vocal Sequences", 157, 203, 20 },
  { "Drum Stack", 16, 202, 47, 1 },
  { "Kick In", 16, 202, 47 },
  { "Snare Top", 18, 202, 101 },
  { "Overheads", 19, 202, 129, -1 },
  { "Plucked Nylon Guitar", 30, 160, 200 },
  { "Square Blip Lead", 60, 110, 220 },
  { "Strings Legato", 130, 80, 210 },
  { "Choir", 200, 70, 170 },
  { "Lead Vocal", 210, 70, 70 },
}
-- numbers of tracks, from 1
local VOCAL_SEQUENCES = 3
local DRUM_STACK = 4
local CHOIR = 11
local LEAD_VOCAL = 12

local function track(number)
  return r.GetTrack(0, number - 1)
end

-- ---------------- Tracks ----------------

local function add_track(number, name, red, green, blue, folder_step)
  r.InsertTrackAtIndex(number - 1, true)
  local new = track(number)
  r.GetSetMediaTrackInfo_String(new, "P_NAME", name, true)
  r.SetMediaTrackInfo_Value(new, "I_CUSTOMCOLOR", r.ColorToNative(red, green, blue) | CUSTOM_COLOUR)
  if folder_step then
    r.SetMediaTrackInfo_Value(new, "I_FOLDERDEPTH", folder_step)
  end
  -- any values, but different ones
  r.SetMediaTrackInfo_Value(new, "D_VOL", 0.4 + 0.05 * number)
  r.SetMediaTrackInfo_Value(new, "D_PAN", ((number * 37) % 100 - 50) / 100)
  r.TrackFX_AddByName(new, "ReaEQ", false, -1)
  if number % 2 == 0 then
    r.TrackFX_AddByName(new, "ReaComp", false, -1)
  end
  if number % 3 == 0 then
    r.TrackFX_AddByName(new, "ReaDelay", false, -1)
  end
end

-- three MIDI regions of six seconds with twelve notes each
local function add_midi_regions(number, name)
  for i = 0, 2 do
    local start = i * 8 + (number % 4) * 2
    local region = r.CreateNewMIDIItemInProj(track(number), start, start + 6)
    local take = r.GetActiveTake(region)
    for n = 0, 11 do
      local tick = n * 900
      local pitch = 48 + (n * 5 + number) % 24
      r.MIDI_InsertNote(take, false, false, tick, tick + 600, 0, pitch, 50 + n * 6, true)
    end
    r.MIDI_Sort(take)
    r.GetSetMediaItemTakeInfo_String(take, "P_NAME", name, true)
    if i == 1 and number == VOCAL_SEQUENCES then
      r.SetMediaItemSelected(region, true)
    end
  end
end

-- ---------------- The audio region ----------------

-- a WAV file of ten seconds: a tone that swells nine times
local function write_tone(path)
  local rate = 8000
  local count = rate * 10
  local samples = {}
  for i = 0, count - 1 do
    local loudness = math.abs(math.sin(i / count * math.pi * 9)) ^ 2
    samples[#samples + 1] = string.pack("<i2", math.floor(loudness * 24000 * math.sin(i * 0.35)))
  end
  local file = io.open(path, "wb")
  file:write(
    "RIFF",
    string.pack("<I4", 36 + count * 2),
    "WAVEfmt ",
    -- length of this part, PCM, one channel, rate, bytes for a second and for a sample, bits
    string.pack("<I4I2I2I4I4I2I2", 16, 1, 1, rate, rate * 2, 2, 16),
    "data",
    string.pack("<I4", count * 2),
    table.concat(samples)
  )
  file:close()
end

local function add_audio_region()
  local path = os.getenv("RP_OUT") .. "/tone.wav"
  write_tone(path)
  local region = r.AddMediaItemToTrack(track(LEAD_VOCAL))
  local take = r.AddTakeToMediaItem(region)
  r.SetMediaItemTake_Source(take, r.PCM_Source_CreateFromFile(path))
  r.SetMediaItemInfo_Value(region, "D_POSITION", 2)
  r.SetMediaItemInfo_Value(region, "D_LENGTH", 10)
  r.SetMediaItemInfo_Value(region, "D_FADEINLEN", 0.6)
  r.SetMediaItemInfo_Value(region, "D_FADEOUTLEN", 1)
  r.GetSetMediaItemTakeInfo_String(take, "P_NAME", "Lead Vocal_01", true)
end

-- ---------------- The project ----------------

r.PreventUIRefresh(1)
for number, entry in ipairs(TRACKS) do
  add_track(number, table.unpack(entry, 1, 5))
  if number ~= DRUM_STACK and number ~= LEAD_VOCAL then
    add_midi_regions(number, entry[1])
  end
end
add_audio_region()

for number = 1, #TRACKS, 2 do
  r.CreateTrackSend(track(number), track(CHOIR))
end
r.SetMediaTrackInfo_Value(track(2), "B_MUTE", 1)
r.SetMediaTrackInfo_Value(track(LEAD_VOCAL), "I_RECARM", 1)
r.SetMediaTrackInfo_Value(track(LEAD_VOCAL), "I_RECMON", 1)
r.SetOnlyTrackSelected(track(VOCAL_SEQUENCES))
r.SetTrackAutomationMode(track(VOCAL_SEQUENCES), AUTOMATION_READ)

r.AddProjectMarker2(0, false, 8, 0, "Verse", -1, 0)
r.AddProjectMarker2(0, true, 16, 24, "Chorus", -1, 0)
r.GetSet_LoopTimeRange(true, true, 8, 16, false)
r.GetSetRepeat(1)
r.SetEditCurPos(4, false, false)
r.PreventUIRefresh(-1)

if r.GetToggleCommandState(ACTION_SHOW_MIXER) == 0 then
  r.Main_OnCommand(ACTION_SHOW_MIXER, 0)
end
r.Main_OnCommand(ACTION_ZOOM_TO_TIME_SELECTION, 0)
r.SetEditCurPos(4, false, false)
r.GetSet_ArrangeView2(0, true, 0, 0, 0, 26)
r.TrackList_AdjustWindows(false)
r.UpdateArrange()
r.Main_OnCommand(ACTION_BUILD_MISSING_PEAKS, 0) -- so the waveform shows
return r.CountTracks(0)
