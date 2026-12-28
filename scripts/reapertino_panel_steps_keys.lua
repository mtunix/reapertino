-- The window of the step sequencer: its keys. They are those of Logic's step sequencer; every other
-- key goes to REAPER.
--
-- Loaded by reapertino_panel_steps.lua, which hands over the table `panel`. Names of keys are
-- written as in keymap/logic-keys.tsv: "ctrl" is Super here, "cmd" is Ctrl here. They stand in the
-- order ctrl, alt, shift, cmd, and shift or alt may be in front of cmd.
local panel = ...
local ui, state = panel.ui, panel.state
local commands, patterns, recording = panel.commands, panel.patterns, panel.recording
local keys = panel.keys

local ESCAPE, BACKSPACE, ENTER = 27, 8, 13

-- REAPER's flags of gfx.mouse_cap
local CAP_CTRL, CAP_SHIFT, CAP_ALT, CAP_SUPER = 4, 8, 16, 32

local ALL_ROWS = true

-- a function that calls action with these values
local function call(action, ...)
  local values = table.pack(...)
  return function()
    action(table.unpack(values, 1, values.n))
  end
end

-- the commands for the edit mode of the moment
local function clear_mode(all_rows)
  commands.clear(state.mode(), all_rows)
end
local function randomize_mode(all_rows)
  commands.randomize(state.mode(), all_rows)
end
local function rotate_mode(by)
  commands.rotate(by, state.mode())
end

local function rename_row()
  commands.rename_row((state.first_selected_row()))
end

local function next_page()
  local pages = panel.layout.pages
  if pages and pages > 1 then
    state.page = (state.page + 1) % pages
  end
end

-- ---------------- The keys ----------------

local KEYS = {
  -- the selection: rows, steps, make it larger
  ["up"] = call(commands.move_selection, -1, 0),
  ["down"] = call(commands.move_selection, 1, 0),
  ["left"] = call(commands.move_selection, 0, -1),
  ["right"] = call(commands.move_selection, 0, 1),
  ["shift+up"] = call(commands.move_selection, -1, 0, true),
  ["shift+down"] = call(commands.move_selection, 1, 0, true),
  ["shift+left"] = call(commands.move_selection, 0, -1, true),
  ["shift+right"] = call(commands.move_selection, 0, 1, true),

  -- steps
  ["quote"] = commands.toggle_steps,
  ["cmd+x"] = commands.cut_steps,
  ["cmd+c"] = commands.copy_steps,
  ["cmd+v"] = commands.paste_steps,
  ["alt+shift+v"] = commands.paste_steps,
  ["cmd+r"] = commands.repeat_steps,
  ["delete"] = commands.clear_steps,
  ["backspace"] = commands.clear_steps,
  ["alt+up"] = call(commands.transpose_steps, 1),
  ["alt+down"] = call(commands.transpose_steps, -1),
  ["alt+shift+up"] = call(commands.transpose_steps, 12),
  ["alt+shift+down"] = call(commands.transpose_steps, -12),

  -- rows
  ["ctrl+c"] = commands.copy_row,
  ["ctrl+v"] = call(commands.paste_row, false),
  ["ctrl+alt+shift+v"] = call(commands.paste_row, true),
  ["ctrl+shift+v"] = commands.paste_new_row,
  ["cmd+d"] = commands.duplicate_row,
  ["cmd+backspace"] = commands.delete_rows,
  ["shift+cmd+backspace"] = commands.delete_unused_rows,
  ["shift+enter"] = rename_row,
  ["ctrl+shift+s"] = call(commands.toggle_mute_or_solo, "solo"),
  ["ctrl+shift+m"] = call(commands.toggle_mute_or_solo, "mute"),
  ["ctrl+alt+equal"] = call(commands.move_loop, 1, nil),
  ["ctrl+alt+minus"] = call(commands.move_loop, -1, nil),
  ["alt+cmd+equal"] = call(commands.move_loop, nil, 1),
  ["alt+cmd+minus"] = call(commands.move_loop, nil, -1),
  ["ctrl+equal"] = call(commands.change_rate, 1, true),
  ["ctrl+minus"] = call(commands.change_rate, -1, true),
  ["ctrl+cmd+right"] = call(commands.show_subrows, true),
  ["ctrl+cmd+left"] = call(commands.show_subrows, false),
  ["ctrl+shift+cmd+right"] = call(commands.show_subrows, true, ALL_ROWS),
  ["ctrl+shift+cmd+left"] = call(commands.show_subrows, false, ALL_ROWS),

  -- values: clear, randomize, rotate
  ["ctrl+cmd+backspace"] = call(commands.clear, nil),
  ["ctrl+shift+cmd+backspace"] = call(commands.clear, nil, ALL_ROWS),
  ["alt+cmd+backspace"] = call(clear_mode, false),
  ["alt+shift+cmd+backspace"] = call(clear_mode, ALL_ROWS),
  ["shift+cmd+r"] = call(randomize_mode, false),
  ["alt+cmd+r"] = call(randomize_mode, ALL_ROWS),
  ["alt+shift+cmd+r"] = commands.randomize_steps,
  ["alt+cmd+right"] = call(commands.rotate, 1),
  ["alt+cmd+left"] = call(commands.rotate, -1),
  ["alt+shift+right"] = call(rotate_mode, 1),
  ["alt+shift+left"] = call(rotate_mode, -1),
  ["ctrl+alt+cmd+right"] = call(commands.rotate, 1, nil, ALL_ROWS),
  ["ctrl+alt+cmd+left"] = call(commands.rotate, -1, nil, ALL_ROWS),

  -- the pattern and the window
  ["ctrl+shift+equal"] = call(commands.change_rate, 1),
  ["ctrl+shift+minus"] = call(commands.change_rate, -1),
  ["ctrl+shift+cmd+m"] = commands.toggle_mono,
  ["alt+cmd+l"] = call(recording.toggle_learn, "add"),
  ["shift+r"] = recording.toggle_live,
  ["alt+backquote"] = next_page,
  ["alt+shift+b"] = call(panel.settings.toggle, "browser"),
  ["shift+cmd+p"] = call(patterns.save, "pattern"),
  ["shift+cmd+t"] = call(patterns.save, "template"),
  ["ctrl+alt+cmd+d"] = patterns.store_default,
  ["ctrl+alt+shift+d"] = patterns.revert_default,
}

