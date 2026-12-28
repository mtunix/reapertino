-- Track icons by name: tells the theme which symbol belongs to each track (track header and mixer).
-- reapertino_control_bar_state.lua starts it together with REAPER, the commands in reapertino_core.lua use it too.
--
-- Why not REAPER's own track icon: REAPER draws it at the right end of the track header, in a
-- column that takes a quarter of it, and it would have to be
-- written into every project. The theme draws the symbols itself. A theme cannot read names, so
-- this script counts through the tracks and writes the numbers of
-- their symbols into theme parameters, with a mark for the first track in a stack (it has a round
-- corner). They live in memory only: a project is not changed, has no undo step and needs no
-- saving.
--
-- Which symbol: the choice by hand, else the name of the track, else the symbol of the stack around
-- it (a "Lead double" in the stack "Vocals" is a voice),
-- else notes for a track with an instrument, else the sound wave (0).
--
-- Only a choice made by hand is kept in the project, as the text "reapertino_icon" of the track
-- (P_EXT): the name of a symbol, or "none" for the sound wave.
-- A picture from our folder that was chosen in REAPER's own window counts as such a choice too.
-- REAPER would show it a second time in its own column, so
-- right after the user has picked it, it is turned into our text, with an undo step. That is the
-- only time when the helper changes a project; a project that
-- comes with such a picture is left as it is. Other pictures stay with REAPER.
local r = reaper
dofile(debug.getinfo(1, "S").source:match("^@(.*[/\\])") .. "reapertino_compat.lua")
local N = dofile(debug.getinfo(1, "S").source:match("^@(.*[/\\])") .. "reapertino_track_names.lua")
local M = { names = N }
-- as in theme/parts/symbols.py: three tracks of eight bits in one parameter; FIRST: this bit marks
-- the first track in a stack, FROZEN: lights the freeze button
local TRACKS, PER, BITS, FIRST, FROZEN = 264, 3, 8, 64, 128
local EXT, KEY, SWITCH = "P_EXT:reapertino_icon", "TrackIcons", "track_icons"

function M.on()
  return r.GetExtState("ReaPertino", SWITCH) ~= "0"
