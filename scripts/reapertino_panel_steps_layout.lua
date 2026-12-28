-- The window of the step sequencer: where everything is. layout.update() calculates it at the
-- beginning of every pass, all other parts only read it.
--
-- Loaded by reapertino_panel_steps.lua, which hands over the table `panel`. From left to right:
-- browser, inspector, headers of the rows, steps. From the top: two bars, the banner, the lines.
--
-- A line is a row of the pattern or one of its subrows: {place = of the row in the pattern, mode =
-- edit mode, sub = number of the subrow, nil for the row itself}
local panel = ...
local r = reaper
local ui, engine, edit = panel.ui, panel.engine, panel.edit
local state, settings, layout = panel.state, panel.settings, panel.layout
local px = ui.px
local floor, max, min = math.floor, math.max, math.min

-- All sizes are at 100 %, ui.px() turns them into pixels
layout.BAR = 36 -- height of the first bar and of the second one
layout.BARS = 73 -- both, with the line below them
layout.BANNER = 34

local BROWSER_WIDTH = 216 -- at most a third of the window
local INSPECTOR_LEAST, INSPECTOR_MOST = 200, 252
-- the width of the headers: {from this width of headers and steps on, width}
local HEADER_WIDTHS = { { 880, 311 }, { 640, 236 }, { 400, 186 } }
local HEADER_LEAST = 128
-- the headers have two lines of buttons from this height and width on
local TWO_LINES_HEIGHT, TWO_LINES_WIDTH = 56, 236
-- buttons at the right side of a header: how wide they are together, with the space in front of
-- them. One is the x, two are the dice too, three are down and up too
layout.TOOLS_WIDTH = { [0] = 0, 24, 47, 88 }
local TOOLS_FROM = 230 -- a header that is narrower has none

-- a step is at least so wide: when they do not fit, there are pages
local STEP_LEAST, WIDE_STEP_LEAST = 17, 52
local WIDE_GROUPS = 4 -- wide steps: at most four groups on a page

local GREY = { 150, 150, 150 } -- for a track without a colour

