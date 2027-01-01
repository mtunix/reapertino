-- What the library panel knows: the modules it works with, the sizes of its rows and buttons, the
-- options the user has chosen, and what is shown at the moment. All parts of the panel share the
-- table that this file returns; each part adds its functions to it. An overview of the parts is in
-- reapertino_panel_library.lua.
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
local ui = dofile(HERE .. "reapertino_ui.lua")
local Sounds = dofile(HERE .. "reapertino_sounds.lua")
local Icons = dofile(HERE .. "reapertino_track_icons.lua")
local Loops = loadfile(HERE .. "reapertino_loop_browser.lua")(Sounds)
local floor, max, min = math.floor, math.max, math.min

local EXT_SECTION = "ReaPertino"

-- letters as large as in the inspector and the mixer
ui.em = true
-- true: the browser of Logic 13. false: the library of Logic 11 and 12
local DARK = ui.look.variant == "dark13"

local Library = {
  ui = ui,
  Sounds = Sounds,
  Icons = Icons,
  Loops = Loops,
  Plugins = Sounds.plugins,
  DARK = DARK,

  -- sizes before scaling: hand them to ui.px
  ROW_HEIGHT = DARK and 19 or 20,
  TEXT_SIZE = DARK and 11 or 12,
  SCROLLBAR_WIDTH = DARK and 10 or 13,
  BUTTON_WIDTH = 27,
  BUTTON_HEIGHT = DARK and 19 or 18,
  -- the lowest bar, and the player or the track above it
  FOOTER_HEIGHT = 33,
  STRIP_HEIGHT = 47,

  -- The tempos to choose from: key, title, lowest and highest tempo. "near" is what still sounds
  -- good in the tempo of the project; its limits are NEAR_TEMPO times that tempo.
  TEMPOS = {
    { "near", "Near the Project Tempo" },
    { "slow", "Below 90 bpm", 30, 89 },
    { "mid", "90 to 109 bpm", 90, 109 },
    { "fast", "110 to 129 bpm", 110, 129 },
    { "very", "130 bpm and More", 130, 400 },
  },
  NEAR_TEMPO = { 0.88, 1.12 },

  LOOP_TYPES = { "Audio Loop", "MIDI Loop", "One-Shot" },
  SORT_TITLES = {
    relevance = "Relevance",
    name = "Name",
    type = "Type",
    fav = "Favorites",
    tempo = "Tempo",
    bars = "Bars",
    key = "Key",
  },
}

-- ---------------- Options that are remembered ----------------

-- Reads an option; with a value, writes it first.
local function setting(name, value)
  local key = "library_" .. name
  if value ~= nil then
    r.SetExtState(EXT_SECTION, key, tostring(value), true)
  end
  return r.GetExtState(EXT_SECTION, key)
end
Library.setting = setting

local function read_switch(name, default)
  local value = setting(name)
  if value == "" then
    return default
  end
  return value == "1"
end

-- Remembers a switch and returns its value.
function Library.save_switch(name, value)
  setting(name, value and 1 or 0)
  ui.dirty = true
  return value
end

-- One of the allowed words, else the first of them.
local function read_choice(name, allowed)
  local value = setting(name)
  for _, word in ipairs(allowed) do
    if word == value then
      return value
    end
  end
  return allowed[1]
end

local function read_number(name, default, lowest, highest)
  return min(highest, max(lowest, tonumber(setting(name)) or default))
end

-- The key of the library opens one of these views, never the loops, which have their own key. But
-- when REAPER starts, the panel shows the loops again if it did when REAPER was closed
local function first_page()
  local opens_with_reaper = r.GetExtState("ReaPertinoLive", "PanelsOpening") ~= ""
  if opens_with_reaper and setting("last_page") == "loops" then
    return "loops"
  end
  return read_choice("page", { "sounds", "fx", "all" })
end

-- ---------------- What is shown ----------------

