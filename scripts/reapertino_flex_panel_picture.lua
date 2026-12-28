-- The picture of the Flex panel: ruler, waveforms, grid, lines and numbers. It is kept as an image
-- and painted again only when something in it changes. What the mouse touches and the playhead lie
-- over it, see reapertino_flex_panel_overlay.lua. A part of reapertino_panel_flex.lua.
--
-- From top to bottom: the ruler, the rail with the grips of the points, a lane for each region, and
-- the foot with the numbers. All places are in the image, from its left upper corner.
local r = reaper
local floor, max, min, abs = math.floor, math.max, math.min, math.abs

-- gfx images: the page of reapertino_ui.lua, and our own one
local PAGE, IMAGE = 2, 3

-- average distance of the lines, in pixels at 100%
local TOO_NARROW = 4.5 -- nearer than this there is no room for single lines: from "far away"
local FOR_DASHES = 6 -- from this on the old places are dashed over the lanes
local FOR_GRIPS = 9 -- and from this on each line has a grip
-- the quarter as wide as this: the ruler has room for beats, and for their numbers
local QUARTER_FOR_BEATS, QUARTER_FOR_BEAT_NUMBERS = 9, 46
local NARROWEST_STEP = 7 -- narrower steps of the grid are not drawn
local BAR_NUMBER_EVERY = 38 -- so much room for the number of a bar
local FAR_OFF = 15 -- ms: from far away only the numbers of hits that are further off are shown
local HIGHEST_COLUMN = 40 -- ms: from far away, as high as the rail
-- pixels: a point so far beside the view is drawn as well, part of its number may be inside
local BESIDE = 60

