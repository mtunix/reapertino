-- When a region with Flex Pitch is changed without its panel, the envelopes of the effect must go
-- along. All functions work within the undo step of the caller:
--
--   tune.to(take, semitones)   transposes the take, as REAPER does it. The effect stands behind that and
--                              has to know which pitch reaches it: "pitch sung" goes along
--   tune.mirror(item)          after the region was reversed: REAPER turns the sound around, but not the
--                              envelopes
--   tune.loop(item, one_round) after the region was looped: REAPER repeats the sound, but not the
--                              envelopes
--   tune.unloop(item)          after that was taken back
--   tune.changed_items()       all regions with Flex Pitch, when something has changed in the project
--   tune.fill_rounds(item)     after a looped region was pulled out behind the end of its file
-- The last two are for reapertino_pitch_pulled.lua
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
local effect = dofile(HERE .. "reapertino_pitch_effect.lua")
local min, max, abs = math.min, math.max, math.abs
local tune = {}

local LINEAR = 0
-- all of an envelope, seconds
local ENDLESS = 1e9
-- seconds: two points so close to each other are a jump, less than one sample
local JUMP = 1e-5
-- what the envelopes do behind a region while it is looped: "transposed=<semitones>",
-- then "<number of the control>:<place>:<value>" for each point
local BEHIND_LOOP = "P_EXT:reapertino_pitch_behind"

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
  r.GetSetMediaItemTakeInfo_String(take, BEHIND_LOOP, "", true) -- that is in front now
  r.UpdateItemInProject(item)
end

-- ---------------- Looping ----------------
-- times: how the region plays its source, with stretch markers too, in the time of the envelopes
--   size        seconds of the source, one round
--   source_of   place in an envelope -> seconds of the source, which go on behind its end
--   place_of    the other way round
--   from, to    of the source: where the region begins and ends
local function times_of(take, length)
  -- the envelopes know nothing about stretch markers
  local flex = dofile(HERE .. "reapertino_flex_engine.lua")
  local markers = flex.markers(take, length)
  local start = r.GetMediaItemTakeInfo_Value(take, "D_STARTOFFS")
  local times = { size = r.GetMediaSourceLength(r.GetMediaItemTake_Source(take)) }
  function times.source_of(place)
    return flex.source_at(markers, start, place)
  end
  function times.place_of(time)
    return flex.place_of(markers, start, time)
  end
  times.from, times.to = times.source_of(0), times.source_of(length)
  return times
end

