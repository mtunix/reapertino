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
-- seconds: a region that goes on for less behind its envelopes was not pulled out. REAPER makes the halves
-- overlap a little when it splits a region
local EDGE = 0.05
-- semitones: what lies at the same place is the same note when it is not further away
local SAME_NOTE = 0.5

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
  for i, round in ipairs(doc.rounds) do
    -- what the file has beside a loop belongs to no round
    local from = max(doc.from - BESIDE, round)
    local to = min(doc.to + BESIDE, round + doc.size - 2 * ONE_PLACE)
    local function time_of(point)
      return track.t0 + (point[1] - 1) * track.dt + round
    end
    -- the points at both ends change no sound, they tell how far the envelopes reach: see
    -- write.is_short. What the ear has not heard yet does not count
    local shows_ends = control.name == "pitch"
    local first_heard, last_heard = from, to
    if not doc.loop then
      first_heard, last_heard = max(from, doc.heard_from or from), min(to, doc.heard_to or to)
    end
    if shows_ends and i == 1 and time_of(line[1]) > first_heard then
      add(first_heard, line[1][2])
    end
    local time_before, value_before
    for _, point in ipairs(line) do
      local time, value = time_of(point), point[2]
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
    if shows_ends and i == #doc.rounds and time_before < last_heard then
      add(last_heard, value_before)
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
  r.GetSetMediaItemTakeInfo_String(doc.tk, sources.HAS_ENDS, "1", true)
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
  r.GetSetMediaItemTakeInfo_String(doc.tk, sources.HAS_ENDS, "", true)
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
-- or in that of the piece that is seen. nil: nothing of it is seen. start, stop: between these places
local function place_to_ask(doc, curve, note, round, start, stop)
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
  if place < start or place > stop then
    local from = max(start, place_of(doc, first + round))
    local to = min(stop, place_of(doc, last + round))
    if to - from > SEEN then
      time = on_frame(F.source_at(doc.now, doc.start, (from + to) / 2) - round)
      place = place_of(doc, time + round)
    end
  end
  if place >= start and place <= stop then
    return place, floor((time - curve.t0) / curve.dt + 0.5) + 1
  end
end

-- Does the region sound like this curve? Asked in the middle of each note, not in the glides: a later
-- version may draw those a little better, that is no change by somebody else. doc: it needs strange,
-- set, notes, tk, len, rate, rounds, now, start
-- first, last: places in the envelopes, only between them it is asked. nil: in all of the region
-- Second value: how many corrected notes were asked, nil: none
function write.is_same(doc, curve, track, first, last)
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
  first, last = first or 0, last or doc.len * doc.rate
  local asked = 0
  track = track or doc.track
  for i = 1, effect.BACK - 1 do
    local control = CONTROLS[i]
    local envelope = effect.envelope(doc.tk, fx, i)
    -- the region was transposed: what was sung is asked from the track
    local wanted = i == effect.PITCH and track.p or curve[control.name]
    for _, round in ipairs(doc.rounds) do
      for k, note in ipairs(doc.notes) do
        local place, frame = place_to_ask(doc, curve, note, round, first, last)
        if place then
          local want, is = control.rest, control.rest
          if busy[k] then
            want = wanted[frame] or control.rest
            asked = asked + 1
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
  return true, asked
end

-- ---------------- Pulled out ----------------
-- The places of the first and the last point of the pitch: as far do the envelopes reach. That holds
-- after a split too, where REAPER takes away what lies beside each half. nil: nobody can tell
local function reach_of(doc)
  local _, has_ends = r.GetSetMediaItemTakeInfo_String(doc.tk, sources.HAS_ENDS, "", false)
  local fx = has_ends ~= "" and effect.find(doc.tk)
  local envelope = fx and effect.envelope(doc.tk, fx, effect.PITCH)
  local count = envelope and r.CountEnvelopePoints(envelope) or 0
  if count < 2 then
    return nil
  end
  local _, first = r.GetEnvelopePoint(envelope, 0)
  local _, last = r.GetEnvelopePoint(envelope, count - 1)
  return first, last
end

-- Does the region play something of the file that its envelopes do not reach? Not when a loop only
-- needs the same round once more: see tune.fill_rounds of reapertino_pitch_tune.lua.
-- Second and third value: from where to where they reach, seconds in the source
function write.is_short(doc)
  local first, last = reach_of(doc)
  if not first then
    return false
  end
  local from = F.source_at(doc.now, doc.start, first)
  local to = F.source_at(doc.now, doc.start, last)
  local wanted_from, wanted_to = doc.from, doc.to
  if doc.loop then
    if to - from > doc.size - EDGE then
      return false
    end
  else
    wanted_from, wanted_to = max(0, wanted_from), min(doc.size, wanted_to)
  end
  return wanted_from < from - EDGE or wanted_to > to + EDGE, from, to
end

-- The ear hears this note again, now to its ends
local function lengthen(note, found, earliest, latest)
  for _, other in ipairs(found) do
    local in_common = min(note.b, other.b) - max(note.a, other.a)
    if in_common > (note.b - note.a) / 2 and abs(other.p - note.p) < SAME_NOTE then
      note.a = max(earliest, min(note.a, other.a))
      note.b = min(latest, max(note.b, other.b))
      return
    end
  end
end

-- The notes of a region, and those the ear has found beside them. Of a note that goes on where the
-- envelopes end maybe only a part was heard when they were written
function write.merge(doc, found)
  local is_short, from, to = write.is_short(doc)
  if is_short then
    from, to = doc.fold(from), doc.fold(to)
    for i, note in ipairs(doc.notes) do
      local goes_on = note.a < from and note.b > from or note.a < to and note.b > to
      if goes_on and not note.own then
        local before, after = doc.notes[i - 1], doc.notes[i + 1]
        lengthen(note, found, before and before.b or 0, after and after.a or doc.size)
      end
    end
  end
  return E.merge(doc.notes, found)
end

-- Corrects the new part of a region that was pulled out, with the settings and the notes it has. found,
-- track: what the ear hears in it now. False: somebody else has changed the envelopes
function write.fill(doc, found, track)
  local first, last = reach_of(doc)
  local curve = E.curve(track, doc.notes, doc.set)
  local is_ours, asked = write.is_same(doc, curve, track, first, last)
  if not is_ours or (asked or 0) == 0 then
    return false
  end
  doc.notes = write.merge(doc, found)
  return write.region(doc, E.curve(track, doc.notes, doc.set), track)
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
