-- Smart Controls, part of the panel: the Analyzer in the view "eq", the live spectrum behind the
-- curve of a ReaEQ, and its switch in the header. Loaded by reapertino_panel_smart.lua. The effect
-- that hears the sound: reapertino_analyzer.lua, its levels: reapertino_analyzer_ear.lua.
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
local floor, ceil, max, min = math.floor, math.ceil, math.max, math.min

local HIGHEST_DB, LOWEST_DB = 0, -72 -- at the upper line of the picture and at its lower end
local AREA, LINE = 0.20, 0.55 -- how strong the area and the line above it are painted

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
      end)
      return
    end
    Panel.change("Analyzer on", function()
      if not Analyzer.switch_on(strip, fx) then
        return false, "The Analyzer is not installed. Install ReaPertino again."
      end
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

  -- at every step of the panel: the effect calculates only as long as it is asked
  function Panel.step_analyzer()
    if Analyzer.keep_settled() then
      Panel.refresh(true)
    end
    if Ear.listen(ticket_now(), U.mouse.now) and Panel.view == "eq" then
      U.dirty = true
    end
  end

  -- ---------------- The picture ----------------

  -- a smooth line through the levels of the bands. place: from 1 to Ear.BANDS
  local function level_at(place)
    local levels, last = Ear.levels, Ear.BANDS
    local before = max(1, min(last - 1, floor(place)))
    local part = place - before
    local a, b = levels[max(1, before - 1)], levels[before]
    local c, d = levels[before + 1], levels[min(last, before + 2)]
    -- Catmull-Rom
    return b
      + part * 0.5 * (c - a + part * (2 * a - 5 * b + 4 * c - d + part * (3 * (b - c) + d - a)))
  end

  -- The area below the spectrum and a line along its upper edge. picture: see make_picture in
  -- reapertino_smart_panel_equalizer.lua
  function Panel.draw_analyzer(picture)
    if not Panel.has_analyzer() then
      return
    end
    local x, w = picture.curve_x, picture.curve_w
    local top, bottom = picture.middle - picture.range, picture.y + picture.h - px(18)
    local per_db = (bottom - top) / (HIGHEST_DB - LOWEST_DB)
    local highest = picture.y + px(2)
    local half_line = 0.5 * U.k
    local function height_at(column)
      local level = level_at(1 + min(1, column / (w - 1)) * (Ear.BANDS - 1))
      return max(highest, min(bottom, top + (HIGHEST_DB - level) * per_db))
    end

    -- This is drawn 30 times a second. So on a sharp screen a column is two pixels wide, and columns
    -- of the same height are one box
    local step = max(1, floor(U.k))
    U.set(C.sc_analyzer)
    local box_x, box_y = 0, nil
    local function finish_box(column)
      if box_y then
        gfx.a = AREA
        gfx.rect(x + box_x, box_y, min(w, column) - box_x, bottom - box_y, 1)
      end
    end
    local before = height_at(0)
    local here = before
    for column = 0, w - 1, step do
      local after = height_at(column + step)
      local y = ceil(here)
      if y ~= box_y then
        finish_box(column)
        box_x, box_y = column, y
      end
      if here < bottom then
        -- the line reaches half way to its neighbours, as that of the curve
        local left, right = (before + here) / 2, (here + after) / 2
        local line_top = min(left, right, here) - half_line
        local line_bottom = min(bottom, max(left, right, here) + half_line)
        for row = floor(line_top), ceil(line_bottom) - 1 do
          gfx.a = LINE * min(1, row + 1 - line_top, line_bottom - row)
          gfx.rect(x + column, row, min(step, w - column), 1, 1)
        end
      end
      before, here = here, after
    end
    finish_box(w)
  end
end
