-- The window Live Loops: draws the cells, the headers of the tracks, the bar at the top and the row
-- with the scenes, and answers the mouse there. Loaded by reapertino_panel_live.lua, which hands
-- over its table.
--
-- How a cell looks: dark in the colour of its track while it rests, bright with a white frame and a
-- line for the place while it plays. Its small triangle blinks until it begins, a square until it stops.
local panel = ...
local r = reaper
local ui, engine, commands, layout = panel.ui, panel.engine, panel.commands, panel.layout
local grid, mouse, px, C = engine.grid, ui.mouse, ui.px, ui.c
local floor, max, min = math.floor, math.max, math.min
local draw = {}
panel.draw = draw

local WHITE, BLACK = { 255, 255, 255 }, { 0, 0, 0 }
-- as new audio tracks have it
local AUDIO_COLOR = { 52, 120, 212 }
local GAP = 2 -- pixels around a cell
local TITLE_HEIGHT = 15 -- of a cell
local ICON_WIDTH = 15
local BLINK_ALPHA = 0.25 -- of the icon, in the dark half

local function mix(a, b, share)
  return {
    a[1] + (b[1] - a[1]) * share,
    a[2] + (b[2] - a[2]) * share,
    a[3] + (b[3] - a[3]) * share,
  }
end

local function color_of(track)
  local color = r.GetTrackColor(track)
  if color == 0 then
    return AUDIO_COLOR
  end
  return { r.ColorFromNative(color & 0xFFFFFF) }
end

-- ---------------- Buttons ----------------

-- A flat button. Returns the answer of ui.hit
local function button(id, x, y, w, h, tip, color)
  local answer = ui.hit(id, x, y, w, h, tip)
  ui.box(x, y, w, h, px(4), color or C.sq_btn)
  if answer.held and answer.over then
    ui.box(x, y, w, h, px(4), BLACK, 0.25)
  elseif answer.over then
    ui.box(x, y, w, h, px(4), WHITE, 0.08)
  end
  return answer
end

function draw.bar()
  ui.rect(0, 0, ui.w, layout.top, C.sq_bar)
  ui.rect(0, layout.top - 1, ui.w, 1, C.sq_line)
  local w, h, y = px(84), px(18), px(4)
  local x = ui.w - w - px(8)
  local answer = button("quantize", x, y, w, h, "Where cells start and stop")
  ui.text(engine.quantize, x + px(8), y, w - px(24), h, 11, C.sq_text)
  ui.icon("updown", x + w - px(16), y, px(12), h, 0.75)
  local label = "Quantize Start:"
  if x > px(110) then
    ui.text(label, px(8), y, x - px(14), h, 11, C.sq_dim, "r")
  end
  if answer.press then
    commands.open_quantize_menu(x, y + h)
  end
end

-- ---------------- One cell ----------------

local function draw_wave(cell, x, y, w, h, ink, alpha)
  local wave = panel.waves[cell.path]
  if not wave or not wave.hi or h < 4 then
    return
  end
  local loudest = 0.02
  for i = 1, #wave.hi do
    loudest = max(loudest, wave.hi[i], -wave.lo[i])
  end
  local columns = #wave.hi
  local round_seconds = cell.length > 0 and cell.length or cell.beats
  local file_seconds = max(0.001, wave.length or cell.sound)
  if cell.length == 0 then
    -- the speed of the file stays, the round is as long as its beats now
    round_seconds = cell.beats * 60 / r.Master_GetTempo() * cell.speed
  end
  ui.set(ink, alpha)
  for i = 0, w - 1 do
    local seconds = i / w * round_seconds
    local column = floor((cell.start + seconds) / file_seconds * columns) + 1
    if seconds < cell.sound and column <= columns then
      local top = floor(y + h / 2 * (1 - wave.hi[column] / loudest))
      local bottom = floor(y + h / 2 * (1 - wave.lo[column] / loudest))
      gfx.rect(x + i, top, 1, max(1, bottom - top), 1)
    end
  end
end

local function draw_state_icon(state, x, y, h, is_over)
  local icon, alpha = "lo_play", 0.55
  if state == "stopping" or state == "playing" and is_over then
    icon = "lo_stop"
  end
  if state == "playing" then
    alpha = 1
  elseif state then
    alpha = panel.is_blink_on and 1 or BLINK_ALPHA
  elseif is_over then
    alpha = 1
  end
  ui.icon(icon, x, y, px(ICON_WIDTH), h, alpha)
