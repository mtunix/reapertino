-- The effect of Flex Pitch in a take, and its envelopes: effects/reapertino_voice.jsfx, "ReaPertino
-- Voice". It is the first effect of the take. Without envelopes it gives the sound back as it is.
--
-- An envelope point stands at (project time - start of the region) x play rate of the take. Envelopes
-- know nothing about stretch markers.
local r = reaper
local effect = {}

local NAME, IDENT = "JS:ReaPertino/reapertino_voice.jsfx", "reapertino_voice"
local FIRST = -1000 -- the place of a new effect: in front of all others

-- The controls of the effect in their order. Projects depend on it, never change it:
--   name      as in the curve of the engine (reapertino_pitch_curve.lua)
--   rest      the value that changes nothing
--   beside    how far a line may be from the curve
--   steps     steps of the values in one, short numbers make a small project
-- "pitch" is the note that was sung. It only tells the effect where to look for the next period, which
-- it finds itself: a seventh of a semitone beside it changes nothing. "back" is the way back to a note
-- that stays as it was sung, see way_back in reapertino_pitch_region_write.lua
effect.CONTROLS = {
  { name = "shift", rest = 0, beside = 0.012, steps = 1000 }, -- semitones
  { name = "pitch", rest = 0, beside = 0.15, steps = 100 }, -- MIDI note, 0: nothing is sung
  { name = "form", rest = 0, beside = 0.02, steps = 1000 }, -- semitones
  { name = "gain", rest = 0, beside = 0.05, steps = 100 }, -- dB
  { name = "back", rest = 0, beside = 0, steps = 1000 },
}
effect.SHIFT, effect.PITCH, effect.BACK = 1, 2, 5 -- numbers of controls

-- the number of the effect in the take, or nil
function effect.find(take)
  for i = 0, r.TakeFX_GetCount(take) - 1 do
    local ok, ident = r.TakeFX_GetNamedConfigParm(take, i, "fx_ident")
    if ok and ident:find(IDENT, 1, true) then
      return i
    end
  end
end

-- nil: it is not installed
function effect.add(take)
  local fx = r.TakeFX_AddByName(take, NAME, FIRST)
  if fx < 0 then
    return nil
  end
  r.TakeFX_SetOpen(take, fx, false)
  return fx
end

-- true when there was one
function effect.remove(take)
  local fx = effect.find(take)
  if fx then
    r.TakeFX_Delete(take, fx)
  end
  return fx ~= nil
end

-- An effect that was loaded before an update has no "way back" yet. There REAPER's own bypass stands
-- at that place
function effect.has_control(take, fx, control)
  if control < effect.BACK then
    return true
  end
  local _, name = r.TakeFX_GetParamName(take, fx, control - 1)
  return (name or ""):find("^Way back") ~= nil
end

-- the envelope of a control, or nil. make: a new one when there is none
function effect.envelope(take, fx, control, make)
  if not effect.has_control(take, fx, control) then
    return nil
  end
  return r.TakeFX_GetEnvelope(take, fx, control - 1, make or false)
end

-- sets a control that has no envelope to rest. Only when it is not there: half a second after a control
-- was set REAPER adds an undo step of its own, "Edit FX parameter", unless the caller has made one
function effect.set_to_rest(take, fx, control)
  local rest = effect.CONTROLS[control].rest
  if effect.has_control(take, fx, control) and r.TakeFX_GetParam(take, fx, control - 1) ~= rest then
    r.TakeFX_SetParam(take, fx, control - 1, rest)
  end
end

-- all points of an envelope: {{place, value}, ...}
function effect.read_points(envelope)
  local points = {}
  for i = 0, r.CountEnvelopePoints(envelope) - 1 do
    local _, place, value = r.GetEnvelopePoint(envelope, i)
    points[#points + 1] = { place, value }
  end
  return points
end

-- writes these points instead of all that are there. rest: the value when there are none
function effect.write_points(envelope, points, rest)
  local LINEAR = 0
  r.DeleteEnvelopePointRange(envelope, -1e9, 1e9)
  if #points == 0 then
    points = { { 0, rest } }
  end
  local first = 1
  -- REAPER always leaves one point
  if r.CountEnvelopePoints(envelope) > 0 then
    r.SetEnvelopePoint(envelope, 0, points[1][1], points[1][2], LINEAR, 0, false, true)
    first = 2
  end
  for i = first, #points do
    r.InsertEnvelopePoint(envelope, points[i][1], points[i][2], LINEAR, 0, false, true)
  end
  r.Envelope_SortPoints(envelope)
end

return effect
