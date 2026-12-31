-- Live Loops: a grid with a row for each track and a column for each scene. A click on a cell starts
-- its loop on the next bar, through the plug-ins of the track. This file is the window: where
-- everything stands, what happens in each round, and what the mouse carries.
--
--   reapertino_panel_live_draw.lua      draws cells, headers of tracks and the row with the scenes
--   reapertino_panel_live_commands.lua  fills, moves and empties cells, the menus
-- Which cells play: reapertino_live_engine.lua. The toolkit for windows: reapertino_ui.lua.
-- How it works and what was measured: docs/development/live-loops.md.
--
-- The keys belong to REAPER here: Space plays and stops the project, and with it the cells.
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
local ui = dofile(HERE .. "reapertino_ui.lua")
ui.em = true
local px, mouse = ui.px, ui.mouse
local floor, max, min = math.floor, math.max, math.min

-- What all parts share
local panel = {
  ui = ui,
  engine = dofile(HERE .. "reapertino_live_engine.lua"),
  tracks = {}, -- the rows, from top to bottom
  first_row = 0, -- rows that are scrolled away
  first_scene = 0, -- columns that are scrolled away
  -- a cell that the mouse carries inside of the grid: {track, scene, cell}
  carried = nil,
  -- a loop is carried here from the Loop Browser
  is_loop_coming = false,
  waves = {}, -- path -> its picture, see LoopBrowser.wave; false: there is none
}
local engine = panel.engine
local grid = engine.grid

-- ---------------- Settings ----------------

local SETTINGS = "ReaPertino"
-- What the Loop Browser and this window tell each other, see reapertino_panel_library_carry.lua
local LIVE = "ReaPertinoLive"
local QUANTIZE_KEY = "live_quantize"

function panel.set_quantize(name)
  engine.quantize = name
  r.SetExtState(SETTINGS, QUANTIZE_KEY, name, true)
  ui.dirty = true
end
for _, choice in ipairs(engine.QUANTIZE) do
  if choice.name == r.GetExtState(SETTINGS, QUANTIZE_KEY) then
    engine.quantize = choice.name
  end
end

-- ---------------- Sizes, in pixels at 100% ----------------

local BAR_HEIGHT = 26
local ROW_HEIGHT = 46
local FOOT_HEIGHT = 30
local HEAD_WIDTH, LEAST_HEAD_WIDTH = 150, 84
local LEAST_CELL_WIDTH = 74
local BLINK_TIME = 0.28 -- seconds

-- Where everything stands in this pass
local layout = {}
panel.layout = layout

