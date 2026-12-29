-- When a region with Flex Pitch is changed without its panel, the envelopes of the effect must go
-- along. Both functions work within the undo step of the caller:
--
--   tune.to(take, semitones)   transposes the take, as REAPER does it. The effect stands behind that and
--                              has to know which pitch reaches it: "pitch sung" goes along
--   tune.mirror(item)          after the region was reversed: REAPER turns the sound around, but not the
--                              envelopes
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
local effect = dofile(HERE .. "reapertino_pitch_effect.lua")
local min, max, abs = math.min, math.max, math.abs
local tune = {}

-- notes the effect knows
local LOWEST, HIGHEST = 1, 127

-- ---------------- Transposing ----------------
-- [GUID of a take]: an envelope that had to stop at the end of its range, as it was before. So a drag
-- far down and back loses nothing:
--   from    the values as they were
--   pitch   and how the take was transposed then
--   to, at  the same for what was written
local kept = {}

local function guid_of(take)
  local _, guid = r.GetSetMediaItemTakeInfo_String(take, "GUID", "", false)
  return guid
end

-- what was kept of this envelope, when nobody has changed it since. transposed: the take now
local function kept_values(take, points, transposed)
  local memory = kept[guid_of(take)]
  if not memory or #memory.to ~= #points or abs(memory.at - transposed) > 1e-6 then
    return nil
  end
  for i, point in ipairs(points) do
    if abs(point[2] - memory.to[i]) > 0.01 then
      return nil
    end
  end
  return memory
end

function tune.to(take, semitones)
  local before = r.GetMediaItemTakeInfo_Value(take, "D_PITCH")
  r.SetMediaItemTakeInfo_Value(take, "D_PITCH", semitones)
  if abs(semitones - before) < 1e-9 then
    return
  end
  local fx = effect.find(take)
  local envelope = fx and effect.envelope(take, fx, effect.PITCH)
  if not envelope then
    return
  end
  local points = effect.read_points(envelope)
  local memory = kept_values(take, points, before)
  local from, pitch = {}, before
  if memory then
    from, pitch = memory.from, memory.pitch
  else
    for i, point in ipairs(points) do
      from[i] = point[2]
    end
  end

  local to, is_cut = {}, false
  for i = 1, #points do
    to[i] = 0 -- nothing is sung there
    if from[i] > 0 then
      local wanted = from[i] + semitones - pitch
      to[i] = max(LOWEST, min(HIGHEST, wanted))
      is_cut = is_cut or to[i] ~= wanted
    end
    local _, place, value, shape, tension, is_selected = r.GetEnvelopePoint(envelope, i - 1)
    if to[i] ~= value then
      r.SetEnvelopePoint(envelope, i - 1, place, to[i], shape, tension, is_selected, true)
    end
  end
  r.Envelope_SortPoints(envelope)
  kept[guid_of(take)] = is_cut and { from = from, pitch = pitch, to = to, at = semitones } or nil
end

-- ---------------- Reversing ----------------
local function mirror_envelope(envelope, size)
  local points = effect.read_points(envelope)
  local count = #points
  for i = 1, count do
    local point = points[count + 1 - i]
    r.SetEnvelopePoint(envelope, i - 1, size - point[1], point[2], 0, 0, false, true)
  end
  r.Envelope_SortPoints(envelope)
end

function tune.mirror(item)
  local take = r.GetActiveTake(item)
  local fx = take and not r.TakeIsMIDI(take) and effect.find(take)
  if not fx then
    return
  end
  local size = r.GetMediaItemInfo_Value(item, "D_LENGTH")
    * r.GetMediaItemTakeInfo_Value(take, "D_PLAYRATE")
  for i = 1, effect.BACK - 1 do
    local envelope = effect.envelope(take, fx, i)
    if envelope then
      mirror_envelope(envelope, size)
    end
  end
  -- The way back leads into the note behind, and that one is in front now. Without it the effect gets
  -- back a little later, until the panel writes the region anew
  local envelope = effect.envelope(take, fx, effect.BACK)
  if envelope then
    r.DeleteEnvelopePointRange(envelope, -1e9, 1e9)
    r.SetEnvelopePoint(envelope, 0, 0, 0, 0, 0, false, false)
    r.Envelope_SortPoints(envelope)
  end
  r.UpdateItemInProject(item)
end

return tune
