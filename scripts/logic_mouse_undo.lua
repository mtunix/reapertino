-- Logic: Logic mouse: back to my old one. Written by keymap/build.py, do not edit.
local _, file, S = reaper.get_action_context()
local L = dofile(file:match("^(.*[/\\])") .. "logic_core.lua"); L.begin()
L.setup("mouse", false)
