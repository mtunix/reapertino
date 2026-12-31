-- Track icons by name: tells the theme which symbol belongs to each track (track header and mixer).
-- reapertino_control_bar_state.lua starts it together with REAPER; the track commands
-- (reapertino_core_tracks.lua), the inspector and the library use it too. The names are read by
-- reapertino_track_names.lua.
--
-- Why not REAPER's own track icon: REAPER draws it at the right end of the track header, in a
-- column that takes a quarter of it, and it would have to be written into every project. The theme
-- draws the symbols itself. A theme cannot read names, so this script counts through the tracks and
-- writes the numbers of their symbols into theme parameters, with a mark for the first track in a
-- stack (it has a round corner). They live in memory only: a project is not changed, has no undo
-- step and needs no saving.
--
-- Which symbol: the choice by hand, else the name of the track, else the symbol of the stack around
-- it (a "Lead double" in the stack "Vocals" is a voice), else notes for a track with an instrument,
-- else the sound wave (0).
--
-- Only a choice made by hand is kept in the project, as the text "reapertino_icon" of the track
-- (P_EXT): the name of a symbol, or "none" for the sound wave.
-- A picture from our folder that was chosen in REAPER's own window counts as such a choice too.
-- REAPER would show it a second time in its own column, so right after the user has picked it, it
-- is turned into our text, with an undo step. That is the only time when the helper changes a
-- project; a project that comes with such a picture is left as it is. Other pictures stay with
-- REAPER.
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
dofile(HERE .. "reapertino_compat.lua")
local names = dofile(HERE .. "reapertino_track_names.lua")
local alternatives = dofile(HERE .. "reapertino_alternatives.lua")

local M = { names = names }

-- How the numbers are packed into the parameters lgIcon0, lgIcon1 ...: as in
-- theme/parts/symbols.py, three tracks of eight bits in each
local MOST_TRACKS = 264
local TRACKS_PER_PARAMETER = 3
local BITS_PER_TRACK = 8
local FLAG_FIRST_IN_STACK = 64
local FLAG_FROZEN = 128 -- lights the freeze button
-- In lgLetter0, lgLetter1 ... the letter of the active track alternative, packed the same way: 1 to 6
-- for A to F, 7 for any other name, 0 without alternatives
local LETTERS, OTHER_NAME = "ABCDEF", 7

-- the choice by hand
local ICON_KEY = "P_EXT:reapertino_icon"
local NO_SYMBOL = "none"

-- icons by name on or off
local SAVED, SAVED_SWITCH = "ReaPertino", "track_icons"
-- the sign of life of the helper, see below
local LIVE, LIVE_HELPER = "ReaPertinoLive", "TrackIcons"

function M.on()
  return r.GetExtState(SAVED, SAVED_SWITCH) ~= "0"
end

-- ---------------- The choice by hand ----------------

local reaper_icons -- the folder

