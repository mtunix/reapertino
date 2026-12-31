-- Smart Controls, part of the panel: the view "eq". The curve of a ReaEQ with a point for each band,
-- and a table with their values. Loaded by reapertino_panel_smart.lua. The bands and the curve:
-- reapertino_smart_engine_equalizer.lua.
local r = reaper
local floor, ceil, max, min, abs = math.floor, math.ceil, math.max, math.min, math.abs

-- what the picture shows: Hz from left to right, dB from the middle to the edge
local LOWEST_HZ, HIGHEST_HZ, MOST_DB = 20, 20000, 18
local LINES_AT_DB = { -18, -12, -6, 0, 6, 12, 18 }
local LINES_AT_HZ = { 20, 50, 100, 200, 500, 1000, 2000, 5000, 10000, 20000 }
local CURVE_STEP = 2 -- the level is counted at every second pixel
local CURVE_AREA = 0.16 -- how strong the area between the curve and 0 dB is painted
local SHADES = 64 -- so many steps from nothing to the full colour, for the edges of the curve

-- sizes in pixels at 100%
local POINT_RADIUS = 9
local MOVED_FROM = 3 -- a point moves in a direction when the mouse has gone so far
local TABLE_H, TABLE_FROM_H = 70, 210 -- the table, and the height of the view that it needs
local ROW_H, WIDEST_COLUMN = 16, 150 -- of the table

local FLAT_WITHIN = 0.25 -- dB: a point that is dragged so near to 0 stands at 0
local WHEEL_NOTCH, WHEEL_STEP = 120, 0.02 -- as for a knob

