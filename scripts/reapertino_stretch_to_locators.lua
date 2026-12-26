-- ReaPertino: Time stretch region length to locators. Written by keymap/build.py, do not edit.
local _, file, S = reaper.get_action_context()
local L = dofile(file:match("^(.*[/\\])") .. "reapertino_core.lua"); L.begin()
L.cycle_command(41206, "Time stretch regions to locators")
