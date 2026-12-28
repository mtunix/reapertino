-- What the effect of Flex Pitch must know when a region is changed without its panel. Both within the undo step of the caller.
-- It stands behind the transposing of REAPER and has to know which pitch reaches it: tune.to(take, semitones) transposes the take, and the envelope "pitch sung" goes along.
-- REAPER turns the sound around but not the envelopes: tune.mirror(item) does it, after the region was reversed.
local r = reaper
local min, max, abs = math.min, math.max, math.abs
local T, kept = {}, {}                           -- kept: envelopes that had to stop at the end of their range, as they were before. So a drag far down and back loses nothing
local function voice(tk) for i = 0, r.TakeFX_GetCount(tk) - 1 do local ok, s = r.TakeFX_GetNamedConfigParm(tk, i, "fx_ident"); if ok and s:find("reapertino_voice", 1, true) then return i end end end
function T.to(tk, semitones)
  local was = r.GetMediaItemTakeInfo_Value(tk, "D_PITCH"); r.SetMediaItemTakeInfo_Value(tk, "D_PITCH", semitones); if abs(semitones - was) < 1e-9 then return end
  local fx = voice(tk); local e = fx and r.TakeFX_GetEnvelope(tk, fx, 1, false); if not e then return end          -- "pitch sung", 0: nothing is sung there
  local id = select(2, r.GetSetMediaItemTakeInfo_String(tk, "GUID", "", false)); local n = r.CountEnvelopePoints(e); local k = kept[id]; if k and (#k.to ~= n or abs(k.at - was) > 1e-6) then k = nil end
  if k then for i = 1, n do if abs(select(3, r.GetEnvelopePoint(e, i - 1)) - k.to[i]) > .01 then k = nil break end end end
  local from, pitch, to, cut = k and k.from or {}, k and k.pitch or was, {}, false
  for i = 1, n do local _, t, v, shape, bend, on = r.GetEnvelopePoint(e, i - 1); if not k then from[i] = v end
    local x = from[i]; if x > 0 then x = x + semitones - pitch; to[i] = max(1, min(127, x)); cut = cut or to[i] ~= x else to[i] = 0 end
    if to[i] ~= v then r.SetEnvelopePoint(e, i - 1, t, to[i], shape, bend, on, true) end end
  r.Envelope_SortPoints(e); kept[id] = cut and {from = from, to = to, pitch = pitch, at = semitones} or nil
end
function T.mirror(it)
  local tk = r.GetActiveTake(it); local fx = tk and not r.TakeIsMIDI(tk) and voice(tk); if not fx then return end
  local len = r.GetMediaItemInfo_Value(it, "D_LENGTH") * r.GetMediaItemTakeInfo_Value(tk, "D_PLAYRATE")
  for p = 0, 3 do local e = r.TakeFX_GetEnvelope(tk, fx, p, false); if e then
    local l, n = {}, r.CountEnvelopePoints(e); for i = 0, n - 1 do local _, t, v = r.GetEnvelopePoint(e, i); l[n - i] = {len - t, v} end
    for i, q in ipairs(l) do r.SetEnvelopePoint(e, i - 1, q[1], q[2], 0, 0, false, true) end r.Envelope_SortPoints(e) end end
  -- the way back leads into the note behind, that one is in front now. Without it the effect gets back a little later, until the panel writes the region anew
  local ok, name = r.TakeFX_GetParamName(tk, fx, 4); local e = ok and name:find("^Way back") and r.TakeFX_GetEnvelope(tk, fx, 4, false)
  if e then r.DeleteEnvelopePointRange(e, -1e9, 1e9); r.SetEnvelopePoint(e, 0, 0, 0, 0, 0, false, false) r.Envelope_SortPoints(e) end
  r.UpdateItemInProject(it)
end
return T
