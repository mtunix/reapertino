-- Sections: what all tracks hold between the locators. Cut and copy remember it, Insert Section at
-- Playhead makes room and puts it there.
-- Part of reapertino_core.lua. Inserting silence and repeating a section need no memory: they are in
-- reapertino_core_transport.lua and reapertino_core_region_edit.lua.
--
-- Why not REAPER's clipboard: it leaves out the automation of tracks in closed stacks, tempo and
-- markers, and any later copy would replace it. So the section is a text of our own that stays until
-- REAPER is closed. It is a Lua table:
--   seconds, quarters   its length
--   tempo      what applies at its beginning: {bpm, numerator, denominator}
--   changes    the tempo and signature markers inside: {at = seconds, bpm, numerator, denominator,
--              gradual}
--   markers    {at = seconds, stop = its end for an arrangement marker, name, colour}
--   tracks     {guid, items = {{at, state}}, envelopes = {see read_envelope}}
local L, core = ...
local r = reaper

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

-- ---------------- Reading a section ----------------

local function state_of(item)
  return (select(2, r.GetItemStateChunk(item, "", false)))
end

-- New ids for a copy: two regions with the same one would confuse REAPER. known: {[old] = new}, so
-- aliases that were copied together stay aliases of each other
local function with_new_ids(state, known)
  return (
    state:gsub("{%x+%-%x+%-%x+%-%x+%-%x+}", function(id)
      known[id] = known[id] or r.genGuid("")
      return known[id]
    end)
  )
end

-- The state of the part of a region between the two times. A copy of the region is cut, on a track of
-- its own: REAPER would note the change on any other track, and the next command that changes nothing
-- would get an undo step for it. New ids, else the region would become an alias of the copy.
-- copies: {ids = see with_new_ids, track = made with the first copy}
local function state_of_part(item, left, right, copies)
  if not copies.track then
    local count = r.CountTracks(0)
    r.InsertTrackAtIndex(count, false)
    copies.track = r.GetTrack(0, count)
  end
  local spare = copies.track
  local copy = r.AddMediaItemToTrack(spare)
  r.SetItemStateChunk(copy, with_new_ids(state_of(item), copies.ids), false)
  if item_start(copy) < left - SAME then
    local part = r.SplitMediaItem(copy, left)
    if part then
      r.DeleteTrackMediaItem(spare, copy)
      copy = part
    end
  end
  if item_end(copy) > right + SAME then
    local rest = r.SplitMediaItem(copy, right)
    if rest then
      r.DeleteTrackMediaItem(spare, rest)
    end
  end
  local at, state = item_start(copy), state_of(copy)
  r.DeleteTrackMediaItem(spare, copy)
  return at, state
end

