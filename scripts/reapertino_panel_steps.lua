-- The step sequencer: a grid that writes normal MIDI regions, as the Step Sequencer of Logic.
--
-- It shows the pattern of the selected region, or of the region under the playhead on the selected
-- track. Nothing is written before the user changes something; every change is one undo step, a
-- stroke over several steps too. When somebody else has changed the notes of the region, the window
-- says so and asks which ones count.
--
-- This file makes the window: it loads the parts, draws in every pass and does the work in the
-- background. All parts share one table, `panel`, with a table for each of them:
--
--   reapertino_panel_steps_*.lua
--     settings    what the window remembers: panels that are open, height of the rows
--     state       what is shown and selected
--     changes     changing the pattern, undo steps
--     sound       hearing notes while editing, the preview
--     patterns    new regions, notes to pattern and back, loading and saving
--     recording   notes from a MIDI keyboard
--     commands    what buttons, menus and keys do
--     colours     colours of rows and steps
--     layout      where everything is
--     widgets     buttons and fields
--     menus       all menus
--     grid        drawing the steps
--     strokes     clicks and drags on the steps
--     rows        headers of the rows
--     bars        the bars at the top, the banner
--     inspector   settings of pattern, row and step
--     browser     the list of patterns
--     keys        keys
--
-- Without a window: what a pattern is and which notes it makes is in reapertino_pattern.lua, what
-- the buttons do to it in reapertino_pattern_edit.lua.
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")

local panel = {}
panel.ui = dofile(HERE .. "reapertino_ui.lua")
panel.ui.em = true -- letters as large as in the inspector and the mixer
panel.engine = dofile(HERE .. "reapertino_pattern.lua")
panel.edit = dofile(HERE .. "reapertino_pattern_edit.lua")(panel.engine)
panel.factory = dofile(HERE .. "reapertino_pattern_factory.lua")
panel.track_names = dofile(HERE .. "reapertino_track_names.lua")

-- In this order: colours come before the parts that draw, keys last, because their list holds the
-- commands themselves
local PARTS = {
  "settings",
  "state",
  "changes",
  "sound",
  "patterns",
  "recording",
  "commands",
  "colours",
  "layout",
  "widgets",
  "menus",
  "grid",
  "strokes",
  "rows",
  "bars",
  "inspector",
  "browser",
  "keys",
}
-- all tables first: each part can keep those of the others in locals
for _, part in ipairs(PARTS) do
  panel[part] = {}
end
for _, part in ipairs(PARTS) do
  assert(loadfile(HERE .. "reapertino_panel_steps_" .. part .. ".lua"))(panel)
end

local ui, engine = panel.ui, panel.engine
local state, settings, layout = panel.state, panel.settings, panel.layout
local grid, strokes, bars, sound = panel.grid, panel.strokes, panel.bars, panel.sound
local mouse, px, C = ui.mouse, ui.px, ui.c

-- ---------------- Drawing ----------------

local ROW_HEIGHT_PER_NOTCH = 4

-- the wheel over the grid: rows, with Shift the pages, with Ctrl the height of the rows
local function wheel()
  local x, y, w, h = layout.left, layout.top, ui.w - layout.left, layout.height
  if mouse.wheel == 0 and mouse.hwheel == 0 or not ui.inside(x, y, w, h) then
    return
  end
  local turned = mouse.wheel ~= 0 and mouse.wheel or mouse.hwheel
  local direction = turned > 0 and 1 or -1
  if mouse.ctrl then
    if settings.fit then
      settings.set_row_height(layout.row_height / ui.k)
      settings.set("fit", false)
    end
    settings.set_row_height(settings.tall + direction * ROW_HEIGHT_PER_NOTCH)
  elseif mouse.shift or mouse.hwheel ~= 0 then
    state.page = state.page - direction
  else
    state.scroll = state.scroll - direction * layout.row_height
  end
  mouse.wheel, mouse.hwheel, ui.dirty = 0, 0, true
  layout.update()
end

-- all lines that are in the window. -> the pattern, which a click may have changed; nil when it is
-- gone
local function draw_lines()
  local pattern = state.shown_pattern()
  for number, line in ipairs(layout.lines) do
    local y = layout.y_of_line(number)
    local is_visible = y + layout.row_height > layout.top and y < ui.h
    if is_visible and pattern.rows[line.place] then
      grid.draw_line(pattern, line, y)
      panel.rows.draw_header(pattern, line, y)
    end
    pattern = state.shown_pattern()
    if not pattern then
      return
    end
  end
  return pattern