-- the picture of REAPER's own track icon, when it is one of ours: "kick"
local function reaper_icon(track)
  local _, file = r.GetSetMediaTrackInfo_String(track, "P_ICON", "", false)
  if file == "" then
    return nil
  end
  reaper_icons = reaper_icons or r.GetResourcePath() .. "/Data/track_icons/"
  file = file:gsub("\\", "/")
  if file:sub(1, #reaper_icons) == reaper_icons then
    file = file:sub(#reaper_icons + 1)
  end
  local symbol = file:match("^ReaPertino/([%w_]+)%.png$")
  return symbol and names.number[symbol] and symbol or nil
end

-- a symbol, "none", or "" = by name; and true when it is a picture of REAPER
function M.hand(track)
  local symbol = reaper_icon(track)
  if symbol then
    return symbol, true
  end
  local _, chosen = r.GetSetMediaTrackInfo_String(track, ICON_KEY, "", false)
  local is_valid = chosen == NO_SYMBOL or names.number[chosen]
  return is_valid and chosen or "", false
end

function M.set_hand(track, symbol)
  r.GetSetMediaTrackInfo_String(track, ICON_KEY, symbol, true)
  if reaper_icon(track) then
    r.GetSetMediaTrackInfo_String(track, "P_ICON", "", true)
  end
end

-- ---------------- The symbol of a name ----------------

-- What a stack hands down to tracks whose name says nothing: the symbol of an instrument or a
-- voice. These two groups are none.
-- They say nothing about the sound: the stack further out counts
local SAYS_NOTHING = { bus = true, audio = true, midi = true, loop = true }
-- There are no instruments in there: neither this symbol nor one from further out
local HANDS_DOWN_NOTHING = {
  fx = true,
  reverb = true,
  delay = true,
  click = true,
  reference = true,
}

local function is_stack(track)
  return r.GetMediaTrackInfo_Value(track, "I_FOLDERDEPTH") == 1
end

local function symbol_of_name(track)
  local _, name = r.GetSetMediaTrackInfo_String(track, "P_NAME", "", false)
  return names.match(name)
end

-- What the stack around a track hands down to it, or nil.
-- known: [stack] = what it hands down or false, found before in the same look
local function inherited(track, known)
  local stack = r.GetParentTrack(track)
  if not stack then
    return nil
  end
  if known[stack] == nil then
    local symbol = M.hand(stack)
    if symbol == "" then
      symbol = symbol_of_name(stack)
    end
    if symbol == NO_SYMBOL or HANDS_DOWN_NOTHING[symbol] then
      symbol = false
    elseif not symbol or SAYS_NOTHING[symbol] then
      symbol = inherited(stack, known) or false
    end
    known[stack] = symbol
  end
  return known[stack] or nil
end

-- the symbol of a track without a choice by hand, or nil. known: see inherited, may be left out
function M.by_name(track, known)
  local symbol = symbol_of_name(track)
  if is_stack(track) then
    -- a stack keeps its own symbol when the name says no more than that
    if symbol == "bus" or symbol == "audio" or symbol == "midi" then
      return nil
    end
    return symbol
  end
  symbol = symbol or inherited(track, known or {})
  if not symbol and r.TrackFX_GetInstrument(track) >= 0 then
    symbol = "midi"
  end
  return symbol
end

-- ---------------- Telling the theme ----------------

-- the theme that was looked at, and where its parameters lgIcon0, lgIcon1 ... and lgLetter0 ... are:
-- [number] = index
local theme_file, parameter_index, letter_index

-- does the present theme have our parameters? Else it is another theme
local function find_parameters()
  local file = r.GetLastColorThemeFile()
  local first = parameter_index and parameter_index[0]
  local still_there = not first or r.ThemeLayout_GetParameter(first) == "lgIcon0"
  if file == theme_file and parameter_index and still_there then
    return first ~= nil
  end
  theme_file, parameter_index, letter_index = file, {}, {}
  for i = 0, 499 do
    local name = r.ThemeLayout_GetParameter(i)
    if not name then
      break
    end
    local number = name:match("^lgIcon(%d+)$")
    if number then
      parameter_index[tonumber(number)] = i
    end
    number = name:match("^lgLetter(%d+)$")
    if number then
      letter_index[tonumber(number)] = i
    end
  end
  return parameter_index[0] ~= nil
end

-- the eight bits of every track, [0] is the first one
local function track_bits()
  local by_name_is_on = M.on()
  local bits, known = {}, {}
  local track_above
  for i = 0, math.min(MOST_TRACKS, r.CountTracks(0)) - 1 do
    local track = r.GetTrack(0, i)
    local symbol = M.hand(track)
    if symbol == "" then
      symbol = by_name_is_on and M.by_name(track, known)
    end
    bits[i] = names.number[symbol] or 0
    if r.GetMediaTrackInfo_Value(track, "I_FREEZECOUNT") > 0 then
      bits[i] = bits[i] | FLAG_FROZEN
    end
    if r.IsTrackVisible(track, false) then
      -- the track above it is the header of its stack
      if track_above and r.GetParentTrack(track) == track_above then
        bits[i] = bits[i] | FLAG_FIRST_IN_STACK
      end
      track_above = track
    end
  end
  return bits
end

-- the letter of the active alternative of every track that has some, [0] is the first one
local function track_letters()
  local bits = {}
  for i = 0, math.min(MOST_TRACKS, r.CountTracks(0)) - 1 do
    local name = alternatives.active_name(r.GetTrack(0, i))
    if name then
      bits[i] = #name == 1 and LETTERS:find(name, 1, true) or OTHER_NAME
    end
  end
  return bits
end

-- writes the bits of the tracks into these parameters. True when something is new
local function write_parameters(parameters, bits)
  local changed = false
  for number = 0, MOST_TRACKS // TRACKS_PER_PARAMETER - 1 do
    local index = parameters[number]
    if index then
      local value = 0
      for i = 0, TRACKS_PER_PARAMETER - 1 do
        local track_value = bits[number * TRACKS_PER_PARAMETER + i] or 0
        value = value | track_value << BITS_PER_TRACK * i
      end
      local _, _, present = r.ThemeLayout_GetParameter(index)
      if present ~= value then
        r.ThemeLayout_SetParameter(index, value, false)
        changed = true
      end
    end
  end
  return changed
end

-- Looks at all tracks: about 1 ms for 200. Only the picture changes, so it goes on while REAPER
-- records
function M.update()
  if not find_parameters() then
    return
  end
  local new_icons = write_parameters(parameter_index, track_bits())
  local new_letters = write_parameters(letter_index, track_letters())
  if new_icons or new_letters then
    r.TrackList_AdjustWindows(false)
  end
end

-- ---------------- Pictures picked in REAPER's window ----------------

-- [GUID of the track] = its picture at the last look, or false. nil: there was no look yet
local last_pictures

-- Turns the pictures that the user has just picked in REAPER's window into our own choice. "Just
-- picked" means: the track had another picture at the last look, and the user has done something
-- since then that can be undone (project_changed), and has not gone back in the undo list. After
-- opening a project there is nothing to undo, and a new or pasted track was not there at the last
-- look.
local function adopt_picked_pictures(project_changed)
  local is_recording = r.GetPlayState() & 4 ~= 0
  if is_recording then
    return -- later
  end
  if not find_parameters() then
    -- with another theme the picture belongs there
    last_pictures = nil
    return
  end
  local may_be_picked = project_changed
    and last_pictures
    and r.Undo_CanUndo2(0)
    and not r.Undo_CanRedo2(0)
  local pictures, picked = {}, {}
  for i = 0, r.CountTracks(0) - 1 do
    local track = r.GetTrack(0, i)
    local guid, picture = r.GetTrackGUID(track), reaper_icon(track) or false
    pictures[guid] = picture
    local last_picture = may_be_picked and last_pictures[guid]
    if may_be_picked and picture and last_picture ~= nil and last_picture ~= picture then
      picked[#picked + 1] = track
      pictures[guid] = false
    end
  end
  last_pictures = pictures
  if #picked == 0 then
    return
  end
  r.Undo_BeginBlock2(0)
  -- the block has to end in any case
  pcall(function()
    for _, track in ipairs(picked) do
      M.set_hand(track, (M.hand(track)))
    end
  end)
  r.Undo_EndBlock2(0, "ReaPertino: Choose track icon", -1)
end

-- ---------------- The switch in the menu ----------------

-- the check mark
function M.show_switch()
  local command = r.NamedCommandLookup("_RSREAPERTINO_ICONS_BY_NAME")
  local state = M.on() and 1 or 0
  if command ~= 0 and r.GetToggleCommandState(command) ~= state then
    r.SetToggleCommandState(0, command, state)
    r.RefreshToolbar2(0, command)
  end
end

function M.switch()
  r.SetExtState(SAVED, SAVED_SWITCH, M.on() and "0" or "1", true)
  M.show_switch()
  M.update()
end

-- ---------------- The helper ----------------

-- One script goes on in the background and looks at the tracks. It says every two seconds at the
-- latest that it is alive: "its token/time of its last look". A command started without it
-- (install.py --no-startup) becomes the helper itself, or its symbols would stay as they are for
-- the next project.

local PAUSE_BETWEEN_LOOKS = 0.1 -- seconds
local LONGEST_PAUSE = 60 -- after errors
-- longer than the longest pause after an error
local COUNTS_AS_DEAD = 70

-- the token of the helper that runs: the time of its start
function M.owner()
  return r.GetExtState(LIVE, LIVE_HELPER):match("^[^/]*")
end

function M.running()
  local last_look = tonumber(r.GetExtState(LIVE, LIVE_HELPER):match("/(.+)$"))
  return last_look ~= nil and r.time_precise() - last_look < COUNTS_AS_DEAD
end

-- becomes the helper when there is none
function M.ensure()
  if M.running() then
    return
  end
  -- the same command again: ends this one and starts anew, without a question
  local END_AND_START_ANEW = 3
  r.set_action_options(END_AND_START_ANEW)
  local token = M.run()
  r.atexit(function()
    if M.owner() == token then
      r.DeleteExtState(LIVE, LIVE_HELPER, false)
    end
  end)
end

-- starts the helper and returns its token
function M.run()
  local token = string.format("%.6f", r.time_precise())
  local function show_life()
    r.SetExtState(LIVE, LIVE_HELPER, token .. "/" .. r.time_precise(), false)
  end
  show_life() -- a copy that runs already ends

  local seen = {} -- what was there at the last look
  local next_check, next_look = 0, 0

  -- true to go on
  local function check()
    if M.owner() ~= token then
      return false
    end
    local now = r.time_precise()
    if now < next_check then
      return true
    end
    next_check = now + PAUSE_BETWEEN_LOOKS

    local project = r.EnumProjects(-1)
    local present = {
      project = project,
      theme = r.GetLastColorThemeFile(),
      switch = M.on(),
      changes = r.GetProjectStateChangeCount(project),
      tracks = r.CountTracks(project),
    }
    -- every change by the user counts "changes" up. Changes by other scripts may not, so there is a
    -- look every two seconds as well
    local something_changed = present.project ~= seen.project
      or present.changes ~= seen.changes
      or present.tracks ~= seen.tracks
      or present.theme ~= seen.theme
      or present.switch ~= seen.switch
    if something_changed or now >= next_look then
      local project_changed = present.changes ~= seen.changes
      if present.project ~= seen.project then
        last_pictures = nil
      end
      seen = present
      next_look = now + 2
      show_life()
      M.show_switch()
      adopt_picked_pictures(project_changed)
      M.update()
      return true, true
    end
    return true
  end

  -- all start scripts share one Lua state: an error in here must never leave this function. It
  -- tries again after 2, 4, 8 ... 60 seconds, without a message
  local pause = 1
  local function loop()
    local ok, go_on, looked = pcall(check)
    if not ok then
      pause = math.min(LONGEST_PAUSE, pause * 2)
      next_check = r.time_precise() + pause
      next_look = 0
    elseif looked then
      pause = 1
    end
    if not ok or go_on then
      r.defer(loop)
    end
  end
  loop()
  return token
end

return M
