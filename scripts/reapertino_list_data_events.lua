-- The events of one MIDI region: read them, plan an edit, write it. A part of
-- reapertino_list_data.lua. What a row and an edit look like: reapertino_list_data_stream.lua.
--
-- The way of an edit: Events.read gives the rows, Events.plan (or paste, grid, doubles ...) makes
-- the edits from them, Events.commit writes them into the project.
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
local Places = dofile(HERE .. "reapertino_list_data_places.lua")
local Stream = dofile(HERE .. "reapertino_list_data_stream.lua")
local Regions = dofile(HERE .. "reapertino_list_data_regions.lua")
local NotePlaces = dofile(HERE .. "reapertino_note_places.lua")
local floor, max, min, abs = math.floor, math.max, math.min, math.abs
local Events = {}

local SELECTED = 1 -- bit of the flags of a row

local function round(value)
  return floor(value + 0.5)
end

-- The grid and the notes that come from a file are the business of the region quantize. Loaded when
-- it is needed for the first time.
local region_quantize
local function quantize_module()
  region_quantize = region_quantize or dofile(HERE .. "reapertino_region_quantize.lua")
  return region_quantize
end

local function raw_stream(take)
  return select(2, r.MIDI_GetAllEvts(take, ""))
end

-- ---------------- Reading ----------------

function Events.midi_take(item)
  local take = item and r.GetActiveTake(item)
  if take and r.TakeIsMIDI(take) then
    return take
  end
end

-- What a region holds:
--   take, item, guid       guid: the number of the take, to find it again after Undo
--   position, length       of the region, in seconds
--   first_tick, last_tick  what the region shows of its source
--   loops                  true: the source is repeated
--   stop                   length of the source in ticks
--   rows                   its events as lines of the list
--   stream, end_mark       all events, for the way back
--   text, project_text     the stream as bytes: as the list has it (it may know a selection that is
--                          not written yet), and as it is in the project
function Events.read(take)
  local ok, text = r.MIDI_GetAllEvts(take, "")
  if not ok then
    return
  end
  local item = r.GetMediaItemTake_Item(take)
  local stream, rows, end_mark = Stream.parse(text)
  local position = r.GetMediaItemInfo_Value(item, "D_POSITION")
  local length = r.GetMediaItemInfo_Value(item, "D_LENGTH")
  return {
    take = take,
    item = item,
    guid = select(2, r.GetSetMediaItemTakeInfo_String(take, "GUID", "", false)),
    position = position,
    length = length,
    first_tick = r.MIDI_GetPPQPosFromProjTime(take, position) - 0.01,
    last_tick = r.MIDI_GetPPQPosFromProjTime(take, position + length) - 0.01,
    loops = r.GetMediaItemInfo_Value(item, "B_LOOPSRC") == 1,
    stop = end_mark and end_mark.tick or 0,
    rows = rows,
    stream = stream,
    end_mark = end_mark,
    text = text,
    project_text = text,
  }
end

-- ---------------- Places inside of the source ----------------

-- A tick of the source as quarter notes of the project.
function Events.q(events, tick)
  return r.MIDI_GetProjQNFromPPQPos(events.take, tick)
end

function Events.ticks(events, q)
  return r.MIDI_GetPPQPosFromProjQN(events.take, q)
end

-- Does the region play this tick of the source? In a loop also in a later round.
function Events.heard(events, tick)
  if tick >= events.first_tick and tick < events.last_tick then
    return true
  end
  if not events.loops or events.stop < 1 then
    return false
  end
  if tick < events.first_tick then
    tick = tick + events.stop
  end
  return tick >= events.first_tick and tick < events.last_tick
end

-- A time of the project as a tick of the source, nil outside of the region.
function Events.playhead(events, time)
  local finish = events.position + events.length
  if time < events.position - 1e-9 or time >= finish - 1e-9 then
    return
  end
  local tick = r.MIDI_GetPPQPosFromProjTime(events.take, time)
  if events.loops and events.stop > 0 then
    return tick % events.stop
  elseif tick <= events.stop then
    return tick
  end
end

-- The ticks from one place to another that is so many quarter notes away: never nothing, and the
-- same way there and back.
function Events.way(events, tick, distance_q)
  if distance_q == 0 then
    return 0
  end
  local distance = Events.ticks(events, Events.q(events, tick) + distance_q) - tick
  local ticks = max(1, round(abs(distance)))
  if distance < 0 then
    return -ticks
  end
  return ticks
end

-- ---------------- The numbers of a row ----------------

