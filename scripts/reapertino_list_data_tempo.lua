-- Tempo changes, time signatures and the key of the project as lines of the list editors, and their
-- changes. A part of reapertino_list_data.lua.
--
-- REAPER keeps tempo and time signature in the same markers. Here they are two lists: a change of
-- one half leaves the other as it is. The markers are always placed by bar and beat: with a time in
-- seconds REAPER counts with the old tempo, and what follows ends up somewhere else.
--
-- Changes take a list of rows, the first is the one under the mouse, and return true, or false and
-- a sentence why not. how: see reapertino_list_data_regions.lua.
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
local Places = dofile(HERE .. "reapertino_list_data_places.lua")
local floor, max, min, abs = math.floor, math.max, math.min, math.abs
local bar_info, bar_of = Places.bar_info, Places.bar_of
local Tempo = {}

Tempo.SLOWEST, Tempo.FASTEST = 5, 960

local ACTION_LOCKING_ON = 1135 -- the switch for all locks
local ACTION_LOCK_TEMPO = 40594

-- flags of a marker
local HAS_SIGNATURE = 1
local NO_TEMPO = 2
-- what else belongs to a signature: partial bar before it, metronome pattern, grid
local SIGNATURE_EXTRAS = 28

local ONE_TICK = 1 / 960 -- in quarter notes
-- places closer together than this are the same, in quarter notes
local SAME_PLACE = 1e-4

local FIRST_STAYS = "The first %s belongs to the start of the project."
local TEMPO_IS_THERE = "There is already a tempo change at this place."
local SIGNATURE_IS_THERE = "There is already a time signature at this bar."
local NEEDED_IN_RAMP =
  "The time signature at this place lies inside a tempo ramp and needs its tempo there."

-- ---------------- One marker of REAPER ----------------

local function has_signature(marker)
  return marker.f & HAS_SIGNATURE ~= 0
end

local function has_tempo(marker)
  return marker.f & NO_TEMPO == 0
end

local function get_flags(index)
  return floor(r.GetSetTempoTimeSigMarkerFlag(0, index, 0, false))
end

local function set_flags(index, flags)
  r.GetSetTempoTimeSigMarkerFlag(0, index, flags, true)
end

-- All markers as REAPER keeps them: i (index), t (time in seconds), q, m (bar, from 0), beat (in
-- beats of the bar, from 0), bpm, n and d (upper and lower number of the signature), line (true: a
-- ramp to the next one), f (the flags).
local function read_markers()
  local markers = {}
  for i = 0, r.CountTempoTimeSigMarkers(0) - 1 do
    local _, time, bar, beat, bpm, numerator, denominator, is_ramp = r.GetTempoTimeSigMarker(0, i)
    -- REAPER says 1e-11 for a marker on the bar line. Written back like that, the bar before gets a
    -- rest and all bars behind another number
    if beat < 1e-6 then
      beat = 0
    end
    markers[#markers + 1] = {
      i = i,
      t = time,
      q = Places.qn(time),
      m = bar,
      beat = beat,
      bpm = bpm,
      n = numerator,
      d = denominator,
      line = is_ramp,
      f = get_flags(i),
    }
  end
  return markers
end

-- index -1: a new one. numerator, denominator 0: without a signature
local function write_marker(index, bar, beat, bpm, numerator, denominator, is_ramp)
  r.SetTempoTimeSigMarker(0, index, -1, bar, beat, bpm, numerator, denominator, is_ramp)
end

-- Writes a marker again at its bar and beat. changes: bpm, line, n, d, f; what is left out
-- stays. n and d 0 take the signature away.
local function rewrite(marker, changes)
  local numerator, denominator = changes.n, changes.d
  if not numerator then
    numerator = has_signature(marker) and marker.n or 0
    denominator = has_signature(marker) and marker.d or 0
  end
  local is_ramp = marker.line
  if changes.line ~= nil then
    is_ramp = changes.line
  end
  local bpm = changes.bpm or marker.bpm
  write_marker(marker.i, marker.m, marker.beat, bpm, numerator, denominator, is_ramp)
  -- REAPER forgets some of the flags here
  local flags = changes.f or marker.f
  if numerator == 0 then
    flags = flags & SIGNATURE_EXTRAS
  else
    flags = flags | HAS_SIGNATURE
  end
  if get_flags(marker.i) ~= flags then
    set_flags(marker.i, flags)
  end
