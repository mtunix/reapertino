-- The window of the step sequencer: what buttons, menus and keys do. Each function is one command
-- and one undo step.
--
-- Loaded by reapertino_panel_steps.lua, which hands over the table `panel`. How a pattern changes is
-- in reapertino_pattern_edit.lua; here is on what: the selected steps, the selected rows or the
-- whole pattern (all_rows = true).
local panel = ...
local ui, engine, edit = panel.ui, panel.engine, panel.edit
local state, changes, commands = panel.state, panel.changes, panel.commands
local sound = panel.sound
local max, min = math.max, math.min

local function title_of(mode)
  return edit.MODE[mode].title
end

-- the selected rows, or all rows
local function apply(all_rows, name, change)
  if all_rows then
    return changes.apply_to_all_rows(name, change)
  end
  return changes.apply_to_rows(name, change)
end

-- ---------------- Selected steps ----------------

-- all on, or all off when they all are on
function commands.toggle_steps()
  if not state.selection then
    return
  end
  local on = false
  changes.each_selected_step(state.pattern, function(row, i)
    on = on or not engine.get(row, i, "on")
  end)
  changes.apply_to_steps("Steps on or off", function(_, row, i)
    engine.put(row, i, "on", on)
  end)
end

function commands.clear_steps()
  if state.selection then
    changes.apply("Clear steps", function(pattern)
      edit.clear_steps(pattern, state.selected_block())
    end)
  end
end

function commands.copy_steps()
  if state.selection then
    state.copied_steps = edit.copy_steps(state.pattern, state.selected_block())
  end
end

function commands.cut_steps()
  commands.copy_steps()
  commands.clear_steps()
end

function commands.paste_steps()
  if state.selection and state.copied_steps then
    local row, _, step = state.selected_block()
    changes.apply("Paste steps", function(pattern)
      edit.paste_steps(pattern, state.copied_steps, row, step)
    end)
  end
end

-- the selected steps once more behind themselves; the copy is selected then
function commands.repeat_steps()
  if not state.selection then
    return
  end
  local first_row, last_row, first, last = state.selected_block()
  if last + 1 > state.pattern.len then
    return
  end
  local block = edit.copy_steps(state.pattern, first_row, last_row, first, last)
  changes.apply("Repeat steps", function(pattern)
    edit.paste_steps(pattern, block, first_row, last + 1)
  end)
  state.selection = {
    row1 = first_row,
    row2 = last_row,
    step1 = last + 1,
    step2 = min(state.pattern.len, last + block.width),
  }
end

function commands.randomize_steps()
  if not state.selection then
    return
  end
  local first_row, last_row, first, last = state.selected_block()
  local only = {}
  for i = first, last do
    only[i] = true
  end
  local mode = state.mode()
  changes.apply("Randomize steps", function(pattern)
    for k = first_row, last_row do
      edit.randomize_row(pattern, pattern.rows[k], mode, only)
    end
  end)
end

-- the selected steps, without one the whole pattern
function commands.transpose_steps(by)
  if not state.selection then
    commands.transpose_pattern(by)
    return
  end
  local mode, amount = "note", by
  if by % 12 == 0 then
    mode, amount = "oct", by // 12
  end
  changes.apply_to_steps("Transpose steps", function(pattern, row, i)
    if row.kind == "note" then
      local value = edit.get_value(pattern, row, mode, i)
      edit.set_value(pattern, row, mode, i, value + amount)
    end
  end)
end

-- condition: an id of engine.CONDITIONS
function commands.set_condition(condition)
  if condition == "always" then
    condition = nil
  end
  changes.apply_to_steps("Condition", function(_, row, i)
    engine.put(row, i, "cond", condition)
  end)
end

-- mode: of the row whose menu was used
function commands.clear_step_values(row, mode)
  local name = "Clear " .. edit.mode_title(row, mode):lower()
  changes.apply_to_steps(name, function(_, any_row, i)
    engine.put(any_row, i, edit.field_of(any_row, mode), nil)
  end)
end

-- ---------------- Pages ----------------

-- wide steps, on more pages
function commands.set_wide(wide)
  panel.settings.set("wide", wide)
  state.page = 0
end

