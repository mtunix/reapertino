-- The window Live Loops: fills, moves and empties cells, and the menus. Each change of the project
-- is one undo step. Loaded by reapertino_panel_live.lua, which hands over its table.
local panel = ...
local r = reaper
local ui, engine = panel.ui, panel.engine
local grid = engine.grid
local commands = {}
panel.commands = commands

local LIVE = "ReaPertinoLive"

-- ---------------- Filling cells ----------------

-- Puts a new cell there. track nil: onto a new track. The old cell goes
local function put(track, scene, cell, why)
  if not cell then
    ui.say(why, true)
    return false
  end
  why = track and (grid.why_not(track) or grid.loops().why_not(track, cell))
  if why then
    ui.say(why, true)
    return false
  end
  ui.change("Add cell " .. cell.name, function()
    track = track or grid.loops().add_track(cell)
    engine.put(track, scene, cell)
  end)
  if not engine.link.find(track) then
    ui.say(engine.NO_EFFECT, true)
  end
  return true
end

function commands.add_region(track, scene)
  local item = ui.hidden_regions.selected(1)[1]
  if not item then
    ui.say("Select an audio region first.", true)
    return
  end
  put(track, scene, grid.from_region(item))
end

function commands.choose_file(track, scene)
  local ok, path = r.GetUserFileNameForRead("", "Sound for the cell", "")
  if ok then
    put(track, scene, grid.from_file(path))
  end
end

-- Files from a file manager: into the cells to the right of the mouse, or below the tracks each onto
-- a track of its own
function commands.take_dropped_files()
  local count, path = gfx.getdropfile(0)
  if count <= 0 then
    return
  end
  local paths = {}
  while count > 0 do
    paths[#paths + 1] = path
    count, path = gfx.getdropfile(#paths)
  end
  gfx.getdropfile(-1)
  commands.drop_files(paths, panel.place_at(gfx.mouse_x, gfx.mouse_y))
end

function commands.drop_files(paths, place)
  if not place then
    return
  end
  for i, path in ipairs(paths) do
    local scene = place.track and place.scene + i - 1 or place.scene
    if scene > grid.SCENES or not put(place.track, scene, grid.from_file(path)) then
      return
    end
  end
end

-- What reapertino_panel_library_carry.lua has left: the loop, and x and y on the screen. A line for
-- each field: name, the first letter of its type, value
function commands.take_dropped_loop()
  local text = r.GetExtState(LIVE, "dropped")
  if text == "" then
    return
  end
  r.DeleteExtState(LIVE, "dropped", false)
  local loop = {}
  for name, kind, value in text:gmatch("(%w+)=(%l):([^\n]*)") do
    if kind == "n" then
      loop[name] = tonumber(value)
    elseif kind == "b" then
      loop[name] = value == "true"
    else
      loop[name] = value
    end
  end
  local place = panel.place_at(gfx.screentoclient(loop.x, loop.y))
  if place then
    put(place.track, place.scene, grid.from_loop(loop))
  end
end

-- ---------------- Changing cells ----------------

function commands.delete(track, scene)
  ui.change("Delete cell", function()
    engine.put(track, scene, nil)
  end)
end

-- A cell was dragged to another place. is_copy: it stays where it was as well
function commands.drop(carried, place, is_copy)
  if not place or not r.ValidatePtr2(0, carried.track, "MediaTrack*") then
    return
  end
  if place.track == carried.track and place.scene == carried.scene then
    return
  end
  local why = place.track
    and (grid.why_not(place.track) or grid.loops().why_not(place.track, carried.cell))
  if why then
    ui.say(why, true)
    return
  end
  ui.change((is_copy and "Copy" or "Move") .. " cell " .. carried.cell.name, function()
    local track = place.track or grid.loops().add_track(carried.cell)
    engine.put(track, place.scene, carried.cell)
    if not is_copy then
      engine.put(carried.track, carried.scene, nil)
    end
  end)
end

-- ---------------- Menus ----------------

function commands.open_cell_menu(track, scene)
  local cell, state = grid.cells(track)[scene], engine.cell_state(track, scene)
  local why = grid.why_not(track)
  local has_region = #ui.hidden_regions.selected(1) > 0
  local menu = {}
  if cell then
    menu[1] = {
      state and "Stop" or "Start",
      function()
        engine.click(track, scene)
      end,
      off = why ~= nil,
    }
    menu[2] = { "-" }
  end
  menu[#menu + 1] = {
    "Add Selected Region",
    function()
      commands.add_region(track, scene)
    end,
    off = why ~= nil or not has_region,
  }
  menu[#menu + 1] = {
    "Add File...",
    function()
      commands.choose_file(track, scene)
    end,
    off = why ~= nil,
  }
  if cell then
    menu[#menu + 1] = { "-" }
    menu[#menu + 1] = {
      "Delete",
      function()
        commands.delete(track, scene)
      end,
    }
  end
  ui.menu(menu)
end

function commands.open_quantize_menu(x, y)
  local menu = {}
  for i, choice in ipairs(engine.QUANTIZE) do
    menu[i] = {
      choice.name,
      function()
        panel.set_quantize(choice.name)
      end,
      on = choice.name == engine.quantize,
    }
  end
  ui.menu(menu, x, y)
end
