-- Makes an older REAPER answer like a new one, so that all other files can be written for the
-- present REAPER alone. Loaded first by every module
-- that needs it. It changes the functions of this script only: each script has its own table
-- "reaper". In REAPER 7.78 and newer it does nothing.
-- What is wrong in which version was tried out with the real ones (tests/test_old.py); the changes
-- are in https://www.reaper.fm/whatsnew.txt
local r = reaper
-- global: once per script is enough
if reapertino_compat then
  return reapertino_compat
end
local major, minor = r.GetAppVersion():match("^(%d+)%.(%d+)")
local V = (tonumber(major) or 7) * 1000 + (tonumber(minor) or 999) -- 7.02 is 7002
local C = { version = V }
reapertino_compat = C
if V >= 7078 then
  return C
end
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")

-- before 7.78 notes changed by a script made no undo step, and Undo took back what the user had done before that
local function changed(take)
  local it = r.GetMediaItemTake_Item(take)
  r.MarkTrackItemsDirty(r.GetMediaItem_Track(it), it)
end
for _, name in ipairs({
  "MIDI_SetNote",
  "MIDI_InsertNote",
  "MIDI_DeleteNote",
  "MIDI_SetAllEvts",
  "MIDI_SetCC",
  "MIDI_InsertCC",
  "MIDI_DeleteCC",
  "MIDI_SetCCShape",
  "MIDI_SetTextSysexEvt",
  "MIDI_InsertTextSysexEvt",
  "MIDI_DeleteTextSysexEvt",
  "MIDI_SetEvt",
  "MIDI_InsertEvt",
  "MIDI_DeleteEvt",
}) do
  local real = r[name]
  r[name] = function(take, ...)
    local ok = real(take, ...)
    if ok then
      changed(take)
    end
    return ok
  end
end
-- which notes are selected is part of the step too
local all = r.MIDI_SelectAll
function r.MIDI_SelectAll(take, on)
  all(take, on)
  changed(take)
end
if V >= 7074 then
  return C
end

-- before 7.74 it forgot here that the middle of a control may not be the middle of its values:
-- ReaEQ said 6 dB instead of 0
for _, w in ipairs({ "TrackFX", "TakeFX" }) do
  local real, range = r[w .. "_FormatParamValueNormalized"], r[w .. "_GetParamEx"]
  r[w .. "_FormatParamValueNormalized"] = function(t, fx, p, v, s)
    local _, lo, hi, mid = range(t, fx, p)
    if hi > lo and mid > lo and mid < hi then
      v = ((v <= 0.5 and lo + (mid - lo) * 2 * v or mid + (hi - mid) * (2 * v - 1)) - lo)
        / (hi - lo)
    end
    return real(t, fx, p, v, s or "")
  end
end
-- before 7.74 a new track below the last one of a stack was put outside of it
local command = r.Main_OnCommand
function r.Main_OnCommand(id, flag)
  local up = id == 40001 and r.GetLastTouchedTrack()
  command(id, flag)
  if not up or up == r.GetMasterTrack(0) then
    return
  end
  local d, t =
    r.GetMediaTrackInfo_Value(up, "I_FOLDERDEPTH"),
    r.GetTrack(0, math.floor(r.GetMediaTrackInfo_Value(up, "IP_TRACKNUMBER")))
  if d < 0 and t and r.IsTrackSelected(t) then
    r.SetMediaTrackInfo_Value(up, "I_FOLDERDEPTH", 0)
    r.SetMediaTrackInfo_Value(t, "I_FOLDERDEPTH", d)
  end
end
if V >= 7062 then
  return C
end

-- before 7.62 the output was never muted when asked, and there were no functions for one region or marker
local value = r.GetMediaTrackInfo_Value
function r.GetMediaTrackInfo_Value(t, k)
  if k == "B_MUTE" and t == r.GetMasterTrack(0) then
    return (r.GetMasterMuteSoloFlags() & 1) + 0.0
  end
  return value(t, k)