local function place_sidebars()
  layout.left = 0
  if settings.browser then
    layout.browser_width = min(px(BROWSER_WIDTH), ui.w // 3)
    layout.left = layout.left + layout.browser_width
  end
  if settings.inspector then
    local half = (ui.w - layout.left) // 2
    layout.inspector_width = min(px(INSPECTOR_MOST), max(px(INSPECTOR_LEAST), half))
    layout.inspector_left = layout.left
    layout.left = layout.left + layout.inspector_width
  end
end

local function header_width(room)
  for _, choice in ipairs(HEADER_WIDTHS) do
    if room >= px(choice[1]) then
      return px(choice[2])
    end
  end
  return px(HEADER_LEAST)
end

local function track_colour()
  if not state.track_exists() then
    return GREY
  end
  local red, green, blue = r.ColorFromNative(r.GetTrackColor(state.track))
  if red + green + blue == 0 then
    return GREY
  end
  return { red, green, blue }
end

-- rows that are not heard: muted, or another row is solo
local function find_silent_rows(pattern)
  layout.silent = {} -- [id] = true
  for i, heard in ipairs(engine.audible(pattern)) do
    layout.silent[pattern.rows[i].id] = not heard
  end
end

local function find_lines(pattern)
  local mode = state.mode()
  layout.lines = {}
  for place, row in ipairs(pattern.rows) do
    table.insert(layout.lines, { place = place, mode = edit.has_mode(row, mode) and mode or "on" })
    for number, subrow_mode in ipairs(state.subrows_of(row) or {}) do
      table.insert(layout.lines, { place = place, mode = subrow_mode, sub = number })
    end
  end
end

-- A row with its own step rate or playback mode says so beside its name, when there is no room for
-- the fields. -> width
function layout.tag_width(row)
  if layout.two_lines and layout.header_width >= px(300) or not row.rate and not row.mode then
    return 0
  end
  local width = px(6)
  if row.rate then
    width = width + ui.width(engine.RATE_NAME[row.rate], 10)
  end
  if row.mode then
    width = width + px(16)
  end
  return width
end

-- the buttons of a row give way to the names: first down and up, then the dice, then the x
local function choose_tools(pattern)
  layout.tools = layout.header_width >= px(TOOLS_FROM) and 3 or 0
  if layout.tools == 0 or layout.two_lines then
    return
  end
  local need = 0
  for _, row in ipairs(pattern.rows) do
    local name = edit.row_name(pattern, row, state.note_name)
    need = max(need, min(px(110), ui.width(name, 12)) + layout.tag_width(row))
  end
  local function room()
    return layout.header_width - px(10) - px(layout.TOOLS_WIDTH[layout.tools]) - px(91 + 16)
  end
  while layout.tools > 0 and room() < need do
    layout.tools = layout.tools - 1
  end
end

local function place_rows(pattern)
  local lines = max(1, #layout.lines)
  layout.height = ui.h - layout.top
  layout.row_height = px(settings.tall)
  if settings.fit then
    layout.row_height =
      max(px(settings.LOWEST_ROW), min(px(settings.HIGHEST_ROW), layout.height // lines))
  end
  layout.two_lines = layout.row_height >= px(TWO_LINES_HEIGHT)
    and layout.header_width >= px(TWO_LINES_WIDTH)
  choose_tools(pattern)
  -- pixels that do not fit; scrolled in whole rows
  layout.overflow = max(0, lines * layout.row_height - layout.height)
  state.scroll = max(0, min(layout.overflow, state.scroll))
  if layout.overflow > 0 then
    local h = layout.row_height
    state.scroll = min(layout.overflow, (state.scroll + h // 2) // h * h)
  end
end

local function place_steps(pattern)
  -- triplets stand in groups of three
  local group = pattern.rate % 3 ~= 0 and pattern.rate % 5 == 0 and 3 or 4
  layout.group = group
  layout.steps_left = layout.left + layout.header_width + px(8)
  layout.steps_width = ui.w - layout.steps_left - px(layout.overflow > 0 and 14 or 8)

  -- how many steps fit: as many groups of four as possible, below that single groups
  local least = settings.wide and px(WIDE_STEP_LEAST) or px(STEP_LEAST)
  local fitting = settings.wide and group * WIDE_GROUPS or engine.MOST_STEPS
  while fitting > group and fitting * least > layout.steps_width do
    if fitting > 2 * group * 4 then
      fitting = fitting - group * 4
    else
      fitting = fitting - group
    end
  end
  layout.steps_shown = min(pattern.len, fitting) -- on one page
  layout.pages = (pattern.len + layout.steps_shown - 1) // layout.steps_shown
  state.page = max(0, min(layout.pages - 1, state.page))
  layout.steps_before = state.page * layout.steps_shown -- steps on the pages before this one

  local gaps = (layout.steps_shown - 1) // group
  layout.group_gap = px(layout.steps_width / layout.steps_shown > px(24) and 4 or 3)
  layout.step_width = (layout.steps_width - gaps * layout.group_gap) / layout.steps_shown
end

function layout.update()
  local pattern = state.shown_pattern()
  layout.top = px(layout.BARS)
  place_sidebars()
  layout.header_width = header_width(ui.w - layout.left)
  layout.track_colour = track_colour()
  if not pattern then
    return
  end
  if state.check ~= "ok" then
    layout.top = layout.top + px(layout.BANNER)
  end
  find_silent_rows(pattern)
  find_lines(pattern)
  place_rows(pattern)
  place_steps(pattern)
end

-- ---------------- Steps and lines in pixels ----------------

function layout.left_of(i)
  local n = i - layout.steps_before - 1
  local gaps = n // layout.group * layout.group_gap
  return layout.steps_left + floor(n * layout.step_width + 0.5) + gaps
end

-- of the steps from first to last, without the space behind them
function layout.width_of(first, last)
  local n = last - layout.steps_before
  local last_width = floor(n * layout.step_width + 0.5) - floor((n - 1) * layout.step_width + 0.5)
  return layout.left_of(last) + last_width - layout.left_of(first) - max(1, px(1))
end

-- the last step of the page
function layout.last_step(pattern)
  return min(layout.steps_before + layout.steps_shown, pattern.len)
end

function layout.step_at(x)
  local step = layout.steps_before + 1
  for i = layout.steps_before + 1, layout.last_step(state.shown_pattern()) do
    if x >= layout.left_of(i) then
      step = i
    end
  end
  return step
end

-- -> number in layout.lines
function layout.line_at(y)
  local number = (y - layout.top + state.scroll) // layout.row_height + 1
  return max(1, min(#layout.lines, number))
end

function layout.y_of_line(number)
  return layout.top - state.scroll + (number - 1) * layout.row_height
end

-- scrolls to the selected step after a key has moved it
function layout.reveal_selection()
  local selection = state.selection
  if not selection or not selection.show or not layout.lines then
    return
  end
  selection.show = nil
  for number, line in ipairs(layout.lines) do
    if line.place == selection.row2 and not line.sub then
      local h = layout.row_height
      local y = (number - 1) * h
      if y < state.scroll then
        state.scroll = y
      elseif y + h > state.scroll + layout.height then
        -- whole rows, rounded up
        state.scroll = min(layout.overflow, -(-(y + h - layout.height) // h) * h)
      end
      break
    end
  end
  state.page = max(0, min(layout.pages - 1, (selection.step2 - 1) // layout.steps_shown))
  layout.steps_before = state.page * layout.steps_shown
end
