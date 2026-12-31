-- Smart Controls, part of the panel: the Analyzer in the view "eq", the live spectrum behind the
-- curve of a ReaEQ, and its switch in the header. Loaded by reapertino_panel_smart.lua. The effect
-- that hears the sound: reapertino_analyzer.lua, its levels: reapertino_analyzer_ear.lua.
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
local floor, ceil, max, min = math.floor, math.ceil, math.max, math.min

local HIGHEST_DB, LOWEST_DB = 0, -72 -- at the upper line of the picture and at its lower end
local AREA, LINE = 0.20, 0.55 -- how strong the area and the line above it are painted
local SHADES = 5 -- so many steps from nothing to the full line, for its smooth edges
local STEP = 2 -- the height is counted at every second column

-- The picture moves up to 30 times a second. The steps of REAPER are not that even, so a little less
local SHORTEST_PAUSE = 0.028 -- seconds

-- gfx pictures, see "The picture" below. The toolkit has 1 and 2
local PLAIN, WITH_AREA, WITH_LINE = 10, 11, 12
local WINDOW, PAGE = -1, 2
local COPY = 2 | 4 -- gfx.mode: as it is, not mixed with its transparency, no smoothing

return function(Panel)
  local U, E = Panel.ui, Panel.engine
  local C, px = U.c, U.px
  local Analyzer = E.plugins.analyzer
  local Ear = dofile(HERE .. "reapertino_analyzer_ear.lua")

  -- ---------------- The switch ----------------

  -- why the switch does nothing now, or nil
  local function why_not()
    local block = Panel.has_strip() and Panel.equalizers()
    if Panel.frozen() then
      return Panel.frozen()
    elseif not block then
      return "There is no ReaEQ on this strip."
    elseif not E.there(Panel.strip, block) then
      return "This ReaEQ is gone."
    end
    return Analyzer.why_not(Panel.strip, block.fx)
  end

  function Panel.has_analyzer()
    local block = Panel.has_strip() and Panel.equalizers()
    return block ~= nil
      and block ~= false
      and E.there(Panel.strip, block)
      and Analyzer.of(Panel.strip, block.fx) ~= nil
  end

  function Panel.toggle_analyzer()
    local reason = why_not()
    if reason then
      U.say(reason, true)
      return
    end
    local strip, fx = Panel.strip, Panel.equalizers().fx
    if Analyzer.of(strip, fx) then
      Panel.change("Analyzer off", function()
        Analyzer.switch_off(strip, fx)
        E.plugins.slots.settle(strip)
      end)
      return
    end
    Panel.change("Analyzer on", function()
      if not Analyzer.switch_on(strip, fx) then
        return false, "The Analyzer is not installed. Install ReaPertino again."
      end
      E.plugins.slots.settle(strip)
    end)
  end

  -- right: where it must end. -> where it begins
  function Panel.draw_analyzer_button(right, y, h)
    local w = U.width("Analyzer", 11) + px(20)
    local look, tip = nil, "Show the sound behind the curve while the project plays"
    local reason = why_not()
    if reason then
      look = "off"
    elseif Panel.has_analyzer() then
      look = "on"
    end
    if Panel.button("analyzer", right - w, y, w, h, "Analyzer", look, tip).click then
      Panel.toggle_analyzer()
    end
    -- a grey button says nothing by itself
    if reason and U.inside(right - w, y, w, h) then
      U.tip("analyzer", reason)
    end
    return right - w
  end

  -- ---------------- Listening ----------------

  -- the ticket of the effect that is to be heard now, or nil. One that is bypassed or offline does
  -- not run, so its ticket may be an old one
  local function ticket_now()
    if U.covered or Panel.view ~= "eq" or not Panel.has_analyzer() then
      return nil
    end
    local strip, block = Panel.strip, Panel.equalizers()
    local fx = Analyzer.of(strip, block.fx)
    local is_running = E.is_online(block)
      and r.TrackFX_GetEnabled(strip, fx)
      and not r.TrackFX_GetOffline(strip, fx)
      and r.GetMediaTrackInfo_Value(strip, "I_FXEN") ~= 0
    if is_running then
      return floor(r.TrackFX_GetParam(strip, fx, 0))
    end
  end

  -- the window keeps what it shows, so that a part of it can be painted alone
  gfx.clear = -1

  local layers = nil -- the picture that WITH_AREA and so on belong to, nil: they are not valid
  local drawn_at, has_moved = 0, false
  local compose

  -- at every step of the panel: the effect calculates only as long as it is asked
  function Panel.step_analyzer()
    if Analyzer.keep_settled() then
      Panel.refresh(true)
    end
    has_moved = Ear.listen(ticket_now(), U.mouse.now) or has_moved
    if not has_moved or Panel.view ~= "eq" or U.mouse.now - drawn_at < SHORTEST_PAUSE then
      return
    end
    has_moved, drawn_at = false, U.mouse.now
    if U.dirty then
      return -- the whole page is drawn in a moment
    end
    -- menus and messages lie above the picture
    if not layers or U.pop or U.said() then
      U.dirty = true
      return
    end
    compose(WINDOW)
  end

  -- ---------------- The picture ----------------
  -- The spectrum lies between the grid and the curve, but only the spectrum moves. So whenever the
  -- page is drawn, the picture is painted three times, each with grid, curve and points:
  --
  --   PLAIN       without the spectrum
  --   WITH_AREA   as if the area reached up to the top everywhere
  --   WITH_LINE   the same, and in addition the colour of the line everywhere
  --
  -- While the sound plays, pieces of the three are put together right in the window: PLAIN above the
  -- line, WITH_AREA below it, and some of WITH_LINE on the line. Nothing else is drawn again.

  -- For each place where the height is counted: the four bands around it and how much of each counts
  -- there, a smooth curve (Catmull-Rom). columns: so many has the picture
  local weights = { columns = nil }
  local function weights_for(columns)
    if weights.columns == columns then
      return weights
    end
    weights = { columns = columns }
    for i = 0, ceil((columns - 1) / STEP) do
      local place = 1 + min(1, i * STEP / (columns - 1)) * (Ear.BANDS - 1)
      local band = max(1, min(Ear.BANDS - 1, floor(place)))
      local t = place - band
      weights[i + 1] = {
        max(1, band - 1),
        band,
        band + 1,
        min(Ear.BANDS, band + 2),
        0.5 * t * (-1 + t * (2 - t)),
        1 + 0.5 * t * t * (3 * t - 5),
        0.5 * t * (1 + t * (4 - 3 * t)),
        0.5 * t * t * (t - 1),
      }
    end
    return weights
  end

  -- the height of the line at every column: counted at every STEP, and halfway in between
  local heights = {}
  local function count_heights(picture, columns, bottom)
    local top = picture.middle - picture.range
    local per_db = (bottom - top) / (HIGHEST_DB - LOWEST_DB)
    local highest = picture.y + px(2)
    local levels = Ear.levels
    local before
    for i, weight in ipairs(weights_for(columns)) do
      local level = levels[weight[1]] * weight[5]
        + levels[weight[2]] * weight[6]
        + levels[weight[3]] * weight[7]
        + levels[weight[4]] * weight[8]
      local y = max(highest, min(bottom, top + (HIGHEST_DB - level) * per_db))
      local column = (i - 1) * STEP
      heights[column + 1] = y
      if before then
        heights[column] = (before + y) / 2
      end
      before = y
    end
    heights[columns + 1] = heights[columns]
    return heights
  end

  -- a piece of one of the three pictures, at its place on the page or in the window
  local function copy_piece(from, x, y, w, h)
    gfx.blit(from, 1, 0, x - layers.x, y - layers.y, w, h, x, y, w, h)
  end

  -- the area below the line: columns of the same height are one piece
  local function copy_area(x, columns, wide, bottom)
    local from, from_y = 0, ceil(heights[1])
    for column = 1, columns do
      local y = column < columns and ceil(heights[column + 1]) or nil
      if y ~= from_y then
        if from_y < bottom then
          copy_piece(WITH_AREA, x + from * wide, from_y, (column - from) * wide, bottom - from_y)
        end
        from, from_y = column, y
      end
    end
  end

  -- The line: in each row, columns with the same shade are one piece. It reaches half way to its
  -- neighbours, as that of the curve. This runs for every column 30 times a second and takes most of
  -- the time, so it compares by itself instead of calling min and max
  local function copy_line(x, columns, wide, bottom)
    local half_line = 0.5 * U.k
    local shade_of, start_of = {}, {} -- the piece in each row that is not finished yet
    local function finish_piece(row, column)
      gfx.a = shade_of[row] / SHADES
      copy_piece(WITH_LINE, x + start_of[row] * wide, row, (column - start_of[row]) * wide, 1)
      shade_of[row] = nil
    end
    local old_first, old_last = 0, -1 -- the rows of the column before
    local before = heights[1]
    for column = 0, columns do
      local first, last, line_top, line_bottom = 0, -1, 0, 0
      local here = heights[column + 1]
      if column < columns and here < bottom then
        local left, right = (before + here) / 2, (here + heights[column + 2]) / 2
        local highest, lowest = here, here
        if left < highest then
          highest = left
        elseif left > lowest then
          lowest = left
        end
        if right < highest then
          highest = right
        elseif right > lowest then
          lowest = right
        end
        line_top, line_bottom = highest - half_line, lowest + half_line
        if line_bottom > bottom then
          line_bottom = bottom
        end
        first, last = floor(line_top), ceil(line_bottom) - 1
      end
      for row = old_first, old_last do
        if shade_of[row] and (row < first or row > last) then
          finish_piece(row, column)
        end
      end
      for row = first, last do
        local covered = 1
        if row < line_top then
          covered = row + 1 - line_top
        end
        if row + 1 > line_bottom then
          covered = covered - (row + 1 - line_bottom)
        end
        local shade = (covered * SHADES + 0.5) // 1
        local old_shade = shade_of[row]
        if old_shade ~= shade then
          if old_shade then
            finish_piece(row, column)
          end
          if shade > 0 then
            shade_of[row], start_of[row] = shade, column
          end
        end
      end
      old_first, old_last, before = first, last, here
    end
  end

  -- puts the picture with the present levels together. target: WINDOW or PAGE
  function compose(target)
    local picture = layers.picture
    local bottom = picture.y + picture.h - px(18)
    -- on a sharp screen a column is two pixels wide
    local wide = max(1, floor(U.k))
    local columns = (picture.curve_w + wide - 1) // wide
    count_heights(picture, columns, bottom)
    gfx.dest, gfx.a, gfx.mode = target, 1, COPY
    copy_piece(PLAIN, layers.x, layers.y, layers.w, layers.h)
    copy_area(picture.curve_x, columns, wide, bottom)
    copy_line(picture.curve_x, columns, wide, bottom)
    gfx.a, gfx.mode = 1, 0
  end

  function Panel.forget_analyzer_picture()
    layers = nil
  end

  -- Draws the picture into the page, with the spectrum. The grid is there already.
  -- picture: see make_picture in reapertino_smart_panel_equalizer.lua. draw_above(): draws the curve
  -- and the points
  function Panel.draw_with_analyzer(picture, draw_above)
    local edge = px(2) -- a point can stand a little outside
    layers = {
      picture = picture,
      x = picture.x - edge,
      y = picture.y - edge,
      w = picture.w + 2 * edge,
      h = picture.h + 2 * edge,
    }
    local bottom = picture.y + picture.h - px(18)
    local function cover(alpha)
      local top = picture.y + px(2)
      U.rect(picture.curve_x, top, picture.curve_w, bottom - top, C.sc_analyzer, alpha)
    end
    local function copy(from, from_x, from_y, target, x, y)
      gfx.dest, gfx.a, gfx.mode = target, 1, COPY
      gfx.blit(from, 1, 0, from_x, from_y, layers.w, layers.h, x, y, layers.w, layers.h)
      gfx.dest, gfx.mode = PAGE, 0
    end
    local function keep_as(layer)
      copy(PAGE, layers.x, layers.y, layer, 0, 0)
    end
    for _, layer in ipairs({ PLAIN, WITH_AREA, WITH_LINE }) do
      gfx.setimgdim(layer, layers.w, layers.h)
    end
    -- what lies below the curve
    keep_as(PLAIN)
    cover(AREA)
    keep_as(WITH_AREA)
    cover(LINE)
    keep_as(WITH_LINE)
    -- and what lies above
    for _, layer in ipairs({ PLAIN, WITH_AREA, WITH_LINE }) do
      copy(layer, 0, 0, PAGE, layers.x, layers.y)
      draw_above()
      keep_as(layer)
    end
    compose(PAGE)
    drawn_at, has_moved = U.mouse.now, false
  end
end