end

local function marker_at(q)
  for _, marker in ipairs(read_markers()) do
    if abs(marker.q - q) < SAME_PLACE then
      return marker
    end
  end
end

-- Do the other markers keep their bars when a tempo changes? Else they keep their time: the time
-- base of the tempo map.
local function markers_keep_bars()
  local _, value = r.get_config_var_string("tempoenvtimelock")
  return tonumber(value) == 1
end

-- The same marker after others have changed: by what it keeps.
local function find_again(row)
  local by_bars = markers_keep_bars()
  for _, marker in ipairs(read_markers()) do
    if by_bars then
      if abs(marker.q - row.q) < SAME_PLACE then
        return marker
      end
    elseif abs(marker.t - row.t) < 1e-7 then
      return marker
    end
  end
end

local function bar_and_beat(q)
  local bar, start, _, beat_length = bar_of(q)
  local beat = (q - start) / beat_length
  if abs(beat) < 1e-7 then
    beat = 0
  end
  return bar, beat
end

-- Does a place lie inside of a ramp? Then the tempo there comes first. Else nil, and the tempo that
-- counts before the place. REAPER breaks the ramp at a marker without tempo, so a signature in it
-- has to carry that value. ignored_index: a marker that does not count.
local function tempo_in_ramp(q, ignored_index)
  local from, to
  for _, marker in ipairs(read_markers()) do
    if marker.i ~= ignored_index and has_tempo(marker) then
      if marker.q < q - 1e-6 then
        from = marker
      elseif not to then
        to = marker
      end
    end
  end
  if from and from.line and to and to.q > q + 1e-6 then
    local time = Places.time(q)
    return from.bpm + (to.bpm - from.bpm) * (time - from.t) / (to.t - from.t)
  end
  return nil, from and from.bpm or r.Master_GetTempo()
end

-- ---------------- One half of a marker ----------------

local function put_tempo(q, bpm, is_ramp)
  local marker = marker_at(q)
  if marker then
    rewrite(marker, { bpm = bpm, line = is_ramp, f = marker.f & ~NO_TEMPO })
    return
  end
  local bar, beat = bar_and_beat(q)
  write_marker(-1, bar, beat, bpm, 0, 0, is_ramp)
end

-- Returns false when the tempo has to stay.
local function take_tempo(marker)
  if not has_signature(marker) then
    return r.DeleteTempoTimeSigMarker(0, marker.i)
  end
  local bpm_in_ramp, bpm_before = tempo_in_ramp(marker.q, marker.i)
  if bpm_in_ramp then
    return false
  end
  rewrite(marker, { bpm = bpm_before, line = false, f = marker.f | NO_TEMPO })
  return true
end

local function put_signature(bar, numerator, denominator)
  local q = bar_info(bar)
  local marker = marker_at(q)
  if marker then
    rewrite(marker, { n = numerator, d = denominator })
    return
  end
  local bpm_in_ramp, bpm_before = tempo_in_ramp(q)
  local in_ramp = bpm_in_ramp ~= nil
  write_marker(-1, bar, 0, bpm_in_ramp or bpm_before, numerator, denominator, in_ramp)
  marker = marker_at(q)
  if marker then
    local flags = in_ramp and HAS_SIGNATURE or HAS_SIGNATURE | NO_TEMPO
    if marker.f ~= flags then
      set_flags(marker.i, flags)
    end
  end
end

-- First made a tempo of the same value: deleted at once, what follows would keep its bar number and
-- move in the music.
local function take_signature(marker)
  rewrite(marker, { n = 0, d = 0 })
  if not has_tempo(marker) then
    r.DeleteTempoTimeSigMarker(0, marker.i)
  end
end

-- ---------------- Keeping all others in their bars ----------------
-- When a tempo passes a time signature, or a signature a tempo, REAPER can count wrong: in its
-- dialog too, bar 6 is typed and the marker stands in bar 7, or what stands behind gets another
-- bar. So before a move wanted_places notes where all markers should be, and settle brings them
-- there.

-- What tells a marker from the others.
local function face_of(marker)
  local face = ""
  if has_signature(marker) then
    face = marker.n .. "/" .. marker.d
  end
  if has_tempo(marker) then
    face = face .. (" %.4f"):format(marker.bpm)
  end
  return face
end

