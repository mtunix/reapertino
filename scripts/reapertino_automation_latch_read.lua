-- ReaPertino: Toggle selected tracks automation latch/read. Written by keymap/build.py, do not edit.
local _, file, S = reaper.get_action_context()
local L = dofile(file:match("^(.*[/\\])") .. "reapertino_core.lua"); L.begin()
L.automation_toggle("latch")
