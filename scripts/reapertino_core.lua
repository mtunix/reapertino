-- The code of all ReaPertino commands. Each command is a small script of its own
-- (reapertino_stop.lua, for example) that loads this file, calls L.begin() and then one function:
-- L.stop().
--
-- This file only puts the parts together. Each part is a file named reapertino_core_<part>.lua. It
-- gets two tables:
--   L      the commands. The parts add their functions, the small scripts call them
--   core   the helpers that all parts share, from reapertino_core_base.lua. Its header explains the
--          words we use
--
-- Rules for commands: no dialogs, unless the command asks for a name. Every change of the project
-- is one undo step with a name. (REAPER counts selections as such a change too, see Preferences >
-- Undo.) Moving the playhead or the locators, zooming and opening windows make no step.
--
-- A new command: write its function into the part where it belongs, and add a line to
-- keymap/scripts.tsv. keymap/build.py then makes the small script.
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")

dofile(HERE .. "reapertino_compat.lua")
-- global: a panel needs to know when its key was pressed, and its files can take long to load
reapertino_started = r.time_precise()

local L = {}
local core = dofile(HERE .. "reapertino_core_base.lua")

-- In this order: marquee, skip, automation and region_loop add helpers to core that later parts use
local PARTS = {
  "marquee", -- the razor areas, and undo steps that keep them
  "skip", -- Skip Cycle: playing jumps over the cycle area
  "transport", -- playing, recording, the playhead, cycle and locators
  "markers",
  "automation", -- lanes, points, modes
  "tracks", -- new, delete, solo, hide, heights, stacks, icons, tuner
  "freeze",
  "mixer", -- moving plug-ins
  "alternatives", -- several sets of regions on one track
  "region_select",
  "region_edit", -- delete, cut, paste, split, join, takes, names, colours
  "region_loop", -- the key L
  "region_place", -- nudge, shuffle, quantize, trim, stretch, transpose, reverse
  "views", -- zoom and scrolling
  "windows", -- panels, menus, tools, export, presets
  "notes", -- the piano roll
  "setup", -- preferences and mouse settings
}
for _, part in ipairs(PARTS) do
  assert(loadfile(HERE .. "reapertino_core_" .. part .. ".lua"))(L, core)
end

-- Long parts that only their own commands need are loaded by these: each key loads this file, and
-- nobody should wait longer for all of them
local LOADED_WHEN_CALLED = {
  rotate = "region_rotate",
  cut_section = "section",
  copy_section = "section",
  insert_section = "section",
  insert_silence = "section",
  repeat_section = "section",
}
for command, part in pairs(LOADED_WHEN_CALLED) do
  L[command] = function(...)
    assert(loadfile(HERE .. "reapertino_core_" .. part .. ".lua"))(L, core) -- replaces L[command]
    return L[command](...)
  end
end

L.begin = core.begin
-- for windows that make their undo steps and give their hints like a command: New Tracks, Bounce
L.edit = core.undo_step
L.tell = core.show_hint
return L