end

-- bottom: where a message covers the window. -> false when the pattern is gone
local function draw_pattern(bottom)
  layout.reveal_selection()
  ui.rect(layout.left, layout.top, ui.w - layout.left, layout.height, C.sq_grid)
  ui.clip(layout.left, layout.top, ui.w - layout.left, bottom - layout.top)
  wheel()
  if not state.draft then
    state.bubble = nil
  end
  if #state.shown_pattern().rows > 0 then
    strokes.update()
  end
  local pattern = draw_lines()
  if not pattern then
    ui.clip()
    return false
  end
  grid.draw_typed_value(pattern)
  grid.draw_carried_row()
  grid.scroll_bar()
  if #pattern.rows == 0 then
    local y = layout.top + layout.height // 2 - px(10)
    local text = "No rows. Add one with the + button."
    ui.text(text, layout.left, y, ui.w - layout.left, px(20), 12, C.sq_dim, "c")
  end
  grid.draw_bubble()
  ui.clip()
  bars.draw_first()
  bars.draw_second()
  if state.check ~= "ok" then
    bars.draw_banner()
  end
  return true
end

local function draw()
  layout.update()
  local bottom = ui.note_hit(ui.h)
  if state.shown_pattern() then
    if not draw_pattern(bottom) then
      return
    end
  else
    bars.draw_empty()
    bars.draw_first()
    bars.draw_second()
  end
  -- without a width it was just switched on by a button of this pass: the next one has its place
  if settings.inspector and layout.inspector_width then
    panel.inspector.draw()
  end
  if settings.browser and layout.browser_width then
    panel.browser.draw()
  end
  strokes.finish()
  -- the keyboard stays where the last click was: Delete must not reach a region while the hand is on
  -- the pattern
  ui.keep = state.pattern and (ui.keep or mouse.pressed or mouse.right) or nil
  ui.note_draw()
end

-- ---------------- In the background ----------------

-- The New Tracks window has made a track for a pattern and asks for one here. Not on state.track:
-- that is the one of a region that was selected before
local function create_on_new_track()
  if r.GetExtState("ReaPertinoLive", "StepsNew") ~= "1" then
    return
  end
  r.DeleteExtState("ReaPertinoLive", "StepsNew", false)
  local track = state.find_track()
  if track then
    ui.front()
    state.forget_note_names()
    panel.patterns.create_region(nil, nil, track)
    ui.dirty = true
  end
end

local function follow_playhead()
  local rows = state.pattern.rows
  if not settings.follow or not rows[1] or state.is_busy() then
    return
  end
  if not layout.pages or layout.pages <= 1 then
    return
  end
  local row = state.first_selected_row() or rows[1]
  local steps = grid.sounding[row.id]
  if steps then
    state.page = (steps[1] - 1) // layout.steps_shown
  end
end

local known_steps_of = nil -- the pattern that state.known_steps belongs to

-- which steps sound now, in grid.sounding; drawn again when they change
local function update_light()
  local tick
  if state.pattern and (sound.is_preview_on() or state.is_playing()) then
    tick = sound.position()
  end
  local lit = ""
  if tick then
    if state.pattern ~= known_steps_of then
      known_steps_of = state.pattern
      state.known_steps = {}
    end
    for _, row in ipairs(state.pattern.rows) do
      local first, last = engine.step_at(state.pattern, row, tick, state.known_steps)
      grid.sounding[row.id] = first and { first, last } or nil
      lit = lit .. (first or 0) .. ","
    end
    follow_playhead()
  elseif next(grid.sounding) then
    grid.sounding = {}
  end
  if lit ~= state.lit then
    state.lit = lit
    ui.dirty = true
  end
end

-- about 30 times in a second, also when nothing is drawn
local function background()
  local time = r.time_precise()
  create_on_new_track()
  sound.close_finished_notes(time)
  sound.stop_preview_when_over()
  -- another project is in front: state.signature() finishes here first
  if state.project ~= r.EnumProjects(-1, "") then
    return
  end
  panel.recording.update(time)
  panel.recording.listen()
  update_light()
end

r.atexit(function()
  pcall(panel.recording.write_waiting)
  sound.close()
end)

ui.run({
  name = "steps",
  title = "Step Sequencer",
  command = "STEPS",
  w = 900,
  h = 300,
  dock = 0,
  draw = draw,
  signature = state.signature,
  key = panel.keys.press,
  super = true,
  step = background,
})
