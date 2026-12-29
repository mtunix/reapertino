-- What lies over the picture of the Flex panel: the selected points, the point under the mouse with
-- its exact numbers, messages, and the playhead. A part of reapertino_panel_flex.lua.
--
-- The playhead is drawn straight on the window: while the project plays, the finished page is only
-- copied where the line was.
local floor, ceil, max, min, abs = math.floor, math.ceil, math.max, math.min, math.abs

-- gfx: the window itself, and the page of reapertino_ui.lua
local WINDOW, PAGE = -1, 2
-- gfx.clear: do not make the window black before drawing
local KEEP_WINDOW = -1

-- sizes in pixels at 100%
local HEAD = 5 -- the triangle of the playhead
local HEAD_ABOVE = 6 -- it hangs so far over the lower edge of the ruler

-- how a point got its place
local HOW = {
  hand = "Moved by hand",
  near = "Close enough",
  with = "Goes with its neighbour",
  quantise = "Quantized",
}

return function(panel)
  local U, F, C, px = panel.ui, panel.engine, panel.ui.c, panel.ui.px
  local timeline, widgets, timing = panel.Timeline, panel.Widgets, panel.Timing
  local size, round = panel.size, panel.round
  local x_of, WHITE = timeline.x_of, widgets.WHITE
  local overlay = {}

  local CARD_EDGE = { 96, 96, 98 }
  local card_box -- where the numbers of a point are: {x, y, w, h}, or nil

  -- ---------------- Points ----------------
  local function draw_point(point, grip, alpha)
    local x, thick = round(x_of(point.t1)), max(1, px(1))
    if x < 0 or x >= size.w then
      return
    end
    local left, lanes_y = size.x + x, size.y + size.lanes_y
    U.rect(left, lanes_y - px(2), thick, size.lanes_h + px(2), WHITE, alpha)
    local w, h = U.size(grip)
    local rail_h = size.lanes_y - size.ruler_h
    U.image(grip, left + thick // 2 - w // 2, size.y + size.ruler_h + (rail_h - h) // 2)
  end

  local function draw_selected()
    for _, point in ipairs(panel.plan and panel.plan.points or {}) do
      if panel.selected[point.key] then
        if not size.is_far then
          draw_point(point, "fx_grip_on", 1)
        else
          local x = round(x_of(point.t1))
          if x >= 0 and x < size.w then
            local y = size.y + size.lanes_y
            U.rect(size.x + x, y, max(1, px(1)), size.lanes_h, C.accent, 0.5)
          end
        end
      end
    end
  end

  -- the box that selects points, and the line of the grid a dragged point jumped to
  local function draw_drag()
    local drag = panel.drag
    if not drag then
      return
    end
    if drag.kind == "band" and drag.to then
      local left = max(0, x_of(min(drag.from, drag.to)))
      local right = min(size.w, x_of(max(drag.from, drag.to)))
      local y = size.y + size.lanes_y
      U.rect(size.x + left, y, right - left, size.lanes_h, C.accent, 0.18)
      U.rect(size.x + left, y, 1, size.lanes_h, C.accent, 0.8)
      U.rect(size.x + right - 1, y, 1, size.lanes_h, C.accent, 0.8)
    end
    if drag.line then
      local x, thick = round(x_of(drag.line)), max(1, px(1))
      if x >= 0 and x < size.w then
        local h = size.foot_y - size.ruler_h
        U.rect(size.x + x - thick, size.y + size.ruler_h, 3 * thick, h, C.accent, 0.55)
      end
    end
  end

  -- ---------------- The numbers of a point ----------------
  local function lateness(ms)
    local rounded = round(ms)
    if rounded == 0 then
      return "on the grid"
    end
    return abs(rounded) .. " ms " .. (rounded > 0 and "late" or "early")
  end

  -- the lines of the card: {name, value, colour of the value}
  local function card_lines(number)
    local plan = panel.plan
    local point = plan.points[number]
    local is_moved = abs(point.t1 - point.t0) > 5e-5
    local colour
    if not widgets.is_companion(point) then
      colour = widgets.colour_of_offset(point.left)
    end
    local lines = { { "Position", timeline.bars(point.t1) } }
    local function add(name, value, value_colour)
      lines[#lines + 1] = { name, value, value_colour }
    end
    if timing.has_feel(point) then
      -- how far from the line, and from where it usually lies: that is the number below it
      if is_moved then
        add("Played", lateness(point.off_line))
      end
      add("Now", lateness(point.left_line))
      local rounded = round(point.left)
      add("To the feel", rounded == 0 and "right on it" or lateness(rounded), colour)
    else
      if is_moved then
        add("Played", lateness(point.off))
      end
      add("Now", lateness(point.left), colour)
    end
    local before, behind = 100 * F.ratio(plan, number - 1), 100 * F.ratio(plan, number)
    if abs(before - 100) > 0.4 or abs(behind - 100) > 0.4 then
      add("Stretch", ("%.0f %%  |  %.0f %%"):format(before, behind))
    end
    if panel.twice[number] then
      add("Sound", "may be heard twice", C.fx_off)
    end
    return lines
  end

  -- beside the line of the point
  local function draw_card(number)
    local point, lines = panel.plan.points[number], card_lines(number)
    local how = HOW[point.how] or panel.doc.set.on and "As played" or "Flex is off"
    local name_w, line_h, widest = px(timing.has_feel(point) and 64 or 50), px(16), 0
    for _, line in ipairs(lines) do
      widest = max(widest, U.width(line[2], 11))
    end
    local w = max(widest + name_w + px(4), U.width(how, 11)) + px(20)
    local h = px(21) + #lines * line_h + px(6)
    local line_x = size.x + round(x_of(point.t1))
    local x, y = line_x + px(12), size.y + size.lanes_y + px(8)
    if x + w > U.w - px(4) then
      x = line_x - px(12) - w
    end
    x = max(size.x + px(2), x)
    if y + h > size.bottom then
      y = max(size.y + px(2), size.bottom - h - px(2))
    end
    U.box(x - 1, y - 1, w + 2, h + 2, px(6), CARD_EDGE)
    U.box(x, y, w, h, px(5), widgets.DARK)
    local ink = point.how == "hand" and C.fx_hand or C.sq_dim
    U.text(how, x + px(10), y + px(4), w - px(14), px(17), 11, ink)
    for i, line in ipairs(lines) do
      local line_y, value_w = y + px(21) + (i - 1) * line_h, w - name_w - px(18)
      U.text(line[1], x + px(10), line_y, name_w, line_h, 11, C.sq_dim)
      U.text(line[2], x + name_w + px(14), line_y, value_w, line_h, 11, line[3] or WHITE)
    end
    card_box = { x - 1, y - 1, w + 2, h + 2 }
  end

  -- ---------------- Messages ----------------
  -- what the ear has not heard yet is darker
  local function draw_unheard()
    local doc = panel.doc
    for i = 1, size.lane_count do
      local member, job = doc.members[i], panel.lanes[i].job
      local y = size.y + size.lanes_y + (i - 1) * size.lane_h
      local left = max(0, x_of(max(doc.pos, member.pos)))
      local right = min(size.w, x_of(min(doc.stop, member.pos + member.len)))
      local x = left + (right - left) * (job.done and 1 or job.progress)
      if right > x then
        U.rect(size.x + floor(x), y, ceil(right - x), size.lane_h, C.fx_back, 0.55)
      end
      if x > left and not job.done then
        U.rect(size.x + floor(x), y, max(1, px(1)), size.lane_h, C.accent, 0.9)
      end
    end
  end

  local function draw_listening()
    local search = panel.note_search
    local percent = search and search.percent or panel.percent
    local text, w = "Listening … " .. percent .. " %", px(190)
    if panel.pending then
      text = text .. ", then " .. panel.pending.name
      w = px(270)
    elseif search then
      text = text .. " to the notes"
      w = px(270)
    end
    local x = size.x + (size.w - w) // 2
    local y = size.y + size.lanes_y + size.lanes_h // 2 - px(17)
    U.box(x, y, w, px(34), px(6), widgets.DARK, 0.92)
    U.text(text, x, y + px(2), w, px(20), 12, C.sq_text, "c")
    local bar_w = w - px(28)
    U.box(x + px(14), y + px(24), bar_w, px(3), px(1), C.sq_btn2)
    U.box(x + px(14), y + px(24), bar_w * percent // 100, px(3), px(1), C.sq_blue)
  end

  local function draw_no_hits()
    local text = "No hits found. Double-click to set a point."
    if panel.doc.set.sense < 100 then
      text = "No hits found. Move Hits to the right, or double-click to set a point."
    end
    local w = min(size.w - px(20), U.width(text, 11) + px(24))
    local x, y = size.x + (size.w - w) // 2, size.y + size.lanes_y + px(8)
    U.box(x, y, w, px(22), px(5), widgets.DARK, 0.9)
    U.text(text, x + px(8), y, w - px(16), px(22), 11, C.sq_text, "c")
  end

  -- a sentence above the ruler. message: {text, answer = text of its button, fn}
  local function draw_message(message)
    local y, h = size.bar_h, size.message_h
    local amber, BLACK = C.sq_amber, widgets.BLACK
    U.rect(size.x, y, size.w, h, widgets.mix(amber, BLACK, 0.62))
    U.icon("i_info", size.x + px(8), y, px(16), h, 0.9)
    local answer = message.answer
    local button_w = answer and U.width(answer, 11) + px(22) or 0
    U.text(message.text, size.x + px(30), y, size.w - px(48) - button_w, h, 11, C.sq_text)
    if answer then
      local x = U.w - px(9) - button_w
      local button = { id = "answer", text = answer, w = button_w, fn = message.fn }
      widgets.buttons(x, y + px(3), px(20), { button }, widgets.mix(amber, BLACK, 0.25))
    end
  end

  -- instead of the picture: why there is none
  function overlay.draw_empty()
    local h = U.h - size.y
    U.rect(size.x, size.y, size.w, h, C.fx_back)
    local middle = size.y + h // 2
    if h > px(110) then
      U.icon("fx_wave", size.x, middle - px(46), size.w, px(30), 0.16)
    end
    local x, w = size.x + px(12), size.w - px(24)
    U.text(panel.why, x, middle - px(4), w, px(20), 12, C.sq_dim, "c")
  end

  -- hover: the number of the point under the mouse, or nil
  function overlay.draw(hover)
    draw_drag()
    draw_selected()
    card_box = nil
    local points = panel.plan and panel.plan.points or {}
    local point = hover and points[hover]
    if point then
      local grip = point.how == "hand" and "fx_grip_hand" or "fx_grip"
      draw_point(point, panel.selected[point.key] and "fx_grip_on" or grip, 1)
      draw_card(hover)
    end
    if not panel.is_ready then
      draw_unheard()
    end
    if not panel.is_ready or panel.pending or panel.note_search then
      draw_listening()
    elseif #points == 0 then
      draw_no_hits()
    end
    if size.message then
      draw_message(size.message)
    end
  end

  -- ---------------- The playhead ----------------
  local drawn_at -- its x in the picture, or nil

  local function draw_playhead(x)
    if not x then
      return
    end
    local top = size.y + size.ruler_h - px(HEAD_ABOVE)
    local bottom = min(size.y + size.h, size.bottom or U.h)
    local left, thick = size.x + x, max(1, px(1))
    gfx.dest = WINDOW
    local function draw_line(from, to)
      if to > from then
        U.rect(left, from, thick, to - from, WHITE, 0.9)
      end
    end
    -- not over the numbers of a point
    local box = card_box
    if box and left + thick > box[1] and left < box[1] + box[3] then
      draw_line(top, box[2])
      draw_line(box[2] + box[4], bottom)
    else
      draw_line(top, bottom)
    end
    local n = px(HEAD)
    for i = 0, n - 1 do
      local w = max(thick, 2 * (n - i) - 2 + thick)
      U.rect(left - n + i + 1, top - n + i, w, 1, WHITE, 0.95)
    end
  end

  -- after the page was put on the window
  function overlay.draw_playhead()
    drawn_at = timeline.playhead_x()
    if not U.pop then
      draw_playhead(drawn_at)
    end
  end

  -- In each round: the finished page where the line was, and the line at its new place
  function overlay.follow_playhead()
    if U.dirty or not size.y or U.pop or U.w ~= gfx.w or U.h ~= gfx.h then
      return
    end
    local x = timeline.playhead_x()
    if x == drawn_at then
      return
    end
    gfx.dest = WINDOW
    gfx.a, gfx.mode = 1, 0
    -- or REAPER would make the window black first, and all had to be copied: three times the work
    gfx.clear = KEEP_WINDOW
    if drawn_at then
      local beside = px(HEAD_ABOVE)
      local left = max(0, size.x + drawn_at - beside)
      local right = min(U.w, size.x + drawn_at + beside + px(1))
      local w, h = right - left, U.h - size.y
      gfx.blit(PAGE, 1, 0, left, size.y, w, h, left, size.y, w, h)
    end
    drawn_at = x
    draw_playhead(x)
  end

  return overlay
end
