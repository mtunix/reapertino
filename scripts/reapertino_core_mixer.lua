-- The mixer: moving the plug-in under the mouse.
-- Part of reapertino_core.lua.
--
-- REAPER draws the lists of plug-ins in the mixer itself. A script can only ask what is under the
-- mouse and change the plug-ins of the track.
local L, core = ...
local r = reaper

local LIVE = core.LIVE

-- ---------------- The plug-in under the mouse ----------------

-- What is under the mouse, as REAPER writes it. In a list of plug-ins that is "mcp.fxlist 2 fx:1":
-- the row of the list, also when it is scrolled, and the plug-in in it. A free row has no "fx:"
local function thing_at_mouse()
  local x, y = r.GetMousePosition()
  local track, what = r.GetThingFromPoint(x, y)
  if not track or not what:find("^mcp%.fxlist") then
    return nil
  end
  local plugin = tonumber(what:match(" fx:(%d+)$"))
  return track, plugin, ("%d,%d %s"):format(x, y, what)
end

-- the index of a plug-in now, nil when it is not on this track any more
local function index_of(track, guid)
  for i = 0, r.TrackFX_GetCount(track) - 1 do
    if r.TrackFX_GetFXGUID(track, i) == guid then
      return i
    end
  end
end

-- ---------------- Moving it ----------------

-- The key pressed again right after a move: the plug-in is one place further, and its neighbour is
-- under the mouse now. While the mouse rests and nothing else happens the command goes on with the
-- first one, else every second press would take the move back
local SAME_MOVE = 2 -- seconds
-- time, changes in the project so far, GUID of the plug-in, place of the mouse and what it is on
local MOVED = "MovedPlugin"

local function project_changes()
  return r.GetProjectStateChangeCount(0)
end

local function moved_just_now(track, place)
  local note = r.GetExtState(LIVE, MOVED)
  local time, changes, guid, last_place = note:match("^(%S+) (%d+) (%S+) (.+)$")
  if
    not time
    or last_place ~= place
    or tonumber(changes) ~= project_changes()
    or r.time_precise() - tonumber(time) > SAME_MOVE
  then
    return nil
  end
  return index_of(track, guid)
end

local function note_move(guid, place)
  local note = ("%.3f %d %s %s"):format(r.time_precise(), project_changes(), guid, place)
  r.SetExtState(LIVE, MOVED, note, false)
end

-- Moves the plug-in under the mouse by one place: -1 up, 1 down. Nothing happens at the end of the
-- list, on a free row and anywhere else
function L.move_plugin(direction)
  local track, plugin, place = thing_at_mouse()
  if track and not reapertino_compat.lists_tell_rows then
    core.show_hint("Moving plug-ins needs REAPER 7.75 or newer")
    return
  end
  if not plugin then
    core.suppress_undo_step()
    return
  end
  local why_not = core.load_script("reapertino_plugins.lua").frozen(track)
  if why_not then
    core.show_hint(why_not)
    return
  end

  plugin = moved_just_now(track, place) or plugin
  local guid = r.TrackFX_GetFXGUID(track, plugin)
  local target = plugin + direction
  if target < 0 or target >= r.TrackFX_GetCount(track) then
    core.suppress_undo_step()
    note_move(guid, place)
    return
  end
  core.undo_step(direction < 0 and "Move plug-in up" or "Move plug-in down", function()
    local MOVE = true
    r.TrackFX_CopyToTrack(track, plugin, track, target, MOVE)
  end)
  note_move(guid, place)
end
