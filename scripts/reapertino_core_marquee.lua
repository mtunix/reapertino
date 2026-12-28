-- The marquee: REAPER's razor edit areas. The commands that move or resize it act on its outer
-- edges, on all tracks. Part of reapertino_core.lua. Adds to core, for the parts that load later:
--   read_marquee, restore_marquee, undo_step_keeping_marquee,
--   reshape_marquee, shift_marquee, step_marquee_edge, step_marquee_track
--
-- A marquee is read as a list with one entry for each track that has areas:
--   { track = track, { start, end, rest }, { start, end, rest }, ... }
-- rest is REAPER's own notation: the envelope in quotes ("" for the items) and the heights for
-- fixed lanes.
local L, core = ...
local r = reaper

local run_action, without_undo_step = core.run_action, core.without_undo_step
local all_tracks, track_number, track_can_be_seen =
  core.all_tracks, core.track_number, core.track_can_be_seen
local item_start, item_end, items_on_track = core.item_start, core.item_end, core.items_on_track
local selected_items, select_only_items = core.selected_items, core.select_only_items

local ACTION_CURSOR_TO_NEXT_TRANSIENT = 40375
local ACTION_CURSOR_TO_PREVIOUS_TRANSIENT = 40376

-- ---------------- Reading and writing ----------------

