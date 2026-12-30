-- The engine of the step sequencer, part 3: a pattern and its region in REAPER. Reads the events of
-- a region, says whether they are still those of its pattern, and writes them.
--
-- Loaded by reapertino_pattern.lua, which hands over the table `engine`. The notes come from
-- engine.make() in reapertino_pattern_notes.lua. The caller makes the undo step.
--
-- pattern.w is what engine.write() has put into the region. It is a part of the pattern's text, so
-- its names cannot change:
--   phase, len, eff, stop, lead   the window that engine.make() got
--   raw      check sum of the notes and controllers that the pattern made
--   quant    the region parameters of the inspector (quantize, delay ...) then, nil: none
--   sum      check sum of what stood in the region after these parameters had worked on it
--   loop     true: the region was looped with L
--   q0       where the source began in the project, in quarters
local engine = ...
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
local floor, ceil, max, min = math.floor, math.ceil, math.max, math.min
local TICKS_PER_QUARTER = engine.TICKS_PER_QUARTER

local PATTERN_KEY = "P_EXT:reapertino_pattern"
local PARAMETERS_KEY = "P_EXT:reapertino_quantize"
local LOOP_KEY = "P_EXT:reapertino_loop"

local ACTION_CONVERT_TO_IN_PROJECT_MIDI = 40684

-- ---------------- Texts that a take carries ----------------

local function take_text(take, key)
  return select(2, r.GetSetMediaItemTakeInfo_String(take, key, "", false))
end

local function set_take_text(take, key, text)
  r.GetSetMediaItemTakeInfo_String(take, key, text, true)
end

function engine.text(take)
  return take_text(take, PATTERN_KEY)
end

function engine.read(take)
  return engine.decode(engine.text(take))
end

-- ---------------- The region parameters of the inspector ----------------

local region_quantize
local function parameters() -- loaded when they are needed
  region_quantize = region_quantize or dofile(HERE .. "reapertino_region_quantize.lua")
  return region_quantize
end

local PARAMETER_NAMES =
  { "grid", "swing", "strength", "delay", "velocity", "dynamics", "gate", "range" }