end

local function draw_cell(track, scene, cell, state, x, y, w, h, is_over)
  local color = color_of(track)
  local is_on = state == "playing" or state == "stopping"
  local ground = mix(C.sq_grid, color, is_on and 0.92 or is_over and 0.5 or 0.4)
  local title = px(TITLE_HEIGHT)
  ui.box(x, y, w, h, px(5), ground)
  local wave_x, wave_w = x + px(4), w - px(8)
  local wave_y, wave_h = y + title, h - title - px(4)
  local ink = mix(color, WHITE, is_on and 0.8 or 0.35)
  draw_wave(cell, wave_x, wave_y, wave_w, wave_h, ink, is_on and 0.95 or 0.8)
  local text_ink = is_on and WHITE or C.sq_text
  draw_state_icon(state, x + px(2), y, title + px(1), is_over)
  local text_x = x + px(ICON_WIDTH + 3)
  ui.text(cell.name, text_x, y, x + w - text_x - px(4), title + px(1), 10, text_ink)
  if is_on then
    local progress = engine.progress(track)
    if progress then
      ui.rect(wave_x + floor(progress * wave_w), wave_y, max(1, px(1)), wave_h, WHITE)
    end
    for _, side in ipairs({
      { x, y, w, 1 },
      { x, y + h - 1, w, 1 },
      { x, y, 1, h },
      { x + w - 1, y, 1, h },
    }) do
      ui.rect(side[1], side[2], side[3], side[4], WHITE, 0.85)
    end
  elseif not r.file_exists(cell.path) then
    ui.text("missing", x, wave_y, w, wave_h, 10, mix(C.latch, WHITE, 0.45), "c")
  end
end

-- An empty place: a click stops the track, so the square shows only while there is something to stop
local function draw_empty(track_state, x, y, w, h, is_over)
  ui.box(x, y, w, h, px(5), C.sq_grid, is_over and 1 or 0.7)
  if track_state then
    ui.icon("lo_stop", x, y, w, h, is_over and 0.9 or 0.2)
  end
end

local function answer_cell(answer, track, scene, cell)
  if answer.right then
    commands.open_cell_menu(track, scene)
  elseif answer.moved and cell and not panel.carried and answer.held and not answer.release then
    panel.carried = { track = track, scene = scene, cell = cell }
  elseif answer.release and panel.carried then
    local carried = panel.carried
    panel.carried = nil
    commands.drop(carried, panel.place_at(mouse.x, mouse.y), mouse.alt)
  elseif answer.click then
    local why = cell and grid.why_not(track)
    if why then
      ui.say(why, true)
    else
      engine.click(track, scene)
    end
  end
end

-- ---------------- Rows ----------------

local function draw_head(track, track_state, y, h)
  local w = layout.head
  ui.rect(0, y, w, h - 1, C.sq_head)
  local has_color = r.GetTrackColor(track) ~= 0
  ui.rect(0, y, px(4), h - 1, has_color and color_of(track) or C.sq_dim)
  local _, name = r.GetTrackName(track)
  local size = px(20)
  local x, button_y = w - size - px(8), y + (h - size) // 2
  local is_quiet = grid.why_not(track) ~= nil
  local ink = is_quiet and C.sq_dim or C.sq_text
  ui.text(name, px(12), y, x - px(18), h, 11, ink)
  if track_state then
    local id = "stop" .. r.GetTrackGUID(track)
    local answer = button(id, x, button_y, size, size, "Stop the cell of this track")
    ui.icon("lo_stop", x, button_y, size, size, 0.95)
    if answer.click then
      engine.stop(track)
    end
  end
end

-- Where something would be dropped now
local function drop_place()
  if panel.carried then
    return panel.place_at(mouse.x, mouse.y)
  elseif panel.is_loop_coming then
    return panel.place_at(gfx.screentoclient(r.GetMousePosition()))
  end
end