return function(panel)
  local U, F, C, px = panel.ui, panel.engine, panel.ui.c, panel.ui.px
  local timeline, widgets, waveform = panel.Timeline, panel.Widgets, panel.Waveform
  local view, size, round = panel.view, panel.size, panel.round
  local x_of = timeline.x_of
  local picture = {}

  -- ---------------- Pieces between two points ----------------
  -- The piece behind point i, 0: behind the first edge. Gives x of both ends, and how much it is
  -- stretched: more than 0 it is pulled, less than 0 squeezed, 1 is twice as long
  local function piece(i)
    local plan = panel.plan
    local points, edges = plan.points, plan.edges
    local from = i > 0 and points[i].t1 or edges[2]
    local to = points[i + 1] and points[i + 1].t1 or edges[4]
    return x_of(from), x_of(to), math.log(max(0.01, F.ratio(plan, i)), 2)
  end

  local function tint_alpha(stretch)
    return min(0.42, 0.05 + abs(stretch) * 0.75)
  end

  local function tint_colour(stretch)
    return stretch > 0 and C.fx_slow or C.fx_quick
  end

  local function draw_tints(first, last)
    for i = max(0, first - 1), last do
      local from, to, stretch = piece(i)
      if abs(stretch) > 0.004 then
        local left, right = max(0, round(from)), min(size.w, round(to))
        U.rect(
          left,
          size.lanes_y,
          right - left,
          size.lanes_h,
          tint_colour(stretch),
          tint_alpha(stretch)
        )
      end
    end
  end

  -- From far away the tints show what is squeezed or pulled on the whole there, not each of the
  -- narrow pieces
  local function draw_tints_from_far(first, last)
    local cell, sum = px(6), {}
    for i = max(0, first - 1), last do
      local from, to, stretch = piece(i)
      if abs(stretch) > 0.004 then
        local x, right = max(0, from), min(size.w, to)
        local c = floor(x / cell)
        while x < right do
          local cell_end = min(right, (c + 1) * cell)
          sum[c] = (sum[c] or 0) + stretch * (cell_end - x) / cell
          x = cell_end
          c = c + 1
        end
      end
    end
    for c, stretch in pairs(sum) do
      if abs(stretch) > 0.01 then
        local x = c * cell
        U.rect(
          x,
          size.lanes_y,
          min(cell, size.w - x),
          size.lanes_h,
          tint_colour(stretch),
          tint_alpha(stretch)
        )
      end
    end
  end

  -- Squeezed: two arrows that meet, pulled: two that part. For everybody who cannot tell the two
  -- tints from each other
  local function draw_arrows(first, last)
    if not panel.plan then
      return
    end
    local w, h = U.size("fx_pulled")
    for i = max(0, first - 1), last do
      local from, to, stretch = piece(i)
      if abs(stretch) > 0.02 then
        from, to = max(from, 0), min(to, size.w)
        if to - from >= w + px(24) then
          U.image(
            stretch > 0 and "fx_pulled" or "fx_squeezed",
            round((from + to - w) / 2),
            size.ruler_h + (size.lanes_y - size.ruler_h - h) // 2,
            min(1, 0.7 + abs(stretch) * 1.5)
          )
        end
      end
    end
  end

  -- ---------------- The ruler and the grid ----------------
  -- levels of F.grid_lines
  local BAR <const> = 1
  local BEAT <const> = 2
  local STEP <const> = 3
  local LINE_COLOUR = { [BAR] = C.fx_bar, [BEAT] = C.fx_beat, [STEP] = C.fx_div }

  local function draw_grid_line(x, level)
    U.rect(x, size.lanes_y, max(1, px(level == BAR and 1 or 0.5)), size.lanes_h, LINE_COLOUR[level])
    local tick = px(4)
    if level == BAR then
      tick = size.ruler_h
    elseif level == BEAT then
      tick = px(8)
    end
    U.rect(x, size.ruler_h - tick, 1, tick, level == BAR and C.fx_bar or C.fx_beat)
  end

  -- between two project times
  local function draw_ruler(from, to)
    local w, ruler_h = size.w, size.ruler_h
    U.rect(0, 0, w, ruler_h, C.fx_ruler)
    U.rect(0, ruler_h - 1, w, 1, C.fx_edge)
    local quarters = r.TimeMap2_timeToQN(0, to) - r.TimeMap2_timeToQN(0, from)
    local quarter_w = view.scale * (to - from) / max(1e-6, quarters)

    -- too narrow for the grid: beats and bars only
    local set = panel.doc.set
    local step_size = tonumber(set.grid:match("^1/(%d+)"))
    local step_w = quarter_w / 16 * (step_size and 64 / step_size or 4)
    if step_w < px(NARROWEST_STEP) then
      set = { grid = "1/4", swing = 50 }
    end
    local has_beats = quarter_w >= px(QUARTER_FOR_BEATS)
    local has_beat_numbers = quarter_w >= px(QUARTER_FOR_BEAT_NUMBERS)
    local number_every = 1 -- bars
    while quarter_w * 4 * number_every < px(BAR_NUMBER_EVERY) do
      number_every = number_every * 2
    end

    for _, line in ipairs(timeline.grid_lines("ruler", set, from, to)) do
      local time, level = line[1], line[2]
      local x = round(x_of(time))
      if x >= 0 and x < w and (level ~= BEAT or has_beats) then
        local bar = 0
        if level ~= STEP then
          bar = tonumber(timeline.bars(time):match("^(-?%d+)")) or 0
        end
        local has_number = (bar - 1) % number_every == 0
        if level ~= BAR or has_number or has_beats then
          draw_grid_line(x, level)
        end
        local text_h = ruler_h - px(4)
        if level == BAR and has_number then
          U.text(tostring(bar), x + px(4), 0, px(60), text_h, 11, C.fx_number)
        elseif level == BEAT and has_beat_numbers then
          local beat = timeline.bars(time):match("^(-?%d+%.%d+)") or ""
          U.text(beat, x + px(4), 0, px(60), text_h, 10, C.fx_good, nil, 0.75)
        end
      end
    end
  end

  -- ---------------- The lanes ----------------
  -- each column of the picture through the plan back to the base
  local function base_times()
    local plan, times = panel.plan, {}
    local first, last = panel.doc.pos, panel.doc.stop
    if plan then
      first, last = plan.edges[2], plan.edges[4]
    end
    for x = 0, size.w do
      local time = max(first, min(last, timeline.time_at(x)))
      times[x] = plan and F.back(plan, time) or time
    end
    return times
  end

  -- left, right: x of the edges of the document
  local function draw_lanes(left, right)
    local base_at = base_times()
    for i = 1, size.lane_count do
      local member = panel.doc.members[i]
      local y, h = size.lanes_y + (i - 1) * size.lane_h, size.lane_h
      if i > 1 then
        U.rect(0, y, size.w, 1, C.fx_edge)
        y, h = y + 1, h - 1
      end
      waveform.draw(panel.lanes[i], member, base_at, y, h)
      -- a region that begins later or ends earlier than the others: beside it the lane is as empty
      -- as beside all of them
      local first = max(left, min(right, round(x_of(member.pos))))
      local last = max(left, min(right, round(x_of(member.pos + member.len))))
      if first > left then
        U.rect(left, y, first - left, h, C.fx_back, 0.8)
        U.rect(first - 1, y, 1, h, C.fx_edge)
      end
      if last < right then
        U.rect(last, y, right - last, h, C.fx_back, 0.8)
        U.rect(last, y, 1, h, C.fx_edge)
      end
    end
  end

  local function draw_lane_names()
    local count = #panel.doc.members
    if count < 2 or size.lane_h < px(24) then
      return
    end
    for i = 1, size.lane_count do
      local lane, y = panel.lanes[i], size.lanes_y + (i - 1) * size.lane_h + px(4)
      local text = lane.name
      if i == size.lane_count and count > size.lane_count then
        text = text .. "  and " .. count - size.lane_count .. " more"
      end
      local w = min(px(220), U.width(text, 10))
      U.box(px(5), y, w + px(10), px(15), px(3), C.fx_back, 0.78)
      U.text(text, px(10), y, w + px(2), px(15), 10, lane.ink)
    end
  end

  -- ---------------- Points ----------------
  -- where the hits were: a line in the rail to the new place, and a dashed one
  local function draw_old_places(first, last, distance)
    local rail_h = size.lanes_y - size.ruler_h
    for i = first, last do
      local point = panel.plan.points[i]
      local old, new = round(x_of(point.t0)), round(x_of(point.t1))
      if old ~= new then
        U.rect(
          min(old, new),
          size.ruler_h + rail_h // 2,
          abs(old - new),
          max(1, px(1)),
          C.fx_ghost,
          0.7
        )
        U.rect(old, size.ruler_h + px(4), 1, rail_h - px(4), C.fx_ghost, 0.7)
        if distance >= px(FOR_DASHES) then
          for y = size.lanes_y, size.lanes_y + size.lanes_h - 1, px(6) do
            U.rect(old, y, 1, px(3), C.fx_ghost, 0.55)
          end
        end
      end
    end
  end

  local function draw_lines(first, last, distance)
    -- the nearer they are to each other, the softer
    local strength = 0.26
    if distance >= px(10) then
      strength = 0.62
    elseif distance >= px(5) then
      strength = 0.42
    end
    for i = first, last do
      local point = panel.plan.points[i]
      local is_by_hand = point.how == "hand"
      U.rect(
        round(x_of(point.t1)),
        size.lanes_y - px(2),
        max(1, px(1)),
        size.lanes_h + px(2),
        is_by_hand and C.fx_hand or C.fx_line,
        is_by_hand and 0.85 or strength
      )
    end
    local has_grips = distance >= px(FOR_GRIPS)
    for i = first, last do
      local point = panel.plan.points[i]
      local is_by_hand = point.how == "hand"
      if has_grips or is_by_hand then
        local name = is_by_hand and "fx_grip_hand" or "fx_grip"
        local w, h = U.size(name)
        U.image(
          name,
          round(x_of(point.t1)) + max(1, px(1)) // 2 - w // 2,
          size.ruler_h + (size.lanes_y - size.ruler_h - h) // 2
        )
      end
    end
  end

  -- From far away the rail shows how the timing goes through the piece: for every few pixels how far
  -- the worst hit is off, taller and warmer the more
  local function draw_skyline(first, last)
    if not panel.see.numbers then
      return
    end
    local cell, highest = px(3), size.lanes_y - size.ruler_h - px(3)
    local worst = {}
    for i = first, last do
      local point = panel.plan.points[i]
      local c, ms = floor(x_of(point.t1) / cell), abs(point.left)
      if ms > (worst[c] or 0) and not widgets.is_companion(point) then
        worst[c] = ms
      end
    end
    for c, ms in pairs(worst) do
      local x = c * cell
      if x >= 0 and x < size.w then
        local h = max(px(1), round(highest * min(1, ms / HIGHEST_COLUMN)))
        U.rect(
          x,
          size.lanes_y - px(1) - h,
          cell - max(1, px(0.5)),
          h,
          widgets.colour_of_offset(ms),
          ms <= widgets.quiet_limit() and 0.55 or 1
        )
      end
    end
  end

  -- Below each hit how far it is off, the worst first; where there is no room one is left out. From
  -- far away only those that are really off
  local function draw_numbers(first, last)
    if not panel.see.numbers then
      return
    end
    local function rounded(point)
      return round(abs(point.left))
    end
    local least = size.is_far and max(FAR_OFF, panel.doc.set.leave) or 0
    local worst_first = {}
    for i = first, last do
      local point = panel.plan.points[i]
      if rounded(point) >= least and not widgets.is_companion(point) then
        worst_first[#worst_first + 1] = point
      end
    end
    table.sort(worst_first, function(a, b)
      if rounded(a) ~= rounded(b) then
        return rounded(a) > rounded(b)
      end
      return a.t0 < b.t0
    end)

    local cell, is_used = px(6), {}
    local beside = px(size.is_far and 14 or 3)
    for _, point in ipairs(worst_first) do
      local ms = round(point.left)
      local text = ms == 0 and "0" or ("%+d"):format(ms)
      local w = U.width(text, 10)
      local x = round(x_of(point.t1)) - w // 2
      local cell1, cell2 = (x - beside) // cell, (x + w + beside) // cell
      local is_free = x >= 0 and x + w <= size.w
      for c = cell1, cell2 do
        is_free = is_free and not is_used[c]
      end
      if is_free then
        for c = cell1, cell2 do
          is_used[c] = true
        end
        local colour = widgets.colour_of_offset(point.left)
        U.text(text, x, size.foot_y, w + px(2), size.foot_h, 10, colour, nil, ms == 0 and 0.6 or 1)
      end
    end
  end

  -- ---------------- All of it ----------------
  -- Which points are in the view? Writes first_point, last_point, is_far and points_per_second into
  -- the sizes, and gives the average distance of the lines in pixels
  local function look_at_points(points)
    local first, last = 1, #points
    while points[first] and points[first].t1 < timeline.time_at(-BESIDE) do
      first = first + 1
    end
    while last >= first and points[last].t1 > timeline.time_at(size.w + BESIDE) do
      last = last - 1
    end
    size.first_point, size.last_point = first, last
    local distance = size.w
    size.points_per_second = 0
    if last > first then
      local from, to = points[first].t1, points[last].t1
      distance = (x_of(to) - x_of(from)) / (last - first)
      size.points_per_second = (last - first) / max(1e-3, to - from)
    end
    size.is_far = distance < px(TOO_NARROW)
    return distance
  end

  local function paint()
    local w, h, doc = size.w, size.h, panel.doc
    gfx.dest = IMAGE
    gfx.setimgdim(IMAGE, w, h)
    gfx.mode = 0
    local left, right = max(0, round(x_of(doc.pos))), min(w, round(x_of(doc.stop)))
    U.rect(0, 0, w, h, C.fx_back)
    U.rect(0, size.ruler_h, w, size.lanes_y - size.ruler_h, C.fx_rail)
    U.rect(0, size.foot_y, w, size.foot_h, C.fx_foot)
    U.rect(left, size.lanes_y, right - left, size.lanes_h, C.fx_lane)

    local distance = look_at_points(panel.plan and panel.plan.points or {})
    local first, last, is_far = size.first_point, size.last_point, size.is_far
    if panel.plan and is_far then
      draw_tints_from_far(first, last)
    elseif panel.plan then
      draw_tints(first, last)
    end
    draw_ruler(max(doc.pos - 1, view.start), min(doc.stop + 1, timeline.time_at(w)))
    if left > 0 then
      U.rect(0, size.lanes_y, left, size.lanes_h, C.fx_back, 0.8)
    end
    if right < w then
      U.rect(right, size.lanes_y, w - right, size.lanes_h, C.fx_back, 0.8)
    end
    draw_lanes(left, right)
    if is_far then
      draw_skyline(first, last)
    else
      if panel.see.ghosts then
        draw_old_places(first, last, distance)
      end
      draw_arrows(first, last)
      draw_lines(first, last, distance)
    end
    draw_numbers(first, last)
    draw_lane_names()
    U.rect(0, size.foot_y, w, 1, C.fx_edge)
    gfx.dest = PAGE
  end

  -- everything that changes the picture, as text
  local function state()
    return table.concat({
      panel.serial,
      view.start,
      view.scale,
      size.w,
      size.h,
      U.k,
      #panel.doc.members,
      tostring(panel.see.numbers),
      tostring(panel.see.ghosts),
      panel.sounds,
      panel.signature or "",
      size.lane_count,
    }, " ")
  end

  local painted -- the state it was painted for
  function picture.forget()
    painted = nil
  end

  -- puts the picture on the page
  function picture.draw()
    local now = state()
    if now ~= painted then
      paint()
      painted = now
    end
    gfx.a, gfx.mode = 1, 0
    gfx.blit(IMAGE, 1, 0, 0, 0, size.w, size.h, size.x, size.y, size.w, size.h)
  end

  return picture
end
