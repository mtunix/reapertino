-- Transposes a take. The effect of Flex Pitch stands behind the transposing of REAPER and has to know which pitch reaches it: that envelope goes along, in the same undo step.
local r = reaper
return function(tk, semitones)
  local by = semitones - r.GetMediaItemTakeInfo_Value(tk, "D_PITCH"); r.SetMediaItemTakeInfo_Value(tk, "D_PITCH", semitones); if math.abs(by) < 1e-9 then return end
  for i = 0, r.TakeFX_GetCount(tk) - 1 do local ok, s = r.TakeFX_GetNamedConfigParm(tk, i, "fx_ident")
    if ok and s:find("reapertino_voice", 1, true) then local e = r.TakeFX_GetEnvelope(tk, i, 1, false)          -- "pitch sung", 0: nothing is sung there
      if e then for k = 0, r.CountEnvelopePoints(e) - 1 do local _, t, v, shape, bend, on = r.GetEnvelopePoint(e, k); if v > 0 then r.SetEnvelopePoint(e, k, t, math.max(1, math.min(127, v + by)), shape, bend, on, true) end end r.Envelope_SortPoints(e) end
      return end end
end
