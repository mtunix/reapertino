-- Quantize, delay, velocity offset, dynamics and gate time as settings of the region, as in Logic's
-- inspector: the notes change, but the region remembers how they were played. So another value
-- starts from there again, and "Off" brings the original back. REAPER only knows these changes for
-- good.
-- Used by reapertino_panel_inspector.lua, reapertino_pattern.lua and reapertino_list_data.lua.
--
-- The settings
--   grid      length of one step in quarter notes, 0 = off
--   swing     50 (even) to 75: place of every second step, in percent of two steps
--   strength  0 to 100 percent of the way to the grid
--   delay     ticks (960 for a quarter), later or earlier
--   velocity  -126 to 126, added
--   dynamics  percent of the distance to velocity 64: below 100 loud and soft come together, 0
--             makes all the same
--   gate      percent of the length
--   range     ticks. Above 0: notes that are as near to the grid as this stay where they are; below
--             0: only these move
--
-- The memory is a text of the take (P_EXT:reapertino_quantize):
--   "6;grid;swing;strength;delay;velocity;dynamics;gate;range;start of the source in quarter
--   notes;its length;"
-- and then, for every note:
--   "place:pitch:channel:velocity:length:place played:length played:velocity played"
-- Start and length tell which part of the notes is left after a split. A note that somebody has
-- moved or added since then is not in that list: its place counts as played, and delay, velocity
-- and length as what these settings have made of it, so the next change does not add them once
-- more. One that was only transposed is found by its place. Older texts begin with 5 and have no
-- velocity, dynamics, gate and range, those with 4 also no start and length.
--
-- REAPER ends all sounding notes of a pitch at the first note end, so notes of one pitch must not
-- overlap on the grid: the first one ends where the second begins, and those that begin together
-- end together.
--
-- The notes are read and written as one stream of events (MIDI_GetAllEvts): moving them one by one
-- mixes up notes of the same pitch, and it is slow. Places and lengths are in the ticks of the take
-- (ppq), unless a name says "quarters".
local r = reaper
dofile(debug.getinfo(1, "S").source:match("^@(.*[/\\])") .. "reapertino_compat.lua")

local Q = {}

local KEY = "P_EXT:reapertino_quantize"
local ACTION_CONVERT_TO_IN_PROJECT_MIDI = 40684

-- the menu of the inspector
Q.GRIDS = {
  { "Off", 0 },
  { "1/1 Note", 4 },
  { "1/2 Note", 2 },
  { "1/4 Note", 1 },
  { "1/8 Note", 0.5 },
  { "1/16 Note", 0.25 },
  { "1/32 Note", 0.125 },
  { "1/64 Note", 0.0625 },
  { "1/4 Triplet (1/6)", 2 / 3 },
  { "1/8 Triplet (1/12)", 1 / 3 },
  { "1/16 Triplet (1/24)", 1 / 6 },
  { "1/32 Triplet (1/48)", 1 / 12 },
}

-- the settings in the order of the memory, and what they are when nobody has changed them
local FIELDS = { "grid", "swing", "strength", "delay", "velocity", "dynamics", "gate", "range" }
Q.NORMAL = {
  grid = 0,
  swing = 50,
  strength = 100,
  delay = 0,
  velocity = 0,
  dynamics = 100,
  gate = 100,
  range = 0,
}

function Q.name(grid)
  for _, entry in ipairs(Q.GRIDS) do
    if math.abs(entry[2] - grid) < 1e-6 then
      return entry[1]
    end
  end
  return string.format("%.3g", grid)
end

local function round(number)
  return math.floor(number + 0.5)
end

local function clamp(number, lowest, highest)
  return math.max(lowest, math.min(highest, number))
end

local function ticks_per_quarter(take)
  return r.MIDI_GetPPQPosFromProjQN(take, 1) - r.MIDI_GetPPQPosFromProjQN(take, 0)
end

-- ---------------- The settings of a take ----------------

local function settings_as_text(settings)
  local parts = {}
  for i, field in ipairs(FIELDS) do
    local format = field == "grid" and "%.8g" or "%g"
    parts[i] = string.format(format, settings[field])
  end
  return table.concat(parts, ";")
end

