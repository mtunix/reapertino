-- The window of the step sequencer: changing the pattern. Every change is one undo step, a stroke
-- of the mouse over several steps too.
--
-- Loaded by reapertino_panel_steps.lua, which hands over the table `panel`.
--   changes.apply()              one change at once: buttons, menus, keys
--   changes.begin(), finish()    a drag: state.draft is shown while the mouse is down, and written
--                                when it is released
local panel = ...
local r = reaper
local ui, engine, state = panel.ui, panel.engine, panel.state
local changes, recording, sound = panel.changes, panel.recording, panel.sound

local UNDO_ITEMS = 4 -- REAPER's flag for undo: only regions have changed

-- ---------------- May the region be changed? ----------------

-- why this region cannot be changed now, nil when it can. Without arguments: the one that is shown
function changes.why_not(item, take)
  item, take = item or state.item, take or state.take
  if not state.exists(item, "MediaItem*") or not state.exists(take, "MediaItem_Take*") then
    return "This region is gone."
  end
  if r.GetMediaItemInfo_Value(item, "C_LOCK") & 1 == 1 then
    return "This region is locked. Unlock it first."
  end
  if r.GetMediaTrackInfo_Value(r.GetMediaItemTrack(item), "I_FREEZECOUNT") > 0 then
    return "This track is frozen. Unfreeze it first."
  end
end

-- results of engine.check() where the user has to choose first, see the banner
changes.QUESTION = {
  changed = "The notes of this region were changed elsewhere. Choose above which ones count.",
  stretch = "This region was stretched. Choose above what counts.",
}

-- true, or false and a message
local function is_allowed()
  if not state.pattern then
    return false
  end
  local problem = changes.why_not() or changes.QUESTION[state.check]
  if problem then
    ui.say(problem, true, 6)
    return false
  end
  return true
end

function changes.is_ready()
  recording.write_waiting()
  return is_allowed()
end

-- true, or false and a message: for actions that work on the region itself, not on its pattern
function changes.is_region_free()
  local problem = changes.why_not()
  if problem then
    ui.say(problem, true, 6)
    return false
  end
  return true
end

-- a change of the project that is no pattern: name of the undo step, action (returns false when
-- nothing was done)
function changes.undo_step(name, action)
  ui.change(name, action, UNDO_ITEMS)
end

-- ---------------- Writing ----------------

-- fill: also the silent part of a region that is longer than its notes
function changes.write(pattern, name, fill)
  local ok, take
  changes.undo_step(name, function()
    ok, take = engine.write(state.take, pattern, state.phase, state.lead, not fill)
    if not ok then
      return false
    end
    state.take = take
  end)
  if not ok then
    state.load_again()
    ui.say("REAPER did not take the notes.", true, 6)
    return
  end
  state.pattern, state.known_steps = pattern, {}
  state.check, state.phase, state.lead = engine.check(state.take, pattern)
  state.repair_selection()
  state.mark_as_seen()
  sound.restart_preview()
end

-- writes the pattern when it differs. -> true when it does
function changes.commit(pattern, name)
  if engine.encode(pattern, true) == engine.encode(state.pattern, true) then
    return false
  end
  changes.write(pattern, name)
  return true
end

-- One change: name of the undo step, change(pattern) works on a copy. -> true when something is new
function changes.apply(name, change)
  if state.draft or not changes.is_ready() then
    return false
  end
  local pattern = engine.copy(state.pattern)
  change(pattern)
  ui.dirty = true
  return changes.commit(pattern, name)
end

-- the same for each selected row: change(pattern, row). own_row: see state.rows_to_change()
function changes.apply_to_rows(name, change, own_row)
  return changes.apply(name, function(pattern)
    for _, row in ipairs(state.rows_to_change(pattern, own_row)) do
      change(pattern, row)
    end
  end)
end

-- ... for each row
function changes.apply_to_all_rows(name, change)
  return changes.apply(name, function(pattern)
    for _, row in ipairs(pattern.rows) do
      change(pattern, row)
    end
  end)
end

-- calls action(row, i) for each selected step
function changes.each_selected_step(pattern, action)
  local first_row, last_row, first, last = state.selected_block()
  for k = first_row, last_row do
    for i = first, last do
      action(pattern.rows[k], i)
    end
  end
end

-- ... change(pattern, row, i) for each selected step
function changes.apply_to_steps(name, change)
  if not state.selection then
    return false
  end
  return changes.apply(name, function(pattern)
    changes.each_selected_step(pattern, function(row, i)
      change(pattern, row, i)
    end)
  end)
end

-- ---------------- Dragging ----------------

-- -> true: state.draft.pattern can be changed now
function changes.begin(name)
  if state.draft or not changes.is_ready() then
    return false
  end
  state.draft = {
    pattern = engine.copy(state.pattern),
    original = engine.copy(state.pattern),
    name = name,
    content = state.content(state.take),
  }
  return true
end

-- the draft from the beginning again. -> its pattern
function changes.restart_draft()
  state.draft.pattern = engine.copy(state.draft.original)
  return state.draft.pattern
end

function changes.finish()
  local draft = state.draft
  state.draft = nil
  ui.dirty = true
  if not draft then
    return
  end
  state.in_own_project(function()
    if
      state.exists(state.take, "MediaItem_Take*")
      and state.content(state.take) == draft.content
      and is_allowed()
    then
      changes.commit(draft.pattern, draft.name)
    end
  end)
end

-- ---------------- Typing ----------------

-- opens a line to type in. done(text) works in the project where the typing began
function changes.type_in(id, text, done, live)
  ui.type(id, text, function(new_text)
    state.in_own_project(function()
      done(new_text)
    end)
  end, live)
end
