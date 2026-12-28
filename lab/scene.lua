-- Demo project: 12 tracks (one folder), coloured items, one audio item, FX, sends, an envelope, markers and a loop.
local r = reaper
local N = {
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
r.PreventUIRefresh(1)
for i, n in ipairs(N) do
  r.InsertTrackAtIndex(i - 1, true)
  local t = r.GetTrack(0, i - 1)
  r.GetSetMediaTrackInfo_String(t, "P_NAME", n[1], true)
  r.SetMediaTrackInfo_Value(t, "I_CUSTOMCOLOR", r.ColorToNative(n[2], n[3], n[4]) | 0x1000000)
  if n[5] then
    r.SetMediaTrackInfo_Value(t, "I_FOLDERDEPTH", n[5])
  end
  r.SetMediaTrackInfo_Value(t, "D_VOL", 0.4 + 0.05 * i)
  r.SetMediaTrackInfo_Value(t, "D_PAN", ((i * 37) % 100 - 50) / 100)
  r.TrackFX_AddByName(t, "ReaEQ", false, -1)
  if i % 2 == 0 then
    r.TrackFX_AddByName(t, "ReaComp", false, -1)
  end
  if i % 3 == 0 then
    r.TrackFX_AddByName(t, "ReaDelay", false, -1)
  end
  if i ~= 4 and i ~= 12 then
    for j = 0, 2 do
      local a = j * 8 + (i % 4) * 2
      local it = r.CreateNewMIDIItemInProj(t, a, a + 6)
      local tk = r.GetActiveTake(it)
      for q = 0, 11 do
        r.MIDI_InsertNote(
          tk,
          false,
          false,
          q * 900,
          q * 900 + 600,
          0,
          48 + (q * 5 + i) % 24,
          50 + q * 6,
          true
        )
      end
      r.MIDI_Sort(tk)
      r.GetSetMediaItemTakeInfo_String(tk, "P_NAME", n[1], true)
      if j == 1 and i == 3 then
        r.SetMediaItemSelected(it, true)
      end
    end
  end
end
-- an audio item on Lead Vocal: a small synthetic WAV
local p = os.getenv("RP_OUT") .. "/tone.wav"
local f = io.open(p, "wb")
local sr, len = 8000, 8000 * 10
f:write(
  "RIFF",
  string.pack("<I4", 36 + len * 2),
  "WAVEfmt ",
  string.pack("<I4I2I2I4I4I2I2", 16, 1, 1, sr, sr * 2, 2, 16),
  "data",
  string.pack("<I4", len * 2)
)
local b = {}
for i = 0, len - 1 do
  local e = math.abs(math.sin(i / len * math.pi * 9)) ^ 2
  b[#b + 1] = string.pack("<i2", math.floor(e * 24000 * math.sin(i * 0.35)))
end
f:write(table.concat(b))
f:close()
local tv = r.GetTrack(0, 11)
local it = r.AddMediaItemToTrack(tv)
local tk = r.AddTakeToMediaItem(it)
r.SetMediaItemTake_Source(tk, r.PCM_Source_CreateFromFile(p))
r.SetMediaItemInfo_Value(it, "D_POSITION", 2)
r.SetMediaItemInfo_Value(it, "D_LENGTH", 10)
r.SetMediaItemInfo_Value(it, "D_FADEINLEN", 0.6)
r.SetMediaItemInfo_Value(it, "D_FADEOUTLEN", 1)
r.GetSetMediaItemTakeInfo_String(tk, "P_NAME", "Lead Vocal_01", true)
for i = 0, 11 do
  if i % 2 == 0 then
    r.CreateTrackSend(r.GetTrack(0, i), r.GetTrack(0, 10))
  end
end
r.SetMediaTrackInfo_Value(r.GetTrack(0, 1), "B_MUTE", 1)
r.SetMediaTrackInfo_Value(r.GetTrack(0, 11), "I_RECARM", 1)
r.SetMediaTrackInfo_Value(r.GetTrack(0, 11), "I_RECMON", 1)
r.SetOnlyTrackSelected(r.GetTrack(0, 2))
r.SetTrackAutomationMode(r.GetTrack(0, 2), 1)
r.AddProjectMarker2(0, false, 8, 0, "Verse", -1, 0)
r.AddProjectMarker2(0, true, 16, 24, "Chorus", -1, 0)
r.GetSet_LoopTimeRange(true, true, 8, 16, false)
r.GetSetRepeat(1)
r.SetEditCurPos(4, false, false)
r.PreventUIRefresh(-1)
if r.GetToggleCommandState(40078) == 0 then
  r.Main_OnCommand(40078, 0)
end
r.Main_OnCommand(40031 + 0 * 0, 0)
r.SetEditCurPos(4, false, false)
r.GetSet_ArrangeView2(0, true, 0, 0, 0, 26)
r.TrackList_AdjustWindows(false)
r.UpdateArrange()
r.Main_OnCommand(40047, 0) -- build missing peaks, so the waveform shows
return r.CountTracks(0)
