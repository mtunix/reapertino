-- Sections: what all tracks hold between the locators. Cut and copy remember it, Insert Section at
-- Playhead makes room and puts it there, Repeat Section does so right behind the section, and Insert
-- Silence only makes room.
-- Part of reapertino_core.lua.
--
-- Why not REAPER's clipboard: it leaves out the automation of tracks in closed stacks, tempo and
-- markers, and any later copy would replace it. So the section is a text of our own that stays until
-- REAPER is closed. It is a Lua table:
--   seconds, quarters   its length
--   tempo      what applies at its beginning, see tempo_at
--   last_bpm   the tempo at its end
--   changes    the lines of the tempo map inside of it, see read_tempo_map. Their time is counted
--              from its beginning
--   markers    {at = seconds, stop = its end for an arrangement marker, name, colour}
--   tracks     {guid, items = {see read_items}, envelopes = {see read_envelope},
--              alternatives = {names, lanes}, see alternatives.read}
local L, core = ...
local r = reaper

local alternatives = core.load_script("reapertino_alternatives.lua")
local run_action, undo_step, show_hint = core.run_action, core.undo_step, core.show_hint
local item_start, item_end = core.item_start, core.item_end
local LIVE = core.LIVE

local ACTION_INSERT_SILENCE = 40200 -- "Insert empty space at time selection (moving later items)"
local ACTION_CUT_SECTION = 40201 -- "Remove contents of time selection (moving later items)"

local MEMORY = "Section"
-- seconds: nearer than this is the same place
local SAME = 1e-6
-- seconds: how far inside of the section its first and last automation points stand, so that they are
-- not mixed up with those that end and begin the curve around it
local INSIDE = 1e-5
-- the points of an automation item as its pool holds them, also those that are not seen
local WHOLE_POOL = 0x10000000
local WHOLE_LINE = -1

local FIXED_LANES = 2 -- I_FREEMODE of a track

-- ---------------- As a text ----------------