end
-- before 7.62 locked regions were split and cropped like all others. They leave the selection
-- meanwhile, but not with a marquee: that one does it right, and would be gone when the selection
-- changes
-- at the playhead (the new parts are the selection then), at the locators, crop
local SPLIT = { [40012] = true, [40061] = true, [40508] = true }
local plain, split = r.Main_OnCommand, r.SplitMediaItem
local function locked(it)
  return math.floor(r.GetMediaItemInfo_Value(it, "C_LOCK")) & 1 == 1
end
local function marquee()
  for i = 0, r.CountTracks(0) - 1 do
    if
      select(2, r.GetSetMediaTrackInfo_String(r.GetTrack(0, i), "P_RAZOREDITS", "", false)) ~= ""
    then
      return true
    end
  end
end
function r.SplitMediaItem(it, t)
  if not locked(it) then
    return split(it, t)
  end
end
function r.Main_OnCommand(id, flag)
  if not SPLIT[id] or id ~= 40012 and marquee() then
    return plain(id, flag)
  end
  local n, stay = r.CountSelectedMediaItems(0), {}
  for i = 0, n - 1 do
    local it = r.GetSelectedMediaItem(0, i)
    if locked(it) then
      stay[#stay + 1] = it
    end
  end
  if #stay > 0 and #stay == n then
    return
  end
  for _, it in ipairs(stay) do
    r.SetMediaItemSelected(it, false)
  end
  plain(id, flag)
  if id ~= 40012 then
    for _, it in ipairs(stay) do
      r.SetMediaItemSelected(it, true)
    end
  end
end
if not r.GetRegionOrMarker then
  dofile(HERE .. "reapertino_compat_markers.lua")
end
if V >= 7050 then
  return C
end

-- before 7.50 the end of every undo block, also of one without a name, made an empty step when
-- other regions were selected than before, and Redo was gone.
-- So what is no undo step goes without a block. A script that is still there for a moment gets no step "ReaScript: Run"
function C.view(fn)
  r.PreventUIRefresh(1)
  local ok, res = xpcall(fn, debug.traceback)
  r.PreventUIRefresh(-1)
  r.defer(function() end)
  if not ok then
    error(res, 0)
  end
end
-- ... and REAPER's own "select what lies between the locators" made one too
local command3 = r.Main_OnCommand
function r.Main_OnCommand(id, flag)
  if id ~= 40717 then
    return command3(id, flag)
  end
  local a, b = r.GetSet_LoopTimeRange2(0, false, false, 0, 0, false)
  if b <= a then
    return
  end
  for i = 0, r.CountMediaItems(0) - 1 do
    local it = r.GetMediaItem(0, i)
    local p = r.GetMediaItemInfo_Value(it, "D_POSITION")
    r.SetMediaItemSelected(it, p < b and p + r.GetMediaItemInfo_Value(it, "D_LENGTH") > a)
  end
end

-- before 7.50 it made no undo step when a line was shown, hidden, switched on or off with this
-- function, before 7.19 the function did not know these settings at all. Written into the text of
-- the line it does
local WORD = { VISIBLE = "VIS", ACTIVE = "ACT", ARM = "ARM" }
local info = r.GetSetEnvelopeInfo_String
function r.GetSetEnvelopeInfo_String(e, k, v, set)
  local word = WORD[k]
  if not word or not set and V >= 7019 then
    return info(e, k, v, set)
  end
  local ok, s = r.GetEnvelopeStateChunk(e, "", false)
  local is = ok and s:match("\n" .. word .. " (%d)")
  if not is then
    return false, ""
  end
  if set and is ~= v then
    return r.SetEnvelopeStateChunk(e, (s:gsub("(\n" .. word .. " )%d", "%1" .. v, 1)), false), v
  end
  -- the text of the tempo track says 1 also when it was never shown
  if k == "VISIBLE" and not set and s:match("^<TEMPOENVEX") then
    is = r.GetToggleCommandState(41046) == 1 and "1" or "0"
  end
  return true, is
end
if V >= 7046 then
  return C
end

-- before 7.46 the flag "count the points of the whole loop" of an automation item meant the opposite
local by_time = r.GetEnvelopePointByTimeEx
function r.GetEnvelopePointByTimeEx(e, box, t)
  return by_time(e, box >= 0 and box ~ 0x10000000 or box, t)
end
if V >= 7043 then
  return C
end

-- before 7.43 it did not say how often a track is frozen. The text of a track with big plug-ins is
-- long, so it is read only when its first region or the number of its regions or plug-ins is
-- another
local frozen, value2 = {}, r.GetMediaTrackInfo_Value
function r.GetMediaTrackInfo_Value(t, k)
  if k ~= "I_FREEZECOUNT" then
    return value2(t, k)
  end
  local it = r.GetTrackMediaItem(t, 0)
  local id = r.GetTrackGUID(t)
  local key = r.CountTrackMediaItems(t)
    .. "/"
    .. r.TrackFX_GetCount(t)
    .. "/"
    .. (it and select(2, r.GetSetMediaItemInfo_String(it, "GUID", "", false)) or "")
  local f = frozen[id]
  if not f or f.key ~= key then
    local _, s = r.GetTrackStateChunk(t, "", true)
    local n = 0
    for _ in s:gmatch("\n<FREEZE") do
      n = n + 1
    end
    f = { key = key, n = n + 0.0 }
    frozen[id] = f
  end
  return f.n
end
if V >= 7023 then
  return C
end

-- before 7.23 a tempo change on its way to another bar still counted in the way, with its own tempo
-- and signature: it arrived beside the bar, and a signature could swallow the next one.
-- So a signature is put there anew, together with all changes behind it, for these would slip to
-- other bars meanwhile. A tempo becomes like the one in front of it first
local put = r.SetTempoTimeSigMarker
local function anew(p, i, m, b, bpm, n, d, line)
  local late, from =
    {
      {
        m = m,
        b = b,
        bpm = bpm,
        n = n,
        d = d,
        line = line,
        f = r.GetSetTempoTimeSigMarkerFlag(p, i, 0, false) & ~6,
      },
    },
    math.min(m, (select(3, r.GetTempoTimeSigMarker(p, i))))
  for k = 1, r.CountTempoTimeSigMarkers(p) - 1 do
    local _, _, mk, bk, tempo, nk, dk, ramp = r.GetTempoTimeSigMarker(p, k)
    -- a shortened bar has no number to come back to
    if nk > 0 then
      local _, a, e, n1, d1 = r.TimeMap_GetMeasureInfo(p, mk - 1)
      if math.abs(e - a - n1 * 4 / d1) > 1e-6 then
        r.DeleteTempoTimeSigMarker(p, i)
        return put(p, -1, -1, m, b, bpm, n, d, line)
      end
    end
    if k ~= i and mk >= from and (mk ~= m or math.abs(bk - b) > 1e-7) then
      late[#late + 1] = {
        m = mk,
        b = bk < 1e-6 and 0 or bk,
        bpm = tempo,
        n = math.max(nk, 0),
        d = math.max(dk, 0),
        line = ramp,
        f = r.GetSetTempoTimeSigMarkerFlag(p, k, 0, false) & ~4,
      }
    end
  end
  for k = r.CountTempoTimeSigMarkers(p) - 1, 1, -1 do
    if k == i or select(3, r.GetTempoTimeSigMarker(p, k)) >= from then
      r.DeleteTempoTimeSigMarker(p, k)
    end
  end
  table.sort(late, function(x, y)
    if x.m ~= y.m then
      return x.m < y.m
    end
    return x.b < y.b
  end)
  local ok = true
  for _, x in ipairs(late) do
    ok = put(p, -1, -1, x.m, x.b, x.bpm, x.n, x.d, x.line) and ok
  end
  local first = r.CountTempoTimeSigMarkers(p) - #late
  for k, x in ipairs(late) do
    if x.f > 1 then
      r.GetSetTempoTimeSigMarkerFlag(p, first + k - 1, x.f, true)
    end
  end
  return ok
end
function r.SetTempoTimeSigMarker(p, i, t, m, b, bpm, n, d, line)
  if i > 0 and t < 0 then
    local _, _, m0, b0, own = r.GetTempoTimeSigMarker(p, i)
    local _, _, _, _, before, _, _, ramp = r.GetTempoTimeSigMarker(p, i - 1)
    if m ~= m0 or math.abs(b - b0) > 1e-7 then
      if n > 0 then
        return anew(p, i, m, b, bpm, n, d, line)
      end
      put(p, i, -1, m0, b0 < 1e-6 and 0 or b0, ramp and own or before, 0, 0, false)
    end
  end
  return put(p, i, t, m, b, bpm, n, d, line)
end
if V >= 7019 then
  return C
end

-- before 7.19 a script could not ask for the flags of a tempo change
if not r.GetSetTempoTimeSigMarkerFlag then
  -- one change is "PT time tempo shape signature selected flags" in the text of the tempo line,
  -- what is 0 at the end is missing
  -- the text and which of its lines are changes: kept for the moment in which all of them are asked
  -- one after the other
  local lines, points, at
  local function read()
    local e = r.GetTrackEnvelopeByName(r.GetMasterTrack(0), "Tempo map")
    local ok, s
    if e then
      ok, s = r.GetEnvelopeStateChunk(e, "", false)
    end
    lines, points, at = {}, {}, r.GetProjectStateChangeCount(0)
    if not ok then
      return
    end
    for l in s:gmatch("[^\n]+") do
      lines[#lines + 1] = l
      if l:match("^PT ") then
        points[#points + 1] = #lines
      end
    end
    return e
  end
  for _, name in ipairs({
    "SetTempoTimeSigMarker",
    "DeleteTempoTimeSigMarker",
    "AddTempoTimeSigMarker",
  }) do
    local real = r[name]
    r[name] = function(...)
      lines = nil
      return real(...)
    end
  end
  function r.GetSetTempoTimeSigMarkerFlag(_, i, flag, set)
    -- without a tempo of its own it has the one in front of it, REAPER noticed that only at the
    -- next change
    if set and flag & 2 ~= 0 and i > 0 then
      local _, _, m, b, bpm, n, d, line = r.GetTempoTimeSigMarker(0, i)
      local _, _, _, _, before, _, _, ramp = r.GetTempoTimeSigMarker(0, i - 1)
      if not ramp and bpm ~= before then
        put(0, i, -1, m, b < 1e-6 and 0 or b, before, n, d, line)
        lines = nil
      end
    end
    local e
    if set or i == 0 or not lines or r.GetProjectStateChangeCount(0) ~= at then
      e = read()
    end
    local k = points[i + 1]
    if not k then
      return 0
    end
    local w = {}
    for x in lines[k]:gmatch("%S+") do
      w[#w + 1] = x
    end
    if not set then
      return math.tointeger(tonumber(w[7])) or 0
    end
    for j = 5, 7 do
      w[j] = w[j] or "0"
    end
    w[7] = ("%d"):format(flag)
    lines[k] = table.concat(w, " ")
    r.SetEnvelopeStateChunk(e, table.concat(lines, "\n") .. "\n", false)
    lines = nil
    return flag
  end
end
if V >= 7010 then
  return C
end

-- before 7.10 it knew only the settings of REAPER, not those of the project
local config = r.get_config_var_string
function r.get_config_var_string(k)
  local ok, s = config(k)
  if ok or not r.APIExists("SNM_GetIntConfigVar") then
    return ok, s
  end
  local i = r.SNM_GetIntConfigVar(k, -987654)
  if i ~= -987654 then
    return true, tostring(i)
  end
  local d = r.SNM_GetDoubleConfigVar(k, -987654)
  if d ~= -987654 then
    return true, ("%.14f"):format(d)
  end
  return false, ""
end
-- before 7.03 a script could not say what happens when it is started again while it runs: REAPER asks
if not r.set_action_options then
  r.set_action_options = function() end
end
return C
