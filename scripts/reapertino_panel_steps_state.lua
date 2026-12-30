-- The window of the step sequencer: what it shows, and what is selected in it.
--
-- Loaded by reapertino_panel_steps.lua, which hands over the table `panel`. All parts read the
-- fields of `state` below. state.signature() looks at REAPER several times in a second and loads
-- another region or pattern when something is new there.
--
-- One rule for all that waits, is typed or dragged: it belongs to the take it began on. While
-- something is typed or dragged that take stays on the screen; recorded notes are written before
-- another take is shown and before anything is edited. When the take is gone, they are dropped.
local panel = ...
local r = reaper
local ui, engine, state = panel.ui, panel.engine, panel.state
local changes, recording, strokes = panel.changes, panel.recording, panel.strokes
local mouse = ui.mouse
local floor, max, min = math.floor, math.max, math.min

-- ---------------- The fields ----------------

-- The region that is shown:
--   item, take, track, project
--   kind      "pattern", "plain" (MIDI without a pattern), "audio", "none", or "newer" (a pattern
--             of a newer version of this program)
--   pattern   nil when there is none
--   check, phase, lead    what engine.check() says about its notes
state.kind = "none"
state.check, state.phase, state.lead = "ok", 0, nil

-- While the mouse is down: {pattern = as it will be, original = as it was, name = of the undo step,
-- content = of the take}. See changes.begin()
state.draft = nil

-- the selected steps: {row1, step1 (where it began), row2, step2, show = true when the window has
-- to scroll there}
state.selection = nil
state.selected_rows = {} -- [id] = true
state.subrows = {} -- [pattern and row] = the edit modes of its subrows
state.scroll, state.page = 0, 0 -- first pixel of the rows that is shown; page of steps, from 0
state.on_mode = true -- the selector shows On/Off, not the mode of settings.mode

state.copied_steps, state.copied_row, state.copied_page = nil, nil, nil

-- what notes from the MIDI keyboard do
state.learn = nil -- "add" or "assign"
state.recording = false -- live record
state.step_input = false -- MIDI in

state.bubble = nil -- the value above the step that is dragged: {row = id, line, step, text}
state.carried = nil -- a row that is moved: {from, to}

state.known_steps = {} -- which step sounds now, see engine.step_at()
state.lit = "" -- the same as a text, so a change is noticed

local seen_signature = nil

-- ---------------- Small helpers ----------------

function state.exists(object, kind)
  return object and r.ValidatePtr2(0, object, kind)
end

function state.track_exists()
  return state.exists(state.track, "MediaTrack*")
end

function state.region_exists()
  return state.exists(state.take, "MediaItem_Take*") and state.exists(state.item, "MediaItem*")
end

function state.is_playing()
  return r.GetPlayState() & 1 == 1
end

-- where a new region begins: at the playhead or at the cursor
function state.time_here()
  return state.is_playing() and r.GetPlayPosition2() or r.GetCursorPosition()
end

function state.track_name(track)
  local _, name = r.GetSetMediaTrackInfo_String(track, "P_NAME", "", false)
  if name ~= "" then
    return name
  end
  return "Track " .. floor(r.GetMediaTrackInfo_Value(track, "IP_TRACKNUMBER"))
end

-- the names that REAPER knows for the notes of this track (piano roll, .midnam files)
local note_names = {} -- [channel and pitch] = name or false
function state.note_name(pitch, channel)
  local key = channel << 7 | pitch
  if note_names[key] == nil then
    local name = state.track_exists() and r.GetTrackMIDINoteNameEx(0, state.track, pitch, channel)
    if name == "" then
      name = nil
    end
    note_names[key] = name or false
  end
  return note_names[key] or nil
end

function state.forget_note_names()
  note_names = {}
end

-- the pattern as it is on the screen
function state.shown_pattern()
  return state.draft and state.draft.pattern or state.pattern
end

function state.mode()
  return state.on_mode and "on" or panel.settings.mode
end

function state.set_mode(mode)
  if mode == "on" then
    state.on_mode = true
  else
    state.on_mode = false
    panel.settings.set("mode", mode)
  end
  ui.dirty = true
end

-- ---------------- Selected steps and rows ----------------

-- -> first row, last row, first step, last step; nil when no step is selected
function state.selected_block()
  local s = state.selection
  if not s then
    return
  end
  return min(s.row1, s.row2), max(s.row1, s.row2), min(s.step1, s.step2), max(s.step1, s.step2)
end

