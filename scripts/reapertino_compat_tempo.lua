-- Repairs for tempo and time signature changes in REAPER before 7.23. Loaded by
-- reapertino_compat.lua. A "change" is one entry in REAPER's list of tempo and time signature
-- markers. Its place is a bar and a beat in it.
local r = reaper

-- the function of REAPER itself
local set_change = r.SetTempoTimeSigMarker

-- the bits of GetSetTempoTimeSigMarkerFlag
local STARTS_NEW_BAR = 1
local SETS_NO_TEMPO = 2
local ALLOWS_PARTIAL_BAR = 4 -- the bar before it may be cut short

-- beats come back with rounding errors
local function clean_beat(beat)
  return beat < 1e-6 and 0 or beat
end

-- ---------------- Moving a change to another bar ----------------

-- A shortened bar in front of this one has no number to come back to
local function is_behind_shortened_bar(project, bar)
  local _, from, to, beats, note_value = r.TimeMap_GetMeasureInfo(project, bar - 1)
  return math.abs(to - from - beats * 4 / note_value) > 1e-6
end

-- Moves a time signature: puts it there anew, together with all changes behind it, for these would
-- slip to other bars meanwhile. moved: the change with its new values, {bar, beat, tempo, beats,
-- note_value, linear}
local function move_signature(project, index, moved)
  local _, _, old_bar = r.GetTempoTimeSigMarker(project, index)
  local first_bar = math.min(moved.bar, old_bar)
  local function flag_of(i)
    return r.GetSetTempoTimeSigMarkerFlag(project, i, 0, false)
  end
  local function put(change)
    return set_change(
      project,
      -1,
      -1,
      change.bar,
      change.beat,
      change.tempo,
      change.beats,
      change.note_value,
      change.linear
    )
  end

  moved.flag = flag_of(index) & ~(SETS_NO_TEMPO | ALLOWS_PARTIAL_BAR)
  local changes = { moved }
  for i = 1, r.CountTempoTimeSigMarkers(project) - 1 do
    local _, _, bar, beat, tempo, beats, note_value, linear = r.GetTempoTimeSigMarker(project, i)
    if beats > 0 and is_behind_shortened_bar(project, bar) then
      r.DeleteTempoTimeSigMarker(project, index)
      return put(moved)
    end
    local is_replaced = bar == moved.bar and math.abs(beat - moved.beat) <= 1e-7
    if i ~= index and bar >= first_bar and not is_replaced then
      changes[#changes + 1] = {
        bar = bar,
        beat = clean_beat(beat),
        tempo = tempo,
        beats = math.max(beats, 0),
        note_value = math.max(note_value, 0),
        linear = linear,
        flag = flag_of(i) & ~ALLOWS_PARTIAL_BAR,
      }
    end
  end

  for i = r.CountTempoTimeSigMarkers(project) - 1, 1, -1 do
    local _, _, bar = r.GetTempoTimeSigMarker(project, i)
    if i == index or bar >= first_bar then
      r.DeleteTempoTimeSigMarker(project, i)
    end
  end
  table.sort(changes, function(a, b)
    if a.bar ~= b.bar then
      return a.bar < b.bar
    end
    return a.beat < b.beat
  end)
  local ok = true
  for _, change in ipairs(changes) do
    ok = put(change) and ok
  end
  local first_index = r.CountTempoTimeSigMarkers(project) - #changes
  for i, change in ipairs(changes) do
    -- the first bit is set already
    if change.flag > STARTS_NEW_BAR then
      r.GetSetTempoTimeSigMarkerFlag(project, first_index + i - 1, change.flag, true)
    end
  end
  return ok
end

-- A change on its way to another bar still counted in the way, with its own tempo and signature: it
-- arrived beside the bar, and a signature could swallow the next one
function r.SetTempoTimeSigMarker(project, index, time, bar, beat, tempo, beats, note_value, linear)
  if index > 0 and time < 0 then
    local _, _, old_bar, old_beat, own_tempo = r.GetTempoTimeSigMarker(project, index)
    local _, _, _, _, tempo_before, _, _, linear_before =
      r.GetTempoTimeSigMarker(project, index - 1)
    if bar ~= old_bar or math.abs(beat - old_beat) > 1e-7 then
      if beats > 0 then
        return move_signature(project, index, {
          bar = bar,
          beat = beat,
          tempo = tempo,
          beats = beats,
          note_value = note_value,
          linear = linear,
        })
      end
      -- a tempo becomes like the one in front of it first
      local neutral_tempo = linear_before and own_tempo or tempo_before
      set_change(project, index, -1, old_bar, clean_beat(old_beat), neutral_tempo, 0, 0, false)
    end
  end
  return set_change(project, index, time, bar, beat, tempo, beats, note_value, linear)
end

-- ---------------- The flags of a change, before 7.19 ----------------

if r.GetSetTempoTimeSigMarkerFlag then
  return
end

-- They are in the text of the tempo line. One change is "PT time tempo shape signature selected
-- flags" there, and what is 0 at the end is missing.
-- The text and the numbers of the lines that are changes are kept, for the moment in which all of
-- them are asked one after the other
local lines, change_lines, read_at

local function read_tempo_line()
  local envelope = r.GetTrackEnvelopeByName(r.GetMasterTrack(0), "Tempo map")
  lines, change_lines, read_at = {}, {}, r.GetProjectStateChangeCount(0)
  if not envelope then
    return nil
  end
  local ok, text = r.GetEnvelopeStateChunk(envelope, "", false)
  if not ok then
    return nil
  end
  for line in text:gmatch("[^\n]+") do
    lines[#lines + 1] = line
    if line:match("^PT ") then
      change_lines[#change_lines + 1] = #lines
    end
  end
  return envelope
end

for _, name in ipairs({
  "SetTempoTimeSigMarker",
  "DeleteTempoTimeSigMarker",
  "AddTempoTimeSigMarker",
}) do
  local original = r[name]
  r[name] = function(...)
    lines = nil
    return original(...)
  end
end

-- A change without a tempo of its own has the one in front of it. REAPER noticed that only at the
-- next change
local function take_over_tempo_before(index)
  local _, _, bar, beat, tempo, beats, note_value, linear = r.GetTempoTimeSigMarker(0, index)
  local _, _, _, _, tempo_before, _, _, linear_before = r.GetTempoTimeSigMarker(0, index - 1)
  if not linear_before and tempo ~= tempo_before then
    set_change(0, index, -1, bar, clean_beat(beat), tempo_before, beats, note_value, linear)
    lines = nil
  end
end

function r.GetSetTempoTimeSigMarkerFlag(_, index, flag, set)
  if set and flag & SETS_NO_TEMPO ~= 0 and index > 0 then
    take_over_tempo_before(index)
  end
  local envelope
  if set or index == 0 or not lines or r.GetProjectStateChangeCount(0) ~= read_at then
    envelope = read_tempo_line()
  end
  local line_number = change_lines[index + 1]
  if not line_number then
    return 0
  end
  local fields = {}
  for field in lines[line_number]:gmatch("%S+") do
    fields[#fields + 1] = field
  end
  if not set then
    return math.tointeger(tonumber(fields[7])) or 0
  end
  for i = 5, 7 do
    fields[i] = fields[i] or "0"
  end
  fields[7] = ("%d"):format(flag)
  lines[line_number] = table.concat(fields, " ")
  r.SetEnvelopeStateChunk(envelope, table.concat(lines, "\n") .. "\n", false)
  lines = nil
  return flag
end
