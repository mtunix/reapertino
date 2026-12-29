-- What all parts of the Flex panel share: the settings of the user, what is shown now, and what the
-- mouse and the keys are doing with it. A part of reapertino_panel_flex.lua, which lists the other
-- parts.
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")

local panel = {
  ui = dofile(HERE .. "reapertino_ui.lua"),
  engine = dofile(HERE .. "reapertino_flex_engine.lua"),
  ear = dofile(HERE .. "reapertino_flex_ear.lua"),
}

-- ---------------- Settings ----------------
-- They are kept in REAPER as ReaPertino/flex_<name>
local EXT = "ReaPertino"

-- reads a setting, or saves it when there is a value. Gives it as text, "" when there is none
function panel.setting(name, value)
  if value ~= nil then
    r.SetExtState(EXT, "flex_" .. name, tostring(value), true)
  end
  return r.GetExtState(EXT, "flex_" .. name)
end

local function saved_switch(name)
  local value = panel.setting(name)
  return value == "" or value == "1" -- all of them are on in the beginning
end

panel.see = {
  side = saved_switch("side"), -- the settings at the left
  catch = saved_switch("catch"), -- the view follows the playhead
  snap = saved_switch("snap"), -- a line that is dragged jumps to the grid
  numbers = saved_switch("numbers"), -- how far hits are off
  ghosts = saved_switch("ghosts"), -- where hits were
}

function panel.switch(name)
  local see = panel.see
  see[name] = not see[name]
  panel.setting(name, see[name] and 1 or 0)
  panel.ui.dirty = true
end

-- the grid for dragging. "": the same as Quantize
panel.snap_grid = panel.setting("snap_grid")

-- ---------------- What is selected ----------------
-- What is selected in REAPER, as the engine sorts it: a list of lists of regions, or nil
panel.sets = nil
-- What the panel makes of it, an entry for each set, or for each player in one:
--   set      the regions, as the engine gives them
--   lead     GUID of the first one
--   name     what the user calls it
--   doc      the regions as the engine reads them (F.read), nil: not read yet or no Flex
--   lanes    for each member of doc what was heard of it, see reapertino_flex_panel_listen.lua
--   is_ready   the ear has heard all of it
--   is_due     it must be read again
--   no       a sentence: why it cannot be shown
--   shut     a sentence: why it cannot be changed
panel.entries = {}
panel.shown = 1 -- the number of the one that is shown
panel.selection = "" -- the GUIDs of all selected regions
panel.are_players = false -- the entries are several players that sound at the same time
panel.left_out = nil -- why some of the selected regions cannot be flexed

-- how many entries the ear has not heard yet, and how far it is
panel.waiting, panel.percent = 0, 0
-- the engine still compares recordings to find several players, 0 to 1; nil: not now
panel.comparing = nil

-- ---------------- What is shown ----------------
panel.project = nil -- the project of the regions
panel.doc = nil -- of the shown entry
panel.why = "Select an audio region to see its timing." -- why there is none
panel.lanes = {}
panel.is_ready = false
panel.signature = nil -- a text with all that is shown, see reapertino_flex_panel_regions.lua
panel.sounds = nil -- which recordings these are
panel.blocked = nil -- why nothing can be changed
panel.calm = nil -- true: the message that somebody else changed the markers was closed

panel.hits = nil -- the hits that count
panel.plan = nil -- where they go. While Flex is off this is the base itself
panel.number_of = {} -- [key of a point] = its number in the plan
panel.serial = 0 -- goes up with each new plan
panel.is_stale = nil -- the regions sound otherwise than the plan: they were moved, or the tempo changed
panel.fit = nil -- does the grid fit? The answer of F.fit
panel.feel = nil -- and that of F.feel
panel.twice = {} -- [number of a point] = true: its attack may be heard twice

-- ---------------- What the user is doing ----------------
panel.selected = {} -- [key of a point] = true
panel.last = nil -- the key of the one the arrow keys start from

-- A change that is not written yet, or nil. Everything shows what will come:
--   name         of the undo step
--   set, hand    the settings and what was done by hand, as they were
--   is_wide      it is for all entries
--   shut         why the shown one cannot be changed (only when it is wide)
--   plan         the one that fn starts from
--   fn, options  what is done, and see changes.every
--   is_changed   something was shown already
--   is_command   not a drag: it is written also when the shown one stays as it is
--   nudged, by, time   for the arrow keys: the points, by how much, and when the last key came
--   before_adding      {set, hand} before a point was added that is still dragged
panel.work = nil

-- What the mouse drags, or nil: {kind = "point", "band", "slider" or "toggle", ...}, see
-- reapertino_flex_panel_mouse.lua and _settings.lua
panel.drag = nil

-- A command that came while the ear was still busy: {id, name, fn, sounds}. It is done as soon as
-- all is heard, but only for what is selected now, in this project
panel.pending = nil

-- While Flex listens to where notes begin: how far it is and what it needs, see
-- reapertino_flex_panel_notes.lua
panel.note_search = nil

-- true while the window is drawn: then the selection is not looked at again
panel.is_drawing = false

-- ---------------- The view ----------------
panel.view = {
  start = 0, -- project time at the left edge of the picture
  scale = 100, -- pixels in a second
  shows_all = true, -- all of the region is shown, also when the window gets another size
  is_handed_over = nil, -- true: Flex Pitch showed a part of it, and that part stays in view
}
-- the sizes of this pass, see layout in reapertino_panel_flex.lua
panel.size = {}

-- ---------------- Small helpers ----------------
function panel.round(v)
  return math.floor(v + 0.5)
end

function panel.copy(value)
  if type(value) ~= "table" then
    return value
  end
  local new = {}
  for k, v in pairs(value) do
    new[k] = panel.copy(v)
  end
  return new
end

function panel.plural(count, one, many)
  return count == 1 and one or many
end

-- does this item, take or track still exist? kind: like "MediaItem*"
function panel.is_alive(pointer, kind)
  return pointer and r.ValidatePtr2(0, pointer, kind)
end

function panel.is_playing()
  local PLAYING = 1
  return r.GetPlayState() & PLAYING == PLAYING
end

-- the time of the playhead, or of the edit cursor
function panel.playhead()
  return panel.is_playing() and r.GetPlayPosition2() or r.GetCursorPosition()
end

-- there is nothing to be changed (yet)
function panel.is_empty()
  return not (panel.doc and panel.is_ready)
end

-- the same for what changes all entries
function panel.must_wait()
  return panel.is_empty() or panel.waiting > 0
end

return panel
