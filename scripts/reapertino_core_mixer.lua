-- The mixer: moving the plug-in under the mouse, the empty slots for MIDI effects and the
-- instrument.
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
  local plugins = core.load_script("reapertino_plugins.lua")
  local why_not = plugins.frozen(track)
  if why_not then
    core.show_hint(why_not)
    return
  end

  local target
  plugin = moved_just_now(track, place) or plugin
  plugin, target = plugins.slots.past_neighbour(track, plugin, direction)
  local guid = r.TrackFX_GetFXGUID(track, plugin)
  if not target then
    core.suppress_undo_step()
    note_move(guid, place)
    return
  end
  core.undo_step(direction < 0 and "Move plug-in up" or "Move plug-in down", function()
    local MOVE = true
    r.TrackFX_CopyToTrack(track, plugin, track, target, MOVE)
    plugins.slots.settle(track)
  end)
  note_move(guid, place)
end

-- ---------------- Empty slots ----------------

-- A click on "MIDI FX" or "Instrument" in the mixer: the same menu as in the Inspector. The new
-- plug-in goes to its slot. instrument: true or false
function L.fill_slot(instrument)
  core.suppress_undo_step()
  local x, y = r.GetMousePosition()
  local track, thing = r.GetThingFromPoint(x, y)
  if not track or not thing:find("^mcp") then
    return
  end
  local plugins = core.load_script("reapertino_plugins.lua")
  local why_not = plugins.frozen(track)
  if why_not then
    core.show_hint(why_not)
    return
  end

  local chosen
  local function choose(plugin)
    chosen = plugin
  end
  local menu = instrument and plugins.menu(true, choose) or plugins.midi_effect_menu(choose)
  local text, actions = core.load_script("reapertino_menu_text.lua")(menu)
  gfx.x, gfx.y = x, y
  local action = actions[math.floor(gfx.showmenu(text))]
  if not action or not r.ValidatePtr2(0, track, "MediaTrack*") then
    return
  end
  action()
  core.undo_step("Insert " .. chosen.short, function()
    -- behind the MIDI effects that are there, so in front of the instrument
    local place = plugins.slots.places(track).midi_effects
    local index = plugins.slots.add(track, chosen.name, place)
    if not index then
      core.show_hint(chosen.short .. " could not be loaded")
      return false
    end
    local SHOW_WINDOW = 3
    r.TrackFX_Show(track, index, SHOW_WINDOW)
  end)
end

-- Puts the plug-ins of the selected tracks into their slots, of all tracks when none is selected
function L.sort_plugins()
  local slots = core.load_script("reapertino_plugins.lua").slots
  if not reapertino_compat.lists_tell_rows then
    core.show_hint("Slots for plug-ins need REAPER 7.75 or newer")
    return
  elseif not slots.on() then
    core.show_hint("The option for empty slots in FX lists is switched off, see the manual")
    return
  end
  local tracks = core.selected_tracks()
  if #tracks == 0 then
    tracks = core.all_tracks()
  end
  local changed = false
  core.undo_step("Sort plug-ins", function()
    for _, track in ipairs(tracks) do
      changed = slots.sort(track) or changed
    end
    return changed
  end)
end

-- ---------------- Channel strip settings ----------------

-- all settings of a folder and the folders in it as one list, in the order of the menus
local function add_settings(folder, list)
  for _, entry in ipairs(folder) do
    if entry.sub then
      add_settings(entry.sub, list)
    else
      list[#list + 1] = entry
    end
  end
  return list
end

-- the place of the setting that the track has, nil without one or when its file is gone
local function place_of_setting(track, settings, plugins)
  local file, name = plugins.setting_of(track)
  if name == "" then
    return nil
  end
  local same_name
  for i, setting in ipairs(settings) do
    if setting.file == file then
      return i
    end
    if setting.name == name then
      same_name = same_name or i
    end
  end
  return same_name
end

-- the next (1) or previous (-1) setting for the focused track. After the last one comes the first
function L.step_setting(direction)
  local track = core.focused_selected_track()
  if not track then
    return
  end
  local plugins = core.load_script("reapertino_plugins.lua")
  local settings = add_settings(plugins.settings(), {})
  if #settings == 0 then
    local library = L.library_name()
    core.show_hint("There are no channel strip settings yet. The " .. library .. " saves them")
    return
  end
  local why_not = plugins.frozen(track)
  if why_not then
    core.show_hint(why_not)
    return
  end
  -- without a setting: the first one, or the last one
  local place = place_of_setting(track, settings, plugins) or (direction > 0 and 0 or 1)
  local setting = settings[(place - 1 + direction) % #settings + 1]
  core.undo_step("Channel strip setting " .. setting.name, function()
    local loaded, _, hint = plugins.load(track, setting.file)
    if not loaded then
      hint = "REAPER cannot read the setting " .. setting.name
    end
    if hint then
      core.show_hint(hint)
    end
    return loaded
  end)
end