return function(Panel)
  local U, E = Panel.ui, Panel.engine
  local C, M, px = U.c, U.mouse, U.px

  -- ---------------- No equalizer ----------------

  -- behind the instrument and the MIDI effects, in front of everything else
  local function insert_equalizer()
    if not Panel.thawed() then
      return
    end
    local track = Panel.strip
    Panel.change("Insert EQ", function()
      local fx = r.TrackFX_AddByName(track, "ReaEQ (Cockos)", false, -1)
      if fx < 0 then
        return false, "ReaEQ could not be loaded."
      end
      local places = E.plugins.slots.places(track)
      local place = places.instrument and places.instrument + 1 or places.midi_effects
      if place < fx then
        r.TrackFX_CopyToTrack(track, fx, track, place, true)
      end
      E.plugins.slots.settle(track)
    end)
  end

  -- ---------------- The picture ----------------

  -- where the picture stands: its box x, y, w, h; the curve from curve_x on, curve_w wide; 0 dB at
  -- middle, MOST_DB at range above and below it
  local function make_picture(x, y, w, h)
    local plot_h = h - px(18) -- without the line with the numbers
    return {
      x = x,
      y = y,
      w = w,
      h = h,
      curve_x = x + px(8),
      curve_w = w - px(8) - px(34),
      middle = y + plot_h // 2,
      range = plot_h // 2 - px(9),
    }
  end

  local function x_of(picture, hz)
    local way = math.log(hz / LOWEST_HZ) / math.log(HIGHEST_HZ / LOWEST_HZ)
    return picture.curve_x + way * picture.curve_w
  end

  -- a little beyond the edge, so a curve that leaves the picture is seen to do so
  local function y_of(picture, db)
    local shown = max(-MOST_DB - 0.8, min(MOST_DB + 0.8, db))
    return picture.middle - shown / MOST_DB * picture.range
  end

  local function draw_grid(picture)
    local x, y, w, h = picture.x, picture.y, picture.w, picture.h
    local line = px(1)
    U.box(x - line, y - line, w + 2 * line, h + 2 * line, px(7), C.sc_frame, 0.30)
    U.box(x, y, w, h, px(6), C.sc_well)
    for _, db in ipairs(LINES_AT_DB) do
      local line_y = floor(y_of(picture, db))
      U.rect(picture.curve_x, line_y, picture.curve_w, line, C.hover, db == 0 and 0.26 or 0.08)
      -- in a low picture only the middle has its number
      if h > px(110) or db == 0 then
        local text = db > 0 and "+" .. db or db
        U.text(text, x + w - px(32), line_y - px(7), px(26), px(14), 9, C.sc_value, "r", 0.75)
      end
    end
    for _, hz in ipairs(LINES_AT_HZ) do
      local line_x = floor(x_of(picture, hz))
      U.rect(line_x, y + px(4), line, h - px(22), C.hover, 0.08)
      local text = hz >= 1000 and hz // 1000 .. "k" or hz
      local text_x = max(x + px(4), min(line_x - px(20), x + w - px(44)))
      U.text(text, text_x, y + h - px(17), px(40), px(14), 9, C.sc_value, "c", 0.75)
    end
  end

  -- The boxes that make up the curve, a smooth line, and the area between it and 0 dB: {x, y, w, h,
  -- alpha}. Columns that look the same are one box
  local function boxes_of_curve(picture, levels, places)
    local x, w, middle = picture.curve_x, picture.curve_w, picture.middle
    local half_line = 0.8 * U.k
    local function height_at(column)
      local place = column / CURVE_STEP
      local before = floor(place)
      local part = place - before
      before = max(1, min(places - 1, before + 1))
      local db = levels[before] + (levels[before + 1] - levels[before]) * part
      return y_of(picture, db) + 0.5
    end
    local boxes = {}
    local open, open_before = {}, {} -- the boxes that end at this column and at the one before
    local function add(column, y, h, alpha)
      alpha = floor(alpha * SHADES + 0.5) / SHADES
      if h < 1 or alpha == 0 then
        return
      end
      local look = y .. " " .. h .. " " .. alpha
      local box = open_before[look]
      if box then
        box[3] = box[3] + 1
      else
        box = { x + column, y, 1, h, alpha }
        boxes[#boxes + 1] = box
      end
      open[look] = box
    end
    for column = 0, w - 1 do
      open, open_before = {}, open
      local y = height_at(column)
      add(column, floor(min(y, middle)), max(1, floor(abs(y - middle))), CURVE_AREA)
      local left = (height_at(max(0, column - 1)) + y) / 2
      local right = (y + height_at(min(w - 1, column + 1))) / 2
      local top, bottom = min(left, right, y) - half_line, max(left, right, y) + half_line
      for pixel_y = floor(top), ceil(bottom) - 1 do
        add(column, pixel_y, 1, min(1, pixel_y + 1 - top, bottom - pixel_y))
      end
    end
    return boxes
  end

  -- The boxes of the last curve. With the Analyzer it is drawn three times
  local kept = { key = nil, boxes = nil }

  local function prepare_curve(picture, block)
    local places = picture.curve_w // CURVE_STEP
    local levels = E.response(Panel.strip, block, places)
    local key = table.concat({
      block.guid,
      levels.key,
      picture.curve_x,
      picture.curve_w,
      picture.middle,
      picture.range,
    }, " ")
    if kept.key ~= key then
      kept = { key = key, boxes = boxes_of_curve(picture, levels, places) }
    end
  end

  local function draw_curve(color)
    U.set(color)
    for _, box in ipairs(kept.boxes) do
      gfx.a = box[5]
      gfx.rect(box[1], box[2], box[3], box[4], 1)
    end
  end

  -- ---------------- The point of a band ----------------

  local function toggle_line_entry(name, block, control)
    local envelope = E.line(Panel.strip, control)
    return {
      name,
      function()
        if Panel.ready(block) then
          Panel.toggle_line(control, "Automation of " .. control.label)
        end
      end,
      on = envelope and E.line_shown(envelope),
    }
  end

  local function band_menu(block, band, number)
    local gain_line = toggle_line_entry("Automation of the Gain", block, band.gain)
    gain_line.off = not band.level
    U.menu({
      { band.name, off = true },
      {
        "Band On",
        function()
          if Panel.ready(block) then
            Panel.change((band.on and "Turn off " or "Turn on ") .. band.name, function()
              local name = "BANDENABLED" .. number - 1
              return r.TrackFX_SetNamedConfigParm(
                Panel.strip,
                block.fx,
                name,
                band.on and "0" or "1"
              )
            end)
          end
        end,
        on = band.on,
      },
      {
        "Flat",
        function()
          if band.level and Panel.ready(block, band.gain) then
            Panel.set_to_default(band.gain)
          end
        end,
        off = not band.level,
      },
      { "-" },
      toggle_line_entry("Automation of the Frequency", block, band.freq),
      gain_line,
      { "-" },
      {
        "Open Plug-in Window",
        function()
          Panel.show_window(block)
        end,
      },
    })
  end

  local function begin_point_drag(band, number)
    Panel.eq_drag = {
      point = number,
      x = M.x,
      y = M.y,
      hz = band.hz,
      db = band.db,
      turn = E.begin(
        Panel.strip,
        "EQ " .. band.name,
        { band.freq, band.level and band.gain or nil }
      ),
    }
  end

  -- Moves one direction of a point. moved: pixels of the mouse. With 0 it goes back exactly to where
  -- it was. false: the plug-in is gone
  local function turn_to_text(turn, number, control, moved, text)
    local place
    if moved == 0 then
      place = turn.list[number].at
    else
      place = E.value_of(Panel.strip, control.main.f.fx, control.main.p, text)
    end
    return not place or E.turn(turn, number, place)
  end

  -- Each direction for itself, from where the point stood: a move to the side leaves the gain alone,
  -- also one that is beyond the picture
  local function continue_point_drag(picture, band)
    local drag = Panel.eq_drag
    local dx, dy = M.x - drag.x, M.y - drag.y
    drag.moves_x = drag.moves_x or abs(dx) >= px(MOVED_FROM)
    drag.moves_y = drag.moves_y or abs(dy) >= px(MOVED_FROM)
    local is_there = true
    if drag.moves_x then
      local hz = drag.hz * (HIGHEST_HZ / LOWEST_HZ) ^ (dx / picture.curve_w)
      hz = max(min(LOWEST_HZ, drag.hz), min(max(HIGHEST_HZ, drag.hz), hz))
      is_there = turn_to_text(drag.turn, 1, band.freq, dx, ("%.1f Hz"):format(hz))
    end
    if drag.moves_y and drag.turn.list[2] then
      local db = drag.db - dy / picture.range * MOST_DB
      db = max(min(-MOST_DB, drag.db), min(max(MOST_DB, drag.db), db))
      if abs(db) < FLAT_WITHIN then
        db = 0
      end
      is_there = turn_to_text(drag.turn, 2, band.gain, dy, ("%.1f dB"):format(db)) and is_there
    end
    if not is_there then
      Panel.let_go()
    end
    U.dirty = true
  end

  -- a press on a point. false: it cannot be turned
  local function use_point_press(block, band, number, answer)
    Panel.eq_band = number
    local both =
      { label = band.name, maps = { band.freq.main, band.level and band.gain.main or nil } }
    if not Panel.ready(block, both) then
      M.held = nil
      return false
    end
    if not M.alt and not answer.double then
      begin_point_drag(band, number)
      return true
    end
    M.held = nil
    if band.level then
      Panel.set_to_default(band.gain)
    end
    return true
  end

  local function point_tip(band)
    local tip = band.name .. ": " .. E.shown(Panel.strip, band.freq)
    if band.level then
      tip = tip .. ", " .. E.shown(Panel.strip, band.gain)
    end
    return tip .. "\nDrag it. The mouse wheel makes it wider or narrower"
  end

  -- the mouse on one point. -> the answer of U.hit, or nil when nothing more is to be done now
  local function use_point(picture, block, band, number)
    local radius = px(POINT_RADIUS)
    local tip = nil
    if not Panel.eq_drag then
      tip = point_tip(band)
    end
    local answer =
      U.hit("eq" .. number, band.x - radius, band.y - radius, 2 * radius, 2 * radius, tip)
    if answer.right then
      Panel.eq_band = number
      band_menu(block, band, number)
      return nil
    end
    if answer.press then
      if not use_point_press(block, band, number, answer) then
        return nil
      end
    elseif answer.held and answer.moved and Panel.eq_drag and Panel.eq_drag.point == number then
      continue_point_drag(picture, band)
    end
    if answer.release then
      Panel.finish_eq_drag()
    end
    if answer.wheel and not M.held and Panel.ready(block, band.bandwidth) then
      Panel.eq_band = number
      Panel.turn_with_wheel(band.bandwidth, U.take_wheel() / WHEEL_NOTCH * WHEEL_STEP)
    end
    return answer
  end

  local function draw_point(band, number, is_lit, is_on, color)
    local x, y, radius, line = band.x, band.y, px(POINT_RADIUS), px(1)
    U.box(x - radius, y - radius, 2 * radius, 2 * radius, radius, C.field, band.on and 1 or 0.6)
    U.box(
      x - radius + line,
      y - radius + line,
      2 * radius - 2 * line,
      2 * radius - 2 * line,
      radius - line,
      is_lit and C.sc_label or color,
      band.on and is_on and 1 or 0.4
    )
    U.text(number, x - radius, y - radius, 2 * radius, 2 * radius, 10, C.field, "c")
  end

  -- The mouse on the points of all bands. It asks those that are on first; they are drawn last.
  -- -> the number of the band under the mouse or nil; the numbers of the bands in this order, or nil
  -- when nothing more is to be done now
  local function use_points(picture, block, bands)
    local order = {}
    for number, band in ipairs(bands) do
      if band.on then
        order[#order + 1] = number
      end
    end
    for number, band in ipairs(bands) do
      if not band.on then
        order[#order + 1] = number
      end
    end
    local hot
    for _, number in ipairs(order) do
      local band = bands[number]
      band.x = floor(x_of(picture, max(LOWEST_HZ, min(HIGHEST_HZ, band.hz))))
      band.y = floor(y_of(picture, band.level and band.db or 0))
      local answer = use_point(picture, block, band, number)
      if not answer then
        return hot, nil
      end
      if not hot and (answer.over or answer.held) then
        hot = number
      end
    end
    return hot, order
  end

  -- ---------------- The table ----------------

  local function begin_value_drag(control)
    Panel.eq_drag = {
      id = control.id,
      place = E.get(Panel.strip, control), -- where it was when the mouse was at y
      y = M.y,
      fine = Panel.is_fine(),
      turn = E.begin(Panel.strip, control.label, { control }),
    }
  end

  local function continue_value_drag()
    local drag, fine = Panel.eq_drag, Panel.is_fine()
    if fine ~= drag.fine then
      drag.fine, drag.place, drag.y = fine, drag.turn.list[1].now, M.y
    end
    local place = max(0, min(1, Panel.dragged_place(drag.place, drag.y, fine)))
    if not E.turn(drag.turn, 1, place) then
      Panel.let_go()
    end
    U.dirty = true
  end

  -- a number below the picture: drag, double-click to type, Alt-click
  local function draw_value(control, x, y, w, h, is_lit)
    local tip = control.label
      .. "\nDrag up and down, with Shift in small steps. Double-click to type, Alt-click for the default"
    local answer = U.hit(control.id, x, y, w, h, tip)
    if answer.over or answer.held then
      U.box(x, y, w, h, px(4), C.hover, 0.08)
    end
    if not U.typing("value" .. control.id, x + px(3), y, w - px(6), h, 11, C.text, "c") then
      local unit = control.label:find("Bandwidth$") and " oct" or ""
      local text = E.shown(Panel.strip, control) .. unit
      U.text(text, x + px(2), y, w - px(4), h, 11, is_lit and C.sc_label or C.sc_value, "c")
    end
    if answer.press then
      Panel.eq_band = control.band
      if not Panel.ready(control.block, control) then
        M.held = nil
        return
      end
    end
    local drag = Panel.eq_drag
    if answer.press and M.alt then
      M.held = nil
      Panel.set_to_default(control)
    elseif answer.double then
      M.held = nil
      Panel.type_value(control)
    elseif answer.press then
      begin_value_drag(control)
    elseif answer.held and answer.moved and drag and drag.id == control.id then
      continue_value_drag()
    end
    if answer.release then
      Panel.finish_eq_drag()
    end
  end

  -- a column per band and one for the volume: name, frequency, gain, bandwidth
  local function draw_table(bands, x, y, w, hot)
    local columns = #bands + 1
    local column_w = min(px(WIDEST_COLUMN), (w - px(8)) // columns)
    local left = x + (w - column_w * columns) // 2
    local row_h = px(ROW_H)
    local value_w = column_w - px(16)
    for number, band in ipairs(bands) do
      local column_x = left + (number - 1) * column_w
      local value_x = column_x + px(8)
      local is_lit = number == Panel.eq_band or number == hot
      if is_lit then
        local h = px(TABLE_H) - px(2)
        U.box(column_x + px(2), y - px(2), column_w - px(4), h, px(5), C.hover, 0.07)
      end
      local title, alpha = number .. "  " .. band.name, band.on and 0.9 or 0.5
      U.text(title, column_x + px(4), y, column_w - px(8), row_h, 10, C.sc_title, "c", alpha)
      draw_value(band.freq, value_x, y + row_h, value_w, row_h, is_lit)
      if band.level then
        draw_value(band.gain, value_x, y + 2 * row_h, value_w, row_h, is_lit)
      else
        U.text("-", column_x, y + 2 * row_h, column_w, row_h, 11, C.sc_value, "c", 0.6)
      end
      draw_value(band.bandwidth, value_x, y + 3 * row_h, value_w, row_h, is_lit)
    end
    if bands.volume then
      local column_x = left + #bands * column_w
      U.text("Volume", column_x + px(4), y, column_w - px(8), row_h, 10, C.sc_title, "c", 0.9)
      draw_value(bands.volume, column_x + px(8), y + row_h, value_w, row_h, false)
    end
  end

  -- ---------------- The view ----------------

  function Panel.draw_equalizer(x, y, w, h)
    Panel.forget_analyzer_picture()
    local block = Panel.equalizers()
    if not block then
      Panel.draw_message(
        x,
        y,
        w,
        h,
        "No equalizer on “" .. Panel.name_of(Panel.strip) .. "”",
        "Insert ReaEQ and drag the points of its curve here.",
        "Insert ReaEQ",
        insert_equalizer
      )
      return
    end
    if not E.is_online(block) then
      Panel.draw_empty_block(block, x + px(16), y + px(16), w - px(32), h - px(32))
      return
    end
    if not E.there(Panel.strip, block) then
      return
    end
    local bands = E.bands(Panel.strip, block)
    local table_h = h >= px(TABLE_FROM_H) and px(TABLE_H) or 0
    local picture = make_picture(x + px(14), y + px(12), w - px(28), h - px(24) - table_h)
    local color = block.state == "ok" and C.curve or C.dim
    draw_grid(picture)
    prepare_curve(picture, block)
    local hot, order = use_points(picture, block, bands)
    local function draw_curve_and_points()
      draw_curve(color)
      for i = order and #order or 0, 1, -1 do
        local number = order[i]
        local is_lit = number == hot or number == Panel.eq_band
        draw_point(bands[number], number, is_lit, block.state == "ok", color)
      end
    end
    if Panel.has_analyzer() then
      Panel.draw_with_analyzer(picture, draw_curve_and_points)
    else
      draw_curve_and_points()
    end
    if table_h > 0 and order then
      draw_table(bands, picture.x, picture.y + picture.h + px(8), picture.w, hot)
    end
  end
end