local function draw_row(track, y, target)
  local h, gap = layout.row, px(GAP)
  local cells, track_state = grid.cells(track), engine.track_state(track)
  local is_quiet = grid.why_not(track) ~= nil
  local guid = r.GetTrackGUID(track)
  draw_head(track, track_state, y, h)
  for column = 0, layout.columns - 1 do
    local scene = column + 1 + panel.first_scene
    local x = layout.head + column * layout.cell
    local cell = cells[scene]
    local cell_x, cell_y, w, cell_h = x + gap, y + gap, layout.cell - 2 * gap, h - 2 * gap
    local answer = ui.hit("cell" .. scene .. guid, x, y, layout.cell, h)
    if cell then
      local state = engine.cell_state(track, scene)
      draw_cell(track, scene, cell, state, cell_x, cell_y, w, cell_h, answer.over)
    elseif not is_quiet then
      draw_empty(track_state, cell_x, cell_y, w, cell_h, answer.over)
    end
    if target and target.track == track and target.scene == scene then
      ui.box(cell_x, cell_y, w, cell_h, px(5), is_quiet and C.latch or C.accent, 0.45)
    end
    answer_cell(answer, track, scene, cell)
  end
  ui.rect(0, y + h - 1, ui.w, 1, C.sq_line)
end

function draw.rows()
  ui.rect(0, layout.top, ui.w, layout.bottom - layout.top, C.panel)
  ui.clip(0, layout.top, ui.w, layout.bottom - layout.top)
  local target = drop_place()
  local y = layout.top
  -- the last row may be cut
  for row = panel.first_row + 1, #panel.tracks do
    if y >= layout.bottom then
      break
    end
    draw_row(panel.tracks[row], y, target)
    y = y + layout.row
  end
  ui.clip()
  local room = layout.bottom - y
  if target and not target.track and room > px(8) then
    local x = layout.head + (target.scene - 1 - panel.first_scene) * layout.cell
    ui.box(x, y, layout.cell, min(room, layout.row), px(5), C.accent, 0.45)
  end
  if room > px(20) then
    local text = "Drag loops from the Loop Browser or files here: each gets a track of its own."
    ui.text(text, px(12), y, ui.w - px(24), min(room, layout.row), 11, C.sq_dim, "c")
  end
end

-- The cell that the mouse carries
function draw.carried()
  local carried = panel.carried
  if not carried or not mouse.moved then
    return
  end
  local x, y, w, h = mouse.x + px(8), mouse.y + px(4), px(96), px(TITLE_HEIGHT + 3)
  ui.box(x, y, w, h, px(5), mix(BLACK, color_of(carried.track), 0.8), 0.9)
  local name = (mouse.alt and "+ " or "") .. carried.cell.name
  ui.text(name, x + px(5), y, w - px(8), h, 10, WHITE)
end

-- ---------------- Scenes ----------------

-- What the cells of a scene do: "waiting" before "playing", nil when nothing goes on
local function scene_state(scene)
  local found
  for _, track in ipairs(panel.tracks) do
    local state = engine.cell_state(track, scene)
    if state == "waiting" then
      return state
    end
    found = state and "playing" or found
  end
  return found
end

function draw.foot()
  local y, h, gap = layout.bottom, layout.foot, px(4)
  ui.rect(0, y, ui.w, h, C.sq_bar)
  ui.rect(0, y, ui.w, 1, C.sq_line)
  local answer =
    button("stop all", gap, y + gap, layout.head - 2 * gap, h - 2 * gap, "Stop all cells")
  ui.icon("lo_stop", gap + px(4), y + gap, px(14), h - 2 * gap, 0.9)
  ui.text("Stop All", gap + px(24), y + gap, layout.head - px(36), h - 2 * gap, 11, C.sq_text)
  if answer.click then
    engine.stop_all()
  end
  for column = 0, layout.columns - 1 do
    local scene = column + 1 + panel.first_scene
    local x, w = layout.head + column * layout.cell + px(GAP), layout.cell - 2 * px(GAP)
    local state = scene_state(scene)
    local color = state == "playing" and C.sq_green or nil
    local tip = "Start the scene. Tracks without a cell in it stop"
    local scene_button = button("scene" .. scene, x, y + gap, w, h - 2 * gap, tip, color)
    local alpha = state == "waiting" and not panel.is_blink_on and BLINK_ALPHA or 0.9
    ui.icon("lo_play", x + px(4), y + gap, px(14), h - 2 * gap, alpha)
    ui.text("Scene " .. scene, x + px(20), y + gap, w - px(24), h - 2 * gap, 11, C.sq_text)
    if scene_button.click then
      engine.start_scene(scene)
    end
  end
end
