-- The settings that make REAPER behave like Logic: some preferences, and what the mouse does. Part
-- of reapertino_core.lua. "Logic settings: apply" and "Mouse actions: apply" set them, their two
-- undo commands bring back what was there before.
--
-- install.py and tests/test_setup.py read the two tables below as text: keep their form.
local L, core = ...
local r = reaper

-- Preferences: name in REAPER's settings, our value, REAPER's own value, what it does. They need
-- the SWS extension
-- stylua: ignore
local SETTINGS = {
  { "loopnewitems",       32,  14, "new, recorded, imported and glued regions do not repeat by themselves (key L does that)" },
  { "promptendrec",        0,   1, "no question about new files after recording" },
  { "scrubmode",           0,   1, "no scrub sound when a key moves the playhead" },
  { "undomask",            0,   3, "selecting something is no undo step" },
  { "stopprojlen",         0,   1, "playing goes on behind the last region" },
  { "itemclickmovecurs",  11,   3, "the playhead stays when something is pasted" },
}

-- Mouse: context, modifier keys (1 Shift, 2 Ctrl (Logic's Command), 4 Alt (Logic's Option), added
-- up), action, what it does. The names of contexts and actions were read off REAPER 7.86's own
-- list; "17 m" is its action 17 of that context, "0" nothing, "40421 c" a command of the action
-- list
-- stylua: ignore
local MOUSE = {
  { "MM_CTX_ITEM",                4, "17 m",                        "Option-drag a region: copy it" },
  { "MM_CTX_ITEM",                5, "41 m",                        "Option-Shift-drag a region: copy that shares its MIDI notes (alias)" },
  { "MM_CTX_ITEM",                6, "3 m",                         "Command-Option-drag a region: slip its content (was Alt-drag)" },
  { "MM_CTX_ITEM",                2, "62 m",                        "Command-drag over a region: marquee (razor area)" },
  { "MM_CTX_ITEM",                3, "64 m",                        "Command-Shift-drag over a region: add to the marquee" },
  { "MM_CTX_ITEM_CLK",            6, "19 m",                        "Command-Option-click a region: marquee over the whole region (REAPER adds a stretch marker)" },
  { "MM_CTX_ITEM_CLK",            0, "3 m",                         "click a region: select it, the playhead stays" },
  { "MM_CTX_ITEM_CLK",            1, "4 m",                         "Shift-click a region: add or remove it" },
  { "MM_CTX_TRACK",               0, "9 m",                         "drag on empty space: rubber band around regions" },
  { "MM_CTX_TRACK",               1, "13 m",                        "Shift-drag on empty space: add to the selection" },
  { "MM_CTX_TRACK",               2, "25 m",                        "Command-drag on empty space: marquee (razor area)" },
  { "MM_CTX_TRACK",               3, "27 m",                        "Command-Shift-drag on empty space: add to the marquee" },
  { "MM_CTX_TRACK",               4, "22 m",                        "Option-drag on empty space: zoom to that part" },
  { "MM_CTX_TRACK_CLK",           4, "7 m",                         "Option-click on empty space: back to the zoom before" },
  { "MM_CTX_TRACK_CLK",           0, "3 m",                         "click on empty space: deselect all, the playhead stays" },
  { "MM_CTX_AREASEL",             4, "3 m",                         "Option-drag a marquee: copy its content" },
  { "MM_CTX_AREASEL",             2, "0",                           "Command-drag inside a marquee: nothing (REAPER copies its content over what lies there)" },
  { "MM_CTX_AREASEL",             3, "0",                           "Command-Shift-drag inside a marquee: nothing" },
  { "MM_CTX_AREASEL_CLK",         0, "4 m",                         "click a marquee: split the regions at its borders" },
  { "MM_CTX_AREASEL_CLK",         1, "_RSREAPERTINO_MARQUEE_NEAR",  "Shift-click a marquee: its nearer edge goes there" },
  { "MM_CTX_AREASEL_CLK",         5, "_RSREAPERTINO_MARQUEE_FAR",   "Option-Shift-click a marquee: its farther edge goes there" },
  { "MM_CTX_ITEM_DBLCLK",         1, "40421 c",                     "Shift-double-click a region: select all regions of the track" },
  { "MM_CTX_TRACK_DBLCLK",        1, "1007 c",                      "Shift-double-click on empty space: play from there" },
  { "MM_CTX_RULER_CLK",           0, "_RSREAPERTINO_RULER_CLICK",   "click in the ruler: playhead; on the cycle strip: cycle on or off" },
  { "MM_CTX_RULER",               4, "14 m",                        "Option-drag in the ruler: zoom" },
  { "MM_CTX_REGION_MARKER_CLK",   4, "_RSREAPERTINO_MARKER_CLICK",  "Option-click a marker: playhead to the marker (REAPER deletes it)" },
  { "MM_CTX_ENVPT",               4, "8 m",                         "Option-drag an automation point: copy it (REAPER deletes it)" },
  { "MM_CTX_ENVLANE",             4, "0",                           "Option-drag in an automation lane: zoom, as beside it (REAPER draws an automation item over the points)" },
  { "MM_CTX_ENVLANE_DBLCLK",      0, "1 m",                         "double-click the empty part of an automation lane: new point there" },
  { "MM_CTX_ENVSEG_DBLCLK",       0, "_RSREAPERTINO_POINT_HERE",    "double-click an automation line: new point" },
  { "MM_CTX_TRACK_CLK",           1, "1 m",                         "Shift-click on empty space: move the playhead there" },
  { "MM_CTX_MIDI_PIANOROLL",      0, "7 m",                         "piano roll, drag on empty space: rubber band around notes" },
  { "MM_CTX_MIDI_PIANOROLL",      1, "9 m",                         "piano roll, Shift-drag on empty space: add to the selection" },
  { "MM_CTX_MIDI_PIANOROLL",      2, "1 m",                         "piano roll, Command-drag on empty space: draw a note" },
  { "MM_CTX_MIDI_PIANOROLL_CLK",  0, "3 m",                         "piano roll, click on empty space: deselect all" },
  { "MM_CTX_MIDI_PIANOROLL_CLK",  2, "4 m",                         "piano roll, Command-click on empty space: new note" },
  { "MM_CTX_MIDI_NOTE",           4, "7 m",                         "piano roll, Option-drag a note: copy it" },
  { "MM_CTX_MIDI_PIANOROLL",      3, "22 m",                        "piano roll, Command-Shift-drag on empty space: draw several notes" },
  { "MM_CTX_MIDI_PIANOROLL",      4, "7 m",                         "piano roll, Option-drag on empty space: rubber band (REAPER erases notes)" },
  { "MM_CTX_MIDI_NOTE",           2, "9 m",                         "piano roll, Command-drag a note: velocity" },
  { "MM_CTX_MIDI_NOTE",           1, "5 m",                         "piano roll, Shift-drag a note: up and down or sideways only" },
  { "MM_CTX_MIDI_NOTE",           3, "2 m",                         "piano roll, Command-Shift-drag a note: ignore the grid" },
  { "MM_CTX_MIDI_NOTE_CLK",       4, "1 m",                         "piano roll, Option-click a note: select it, the playhead stays" },
  { "MM_CTX_MIDI_NOTE_CLK",       0, "1 m",                         "piano roll, click a note: select it, the playhead stays" },
  { "MM_CTX_MIDI_NOTE_CLK",       1, "4 m",                         "piano roll, Shift-click a note: add or remove it" },
  { "MM_CTX_MIDI_NOTE_DBLCLK",    0, "0",                           "piano roll, double-click a note: nothing (REAPER erases it)" },
  { "MM_CTX_MIDI_CCLANE",         4, "9 m",                         "automation lane, Option-drag: rubber band (REAPER erases events)" },
  { "MM_CTX_MIDI_CCEVT",          4, "6 m",                         "automation lane, Option-drag an event: copy it (REAPER erases it)" },
}

