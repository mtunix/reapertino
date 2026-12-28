-- The window of the step sequencer: its menus.
--
-- Loaded by reapertino_panel_steps.lua, which hands over the table `panel`. The list of a menu, as
-- ui.menu() takes it: {title, action, on = has a check mark, off = grey, sub = list of a menu
-- inside}, {"-"} is a line. The actions are in reapertino_panel_steps_commands.lua.
local panel = ...
local ui, engine, edit = panel.ui, panel.engine, panel.edit
local state, settings = panel.state, panel.settings
local commands, patterns, recording = panel.commands, panel.patterns, panel.recording
local menus = panel.menus

-- the controllers that stand in the menu directly; all others are in "All Controllers"
local USUAL_CONTROLLERS = { 1, 2, 4, 5, 7, 10, 11, 64, 65, 66, 67, 71, 72, 73, 74, 91, 93 }
local FIRST_DRUM, LAST_DRUM = 35, 81 -- the notes of General MIDI drums
local MIDDLE_C = 60

local LINE = { "-" }

-- a function that calls action with these values
local function call(action, ...)
  local values = table.pack(...)
  return function()
    return action(table.unpack(values, 1, values.n))
  end
end

local function append(list, entries)
  for _, entry in ipairs(entries) do
    list[#list + 1] = entry
  end
end

-- ---------------- What a row plays ----------------

-- The list of all notes and controllers. pick(kind, number, melodic): what a click does. row: the
-- one that is changed, nil for a new one
function menus.sounds(pick, row)
  local assigned = edit.assigned_rows(state.pattern)
  local function is_current(kind, number)
    return row and row.kind == kind and (number == nil or row.num == number) or false
  end
  -- notes that other rows have already get a dot
  local function note_entry(pitch, title)
    local current = is_current("note", pitch)
    if assigned[pitch] and not current then
      title = title .. "  •"
    end
    return { title, call(pick, "note", pitch), on = current }
  end

  local named_notes, drums, octaves = {}, {}, {}
  for pitch = 0, 127 do
    local name = state.note_name(pitch, 0)
    if name then
      named_notes[#named_notes + 1] = {
        name .. "  (" .. engine.pitch_name(pitch) .. ")",
        call(pick, "note", pitch),
        on = is_current("note", pitch),
      }
    end
  end
  for pitch = FIRST_DRUM, LAST_DRUM do
    local title = engine.DRUM_NAMES[pitch] .. "  (" .. engine.pitch_name(pitch) .. ")"
    drums[#drums + 1] = note_entry(pitch, title)
  end
  for lowest = 120, 0, -12 do
    local highest = math.min(127, lowest + 11)
    local notes = {}
    for pitch = highest, lowest, -1 do
      notes[#notes + 1] = note_entry(pitch, engine.pitch_name(pitch))
    end
    octaves[#octaves + 1] =
      { engine.pitch_name(lowest) .. " to " .. engine.pitch_name(highest), sub = notes }
  end

  local usual, all = {}, {}
  for _, number in ipairs(USUAL_CONTROLLERS) do
    usual[#usual + 1] = {
      engine.CONTROLLER_NAMES[number] .. "  (CC " .. number .. ")",
      call(pick, "cc", number),
      on = is_current("cc", number),
    }
  end
  for first = 0, 119, 10 do
    local ten = {}
    for number = first, first + 9 do
      local name = engine.CONTROLLER_NAMES[number]
      local title = "CC " .. number .. (name and "  " .. name or "")
      ten[#ten + 1] = { title, call(pick, "cc", number), on = is_current("cc", number) }
    end
    all[#all + 1] = { "CC " .. first .. " to " .. first + 9, sub = ten }
  end
  append(usual, {
    LINE,
    { "Pitch Bend", call(pick, "bend", 0), on = is_current("bend") },
    { "Channel Pressure", call(pick, "press", 0), on = is_current("press") },
    LINE,
    { "All Controllers", sub = all },
  })

  local list = {}
  if #named_notes > 0 then
    list[1] = { "Names of This Track", sub = named_notes }
  end
  append(list, { { "Notes", sub = octaves }, { "Drums", sub = drums } })
  if row and row.kind == "note" then
    list[#list + 1] = { "Melodic", call(pick, "note", row.num, not row.melodic), on = row.melodic }
  elseif not row then
    list[#list + 1] = { "Melodic", call(pick, "note", MIDDLE_C, true) }
  end
  append(list, { LINE, { "Automation", sub = usual } })
  return list
end

-- ... that gives another sound to a row
local function sounds_of_row(row)
  return menus.sounds(function(kind, number, melodic)
    commands.assign_row(row.id, kind, number, melodic)
  end, row)
end

function menus.show_sounds(row, x, y)
  ui.menu(sounds_of_row(row), x, y)
end

function menus.show_add(x, y)
  local list = {
    { "Learn (Add)", call(recording.toggle_learn, "add"), on = state.learn == "add" },
    { "Learn (Assign)", call(recording.toggle_learn, "assign"), on = state.learn == "assign" },
    LINE,
  }
  append(list, menus.sounds(commands.add_row))
  ui.menu(list, x, y)
end

-- ---------------- Rate, playback mode, length, channel ----------------
--
-- current: what is chosen now, nil = as the pattern or row above it; pick(value): what a click does;
-- inherit: title of an entry for nil, for example "As the Pattern"

local function inherit_entries(current, pick, inherit)
  if not inherit then
    return {}
  end
  return { { inherit, call(pick, nil), on = current == nil }, LINE }
end

function menus.rates(current, pick, inherit)
  local straight, triplets, dotted = {}, {}, {}
  for _, rate in ipairs(engine.RATES) do
    local group = straight
    if rate.name:sub(-1) == "T" then
      group = triplets
    elseif rate.name:sub(-1) == "D" then
      group = dotted
    end
    group[#group + 1] = { rate.name, call(pick, rate.ticks), on = current == rate.ticks }
  end
  local list = inherit_entries(current, pick, inherit)
  for _, group in ipairs({ straight, triplets, dotted }) do
    append(list, group)
    append(list, { LINE })
  end
  return list
end

function menus.playback_modes(current, pick, inherit)
  local list = inherit_entries(current, pick, inherit)
  for _, mode in ipairs(engine.MODES) do
    list[#list + 1] = { mode.title, call(pick, mode.id), on = current == mode.id }
  end
  return list
end

function menus.channels(current, pick, inherit)
  local list = inherit_entries(current, pick, inherit)
  for channel = 1, 16 do
    list[#list + 1] = { "Channel " .. channel, call(pick, channel), on = current == channel }
  end
  return list
end

function menus.lengths()
  local function entry(steps)
    return {
      steps .. " Steps",
      call(commands.set_length, steps),
      on = state.pattern.len == steps,
    }
  end
  local list = {}
  for _, group in ipairs(engine.LENGTHS) do
    local entries = {}
    for _, steps in ipairs(group.steps) do
      entries[#entries + 1] = entry(steps)
    end
    list[#list + 1] = { group.title, sub = entries }
  end
  local any = {}
  for steps = 1, engine.MOST_STEPS do
    any[steps] = entry(steps)
  end
  append(list, { LINE, { "Any Length", sub = any } })
  return list
end

function menus.conditions(current)
  local list = {}
  for _, condition in ipairs(engine.CONDITIONS) do
    list[#list + 1] = {
      condition.title,
      call(commands.set_condition, condition.id),
      on = (current or "always") == condition.id,
    }
  end
  return list
end

local function row_colours(current)
  local function entry(title, number)
    return { title, call(commands.set_row_colour, number), on = current == number }
  end
  local list = { entry("By Sound", nil), LINE }
  for number, title in ipairs(panel.colours.ROW_COLOURS) do
    list[#list + 1] = entry(title, number)
  end
  return list
end

-- ---------------- The menus of the first bar ----------------

function menus.show_edit(x, y)
  local row, pattern = state.first_selected_row(), state.pattern
  local no_pattern, no_row = not pattern, not row
  local no_steps = state.selection == nil
  local no_copied_row = not state.copied_row
  local no_unused_rows = no_pattern or not select(2, edit.unused_rows(pattern))
  local convert = { "Convert to MIDI Region", patterns.convert_to_midi, off = no_pattern }
  if state.kind == "plain" then
    convert = { "Convert to Pattern Region…", patterns.convert_to_pattern }
  end
  ui.menu({
    { "Cut Steps", commands.cut_steps, off = no_steps },
    { "Copy Steps", commands.copy_steps, off = no_steps },
    { "Paste Steps", commands.paste_steps, off = no_steps or not state.copied_steps },
    { "Repeat Steps", commands.repeat_steps, off = no_steps },
    LINE,
    { "Copy Row", commands.copy_row, off = no_row },
    { "Paste Row", commands.paste_row, off = no_row or no_copied_row },
    { "Paste Row Settings", call(commands.paste_row, true), off = no_row or no_copied_row },
    { "Paste to New Row", commands.paste_new_row, off = no_pattern or no_copied_row },
    { "Duplicate Row with Next Assignment", commands.duplicate_row, off = no_row },
    { "Rename Row", call(commands.rename_row, row), off = no_row },
    { "Delete Row", commands.delete_rows, off = no_row },
    { "Delete Unused Rows", commands.delete_unused_rows, off = no_unused_rows },
    LINE,
    {
      "Sort Rows",
      sub = {
        { "By Pitch, Low to High", call(commands.sort_rows, "up"), off = no_pattern },
        { "By Pitch, High to Low", call(commands.sort_rows, "down"), off = no_pattern },
        { "By Name", call(commands.sort_rows, "name"), off = no_pattern },
      },
    },
    LINE,
    {
      "Learn (Add)",
      call(recording.toggle_learn, "add"),
      on = state.learn == "add",
      off = no_pattern,
    },
    {
      "Learn (Assign)",
      call(recording.toggle_learn, "assign"),
      on = state.learn == "assign",
      off = no_pattern,
    },
    LINE,
    { "Store as Default Pattern Template", patterns.store_default, off = no_pattern },
    { "Revert to Default Pattern Template", patterns.revert_default },
    { "Save Pattern…", call(patterns.save, "pattern"), off = no_pattern },
    { "Save Template…", call(patterns.save, "template"), off = no_pattern },
    LINE,
    convert,
  }, x, y)
end

function menus.show_functions(x, y)
  local mode, row, pattern = state.mode(), state.first_selected_row(), state.pattern
  local no_pattern, no_row = not pattern, not row
  local no_steps = state.selection == nil
  local values = edit.MODE[mode].title
  local ALL_ROWS = true

  local function playback_modes(current, pick)
    local list = menus.playback_modes(current, pick)
    for _, entry in ipairs(list) do
      entry.off = no_pattern
    end
    return list
  end
  local transpose = commands.transpose_pattern
  ui.menu({
    { "Transpose +1 Semitone", call(transpose, 1), off = no_pattern },
    { "Transpose -1 Semitone", call(transpose, -1), off = no_pattern },
    { "Transpose +1 Octave", call(transpose, 12), off = no_pattern },
    { "Transpose -1 Octave", call(transpose, -12), off = no_pattern },
    LINE,
    { "Clear Step", commands.clear_steps, off = no_steps },
    { "Clear Row", commands.clear, off = no_row },
    { "Clear Pattern", call(commands.clear, nil, ALL_ROWS), off = no_pattern },
    { "Clear " .. values .. " for Row", call(commands.clear, mode), off = no_row },
    {
      "Clear " .. values .. " for All Rows",
      call(commands.clear, mode, ALL_ROWS),
      off = no_pattern,
    },
    LINE,
    {
      "Randomize " .. values .. " for Selected Steps",
      commands.randomize_steps,
      off = no_steps,
    },
    {
      "Randomize " .. values .. " for Selected Rows",
      call(commands.randomize, mode),
      off = no_row,
    },
    {
      "Randomize " .. values .. " for Pattern",
      call(commands.randomize, mode, ALL_ROWS),
      off = no_pattern,
    },
    { "Roll Chance and Random Orders Again", commands.roll_again, off = no_pattern },
    LINE,
    { "Rotate Pattern Left", call(commands.rotate, -1, nil, ALL_ROWS), off = no_pattern },
    { "Rotate Pattern Right", call(commands.rotate, 1, nil, ALL_ROWS), off = no_pattern },
    { "Rotate Row Left", call(commands.rotate, -1), off = no_row },
    { "Rotate Row Right", call(commands.rotate, 1), off = no_row },
    { "Rotate " .. values .. " Values Left", call(commands.rotate, -1, mode), off = no_row },
    { "Rotate " .. values .. " Values Right", call(commands.rotate, 1, mode), off = no_row },
    LINE,
    {
      "Pattern Playback Mode",
      sub = playback_modes(pattern and pattern.mode, commands.set_mode),
    },
    { "Row Playback Mode", sub = playback_modes(row and row.mode, commands.set_row_mode) },
  }, x, y)
end

function menus.show_view(x, y)
  local no_pattern = not state.pattern
  local row = state.first_selected_row()
  local colours = row_colours(row and row.color)
  if not row then
    colours[1].on = false
  end
  local function switch(title, name)
    return { title, call(settings.toggle, name), on = settings[name] }
  end
  local function values_entry(title, value)
    return { title, call(settings.set, "values", value), on = settings.values == value }
  end
  ui.menu({
    switch("Pattern Browser", "browser"),
    switch("Inspector", "inspector"),
    LINE,
    {
      "Values on Steps",
      sub = {
        values_entry("Only When Editing Values", "edit"),
        values_entry("Always for Selected Row", "row"),
        values_entry("Always for All Rows", "all"),
      },
    },
    { "Row Color", sub = colours },
    LINE,
    { "Show Subrows for All Rows", call(commands.show_subrows, true, true), off = no_pattern },
    { "Hide Subrows for All Rows", call(commands.show_subrows, false, true), off = no_pattern },
    LINE,
    switch("Fit Rows to Window", "fit"),
    { "Wide Steps", call(commands.set_wide, not settings.wide), on = settings.wide },
    switch("Follow Playback", "follow"),
    LINE,
    switch("Play Notes While Editing", "sound"),
    {
      "MIDI In: Step Input",
      recording.toggle_step_input,
      on = state.step_input,
      off = no_pattern,
    },
  }, x, y)
end

-- the edit modes for the right side of the selector
function menus.show_modes(x, y)
  local list = {}
  for _, mode in ipairs(edit.MODES) do
    if mode.id ~= "on" then
      list[#list + 1] = {
        mode.id == "vel" and "Velocity / Value" or mode.title,
        call(state.set_mode, mode.id),
        on = not state.on_mode and settings.mode == mode.id,
      }
    end
  end
  ui.menu(list, x, y)
end

-- ---------------- Right-clicks ----------------

-- on step i of a line
function menus.show_step(line, i)
  local row = state.pattern.rows[line.place]
  if not state.is_step_selected(line.place, i) then
    state.select_step(line.place, i)
    state.select_row(row)
  end
  local clear = {}
  for _, mode in ipairs(edit.MODES) do
    if mode.id ~= "loop" and edit.has_mode(row, mode.id) then
      clear[#clear + 1] = {
        "Clear " .. edit.mode_title(row, mode.id),
        call(commands.clear_step_values, row, mode.id),
      }
    end
  end
  local no_note = row.kind ~= "note"
  local transpose = commands.transpose_steps
  ui.menu({
    { engine.get(row, i, "on") and "Turn Off" or "Turn On", commands.toggle_steps },
    LINE,
    { "Cut", commands.cut_steps },
    { "Copy", commands.copy_steps },
    { "Paste", commands.paste_steps, off = not state.copied_steps },
    { "Repeat", commands.repeat_steps },
    { "Clear Step", commands.clear_steps },
    LINE,
    { "Clear Value", sub = clear },
    { "Condition", sub = menus.conditions(engine.get(row, i, "cond")) },
    { "Randomize " .. edit.MODE[line.mode].title, commands.randomize_steps },
    LINE,
    { "Transpose +1 Semitone", call(transpose, 1), off = no_note },
    { "Transpose -1 Semitone", call(transpose, -1), off = no_note },
    { "Transpose +1 Octave", call(transpose, 12), off = no_note },
    { "Transpose -1 Octave", call(transpose, -12), off = no_note },
  })
end

-- on the header of a row
function menus.show_row(place)
  local rows = state.pattern.rows
  local row = rows[place]
  if not state.selected_rows[row.id] then
    state.select_row(row)
  end
  local no_copied_row = not state.copied_row
  local inherit = "As the Pattern"
  local channels = menus.channels(row.ch, commands.set_row_channel, inherit)
  table.remove(channels, 2) -- this menu has no line there
  ui.menu({
    { "Rename", call(commands.rename_row, row) },
    { "Assignment", sub = sounds_of_row(row) },
    { "Row Color", sub = row_colours(row.color) },
    LINE,
    { "Mute", call(commands.toggle_mute_or_solo, "mute"), on = row.mute },
    { "Solo", call(commands.toggle_mute_or_solo, "solo"), on = row.solo },
    LINE,
    { "Copy Row", commands.copy_row },
    { "Paste Row", commands.paste_row, off = no_copied_row },
    { "Paste Row Settings", call(commands.paste_row, true), off = no_copied_row },
    { "Paste to New Row", commands.paste_new_row, off = no_copied_row },
    { "Duplicate Row with Next Assignment", commands.duplicate_row },
    { "Move Up", call(commands.move_row, place, place - 1), off = place == 1 },
    { "Move Down", call(commands.move_row, place, place + 1), off = place == #rows },
    { "Clear Row", commands.clear },
    { "Delete Row", commands.delete_rows },
    LINE,
    { "Step Rate", sub = menus.rates(row.rate, commands.set_row_rate, inherit) },
    {
      "Playback Mode",
      sub = menus.playback_modes(row.mode, commands.set_row_mode, inherit),
    },
    { "MIDI Channel", sub = channels },
  })
end

-- on a page of steps, from its first to its last step
function menus.show_page(first, last)
  ui.menu({
    { "Cut Page", call(commands.cut_page, first, last) },
    { "Copy Page", call(commands.copy_page, first, last) },
    { "Paste Page", call(commands.paste_page, first), off = not state.copied_page },
    { "Clear Page", call(commands.clear_page, "Clear page", first, last) },
  })
end
