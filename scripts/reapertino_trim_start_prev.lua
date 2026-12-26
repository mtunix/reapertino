-- ReaPertino: Trim region start to previous transient. Written by keymap/build.py, do not edit.
local _, file, S = reaper.get_action_context()
local L = dofile(file:match("^(.*[/\\])") .. "reapertino_core.lua"); L.begin()
L.trim_to_transient("start", -1)