-- the parameters of a region as a text, "" when all are normal
local function parameters_text(take)
  if take_text(take, PARAMETERS_KEY) == "" then
    return ""
  end
  local values, normal = parameters().get(take), parameters().NORMAL
  local parts, any = {}, false
  for _, name in ipairs(PARAMETER_NAMES) do
    parts[#parts + 1] = name .. " " .. ("%.8g"):format(values[name])
    if math.abs(values[name] - normal[name]) > 1e-9 then
      any = true
    end
  end
  return any and table.concat(parts, " ") or ""
end

local function forget_parameters(takes)
  for _, take in ipairs(takes) do
    if take_text(take, PARAMETERS_KEY) ~= "" then
      set_take_text(take, PARAMETERS_KEY, "")
    end
  end
end

-- the notes as they were before these parameters, out of the memory of
-- reapertino_region_quantize.lua. nil when that memory is about other notes
local function notes_before_parameters(take, count)
  local notes = {}
  local memory = take_text(take, PARAMETERS_KEY)
  local ENTRY = "%-?%d+:(%d+):(%d+):%d+:%d+:(%-?%d+):(%d+):(%d+)"
  for pitch, channel, start, length, velocity in memory:gmatch(ENTRY) do
    start = tonumber(start)
    notes[#notes + 1] = {
      a = start,
      b = start + tonumber(length),
      c = tonumber(channel),
      p = tonumber(pitch),
      v = tonumber(velocity),
    }
  end
  if #notes ~= count then
    return nil
  end
  table.sort(notes, function(x, y)
    if x.a ~= y.a then
      return x.a < y.a
    end
    if x.c ~= y.c then
      return x.c < y.c
    end
    return x.p < y.p
  end)
  return notes
end

-- ---------------- The events of a region ----------------

-- notes that begin together, on one channel and pitch: the shorter one first
local function shorter_first(notes)
  for i = 2, #notes do
    local k = i
    while
      k > 1
      and notes[k].b < notes[k - 1].b
      and notes[k].p == notes[k - 1].p
      and notes[k].a == notes[k - 1].a
      and notes[k].c == notes[k - 1].c
    do
      notes[k], notes[k - 1] = notes[k - 1], notes[k]
      k = k - 1
    end
  end
end

-- Reads a region. bare: without the notes, that is faster. ->
--   notes   in order: {a, b = begin and end, c = channel from 0, p = pitch, v = velocity,
--           f = 2 when it is muted}
--   others  all other events: {t = time, f = flags, m = message, more = the curve behind it}. The
--           names of notes are left out, REAPER writes them anew
--   stop    the end mark: {t, f, m}. Its time is the length of the source
-- nil when the region cannot be read
function engine.events(take, bare)
  local ok, data = r.MIDI_GetAllEvts(take, "")
  if not ok then
    return nil
  end
  local unpack, byte, size = string.unpack, string.byte, #data
  local notes, others, stop = {}, {}, nil
  local open = {} -- [channel and pitch] = notes that have not ended yet
  local time, at, last_other = 0, 1, nil
  while at <= size do
    -- one event: ticks since the one before, flags, length of the message, the message
    local delta, flags, length = unpack("<i4BI4", data, at)
    time = time + delta
    at = at + 9
    local status, pitch, velocity = byte(data, at, at + 2)
    local kind = length == 3 and status >> 4 or 0
    local is_note = kind == 8 or kind == 9
    local message
    if at + length > size or not is_note then
      message = data:sub(at, at + length - 1)
    end
    at = at + length
    if at > size then
      stop = { t = time, f = flags, m = message }
    elseif is_note then
      if not bare then
        local channel = status & 15
        local key = channel << 7 | pitch
        local sounding = open[key]
        if kind == 9 and velocity > 0 then
          local note = { a = time, c = channel, p = pitch, v = velocity, f = flags & 2 }
          notes[#notes + 1] = note
          if sounding then
            sounding[#sounding + 1] = note
          else
            open[key] = { note }
          end
        elseif sounding then
          for _, note in ipairs(sounding) do
            note.b = time
          end
          open[key] = nil
        end
      end
    elseif last_other and message:sub(1, 5) == "CCBZ " and last_other.t == time then
      -- REAPER keeps the shape of a curve in an event of its own behind the controller
      last_other.more = string.pack("<i4Bs4", 0, flags, message)
    elseif #message > 0 and not message:match("^\255\15NOTE ") then
      last_other = { t = time, f = flags, m = message }
      others[#others + 1] = last_other
    end
  end
  if not stop then
    return nil
  end
  for _, sounding in pairs(open) do
    for _, note in ipairs(sounding) do
      note.b = stop.t
    end
  end
  notes = engine.sort_by_number(notes, engine.note_order)
  shorter_first(notes)
  return notes, others, stop
end

-- Which events the automation rows of a pattern write: all others belong to the user and stay where
-- they are. -> function(message) -> true or false
function engine.owned(pattern)
  local mine = {} -- [status byte and, for controllers, their number]
  for _, row in ipairs(pattern.rows) do
    local channel = engine.channel(pattern, row) - 1
    if row.kind == "cc" then
      mine[0xB000 | channel << 8 | row.num] = true
    elseif row.kind == "press" then
      mine[0xD000 | channel << 8] = true
    elseif row.kind == "bend" then
      mine[0xE000 | channel << 8] = true
    end
  end
  return function(message)
    local status = message:byte(1)
    if not status or status >= 0xF0 then
      return false
    end
    return mine[status << 8] or #message > 1 and mine[status << 8 | message:byte(2)] or false
  end
end

-- the events of the automation rows among all others, in order
function engine.owned_events(pattern, others)
  local is_mine, list = engine.owned(pattern), {}
  for _, event in ipairs(others) do
    if is_mine(event.m) then
      list[#list + 1] = event
    end
  end
  engine.sort_events(list)
  return list
end

-- events of the user that a pattern would replace. -> how many
function engine.foreign_events(take, pattern)
  local _, others = engine.events(take, true)
  local before = engine.read(take)
  local was_mine = before and before.w and engine.owned(before)
  local count = 0
  for _, row in ipairs(pattern.rows) do
    if row.kind ~= "note" then
      local would_be_mine = engine.owned({ rows = { row }, ch = pattern.ch })
      for _, event in ipairs(others or {}) do
        if would_be_mine(event.m) and not (was_mine and was_mine(event.m)) then
          count = count + 1
        end
      end
    end
  end
  return count
end

-- Writes all events of a region
local function put_events(take, notes, others, length, stop)
  -- time, kind and place in its list of every event, in one whole number: that sorts fast. Ends of
  -- notes come first, so that a note can begin where one of its pitch ends
  local ENDS, OTHER, BEGINS = 0, 1, 2
  local order = {}
  for i, event in ipairs(others) do
    order[#order + 1] = event.t << 24 | OTHER << 22 | i
  end
  for i, note in ipairs(notes) do
    order[#order + 1] = note.a << 24 | BEGINS << 22 | i
    order[#order + 1] = note.b << 24 | ENDS << 22 | i
  end
  table.sort(order)
  local data, before, pack = {}, 0, string.pack
  for k, number in ipairs(order) do
    local time, kind, i = number >> 24, number >> 22 & 3, number & 0x3FFFFF
    local delta = time - before
    before = time
    if kind == OTHER then
      local event = others[i]
      data[k] = pack("<i4Bs4", delta, event.f, event.m) .. (event.more or "")
    else
      local note = notes[i]
      local status, velocity = 0x80, 0
      if kind == BEGINS then
        status, velocity = 0x90, note.v
      end
      data[k] = pack("<i4BI4BBB", delta, note.f or 0, 3, status | note.c, note.p, velocity)
    end
  end
  -- the end mark: "all notes off"
  local flags = stop and stop.f or 0
  local message = stop and #stop.m == 3 and stop.m or "\xB0\x7B\0"
  data[#data + 1] = pack("<i4Bs4", length - before, flags, message)
  local ok = r.MIDI_SetAllEvts(take, table.concat(data))
  r.MIDI_Sort(take)
  return ok
end

-- ---------------- Check sums ----------------

-- of 64 bits. They are kept in projects: another way to count would call every pattern changed
local PRIME, START = 0x9E3779B97F4A7C15, 0xCBF29CE484222325

local function sum_text(sum)
  return ("%016x"):format(sum ~ sum >> 32)
end

local function notes_sum(notes, length)
  local sum = (START ~ length) * PRIME
  for _, n in ipairs(notes) do
    sum = (sum ~ sum >> 31 ~ (n.a << 31 ~ n.b)) * PRIME
    sum = (sum ~ sum >> 29 ~ (n.c << 16 | n.p << 9 | n.v << 2 | (n.f or 0))) * PRIME
  end
  return sum_text(sum)
end

local function events_sum(events)
  local sum = START
  for _, event in ipairs(events) do
    sum = (sum ~ sum >> 31 ~ (event.t << 9 | event.f & 0xF2)) * PRIME
    for i = 1, #event.m do
      sum = (sum ~ sum >> 29 ~ event.m:byte(i)) * PRIME
    end
  end
  return sum_text(sum)
end

-- ---------------- The region in the project ----------------

-- all takes with the same notes (pooled regions), this one first
function engine.pool(take)
  local takes = { take }
  if not r.BR_GetMidiTakePoolGUID then
    return takes
  end
  local ok, id = r.BR_GetMidiTakePoolGUID(take)
  if not ok or not id or id == "" then
    return takes
  end
  for i = 0, r.CountMediaItems(0) - 1 do
    local item = r.GetMediaItem(0, i)
    for k = 0, r.CountTakes(item) - 1 do
      local other = r.GetTake(item, k)
      if other and other ~= take and r.TakeIsMIDI(other) then
        local pooled, other_id = r.BR_GetMidiTakePoolGUID(other)
        if pooled and other_id == id then
          takes[#takes + 1] = other
        end
      end
    end
  end
  return takes
end

-- The tempo of a region: how many of its ticks are a quarter of the project. The second value is
-- nil, or a function(quarter) -> ticks when that is not the same everywhere (a region with a tempo
-- of its own)
function engine.ticks_per_quarter(take)
  local start = r.MIDI_GetProjQNFromPPQPos(take, 0)
  local ticks = r.MIDI_GetPPQPosFromProjQN(take, start + 1)
  local far = r.MIDI_GetPPQPosFromProjQN(take, start + 64)
  if math.abs(far - 64 * ticks) > 0.01 then
    return ticks,
      function(quarter)
        return r.MIDI_GetPPQPosFromProjQN(take, start + quarter)
      end
  end
  ticks = far / 64
  if math.abs(ticks - floor(ticks + 0.5)) < 1e-6 then
    ticks = floor(ticks + 0.5)
  end
  return ticks
end

-- the loop that L made: Logic repeats the region as it is, from its beginning. Then the source has
-- to keep its length
local function is_looped(item)
  local _, text = r.GetSetMediaItemInfo_String(item, LOOP_KEY, "", false)
  local length = tonumber(text:match("^%S+ %S+ (%S+)"))
  return length and math.abs(length - r.GetMediaItemInfo_Value(item, "D_LENGTH")) < 1e-3 or false
end

-- the part of the source that the region shows, in its ticks. Beyond its length it is repeated
function engine.visible_part(take)
  local item = r.GetMediaItemTake_Item(take)
  local start = r.GetMediaItemInfo_Value(item, "D_POSITION")
  local stop = start + r.GetMediaItemInfo_Value(item, "D_LENGTH")
  return floor(r.MIDI_GetPPQPosFromProjTime(take, start) + 0.5),
    floor(r.MIDI_GetPPQPosFromProjTime(take, stop) + 0.5)
end

function engine.repeats_source(take)
  return r.GetMediaItemInfo_Value(r.GetMediaItemTake_Item(take), "B_LOOPSRC") == 1
end

-- is there silence behind the notes, because the region is longer and does not repeat them?
function engine.has_silent_end(take, length)
  if r.GetMediaItemInfo_Value(r.GetMediaItemTake_Item(take), "B_LOOPSRC") ~= 0 then
    return false
  end
  local _, stop = engine.visible_part(take)
  return stop > length + 1
end

-- ---------------- Does the region still hold what the pattern has written? ----------------

local function same_notes(list, other)
  if #list ~= #other then
    return false
  end
  for i, n in ipairs(list) do
    local m = other[i]
    if
      n.a ~= m.a
      or n.b ~= m.b
      or n.c ~= m.c
      or n.p ~= m.p
      or n.v ~= m.v
      or (n.f or 0) ~= (m.f or 0)
    then
      return false
    end
  end
  return true
end

-- a list of notes as a split leaves it: from tick `start` on, `length` ticks long. lead: a note
-- that began before goes on
local function part_of(notes, start, length, lead)
  local part = {}
  for _, n in ipairs(notes) do
    local a, b = n.a - start, min(n.b - start, length)
    if lead and a < 0 and b > 0 then
      a = 0
    end
    if a >= 0 and a < length then
      part[#part + 1] = { a = a, b = b, c = n.c, p = n.p, v = n.v, f = n.f }
    end
  end
  table.sort(part, function(x, y)
    if x.a ~= y.a then
      return x.a < y.a
    end
    if x.c ~= y.c then
      return x.c < y.c
    end
    if x.p ~= y.p then
      return x.p < y.p
    end
    return x.b < y.b
  end)
  return part
end

-- are all events as they were written? found: see engine.check()
local function is_untouched(take, found, written)
  local controllers = events_sum(found.controllers)
  if notes_sum(found.notes, found.length) .. controllers == written.sum then
    return true
  end
  local parameters_now = parameters_text(take)
  if not written.quant and parameters_now == "" then
    return false
  end
  -- the parameters of the inspector were changed after that: their memory holds the notes before
  local before = notes_before_parameters(take, #found.notes)
  if before and notes_sum(before, found.length) .. controllers == written.raw then
    return true
  end
  return parameters_now == "" and notes_sum(found.notes, found.length) .. controllers == written.raw
end

-- places where the region may begin now, counted from where it began when it was written
local function possible_shifts(take, found, written, all_notes)
  local shifts = {}
  if written.q0 then
    local moved = r.MIDI_GetProjQNFromPPQPos(take, 0) - written.q0
    local ticks = floor(moved * found.ticks_per_quarter + 0.5)
    shifts = { ticks, ticks - 1, ticks + 1 }
  end
  shifts[#shifts + 1] = 0
  shifts[#shifts + 1] = written.len - found.length
  local first = found.notes[1]
  if first then
    for i, note in ipairs(all_notes) do
      if i > 4000 or #shifts > 400 then
        break
      end
      if note.p == first.p and note.c == first.c then
        shifts[#shifts + 1] = note.a - first.a
      end
    end
  end
  return shifts
end

-- Is the region a part of what was written, after a split or a cut? -> where the part begins, and
-- whether a note goes on into it (lead). nil when it is no part
local function find_part(take, pattern, found, written)
  local length = found.length
  local all_notes, all_controllers = engine.make(pattern, {
    phase = written.phase,
    len = written.len,
    eff = written.eff,
    stop = written.stop,
    lead = written.lead,
    at = found.own_tempo,
  })
  local before
  if parameters_text(take) ~= "" then
    before = notes_before_parameters(take, #found.notes)
  end

  -- without the values at the edges: a split may add one there
  local function same_controllers(shift)
    local expected, there = {}, {}
    for _, event in ipairs(all_controllers) do
      local time = event.t - shift
      if time > 0 and time < length - 1 then
        expected[#expected + 1] = { t = time, f = event.f, m = event.m }
      end
    end
    for _, event in ipairs(found.controllers) do
      if event.t > 0 and event.t < length - 1 and event.t < written.len - shift then
        there[#there + 1] = event
      end
    end
    return events_sum(expected) == events_sum(there)
  end

  local tried = {}
  local lowest = min(0, written.len - length) - 1
  local highest = max(0, written.len - length) + 1
  for _, shift in ipairs(possible_shifts(take, found, written, all_notes)) do
    if shift >= lowest and shift <= highest and not tried[shift] then
      tried[shift] = true
      if same_controllers(shift) then
        for _, lead in ipairs({ false, true }) do
          local part = part_of(all_notes, shift, length, lead)
          if same_notes(part, found.notes) or before and same_notes(part, before) then
            return shift, lead
          end
        end
      end
    end
  end
end

-- Does the region still hold what the pattern has written? -> state, phase, lead
--   "ok"       yes. Also a part of it after a split or a cut: phase says where in the pattern it
--              begins now
--   "short"    yes, but the region has got longer than its notes, and REAPER does not repeat them
--   "stretch"  the region was stretched, its notes left the grid
--   "changed"  somebody has edited the notes
--   "new"      the pattern has not been written yet
function engine.check(take, pattern)
  local written = pattern.w
  if not written then
    return "new", 0
  end
  local notes, others, stop = engine.events(take)
  if not notes then
    return "changed", written.phase, written.lead
  end
  local ticks, own_tempo = engine.ticks_per_quarter(take)
  local length = stop.t
  local found = {
    notes = notes,
    controllers = engine.owned_events(pattern, others),
    length = length,
    ticks_per_quarter = ticks,
    own_tempo = own_tempo,
  }
  local is_stretched = math.abs(ticks - written.eff) > 1e-6
  if is_untouched(take, found, written) then
    if not own_tempo and is_stretched then
      return "stretch", written.phase, written.lead
    end
    local state = engine.has_silent_end(take, length) and "short" or "ok"
    return state, written.phase, written.lead
  end

  local shift, lead = find_part(take, pattern, found, written)
  if not shift then
    return "changed", written.phase, written.lead
  end
  local phase = written.phase + shift
  lead = lead or nil
  if is_stretched then
    return "stretch", phase, lead
  end
  local from, to = engine.visible_part(take)
  local notes_end = written.len - shift
  local silent_before = shift < 0 and from < -shift
  local silent_behind = length > notes_end and notes_end < to - 1
  if silent_before or silent_behind or engine.has_silent_end(take, length) then
    return "short", phase, lead
  end
  return "ok", phase, lead
end

-- ---------------- Writing ----------------

-- What has to stand in the source of this region now: the window for engine.make(). options:
--   phase         where the beginning of the source lies in the pattern
--   lead          a note that began before goes on in it
--   source_length the length of the source now, kept when the region is looped with L
--   takes         the regions of the pool
--   least         other events reach that far, they must not get lost
--   keep_silence  the region stays longer than its notes
local function source_window(take, pattern, options)
  local ticks, own_tempo = engine.ticks_per_quarter(take)
  local pattern_ticks = engine.pattern_ticks(pattern)
  local needed, looped = 1, false
  for _, pooled in ipairs(options.takes) do
    local _, stop = engine.visible_part(pooled)
    needed = max(needed, stop)
    looped = looped or is_looped(r.GetMediaItemTake_Item(pooled))
  end
  local window = {
    phase = options.phase,
    eff = ticks,
    at = own_tempo,
    lead = options.lead or nil,
    loop = looped or nil,
  }
  local fill = max(needed, options.least, 240) -- REAPER makes no shorter source
  if looped or options.keep_silence then
    window.len = options.source_length
  elseif own_tempo then
    local times = 1
    while own_tempo(times * pattern_ticks / TICKS_PER_QUARTER) < fill - 0.5 do
      times = times + 1
    end
    window.len = floor(own_tempo(times * pattern_ticks / TICKS_PER_QUARTER) + 0.5)
  else
    local once = pattern_ticks * ticks / TICKS_PER_QUARTER
    local times = max(1, ceil((window.phase + fill) / once - 1e-6))
    window.len = floor(times * once + 0.5) - window.phase
  end
  if own_tempo then
    local once = max(1, own_tempo(pattern_ticks / TICKS_PER_QUARTER))
    window.stop = ceil(pattern_ticks * window.len / once)
  else
    local stop = window.phase + (looped and window.len or min(needed, window.len))
    window.stop = max(1, floor(stop * TICKS_PER_QUARTER / ticks + 0.5))
  end
  return window
end

-- What engine.write() will do. -> the window, the other events, the takes of the pool, the end mark.
-- nil when the region cannot be read
function engine.plan(take, pattern, phase, lead, keep_silence)
  local takes = engine.pool(take)
  local _, others, stop = engine.events(take, true)
  if not others then
    return nil
  end
  local before = engine.read(take)
  local is_mine = engine.owned(pattern)
  local was_mine = before and before.w and engine.owned(before)
  local kept, least = {}, 1
  for _, event in ipairs(others) do
    if not is_mine(event.m) and not (was_mine and was_mine(event.m)) then
      kept[#kept + 1] = event
      least = max(least, event.t + 1)
    end
  end
  phase = phase or 0
  if phase < 0 then
    -- its left edge was pulled out: the pattern repeats to the left too
    local once = engine.pattern_ticks(pattern) * engine.ticks_per_quarter(take) / TICKS_PER_QUARTER
    phase = phase % max(1, floor(once + 0.5))
  end
  local silence = false
  if keep_silence then
    for _, pooled in ipairs(takes) do
      silence = silence or engine.has_silent_end(pooled, stop.t)
    end
  end
  local window = source_window(take, pattern, {
    phase = phase,
    lead = lead,
    source_length = stop.t,
    takes = takes,
    least = least,
    keep_silence = silence,
  })
  return window, kept, takes, stop
end

local function selected_items()
  local items = {}
  for i = 0, r.CountSelectedMediaItems(0) - 1 do
    items[#items + 1] = r.GetSelectedMediaItem(0, i)
  end
  return items
end

-- A region that refers to a .mid file: REAPER neither undoes nor saves changes of its notes, so they
-- come into the project first. -> the take that counts then
local function take_in_project(take)
  local source = r.GetMediaItemTake_Source(take)
  while source and r.GetMediaSourceParent(source) do
    source = r.GetMediaSourceParent(source)
  end
  if not source or r.GetMediaSourceFileName(source) == "" then
    return take
  end
  local item = r.GetMediaItemTake_Item(take)
  local number = floor(r.GetMediaItemTakeInfo_Value(take, "IP_TAKENUMBER"))
  local active, selected = r.GetActiveTake(item), selected_items()
  -- the action works on the active takes of the selected items
  r.SelectAllMediaItems(0, false)
  r.SetMediaItemSelected(item, true)
  r.SetActiveTake(take)
  r.Main_OnCommand(ACTION_CONVERT_TO_IN_PROJECT_MIDI, 0)
  take = r.GetTake(item, number)
  if r.ValidatePtr2(0, active, "MediaItem_Take*") then
    r.SetActiveTake(active)
  end
  r.SetMediaItemSelected(item, false)
  for _, other in ipairs(selected) do
    r.SetMediaItemSelected(other, true)
  end
  return take
end

-- Writes the notes of the pattern into the region, and the pattern itself. Other events of the user
-- stay. keep_silence: a silent part behind the notes stays silent, here and in pooled regions.
-- -> true and the take, or false
function engine.write(take, pattern, phase, lead, keep_silence)
  take = take_in_project(take)
  local window, events, takes, stop = engine.plan(take, pattern, phase, lead, keep_silence)
  if not window then
    return false
  end
  local quant, values = parameters_text(take), nil
  if quant ~= "" then
    values = {}
    for name, value in pairs(parameters().get(take)) do
      values[name] = value
    end
  end
  forget_parameters(takes)

  local notes, controllers = engine.make(pattern, window)
  for _, event in ipairs(controllers) do
    events[#events + 1] = event
  end
  if not put_events(take, notes, events, window.len, stop) then
    return false
  end

  window.raw = notes_sum(notes, window.len) .. events_sum(controllers)
  window.sum = window.raw
  if values then
    -- the parameters of the inspector work on the new notes
    window.quant = quant
    parameters().set(take, values)
    local new_notes, new_others, new_stop = engine.events(take)
    window.sum = notes_sum(new_notes, new_stop.t)
      .. events_sum(engine.owned_events(pattern, new_others))
  end
  window.q0 = r.MIDI_GetProjQNFromPPQPos(take, 0)
  window.at = nil
  pattern.w = window

  local text = engine.encode(pattern)
  for _, pooled in ipairs(takes) do
    set_take_text(pooled, PATTERN_KEY, text)
    if window.loop then
      -- the hidden notes of a loop that wait there belong to older notes
      local loop_notes = dofile(HERE .. "reapertino_loop_notes.lua")
      loop_notes.forget(r.GetMediaItemTake_Item(pooled))
    end
  end
  return true, take
end

-- a plain region from now on, its notes stay
function engine.free(take)
  for _, pooled in ipairs(engine.pool(take)) do
    set_take_text(pooled, PATTERN_KEY, "")
  end
end

-- the notes as the parameters of the inspector have made them are the notes now
function engine.keep_parameters(take)
  forget_parameters(engine.pool(take))
end

-- ---------------- A new region ----------------

-- in an inactive track alternative
local function is_hidden(item)
  return r.GetMediaItemInfo_Value(item, "C_LANEPLAYS") < 0
end

-- A new region with this pattern, one pattern long. It begins with the bar of the time, or behind
-- the region in that bar, and ends before the next region. -> region, or nil and why
function engine.create_region(track, time, pattern, name)
  time = time + 1e-7
  local _, bar = r.TimeMap2_timeToBeats(0, time)
  local start = r.TimeMap2_beatsToTime(0, 0, bar)
  for i = 0, r.CountTrackMediaItems(track) - 1 do
    local item = r.GetTrackMediaItem(track, i)
    local item_start = r.GetMediaItemInfo_Value(item, "D_POSITION")
    local item_stop = item_start + r.GetMediaItemInfo_Value(item, "D_LENGTH")
    if not is_hidden(item) then
      if item_start <= time and item_stop > time then
        return nil, "There is already a region here"
      end
      if item_stop <= time then
        start = max(start, item_stop)
      end
    end
  end
  local start_quarter = r.TimeMap2_timeToQN(0, start)
  local quarters = engine.pattern_ticks(pattern) / TICKS_PER_QUARTER
  local stop = r.TimeMap2_QNToTime(0, start_quarter + quarters)
  for i = 0, r.CountTrackMediaItems(track) - 1 do
    local item = r.GetTrackMediaItem(track, i)
    local item_start = r.GetMediaItemInfo_Value(item, "D_POSITION")
    if item_start > start + 1e-7 and not is_hidden(item) then
      stop = min(stop, item_start)
    end
  end
  local item = r.CreateNewMIDIItemInProj(track, start, stop, false)
  if not item then
    return nil, "REAPER could not make a region here"
  end
  dofile(HERE .. "reapertino_alternatives.lua").put_into_active(item)
  -- pulled longer, REAPER repeats it even while the panel is closed
  r.SetMediaItemInfo_Value(item, "B_LOOPSRC", 1)
  local take = r.GetActiveTake(item)
  r.GetSetMediaItemTakeInfo_String(take, "P_NAME", name or "Pattern", true)
  engine.write(take, pattern)
  return item
end

-- ---------------- For live recording ----------------

-- The usual one (median) of the last 31 values, about a second of rounds. Right from the second
-- value on, and a moment in which the sound falls behind does not count. ring: {} at first
function engine.usual(ring, value)
  ring.i = (ring.i or 0) % 31 + 1
  ring[ring.i] = value
  local sorted = {}
  for i, v in ipairs(ring) do
    sorted[i] = v
  end
  table.sort(sorted)
  return sorted[#sorted // 2 + 1]
end
