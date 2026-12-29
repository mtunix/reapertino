-- Draws the notes of the Flex Pitch view over the rows of a piano, the ruler above them, and how far
-- they are off below them. A part of reapertino_panel_pitch.lua.
--
-- All this is an image of its own that is painted only when something in it changes. The keys at the
-- left are drawn in each pass.
local r = reaper
local floor, ceil, max, min, abs = math.floor, math.ceil, math.max, math.min, math.abs

local WHITE, BLACK = { 255, 255, 255 }, { 0, 0, 0 }
local BLACK_KEYS = { [1] = true, [3] = true, [6] = true, [8] = true, [10] = true }
local WHITE_KEY, BLACK_KEY = { 206, 206, 208 }, { 44, 44, 46 }
local KEY_EDGE, KEY_TEXT = { 130, 130, 132 }, { 40, 40, 42 }
local BLACK_KEY_LENGTH = 0.64 -- of the white ones

-- images of gfx: the page of the window, see reapertino_ui.lua, and that of the picture
local PAGE, IMAGE = 2, 4

local SILENCE = -90 -- dB
-- a note is as thick as it is loud: so many dB below the loudest one nearly nothing is left of it
local THINNEST, QUIET = 0.12, 34

return function(panel)
  local U, E, C, px = panel.ui, panel.engine, panel.ui.c, panel.ui.px
  local size, view, see = panel.size, panel.view, panel.see
  local canvas, mix, round = panel.Canvas, panel.mix, panel.round
  local picture = {}

  -- Where the notes are, in pixels of the picture, for the mouse:
  -- {note, number, x, y, w, h, round}, see canvas.each_visible for the round
  picture.boxes = {}

  -- the colour for a note that is so many cents beside its pitch: quiet while it is close enough,
  -- then amber, then red
  function picture.colour_of_offset(cents)
    local QUIET_UNTIL, AMBER, RED = 12, 30, 50
    cents = abs(cents)
    if cents <= QUIET_UNTIL then
      return C.fx_good
    elseif cents < AMBER then
      return mix(C.fx_good, C.fx_off, (cents - QUIET_UNTIL) / (AMBER - QUIET_UNTIL))
    end
    return mix(C.fx_off, C.fx_bad, min(1, (cents - AMBER) / (RED - AMBER)))
  end

  -- fn(pitch, top, bottom) for all rows that are seen, pixels from the upper edge of the lanes. Of a row
  -- at the edge there may be so little that both are the same
  local function each_row(fn)
    for pitch = floor(view.top) + 1, floor(view.top - size.lanes_h / view.row) - 1, -1 do
      local top = max(0, canvas.y_of(pitch + 0.5))
      local bottom = min(size.lanes_h, canvas.y_of(pitch - 0.5))
      if bottom > top then
        fn(pitch, round(top), round(bottom))
      end
    end
  end

  -- ---------------- Rows ----------------
  -- the rows of the piano: black keys are darker, and what lies outside of the scale is darker still
  local function draw_rows(left, right)
    local set, w = panel.current.doc.set, right - left
    local has_scale = set.scale ~= "chromatic"
    each_row(function(pitch, top, bottom)
      local y, h = size.lanes_y + top, bottom - top
      if has_scale then
        if not E.in_scale(set, pitch) then
          U.rect(left, y, w, h, BLACK, 0.26)
        elseif pitch % 12 == set.root then
          U.rect(left, y, w, h, WHITE, 0.035)
        end
      elseif BLACK_KEYS[pitch % 12] then
        U.rect(left, y, w, h, BLACK, 0.2)
      end
      local is_c = pitch % 12 == 0
      local line, alpha = is_c and C.fx_beat or C.fx_div, is_c and 0.8 or 0.45
      U.rect(left, size.lanes_y + bottom - 1, w, 1, line, alpha)
    end)
  end

  -- ---------------- Bars and beats ----------------
  local BAR, BEAT = 1, 2 -- levels of lines, 3 and more are parts of a beat

  -- "12.3" of the bar 12, beat 3
  local function bar_and_beat(time)
    local MEASURES_BEATS = 2
    return r.format_timestr_pos(time + 1e-7, "", MEASURES_BEATS)
  end

  -- {{time, level}, ...}, and how many pixels a quarter note is wide
  local function grid_lines(from, to)
    local quarters = r.TimeMap2_timeToQN(0, to) - r.TimeMap2_timeToQN(0, from)
    local quarter = view.scale * (to - from) / max(1e-6, quarters)
    local grid = "1/4"
    if quarter > px(120) then
      grid = "1/16"
    elseif quarter > px(60) then
      grid = "1/8"
    end
    return panel.shared.flex.grid_lines({ grid = grid, swing = 50 }, from, to), quarter
  end

  local LINE_COLOURS = { C.fx_bar, C.fx_beat }

  local function draw_ruler_and_lines()
    local w, doc = size.w, panel.current.doc
    U.rect(0, 0, w, size.ruler_h, C.fx_ruler)
    U.rect(0, size.ruler_h - 1, w, 1, C.fx_edge)
    local lines, quarter =
      grid_lines(max(doc.pos - 1, view.start), min(doc.pos + doc.len + 1, canvas.time_at(w)))
    local has_beats, bars_in_step = quarter >= px(9), 1
    while quarter * 4 * bars_in_step < px(38) do
      bars_in_step = bars_in_step * 2
    end
    local text_h = size.ruler_h - px(4)
    for _, line in ipairs(lines) do
      local x, level = round(canvas.x_of(line[1])), line[2]
      local is_bar = level == BAR
      if x >= 0 and x < w and (is_bar or has_beats) then
        local bar = is_bar and tonumber(bar_and_beat(line[1]):match("^(-?%d+)")) or 0
        local has_number = is_bar and (bar - 1) % bars_in_step == 0
        if has_number or has_beats then
          local thick = max(1, px(is_bar and 1 or 0.5))
          local colour = LINE_COLOURS[level] or C.fx_div
          U.rect(x, size.lanes_y, thick, size.lanes_h, colour, is_bar and 0.8 or 0.6)
          local tick = is_bar and size.ruler_h or level == BEAT and px(8) or px(4)
          U.rect(x, size.ruler_h - tick, 1, tick, is_bar and C.fx_bar or C.fx_beat)
        end
        if has_number then
          U.text(tostring(bar), x + px(4), 0, px(60), text_h, 11, C.fx_number)
        elseif level == BEAT and quarter >= px(46) then
          local beat = bar_and_beat(line[1]):match("^(-?%d+%.%d+)") or ""
          U.text(beat, x + px(4), 0, px(60), text_h, 10, C.fx_good, nil, 0.75)
        end
      end
    end
  end

  -- ---------------- Notes ----------------
  -- A line through points {x, y}, thick pixels wide. gap: {from, to}, there it is faint, because a name
  -- stands there
  local function draw_line(points, colour, alpha, thick, gap)
    for i = 2, #points do
      local a, b = points[i - 1], points[i]
      local is_faint = gap and a[1] >= gap[1] and a[1] < gap[2]
      U.set(colour, is_faint and alpha * 0.28 or alpha)
      for k = 0, thick - 1 do
        local beside = k - (thick - 1) / 2
        gfx.line(a[1], a[2] + beside, b[1], b[2] + beside, 1)
      end
    end
  end

  -- The sung line of a note as points of the picture, thinned to one for each pixel. is_now: with the
  -- correction
  local function sung_line(note, time_round, is_now)
    local doc, track, curve = panel.current.doc, panel.current.track, panel.current.curve
    local body = E.body(track, note)
    local points, last_x = {}, -9
    for k = 1, body.count do
      local i = body.first + k - 1
      if track.p[i] then
        local x = canvas.x_of(doc.time(track.t0 + (i - 1) * track.dt + time_round))
        if x - last_x >= 0.8 then
          local pitch = body.heard[k] + (is_now and curve.shift[i] or 0)
          points[#points + 1] = { x, size.lanes_y + canvas.y_of(pitch) }
          last_x = x
        end
      end
    end
    return points
  end

  -- how loud the loudest moment of all notes is, dB
  local function find_peak(entry)
    local peak = SILENCE
    for _, note in ipairs(entry.notes) do
      local body = E.body(entry.track, note)
      for i = body.first, body.last do
        peak = max(peak, entry.track.e[i] or SILENCE)
      end
    end
    return peak
  end

  -- the note as a body: thick where it is loud
  local function draw_body(note, time_round, left, right, y, h)
    local current = panel.current
    local doc, track = current.doc, current.track
    for x = left, right - 1 do
      local place = doc.place(canvas.time_at(x)) - time_round
      local frame = floor((place - track.t0) / track.dt + 1.5)
      local loudness = track.e[max(1, min(track.n, frame))] or SILENCE
      local part = 1 + (loudness - current.peak + (note.gain or 0)) / QUIET
      local thick = max(1, h * max(THINNEST, min(1, part)))
      U.rect(x, y + (h - thick) / 2, 1, thick, current.ink, 0.62)
    end
  end

  -- where the note was sung
  local function draw_ghost(box)
    local y = size.lanes_y + round(canvas.y_of(box.note.p)) - box.h // 2
    U.box(box.x, y, box.w, box.h, px(3), C.fx_ghost, 0.13)
    if abs(y - box.y) > px(5) then
      draw_line(sung_line(box.note, box.round), C.fx_ghost, 0.55, 1)
    end
  end

  local function draw_note(box)
    local set, note = panel.current.doc.set, box.note
    local goal = set.on and E.goal(set, note) or note.p
    if see.ghosts and abs(goal - note.p) > 0.005 then
      draw_ghost(box)
    end
    U.box(box.x, box.y, box.w, box.h, px(3), panel.current.ink, 0.30)
    local left, right = max(0, box.x), min(size.w, box.x + box.w)
    draw_body(note, box.round, left, right, box.y, box.h)
    if E.touched(note) and box.w > px(6) then
      local thick = max(1, px(1.5))
      U.rect(box.x + px(2), box.y + box.h - thick, box.w - px(4), thick, C.fx_hand, 0.95)
    end
  end

  -- its name, when there is room for it: {text, x, y, w}
  local function name_of(box)
    if box.w < px(30) or box.h < px(12) then
      return nil
    end
    local text = E.name(E.named(panel.current.doc.set, box.note))
    local w = U.width(text, 10)
    if box.w >= w + px(12) then
      return { text = text, x = box.x + px(5), y = box.y, w = w + px(2) }
    end
  end

  -- Draws the bars of all notes. Gives their boxes, and [box number of the note and its round] = name
  local function draw_notes()
    local set, w = panel.current.doc.set, size.w
    local h = max(px(7), min(px(20), round(view.row) - 1))
    local boxes, names = {}, {}
    canvas.each_visible(function(note, number, left, right, time_round)
      local goal = set.on and E.goal(set, note) or note.p
      local y = size.lanes_y + round(canvas.y_of(goal)) - h // 2
      if y <= size.lanes_y - 2 * h or y >= size.lanes_y + size.lanes_h + h then
        return
      end
      local from, to = floor(max(-px(4), left)), ceil(min(w + px(4), right))
      local box = {
        note = note,
        number = number,
        x = from,
        y = y,
        w = max(2, to - from),
        h = h,
        round = time_round,
      }
      draw_note(box)
      boxes[#boxes + 1] = box
      box.name = name_of(box)
      if box.name then
        names[#names + 1] = box.name
      end
    end)
    picture.boxes = boxes
    return names
  end

  -- how the voice goes now, over all bars
  local function draw_sung_lines()
    local function name_at(note, time_round)
      for _, box in ipairs(picture.boxes) do
        if box.note == note and box.round == time_round then
          return box.name
        end
      end
    end
    local thick = max(1, round(px(1.4)))
    canvas.each_visible(function(note, _, _, _, time_round)
      local name = name_at(note, time_round)
      local gap = name and { name.x - px(2), name.x + name.w }
      draw_line(sung_line(note, time_round, true), WHITE, 0.85, thick, gap)
    end)
  end

  -- How far each note is beside its pitch, in cents. The worst come first, where there is no room one
  -- is left out
  local function draw_numbers()
    local list = {}
    for _, box in ipairs(picture.boxes) do
      local cents = round(E.beside(panel.current.doc.set, box.note, true) * 100)
      list[#list + 1] = { box = box, cents = cents }
    end
    table.sort(list, function(a, b)
      if abs(a.cents) ~= abs(b.cents) then
        return abs(a.cents) > abs(b.cents)
      end
      return a.box.x < b.box.x
    end)
    local is_used, cell = {}, px(6)
    for _, entry in ipairs(list) do
      local box, cents = entry.box, entry.cents
      local text = cents == 0 and "0" or ("%+d"):format(cents)
      local w = U.width(text, 10)
      local x = box.x + (box.w - w) // 2
      local first, last = (x - px(3)) // cell, (x + w + px(3)) // cell
      local is_free = x >= 0 and x + w <= size.w
      for k = first, last do
        is_free = is_free and not is_used[k]
      end
      if is_free then
        for k = first, last do
          is_used[k] = true
        end
        local colour, alpha = picture.colour_of_offset(cents), cents == 0 and 0.6 or 1
        U.text(text, x, size.foot_y, w + px(2), size.foot_h, 10, colour, nil, alpha)
      end
    end
  end

  -- ---------------- All of it ----------------
  local function paint()
    local w, h, doc = size.w, size.h, panel.current.doc
    gfx.dest = IMAGE
    gfx.setimgdim(IMAGE, w, h)
    gfx.mode = 0
    local left = max(0, round(canvas.x_of(doc.pos)))
    local right = min(w, round(canvas.x_of(doc.pos + doc.len)))
    U.rect(0, 0, w, h, C.fx_back)
    U.rect(left, size.lanes_y, right - left, size.lanes_h, C.fx_lane)
    draw_rows(left, right)
    draw_ruler_and_lines()
    if panel.current.is_ready then
      panel.current.peak = panel.current.peak or find_peak(panel.current)
      local names = draw_notes()
      draw_sung_lines()
      for _, name in ipairs(names) do
        local bar_h = picture.boxes[1].h
        U.text(name.text, name.x, name.y, name.w, bar_h, 10, WHITE, nil, 0.95)
      end
      if see.numbers then
        draw_numbers()
      end
    end
    -- beside the region
    if left > 0 then
      U.rect(0, size.lanes_y, left, size.lanes_h, C.fx_back, 0.8)
    end
    if right < w then
      U.rect(right, size.lanes_y, w - right, size.lanes_h, C.fx_back, 0.8)
    end
    if size.foot_h > 0 then
      U.rect(0, size.foot_y, w, 1, C.fx_edge)
    end
    gfx.dest = PAGE
  end

  -- a text with everything the image depends on
  local function state()
    return table.concat({
      panel.serial,
      view.start,
      view.scale,
      view.top,
      view.row,
      size.w,
      size.h,
      U.k,
      tostring(see.numbers),
      tostring(see.ghosts),
      tostring(panel.current.is_ready),
      panel.current.sound,
    }, " ")
  end

  -- paints the image again when it has to be another one
  local painted -- the state it was painted for, or nil
  function picture.update()
    local now = state()
    if now ~= painted then
      paint()
      painted = now
    end
  end

  function picture.forget()
    painted = nil
  end

  -- puts it on the page
  function picture.draw()
    gfx.a, gfx.mode = 1, 0
    gfx.blit(IMAGE, 1, 0, 0, 0, size.w, size.h, size.x, size.y, size.w, size.h)
  end

  -- the keys at the left edge. sounding: the note that sounds now, or nil
  function picture.draw_keys(sounding)
    local x, w = size.side_w, size.keys_w
    U.rect(x, size.y, w, size.h, C.fx_ruler)
    each_row(function(pitch, top, bottom)
      if bottom == top then
        return
      end
      local y, h = size.y + size.lanes_y + top, bottom - top - 1
      local is_black = BLACK_KEYS[pitch % 12]
      U.rect(x, y, w - 1, h, is_black and BLACK_KEY or WHITE_KEY)
      if is_black then
        local length = floor(w * BLACK_KEY_LENGTH)
        U.rect(x + length, y, w - 1 - length, h, WHITE_KEY)
        local middle = size.y + size.lanes_y + (top + bottom) // 2
        U.rect(x + length, middle, w - 1 - length, 1, KEY_EDGE)
      end
      if pitch == sounding then
        U.rect(x, y, w - 1, h, C.accent, 0.75)
      end
      if pitch % 12 == 0 and bottom - top >= px(9) then
        U.text(E.name(pitch), x, y, w - px(4), h, 10, KEY_TEXT, "r")
      end
    end)
    U.rect(x + w - 1, size.y, 1, size.h, C.fx_edge)
    U.rect(x, size.y, w, size.ruler_h, C.fx_ruler)
    U.rect(x, size.y + size.foot_y, w, size.foot_h, C.fx_foot)
  end

  return picture
end
