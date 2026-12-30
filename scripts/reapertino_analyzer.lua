-- The Analyzer: the effect of ours that stands right behind a ReaEQ and hears what comes out of it,
-- so that the Smart Controls can draw the sound behind the curve (effects/reapertino_analyzer.jsfx).
-- This file puts it there, takes it away and keeps it there. What it hears is read in
-- reapertino_analyzer_ear.lua.
--
-- For the user it is a switch of the ReaEQ and no plug-in, so every list of plug-ins leaves it out:
--
--   local Analyzer = dofile(HERE .. "reapertino_analyzer.lua")
--   if not Analyzer.is_ours(track, fx) then ... end
--
-- WHICH ONE BELONGS TO WHICH REAEQ is kept in the track, as pairs of GUIDs. The place alone is not
-- enough: REAPER moves and deletes a ReaEQ without its Analyzer. And the GUIDs alone are not enough:
-- a copy has new ones. So a copy belongs to the ReaEQ it stands behind, and one that is known is
-- brought back to its ReaEQ, see Analyzer.settle.
--
-- Everything here is about the plug-ins of the track itself. A ReaEQ inside a container has no
-- Analyzer.
local r = reaper
local Analyzer = {}

local NAME, FILE = "JS:ReaPertino/reapertino_analyzer.jsfx", "reapertino_analyzer.jsfx"
-- Projects contain this key: "{GUID of the Analyzer} {GUID of its ReaEQ}", one pair in each line
local LINKS_KEY = "P_EXT:reapertino_analyzer"
-- for TrackFX_AddByName: -1000 is the first place, -1001 the second ...
local FIRST_PLACE = -1000
local RECORDING = 4 -- a bit of GetPlayState

-- What tells which plug-in it is: the name of its file. REAPER has none for one that is offline, but
-- the name that the plug-in had at first
local function identity(track, fx)
  local ok, ident = r.TrackFX_GetNamedConfigParm(track, fx, "fx_ident")
  if ok and ident ~= "" then
    return ident
  end
  local _, name = r.TrackFX_GetNamedConfigParm(track, fx, "original_name")
  return name or ""
end

-- text: the name of its file or the name it calls itself
function Analyzer.is_analyzer(text)
  return text:find(FILE, 1, true) ~= nil or text:find("^JS: ReaPertino Analyzer") ~= nil
end

-- Is this plug-in an Analyzer, also one that is offline or not installed here? fx: its number on the
-- track, as in REAPER's TrackFX functions
function Analyzer.is_ours(track, fx)
  return Analyzer.is_analyzer(identity(track, fx))
end

local function is_reaeq(track, fx)
  return identity(track, fx):lower():find("reaeq", 1, true) ~= nil
    and not Analyzer.is_ours(track, fx)
end