local function read_items(track, left, right, copies)
  local items = {}
  for _, item in ipairs(core.items_on_track(track)) do
    local from, to = item_start(item), item_end(item)
    if from < right - SAME and to > left + SAME then
      local at, state = from, nil
      if from < left - SAME or to > right + SAME then
        at, state = state_of_part(item, left, right, copies)
      else
        state = with_new_ids(state_of(item), copies.ids)
      end
      items[#items + 1] = { at = at - left, state = state }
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
  local SHAPE_SQUARE = 1
  local _, from, value, shape = r.GetEnvelopePoint(envelope, before)
  local has_next, to, next_value = r.GetEnvelopePoint(envelope, before + 1)
  if not has_next or shape == SHAPE_SQUARE or to <= from then
    return value
  end
  return value + (next_value - value) * (time - from) / (to - from)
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

-- {guid, first and last = the values at both ends, points, automation_items}
local function read_envelope(envelope, left, right)
  local _, guid = r.GetSetEnvelopeInfo_String(envelope, "GUID", "", false)
  local points = read_points(envelope, WHOLE_LINE, left, right)
  for _, point in ipairs(points) do
    point.at = point.time - left
    point.time = nil
  end
  return {
    guid = guid,
    first = value_at(envelope, left),
    last = value_at(envelope, right - INSIDE),
    points = points,
    automation_items = read_automation_items(envelope, left, right),
  }
end

-- copies: see state_of_part, the same for all tracks
local function read_track(track, left, right, copies)
  local envelopes = {}
  for i = 0, r.CountTrackEnvelopes(track) - 1 do
    local envelope = r.GetTrackEnvelope(track, i)
    -- the tempo map stands on the master track as an envelope
    local _, name = r.GetEnvelopeName(envelope)
    if name ~= "Tempo map" then
      envelopes[#envelopes + 1] = read_envelope(envelope, left, right)
    end
  end
  return {
    guid = r.GetTrackGUID(track),
    items = read_items(track, left, right, copies),
    envelopes = envelopes,
  }
end

local function tempo_at(time)
  local numerator, denominator, bpm = r.TimeMap_GetTimeSigAtTime(0, time)
  local marker = r.FindTempoTimeSigMarker(0, time + SAME)
  local gradual = marker >= 0 and select(8, r.GetTempoTimeSigMarker(0, marker))
  return { bpm = bpm, numerator = numerator, denominator = denominator, gradual = gradual }
end

local function read_tempo_changes(left, right)
  local changes = {}
  for i = 0, r.CountTempoTimeSigMarkers(0) - 1 do
    local _, time, _, _, bpm, numerator, denominator, gradual = r.GetTempoTimeSigMarker(0, i)
    if time > left + SAME and time < right - SAME then
      changes[#changes + 1] = {
        at = time - left,
        bpm = bpm,
        numerator = numerator,
        denominator = denominator,
        gradual = gradual,
      }
    end
  end
  return changes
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
    tempo = tempo_at(left),
    changes = read_tempo_changes(left, right),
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

local function set_tempo(time, tempo, before)
  -- 0: the signature stays as it is
  local numerator, denominator = tempo.numerator, tempo.denominator
  if before and before.numerator == numerator and before.denominator == denominator then
    numerator, denominator = 0, 0
  end
  r.SetTempoTimeSigMarker(
    0,
    -1,
    time,
    -1,
    -1,
    tempo.bpm,
    numerator,
    denominator,
    tempo.gradual or false
  )
end

local function moves_with_time_only()
  return r.SNM_GetIntConfigVar and r.SNM_GetIntConfigVar("itemtimelock", 1) == 0
end

-- Makes room at this time for the section, with its tempo. What follows keeps its own tempo.
-- REAPER moves things that follow the beats when a tempo is set in front of them: so the room is as
-- many quarter notes long as the section, and gets its length in seconds by the tempo
local function make_room(section, time)
  local around = tempo_at(time)
  local has_own_tempo = #section.changes > 0 or not same_tempo(section.tempo, around)
  local seconds = section.seconds
  if has_own_tempo and not moves_with_time_only() then
    seconds = section.quarters * 60 / around.bpm
  end
  local from, to = r.GetSet_LoopTimeRange2(0, false, false, 0, 0, false)
  local left, right = core.locators()
  core.set_time_selection(time, time + seconds)
  run_action(ACTION_INSERT_SILENCE)
  core.set_time_selection(from, to)
  core.set_locators(left, right)
  if not has_own_tempo then
    return
  end
  set_tempo(time, section.tempo, around)
  local before = section.tempo
  for _, change in ipairs(section.changes) do
    r.SetTempoTimeSigMarker(
      0,
      -1,
      time + change.at,
      -1,
      -1,
      change.bpm,
      math.max(0, change.numerator),
      math.max(0, change.denominator),
      change.gradual
    )
    before = tempo_at(time + change.at + SAME)
  end
  set_tempo(time + section.seconds, around, before)
  -- the tempo moved the locators too. Undo does not know them, so they must not have moved
  core.set_locators(left, right)
  core.set_time_selection(from, to)
  r.UpdateTimeline()
end

local function highest_group()
  local highest = 0
  for i = 0, r.CountMediaItems(0) - 1 do
    highest = math.max(highest, r.GetMediaItemInfo_Value(r.GetMediaItem(0, i), "I_GROUPID"))
  end
  return highest
end

-- adds the regions of one track to the list new_items
local function insert_items(track, track_section, time, ids, first_group, new_items)
  for _, copied in ipairs(track_section.items) do
    local item = r.AddMediaItemToTrack(track)
    r.SetItemStateChunk(item, with_new_ids(copied.state, ids), false)
    r.SetMediaItemInfo_Value(item, "D_POSITION", time + copied.at)
    local group = r.GetMediaItemInfo_Value(item, "I_GROUPID")
    if group > 0 then
      r.SetMediaItemInfo_Value(item, "I_GROUPID", first_group + group)
    end
    new_items[#new_items + 1] = item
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
  local is_flat = #copied.points == 0 and #copied.automation_items == 0
  if is_flat and same_number(copied.first, level) and same_number(copied.last, level) then
    return
  end
  local stop = time + seconds
  local SHAPE_LINEAR = 0
  local function add(at, value, shape, tension)
    r.InsertEnvelopePoint(envelope, at, value, shape or SHAPE_LINEAR, tension or 0, false, true)
  end
  for _, edge in ipairs({ time, stop }) do
    if not has_point_near(envelope, edge) then
      add(edge, level)
    end
  end
  local first, last = copied.points[1], copied.points[#copied.points]
  if not first or first.at > INSIDE then
    add(time + INSIDE, copied.first)
  end
  for _, point in ipairs(copied.points) do
    local at = math.max(time + INSIDE, math.min(stop - INSIDE, time + point.at))
    add(at, point.value, point.shape, point.tension)
  end
  if not last or last.at < seconds - INSIDE then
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

-- ---------------- The commands ----------------

-- everything between the locators goes, on all tracks, what follows moves up
function L.cut_section()
  local left, right = core.locators()
  if right > left then
    -- in the same step: reading cuts copies of regions
    undo_step("Cut section between locators", function()
      remember(read_section(left, right))
      if not core.project_goes_on(left) then
        return false
      end
      core.with_cycle_as_time_selection(function()
        run_action(ACTION_CUT_SECTION)
      end)
    end)
  end
end

function L.copy_section()
  local left, right = core.locators()
  if right <= left then
    show_hint("Set the locators around a section first")
    return
  end
  core.without_undo_step(function()
    remember(read_section(left, right))
  end)
end

-- at the playhead: regions there are divided, and what follows moves on, on all tracks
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
  undo_step("Insert section at playhead", function()
    local time = core.playhead()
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
    core.select_only_items(new_items)
    core.focus_arrange()
  end)
end
