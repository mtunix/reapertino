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
-- brought back to its ReaEQ, see "Staying behind it".
--
-- Everything here is about the plug-ins of the track itself. A ReaEQ inside a container has no
-- Analyzer.
local r = reaper
local Analyzer = {}

local NAME, FILE = "JS:ReaPertino/reapertino_analyzer.jsfx", "reapertino_analyzer.jsfx"
local SHOWN_NAME = "Analyzer" -- in the lists of REAPER, where its own name is too long
-- Projects contain this key: "{GUID of the Analyzer} {GUID of its ReaEQ}", one pair in each line
local LINKS_KEY = "P_EXT:reapertino_analyzer"
-- for TrackFX_AddByName: -1000 is the first place, -1001 the second ...
local FIRST_PLACE = -1000
local PLAYING, RECORDING = 1, 4 -- bits of GetPlayState
local SILENCE = 0.0001 -- a peak: -80 dB
local LONGEST_FADE = 5 -- seconds that a move waits for silence after Stop
local LOOK_AGAIN_AFTER = 0.5 -- seconds, while a move waits for silence

-- What tells which plug-in it is: the name of its file. REAPER has none for one that is offline, but
-- the name that the plug-in had at first
function Analyzer.identity(track, fx)
  local ok, ident = r.TrackFX_GetNamedConfigParm(track, fx, "fx_ident")
  if ok and ident ~= "" then
    return ident
  end
  local _, name = r.TrackFX_GetNamedConfigParm(track, fx, "original_name")
  return name or ""
end

-- text: the name of its file or the name it calls itself
function Analyzer.is_analyzer(text)
  return text:find(FILE, 1, true) ~= nil or text:find("^JS: Analyzer %(ReaPertino%)") ~= nil
end

-- Is this plug-in an Analyzer, also one that is offline or not installed here? fx: its number on the
-- track, as in REAPER's TrackFX functions
function Analyzer.is_ours(track, fx)
  return Analyzer.is_analyzer(Analyzer.identity(track, fx))
end

local function is_reaeq(track, fx)
  return Analyzer.identity(track, fx):lower():find("reaeq", 1, true) ~= nil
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

local function read_links(track)
  local links = {}
  local _, text = r.GetSetMediaTrackInfo_String(track, LINKS_KEY, "", false)
  for analyzer, reaeq in text:gmatch("({%S+}) ({%S+})") do
    links[analyzer] = reaeq
  end
  return links
end

-- The pairs this script has seen: GUID of an Analyzer -> GUID of its ReaEQ. After Undo the ones in
-- the track can be missing, because they were written without an undo step
local seen = {}

-- the number of the Analyzer of this ReaEQ, or nil when it is switched off. One that was moved here
-- and belongs to another ReaEQ does not count
function Analyzer.of(track, reaeq)
  local behind = reaeq + 1
  if behind >= r.TrackFX_GetCount(track) or not Analyzer.is_ours(track, behind) then
    return nil
  end
  local analyzer = r.TrackFX_GetFXGUID(track, behind)
  local owner = read_links(track)[analyzer] or seen[analyzer]
  if owner and owner ~= r.TrackFX_GetFXGUID(track, reaeq) then
    return nil
  end
  return behind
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