local function update_layout()
  layout.head = px(ui.w < px(420) and LEAST_HEAD_WIDTH or HEAD_WIDTH)
  layout.top = px(BAR_HEIGHT)
  layout.foot = px(FOOT_HEIGHT)
  layout.bottom = max(layout.top, ui.h - layout.foot)
  layout.row = px(ROW_HEIGHT)
  local room = max(1, ui.w - layout.head)
  layout.columns = max(1, min(grid.SCENES, room // px(LEAST_CELL_WIDTH)))
  layout.cell = room // layout.columns
  layout.rows = max(1, (layout.bottom - layout.top) // layout.row)
  panel.first_scene = max(0, min(grid.SCENES - layout.columns, panel.first_scene))
  panel.first_row = max(0, min(#panel.tracks - layout.rows, panel.first_row))
end

-- The place under a point of the window: track (nil: below the last one) and scene. Nothing when it
-- is no place for a cell
function panel.place_at(x, y)
  if x < layout.head or y < layout.top or y >= layout.bottom or x >= ui.w then
    return nil
  end
  local column = (x - layout.head) // layout.cell
  if column >= layout.columns then
    return nil
  end
  local row = (y - layout.top) // layout.row + 1 + panel.first_row
  return { track = panel.tracks[row], scene = column + 1 + panel.first_scene }
end

-- ---------------- The parts ----------------

for _, part in ipairs({ "commands", "draw" }) do
  assert(loadfile(HERE .. "reapertino_panel_live_" .. part .. ".lua"))(panel)
end
local commands, draw = panel.commands, panel.draw

-- ---------------- Drawing ----------------

local function read_tracks()
  local tracks = {}
  for i = 0, r.CountTracks(0) - 1 do
    local track = r.GetTrack(0, i)
    if r.IsTrackVisible(track, false) then
      tracks[#tracks + 1] = track
    end
  end
  panel.tracks = tracks
end

local function answer_wheel()
  if not ui.inside(0, layout.top, ui.w, layout.bottom - layout.top) then
    return
  end
  if mouse.wheel ~= 0 then
    local steps = mouse.wheel > 0 and -1 or 1
    if mouse.shift then
      panel.first_scene = panel.first_scene + steps
    else
      panel.first_row = panel.first_row + steps
    end
  elseif mouse.hwheel ~= 0 then
    panel.first_scene = panel.first_scene + (mouse.hwheel > 0 and 1 or -1)
  end
end

local function draw_all()
  panel.is_blink_on = floor(r.time_precise() / BLINK_TIME) % 2 == 0
  update_layout()
  answer_wheel()
  update_layout()
  ui.note_hit(layout.bottom)
  draw.bar()
  draw.rows()
  draw.foot()
  draw.carried()
  ui.note_draw()
end

-- Everything that is shown, as a text: when it changes the window is drawn again
local function signature()
  read_tracks()
  local parts = { engine.quantize, tostring(panel.is_loop_coming), #panel.tracks }
  local function add(value)
    parts[#parts + 1] = tostring(value)
  end
  for _, track in ipairs(panel.tracks) do
    local _, name = r.GetTrackName(track)
    add(name)
    add(r.GetTrackColor(track))
    add(grid.why_not(track))
    for scene, cell in pairs(grid.cells(track)) do
      add(scene)
      add(cell.name)
      add(cell.beats)
      add(engine.cell_state(track, scene))
      add(panel.waves[cell.path] ~= nil)
    end
    local progress = engine.progress(track)
    add(progress and floor(progress * (layout.cell or 100)))
  end
  if panel.carried then
    add(ui.mouse.x .. " " .. ui.mouse.y)
  end
  if engine.is_waiting() then
    add(floor(r.time_precise() / BLINK_TIME) % 2)
  end
  if panel.is_loop_coming then
    add(table.concat({ r.GetMousePosition() }, " "))
  end
  return table.concat(parts, "\n")
end

-- ---------------- Work in the background ----------------

-- The pictures of the sounds, one after the other
local function make_pictures()
  local browser
  for _, track in ipairs(panel.tracks) do
    for _, cell in pairs(grid.cells(track)) do
      if panel.waves[cell.path] == nil then
        browser = grid.loops()
        local picture = r.file_exists(cell.path) and browser.wave(cell)
        if picture or not r.file_exists(cell.path) then
          panel.waves[cell.path] = picture or false
        else
          browser.build(0.004)
          return
        end
      end
    end
  end
end

-- The Loop Browser looks here whether a loop is dropped into the grid
local function tell_place()
  local place = ""
  if not ui.covered and ui.w > 0 then
    local left, top = gfx.clienttoscreen(0, 0)
    local right, bottom = gfx.clienttoscreen(ui.w, ui.h)
    place = ("%d %d %d %d"):format(
      min(left, right),
      min(top, bottom),
      max(left, right),
      max(top, bottom)
    )
  end
  if r.GetExtState(LIVE, "window") ~= place then
    r.SetExtState(LIVE, "window", place, false)
  end
end

local function step()
  -- the signature is not asked in every round, and a track may be gone since
  read_tracks()
  if panel.carried and not r.ValidatePtr2(0, panel.carried.track, "MediaTrack*") then
    panel.carried = nil
  end
  engine.step()
  if engine.problem then
    ui.say(engine.problem, true)
    engine.problem = nil
  end
  tell_place()
  panel.is_loop_coming = r.GetExtState(LIVE, "carried") == "1"
  commands.take_dropped_loop()
  commands.take_dropped_files()
  make_pictures()
end

r.atexit(function()
  for _, key in ipairs({ "window", "carried", "dropped" }) do
    r.DeleteExtState(LIVE, key, false)
  end
end)

read_tracks()
update_layout()
ui.run({
  name = "live",
  title = "Live Loops",
  command = "LIVE_LOOPS",
  w = 900,
  h = 300,
  dock = 0,
  draw = draw_all,
  signature = signature,
  step = step,
})