-- Writes what the envelope does in the round that begins at times.from into all behind it
local function repeat_envelope(envelope, times)
  local points, round = {}, {}
  for _, point in ipairs(effect.read_points(envelope)) do
    local time = times.source_of(point[1])
    if time < times.from then
      points[#points + 1] = point
    elseif time > times.from + JUMP and time < times.from + times.size - JUMP then
      round[#round + 1] = { time, point[2] }
    end
  end
  local function value_at(time)
    local _, value = r.Envelope_Evaluate(envelope, times.place_of(time), 0, 0)
    return value
  end
  local first, last = value_at(times.from), value_at(times.from + times.size - JUMP)
  table.insert(round, 1, { times.from, first })
  round[#round + 1] = { times.from + times.size - JUMP, last }

  local beside = 0
  while times.from + beside < times.to do
    for _, point in ipairs(round) do
      points[#points + 1] = { times.place_of(point[1] + beside), point[2] }
    end
    beside = beside + times.size
  end
  effect.write_points(envelope, points, first)
end

local function each_envelope(take, fx, change)
  for i, control in ipairs(effect.CONTROLS) do
    local envelope = effect.envelope(take, fx, i)
    if envelope then
      change(envelope, control, i)
    end
  end
end

-- the audio take of a region, the number of the effect in it, and how long the region is in the time
-- of the envelopes. nil: no Flex Pitch here
local function find_voice(item)
  local take = r.GetActiveTake(item)
  local fx = take and not r.TakeIsMIDI(take) and effect.find(take)
  if fx then
    local rate = r.GetMediaItemTakeInfo_Value(take, "D_PLAYRATE")
    return take, fx, r.GetMediaItemInfo_Value(item, "D_LENGTH") * rate
  end
end

-- one_round: how long the region was before, seconds
function tune.loop(item, one_round)
  local take, fx, length = find_voice(item)
  if not take then
    return
  end
  local times = times_of(take, length)
  if times.size <= 2 * JUMP then
    return
  end
  local behind = one_round * r.GetMediaItemTakeInfo_Value(take, "D_PLAYRATE")
  local words = { ("transposed=%.6f"):format(r.GetMediaItemTakeInfo_Value(take, "D_PITCH")) }
  each_envelope(take, fx, function(envelope, _, i)
    local _, value = r.Envelope_Evaluate(envelope, behind, 0, 0)
    words[#words + 1] = ("%d:%.6f:%.6f"):format(i, behind, value)
    for _, point in ipairs(effect.read_points(envelope)) do
      if point[1] > behind then
        words[#words + 1] = ("%d:%.6f:%.6f"):format(i, point[1], point[2])
      end
    end
    repeat_envelope(envelope, times)
  end)
  r.GetSetMediaItemTakeInfo_String(take, BEHIND_LOOP, table.concat(words, " "), true)
  r.UpdateItemInProject(item)
end

-- behind the region stands again what stood there: its end may be dragged to the right
function tune.unloop(item)
  local take, fx, length = find_voice(item)
  if not take then
    return
  end
  local _, text = r.GetSetMediaItemTakeInfo_String(take, BEHIND_LOOP, "", false)
  local transposed_then = tonumber(text:match("^transposed=(%S+)")) or 0
  local semitones = r.GetMediaItemTakeInfo_Value(take, "D_PITCH") - transposed_then
  local behind = {}
  for i, time, value in text:gmatch("(%d+):(%S+):(%S+)") do
    i = tonumber(i)
    behind[i] = behind[i] or {}
    table.insert(behind[i], { tonumber(time), tonumber(value) })
    -- the end of the round. The last one of a loop may be shorter: there the rest is right already
    length = behind[i][1][1]
  end
  each_envelope(take, fx, function(envelope, control, i)
    local _, last = r.Envelope_Evaluate(envelope, length - JUMP, 0, 0)
    local function add(time, value)
      r.InsertEnvelopePoint(envelope, time, value, LINEAR, 0, false, true)
    end
    r.DeleteEnvelopePointRange(envelope, length - JUMP, ENDLESS)
    add(length - JUMP, last)
    -- an envelope that was made while the region was looped has nothing there
    for _, point in ipairs(behind[i] or { { length, control.rest } }) do
      local value = point[2]
      if i == effect.PITCH and value > 0 then
        value = max(LOWEST, min(HIGHEST, value + semitones)) -- transposed in the loop, see tune.to
      end
      add(point[1], value)
    end
    r.Envelope_SortPoints(envelope)
  end)
  r.GetSetMediaItemTakeInfo_String(take, BEHIND_LOOP, "", true)
  r.UpdateItemInProject(item)
end

-- ---------------- Pulled out ----------------
-- Where the round begins that has to be repeated from now on, nil: the envelopes reach to the end of
-- the region. The points themselves tell it: when the region goes on one round behind a point, there
-- has to be one as well
local function last_round(envelope, times)
  local points = effect.read_points(envelope)
  local last = times.source_of(points[#points][1])
  for _, point in ipairs(points) do
    local time = times.source_of(point[1])
    if time + times.size > last + JUMP / 2 then
      local is_missing = time + times.size < times.to - JUMP
      return is_missing and max(times.from, time) or nil
    end
  end
end

-- [item]: its length and how many points there were at the last look
local looked_at = {}

function tune.fill_rounds(item)
  if r.GetMediaItemInfo_Value(item, "B_LOOPSRC") == 0 then
    return
  end
  local take, fx, length = find_voice(item)
  local envelope = take and effect.envelope(take, fx, effect.PITCH)
  if not envelope or r.CountEnvelopePoints(envelope) < 2 then
    return
  end
  local seen = ("%.9f %d"):format(length, r.CountEnvelopePoints(envelope))
  if looked_at[item] == seen then
    return
  end
  looked_at[item] = seen
  local times = times_of(take, length)
  if times.size <= 2 * JUMP then
    return
  end
  times.from = last_round(envelope, times)
  if times.from then
    each_envelope(take, fx, function(any_envelope)
      repeat_envelope(any_envelope, times)
    end)
    r.UpdateItemInProject(item)
  end
end

local project_seen, changes_seen

-- A list of items, or nil: nothing has changed since the last call
function tune.changed_items()
  local project, changes = r.EnumProjects(-1), r.GetProjectStateChangeCount(0)
  if project == project_seen and changes == changes_seen then
    return nil
  end
  if project ~= project_seen then
    looked_at = {}
  end
  project_seen, changes_seen = project, changes
  local items = {}
  for i = 0, r.CountMediaItems(0) - 1 do
    local item = r.GetMediaItem(0, i)
    if find_voice(item) then
      items[#items + 1] = item
    end
  end
  return items
end

return tune