local function as_text(value)
  if type(value) == "string" then
    return ("%q"):format(value)
  elseif type(value) ~= "table" then
    -- %q keeps every digit of a number
    return ("%q"):format(value)
  end
  local parts = {}
  for key, content in pairs(value) do
    parts[#parts + 1] = "[" .. as_text(key) .. "]=" .. as_text(content)
  end
  return "{" .. table.concat(parts, ",") .. "}"
end

local function remember(section)
  r.SetExtState(LIVE, MEMORY, "return " .. as_text(section), false)
end

local function remembered()
  local read = load(r.GetExtState(LIVE, MEMORY), "section", "t", {})
  return read and read()
end

-- ---------------- The tempo map ----------------

-- It is an envelope of the Stereo Out. Written as text it takes every tempo marker exactly where it is
-- said. REAPER's function for one marker brings a new time signature to the next bar line.

-- the flags of a time signature
local HAS_NO_TEMPO, MAY_CUT_A_BAR = 2, 4
local SHAPE_LINEAR, SHAPE_SQUARE = 0, 1

local function tempo_map()
  -- in a REAPER with another language it has another name
  local name = r.LocalizeString("Tempo map", "envname", 0)
  return assert(r.GetTrackEnvelopeByName(r.GetMasterTrack(0), name), "there is no tempo map")
end

-- -> {{time, bpm, shape = linear when the tempo changes gradually from here on, signature = the rest of
-- the line, "" when it goes on}, ...}
local function read_tempo_map()
  local _, text = r.GetEnvelopeStateChunk(tempo_map(), "", false)
  local lines = {}
  for time, bpm, shape, signature in text:gmatch("\nPT (%S+) (%S+) (%S+)([^\n]*)") do
    lines[#lines + 1] = {
      time = tonumber(time),
      bpm = tonumber(bpm),
      shape = tonumber(shape),
      signature = signature:match("^%s*(.-)%s*$"),
    }
  end
  for _, line in ipairs(lines) do
    local both = tonumber(line.signature:match("^%d+"))
    if both then
      line.numerator, line.denominator = math.floor(both) & 0xFFFF, math.floor(both) >> 16
    end
  end
  return lines
end

-- They replace all lines. Regions, markers and automation that follow the beats move
local function write_tempo_map(lines)
  local _, text = r.GetEnvelopeStateChunk(tempo_map(), "", false)
  local parts = {}
  for _, line in ipairs(lines) do
    parts[#parts + 1] = ("PT %.12f %.10f %d %s\n"):format(
      line.time,
      line.bpm,
      line.shape,
      line.signature
    )
  end
  text = text:gsub("\nPT [^\n]*", "")
  -- not as the replacement of a pattern: there "%" has a meaning
  local head = text:match("^(.*\n)>%s*$")
  r.SetEnvelopeStateChunk(tempo_map(), head .. table.concat(parts) .. ">\n", false)
  -- REAPER goes on with the old tempo until one of its own functions changes a marker. This one is far
  -- behind the song and goes again
  local FAR = 1000 -- seconds
  local NEW, BY_TIME, SAME_SIGNATURE = -1, -1, 0
  local bpm, time = lines[#lines].bpm, lines[#lines].time + FAR
  r.SetTempoTimeSigMarker(
    0,
    NEW,
    time,
    BY_TIME,
    BY_TIME,
    bpm,
    SAME_SIGNATURE,
    SAME_SIGNATURE,
    false
  )
  r.DeleteTempoTimeSigMarker(0, r.CountTempoTimeSigMarkers(0) - 1)
  r.UpdateTimeline()
end

-- with other flags
local function with_flags(signature, change)
  return (
    signature:gsub("^(%d+ %d+ )(%d+)", function(before, flags)
      return before .. change(math.floor(tonumber(flags)))
    end)
  )
end

local function may_cut_a_bar(signature)
  return with_flags(signature, function(flags)
    return flags | MAY_CUT_A_BAR
  end)
end

local function has_tempo(line)
  local flags = tonumber(line.signature:match("^%d+ %d+ (%d+)")) or 0
  return math.floor(flags) & HAS_NO_TEMPO == 0
end

local function bpm_at(time)
  return (select(3, r.TimeMap_GetTimeSigAtTime(0, time)))
end

-- What applies from this time on, as a line of the tempo map (lines: all of them). Its signature is
-- always there. numerator, denominator: the same as numbers
local function tempo_at(time, lines)
  local numerator, denominator = r.TimeMap_GetTimeSigAtTime(0, time + SAME)
  local tempo = {
    time = time,
    bpm = bpm_at(time + SAME),
    shape = SHAPE_SQUARE,
    signature = ("%d 0 1"):format(denominator << 16 | numerator),
    numerator = numerator,
    denominator = denominator,
  }
  for i, line in ipairs(lines) do
    if line.time <= time + SAME then
      if has_tempo(line) then
        tempo.shape = lines[i + 1] and line.shape or SHAPE_SQUARE
      end
      if line.signature ~= "" then
        tempo.signature = with_flags(line.signature, function(flags)
          return flags & ~HAS_NO_TEMPO
        end)
      end
    end
  end
  return tempo
end

-- ---------------- Reading a section ----------------

local function state_of(item)
  return (select(2, r.GetItemStateChunk(item, "", false)))
end

-- Where the content of a MIDI take begins, in ticks, for each of its takes: {[index] = ticks}. REAPER
-- keeps this place in seconds and counts them with the tempo in front of the region. So it is another
-- one as soon as the region is in another tempo
local function midi_starts(item)
  local starts = {}
  for i = 0, r.CountTakes(item) - 1 do
    local take = r.GetTake(item, i)
    if take and r.TakeIsMIDI(take) then
      starts[i] = r.MIDI_GetPPQPosFromProjTime(take, item_start(item))
    end
  end
  return starts
end

-- Lets the content begin there again. How many ticks a second of the start offset is depends on the
-- tempo all along the way, so this comes nearer step by step (the secant method)
local function restore_midi_starts(item, starts)
  local MOST_STEPS = 12
  for i, ticks in pairs(starts) do
    local take = r.GetTake(item, i)
    local function ticks_with(offset)
      r.SetMediaItemTakeInfo_Value(take, "D_STARTOFFS", offset)
      return r.MIDI_GetPPQPosFromProjTime(take, item_start(item))
    end
    local offset = r.GetMediaItemTakeInfo_Value(take, "D_STARTOFFS")
    local found = ticks_with(offset)
    local other_offset = offset + 0.1
    if math.abs(found - ticks) > 1e-6 then
      local other_found = ticks_with(other_offset)
      for _ = 1, MOST_STEPS do
        if math.abs(other_found - ticks) < 1e-6 or other_found == found then
          break
        end
        local slope = (other_offset - offset) / (other_found - found)
        offset, found = other_offset, other_found
        other_offset = offset + (ticks - found) * slope
        other_found = ticks_with(other_offset)
      end
    end
  end
end

-- Divides a region like REAPER's own split, also a locked one. The halves do not overlap: a preference
-- of REAPER lets them, with a crossfade. Returns the right half, or nil
local function split_exactly(item, time)
  local lock = r.GetMediaItemInfo_Value(item, "C_LOCK")
  r.SetMediaItemInfo_Value(item, "C_LOCK", 0)
  local right_half = r.SplitMediaItem(item, time)
  r.SetMediaItemInfo_Value(item, "C_LOCK", lock)
  if not right_half then
    return nil
  end
  r.SetMediaItemInfo_Value(right_half, "C_LOCK", lock)
  if item_end(item) > time + 1e-9 then
    r.SetMediaItemInfo_Value(item, "D_LENGTH", time - item_start(item))
    r.SetMediaItemInfo_Value(item, "D_FADEOUTLEN_AUTO", 0)
    r.SetMediaItemInfo_Value(right_half, "D_FADEINLEN_AUTO", 0)
  end
  return right_half
end

-- Reads the part of a region between the two times into the table copied. The region stays as it is:
-- a copy of it is cut, on a track of its own. REAPER would note the change on any other track, and the
-- next command that changes nothing would get an undo step for it. New ids, else the region would
-- become an alias of the copy.
-- copies: {ids = see alternatives.with_new_identities, track = made with the first copy}
local function read_part(copied, item, left, right, copies)
  if not copies.track then
    local count = r.CountTracks(0)
    r.InsertTrackAtIndex(count, false)
    copies.track = r.GetTrack(0, count)
    -- Muted: nobody may hear the copies while the project plays, and REAPER 7.42 often crashed when it
    -- began to play them
    r.SetMediaTrackInfo_Value(copies.track, "B_MUTE", 1)
  end
  local spare = copies.track
  local copy = r.AddMediaItemToTrack(spare)
  r.SetItemStateChunk(copy, alternatives.with_new_identities(state_of(item), copies.ids), false)
  if item_start(copy) < left - SAME then
    local part = split_exactly(copy, left)
    if part then
      r.DeleteTrackMediaItem(spare, copy)
      copy = part
    end
  end
  if item_end(copy) > right + SAME then
    local rest = split_exactly(copy, right)
    if rest then
      r.DeleteTrackMediaItem(spare, rest)
    end
  end
  copied.at, copied.midi_starts = item_start(copy), midi_starts(copy)
  -- Splitting took notes away. An alias of the region that lies in the section as a whole still has
  -- them, so they must not share one id: REAPER would give both the same notes
  copied.state = alternatives.with_new_identities(state_of(copy), {})
  r.DeleteTrackMediaItem(spare, copy)
end

-- The regions of all lanes, also of track alternatives that are hidden: cutting takes them all.
-- copies: see read_part.
-- -> {{at, state, midi_starts = see there, lane = of a track with lanes, is_heard}, ...}
local function read_items(track, left, right, copies)
  local items = {}
  local has_lanes = r.GetMediaTrackInfo_Value(track, "I_FREEMODE") == FIXED_LANES
  local originals = {}
  for i = 0, r.CountTrackMediaItems(track) - 1 do
    originals[#originals + 1] = r.GetTrackMediaItem(track, i)
  end
  for _, item in ipairs(originals) do
    local from, to = item_start(item), item_end(item)
    if from < right - SAME and to > left + SAME then
      local copied = { lane = has_lanes and r.GetMediaItemInfo_Value(item, "I_FIXEDLANE") or nil }
      copied.is_heard = not has_lanes or r.GetMediaItemInfo_Value(item, "C_LANEPLAYS") > 0
      if from < left - SAME or to > right + SAME then
        read_part(copied, item, left, right, copies)
      else
        copied.at, copied.midi_starts = from, midi_starts(item)
        copied.state = alternatives.with_new_identities(state_of(item), copies.ids)
      end
      copied.at = copied.at - left
      items[#items + 1] = copied
    end
  end
  return items
end

local function is_in_automation_item(envelope, time)
  for i = 0, r.CountAutomationItems(envelope) - 1 do
    local from = r.GetSetAutomationItemInfo(envelope, i, "D_POSITION", 0, false)
    local length = r.GetSetAutomationItemInfo(envelope, i, "D_LENGTH", 0, false)
    if time >= from - SAME and time <= from + length + SAME then
      return true
    end
  end
  return false
end

-- The value of the line itself. REAPER tells the one that is heard: inside of an automation item the
-- line is hidden, there it counts as straight between its points
local function value_at(envelope, time)
  local before = r.GetEnvelopePointByTime(envelope, time)
  if before < 0 or not is_in_automation_item(envelope, time) then
    return (select(2, r.Envelope_Evaluate(envelope, time, 0, 0)))
  end
  local _, from, value, shape = r.GetEnvelopePoint(envelope, before)
  local has_next, to, next_value = r.GetEnvelopePoint(envelope, before + 1)
  if not has_next or shape == SHAPE_SQUARE or to <= from then
    return value
  end
  return value + (next_value - value) * (time - from) / (to - from)
end

-- A curve that is cut has to sound as before. A straight line does so with one point at the cut. A
-- bent one becomes this many short lines on its way to the next point
local LINES_OF_A_CURVE = 24

-- The points that stand for a cut piece of the line from one point to the next. from, to: the ends of
-- the piece, first: the place of the section
local function points_of_piece(envelope, from, to, first)
  local before = r.GetEnvelopePointByTime(envelope, from + SAME)
  local shape = before >= 0 and select(4, r.GetEnvelopePoint(envelope, before)) or SHAPE_LINEAR
  local count = 1
  if shape ~= SHAPE_LINEAR and shape ~= SHAPE_SQUARE then
    count, shape = LINES_OF_A_CURVE, SHAPE_LINEAR
  end
  local points = {}
  for i = 0, count - 1 do
    local time = from + (to - from) * i / count
    points[#points + 1] =
      { at = time - first, value = value_at(envelope, time), shape = shape, tension = 0 }
  end
  return points
end

-- the points between two times. automation_item: its index, or WHOLE_LINE
-- -> {{time, value, shape, tension}, ...}
local function read_points(envelope, automation_item, left, right)
  local points = {}
  for i = 0, r.CountEnvelopePointsEx(envelope, automation_item) - 1 do
    local _, time, value, shape, tension = r.GetEnvelopePointEx(envelope, automation_item, i)
    if time >= left - SAME and time <= right + SAME then
      points[#points + 1] = { time = time, value = value, shape = shape, tension = tension }
    end
  end
  return points
end

local AUTOMATION_ITEM_SETTINGS = { "D_BASELINE", "D_AMPLITUDE", "D_LOOPSRC" }

-- The pool of an automation item: what all items with the same content share.
-- -> {id, seconds = its length, points = {at = seconds from its start, value, shape, tension}}
local function read_pool(envelope, index)
  local function get(name)
    return r.GetSetAutomationItemInfo(envelope, index, name, 0, false)
  end
  local from, rate = get("D_POSITION"), get("D_PLAYRATE")
  -- REAPER gives the points the times that they have in the song
  local start = from - get("D_STARTOFFS") / rate
  local points = read_points(envelope, index | WHOLE_POOL, -math.huge, math.huge)
  for _, point in ipairs(points) do
    point.at = (point.time - start) * rate
    point.time = nil
  end
  local quarters = core.time_to_quarters(from) + get("D_POOL_QNLEN")
  return {
    id = math.floor(get("D_POOL_ID")),
    seconds = core.quarters_to_time(quarters) - from,
    points = points,
  }
end

local function read_automation_items(envelope, left, right)
  local items = {}
  for i = 0, r.CountAutomationItems(envelope) - 1 do
    local function get(name)
      return r.GetSetAutomationItemInfo(envelope, i, name, 0, false)
    end
    local from = get("D_POSITION")
    local to = from + get("D_LENGTH")
    local first, last = math.max(from, left), math.min(to, right)
    if last > first + SAME then
      local item = {
        at = first - left,
        length = last - first,
        pool = read_pool(envelope, i),
        rate = get("D_PLAYRATE"),
        offset = get("D_STARTOFFS") + (first - from) * get("D_PLAYRATE"),
      }
      for _, name in ipairs(AUTOMATION_ITEM_SETTINGS) do
        item[name] = get(name)
      end
      items[#items + 1] = item
    end
  end
  return items
end

-- the points of a section, with new ones where it cuts the line
local function read_line(envelope, left, right)
  local points = {}
  local inside = read_points(envelope, WHOLE_LINE, left, right)
  local first, last = inside[1], inside[#inside]
  if not first or first.time > left + INSIDE then
    points = points_of_piece(envelope, left, first and first.time or right, left)
  end
  for _, point in ipairs(inside) do
    point.at = point.time - left
    points[#points + 1] = point
  end
  local is_bent = last and last.shape ~= SHAPE_LINEAR and last.shape ~= SHAPE_SQUARE
  if is_bent and last.time < right - INSIDE then
    points[#points] = nil
    for _, point in ipairs(points_of_piece(envelope, last.time, right, left)) do
      points[#points + 1] = point
    end
  end
  return points, #inside == 0
end

-- {guid, first and last = the values at both ends, is_empty = has no point of its own, points,
-- automation_items}
local function read_envelope(envelope, left, right)
  local _, guid = r.GetSetEnvelopeInfo_String(envelope, "GUID", "", false)
  local points, is_empty = read_line(envelope, left, right)
  return {
    guid = guid,
    first = value_at(envelope, left),
    last = value_at(envelope, right - INSIDE),
    is_empty = is_empty,
    points = points,
    automation_items = read_automation_items(envelope, left, right),
  }
end

-- copies: see read_part, the same for all tracks
local function read_track(track, left, right, copies)
  local envelopes, tempo_envelope = {}, tempo_map()
  for i = 0, r.CountTrackEnvelopes(track) - 1 do
    local envelope = r.GetTrackEnvelope(track, i)
    -- the tempo map stands on the master track as an envelope
    if envelope ~= tempo_envelope then
      envelopes[#envelopes + 1] = read_envelope(envelope, left, right)
    end
  end
  local all = alternatives.read(track)
  return {
    guid = r.GetTrackGUID(track),
    items = read_items(track, left, right, copies),
    envelopes = envelopes,
    alternatives = all and { names = all.names, lanes = all.lanes } or nil,
  }
end

-- markers, and arrangement markers that lie in it as a whole
local function read_markers(left, right)
  local markers = {}
  for i = 0, r.CountProjectMarkers(0) - 1 do
    local _, is_range, from, to, name, _, colour = r.EnumProjectMarkers3(0, i)
    local ends_inside = not is_range or to <= right + SAME
    if from >= left - SAME and from < right - SAME and ends_inside then
      markers[#markers + 1] =
        { at = from - left, stop = is_range and to - left or nil, name = name, colour = colour }
    end
  end
  return markers
end

local function read_section(left, right)
  local lines = read_tempo_map()
  local changes = {}
  for _, line in ipairs(lines) do
    if line.time > left + SAME and line.time < right - SAME then
      line.time = line.time - left
      changes[#changes + 1] = line
    end
  end
  local copies = { ids = {} }
  local all = core.all_tracks()
  local tracks = { read_track(r.GetMasterTrack(0), left, right, copies) }
  for _, track in ipairs(all) do
    tracks[#tracks + 1] = read_track(track, left, right, copies)
  end
  if copies.track then
    r.DeleteTrack(copies.track)
  end
  return {
    seconds = right - left,
    quarters = core.time_to_quarters(right) - core.time_to_quarters(left),
    tempo = tempo_at(left, read_tempo_map()),
    last_bpm = bpm_at(right - INSIDE),
    changes = changes,
    markers = read_markers(left, right),
    tracks = tracks,
  }
end

-- ---------------- Inserting a section ----------------

local function same_number(a, b)
  return math.abs(a - b) < 1e-9
end

local function same_tempo(a, b)
  return same_number(a.bpm, b.bpm) and a.numerator == b.numerator and a.denominator == b.denominator
end

-- makes this time selection for as long as REAPER inserts empty space there. The locators stay
local function insert_space(time, seconds)
  local from, to = r.GetSet_LoopTimeRange2(0, false, false, 0, 0, false)
  local left, right = core.locators()
  core.set_time_selection(time, time + seconds)
  run_action(ACTION_INSERT_SILENCE)
  core.set_time_selection(from, to)
  core.set_locators(left, right)
end

-- the last line of a map may say that the tempo changes gradually: that begins with the next one
local function is_gradual_at_end(lines)
  for i = #lines, 1, -1 do
    if has_tempo(lines[i]) then
      return lines[i].shape == SHAPE_LINEAR
    end
  end
  return false
end

-- Adds a line that begins this tempo at this time, unless the same applies in front of it already.
--   before       the time signature in front of it, nil at the beginning of the project
--   bpm_before   the tempo in front of it
local function add_border(map, time, tempo, before, bpm_before)
  -- the first line of a map always has a signature
  local signature = may_cut_a_bar(tempo.signature)
  if before and before.numerator == tempo.numerator and before.denominator == tempo.denominator then
    signature = ""
  end
  local goes_on = signature == ""
    and tempo.shape == SHAPE_SQUARE
    and same_number(tempo.bpm, bpm_before)
  if not goes_on then
    map[#map + 1] = { time = time, bpm = tempo.bpm, shape = tempo.shape, signature = signature }
  end
end

-- a gradual change that a border cuts goes on to the tempo that it had there
local function hold_tempo(map, time, bpm)
  map[#map + 1] = { time = time - INSIDE, bpm = bpm, shape = SHAPE_SQUARE, signature = "" }
end

-- What applies right in front of this time, nil at the beginning of the project
local function tempo_in_front(time, lines)
  return time > INSIDE and tempo_at(time - INSIDE, lines) or nil
end

-- The beginning of a new tempo map: everything in front of this time.
-- before: see tempo_in_front
local function map_in_front(time, lines, before)
  local map = {}
  if before and not (lines[1] and lines[1].time < SAME) then
    map[1] = tempo_at(0, lines)
  end
  for _, line in ipairs(lines) do
    if line.time < time - SAME then
      map[#map + 1] = line
    end
  end
  if before and is_gradual_at_end(map) then
    hold_tempo(map, time, before.bpm)
  end
  return map
end

-- Adds all changes behind this time to the map, later by these seconds
local function add_what_follows(map, time, lines, seconds)
  for _, line in ipairs(lines) do
    if line.time > time + SAME then
      map[#map + 1] = {
        time = line.time + seconds,
        bpm = line.bpm,
        shape = line.shape,
        signature = may_cut_a_bar(line.signature),
      }
    end
  end
end

-- The tempo map with the section in the room.
--   lines    the map as it was before there was room
--   before   see tempo_in_front
--   around   what applied from there on
local function map_with_section(section, time, lines, before, around)
  local map = map_in_front(time, lines, before)
  add_border(map, time, section.tempo, before, before and before.bpm)
  local last, signature = section.tempo, section.tempo
  for _, change in ipairs(section.changes) do
    map[#map + 1] = {
      time = time + change.time,
      bpm = change.bpm,
      shape = change.shape,
      signature = may_cut_a_bar(change.signature),
    }
    last = has_tempo(change) and change or last
    signature = change.numerator and change or signature
  end
  local stop = time + section.seconds
  if last.shape == SHAPE_LINEAR then
    hold_tempo(map, stop, section.last_bpm)
  end
  add_border(map, stop, around, signature, section.last_bpm)
  add_what_follows(map, time, lines, section.seconds)
  return map
end

-- the tempo map when all between the two times is cut out
local function map_without_section(left, right, lines)
  local before = tempo_in_front(left, lines)
  local map = map_in_front(left, lines, before)
  add_border(map, left, tempo_at(right, lines), before, before and before.bpm)
  add_what_follows(map, right, lines, left - right)
  return map
end

-- Runs fn() while regions and the automation of tracks stay at their seconds, whatever the tempo does
local function with_regions_at_their_seconds(fn)
  local TIMEBASE, SECONDS = "C_BEATATTACHMODE", 0
  local old = {}
  local function hold(thing, get, set)
    old[#old + 1] = { thing = thing, set = set, timebase = get(thing, TIMEBASE) }
    set(thing, TIMEBASE, SECONDS)
  end
  hold(r.GetMasterTrack(0), r.GetMediaTrackInfo_Value, r.SetMediaTrackInfo_Value)
  for _, track in ipairs(core.all_tracks()) do
    hold(track, r.GetMediaTrackInfo_Value, r.SetMediaTrackInfo_Value)
  end
  for i = 0, r.CountMediaItems(0) - 1 do
    hold(r.GetMediaItem(0, i), r.GetMediaItemInfo_Value, r.SetMediaItemInfo_Value)
  end
  fn()
  for _, entry in ipairs(old) do
    entry.set(entry.thing, TIMEBASE, entry.timebase)
  end
end

-- the places of all markers and arrangement markers. They have no time base of their own
local function read_marker_places()
  local places = {}
  for i = 0, r.CountProjectMarkers(0) - 1 do
    local _, is_range, from, to, name, number, colour = r.EnumProjectMarkers3(0, i)
    places[i + 1] =
      { is_range = is_range, from = from, to = to, name = name, number = number, colour = colour }
  end
  return places
end

-- They are in the order of time, which stays the same with any tempo. So each one keeps its index when
-- those that go to the right begin with the last one, and those to the left with the first
local function restore_marker_places(places)
  local function restore(i)
    local place = places[i]
    r.SetProjectMarkerByIndex(
      0,
      i - 1,
      place.is_range,
      place.from,
      place.to,
      place.number,
      place.name,
      place.colour
    )
  end
  for i = #places, 1, -1 do
    local _, _, from = r.EnumProjectMarkers3(0, i - 1)
    if places[i].from > from then
      restore(i)
    end
  end
  for i = 1, #places do
    restore(i)
  end
end

-- the MIDI regions from this time on with the starts of their content, see midi_starts
local function midi_regions_from(time)
  local regions = {}
  for i = 0, r.CountMediaItems(0) - 1 do
    local item = r.GetMediaItem(0, i)
    if item_start(item) >= time - SAME then
      local starts = midi_starts(item)
      if next(starts) then
        regions[#regions + 1] = { item = item, starts = starts }
      end
    end
  end
  return regions
end

-- divided here and not by REAPER, so that the content of both halves is known before the tempo changes
local function divide_regions_at(time)
  local crossing = {}
  for i = 0, r.CountMediaItems(0) - 1 do
    local item = r.GetMediaItem(0, i)
    if item_start(item) < time - SAME and item_end(item) > time + SAME then
      crossing[#crossing + 1] = item
    end
  end
  for _, item in ipairs(crossing) do
    split_exactly(item, time)
  end
end

-- Runs change(), which moves what follows this time. The MIDI regions there play the same notes
-- afterwards, see midi_starts
local function with_the_same_notes(time, change)
  local regions = midi_regions_from(time)
  change()
  for _, region in ipairs(regions) do
    restore_midi_starts(region.item, region.starts)
  end
end

-- Gives the project this tempo map. Everything stays at its seconds
local function change_tempo_map(map)
  local marker_places = read_marker_places()
  local from, to = r.GetSet_LoopTimeRange2(0, false, false, 0, 0, false)
  local left, right = core.locators()
  local cursor = r.GetCursorPosition()
  with_regions_at_their_seconds(function()
    write_tempo_map(map)
  end)
  restore_marker_places(marker_places)
  -- Undo does not know these, so they must not have moved with the beats
  core.set_locators(left, right)
  core.set_time_selection(from, to)
  r.SetEditCurPos2(0, cursor, false, false)
end

-- Makes room at this time for the section, with its tempo. What follows keeps its own tempo
local function make_room(section, time)
  local lines = read_tempo_map()
  local around = tempo_at(time, lines)
  -- space that is inserted at a tempo marker gets the tempo in front of it
  local before = tempo_in_front(time, lines)
  -- With tempo markers behind it REAPER would leave some of them in the room
  local stays_the_same = #section.changes == 0
    and (not lines[1] or lines[#lines].time < time - SAME and not is_gradual_at_end(lines))
    and same_tempo(section.tempo, before or around)
  local map = not stays_the_same and map_with_section(section, time, lines, before, around)
  divide_regions_at(time)
  with_the_same_notes(time, function()
    insert_space(time, section.seconds)
    if map then
      change_tempo_map(map)
    end
  end)
end

-- the tempo of silence at this time: that in front of it
local function tempo_of_silence(time)
  local lines = read_tempo_map()
  local tempo = tempo_in_front(time, lines) or tempo_at(time, lines)
  tempo.shape = SHAPE_SQUARE
  return tempo
end

local function cut_out(left, right)
  local lines = read_tempo_map()
  -- REAPER would lose or move some of the changes behind the left locator
  local stays_the_same = not lines[1] or lines[#lines].time < left - SAME
  local map = not stays_the_same and map_without_section(left, right, lines)
  divide_regions_at(left)
  divide_regions_at(right)
  with_the_same_notes(right, function()
    core.with_cycle_as_time_selection(function()
      run_action(ACTION_CUT_SECTION)
    end)
    if map then
      change_tempo_map(map)
    end
  end)
end

local function highest_group()
  local highest = 0
  for i = 0, r.CountMediaItems(0) - 1 do
    highest = math.max(highest, r.GetMediaItemInfo_Value(r.GetMediaItem(0, i), "I_GROUPID"))
  end
  return highest
end

-- Where a track alternative of the section is now: {[old place] = place}. It is known by its name, and
-- by its place when it was renamed meanwhile. The others are gone
local function places_now(old_names, names)
  local was_there = {}
  for _, name in ipairs(old_names) do
    was_there[name] = true
  end
  local places = {}
  for old_place, old_name in ipairs(old_names) do
    if names[old_place] == old_name or names[old_place] and not was_there[names[old_place]] then
      places[old_place] = old_place
    end
    for place, name in ipairs(names) do
      if name == old_name and names[old_place] ~= old_name then
        places[old_place] = place
        break
      end
    end
  end
  return places
end

-- Returns a function: a region of the section -> its lane now. The second value is false when it has no
-- place any more: a region that was not heard must not come in between those that are
local function lanes_for(track, track_section)
  local now = alternatives.read(track)
  local copied = track_section.alternatives
  if now and copied then
    local places = places_now(copied.names, now.names)
    local lane_now = {}
    for old_place, lane in ipairs(copied.lanes) do
      lane_now[lane] = now.lanes[places[old_place]]
    end
    return function(region)
      local lane = region.lane and lane_now[math.floor(region.lane)]
      return lane, lane ~= nil
    end
  end
  local active_lane = now and now.lanes[now.active]
  local has_lanes = r.GetMediaTrackInfo_Value(track, "I_FREEMODE") == FIXED_LANES
  return function(region)
    if region.lane and has_lanes and not now and not copied then
      return region.lane, true
    end
    return active_lane, region.is_heard
  end
end

-- Adds the regions of one track to the list new_items. ids: {[old] = new} for all of them, so that
-- aliases that were copied together stay aliases of each other
local function insert_items(track, track_section, time, ids, first_group, new_items)
  local lane_for = lanes_for(track, track_section)
  for _, copied in ipairs(track_section.items) do
    local lane, has_place = lane_for(copied)
    if has_place then
      local item = r.AddMediaItemToTrack(track)
      r.SetItemStateChunk(item, alternatives.with_new_identities(copied.state, ids), false)
      r.SetMediaItemInfo_Value(item, "D_POSITION", time + copied.at)
      if lane then
        r.SetMediaItemInfo_Value(item, "I_FIXEDLANE", lane)
      end
      restore_midi_starts(item, copied.midi_starts)
      local group = r.GetMediaItemInfo_Value(item, "I_GROUPID")
      if group > 0 then
        r.SetMediaItemInfo_Value(item, "I_GROUPID", first_group + group)
      end
      new_items[#new_items + 1] = item
    end
  end
end

-- do two pools look the same? Values do not count: REAPER gives them as the item with its own settings
-- shows them
local function is_same_pool(a, b)
  if #a.points ~= #b.points or math.abs(a.seconds - b.seconds) > SAME then
    return false
  end
  for i, point in ipairs(a.points) do
    if math.abs(point.at - b.points[i].at) > SAME then
      return false
    end
  end
  return true
end

-- the pools in this project: {[id] = pool}
local function living_pools()
  local pools = {}
  local function add_pools_of(track)
    for i = 0, r.CountTrackEnvelopes(track) - 1 do
      local envelope = r.GetTrackEnvelope(track, i)
      for index = 0, r.CountAutomationItems(envelope) - 1 do
        local pool = read_pool(envelope, index)
        pools[pool.id] = pools[pool.id] or pool
      end
    end
  end
  add_pools_of(r.GetMasterTrack(0))
  for _, track in ipairs(core.all_tracks()) do
    add_pools_of(track)
  end
  return pools
end

-- fills a new automation item, which is as long as its pool
local function fill_pool(envelope, index, points, time)
  local EVER = 1e9
  local whole_pool = index | WHOLE_POOL
  r.DeleteEnvelopePointRangeEx(envelope, whole_pool, -EVER, EVER)
  for _, point in ipairs(points) do
    local at, value, shape, tension = time + point.at, point.value, point.shape, point.tension
    r.InsertEnvelopePointEx(envelope, whole_pool, at, value, shape, tension, false, true)
  end
  r.Envelope_SortPointsEx(envelope, whole_pool)
end

-- pools: see living_pools
local function insert_automation_items(envelope, automation_items, time, pools)
  local NEW_POOL = -1
  for _, copied in ipairs(automation_items) do
    local wanted, at = copied.pool, time + copied.at
    local living = pools[wanted.id]
    local is_known = living and is_same_pool(living, wanted)
    local index = r.InsertAutomationItem(
      envelope,
      is_known and (living.new_id or living.id) or NEW_POOL,
      at,
      wanted.seconds
    )
    local function set(name, value)
      r.GetSetAutomationItemInfo(envelope, index, name, value, true)
    end
    for _, name in ipairs(AUTOMATION_ITEM_SETTINGS) do
      set(name, copied[name])
    end
    if not is_known then
      -- no item of this pool is left, or its number means another one now
      fill_pool(envelope, index, wanted.points, at)
      wanted.new_id = math.floor(r.GetSetAutomationItemInfo(envelope, index, "D_POOL_ID", 0, false))
      pools[wanted.id] = wanted
    end
    set("D_PLAYRATE", copied.rate)
    set("D_STARTOFFS", copied.offset)
    set("D_LENGTH", copied.length)
  end
end

local function has_point_near(envelope, time)
  for i = 0, r.CountEnvelopePoints(envelope) - 1 do
    local _, at = r.GetEnvelopePoint(envelope, i)
    if math.abs(at - time) < SAME then
      return true
    end
  end
  return false
end

-- level: the value at this place before there was room. Around the section the curve stays
local function insert_curve(envelope, copied, time, seconds, level, pools)
  local is_flat = copied.is_empty and #copied.automation_items == 0
  if is_flat and same_number(copied.first, level) and same_number(copied.last, level) then
    return
  end
  local stop = time + seconds
  local function add(at, value, shape, tension)
    r.InsertEnvelopePoint(envelope, at, value, shape or SHAPE_LINEAR, tension or 0, false, true)
  end
  local first_place = time + INSIDE
  if time < INSIDE then
    -- nothing stands in front of the section: its own value counts from the first moment on
    first_place = 0
    r.DeleteEnvelopePointRange(envelope, 0, INSIDE)
  elseif not has_point_near(envelope, time) then
    add(time, level)
  end
  if not has_point_near(envelope, stop) then
    add(stop, level)
  end
  local last = copied.points[#copied.points]
  for _, point in ipairs(copied.points) do
    local at = math.max(first_place, math.min(stop - INSIDE, time + point.at))
    add(at, point.value, point.shape, point.tension)
  end
  if last.at < seconds - INSIDE then
    add(stop - INSIDE, copied.last)
  end
  r.Envelope_SortPoints(envelope)
  insert_automation_items(envelope, copied.automation_items, time, pools)
end

local function tracks_by_guid()
  local tracks = {}
  for _, track in ipairs(core.all_tracks()) do
    tracks[r.GetTrackGUID(track)] = track
  end
  local master = r.GetMasterTrack(0)
  tracks[r.GetTrackGUID(master)] = master
  return tracks
end

local function envelopes_by_guid(track)
  local envelopes = {}
  for i = 0, r.CountTrackEnvelopes(track) - 1 do
    local envelope = r.GetTrackEnvelope(track, i)
    local _, guid = r.GetSetEnvelopeInfo_String(envelope, "GUID", "", false)
    envelopes[guid] = envelope
  end
  return envelopes
end

-- {envelope, copied, level} for each envelope of the section that is still there
local function curves_to_insert(section, tracks, time)
  local curves = {}
  for _, track_section in ipairs(section.tracks) do
    local track = tracks[track_section.guid]
    local envelopes = track and envelopes_by_guid(track) or {}
    for _, copied in ipairs(track_section.envelopes) do
      local envelope = envelopes[copied.guid]
      if envelope then
        curves[#curves + 1] =
          { envelope = envelope, copied = copied, level = value_at(envelope, time) }
      end
    end
  end
  return curves
end

local function insert_markers(markers, time)
  local FREE_NUMBER = -1
  for _, marker in ipairs(markers) do
    local stop = marker.stop and time + marker.stop or 0
    r.AddProjectMarker2(
      0,
      marker.stop ~= nil,
      time + marker.at,
      stop,
      marker.name,
      FREE_NUMBER,
      marker.colour
    )
  end
end

-- are there regions in it whose tracks are all gone, as in another project?
local function has_lost_its_tracks(section, tracks)
  local lost = false
  for _, track_section in ipairs(section.tracks) do
    if #track_section.items > 0 then
      if tracks[track_section.guid] then
        return false
      end
      lost = true
    end
  end
  return lost
end

-- Regions at this time are divided, and what follows moves on, on all tracks. tracks: see
-- tracks_by_guid. Returns the new regions
local function insert_at(section, time, tracks)
  local curves = curves_to_insert(section, tracks, time)
  make_room(section, time)
  local new_items, ids, first_group = {}, {}, highest_group()
  for _, track_section in ipairs(section.tracks) do
    local track = tracks[track_section.guid]
    if track then
      insert_items(track, track_section, time, ids, first_group, new_items)
    end
  end
  local pools = living_pools()
  for _, curve in ipairs(curves) do
    insert_curve(curve.envelope, curve.copied, time, section.seconds, curve.level, pools)
  end
  insert_markers(section.markers, time)
  r.UpdateTimeline()
  return new_items
end

-- ---------------- The commands ----------------

-- The regions of a frozen track wait where no command reaches them, and would come back at their old
-- places. true, with a hint, when there is such a track
local function is_held_by_frozen_track()
  local first, count = nil, 0
  for _, track in ipairs(core.all_tracks()) do
    if r.GetMediaTrackInfo_Value(track, "I_FREEZECOUNT") > 0 then
      first = first or track
      count = count + 1
    end
  end
  if count == 0 then
    return false
  end
  local _, name = r.GetTrackName(first)
  local others = count == 2 and " and one more track" or " and " .. count - 1 .. " more tracks"
  show_hint(("Unfreeze “%s”%s first"):format(name, count > 1 and others or ""))
  return true
end

-- everything between the locators goes, on all tracks, what follows moves up
function L.cut_section()
  local left, right = core.locators()
  if right <= left or is_held_by_frozen_track() then
    return
  end
  -- in the same step: reading cuts copies of regions
  undo_step("Cut section between locators", function()
    remember(read_section(left, right))
    if not core.project_goes_on(left) then
      return false
    end
    cut_out(left, right)
  end)
end

function L.copy_section()
  local left, right = core.locators()
  if right <= left then
    show_hint("Set the locators around a section first")
    return
  end
  -- else the sound of the frozen track would be inserted and go through its plug-ins once more
  if is_held_by_frozen_track() then
    return
  end
  core.without_undo_step(function()
    remember(read_section(left, right))
  end)
end

-- between the locators: what follows moves on, on all tracks
function L.insert_silence()
  local left, right = core.locators()
  if right <= left or is_held_by_frozen_track() then
    return
  end
  undo_step("Insert silence between locators", function()
    if not core.project_goes_on(left) then
      return false
    end
    local tempo = tempo_of_silence(left)
    local silence = { seconds = right - left, tempo = tempo, last_bpm = tempo.bpm, changes = {} }
    make_room(silence, left)
    core.renew_skip()
  end)
end

-- The section once more right behind itself. Not with REAPER's own action: with a locked region in a
-- group that copies the others as a whole, and a looped MIDI region plays other notes behind a change of
-- tempo
function L.repeat_section()
  local left, right = core.locators()
  if right <= left or is_held_by_frozen_track() then
    return
  end
  core.undo_step_keeping_marquee("Repeat section between locators", function()
    if not core.project_goes_on(left) then
      return false
    end
    local selected = core.selected_items()
    insert_at(read_section(left, right), right, tracks_by_guid())
    core.select_only_items(selected)
  end)
end

function L.insert_section()
  local section = remembered()
  if not section then
    show_hint("Cut or copy a section between the locators first")
    return
  end
  local tracks = tracks_by_guid()
  if has_lost_its_tracks(section, tracks) then
    show_hint("The tracks of this section are not in this project")
    return
  end
  if is_held_by_frozen_track() then
    return
  end
  undo_step("Insert section at playhead", function()
    local new_items = insert_at(section, core.playhead(), tracks)
    core.select_only_items(new_items)
    core.deselect_hidden_items()
    core.focus_arrange()
  end)
end