-- what: "t", "len", "ch" (1 to 16), "num", "val", "info" (pitch bend, -8192 to 8191). nil: the row
-- has none.
function Events.get(row, what)
  if what == "t" then
    return row.t
  elseif what == "len" then
    return row.b and row.b - row.t
  end
  local kind = row.k
  if kind == "sysex" or kind == "text" then
    return
  end
  if what == "ch" then
    return row.c + 1
  end
  local data1, data2 = row.m:byte(2, 3)
  if kind == "prog" or kind == "touch" then
    -- these have one number only
    if what == "val" then
      return data1
    end
    return
  end
  if what == "num" then
    return data1
  elseif what == "val" then
    return data2
  elseif what == "info" and kind == "bend" then
    return (data2 << 7 | data1) - 8192
  end
end
local get = Events.get

-- The lowest and the highest value.
function Events.limits(events, row, what)
  if what == "t" then
    local length = row.b and max(1, row.b - row.t) or 0
    return 0, max(0, events.stop - length)
  elseif what == "len" then
    return 1, max(1, events.stop - row.t)
  elseif what == "ch" then
    return 1, 16
  elseif what == "info" then
    return -8192, 8191
  elseif what == "val" and row.k == "note" then
    -- velocity 0 would be a note end
    return 1, 127
  end
  return 0, 127
end
local limits = Events.limits

-- ---------------- Planning an edit ----------------