end
-- the picture of REAPER's own track icon, when it is one of ours: "kick"
local ours
local function native(t)
  local _, f = r.GetSetMediaTrackInfo_String(t, "P_ICON", "", false)
  if f == "" then
    return nil
  end
  ours = ours or r.GetResourcePath() .. "/Data/track_icons/"
  f = f:gsub("\\", "/")
  if f:sub(1, #ours) == ours then
    f = f:sub(#ours + 1)
  end
  local k = f:match("^ReaPertino/([%w_]+)%.png$")
  return k and N.number[k] and k or nil
end
-- the choice by hand: a symbol, "none", or "" = by name; and true when it is a picture of REAPER
function M.hand(t)
  local own = native(t)
  if own then
    return own, true
  end
  local _, v = r.GetSetMediaTrackInfo_String(t, EXT, "", false)
  return (v == "none" or N.number[v]) and v or "", false
end
function M.set_hand(t, v)
  r.GetSetMediaTrackInfo_String(t, EXT, v, true)
  if native(t) then
    r.GetSetMediaTrackInfo_String(t, "P_ICON", "", true)
  end
end

-- What a stack hands down to tracks whose name says nothing: the symbol of an instrument or a
-- voice. These two groups are none:
-- say nothing about the sound: the stack further out counts
local THROUGH = { bus = true, audio = true, midi = true, loop = true }
-- no instruments in there: neither this symbol nor one from further out
local STOP = { fx = true, reverb = true, delay = true, click = true, reference = true }
local function is_stack(t)
  return r.GetMediaTrackInfo_Value(t, "I_FOLDERDEPTH") == 1
end
local function own_name(t)
  local _, name = r.GetSetMediaTrackInfo_String(t, "P_NAME", "", false)
  return N.match(name)
end
-- known: what the stacks hand down, found before in the same look
local function inherited(t, known)
  local stack = r.GetParentTrack(t)
  if not stack then
    return nil
  end
  local k = known[stack]
  if k == nil then
    k = M.hand(stack)
    if k == "" then
      k = own_name(stack)
    end
    if k == "none" or STOP[k] then
      k = false
    elseif not k or THROUGH[k] then
      k = inherited(stack, known) or false
    end
    known[stack] = k
  end
  return k or nil
end
function M.by_name(t, known)
  local k = own_name(t)
  -- a stack keeps its own symbol when the name says no more than that
  if is_stack(t) then
    if k == "bus" or k == "audio" or k == "midi" then
      k = nil
    end
    return k
  end
  return k or inherited(t, known or {}) or r.TrackFX_GetInstrument(t) >= 0 and "midi" or nil
end

-- the parameters of the running theme; none when it is another theme
local theme, index
local function parameters()
  local file = r.GetLastColorThemeFile()
  if
    file == theme
    and index
    and (not index[0] or r.ThemeLayout_GetParameter(index[0]) == "lgIcon0")
  then
    return index[0]
  end
  theme, index = file, {}
  for i = 0, 499 do
    local name = r.ThemeLayout_GetParameter(i)
    if not name then
      break
    end
    local n = name:match("^lgIcon(%d+)$")
    if n then
      index[tonumber(n)] = i
    end
  end
  return index[0]
end

-- looks at all tracks: about 1 ms for 200. Only the picture changes, so it goes on while REAPER
-- records
function M.update()
  if not parameters() then
    return
  end
  local on, n, known, changed, above = M.on(), {}, {}, false, nil
  for i = 0, math.min(TRACKS, r.CountTracks(0)) - 1 do
    local t = r.GetTrack(0, i)
    local k = M.hand(t)
    if k == "" then
      k = on and M.by_name(t, known)
    end
    n[i] = N.number[k] or 0
    if r.GetMediaTrackInfo_Value(t, "I_FREEZECOUNT") > 0 then
      n[i] = n[i] | FROZEN
    end
    if r.IsTrackVisible(t, false) then
      -- the track above it is the header of its stack
      if above and r.GetParentTrack(t) == above then
        n[i] = n[i] | FIRST
      end
      above = t
    end
  end
  for p = 0, TRACKS // PER - 1 do
    if index[p] then
      local v = 0
      for s = 0, PER - 1 do
        v = v | (n[p * PER + s] or 0) << BITS * s
      end
      local _, _, old = r.ThemeLayout_GetParameter(index[p])
      if old ~= v then
        r.ThemeLayout_SetParameter(index[p], v, false)
        changed = true
      end
    end
  end
  if changed then
    r.TrackList_AdjustWindows(false)
  end
end

-- Turns the pictures that the user has just picked in REAPER's window into our own choice. "Just
-- picked" means: the track had another picture at the last
-- look, and the user has done something since then that can be undone, and has not gone back in the
-- undo list. After opening a project there is nothing to
-- undo, and a new or pasted track was not there at the last look.
-- track -> its picture at the last look; nil: there was no look yet
local before
local function adopt(acted)
  -- recording: later
  if r.GetPlayState() & 4 ~= 0 then
    return
  end
  -- with another theme the picture belongs there
  if not parameters() then
    before = nil
    return
  end
  acted = acted and before and r.Undo_CanUndo2(0) and not r.Undo_CanRedo2(0)
  local now, picked = {}, {}
  for i = 0, r.CountTracks(0) - 1 do
    local t = r.GetTrack(0, i)
    local id, own = r.GetTrackGUID(t), native(t) or false
    now[id] = own
    if acted and own and before[id] ~= nil and before[id] ~= own then
      picked[#picked + 1] = t
      now[id] = false
    end
  end
  before = now
  if #picked == 0 then
    return
  end
  r.Undo_BeginBlock2(0)
  -- the block has to end in any case
  pcall(function()
    for _, t in ipairs(picked) do
      M.set_hand(t, (M.hand(t)))
    end
  end)
  r.Undo_EndBlock2(0, "ReaPertino: Choose track icon", -1)
end

-- the check mark in the menu
function M.show_switch()
  local id = r.NamedCommandLookup("_RSREAPERTINO_ICONS_BY_NAME")
  local want = M.on() and 1 or 0
  if id ~= 0 and r.GetToggleCommandState(id) ~= want then
    r.SetToggleCommandState(0, id, want)
    r.RefreshToolbar2(0, id)
  end
end
function M.switch()
  r.SetExtState("ReaPertino", SWITCH, M.on() and "0" or "1", true)
  M.show_switch()
  M.update()
end

-- The helper says every two seconds at the latest that it is alive: "start time/last look". A
-- command started without it (install.py --no-startup) becomes
-- the helper itself, or its symbols would stay as they are for the next project.
function M.owner()
  return r.GetExtState("ReaPertinoLive", KEY):match("^[^/]*")
end
function M.running()
  local last = tonumber(r.GetExtState("ReaPertinoLive", KEY):match("/(.+)$"))
  -- longer than the longest pause after an error
  return last ~= nil and r.time_precise() - last < 70
end
function M.ensure()
  if M.running() then
    return
  end
  -- the same command again: ends this one and starts anew, without a question
  r.set_action_options(3)
  local token = M.run()
  r.atexit(function()
    if M.owner() == token then
      r.DeleteExtState("ReaPertinoLive", KEY, false)
    end
  end)
end
function M.run()
  local token = string.format("%.6f", r.time_precise())
  local function sign()
    r.SetExtState("ReaPertinoLive", KEY, token .. "/" .. r.time_precise(), false)
  end
  sign() -- a copy that runs already ends
  local due, sweep, pause, project, state, tracks, file, on = 0, 0, 1
  local function look() -- returns true to go on
    if M.owner() ~= token then
      return false
    end
    local now = r.time_precise()
    if now < due then
      return true
    end
    due = now + 0.1
    local p, f, o = r.EnumProjects(-1), r.GetLastColorThemeFile(), M.on()
    local s, c = r.GetProjectStateChangeCount(p), r.CountTracks(p)
    -- every change by the user counts the state up. Changes by other scripts may not, so there is a
    -- look every two seconds as well
    if p ~= project or s ~= state or c ~= tracks or f ~= file or o ~= on or now >= sweep then
      local acted = s ~= state
      if p ~= project then
        before = nil
      end
      project, state, tracks, file, on, sweep = p, s, c, f, o, now + 2
      sign()
      M.show_switch()
      adopt(acted)
      M.update()
      pause = 1
    end
    return true
  end
  -- all start scripts share one Lua state: an error in here must never leave this function. It
  -- tries again after 2, 4, 8 ... 60 seconds, without a message
  local function loop()
    local ok, go_on = pcall(look)
    if not ok then
      pause = math.min(60, pause * 2)
      due = r.time_precise() + pause
      sweep = 0
    end
    if not ok or go_on then
      r.defer(loop)
    end
  end
  loop()
  return token
end
return M