-- Returns the settings, the rest of the memory (the notes), and whether start and length of the
-- source stand in front of the notes
local function read_memory(take)
  local _, text = r.GetSetMediaItemTakeInfo_String(take, KEY, "", false)
  local settings = {}
  if text:sub(1, 2) == "6;" then
    local place = 3
    for _, field in ipairs(FIELDS) do
      local value, next_place = text:match("^(-?[%d.eE+-]+);()", place)
      settings[field] = tonumber(value) or Q.NORMAL[field]
      place = next_place or #text + 1
    end
    return settings, text:sub(place), true
  end

  for field, value in pairs(Q.NORMAL) do
    settings[field] = value
  end
  local kind, grid, swing, strength, delay, rest =
    text:match("^([45]);([%d.eE+-]+);([%d.]+);([%d.]+);(-?[%d.]+);(.*)$")
  if not grid then
    return settings, ""
  end
  settings.grid = tonumber(grid) or 0
  settings.swing = tonumber(swing) or 50
  settings.strength = tonumber(strength) or 100
  settings.delay = tonumber(delay) or 0
  return settings, rest, kind == "5"
end

-- The panel asks for the same settings many times while it draws once, and the text is long.
-- Q.hold(true) keeps what was read until Q.hold(false), so for one drawing only: nothing else can
-- run in between, and undo, another project or another script are always seen the next time.
local held
function Q.hold(on)
  held = on and {} or nil
end

function Q.get(take)
  if not held then
    return (read_memory(take))
  end
  if not held[take] then
    held[take] = read_memory(take)
  end
  return held[take]
end

-- ---------------- What the settings do to one note ----------------

local function changed_velocity(played, settings)
  local distance = (played - 64) * settings.dynamics / 100
  return clamp(round(64 + distance) + settings.velocity, 1, 127)
end

-- what a note that was changed by hand would have been without these settings
local function velocity_before(present, settings)
  local velocity = present
  if settings.dynamics > 0 then
    velocity = 64 + (present - settings.velocity - 64) * 100 / settings.dynamics
  end
  return clamp(round(velocity), 1, 127)
end

local function changed_length(played, settings)
  if settings.gate == 100 then
    return math.max(1, played)
  end
  return math.max(1, round(played * settings.gate / 100))
end

local function length_before(present, settings)
  return math.max(1, round(present * 100 / settings.gate))
end

-- the step of the grid that is nearest to a place, both in quarter notes. The steps count from the
-- bar
local function nearest_step(quarters, settings)
  local _, bar_start, bar_end = r.TimeMap_QNToMeasures(0, quarters + 1e-6)
  local grid = settings.grid
  local index = math.floor((quarters - bar_start) / grid)
  local nearest, nearest_distance
  for i = math.max(0, index - 1), index + 2 do
    local step = bar_start + i * grid
    if i % 2 == 1 then
      step = step + (settings.swing - 50) / 50 * grid
    end
    -- bars that the grid does not divide: the next bar line counts
    if bar_end and step > bar_end then
      step = bar_end
    end
    local distance = math.abs(step - quarters)
    if not nearest_distance or distance < nearest_distance - 1e-9 then
      nearest, nearest_distance = step, distance
    end
  end
  return nearest
end

-- ---------------- The events of a take ----------------

-- One event in the stream: distance to the one before (4 bytes), flags (selected, muted, curve),
-- message
local EVENT = "<i4Bs4"
local NOTE_OFF, NOTE_ON = 8, 9 -- the upper half of the first byte of a message

local function voice_key(channel, pitch)
  return channel << 7 | pitch
end

-- The note that a notation event belongs to: the one with this channel and pitch that begins at the
-- same place. nil for all other events
local function owner_of_notation(message, place, notes)
  local channel, pitch = message:match("^\255\15NOTE (%d+) (%d+) ")
  if not channel then
    return nil
  end
  for i = #notes, 1, -1 do
    local note = notes[i]
    if note.from ~= place then
      return nil
    end
    if note.channel == tonumber(channel) and note.pitch == tonumber(pitch) then
      return note
    end
  end
end