-- the numbers of the plug-ins that the user has put on the track, in their order
function Analyzer.plugins_of_user(track)
  local plugins = {}
  for fx = 0, r.TrackFX_GetCount(track) - 1 do
    if not Analyzer.is_ours(track, fx) then
      plugins[#plugins + 1] = fx
    end
  end
  return plugins
end

-- ---------------- The switch of a ReaEQ ----------------

local function is_frozen(track)
  return r.GetMediaTrackInfo_Value(track, "I_FREEZECOUNT") > 0
end

-- does this plug-in get the same sound as the one in front of it?
local function is_parallel(track, fx)
  local ok, parallel = r.TrackFX_GetNamedConfigParm(track, fx, "parallel")
  return ok and parallel ~= "0" and parallel ~= ""
end

-- the number of the Analyzer of this ReaEQ, or nil when it is switched off
function Analyzer.of(track, reaeq)
  local behind = reaeq + 1
  if behind < r.TrackFX_GetCount(track) and Analyzer.is_ours(track, behind) then
    return behind
  end
end

-- why the switch of this ReaEQ cannot be used, or nil
function Analyzer.why_not(track, reaeq)
  if is_frozen(track) then
    return "This track is frozen. Unfreeze it first."
  end
  local count = r.TrackFX_GetCount(track)
  if reaeq >= count then
    return "The Analyzer does not work inside of a container."
  end
  local next_one = (Analyzer.of(track, reaeq) or reaeq) + 1
  -- it would play along with the Analyzer instead of with the ReaEQ, and sound different
  if next_one < count and is_parallel(track, next_one) then
    return "The Analyzer cannot stand between this ReaEQ and a plug-in that runs parallel to it."
  end
  return nil
end

local function read_links(track)
  local links = {}
  local _, text = r.GetSetMediaTrackInfo_String(track, LINKS_KEY, "", false)
  for analyzer, reaeq in text:gmatch("({%S+}) ({%S+})") do
    links[analyzer] = reaeq
  end
  return links
end

-- keeps the pairs whose Analyzer stands behind its ReaEQ now
local function write_links(track)
  local lines = {}
  for fx = 0, r.TrackFX_GetCount(track) - 2 do
    if Analyzer.of(track, fx) and is_reaeq(track, fx) then
      local analyzer, reaeq = r.TrackFX_GetFXGUID(track, fx + 1), r.TrackFX_GetFXGUID(track, fx)
      lines[#lines + 1] = analyzer .. " " .. reaeq
    end
  end
  local text = table.concat(lines, "\n")
  local _, old = r.GetSetMediaTrackInfo_String(track, LINKS_KEY, "", false)
  if text ~= old then
    r.GetSetMediaTrackInfo_String(track, LINKS_KEY, text, true)
  end
end

-- Call both inside of an undo step. False: the effect is not installed
function Analyzer.switch_on(track, reaeq)
  if Analyzer.of(track, reaeq) then
    return true
  end
  local fx = r.TrackFX_AddByName(track, NAME, false, FIRST_PLACE - (reaeq + 1))
  if fx < 0 then
    return false
  end
  -- REAPER can be set to open the window of every new plug-in
  r.TrackFX_SetOpen(track, fx, false)
  write_links(track)
  return true
end

function Analyzer.switch_off(track, reaeq)
  local fx = Analyzer.of(track, reaeq)
  if fx then
    r.TrackFX_Delete(track, fx)
  end
  write_links(track)
end

-- ---------------- Staying behind it ----------------
-- Every function of REAPER that moves a plug-in makes an undo step of its own. After a move by the
-- user there would be two, and Undo would only bring the state back that has to be repaired again.
-- The state of a track can be written without a step. REAPER keeps the plug-ins that are the same.

-- The lines of each plug-in in the state of a track: {{first, last}, ...}. chain_depth: 0 when the
-- lines are the inside of an FX chain, nil when the chain has to be found first
local function find_plugins(lines, chain_depth)
  local plugins, depth, first = {}, 0, nil
  for i, line in ipairs(lines) do
    local mark = line:match("^%s*(%S)")
    if mark == "<" then
      depth = depth + 1
      if depth == 2 and line:match("^%s*<FXCHAIN%s*$") then
        chain_depth = depth
      end
    elseif mark == ">" then
      if depth == chain_depth then
        chain_depth = nil
      end
      depth = depth - 1
    elseif depth == chain_depth then
      -- "PARALLEL" stands in front of "BYPASS", which every plug-in has; "WAK" is its last line
      if line:match("^%s*PARALLEL ") or line:match("^%s*BYPASS ") then
        first = first or i
      elseif line:match("^%s*WAK ") and first then
        plugins[#plugins + 1] = { first, i }
        first = nil
      end
    end
  end
  return plugins
end

-- the lines inside of an FX chain, without the Analyzers in it
function Analyzer.leave_out(lines)
  local dropped = {}
  for _, plugin in ipairs(find_plugins(lines, 0)) do
    local is_ours = false
    for i = plugin[1], plugin[2] do
      is_ours = is_ours or lines[i]:match("^%s*<JS ") and lines[i]:find(FILE, 1, true)
    end
    for i = plugin[1], is_ours and plugin[2] or 0 do
      dropped[i] = true
    end
  end
  local kept = {}
  for i, line in ipairs(lines) do
    if not dropped[i] then
      kept[#kept + 1] = line
    end
  end
  return kept
end

-- a new Analyzer as REAPER writes it into the state of a track
local function new_plugin()
  local text = '<JS ReaPertino/%s ""\n0\n>\nFLOATPOS 0 0 0 0\nFXID %s\nWAK 0 0'
  return "BYPASS 0 0 0\n" .. text:format(FILE, r.genGuid(""))
end

-- wanted: the numbers of the plug-ins that stay, and those behind which a new Analyzer comes:
-- {stays = {[fx] = true}, add_behind = {[fx] = true}}
local function write_state(track, wanted)
  local ok, text = r.GetTrackStateChunk(track, "", false)
  local old_lines = {}
  for line in text:gmatch("[^\n]+") do
    old_lines[#old_lines + 1] = line
  end
  local plugins = find_plugins(old_lines)
  -- not a state as it is known here: better a wrong picture than a broken track
  if not ok or #plugins ~= r.TrackFX_GetCount(track) then
    return false
  end
  local dropped, added = {}, {}
  for i, plugin in ipairs(plugins) do
    if not wanted.stays[i - 1] then
      for line = plugin[1], plugin[2] do
        dropped[line] = true
      end
    end
    if wanted.add_behind[i - 1] then
      added[plugin[2]] = new_plugin()
    end
  end
  local lines = {}
  for i, line in ipairs(old_lines) do
    if not dropped[i] then
      lines[#lines + 1] = line
    end
    lines[#lines + 1] = added[i]
  end
  return r.SetTrackStateChunk(track, table.concat(lines, "\n"), false)
end

local function each_track(fn)
  fn(r.GetMasterTrack(0))
  for i = 0, r.CountTracks(0) - 1 do
    fn(r.GetTrack(0, i))
  end
end

-- GUID of each ReaEQ -> its places {track, fx}. A track template can bring a GUID a second time
local function find_all_reaeqs()
  local places = {}
  each_track(function(track)
    for fx = 0, r.TrackFX_GetCount(track) - 1 do
      if is_reaeq(track, fx) then
        local guid = r.TrackFX_GetFXGUID(track, fx)
        places[guid] = places[guid] or {}
        table.insert(places[guid], { track = track, fx = fx })
      end
    end
  end)
  return places
end

-- where the Analyzer of this ReaEQ has to stand, the own track first; nil: the ReaEQ is gone
local function place_of(places, guid, track)
  local list = places[guid] or {}
  for _, place in ipairs(list) do
    if place.track == track then
      return place
    end
  end
  return list[1]
end

-- The pairs this script has seen: GUID of an Analyzer -> GUID of its ReaEQ. After Undo the ones in
-- the track can be missing, because they were written without an undo step
local seen = {}

-- Puts every Analyzer of the project right behind its ReaEQ again:
--   one that is known follows its ReaEQ, also to another track, and goes when the ReaEQ is gone
--   one that is not known is a copy. It belongs to the ReaEQ it stands behind, else it goes
-- Makes no undo step. True when something was changed
function Analyzer.settle()
  if r.GetPlayState() & RECORDING ~= 0 then
    return false -- the state of a track that records must not be written
  end
  local plans, stray = {}, {}
  each_track(function(track)
    local count = r.TrackFX_GetCount(track)
    local plan = { track = track, stays = {}, add_behind = {} }
    local links
    for fx = 0, count - 1 do
      if not Analyzer.is_ours(track, fx) then
        plan.stays[fx] = true
      else
        links = links or read_links(track)
        local before = fx > 0 and is_reaeq(track, fx - 1) and r.TrackFX_GetFXGUID(track, fx - 1)
        local analyzer = r.TrackFX_GetFXGUID(track, fx)
        local reaeq = links[analyzer] or seen[analyzer]
        seen[analyzer] = reaeq or before or nil
        if before and (before == reaeq or not reaeq) then
          plan.stays[fx] = true
          plan.is_new = plan.is_new or not links[analyzer]
        else
          plan.is_untidy = true
          stray[#stray + 1] = { track = track, reaeq = reaeq }
        end
      end
    end
    plans[track] = plan
  end)

  if #stray > 0 then
    local places = find_all_reaeqs()
    for _, analyzer in ipairs(stray) do
      local place = place_of(places, analyzer.reaeq, analyzer.track)
      if place and not is_frozen(place.track) then
        local plan, behind = plans[place.track], place.fx + 1
        local has_one = Analyzer.of(place.track, place.fx) and plan.stays[behind]
        -- as for the switch: nothing may come between two parallel plug-ins
        local is_free = behind >= r.TrackFX_GetCount(place.track)
          or not is_parallel(place.track, behind)
        if not has_one and is_free then
          plan.add_behind[place.fx], plan.is_untidy = true, true
        end
      end
    end
  end

  local is_changed = false
  for track, plan in pairs(plans) do
    if plan.is_untidy and write_state(track, plan) then
      is_changed = true
    end
    if plan.is_untidy or plan.is_new then
      write_links(track)
    end
  end
  return is_changed
end

-- the same whenever something in the project has changed, for scripts that run on
local settled = { project = nil, changes = nil }
function Analyzer.keep_settled()
  local project, changes = r.EnumProjects(-1), r.GetProjectStateChangeCount(0)
  if project == settled.project and changes == settled.changes then
    return false
  end
  if r.GetPlayState() & RECORDING ~= 0 then
    return false -- when the recording is over
  end
  -- first, so that an error is not repeated
  settled.project, settled.changes = project, changes
  return Analyzer.settle()
end

return Analyzer