-- The rows that go along: values and lengths change only in rows of the same kind.
local function rows_to_change(rows, what)
  local lead, list = rows[1], {}
  for _, row in ipairs(rows) do
    if get(row, what) and (what == "t" or what == "ch" or row.k == lead.k) then
      list[#list + 1] = row
    end
  end
  return list
end

-- The way that all rows can go before the first one reaches its limit.
local function common_distance(events, rows, what, distance)
  for _, row in ipairs(rows) do
    local value = get(row, what)
    local lowest, highest = limits(events, row, what)
    if distance < 0 then
      distance = max(distance, min(0, lowest - value))
    else
      distance = min(distance, max(0, highest - value))
    end
  end
  return distance
end

-- A row at another tick keeps its length, as far as the source reaches.
local function moved_to(events, row, tick)
  local finish = row.b and min(events.stop, tick + max(1, row.b - row.t))
  return { t = tick, b = finish }
end

local function edit_with_value(events, row, what, value)
  if what == "t" then
    return moved_to(events, row, value)
  elseif what == "len" then
    return { b = row.t + value }
  elseif what == "ch" then
    return { c = value - 1 }
  elseif what == "info" then
    local bend = value + 8192
    return { data1 = bend & 127, data2 = bend >> 7 }
  elseif what == "num" or row.k == "prog" or row.k == "touch" then
    return { data1 = value }
  end
  return { data2 = value }
end

-- What a change of one number makes of the rows: {[row] = edit}, or nil when nothing changes, and
-- how far the first row goes. rows: the first one is the one under the mouse.
-- how: nil = all keep their distance and stop together, "past" = each stops at its own limit,
-- "same" = all get the value of the first.
function Events.plan(events, rows, what, distance, how)
  local lead = rows[1]
  if not lead or not get(lead, what) then
    return
  end
  local list = rows_to_change(rows, what)
  if not how then
    distance = common_distance(events, list, what, distance)
  end
  local function clamp(row, value)
    local lowest, highest = limits(events, row, what)
    return max(lowest, min(highest, value))
  end
  local lead_value = get(lead, what)
  local lead_goal = clamp(lead, lead_value + distance)
  local edits
  for _, row in ipairs(list) do
    local value = get(row, what)
    local goal = value + distance
    if how == "same" then
      goal = lead_goal
    end
    goal = clamp(row, goal)
    if goal ~= value then
      edits = edits or {}
      edits[row] = edit_with_value(events, row, what, goal)
    end
  end
  return edits, lead_goal - lead_value
end

-- The message of a row with its edit.
Events.message = Stream.message

-- The bytes of the whole take after an edit.
Events.build = Stream.build

-- ---------------- Writing ----------------

-- No MIDI_Sort: the text is sorted, and REAPER would put selected controllers in front of all
-- others at their place, which tears an RPN apart when one part of it is selected.
function Events.write(take, text)
  return NotePlaces.write_text(take, text)
end

-- Does the region refer to a .mid file? REAPER neither undoes nor saves changes of its notes, so
-- they come into the project first (own in reapertino_region_quantize.lua).
function Events.from_file(take)
  local source = r.GetMediaItemTake_Source(take)
  while source and r.GetMediaSourceParent(source) do
    source = r.GetMediaSourceParent(source)
  end
  return source and r.GetMediaSourceFileName(source) ~= "" or false
end

-- An edit belongs to the project, the take and the events it began on. In the meantime the piano
-- roll, an action or Undo may have changed the take: then the edit is laid on what is there now,
-- and everything else stays as it is. When an edited event is not there any more as it was, the
-- edit is left out with this sentence.
Events.GONE = "This was changed elsewhere in the meantime: the edit was left out."

-- Is the take still there, in the project that is shown? Undo makes new takes: the same one is
-- found by its number.
function Events.alive(events)
  if not r.ValidatePtr2(0, events.take, "MediaItem_Take*") then
    events.take = r.GetMediaItemTakeByGUID(0, events.guid)
  end
  if not events.take or not r.TakeIsMIDI(events.take) then
    return false
  end
  events.item = r.GetMediaItemTake_Item(events.take)
  -- ValidatePtr2 says yes to a take of any project that is open
  return r.GetItemProjectContext(events.item) == r.EnumProjects(-1)
end

-- Equal events have the same key.
local function row_key(row)
  return row.k .. row.t .. ":" .. (row.b or "") .. ":" .. row.m
end

-- {[old row] = the same event as it was read now}. Of equal events the first is the first.
local function match_rows(old_rows, rows)
  local rows_by_key, used = {}, {}
  for _, row in ipairs(rows) do
    local key = row_key(row)
    rows_by_key[key] = rows_by_key[key] or {}
    table.insert(rows_by_key[key], row)
  end
  local same = {}
  for _, row in ipairs(old_rows) do
    local key = row_key(row)
    if rows_by_key[key] then
      used[key] = (used[key] or 0) + 1
      same[row] = rows_by_key[key][used[key]]
    end
  end
  return same
end

-- Does the edit change nothing but the selection of an event?
local function is_selection_only(row, edit)
  if row.new or not edit.f or row.f ~ edit.f ~= SELECTED then
    return false
  end
  for field in pairs(edit) do
    if field ~= "f" then
      return false
    end
  end
  return true
end

-- The edit of an old row for the same event as it is now: only the flags that the edit changes.
local function transfer_edit(edit, row, current)
  local copy = {}
  for field, value in pairs(edit) do
    copy[field] = value
  end
  if edit.f and not row.new then
    local changed_flags = row.f ~ edit.f
    copy.f = current.f & ~changed_flags | edit.f & changed_flags
  end
  return copy
end

-- The events as they are in the project now, and the edits for them. nil when the edit does not fit
-- any more.
local function renew(events, edits)
  if not Events.alive(events) then
    return
  end
  if raw_stream(events.take) == events.project_text then
    return events, edits
  end
  local now = Events.read(events.take)
  local same = match_rows(events.rows, now.rows)
  -- a selection that only the list knows
  if events.text ~= events.project_text then
    local wanted = {}
    for _, row in ipairs(events.rows) do
      if row.f & SELECTED ~= 0 and same[row] then
        wanted[same[row]] = true
      end
    end
    Events.select(now, wanted, true)
  end
  local new_edits = {}
  for row, edit in pairs(edits) do
    local current = row.new and row or same[row]
    if current then
      local new_edit = transfer_edit(edit, row, current)
      new_edits[current] = new_edit
      -- the source may be shorter now
      if max(new_edit.t or current.t, new_edit.b or 0) > now.stop then
        return
      elseif row.new and max(row.t + 1, row.b or 0) > now.stop then
        return
      end
    elseif not is_selection_only(row, edit) then
      return
    end
  end
  return now, new_edits
end

-- Writes an edit into the project. Returns the take, which is a new one when the notes came out of
-- a file, or false and perhaps a sentence why not.
function Events.commit(events, edits)
  if not edits or not next(edits) then
    return false
  end
  local now
  now, edits = renew(events, edits)
  if not now then
    return false, Events.GONE
  end
  local obstacle = Regions.item_lock_message(now.item)
  if obstacle then
    return false, obstacle
  end
  local text = Events.build(now, edits)
  local take = quantize_module().own(now.take)
  Events.write(take, text)
  r.UpdateItemInProject(now.item)
  if take == now.take and raw_stream(take) == now.project_text then
    return false
  end
  return take
end

-- ---------------- Selection ----------------

-- Selects exactly the wanted rows: {[row] = true}. only_here: in the list, not in the project.
-- REAPER counts the selection of notes as a change of the project (so does its piano roll, "Select
-- events"): without a step of its own the next command, whatever it is, makes a step "(Unknown
-- action)", and Redo is lost.
function Events.select(events, wanted, only_here)
  local changed = false
  for _, row in ipairs(events.rows) do
    local flags = row.f & ~SELECTED
    if wanted[row] then
      flags = flags | SELECTED
    end
    if flags ~= row.f then
      row.f = flags
      changed = true
    end
  end
  if not changed then
    return false
  end
  events.text = Stream.with_flags_of_rows(events.stream, events.end_mark)
  if not only_here then
    Events.write_selection(events)
  end
  return true
end

-- Brings a selection of the list into the project.
function Events.write_selection(events)
  if events.text == events.project_text then
    return false
  end
  events.project_text = events.text
  Events.write(events.take, events.text)
  return true
end

-- ---------------- New events ----------------

-- the bytes of a new event: status, data
local NEW_MESSAGES = {
  note = { 0x90, 60, 80 },
  ctrl = { 0xB0, 1, 64 },
  bend = { 0xE0, 0, 64 },
  prog = { 0xC0, 0 },
  touch = { 0xD0, 64 },
  poly = { 0xA0, 60, 64 },
}
local NEW_SYSEX = "\xF0\x7D\xF7"
local NEW_TEXT = "\xFF\x01Text"
local NEW_NOTE_LENGTH = 0.25 -- quarter notes

-- A new row for Events.commit: {[row] = {}}.
function Events.new(events, kind, tick)
  local row = {
    k = kind,
    t = max(0, min(round(tick), events.stop - 1)),
    c = 0,
    f = SELECTED,
    new = true,
  }
  if kind == "sysex" then
    row.m = NEW_SYSEX
  elseif kind == "text" then
    row.m = NEW_TEXT
  else
    row.m = string.char(table.unpack(NEW_MESSAGES[kind]))
  end
  if kind == "note" then
    local finish = Events.ticks(events, Events.q(events, row.t) + NEW_NOTE_LENGTH)
    row.b = min(events.stop, row.t + max(1, round(finish - row.t)))
    row.end_message = string.char(0x80, 60, 0)
  end
  return row
end

-- ---------------- Copy and paste ----------------

-- The clipboard: a list of {q (from the first one), length (in quarter notes), row}, and from:
-- where the first one was.
function Events.copy(events, rows)
  local first_tick = math.huge
  for _, row in ipairs(rows) do
    first_tick = min(first_tick, row.t)
  end
  local from = Events.q(events, first_tick)
  local clip = { from = from }
  for _, row in ipairs(rows) do
    local q = Events.q(events, row.t)
    clip[#clip + 1] = {
      q = q - from,
      length = row.b and Events.q(events, row.b) - q,
      row = row,
    }
  end
  return clip
end

-- How many ticks lie before the round of the loop in which this place is.
local function ticks_before_round(events, q)
  local tick = Events.ticks(events, q)
  local in_later_round = events.loops
    and events.stop > 0
    and tick >= events.stop
    and Places.time(q) < events.position + events.length
  if in_later_round then
    return tick // events.stop * events.stop
  end
  return 0
end

-- The edits that add the clipboard at a place, selected instead of what was selected. Events that
-- find no place in the region are not lost in silence: their number comes second.
function Events.paste(events, clip, q)
  local edits, left_out = {}, 0
  for _, row in ipairs(events.rows) do
    if row.f & SELECTED ~= 0 then
      edits[row] = { f = row.f & ~SELECTED }
    end
  end
  -- in a later round of a loop: into the source
  local round_start = ticks_before_round(events, q)
  for i, copied in ipairs(clip) do
    local start = Events.ticks(events, q + copied.q)
    local tick = round(start - round_start)
    if tick < 0 or tick >= events.stop then
      left_out = left_out + 1
    else
      local row = {}
      for field, value in pairs(copied.row) do
        row[field] = value
      end
      row.t = tick
      row.f = row.f | SELECTED
      row.new = true
      row.lost_end = nil
      row.order = i
      if copied.length then
        local finish = Events.ticks(events, q + copied.q + copied.length)
        row.b = min(events.stop, tick + max(1, round(finish - start)))
      end
      edits[row] = {}
    end
  end
  return edits, left_out
end

-- ---------------- Functions of the list ----------------

-- The edits that bring the rows to the nearest step of the grid, counted from the bar, and how many
-- stay because their step is the end of the region.
function Events.grid(events, rows, grid)
  local Quantize = quantize_module()
  local edits, staying = {}, 0
  for _, row in ipairs(rows) do
    local q = Quantize.place(Events.q(events, row.t), { grid = grid, swing = 50 })
    local tick = max(0, round(Events.ticks(events, q)))
    if tick >= events.stop then
      staying = staying + 1
    elseif tick ~= row.t then
      edits[row] = moved_to(events, row, tick)
    end
  end
  return edits, staying
end

-- The grids for a menu: list of {name, quarter notes}.
function Events.grids()
  return quantize_module().GRIDS
end

-- The edits that delete events that are there twice: the same note, or the same message, at one
-- tick.
function Events.doubles(_, rows)
  local seen, edits = {}, {}
  for _, row in ipairs(rows) do
    local content = row.k == "note" and row.m:byte(2) or row.m
    local key = row.t .. row.k .. row.c .. ":" .. content
    if seen[key] then
      edits[row] = { del = true }
    end
    seen[key] = true
  end
  return edits
end

-- ---------------- SysEx and texts as somebody types them ----------------

function Events.hex(message)
  local bytes = {}
  for i = 1, #message do
    bytes[i] = ("%02X"):format(message:byte(i))
  end
  return table.concat(bytes, " ")
end

-- A typed SysEx message, nil when it is none. F0 and F7 may be left out.
function Events.from_hex(text)
  if text:find("[^%x%s,]") then
    return
  end
  local bytes = {}
  for word in text:gmatch("%x+") do
    if #word % 2 == 1 then
      word = "0" .. word
    end
    for pair in word:gmatch("%x%x") do
      bytes[#bytes + 1] = tonumber(pair, 16)
    end
  end
  if bytes[1] == 0xF0 then
    table.remove(bytes, 1)
  end
  if bytes[#bytes] == 0xF7 then
    table.remove(bytes)
  end
  if #bytes == 0 then
    return
  end
  for _, value in ipairs(bytes) do
    if value > 127 then
      return
    end
  end
  return "\xF0" .. string.char(table.unpack(bytes)) .. "\xF7"
end

-- What a SysEx event or a text contains, and the message for something else in it (nil when that is
-- none).
function Events.content(row)
  if row.k == "sysex" then
    return Events.hex(row.m)
  end
  -- the first two bytes say which kind of text it is
  return row.m:sub(3)
end

function Events.message_with_content(row, content)
  if row.k == "sysex" then
    return Events.from_hex(content)
  end
  return row.m:sub(1, 2) .. content
end

-- ---------------- Names of controllers ----------------

-- The names of the MIDI standard, short. Each with its number: a list that counts by itself went
-- wrong here once.
Events.CONTROL = {
  [0] = "Bank MSB",
  [1] = "Modulation",
  [2] = "Breath",
  [4] = "Foot Control",
  [5] = "Portam. Time",
  [6] = "Data MSB",
  [7] = "Volume",
  [8] = "Balance",
  [10] = "Pan",
  [11] = "Expression",
  [12] = "Effect 1",
  [13] = "Effect 2",
  [16] = "General 1",
  [17] = "General 2",
  [18] = "General 3",
  [19] = "General 4",
  [64] = "Sustain",
  [65] = "Portamento",
  [66] = "Sostenuto",
  [67] = "Soft Pedal",
  [68] = "Legato",
  [69] = "Hold 2",
  [70] = "Variation",
  [71] = "Resonance",
  [72] = "Release Time",
  [73] = "Attack Time",
  [74] = "Cutoff",
  [75] = "Decay Time",
  [76] = "Vibrato Rate",
  [77] = "Vibrato Depth",
  [78] = "Vibrato Delay",
  [79] = "Sound Ctrl 10",
  [80] = "General 5",
  [81] = "General 6",
  [82] = "General 7",
  [83] = "General 8",
  [84] = "Portam. Ctrl",
  [88] = "Fine Velocity",
  [91] = "Reverb",
  [92] = "Tremolo",
  [93] = "Chorus",
  [94] = "Detune",
  [95] = "Phaser",
  [96] = "Data +1",
  [97] = "Data -1",
  [98] = "NRPN LSB",
  [99] = "NRPN MSB",
  [100] = "RPN LSB",
  [101] = "RPN MSB",
  [120] = "All Sound Off",
  [121] = "Reset Ctrls",
  [122] = "Local Control",
  [123] = "All Notes Off",
  [124] = "Omni Off",
  [125] = "Omni On",
  [126] = "Mono On",
  [127] = "Poly On",
}
-- 32 to 63: the fine half of 0 to 31
for i = 0, 31 do
  local name = Events.CONTROL[i]
  if name then
    Events.CONTROL[i + 32] = name:gsub(" MSB$", "") .. " LSB"
  end
end

return Events