-- Writes down which Analyzers of this track belong to which ReaEQ. One that is known keeps its ReaEQ,
-- also while it stands at another place
local function write_links(track)
  local links, lines = read_links(track), {}
  for fx = 0, r.TrackFX_GetCount(track) - 1 do
    if Analyzer.is_ours(track, fx) then
      local analyzer = r.TrackFX_GetFXGUID(track, fx)
      local reaeq = links[analyzer] or seen[analyzer]
      if not reaeq and fx > 0 and is_reaeq(track, fx - 1) then
        reaeq = r.TrackFX_GetFXGUID(track, fx - 1)
      end
      if reaeq then
        seen[analyzer] = reaeq
        lines[#lines + 1] = analyzer .. " " .. reaeq
      end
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
  -- its own one may still stand at another place, see Analyzer.keep_settled. This can move the ReaEQ
  local guid = r.TrackFX_GetFXGUID(track, reaeq)
  Analyzer.settle()
  while r.TrackFX_GetFXGUID(track, reaeq) ~= guid do
    reaeq = (reaeq + 1) % r.TrackFX_GetCount(track)
  end
  if Analyzer.of(track, reaeq) then
    return true
  end
  local fx = r.TrackFX_AddByName(track, NAME, false, FIRST_PLACE - (reaeq + 1))
  if fx < 0 then
    return false
  end
  r.TrackFX_SetNamedConfigParm(track, fx, "renamed_name", SHOWN_NAME)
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
-- There are two ways to put one back, and each has its price:
--
--   REAPER's functions for plug-ins   nobody hears it, also while the project plays. But each makes an
--                                     undo step. Only inside of an undo step of ours: Analyzer.settle
--   writing the state of the track    makes no undo step, so it can follow a move by the user. But the
--                                     plug-ins behind the place begin anew: a delay loses its sound, a
--                                     synthesizer its notes. Only while nothing plays and the track is
--                                     silent: Analyzer.keep_settled. Now and then a block of
--                                     the track is missing too, whatever plug-ins it has
--
-- Until then the Analyzer stands at the wrong place, and its switch looks as if it were off.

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
      -- "PARALLEL" stands in front of "BYPASS", which every plug-in has; "WAK" is its last line,
      -- but for the wish for a slot in the mixer
      if line:match("^%s*PARALLEL ") or line:match("^%s*BYPASS ") then
        first = first or i
      elseif line:match("^%s*WAK ") and first then
        local has_wish = lines[i + 1] and lines[i + 1]:match("^%s*FX_SLOT_HINT ")
        plugins[#plugins + 1] = { first, has_wish and i + 1 or i }
        first = nil
      end
    end
  end
  return plugins
end

-- The lines inside of an FX chain, without the Analyzers in it and without those for which
-- is_unwanted(line with the name of its file) is true
function Analyzer.leave_out(lines, is_unwanted)
  local dropped = {}
  for _, plugin in ipairs(find_plugins(lines, 0)) do
    local is_ours = false
    for i = plugin[1], plugin[2] do
      local is_name = lines[i]:match("^%s*<JS ")
      is_ours = is_ours or is_name and (lines[i]:find(FILE, 1, true) or is_unwanted(lines[i]))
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
  local text = '<JS ReaPertino/%s "%s"\n0\n>\nFLOATPOS 0 0 0 0\nFXID %s\nWAK 0 0'
  return "BYPASS 0 0 0\n" .. text:format(FILE, SHOWN_NAME, r.genGuid(""))
end

-- plan: the numbers of the Analyzers that stay, and of the plug-ins behind which a new one comes:
-- {stays = {[fx] = true}, add_behind = {[fx] = true}}
local function write_state(track, plan)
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
    if Analyzer.is_ours(track, i - 1) and not plan.stays[i - 1] then
      for line = plugin[1], plugin[2] do
        dropped[line] = true
      end
    end
    if plan.add_behind[i - 1] then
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

-- What is not in order. An Analyzer that is known follows its ReaEQ, also to another track, and goes
-- when the ReaEQ is gone. One that is not known is a copy: it belongs to the ReaEQ it stands behind,
-- else it goes.
-- -> plans: for each track with an Analyzer {stays, add_behind, see write_state; is_untidy; is_new:
--      it has pairs that are not written down}
--    strays: those at the wrong place: {track, fx, place = {track, fx} of the ReaEQ or nil: it goes}
local function survey()
  local plans, strays = {}, {}
  local function plan_of(track)
    plans[track] = plans[track] or { stays = {}, add_behind = {} }
    return plans[track]
  end
  each_track(function(track)
    local links
    for fx = 0, r.TrackFX_GetCount(track) - 1 do
      if Analyzer.is_ours(track, fx) then
        links = links or read_links(track)
        local plan = plan_of(track)
        local before = fx > 0 and is_reaeq(track, fx - 1) and r.TrackFX_GetFXGUID(track, fx - 1)
        local analyzer = r.TrackFX_GetFXGUID(track, fx)
        local reaeq = links[analyzer] or seen[analyzer]
        seen[analyzer] = reaeq or before or nil
        if before and (before == reaeq or not reaeq) then
          plan.stays[fx] = true
          plan.is_new = plan.is_new or not links[analyzer]
        else
          plan.is_untidy = true
          strays[#strays + 1] = { track = track, fx = fx, reaeq = reaeq }
        end
      end
    end
  end)
  if #strays == 0 then
    return plans, strays
  end

  local places = find_all_reaeqs()
  for _, stray in ipairs(strays) do
    local place = place_of(places, stray.reaeq, stray.track)
    if place and not is_frozen(place.track) then
      local plan, behind = plan_of(place.track), place.fx + 1
      local has_one = plan.stays[behind] or plan.add_behind[place.fx]
      -- as for the switch: nothing may come between two parallel plug-ins
      local is_free = behind >= r.TrackFX_GetCount(place.track)
        or not is_parallel(place.track, behind)
      if not has_one and is_free then
        plan.add_behind[place.fx], plan.is_untidy = true, true
        stray.place = place
      end
    end
  end
  return plans, strays
end

local function write_new_links(plans)
  for track, plan in pairs(plans) do
    if plan.is_untidy or plan.is_new then
      write_links(track)
    end
  end
end

-- Puts every Analyzer of the project right behind its ReaEQ again. Call it inside of an undo step
-- that moves, copies or removes plug-ins
function Analyzer.settle()
  local plans, strays = survey()
  while #strays > 0 do
    local stray, before = strays[1], #strays
    local place = stray.place
    if place then
      local to = place.fx + 1
      if place.track == stray.track and stray.fx < place.fx then
        to = place.fx -- the ReaEQ moves up when the Analyzer in front of it is gone
      end
      r.TrackFX_CopyToTrack(stray.track, stray.fx, place.track, to, true)
    else
      r.TrackFX_Delete(stray.track, stray.fx)
    end
    write_new_links(plans)
    -- all numbers have changed
    plans, strays = survey()
    if #strays >= before then
      break -- REAPER did not do it
    end
  end
  write_new_links(plans)
end

-- Would somebody hear it when the state of these tracks is written? After Stop echoes fade out, but
-- somebody may also play through a track all the time
local waits_since = nil -- the project stands still, but the tracks still sound since then
local function is_quiet(plans)
  if r.GetPlayState() & (PLAYING | RECORDING) ~= 0 then
    waits_since = nil
    return false
  end
  local now = r.time_precise()
  waits_since = waits_since or now
  if now - waits_since > LONGEST_FADE then
    return true
  end
  for track, plan in pairs(plans) do
    local is_heard = r.Track_GetPeakInfo(track, 0) > SILENCE
      or r.Track_GetPeakInfo(track, 1) > SILENCE
    if plan.is_untidy and is_heard then
      return false -- somebody plays on it, or something fades away
    end
  end
  return true
end

-- A project that was only opened, or saved like this, must not ask to be saved
local function may_change_project()
  local _, undo_memory = r.get_config_var_string("undomaxmem")
  return r.IsProjectDirty(0) ~= 0 or undo_memory == "0" -- without undo REAPER does not tell it
end

-- For scripts that run on: the same as Analyzer.settle, but by itself after the user has moved
-- plug-ins with REAPER, and without an undo step. It waits until nobody can hear it.
-- True when something was changed
local settled = { project = nil, changes = nil }
local look_again = nil -- something waits: the time of the next look
function Analyzer.keep_settled()
  local project, changes = r.EnumProjects(-1), r.GetProjectStateChangeCount(0)
  local is_same = project == settled.project and changes == settled.changes
  if is_same and (not look_again or r.time_precise() < look_again) then
    return false
  end
  -- first, so that an error is not repeated
  settled.project, settled.changes, look_again = project, changes, nil
  if not is_same then
    waits_since = nil
  end

  local plans, strays = survey()
  if not may_change_project() then
    return false
  end
  if #strays == 0 then
    write_new_links(plans)
    return false
  end
  if not is_quiet(plans) then
    look_again = r.time_precise() + LOOK_AGAIN_AFTER
    return false
  end
  local is_changed = false
  for track, plan in pairs(plans) do
    if plan.is_untidy and write_state(track, plan) then
      is_changed = true
    end
  end
  write_new_links(plans)
  return is_changed
end

return Analyzer