-- ---------------- Applying and undoing ----------------

-- Each preference and each mouse setting becomes a value: {id, want, factory, get, set}. All values
-- are texts.

local function preference_values()
  local values = {}
  for _, setting in ipairs(SETTINGS) do
    local name, want, factory = table.unpack(setting)
    values[#values + 1] = {
      id = name,
      want = tostring(want),
      factory = tostring(factory),
      get = function()
        return tostring(r.SNM_GetIntConfigVar(name, -7777))
      end,
      set = function(value)
        -- for this session, and in the file for the next one
        r.SNM_SetIntConfigVar(name, math.floor(tonumber(value)))
        r.BR_Win32_WritePrivateProfileString("reaper", name, value, r.get_ini_file())
      end,
    }
  end
  return values
end

local function mouse_values()
  local values = {}
  for _, setting in ipairs(MOUSE) do
    local context, modifier, want = table.unpack(setting)
    values[#values + 1] = {
      id = context .. ":" .. modifier,
      want = want,
      factory = "-1",
      get = function()
        return r.GetMouseModifier(context, modifier)
      end,
      set = function(value)
        -- "-1": the factory setting. Only what differs from it is written
        r.SetMouseModifier(context, modifier, "-1")
        if r.GetMouseModifier(context, modifier) ~= value then
          r.SetMouseModifier(context, modifier, value)
        end
      end,
    }
  end
  return values
end

-- The old values are one text, "id=value;id=value;". The value with this id, or nil
local function find_old_value(old, id)
  local _, place = (";" .. old):find(";" .. id .. "=", 1, true)
  -- in old itself, "=" stands one place earlier
  return place and old:match("^([^;]*);", place)
end

local function apply(values, old)
  -- read all first: a modifier without a setting of its own answers with the one of the plain mouse
  for _, value in ipairs(values) do
    -- not when we have applied before: then the present value is ours
    if not find_old_value(old, value.id) then
      old = old .. value.id .. "=" .. value.get() .. ";"
    end
  end
  for _, value in ipairs(values) do
    value.set(value.want)
  end
  return old
end

local function bring_back(values, old)
  for _, value in ipairs(values) do
    -- not ours any more: leave it
    if value.get() == value.want then
      value.set(find_old_value(old, value.id) or value.factory)
    end
  end
end

-- part: "prefs" or "mouse". on: true applies, false brings the old values back
function L.setup(part, on)
  local values
  if part == "prefs" then
    if not r.APIExists("SNM_SetIntConfigVar") then
      core.show_hint("Logic settings: the SWS extension is needed")
      return
    end
    values = preference_values()
  else
    values = mouse_values()
  end
  local key = "old_" .. part
  local old = r.GetExtState(core.SAVED, key)
  if on then
    r.SetExtState(core.SAVED, key, apply(values, old), true)
    core.show_hint("Logic " .. part .. ": on")
  else
    bring_back(values, old)
    r.DeleteExtState(core.SAVED, key, true)
    core.show_hint("Logic " .. part .. ": off, your old settings are back")
  end
end