-- half: HAS_SIGNATURE or NO_TEMPO (the tempo), the half of the marker that goes to this bar and
-- beat. nil when nothing has to be kept.
local function wanted_places(moving_index, bar, beat, half)
  -- the others keep their time, not their bars
  if not markers_keep_bars() then
    return
  end
  local places, by_key = {}, {}
  -- signature and tempo can part or meet, so each half is put in by itself
  local function place_at(bar_there, beat_there)
    local key = ("%d %.5f"):format(bar_there, beat_there)
    local place = by_key[key]
    if not place then
      place = { m = bar_there, beat = beat_there, f = NO_TEMPO }
      by_key[key] = place
      places[#places + 1] = place
    end
    return place
  end
  for _, marker in ipairs(read_markers()) do
    local function place_of(this_half)
      if marker.i == moving_index and half == this_half then
        return place_at(bar, beat)
      end
      return place_at(marker.m, marker.beat)
    end
    if has_signature(marker) then
      local place = place_of(HAS_SIGNATURE)
      place.f = place.f | HAS_SIGNATURE
      place.n, place.d = marker.n, marker.d
    end
    if has_tempo(marker) then
      local place = place_of(NO_TEMPO)
      place.f = place.f & ~NO_TEMPO
      place.bpm = marker.bpm
    end
  end
  table.sort(places, function(a, b)
    if a.m ~= b.m then
      return a.m < b.m
    end
    return a.beat < b.beat
  end)
  return places
end

-- The marker that belongs to a wanted place: of several with the same face the first is the first.
local function marker_for(places, index)
  local face = face_of(places[index])
  local count = 0
  for i = 1, index do
    if face_of(places[i]) == face then
      count = count + 1
    end
  end
  for _, marker in ipairs(read_markers()) do
    if face_of(marker) == face then
      count = count - 1
      if count == 0 then
        return marker
      end
    end
  end
end

-- How far a marker stands from its place: in bars, or in beats inside of the right bar.
local function deviation(marker, place)
  if not marker then
    return 0
  elseif marker.m ~= place.m then
    return marker.m - place.m
  elseif abs(marker.beat - place.beat) > 1e-7 then
    return marker.beat - place.beat
  end
  return 0
end

local function settle(places)
  if not places then
    return
  end
  for _ = 1, 3 do
    local all_right = true
    local function check(index, side)
      local marker, place = marker_for(places, index), places[index]
      local distance = deviation(marker, place)
      if distance ~= 0 then
        all_right = false
      end
      if distance * side > 0 then
        marker.m, marker.beat = place.m, place.beat
        rewrite(marker, {})
      end
    end
    -- too far on the right: from the first one on
    for index = 1, #places do
      check(index, 1)
    end
    -- too far on the left: from the last one back
    for index = #places, 1, -1 do
      check(index, -1)
    end
    if all_right then
      return
    end
  end
end

-- The sentence why nothing can be changed, nil when it can.
local function lock_message()
  local is_locked = r.GetToggleCommandState(ACTION_LOCKING_ON) == 1
    and r.GetToggleCommandState(ACTION_LOCK_TEMPO) == 1
  if is_locked then
    return "Tempo and time signature are locked in REAPER's lock settings."
  end
end

-- ---------------- Tempo changes ----------------

-- The rows: the markers that set a tempo. Without markers one row with the tempo of the project, it
-- has no index. first = true: the start of the project.
function Tempo.tempos()
  local rows = {}
  for _, marker in ipairs(read_markers()) do
    if has_tempo(marker) then
      rows[#rows + 1] = marker
    end
  end
  if #rows == 0 then
    rows[1] = { t = 0, q = 0, bpm = r.Master_GetTempo(), line = false }
  end
  rows[1].first = true
  return rows
end

-- distance: in beats per minute, for the first row
function Tempo.set_tempo(rows, distance, how)
  local obstacle = lock_message()
  if obstacle then
    return false, obstacle
  end
  if not how then
    for _, row in ipairs(rows) do
      if distance < 0 then
        distance = max(distance, min(0, Tempo.SLOWEST - row.bpm))
      else
        distance = min(distance, max(0, Tempo.FASTEST - row.bpm))
      end
    end
  end
  local changed = false
  for _, row in ipairs(rows) do
    local from = how == "same" and rows[1].bpm or row.bpm
    local bpm = max(Tempo.SLOWEST, min(Tempo.FASTEST, from + distance))
    if abs(bpm - row.bpm) > 1e-9 then
      changed = true
      local marker = row.i and find_again(row)
      if marker then
        rewrite(marker, { bpm = bpm })
      elseif not row.i then
        r.SetCurrentBPM(0, bpm, false)
      end
    end
  end
  return changed
end

function Tempo.set_curve(rows, is_ramp)
  local obstacle = lock_message()
  if obstacle then
    return false, obstacle
  end
  local changed = false
  for _, row in ipairs(rows) do
    local marker = row.i and row.line ~= is_ramp and find_again(row)
    if marker then
      rewrite(marker, { line = is_ramp })
      changed = true
    end
  end
  return changed
end

-- One tempo to another place. A signature that stands with it stays, one that stands there takes it
-- in.
local function move_tempo(marker, q)
  local other = marker_at(q)
  if has_signature(marker) then
    if take_tempo(marker) then
      put_tempo(q, marker.bpm, marker.line)
    end
  elseif other and other.i ~= marker.i then
    put_tempo(q, marker.bpm, marker.line)
    r.DeleteTempoTimeSigMarker(0, find_again(marker).i)
  else
    local bar, beat = bar_and_beat(q)
    write_marker(marker.i, bar, beat, marker.bpm, 0, 0, marker.line)
  end
end

-- moves: list of {row, q (the new place)}. Returns a sentence when one of them cannot go there.
local function obstacle_for_moves(moves)
  local is_moving = {}
  for _, move in ipairs(moves) do
    is_moving[move.row.i] = true
  end
  for _, move in ipairs(moves) do
    if has_signature(move.row) and tempo_in_ramp(move.row.q, move.row.i) then
      return NEEDED_IN_RAMP
    end
    for _, tempo in ipairs(Tempo.tempos()) do
      if not is_moving[tempo.i] and abs(tempo.q - move.q) < SAME_PLACE then
        return TEMPO_IS_THERE
      end
    end
  end
end

-- distance: in quarter notes. how: nil = all stop together at the start of the project, else each
-- by itself. Returns true and the new places.
function Tempo.move_tempos(rows, distance, how)
  local obstacle = lock_message()
  if obstacle then
    return false, obstacle
  end
  for _, row in ipairs(rows) do
    if row.first then
      return false, FIRST_STAYS:format("tempo")
    end
  end
  if not how then
    for _, row in ipairs(rows) do
      distance = max(distance, ONE_TICK - row.q)
    end
  end
  if abs(distance) < 1e-7 then
    return false
  end
  local moves = {}
  for i, row in ipairs(rows) do
    moves[i] = { row = row, q = max(ONE_TICK, row.q + distance) }
  end
  -- the one that goes ahead first, so that they do not run into each other
  table.sort(moves, function(a, b)
    if distance > 0 then
      return a.q > b.q
    end
    return a.q < b.q
  end)
  obstacle = obstacle_for_moves(moves)
  if obstacle then
    return false, obstacle
  end

  for _, move in ipairs(moves) do
    move.bar, move.beat = bar_and_beat(move.q)
  end
  for _, move in ipairs(moves) do
    local marker = find_again(move.row)
    if marker then
      local places = wanted_places(marker.i, move.bar, move.beat, NO_TEMPO)
      move_tempo(marker, move.q)
      settle(places)
      move.moved_marker = marker_at(move.q)
    end
  end
  -- where the others keep their time, moving one shifts the bars of those behind it: once more,
  -- from the first one on
  if not markers_keep_bars() and #moves > 1 then
    table.sort(moves, function(a, b)
      return a.q < b.q
    end)
    for _, move in ipairs(moves) do
      local marker = move.moved_marker and find_again(move.moved_marker)
      if marker and abs(marker.q - move.q) > 1e-7 then
        move_tempo(marker, move.q)
      end
    end
  end

  local new_places = {}
  for i, move in ipairs(moves) do
    new_places[i] = move.q
  end
  return true, new_places
end

function Tempo.delete_tempos(rows)
  local obstacle = lock_message()
  if obstacle then
    return false, obstacle
  end
  local changed, reason = false, nil
  for i = #rows, 1, -1 do
    local row = rows[i]
    if row.first then
      reason = FIRST_STAYS:format("tempo")
    else
      local marker = find_again(row)
      if marker and take_tempo(marker) then
        changed = true
      else
        reason = NEEDED_IN_RAMP
      end
    end
  end
  return changed, reason
end

-- A new tempo change with the tempo that is heard there. Returns true and its place in a list.
function Tempo.new_tempo(q)
  local obstacle = lock_message()
  if obstacle then
    return false, obstacle
  end
  for _, row in ipairs(Tempo.tempos()) do
    if abs(row.q - q) < SAME_PLACE then
      return false, TEMPO_IS_THERE
    end
  end
  local bpm_in_ramp, bpm_before = tempo_in_ramp(q)
  if r.CountTempoTimeSigMarkers(0) == 0 then
    local numerator, denominator = r.TimeMap_GetTimeSigAtTime(0, 0)
    write_marker(-1, 0, 0, bpm_before, numerator, denominator, false)
  end
  put_tempo(q, bpm_in_ramp or bpm_before, bpm_in_ramp ~= nil)
  return true, { q }
end

-- ---------------- Time signatures ----------------

-- The rows: the markers that set a signature. The first one is there also when the project has no
-- marker, then it has no index. first = true: the start of the project.
function Tempo.signatures()
  local rows = {}
  for _, marker in ipairs(read_markers()) do
    if has_signature(marker) then
      rows[#rows + 1] = marker
    end
  end
  if not rows[1] or rows[1].q > 1e-6 then
    local numerator, denominator = r.TimeMap_GetTimeSigAtTime(0, 0)
    table.insert(rows, 1, { t = 0, q = 0, m = 0, n = floor(numerator), d = floor(denominator) })
  end
  rows[1].first = true
  return rows
end

-- The lower number is a power of two up to 64.
local function is_note_value(denominator)
  return denominator >= 1 and denominator <= 64 and denominator & (denominator - 1) == 0
end

-- The same for all rows. numerator or denominator nil: that number stays as it is.
function Tempo.set_signature(rows, numerator, denominator)
  local obstacle = lock_message()
  if obstacle then
    return false, obstacle
  end
  -- the last one first: what follows a new signature can get another bar number
  local from_last = { table.unpack(rows) }
  table.sort(from_last, function(a, b)
    return a.m > b.m
  end)
  local changed = false
  for _, row in ipairs(from_last) do
    local n = max(1, min(255, numerator or row.n))
    local d = denominator or row.d
    if is_note_value(d) and (n ~= row.n or d ~= row.d) then
      changed = true
      if r.CountTempoTimeSigMarkers(0) == 0 then
        write_marker(-1, 0, 0, r.Master_GetTempo(), n, d, false)
      else
        put_signature(row.m, n, d)
      end
    end
  end
  return changed
end

-- the last marker at the bar line
local function marker_at_bar(bar)
  local found
  for _, marker in ipairs(read_markers()) do
    if marker.m == bar and marker.beat == 0 then
      found = marker
    end
  end
  return found
end

-- the marker with the signature of another one that is nearest to a bar
local function nearest_with_signature_of(marker, bar)
  local found
  for _, other in ipairs(read_markers()) do
    local is_same = has_signature(other) and other.n == marker.n and other.d == marker.d
    if is_same and (not found or abs(other.m - bar) < abs(found.m - bar)) then
      found = other
    end
  end
  return found
end

local function position_of(value, list)
  for position, other in ipairs(list) do
    if other == value then
      return position
    end
  end
end

-- The marker is moved as a whole, as REAPER's dialog does it: what stands behind it keeps its bar
-- and its flags. Its own tempo comes back to the old place, a tempo at the new one stays. move:
-- {id, bar}. ids: which marker stands where now, a list of the indexes before all moves.
local function move_signature(move, ids)
  local replaced = marker_at_bar(move.bar)
  local places = wanted_places(position_of(move.id, ids) - 1, move.bar, 0, HAS_SIGNATURE)
  if replaced then
    r.DeleteTempoTimeSigMarker(0, replaced.i)
    table.remove(ids, replaced.i + 1)
  end

  local position = position_of(move.id, ids)
  local old = read_markers()[position]
  write_marker(old.i, move.bar, 0, old.bpm, old.n, old.d, old.line)
  local moved = nearest_with_signature_of(old, move.bar)
  table.remove(ids, position)
  table.insert(ids, moved.i + 1, move.id)

  if has_tempo(old) then
    write_marker(-1, old.m, 0, old.bpm, 0, 0, old.line)
    table.insert(ids, marker_at_bar(old.m).i + 1, -1)
    moved = nearest_with_signature_of(old, move.bar)
  end

  local bpm_in_ramp, bpm_before = tempo_in_ramp(moved.q, moved.i)
  local flags_with_tempo = old.f & ~NO_TEMPO
  if replaced then
    rewrite(moved, { bpm = replaced.bpm, line = replaced.line, f = flags_with_tempo })
  elseif bpm_in_ramp then
    rewrite(moved, { bpm = bpm_in_ramp, line = true, f = flags_with_tempo })
  else
    rewrite(moved, { bpm = bpm_before, line = false, f = old.f | NO_TEMPO })
  end
  settle(places)
end

-- Whole bars only: REAPER knows a new signature only at a bar line. Returns true and the new bars.
function Tempo.move_signatures(rows, distance_in_bars)
  local obstacle = lock_message()
  if obstacle then
    return false, obstacle
  end
  for _, row in ipairs(rows) do
    if row.first then
      return false, FIRST_STAYS:format("time signature")
    end
    distance_in_bars = max(distance_in_bars, 1 - row.m)
  end
  if distance_in_bars == 0 then
    return false
  end

  local is_taken = {}
  for _, row in ipairs(Tempo.signatures()) do
    is_taken[row.m] = true
  end
  for _, row in ipairs(rows) do
    is_taken[row.m] = nil
  end
  local moves = {}
  for i, row in ipairs(rows) do
    moves[i] = { id = row.i, bar = row.m + distance_in_bars }
    if is_taken[moves[i].bar] then
      return false, SIGNATURE_IS_THERE
    end
  end
  table.sort(moves, function(a, b)
    return a.bar < b.bar
  end)

  local ids = {}
  for i = 1, r.CountTempoTimeSigMarkers(0) do
    ids[i] = i - 1
  end
  -- the one that goes ahead first, so that they do not run into each other
  if distance_in_bars > 0 then
    for i = #moves, 1, -1 do
      move_signature(moves[i], ids)
    end
  else
    for i = 1, #moves do
      move_signature(moves[i], ids)
    end
  end

  local new_bars = {}
  for i, move in ipairs(moves) do
    new_bars[i] = move.bar
  end
  return true, new_bars
end

function Tempo.delete_signatures(rows)
  local obstacle = lock_message()
  if obstacle then
    return false, obstacle
  end
  local changed, reason = false, nil
  for i = #rows, 1, -1 do
    local row = rows[i]
    if row.first then
      reason = FIRST_STAYS:format("time signature")
    else
      local start = bar_info(row.m)
      local marker = marker_at(start)
      if marker and has_signature(marker) then
        take_signature(marker)
        changed = true
      end
    end
  end
  return changed, reason
end

-- A new signature at the bar of this place, the same that counts there. Returns true and its bar in
-- a list.
function Tempo.new_signature(q)
  local obstacle = lock_message()
  if obstacle then
    return false, obstacle
  end
  local bar, _, _, _, numerator, denominator = bar_of(q)
  for _, row in ipairs(Tempo.signatures()) do
    if row.m == bar then
      return false, SIGNATURE_IS_THERE
    end
  end
  if r.CountTempoTimeSigMarkers(0) == 0 then
    write_marker(-1, 0, 0, r.Master_GetTempo(), numerator, denominator, false)
  end
  put_signature(bar, numerator, denominator)
  return true, { bar }
end

-- ---------------- The key of the project ----------------
-- The setting behind the key in the control bar (L.lcd_key in reapertino_core.lua). As there it
-- makes no undo step, REAPER's undo knows nothing of it.

Tempo.KEYS = {
  "C major",
  "Db major",
  "D major",
  "Eb major",
  "E major",
  "F major",
  "F# major",
  "G major",
  "Ab major",
  "A major",
  "Bb major",
  "B major",
  "C minor",
  "C# minor",
  "D minor",
  "Eb minor",
  "E minor",
  "F minor",
  "F# minor",
  "G minor",
  "G# minor",
  "A minor",
  "Bb minor",
  "B minor",
}

-- The key as its number in Tempo.KEYS.
function Tempo.key()
  local _, saved = r.GetProjExtState(0, "ReaPertino", "key")
  return (tonumber(saved) or 0) + 1
end

function Tempo.set_key(number)
  if number ~= Tempo.key() then
    r.SetProjExtState(0, "ReaPertino", "key", tostring(number - 1))
    r.MarkProjectDirty(0)
  end
end

return Tempo