local state = {
  -- The view: "sounds" (instruments), "fx" (effects), "loops", "all", or "loc" for one folder of
  -- the user, which is then state.folder. Only the first, second and fourth are remembered.
  page = first_page(),
  folder = nil,
  -- Link to Selection: the view follows the selected track
  link = read_switch("link", true),
  -- Replace Mode: a click on a sound loads it
  replace = read_switch("replace", true),
  -- columns with folders, or one list
  columns = read_switch("columns", true),
  compact = read_switch("compact", true),
  attributes = read_switch("attributes", false),
  sort = read_choice("sort", { "relevance", "name", "type", "fav" }),
  sort_down = read_switch("down", false),
  -- how much of the width the first of two columns takes
  split = read_number("split", 0.47, 0.3, 0.7),

  -- The search. The filters: category (kind of sound), plugin, favorites, mine; for loops also
  -- instrument, type, key, related (related keys too) and tempo.
  query = "",
  filters = {},

  -- The loops: "loops", "one-shots" or "" for both; their own order; a click plays; the table with
  -- key, bars and tempo.
  loop_type = setting("loops_what"),
  loop_sort = read_choice(
    "loops_sort",
    { "relevance", "name", "type", "fav", "tempo", "bars", "key" }
  ),
  loop_sort_down = read_switch("loops_down", false),
  play_on_click = read_switch("loops_listen", true),
  loop_table = read_switch("loops_attributes", not DARK),
  loudness = read_number("loops_volume", 0.8, 0, 1),

  -- What the lists hold, see Library.update_lists
  items = {},
  column_rows = {},
  place_of = {},
  apart = {},
  found = {},
  -- counts the changes that Library.update_lists cannot see otherwise
  changes = 0,
  -- first row of the one list that is shown, and how many rows fit
  list_scroll = 0,
  rows_shown = 1,

  -- the track that is shown and its sound: {id, name, setting}
  track = nil,
  current = {},
  -- the loop that the mouse carries, see reapertino_panel_library_carry.lua
  carried = nil,
  -- how far a long search is, as text, see reapertino_panel_library_progress.lua
  progress = nil,
}
Library.state = state

Loops.opt.tempo = read_switch("loops_tempo", true)
Loops.opt.key = read_switch("loops_key", false)
Loops.opt.volume = state.loudness * state.loudness

-- What is chosen in each view:
--   path     the open folders, from the first column on
--   chosen   id of the chosen entry
--   scroll   first row that is shown in each column
--   first    number of columns that are scrolled away at the left
--   column   the column that the arrow keys move in
local function new_view(first_folder)
  return { path = { first_folder }, scroll = {}, first = 0, column = 1 }
end
Library.views = {
  sounds = new_view("piano"),
  fx = new_view(Library.Plugins.CATEGORIES[2]),
  all = new_view(),
  loc = new_view(),
  loops = new_view(),
}
function Library.view()
  return Library.views[state.page]
end

-- ---------------- Tracks ----------------

local function is_track(track)
  return track and r.ValidatePtr2(0, track, "MediaTrack*")
end
Library.is_track = is_track

function Library.is_master(track)
  return track == r.GetMasterTrack(0)
end

-- A track that can hold an instrument.
function Library.is_instrument_track(track)
  return is_track(track) and track ~= r.GetMasterTrack(0)
end

function Library.track_name(track)
  if Library.is_master(track) then
    return "Stereo Out"
  end
  local _, name = r.GetSetMediaTrackInfo_String(track, "P_NAME", "", false)
  if name ~= "" then
    return name
  end
  return "Track " .. floor(r.GetMediaTrackInfo_Value(track, "IP_TRACKNUMBER"))
end

-- The icon of the track as in the track list: chosen by hand, or by its name.
function Library.track_symbol(track)
  local symbol = Icons.hand(track)
  if symbol == "" then
    symbol = Icons.on() and Icons.by_name(track) or nil
  end
  if not symbol or symbol == "none" then
    return "wave"
  end
  return symbol
end

return Library