function commands.copy_page(first, last)
  state.copied_page = edit.copy_steps(state.pattern, 1, #state.pattern.rows, first, last)
end

function commands.clear_page(name, first, last)
  changes.apply(name, function(pattern)
    edit.clear_steps(pattern, 1, #pattern.rows, first, last)
  end)
end

function commands.cut_page(first, last)
  commands.copy_page(first, last)
  commands.clear_page("Cut page", first, last)
end

function commands.paste_page(first)
  changes.apply("Paste page", function(pattern)
    edit.paste_steps(pattern, state.copied_page, 1, first)
  end)
end

-- ---------------- Rows ----------------

-- to be called with a new row before the pattern is written, so that it is selected then
local function select_new_row(row)
  state.select_row(row)
  state.selection = nil
end

function commands.copy_row()
  local row = state.first_selected_row()
  if row then
    state.copied_row = engine.copy(row)
  end
end

function commands.paste_row(settings_only)
  if not state.copied_row then
    return
  end
  local name = settings_only and "Paste row settings" or "Paste row"
  changes.apply_to_rows(name, function(pattern, row)
    edit.paste_row(pattern, row, state.copied_row, settings_only)
  end)
end

function commands.paste_new_row()
  if state.copied_row and state.pattern then
    local _, place = state.first_selected_row()
    changes.apply("Paste to new row", function(pattern)
      place = place or #pattern.rows
      select_new_row(edit.insert_copy(pattern, state.copied_row, place + 1))
    end)
  end
end

function commands.duplicate_row()
  local _, place = state.first_selected_row()
  if place then
    changes.apply("Duplicate row", function(pattern)
      local row = edit.duplicate_row(pattern, place)
      if row then
        select_new_row(row)
      end
    end)
  end
end

function commands.delete_rows()
  local _, place = state.first_selected_row()
  if not place then
    return
  end
  changes.apply("Delete row", function(pattern)
    edit.remove_rows(pattern, state.selected_rows)
  end)
  state.selection = nil
  local rows = state.pattern.rows
  local row = rows[min(place, #rows)]
  if row then
    state.select_row(row)
  end
end

function commands.delete_unused_rows()
  changes.apply("Delete unused rows", function(pattern)
    edit.remove_rows(pattern, (edit.unused_rows(pattern)))
  end)
  state.selection = nil
end

function commands.move_row(from, to)
  changes.apply("Move row", function(pattern)
    edit.move_row(pattern, from, to)
  end)
end

function commands.sort_rows(how)
  changes.apply("Sort rows", function(pattern)
    edit.sort_rows(pattern, how)
  end)
end

-- opens a line on the name of the row
function commands.rename_row(row)
  if not row then
    return
  end
  local function name_now()
    return edit.row_name(state.pattern, row, state.note_name)
  end
  changes.type_in("row" .. row.id, name_now(), function(text)
    local name = edit.clean_name(text)
    if name == name_now() then
      return
    end
    changes.apply("Rename row", function(pattern)
      local _, renamed = edit.find_row(pattern, row.id)
      if renamed then
        renamed.name = name
      end
    end)
  end)
end

-- name: "mute" or "solo"
function commands.toggle_mute_or_solo(name)
  changes.apply_to_rows(name == "mute" and "Mute row" or "Solo row", function(_, row)
    row[name] = not row[name] or nil
  end)
end

function commands.set_row_colour(number)
  changes.apply_to_rows("Row colour", function(_, row)
    row.color = number
  end)
end

function commands.set_row_channel(channel)
  changes.apply_to_rows("MIDI channel", function(_, row)
    row.ch = channel
  end)
end

-- own_row: of the button that was used, see state.rows_to_change(); nil: the selected rows
function commands.set_row_rate(rate, own_row)
  changes.apply_to_rows("Step rate", function(_, row)
    row.rate = rate
  end, own_row)
end

function commands.set_row_mode(mode, own_row)
  changes.apply_to_rows("Playback mode", function(_, row)
    row.mode = mode
  end, own_row)
end

function commands.set_row_slide(slide)
  changes.apply_to_rows("Automation mode", function(_, row)
    row.slide = slide
  end)
end

-- moves the ends of the loop; nil: this end stays
function commands.move_loop(first_by, last_by)
  changes.apply_to_rows("Loop of the row", function(pattern, row)
    local first = first_by and engine.first_step(row) + first_by
    local last = last_by and engine.last_step(pattern, row) + last_by
    edit.set_loop(pattern, row, first, last)
  end)
end

-- shows or hides the subrows
function commands.show_subrows(show, all_rows)
  if not state.pattern then
    return
  end
  local rows = all_rows and state.pattern.rows or state.rows_to_change(state.pattern)
  for _, row in ipairs(rows) do
    if not show then
      state.set_subrows(row, nil)
    elseif not state.subrows_of(row) then
      commands.open_subrows(row)
    end
  end
  ui.dirty = true
end

function commands.open_subrows(row)
  local first = edit.FIRST_SUBROWS[row.kind == "note" and "note" or "automation"]
  state.set_subrows(row, { table.unpack(first) })
end

-- ---------------- What a row plays ----------------

local MOST_STEPS = engine.MOST_STEPS

-- a row would write controllers that the user has in this region already: he is asked
local function may_replace(pattern)
  local count = engine.foreign_events(state.take, pattern)
  if count == 0 then
    return true
  end
  local text = count == 1 and "There is 1 event" or "There are " .. count .. " events"
  return panel.patterns.ask_ok(
    text .. " of this kind in the region already. The row replaces them. Go on?",
    "Step Sequencer"
  )
end

-- a new row below the first selected one. kind, number: as in a row of a pattern
function commands.add_row(kind, number, melodic)
  if not changes.is_ready() then
    return
  end
  local pattern = engine.copy(state.pattern)
  local _, place = state.first_selected_row()
  local row = engine.add_row(pattern, kind, number, place and place + 1)
  if melodic then
    row.melodic = true
  end
  if kind ~= "note" and not may_replace(pattern) then
    return
  end
  select_new_row(row)
  changes.commit(pattern, "Add row")
  sound.play_step(row)
end

local function clear_values(row, names)
  for i = 1, MOST_STEPS do
    for _, name in ipairs(names) do
      engine.put(row, i, name, nil)
    end
  end
end

-- another note or controller for a row. melodic nil: as it is
function commands.assign_row(id, kind, number, melodic)
  if not changes.is_ready() then
    return
  end
  local pattern = engine.copy(state.pattern)
  local _, row = edit.find_row(pattern, id)
  if not row then
    return
  end
  if (row.kind == "note") ~= (kind == "note") then
    -- values of the other kind mean nothing here
    clear_values(row, { "note", "oct", "vel", "gate", "rep", "ramp", "curve", "dist", "val" })
  end
  row.kind, row.num, row.name, row.icon = kind, number, nil, nil
  if melodic ~= nil then
    row.melodic = melodic or nil
    if not melodic then
      clear_values(row, { "note", "oct" })
    end
  end
  if kind ~= "note" and not may_replace(pattern) then
    return
  end
  changes.commit(pattern, "Change row")
  sound.play_step(row)
end

-- ---------------- Values: selected rows or the whole pattern ----------------

-- mode nil: everything
function commands.clear(mode, all_rows)
  local name = all_rows and "Clear pattern" or "Clear row"
  if mode then
    name = "Clear " .. title_of(mode):lower()
  end
  apply(all_rows, name, function(_, row)
    edit.clear_row(row, mode)
  end)
end

function commands.randomize(mode, all_rows)
  apply(all_rows, "Randomize " .. title_of(mode):lower(), function(pattern, row)
    edit.randomize_row(pattern, row, mode)
    if mode == "on" and row.kind == "note" then
      for i, step in pairs(row.steps) do
        if step.on then
          edit.silence_other_rows(pattern, row, i)
        end
      end
    end
  end)
end

-- mode nil: whole steps
function commands.rotate(by, mode, all_rows)
  if mode == "on" then
    mode = nil
  end
  apply(all_rows, "Rotate steps", function(pattern, row)
    edit.rotate_row(pattern, row, by, mode)
  end)
end

-- ---------------- The whole pattern ----------------

function commands.transpose_pattern(by)
  changes.apply("Transpose pattern", function(pattern)
    if not edit.transpose(pattern, by) then
      ui.say("A row would leave the keyboard.", true, 5)
    end
  end)
end

function commands.toggle_mono()
  changes.apply("Mono mode", function(pattern)
    pattern.mono = not pattern.mono
  end)
end

function commands.set_length(length)
  changes.apply("Pattern length", function(pattern)
    edit.set_length(pattern, length)
  end)
  state.page = 0
end

function commands.set_rate(rate)
  changes.apply("Step rate", function(pattern)
    pattern.rate = rate
  end)
end

function commands.set_mode(mode)
  changes.apply("Playback mode", function(pattern)
    pattern.mode = mode
  end)
end

function commands.set_channel(channel)
  changes.apply("MIDI channel", function(pattern)
    pattern.ch = channel
  end)
end

function commands.set_slide(slide)
  changes.apply("Automation mode", function(pattern)
    pattern.slide = slide
  end)
end

-- other chance and other random orders
function commands.roll_again()
  changes.apply("Roll again", engine.roll)
end

-- the next faster (by = 1) or slower rate; of the pattern or of the selected rows
function commands.change_rate(by, selected_rows)
  local function next_rate(rate)
    for place, ticks in ipairs(edit.RATE_SCALE) do
      if ticks == rate then
        return edit.RATE_SCALE[max(1, min(#edit.RATE_SCALE, place + by))]
      end
    end
    return rate
  end
  if selected_rows then
    changes.apply_to_rows("Step rate", function(pattern, row)
      row.rate = next_rate(engine.row_rate(pattern, row))
    end)
  else
    commands.set_rate(next_rate(state.pattern.rate))
  end
end

-- ---------------- Moving the selection ----------------

-- to another step with the arrow keys. extend: the block gets larger
function commands.move_selection(rows, steps, extend)
  local pattern = state.pattern
  if not pattern or #pattern.rows == 0 then
    return
  end
  if not state.selection then
    local _, place = state.first_selected_row()
    state.select_step(place or 1, 1)
  else
    local s = state.selection
    s.row2 = max(1, min(#pattern.rows, s.row2 + rows))
    s.step2 = max(1, min(pattern.len, s.step2 + steps))
    if not extend then
      s.row1, s.step1 = s.row2, s.step2
    end
  end
  local row, step = pattern.rows[state.selection.row2], state.selection.step2
  state.select_row(row)
  state.selection.show = true
  ui.dirty = true
  if not extend then
    sound.play_step(row, step)
  end
end