-- the marquee, its first start and its last end; nil when there is none
local function read_marquee()
  local marquee, first, last = {}, nil, nil
  for _, track in ipairs(all_tracks()) do
    local _, text = r.GetSetMediaTrackInfo_String(track, "P_RAZOREDITS_EXT", "", false)
    if text ~= "" then
      local areas = { track = track }
      for from, to, rest in text:gmatch('([%d%.]+) ([%d%.]+) ("[^"]*"[^,]*)') do
        from, to = tonumber(from), tonumber(to)
        areas[#areas + 1] = { from, to, rest }
        first = math.min(first or from, from)
        last = math.max(last or to, to)
      end
      if #areas > 0 then
        marquee[#marquee + 1] = areas
      end
    end
  end
  if first then
    return marquee, first, last
  end
end
core.read_marquee = read_marquee

local function write_areas(areas)
  local parts = {}
  for _, area in ipairs(areas) do
    if area[2] - area[1] > 1e-6 then
      parts[#parts + 1] = string.format("%.14f %.14f %s", area[1], area[2], area[3])
    end
  end
  r.GetSetMediaTrackInfo_String(areas.track, "P_RAZOREDITS_EXT", table.concat(parts, ","), true)
end

-- puts the marquee back: REAPER drops the areas when a script changes the selection of items.
-- marquee may be nil
local function restore_marquee(marquee)
  for _, areas in ipairs(marquee or {}) do
    write_areas(areas)
  end
end
core.restore_marquee = restore_marquee

-- core.undo_step for a command that selects items one by one to work on them: the marquee is there
-- again afterwards
function core.undo_step_keeping_marquee(name, change)
  core.undo_step(name, function()
    local marquee = read_marquee()
    local result = change()
    restore_marquee(marquee)
    return result
  end)
end

-- ---------------- Moving its edges ----------------

-- the outer edges first and last go to new_first and new_last
local function reshape_marquee(marquee, first, last, new_first, new_last)
  if new_first < 0 or new_last - new_first < 1e-6 then
    return
  end
  for _, areas in ipairs(marquee) do
    for _, area in ipairs(areas) do
      if area[1] - first < 1e-6 or area[1] < new_first then
        area[1] = new_first
      end
      if last - area[2] < 1e-6 or area[2] > new_last then
        area[2] = new_last
      end
    end
    write_areas(areas)
  end
end
core.reshape_marquee = reshape_marquee

-- the whole marquee by so many seconds. first: its first start, it does not go below zero
function core.shift_marquee(marquee, first, seconds)
  if first + seconds < -1e-9 then
    return
  end
  without_undo_step(function()
    for _, areas in ipairs(marquee) do
      for _, area in ipairs(areas) do
        area[1] = math.max(0, area[1] + seconds)
        area[2] = area[2] + seconds
      end
      write_areas(areas)
    end
  end)
end

-- calls try(time) for the start of every note that can be heard in this item
local function each_note_start(item, take, try)
  local from, to = item_start(item), item_end(item)
  for _, note in ipairs(core.read_notes(take)) do
    local time = r.MIDI_GetProjTimeFromPPQPos(take, note.from)
    if time >= from and time < to then
      try(time)
    end
  end
end

-- calls try(time) for the next (1) or previous (-1) transient of every audio item. REAPER finds
-- them with the edit cursor, in selected items
local function each_transient(marquee, audio_items, time, direction, try)
  local selection = selected_items()
  local cursor = r.GetCursorPosition()
  for _, item in ipairs(audio_items) do
    select_only_items({ item })
    r.SetEditCurPos2(0, time, false, false)
    if direction > 0 then
      run_action(ACTION_CURSOR_TO_NEXT_TRANSIENT)
    else
      run_action(ACTION_CURSOR_TO_PREVIOUS_TRANSIENT)
    end
    local transient = r.GetCursorPosition()
    if transient > item_start(item) and transient < item_end(item) then
      try(transient)
    end
  end
  select_only_items(selection)
  r.SetEditCurPos2(0, cursor, false, false)
  restore_marquee(marquee)
end

-- the next (1) or previous (-1) item border, note or transient on the tracks of the marquee
local function next_edge_time(marquee, time, direction)
  local best
  local function try(candidate)
    local is_beyond = (candidate - time) * direction > 1e-4
    if is_beyond and (not best or (candidate - best) * direction < 0) then
      best = candidate
    end
  end

  local audio_items = {}
  for _, areas in ipairs(marquee) do
    for _, item in ipairs(items_on_track(areas.track)) do
      local from, to = item_start(item), item_end(item)
      local take = r.GetActiveTake(item)
      try(from)
      try(to)
      if take and from - time < 1e-4 and time - to < 1e-4 then
        if r.TakeIsMIDI(take) then
          each_note_start(item, take, try)
        else
          audio_items[#audio_items + 1] = item
        end
      end
    end
  end
  -- not while playing, the sound could jump
  if #audio_items > 0 and r.GetPlayState() == 0 then
    each_transient(marquee, audio_items, time, direction, try)
  end
  return best
end

-- The "start" or the "end" goes to the next (1) or previous (-1) border, note or transient. false:
-- there is no marquee
function core.step_marquee_edge(edge, direction)
  local marquee, first, last = read_marquee()
  if not marquee then
    return false
  end
  without_undo_step(function()
    if edge == "start" then
      local time = next_edge_time(marquee, first, direction)
      if time then
        reshape_marquee(marquee, first, last, time, last)
      end
    else
      local time = next_edge_time(marquee, last, direction)
      if time then
        reshape_marquee(marquee, first, last, first, time)
      end
    end
    core.focus_arrange()
  end)
  return true
end

-- ---------------- More and fewer tracks ----------------

-- the next track above (-1) or below (1) that can be seen, or nil
local function next_seen_track(track, direction)
  local index = track_number(track) - 1 + direction
  while index >= 0 do
    local candidate = r.GetTrack(0, index)
    if not candidate or track_can_be_seen(candidate) then
      return candidate
    end
    index = index + direction
  end
end

-- The first or the last track of the marquee (at_bottom) goes one up (-1) or down (1). false: there
-- is no marquee
function core.step_marquee_track(at_bottom, direction)
  local marquee = read_marquee()
  if not marquee then
    return false
  end
  without_undo_step(function()
    local edge = marquee[at_bottom and #marquee or 1]
    local gets_smaller = (direction < 0) == at_bottom
    if gets_smaller then
      if #marquee > 1 then
        r.GetSetMediaTrackInfo_String(edge.track, "P_RAZOREDITS_EXT", "", true)
      end
      return
    end
    local track = next_seen_track(edge.track, direction)
    if not track then
      return
    end
    -- without the areas on automation lanes, they belong to the old track
    local new = { track = track }
    for _, area in ipairs(edge) do
      if area[3]:match('^""') then
        new[#new + 1] = { area[1], area[2], '""' }
      end
    end
    if #new > 0 then
      write_areas(new)
    end
  end)
  return true
end

-- ---------------- Commands ----------------

function L.clear_marquee()
  without_undo_step(core.clear_marquee)
end

-- the edge that is nearer to the mouse goes there; farther: the other one
function L.marquee_click(farther)
  local marquee, first, last = read_marquee()
  if not marquee then
    return
  end
  local time = core.time_at_mouse(true)
  local move_first = time - first < last - time
  if farther then
    move_first = not move_first
  end
  without_undo_step(function()
    if move_first then
      reshape_marquee(marquee, first, last, time, last)
    else
      reshape_marquee(marquee, first, last, first, time)
    end
  end)
end
