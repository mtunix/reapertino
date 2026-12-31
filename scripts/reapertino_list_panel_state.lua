-- What all parts of the list editors share: the settings of the user, what the list shows now, and
-- what the mouse and the keyboard are doing with it. A part of reapertino_panel_lists.lua, which
-- lists the other parts.
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")

local panel = {
  ui = dofile(HERE .. "reapertino_ui.lua"),
  data = dofile(HERE .. "reapertino_list_data.lua"),
  keep_piano_roll_following = dofile(HERE .. "reapertino_piano_follow.lua"),
}

-- ---------------- Pages and kinds of events ----------------

-- The tabs, in their order.
panel.PAGES = {
  { id = "event", name = "Event" },
  { id = "marker", name = "Marker" },
  { id = "tempo", name = "Tempo" },
  { id = "signature", name = "Signature" },
}

-- The filter buttons, in their order. status: the name in the column "Status". The others are for
-- the filter buttons: name when there is room, short and shortest when they are narrow.
panel.KINDS = {
  { id = "note", name = "Notes", short = "Notes", shortest = "Notes", status = "Note" },
  {
    id = "prog",
    name = "Progr. Change",
    short = "Program",
    shortest = "Program",
    status = "Program",
  },
  {
    id = "bend",
    name = "Pitch Bend",
    short = "Pitch Bend",
    shortest = "Bend",
    status = "PitchBd",
  },
  {
    id = "ctrl",
    name = "Controller",
    short = "Controller",
    shortest = "Control",
    status = "Control",
  },
  {
    id = "touch",
    name = "Aftertouch",
    short = "Aftertouch",
    shortest = "Touch",
    status = "A-Touch",
  },
  {
    id = "poly",
    name = "Poly Aftertouch",
    short = "Poly Touch",
    shortest = "Poly",
    status = "P-Touch",
  },
  { id = "sysex", name = "Syst. Exclusive", short = "SysEx", shortest = "SysEx", status = "SysEx" },
  { id = "text", name = "Additional Info", short = "Text", shortest = "Text", status = "Text" },
}

function panel.is_page(id)
  for _, page in ipairs(panel.PAGES) do
    if page.id == id then
      return true
    end
  end
  return false
end

-- nil when there is no such kind
function panel.kind_by_id(id)
  for _, kind in ipairs(panel.KINDS) do
    if kind.id == id then
      return kind
    end
  end
end

-- ---------------- Settings ----------------
-- Kept by REAPER as "lists_" and the name (ExtState). Installed copies depend on these names.

function panel.read_setting(name)
  return r.GetExtState("ReaPertino", "lists_" .. name)
end

function panel.save_setting(name, value)
  r.SetExtState("ReaPertino", "lists_" .. name, tostring(value), true)
end

-- For settings that are on or off. The list is read again. Returns the value.
function panel.save_switch(name, is_on)
  panel.save_setting(name, is_on and "1" or "0")
  panel.contents = nil
  return is_on
end

local saved_page = panel.read_setting("page")
panel.page = panel.is_page(saved_page) and saved_page or "event"

-- the menu View
panel.follow_playhead = panel.read_setting("follow") ~= "0"
panel.selected_tracks_only = panel.read_setting("tracks") == "1"
panel.as_time = panel.read_setting("time") == "1" -- hours to frames instead of bars and beats
panel.length_as_position = panel.read_setting("absolute") == "1" -- the end instead of the length
-- counted from the start of the region
panel.relative_position = panel.read_setting("relative") == "1"
panel.show_filters = panel.read_setting("filters") ~= "0"

-- kinds of events that are filtered out: {[id] = true}
panel.hidden = {}
for _, kind in ipairs(panel.KINDS) do
  panel.hidden[kind.id] = panel.read_setting("hide"):find(kind.id, 1, true) ~= nil
end

-- what the button + creates
local saved_kind = panel.read_setting("create")
panel.new_event_kind = panel.kind_by_id(saved_kind) and saved_kind or "note"
panel.new_marker_kind = "marker" -- or "area", an arrangement marker

-- the grid of the button Q, in quarter notes
panel.grid = tonumber(panel.read_setting("grid")) or 0.25

-- ---------------- What the list shows ----------------

-- the region whose events are shown: {item, take}, nil for the list of regions
panel.region = nil
-- its events, as Data.read gives them, nil in all other lists
panel.events = nil
-- the lines, see reapertino_list_data.lua
panel.rows = {}
-- What the rows were made of, a text that changes with everything the list shows. nil: they have to
-- be read again.
panel.contents = nil
-- how many digits the numbers of bars and beats and divisions need in this project
panel.digits = { bar = 1, beat = 1, division = 1 }
-- the columns that are drawn, see reapertino_list_panel_columns.lua
panel.columns = {}

-- how many lines stand above the first one that is shown, for each list
panel.scroll = {}
-- how many lines fit
panel.visible_rows = 1
-- the playhead stands behind this line
panel.playhead_row = nil

-- The line of the keyboard: index, id (see Rows.id_of), tick (only events).
panel.lead = { index = 1 }
-- Shift selects from this line to the lead.
panel.anchor = 1
-- Selected lines of the lists whose selection REAPER does not know: {[page] = {[id] = true}}.
-- Regions are selected in the project, events have it in their flags.
panel.picked = { marker = {}, tempo = {}, signature = {} }

-- ---------------- What is going on ----------------

-- the field that is typed in, see reapertino_list_panel_typing.lua
panel.typing = nil
-- the number that is dragged, see reapertino_list_panel_drag.lua
panel.drag = nil

-- Which list is shown: "events", "regions", "marker", "tempo" or "signature".
function panel.list()
  if panel.page ~= "event" then
    return panel.page
  elseif panel.region then
    return "events"
  end
  return "regions"
end

return panel