-- Returns three things, or nil when REAPER does not answer:
--   notes   {from, to, channel, pitch, on_message, on_flags, off_message, off_flags, notation =
--           {{flags, message}, ...}}
--   others  all other events {place, flags, message, curve (the packed event that belongs to it, or
--           "")}
--   source_end  the event that marks the end of the source, like the others
local function read_events(take)
  local ok, stream = r.MIDI_GetAllEvts(take, "")
  if not ok then
    return nil
  end
  local notes, others = {}, {}
  local sounding = {} -- [voice] = notes without an end yet
  local last_other
  local place, position = 0, 1
  while position <= #stream do
    local distance, flags, message, next_position = string.unpack(EVENT, stream, position)
    place = place + distance
    local kind, channel = 0, 0
    if #message == 3 then
      kind = message:byte(1) >> 4
    end
    if #message > 0 then
      channel = message:byte(1) & 15
    end

    if kind == NOTE_ON and message:byte(3) > 0 then
      local note = {
        from = place,
        channel = channel,
        pitch = message:byte(2),
        on_message = message,
        on_flags = flags,
        notation = {},
      }
      notes[#notes + 1] = note
      local voice = voice_key(channel, note.pitch)
      sounding[voice] = sounding[voice] or {}
      table.insert(sounding[voice], note)
    elseif kind == NOTE_OFF or kind == NOTE_ON then
      -- As REAPER reads it: the first end counts for all of this pitch. It has to be muted and
      -- selected as its note is, or REAPER does not take it for its end. An end without a beginning
      -- is left out: nothing hears it, and it could cut a note that moves
      local voice = voice_key(channel, message:byte(2))
      for _, note in ipairs(sounding[voice] or {}) do
        note.to, note.off_message, note.off_flags = place, message, note.on_flags
      end
      sounding[voice] = nil
    else
      local owner = owner_of_notation(message, place, notes)
      if owner then
        table.insert(owner.notation, { flags, message })
      elseif last_other and message:sub(1, 5) == "CCBZ " and last_other.place == place then
        -- the curve of the controller in front of it
        last_other.curve = last_other.curve .. string.pack(EVENT, 0, flags, message)
      else
        last_other = { place = place, flags = flags, message = message, curve = "" }
        others[#others + 1] = last_other
      end
    end
    position = next_position
  end

  local source_end = table.remove(others)
  for _, voice in pairs(sounding) do
    for _, note in ipairs(voice) do
      note.to = source_end and source_end.place or note.from + 1
      note.off_message = string.char(NOTE_OFF << 4 | note.channel, note.pitch, 0)
      note.off_flags = note.on_flags
    end
  end
  return notes, others, source_end
end

local function write_events(take, notes, others, source_end)
  -- what begins at the same place: ends first, so that a note can begin where one of its pitch ends
  local RANK_END, RANK_OTHER, RANK_NOTE = 0, 1, 2
  local events = {}
  local function add(place, rank, order, flags, message, followers)
    events[#events + 1] = {
      sort_by = { place, rank, order },
      place = place,
      flags = flags,
      message = message,
      followers = followers,
    }
  end

  for i, event in ipairs(others) do
    add(event.place, RANK_OTHER, i, event.flags, event.message, event.curve)
  end
  table.sort(notes, function(a, b)
    if a.from ~= b.from then
      return a.from < b.from
    end
    if a.to ~= b.to then
      return a.to < b.to
    end
    return a.pitch < b.pitch
  end)
  for i, note in ipairs(notes) do
    local notation = ""
    for _, event in ipairs(note.notation) do
      notation = notation .. string.pack(EVENT, 0, event[1], event[2])
    end
    add(note.from, RANK_NOTE, i, note.on_flags, note.on_message, notation)
    add(note.to, RANK_END, i, note.off_flags, note.off_message, "")
  end
  table.sort(events, function(a, b)
    for i = 1, 3 do
      if a.sort_by[i] ~= b.sort_by[i] then
        return a.sort_by[i] < b.sort_by[i]
      end
    end
    return false
  end)

  local parts, place = {}, 0
  for _, event in ipairs(events) do
    parts[#parts + 1] = string.pack(EVENT, event.place - place, event.flags, event.message)
      .. event.followers
    place = event.place
  end
  if source_end then
    local distance = math.max(0, source_end.place - place)
    parts[#parts + 1] = string.pack(EVENT, distance, source_end.flags, source_end.message)
  end
  return r.MIDI_SetAllEvts(take, table.concat(parts))
end

-- ---------------- Takes that share their notes, takes with a file ----------------

-- Kept for a series of calls: all MIDI takes with the same notes, [take] = {takes}, and the GUID of
-- their pool
local takes_with_same_notes, pool_guids, last_item_count, last_use

local function find_takes_with_same_notes(item_count)
  local by_hash = {}
  takes_with_same_notes, pool_guids, last_item_count = {}, {}, item_count
  for i = 0, item_count - 1 do
    local item = r.GetMediaItem(0, i)
    for k = 0, r.CountTakes(item) - 1 do
      local take = r.GetTake(item, k)
      if take and r.TakeIsMIDI(take) then
        local _, hash = r.MIDI_GetHash(take, false)
        by_hash[hash] = by_hash[hash] or {}
        table.insert(by_hash[hash], take)
        takes_with_same_notes[take] = by_hash[hash]
      end
    end
  end
end

local function pool_guid(take)
  if not pool_guids[take] then
    local _, guid = r.BR_GetMidiTakePoolGUID(take)
    pool_guids[take] = guid or ""
  end
  return pool_guids[take]
end

-- the take and all that share its notes (pooled MIDI, needs SWS): they need the same memory
local function pooled_takes(take)
  local now, item_count = r.time_precise(), r.CountMediaItems(0)
  if
    not takes_with_same_notes
    or not takes_with_same_notes[take]
    or item_count ~= last_item_count
    or now - last_use > 0.2
  then
    find_takes_with_same_notes(item_count)
  end
  local pool = { take }
  local candidates = takes_with_same_notes[take] or {}
  if r.BR_GetMidiTakePoolGUID and #candidates > 1 and pool_guid(take) ~= "" then
    for _, candidate in ipairs(candidates) do
      if candidate ~= take and pool_guid(candidate) == pool_guid(take) then
        pool[#pool + 1] = candidate
      end
    end
  end
  last_use = r.time_precise()
  return pool
end

-- A region that refers to a .mid file: REAPER neither undoes nor saves changes of its notes. So
-- they come into the project first. Returns the take that counts then, and true when that was
-- necessary
local function bring_into_project(take)
  local source = r.GetMediaItemTake_Source(take)
  while source and r.GetMediaSourceParent(source) do
    source = r.GetMediaSourceParent(source)
  end
  if not source or r.GetMediaSourceFileName(source) == "" then
    return take
  end
  local item = r.GetMediaItemTake_Item(take)
  local take_index = math.floor(r.GetMediaItemTakeInfo_Value(take, "IP_TAKENUMBER"))
  local active_take = r.GetActiveTake(item)
  local selection = {}
  for i = 0, r.CountSelectedMediaItems(0) - 1 do
    selection[#selection + 1] = r.GetSelectedMediaItem(0, i)
  end

  r.SelectAllMediaItems(0, false)
  r.SetMediaItemSelected(item, true)
  r.SetActiveTake(take)
  r.Main_OnCommand(ACTION_CONVERT_TO_IN_PROJECT_MIDI, 0)
  take = r.GetTake(item, take_index)

  if r.ValidatePtr2(0, active_take, "MediaItem_Take*") then
    r.SetActiveTake(active_take)
  end
  r.SetMediaItemSelected(item, false)
  for _, selected in ipairs(selection) do
    r.SetMediaItemSelected(selected, true)
  end
  return take, true
end

-- ---------------- How the notes were played ----------------

-- A split cuts the notes in two and counts each part from its own start. Returns how far the notes
-- of this part stood behind the start of the whole. source_start: where the whole began (quarter
-- notes). cut_off: by how much the source is shorter than the whole; below 0: it got longer. When
-- the left edge is pulled out, REAPER puts the new room in front of the notes.
-- Some places are likely; the one where most notes are found in the memory wins.
local function find_shift(take, notes, memory, source_start, cut_off)
  local remembered, places_of_voice = {}, {}
  for place, pitch, channel, velocity in memory:gmatch("(-?%d+):(%d+):(%d+):(%d+):%d+:%-?%d+:%d+") do
    remembered[place .. ":" .. pitch .. ":" .. channel .. ":" .. velocity] = true
    local voice = pitch .. ":" .. channel
    places_of_voice[voice] = places_of_voice[voice] or {}
    if #places_of_voice[voice] < 400 then
      table.insert(places_of_voice[voice], tonumber(place))
    end
  end

  local every = #notes // 200 + 1 -- of many notes some are enough
  local best_shift, best_count = 0, 0
  local function try(shift)
    shift = round(shift)
    if shift < math.min(0, cut_off) - 1 or shift > math.max(0, cut_off) + 1 then
      return
    end
    local count = 0
    for i = 1, #notes, every do
      local note = notes[i]
      local velocity = note.on_message:byte(3)
      local key = (note.from + shift) .. ":" .. note.pitch .. ":" .. note.channel .. ":" .. velocity
      if remembered[key] then
        count = count + 1
      end
    end
    if count > best_count then
      best_shift, best_count = shift, count
    end
  end

  local quarter = ticks_per_quarter(take)
  try((r.MIDI_GetProjQNFromPPQPos(take, 0) - (source_start or 0)) * quarter)
  try(0)
  try(cut_off)
  for i = 1, math.min(3, #notes) do
    local note = notes[i]
    for _, place in ipairs(places_of_voice[note.pitch .. ":" .. note.channel] or {}) do
      try(place - note.from)
    end
  end
  return best_shift
end

-- The notes in the memory, their places counted from the start of the source as it is now:
--   {from, length, velocity (as played), pitch, left_velocity, left_length (as the settings have
--   left it),
--    exact_key, place_key, any_pitch_key}
local function read_remembered_notes(memory, shift)
  local list = {}
  for text in memory:gmatch("%S+") do
    local place, pitch, channel, velocity, length, from, played_length, played_velocity =
      text:match("^(-?%d+):(%d+):(%d+):(%d+):(%d+):(-?%d+):(%d+):?(%d*)$")
    if place then
      place = tonumber(place) - shift
      local place_key = place .. ":" .. pitch .. ":" .. channel
      list[#list + 1] = {
        from = tonumber(from) - shift,
        length = tonumber(played_length),
        velocity = tonumber(played_velocity) or tonumber(velocity),
        pitch = tonumber(pitch),
        left_velocity = tonumber(velocity),
        left_length = tonumber(length),
        exact_key = place_key .. ":" .. velocity .. ":" .. length,
        place_key = place_key,
        any_pitch_key = place .. ":" .. channel .. ":" .. velocity .. ":" .. length,
      }
    end
  end
  return list
end

local function group_by(list, key)
  local groups = {}
  for _, entry in ipairs(list) do
    local value = entry[key]
    groups[value] = groups[value] or {}
    table.insert(groups[value], entry)
  end
  return groups
end

-- takes the first remembered note out of the group that no other note has taken yet
local function take_unused(group)
  while group and #group > 0 do
    local remembered = table.remove(group, 1)
    if not remembered.used then
      remembered.used = true
      return remembered
    end
  end
end

local function by_pitch(a, b)
  return a.pitch < b.pitch
end

-- Gives every note its field played = {from, length, velocity}, when the memory knows it. old: the
-- settings that made the notes what they are
local function find_played_notes(notes, remembered_notes, old)
  -- unchanged since then
  local by_exact_key = group_by(remembered_notes, "exact_key")
  for _, note in ipairs(notes) do
    note.present_from = note.from
    note.present_length = note.to - note.from
    note.place_key = note.from .. ":" .. note.pitch .. ":" .. note.channel
    local velocity = note.on_message:byte(3)
    note.played =
      take_unused(by_exact_key[note.place_key .. ":" .. velocity .. ":" .. note.present_length])
  end

  -- only its length or velocity was changed
  local by_place_key = group_by(remembered_notes, "place_key")
  for _, note in ipairs(notes) do
    local remembered = not note.played and take_unused(by_place_key[note.place_key])
    if remembered then
      local length, velocity = remembered.length, remembered.velocity
      if note.present_length ~= remembered.left_length then
        length = length_before(note.present_length, old)
      end
      local present_velocity = note.on_message:byte(3)
      if present_velocity ~= remembered.left_velocity then
        velocity = velocity_before(present_velocity, old)
      end
      note.played = { from = remembered.from, length = length, velocity = velocity }
    end
  end

  -- only its pitch was changed: of those that begin together the lowest is still the lowest
  local unused, unknown = {}, {}
  for _, remembered in ipairs(remembered_notes) do
    if not remembered.used then
      unused[#unused + 1] = remembered
    end
  end
  table.sort(unused, by_pitch)
  for _, note in ipairs(notes) do
    if not note.played then
      unknown[#unknown + 1] = note
    end
  end
  table.sort(unknown, by_pitch)
  local by_any_pitch_key = group_by(unused, "any_pitch_key")
  for _, note in ipairs(unknown) do
    local velocity = note.on_message:byte(3)
    note.played = take_unused(
      by_any_pitch_key[note.from .. ":" .. note.channel .. ":" .. velocity .. ":" .. note.present_length]
    )
  end
end

-- after a split: what was played beyond the cut does not count
local function forget_beyond_cut(notes, source_end)
  for _, note in ipairs(notes) do
    if note.played then
      if note.played.from >= source_end.place then
        note.played = nil
      else
        note.played.from = math.max(0, note.played.from)
      end
    end
  end
end

-- For the notes that the memory does not know: their place counts as played, and delay, velocity
-- and length as what the old settings have made of it
local function assume_played_notes(take, notes, old)
  local quarter = ticks_per_quarter(take)
  for _, note in ipairs(notes) do
    if not note.played then
      local length = note.present_length
      if old.gate ~= 100 then
        length = length_before(length, old)
      end
      note.played = {
        from = math.max(0, round(note.from - old.delay / 960 * quarter)),
        length = length,
        velocity = velocity_before(note.on_message:byte(3), old),
      }
    end
  end
end

-- ---------------- Where the notes go ----------------

-- the part of the source that the region shows: first and last place. A looped region shows all to
-- its end
local function audible_range(take, source_end)
  local item = r.GetMediaItemTake_Item(take)
  local start = r.GetMediaItemInfo_Value(item, "D_POSITION")
  local first = math.ceil(r.MIDI_GetPPQPosFromProjTime(take, start) - 0.01)
  local last = source_end and source_end.place or math.huge
  if r.GetMediaItemInfo_Value(item, "B_LOOPSRC") == 0 then
    local stop = start + r.GetMediaItemInfo_Value(item, "D_LENGTH")
    last = math.min(last, math.floor(r.MIDI_GetPPQPosFromProjTime(take, stop) + 0.01))
  end
  return first, last
end

-- the place of a note on the grid, before the delay. last: end of what the region shows
local function quantized_place(take, played_from, settings, last)
  local function to_ppq(quarters)
    return r.MIDI_GetPPQPosFromProjQN(take, quarters)
  end
  local quarters = r.MIDI_GetProjQNFromPPQPos(take, played_from)
  local step = nearest_step(quarters, settings)
  -- the last step inside the region, not its end: there the note would be silent
  if played_from < last and to_ppq(step) >= last - 1 then
    step = nearest_step(quarters - settings.grid * 0.75, settings)
  end
  local distance = math.abs(quarters - step) * 960
  local range = settings.range
  local stays = range > 0 and distance <= range or range < 0 and distance > -range
  if stays then
    return played_from
  end
  return to_ppq(quarters + (step - quarters) * settings.strength / 100)
end

-- Notes of one pitch and channel: each ends where the next one begins, and those that begin
-- together end together, with the shortest of them
local function shorten_overlapping_notes(voice)
  table.sort(voice, function(a, b)
    if a.from ~= b.from then
      return a.from < b.from
    end
    return a.to < b.to
  end)
  local first = 1
  while first <= #voice do
    local last = first
    while voice[last + 1] and voice[last + 1].from == voice[first].from do
      last = last + 1
    end
    local stop = voice[first].to
    if voice[last + 1] then
      stop = math.min(stop, voice[last + 1].from)
    end
    for i = first, last do
      voice[i].to = stop
    end
    first = last + 1
  end
end

-- Gives every note its new place, length and velocity. true when a velocity was changed
local function apply_settings(take, notes, settings, source_end)
  local first, last = audible_range(take, source_end)
  local quarter = ticks_per_quarter(take)
  local delay = settings.delay / 960 * quarter
  local moves_notes = settings.grid > 0 or settings.delay ~= 0 or settings.gate ~= 100
  local changes_velocity = settings.velocity ~= 0 or settings.dynamics ~= 100
  local voices, velocity_changed = {}, false

  for _, note in ipairs(notes) do
    local played = note.played
    local place = played.from
    if settings.grid > 0 then
      place = quantized_place(take, played.from, settings, last)
    end
    place = round(place + delay)
    -- what was audible stays audible
    if played.from >= first and place < first then
      place = first
    end
    if played.from < last and place >= last then
      place = last - 1
    end
    -- never outside of the source: that would move all notes, or make it longer, and loops drift
    if source_end then
      place = math.min(place, source_end.place - 1)
    end
    place = math.max(0, place)

    note.from = place
    note.to = place + changed_length(played.length, settings)
    if source_end then
      note.to = math.max(place + 1, math.min(note.to, source_end.place))
    end

    local velocity = played.velocity
    if changes_velocity then
      velocity = changed_velocity(played.velocity, settings)
    end
    if velocity ~= note.on_message:byte(3) then
      note.on_message = note.on_message:sub(1, 2) .. string.char(velocity)
      velocity_changed = true
    end

    if moves_notes then
      local key = voice_key(note.channel, note.pitch)
      voices[key] = voices[key] or {}
      table.insert(voices[key], note)
    end
  end
  for _, voice in pairs(voices) do
    shorten_overlapping_notes(voice)
  end
  return velocity_changed
end

-- ---------------- Changing the settings ----------------

local function notes_as_text(notes)
  local parts = {}
  for _, note in ipairs(notes) do
    parts[#parts + 1] = string.format(
      "%d:%d:%d:%d:%d:%d:%d:%d",
      note.from,
      note.pitch,
      note.channel,
      note.on_message:byte(3),
      note.to - note.from,
      note.played.from,
      note.played.length,
      note.played.velocity
    )
  end
  return table.concat(parts, " ")
end

-- the same for all these takes. Without any setting there is nothing to remember
local function write_memory(pool, settings, notes_text, source_end)
  local settings_text = settings_as_text(settings)
  local is_normal = settings_text == settings_as_text(Q.NORMAL)
  for _, pooled in ipairs(pool) do
    local text = ""
    if not is_normal then
      local source_start = r.MIDI_GetProjQNFromPPQPos(pooled, 0)
      local source_length = source_end and source_end.place or 0
      text = string.format("6;%s;%.6f;%d;", settings_text, source_start, source_length)
        .. notes_text
    end
    r.GetSetMediaItemTakeInfo_String(pooled, KEY, text, true)
  end
end

-- the old settings with the new values in them, inside their limits
local function merge_settings(old, new)
  local settings = {}
  for field, value in pairs(old) do
    settings[field] = value
  end
  for field, value in pairs(new) do
    settings[field] = value
  end
  settings.swing = clamp(settings.swing, 50, 75)
  settings.strength = clamp(settings.strength, 0, 100)
  settings.velocity = clamp(settings.velocity, -126, 126)
  settings.dynamics = clamp(settings.dynamics, 0, 400)
  settings.gate = clamp(settings.gate, 1, 400)
  return settings
end

-- does it change notes? Range, swing and strength mean nothing without a grid
local function has_effect(settings)
  return settings.grid ~= 0
    or settings.delay ~= 0
    or settings.velocity ~= 0
    or settings.dynamics ~= 100
    or settings.gate ~= 100
end

-- New values for a MIDI take, {grid=, swing=, strength=, delay=, velocity=, dynamics=, gate=,
-- range=}; what is left out stays. true when something was changed. The caller makes the undo step.
-- again: the same values once more, for notes that were added or moved since then
function Q.set(take, new, again)
  if held then
    held = {}
  end
  local old, memory, has_source_range = read_memory(take)
  local settings = merge_settings(old, new)
  local same_settings = settings_as_text(old) == settings_as_text(settings)
  if same_settings and not (again and has_effect(settings)) then
    return false
  end
  local was_file
  take, was_file = bring_into_project(take)
  local notes, others, source_end = read_events(take)
  if not notes then
    return false
  end
  -- asked now, while all of them still have the same notes
  local pool = pooled_takes(take)

  local source_start, old_length
  if has_source_range then
    source_start, old_length, memory = memory:match("^(-?[%d.]+);(%d+);(.*)$")
    source_start, old_length = tonumber(source_start), tonumber(old_length)
    memory = memory or ""
  end
  local shift = 0
  if source_end and old_length and source_end.place ~= old_length then
    local cut_off = old_length - source_end.place
    shift = find_shift(take, notes, memory, source_start, cut_off)
  end
  find_played_notes(notes, read_remembered_notes(memory, shift), old)
  if old_length and source_end and source_end.place < old_length then
    forget_beyond_cut(notes, source_end)
  end
  assume_played_notes(take, notes, old)

  local changed = apply_settings(take, notes, settings, source_end)
  for _, note in ipairs(notes) do
    if note.from ~= note.present_from or note.to - note.from ~= note.present_length then
      changed = true
    end
  end
  if same_settings and not changed and not was_file then
    return false
  end
  -- before the notes are sorted: the memory keeps their order
  local notes_text = notes_as_text(notes)
  if changed then
    write_events(take, notes, others, source_end)
    r.MIDI_Sort(take)
  end
  write_memory(pool, settings, notes_text, source_end)
  return true
end

Q.own, Q.place = bring_into_project, nearest_step -- for the list editors
return Q
