-- The window of the step sequencer: what it remembers from one time to the next. Kept in REAPER's
-- ExtState, section "ReaPertino", as "steps_" and the name of the field.
--
-- Loaded by reapertino_panel_steps.lua, which hands over the table `panel`. Other parts read the
-- fields (settings.fit) and change them only with settings.set() and settings.toggle().
local panel = ...
local r = reaper
local ui, edit, settings = panel.ui, panel.edit, panel.settings

local SECTION, PREFIX = "ReaPertino", "steps_"

-- the height of a row at 100 %, in pixels
settings.LOWEST_ROW, settings.NORMAL_ROW, settings.HIGHEST_ROW = 26, 41, 90

local function saved(name)
  return r.GetExtState(SECTION, PREFIX .. name)
end

local function saved_switch(name, normal)
  local text = saved(name)
  if text == "" then
    return normal
  end
  return text == "1"
end

-- one of the choices, the first one when nothing is saved
local function saved_choice(name, choices)
  local text = saved(name)
  for _, choice in ipairs(choices) do
    if text == choice then
      return choice
    end
  end
  return choices[1]
end

local function row_height_within_limits(height)
  return math.max(settings.LOWEST_ROW, math.min(settings.HIGHEST_ROW, height))
end

settings.browser = saved_switch("browser", false) -- the list of patterns is open
settings.inspector = saved_switch("inspector", false) -- the inspector is open
settings.fit = saved_switch("fit", true) -- rows as high as the window allows
settings.wide = saved_switch("wide", false) -- wide steps, on more pages
settings.follow = saved_switch("follow", false) -- the page follows the playhead
settings.sound = saved_switch("sound", true) -- notes are heard while editing
settings.tall = row_height_within_limits(tonumber(saved("tall")) or settings.NORMAL_ROW)
settings.values = saved_choice("values", { "all", "edit", "row" }) -- when numbers stand on steps
settings.tab = saved_choice("tab", { "Pattern", "Row", "Step" }) -- page of the inspector
-- the edit mode at the right side of the selector; at its left side is always On/Off
settings.mode = edit.MODE[saved("mode")] and saved("mode") or "vel"

function settings.set(name, value)
  settings[name] = value
  local text = tostring(value)
  if type(value) == "boolean" then
    text = value and "1" or "0"
  end
  r.SetExtState(SECTION, PREFIX .. name, text, true)
  ui.dirty = true
end

function settings.toggle(name)
  settings.set(name, not settings[name])
end

function settings.set_row_height(height)
  settings.set("tall", row_height_within_limits(math.floor(height + 0.5)))
end
