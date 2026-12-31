-- Writes a region: the effect, its envelopes and what the take remembers. The caller makes the undo
-- step. A part of reapertino_pitch_region.lua.
--
-- curve is what E.curve gives, track the curve of the ear as the region is heard (read.track).
local part, E, F = ... -- gives another part; the engine for the pitch, and the one for the timing
local effect, find = part("effect"), part("region_find")
local sources, read = part("region_source"), part("region_read")
local r = reaper
local write = {}
local floor, max, min, abs, huge = math.floor, math.max, math.min, math.abs, math.huge
local CONTROLS = effect.CONTROLS

-- seconds beside the region that are written too, for pulling its edges
local BESIDE = 2
-- places in an envelope that are nearer to each other are one
local ONE_PLACE = 1e-7

-- ---------------- The points of an envelope ----------------
local function place_of(doc, source_time)
  return F.place_of(doc.now, doc.start, source_time)
end

-- [number of a note] = is its sound changed?
local function busy_notes(doc)
  local busy = {}
  if doc.set.on then
    for i, note in ipairs(doc.notes) do
      busy[i] = E.busy(doc.set, note)
    end
  end
  return busy
end

local function is_any(busy)
  for _, is_busy in pairs(busy) do
    if is_busy then
      return true
    end
  end
  return false
end

local function does_any_note_have(doc, name)
  for _, note in ipairs(doc.notes) do
    if note[name] then
      return true
    end
  end
  return false
end

-- The values of a control, one for each frame, and the first and the last one that is not at rest
local function values_of(curve, track, control)
  local values, first, last = {}, nil, nil
  for i = 1, track.n do
    local value = control.rest
    -- a glide reaches into the next note, also into one that stays as it was
    local owner = curve.owner[i]
    if owner and (curve.busy[owner] or (curve.shift[i] or 0) ~= 0) then
      if control.name == "pitch" then
        value = track.p[i] or 0
      else
        value = curve[control.name][i] or control.rest
      end
    end
    values[i] = value
    if value ~= control.rest then
      first = first or i
      last = i
    end
  end
  return values, first, last
end