-- playback modes: with ctrl+alt for the pattern, with ctrl for the selected rows
local PLAYBACK_KEYS = {
  bracketright = "fwd",
  bracketleft = "rev",
  p = "ping",
  backslash = "shuffle",
  y = "pend",
  u = "wander",
  j = "random",
}
for key, mode in pairs(PLAYBACK_KEYS) do
  KEYS["ctrl+alt+" .. key] = call(commands.set_mode, mode)
  KEYS["ctrl+" .. key] = call(commands.set_row_mode, mode)
end

-- edit modes: with ctrl+alt
local MODE_KEYS = {
  s = "on",
  v = "vel",
  g = "gate",
  t = "tie",
  n = "note",
  o = "oct",
  l = "loop",
  r = "rep",
  c = "chance",
  f = "off",
  a = "rate",
  k = "skip",
}
for key, mode in pairs(MODE_KEYS) do
  KEYS["ctrl+alt+" .. key] = call(state.set_mode, mode)
end

-- ---------------- From REAPER's codes to names ----------------

-- keys that are no letters; two codes: without and with Shift
local NAMES = {
  [ui.KEY.left] = "left",
  [ui.KEY.right] = "right",
  [ui.KEY.up] = "up",
  [ui.KEY.down] = "down",
  [ui.KEY.delete] = "delete",
  [BACKSPACE] = "backspace",
  [ENTER] = "enter",
}
for name, characters in pairs({
  quote = "'\"",
  backquote = "`~",
  equal = "=+",
  minus = "-_",
  bracketleft = "[{",
  bracketright = "]}",
  backslash = "\\|",
}) do
  NAMES[characters:byte(1)] = name
  NAMES[characters:byte(2)] = name
end

-- The code that gfx.getchar() gives. -> name of the key; true for ctrl and alt when the code says
-- that they are down
local function name_of(code)
  if NAMES[code] then
    return NAMES[code]
  end
  if code >= 1 and code <= 26 then -- Ctrl or Super with a letter
    return string.char(code + 96), true
  elseif code >= 257 and code <= 282 then -- Ctrl+Alt with a letter
    return string.char(code - 160), true, true
  elseif code >= 256 + 32 and code < 256 + 127 then -- Alt
    return NAMES[code - 256] or string.char(code - 256):lower(), false, true
  elseif code > 32 and code < 127 then
    return string.char(code):lower()
  end
end

local function escape()
  if panel.strokes.cancel() then
    return true
  end
  if state.learn or state.step_input or state.selection then
    state.learn, state.step_input, state.selection = nil, false, nil
    ui.dirty = true
    return true
  end
  return false
end

-- For ui.run(): -> true when the key is one of this window, false: REAPER gets it
function keys.press(code)
  if code == ESCAPE then
    return escape()
  end
  if not state.pattern then
    return false
  end
  recording.write_waiting() -- the notes played before this key

  local cap = math.floor(gfx.mouse_cap)
  local ctrl, super = cap & CAP_CTRL ~= 0, cap & CAP_SUPER ~= 0
  local shift, alt = cap & CAP_SHIFT ~= 0, cap & CAP_ALT ~= 0
  -- this is also the code of Super+H, which hides tracks: it must never clear a step
  if code == BACKSPACE and super and not ctrl and not alt then
    return false
  end
  local name, with_ctrl, with_alt = name_of(code)
  if code == ENTER and (ctrl or super) then
    name = "m" -- the same code
  end
  if not name then
    return false
  end
  if with_ctrl and (with_alt or not super) then
    ctrl = true
  end
  alt = alt or with_alt

  if state.draft then
    -- in the middle of a stroke nothing must be deleted, neither here nor by REAPER
    return name == "delete" or name == "backspace" or name == "x" and ctrl
  end
  local modifiers = (super and "ctrl+" or "")
    .. (alt and "alt+" or "")
    .. (shift and "shift+" or "")
    .. (ctrl and "cmd+" or "")
  local command = KEYS[modifiers .. name]
  if not command then
    return false
  end
  -- no step is selected here: REAPER's own copy, paste and repeat. Not those that delete: they would
  -- take the region or the track
  local is_copy = name == "c" or name == "v" or name == "r"
  if is_copy and not (super or alt or shift or state.selection) then
    return false
  end
  command()
  ui.dirty = true
  return true
end