function state.select_step(row, step)
  state.selection = { row1 = row, row2 = row, step1 = step, step2 = step }
end

function state.is_step_selected(row, step)
  local first_row, last_row, first, last = state.selected_block()
  return first_row ~= nil
    and row >= first_row
    and row <= last_row
    and step >= first
    and step <= last
end

function state.select_row(row)
  state.selected_rows = { [row.id] = true }
end

-- the rows of the selected steps
function state.select_rows_of_block()
  local first, last = state.selected_block()
  state.selected_rows = {}
  for k = first, last do
    state.selected_rows[state.pattern.rows[k].id] = true
  end
end

-- the topmost selected row. -> row, place
function state.first_selected_row()
  if state.pattern then
    for i, row in ipairs(state.pattern.rows) do
      if state.selected_rows[row.id] then
        return row, i
      end
    end
  end
end

-- The rows of a pattern that a button or menu works on: all selected ones, also when its own row is
-- one of them; else only its own row
function state.rows_to_change(pattern, own_row)
  local rows = {}
  for _, row in ipairs(pattern.rows) do
    if own_row and not state.selected_rows[own_row.id] then
      if row.id == own_row.id then
        rows[#rows + 1] = row
      end
    elseif state.selected_rows[row.id] then
      rows[#rows + 1] = row
    end
  end
  return rows
end

-- the subrows are remembered for each pattern while the window is open
local function subrows_key(row)
  return state.pattern.seed .. ":" .. row.id
end

function state.subrows_of(row)
  return state.subrows[subrows_key(row)]
end

function state.set_subrows(row, modes)
  state.subrows[subrows_key(row)] = modes
end

-- after the pattern was changed: a selection that does not exist any more goes, one row is always
-- selected
function state.repair_selection()
  local pattern, s = state.pattern, state.selection
  if s then
    local rows_gone = max(s.row1, s.row2) > #pattern.rows
    local steps_gone = max(s.step1, s.step2) > pattern.len
    if rows_gone or steps_gone then
      state.selection = nil
    end
  end
  if not state.first_selected_row() then
    state.selected_rows = {}
    if pattern.rows[1] then
      state.select_row(pattern.rows[1])
    end
  end
end

-- ---------------- Which region is shown ----------------

function state.find_track()
  local track = r.GetLastTouchedTrack()
  if not (state.exists(track, "MediaTrack*") and r.IsTrackSelected(track)) then
    track = r.GetSelectedTrack2(0, 0, false)
  end
  if track == r.GetMasterTrack(0) then
    return nil
  end
  return track
end

local function kind_of(take)
  return engine.text(take) ~= "" and "pattern" or "plain"
end

local MOST_SELECTED_REGIONS = 200 -- no more are looked at

-- of the selected regions: one with a pattern, else a MIDI region, else audio
local function find_selected_region()
  local plain, audio
  for i = 0, min(r.CountSelectedMediaItems(0), MOST_SELECTED_REGIONS) - 1 do
    local item = r.GetSelectedMediaItem(0, i)
    local take = r.GetActiveTake(item)
    if take and r.TakeIsMIDI(take) then
      if kind_of(take) == "pattern" then
        return item, take, "pattern"
      end
      plain = plain or item
    else
      audio = audio or item
    end
  end
  if plain then
    return plain, r.GetActiveTake(plain), "plain"
  end
  if audio then
    return audio, nil, "audio"
  end
end

local function find_region_at_playhead()
  local track = state.find_track()
  if not track then
    return nil, nil, "none"
  end
  local time = state.time_here() + 1e-7
  for i = 0, r.CountTrackMediaItems(track) - 1 do
    local item = r.GetTrackMediaItem(track, i)
    local start = r.GetMediaItemInfo_Value(item, "D_POSITION")
    if start > time then
      break
    end
    -- below 0: in an inactive track alternative
    local is_there = r.GetMediaItemInfo_Value(item, "C_LANEPLAYS") >= 0
    if is_there and start + r.GetMediaItemInfo_Value(item, "D_LENGTH") > time then
      local take = r.GetActiveTake(item)
      if take and r.TakeIsMIDI(take) then
        return item, take, kind_of(take)
      end
      return item, nil, "audio"
    end
  end
  return nil, nil, "none"
end

-- The selected region, or the one under the playhead on the selected track. -> item, take, kind
local function find_region()
  local item, take, kind = find_selected_region()
  if item then
    return item, take, kind
  end
  return find_region_at_playhead()
end

local function load(item, take, kind)
  state.forget_note_names()
  state.known_steps = {}
  if take ~= state.take then
    state.draft, state.selection, state.selected_rows = nil, nil, {}
    state.scroll, state.page = 0, 0
  end
  state.item, state.take, state.kind = item, take, kind
  state.track = item and r.GetMediaItemTrack(item) or state.find_track()
  state.project = r.EnumProjects(-1, "")
  state.pattern = nil
  if kind ~= "pattern" then
    return
  end
  state.pattern = engine.read(take)
  if state.pattern then
    state.check, state.phase, state.lead = engine.check(take, state.pattern)
    state.repair_selection()
  else
    local version = tonumber(engine.text(take):match("^(%d+)|")) or 1
    state.kind = version > 1 and "newer" or "plain"
  end
end

-- ---------------- Noticing changes ----------------

local function notes_hash(take)
  local _, hash = r.MIDI_GetHash(take, false, "")
  return hash
end

-- pattern and notes of a take: has somebody else changed it since?
function state.content(take)
  return engine.text(take) .. notes_hash(take)
end

-- everything the window shows of a region, as a text
local function region_signature(item, take, kind)
  local track = item and r.GetMediaItemTrack(item) or state.find_track()
  local parts = { tostring(item), tostring(take), kind, tostring(track), r.CountTracks(0) }
  local function add(value)
    parts[#parts + 1] = value
  end
  if track then
    add(state.track_name(track))
    add(r.GetTrackColor(track))
    add(r.GetMediaTrackInfo_Value(track, "I_FREEZECOUNT"))
  end
  if item then
    for _, name in ipairs({ "D_POSITION", "D_LENGTH", "C_LOCK", "B_LOOPSRC" }) do
      add(r.GetMediaItemInfo_Value(item, name))
    end
  end
  if take then
    if kind == "pattern" then
      add(engine.text(take))
      add(notes_hash(take))
      add(r.GetMediaItemTakeInfo_Value(take, "D_PLAYRATE"))
      add(select(2, r.GetSetMediaItemTakeInfo_String(take, "P_EXT:reapertino_quantize", "", false)))
    end
    add(r.GetTakeName(take))
  end
  return table.concat(parts, "\n")
end

-- the window has written this itself: no reason to load it again
function state.mark_as_seen()
  seen_signature = region_signature(state.item, state.take, "pattern")
end

function state.load_again()
  seen_signature = nil
end

function state.is_typing()
  return ui.edit and ui.edit.id ~= "find" -- the search of the browser belongs to no region
end

function state.is_busy()
  return state.draft or state.carried or state.is_typing() or state.pattern and mouse.held
end

-- forgets everything that is typed, dragged or waits for this take
local function drop()
  state.draft, state.carried, state.bubble = nil, nil, nil
  strokes.current, mouse.held = nil, nil
  if state.is_typing() then
    ui.finish(false)
  end
  recording.forget(state.take)
  ui.dirty = true
end

-- does it in the project that the region belongs to: another tab may be in front by now
function state.in_own_project(action)
  local front = r.EnumProjects(-1, "")
  if not state.project or state.project == front then
    return action()
  end
  if not r.ValidatePtr(state.project, "ReaProject*") then
    return
  end
  r.PreventUIRefresh(1)
  r.SelectProjectInstance(state.project)
  local ok, problem = xpcall(action, debug.traceback)
  r.SelectProjectInstance(front)
  r.PreventUIRefresh(-1)
  if not ok then
    error(problem, 0)
  end
end

-- finishes what is typed, dragged or waits, before another region is shown
local function finish_everything()
  state.in_own_project(function()
    if state.region_exists() then
      if state.is_typing() then
        ui.finish(true)
      end
      if state.draft then
        changes.finish()
      end
      recording.write_waiting(state.take)
    end
    drop()
  end)
end

-- For ui.run(): a text that changes when the window has to be drawn again
function state.signature()
  if state.project and state.project ~= r.EnumProjects(-1, "") then
    finish_everything()
  end
  local item, take, kind
  if state.is_busy() and state.region_exists() then
    item, take, kind = state.item, state.take, kind_of(state.take)
  else
    item, take, kind = find_region()
    if take ~= state.take then
      finish_everything()
    end
  end
  local signature = region_signature(item, take, kind)
  if signature ~= seen_signature then
    local draft = state.draft
    if draft and draft.content ~= state.content(state.take) then
      drop()
    end
    seen_signature = signature
    load(item, take, kind)
  end
  return signature .. (state.draft and "w" or "") .. state.lit
end