-- The points of one envelope: {{place, value}, ...}
local function points_of(doc, curve, track, control)
  local is_optional = control.name == "form" or control.name == "gain"
  if is_optional and not does_any_note_have(doc, control.name) then
    return {}
  end
  local values, first, last = values_of(curve, track, control)
  if not first then
    return {}
  end
  -- with the rest beside them: between two notes it takes two points, not a slope
  first, last = max(1, first - 1), min(track.n, last + 1)
  local line = E.points(values, first, last, control.beside)

  local points = {}
  local function add(source_time, value)
    local place, before = place_of(doc, source_time), points[#points]
    if not before or place > before[1] + ONE_PLACE then
      points[#points + 1] = { place, floor(value * control.steps + 0.5) / control.steps }
    end
  end
  for _, round in ipairs(doc.rounds) do
    local from, to = doc.from - BESIDE, doc.to + BESIDE
    if doc.loop then
      -- what the file has beside the loop belongs to no round
      from, to = max(from, round), min(to, round + doc.size - 2 * ONE_PLACE)
    end
    local time_before, value_before
    for _, point in ipairs(line) do
      local time, value = track.t0 + (point[1] - 1) * track.dt + round, point[2]
      -- a long note may begin and end far beside the region: where the line crosses the limit it gets
      -- a point
      local function add_crossing(limit)
        if time_before and time_before < limit and time > limit then
          local gone = (limit - time_before) / (time - time_before)
          add(limit, value_before + (value - value_before) * gone)
        end
      end
      add_crossing(from)
      add_crossing(to)
      if time >= from and time <= to then
        add(time, value)
      end
      time_before, value_before = time, value
    end
  end
  return points
end

-- The points of "way back": straight lines to 0, which stand at 1 where the glide begins. So the
-- effect knows from value and slope how much time is left, at any speed of the region
local function way_back(doc, curve)
  local points = {}
  for _, round in ipairs(doc.rounds) do
    for _, way in ipairs(curve.back) do
      local first, glide, last = way[1], way[2], way[3]
      local function time_of(frame)
        return curve.t0 + (frame - 1) * curve.dt + round
      end
      local before = place_of(doc, time_of(first - 1))
      local from, to = place_of(doc, time_of(first)), place_of(doc, time_of(last))
      local last_place = points[#points] and points[#points][1] or -huge
      local start = time_of(first)
      if
        (not doc.loop or round <= start and start < round + doc.size)
        and start > doc.from - BESIDE
        and start < doc.to + BESIDE
        and from > before + ONE_PLACE
        and to > from + ONE_PLACE
        and before > last_place - ONE_PLACE
      then
        if before > last_place + ONE_PLACE then
          points[#points + 1] = { before, 0 }
        end
        local steps = CONTROLS[effect.BACK].steps
        local value = (last - first) / (last - glide)
        points[#points + 1] = { from, floor(value * steps + 0.5) / steps }
        points[#points + 1] = { to, 0 }
      end
    end
  end
  return points
end

-- ---------------- Writing ----------------
local function mark_changed(doc)
  r.MarkTrackItemsDirty(r.GetMediaItemTrack(doc.it), doc.it)
  r.UpdateItemInProject(doc.it)
end

local function remember(doc, text)
  r.GetSetMediaItemTakeInfo_String(doc.tk, sources.MEMORY, text, true)
end

-- the effect and its envelopes. True, or false and why not
local function write_effect(doc, curve, track)
  if not is_any(curve.busy) then
    effect.remove(doc.tk)
    return true
  end
  local fx = effect.find(doc.tk) or effect.add(doc.tk)
  if not fx then
    return false, "The effect ReaPertino Voice is missing. Install ReaPertino again."
  end
  for i, control in ipairs(CONTROLS) do
    local points
    if i == effect.BACK then
      points = way_back(doc, curve)
    else
      points = points_of(doc, curve, track, control)
    end
    local envelope = effect.envelope(doc.tk, fx, i, #points > 0)
    if envelope then
      effect.write_points(envelope, points, control.rest)
      r.GetSetEnvelopeInfo_String(envelope, "VISIBLE", "0", true)
    end
    if #points == 0 then
      effect.set_to_rest(doc.tk, fx, i)
    end
  end
  return true
end

-- True, or false and why not
function write.region(doc, curve, track)
  local why = read.blocked(doc)
  if why then
    return false, why
  end
  curve.busy = busy_notes(doc)
  local ok, fault = write_effect(doc, curve, track)
  if not ok then
    return false, fault
  end
  local origin = ("tune=%.6f|part=%s|"):format(doc.tune, sources.part_text(doc.part))
  doc.text = origin .. E.text(doc.set, doc.notes)
  remember(doc, doc.text)
  doc.changed, doc.strange = false, nil
  mark_changed(doc)
  return true
end

-- As it was before Flex Pitch. False: there was nothing to do, or it is not possible and why
function write.clear(doc)
  local why = read.blocked(doc)
  if why then
    return false, why
  end
  local had_effect = effect.remove(doc.tk)
  if not doc.text and not had_effect then
    return false
  end
  remember(doc, "")
  doc.text, doc.notes, doc.set, doc.changed = nil, nil, E.defaults(), false
  mark_changed(doc)
  return true
end

-- ---------------- Does it sound like this? ----------------
-- how far each control may be beside what it should be
local MAY_DIFFER = { 0.06, 0.5, 0.2, 0.2 }
-- seconds: of a note at the edge of the region so much must be seen
local SEEN = 0.2

-- Where in an envelope a note is asked, and the frame of the curve that belongs to it: in its middle,
-- or in that of the piece that is seen. nil: nothing of it is seen
local function place_to_ask(doc, curve, note, round, size)
  -- asked beside a frame, a hole in the voice next to it would count as well
  local function on_frame(time)
    return curve.t0 + floor((time - curve.t0) / curve.dt + 0.5) * curve.dt
  end
  local first, last = doc.heard(note)
  if last <= first then
    return
  end
  local time = on_frame((first + last) / 2)
  local place = place_of(doc, time + round)
  if place < 0 or place > size then
    local from = max(0, place_of(doc, first + round))
    local to = min(size, place_of(doc, last + round))
    if to - from > SEEN then
      time = on_frame(F.source_at(doc.now, doc.start, (from + to) / 2) - round)
      place = place_of(doc, time + round)
    end
  end
  if place >= 0 and place <= size then
    return place, floor((time - curve.t0) / curve.dt + 0.5) + 1
  end
end

-- Does the region sound like this curve? Asked in the middle of each note, not in the glides: a later
-- version may draw those a little better, that is no change by somebody else. doc: it needs strange,
-- set, notes, tk, len, rate, rounds, now, start
function write.is_same(doc, curve, track)
  if doc.strange then
    return false -- it plays another file
  end
  local busy = busy_notes(doc)
  local fx = effect.find(doc.tk)
  if not fx or not is_any(busy) then
    return not fx == not is_any(busy)
  end
  if not r.TakeFX_GetEnabled(doc.tk, fx) then
    return true -- switched off by somebody: not ours to say
  end
  local size = doc.len * doc.rate
  track = track or doc.track
  for i = 1, effect.BACK - 1 do
    local control = CONTROLS[i]
    local envelope = effect.envelope(doc.tk, fx, i)
    -- the region was transposed: what was sung is asked from the track
    local wanted = i == effect.PITCH and track.p or curve[control.name]
    for _, round in ipairs(doc.rounds) do
      for k, note in ipairs(doc.notes) do
        local place, frame = place_to_ask(doc, curve, note, round, size)
        if place then
          local want, is = control.rest, control.rest
          if busy[k] then
            want = wanted[frame] or control.rest
          end
          if envelope then
            _, is = r.Envelope_Evaluate(envelope, place, 0, 0)
          end
          local is_unknown = i == effect.PITCH and busy[k] and not wanted[frame]
          if not is_unknown and abs(is - want) > MAY_DIFFER[i] then
            return false
          end
        end
      end
    end
  end
  return true
end

-- ---------------- When Flex Time moves something ----------------
-- The envelopes go along, within the same undo step: before(items) is called first, follow(what it
-- gave) when the timing was changed

function write.before(items)
  local docs = {}
  for _, item in ipairs(items) do
    local take = find.is_alive(item, "MediaItem*") and r.GetActiveTake(item)
    if take and effect.find(take) then
      docs[item] = read.region(item)
    end
  end
  return docs
end

function write.follow(before)
  for item, old in pairs(before) do
    local doc = read.region(item)
    local fx = doc and doc.tk == old.tk and effect.find(doc.tk)
    if fx then
      for i, control in ipairs(CONTROLS) do
        local envelope = effect.envelope(doc.tk, fx, i)
        if envelope then
          local points = effect.read_points(envelope)
          for _, point in ipairs(points) do
            point[1] = place_of(doc, F.source_at(old.now, old.start, point[1]))
          end
          table.sort(points, function(a, b)
            return a[1] < b[1]
          end)
          effect.write_points(envelope, points, control.rest)
        end
      end
      r.UpdateItemInProject(item)
    end
  end
end

return write
