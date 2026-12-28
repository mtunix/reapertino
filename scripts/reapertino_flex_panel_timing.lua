-- The small picture in the settings of the Flex panel: how all hits lie around their lines, before
-- (faint) and now (strong). Left is early, right is late. A part of reapertino_panel_flex.lua.
local floor, ceil, max, min, abs = math.floor, math.ceil, math.max, math.min, math.abs

-- ms at both ends: the smallest one that all hits fit into. {up to so many ms, reach}
local REACHES = { { 18, 20 }, { 36, 40 }, { 70, 80 } }
local LARGEST_REACH = 160
-- ms: usual places that are closer than this get one mark
local ONE_MARK = 5
-- a mark needs at least so many hits, and this part of all
local HITS_FOR_MARK, PART_FOR_MARK = 2, 0.03
-- ms: a hit is wider than a line, about by so much
local HILL_WIDTH = 2.2
-- ms after which a hill is red
local RED_AFTER = 30

return function(panel)
  local U, C, px = panel.ui, panel.ui.c, panel.ui.px
  local widgets, round = panel.Widgets, panel.round
  local WHITE, mix = widgets.WHITE, widgets.mix
  local timing = {}

  local CALM = mix(C.sq_green, WHITE, 0.12)

  -- does this hit go to where its beat usually lies, not to the line?
  function timing.has_feel(point)
    return point.goal and abs(point.goal - point.grid) > 5e-4
  end

  -- the hits that count, those that only go along with a louder one left out when there are others.
  -- Second value: true when Quantize keeps a feel
  local function hits_to_show()
    local all, own, has_feel = panel.plan.points, {}, false
    for _, point in ipairs(all) do
      if not widgets.is_companion(point) then
        own[#own + 1] = point
        has_feel = has_feel or timing.has_feel(point)
      end
    end
    return #own > 0 and own or all, has_feel
  end

  -- where the hits usually lie, in ms: places that are nearly the same get one mark, those of a few
  -- hits none
  local function usual_places(points)
    local offsets, groups = {}, {}
    for i, point in ipairs(points) do
      offsets[i] = (point.goal - point.grid) * 1000
    end
    table.sort(offsets)
    for _, ms in ipairs(offsets) do
      local group = groups[#groups]
      if group and ms - group.sum / group.count < ONE_MARK then
        group.sum, group.count = group.sum + ms, group.count + 1
      else
        groups[#groups + 1] = { sum = ms, count = 1 }
      end
    end
    local places = {}
    for _, group in ipairs(groups) do
      if group.count >= max(HITS_FOR_MARK, #points * PART_FOR_MARK) then
        places[#places + 1] = group.sum / group.count
      end
    end
    return places
  end

  -- ms at both ends of the picture. before, now: the names of the fields with the offsets
  local function reach_for(points, before, now)
    local furthest = 0
    for _, point in ipairs(points) do
      furthest = max(furthest, abs(point[before]), abs(point[now]))
    end
    for _, step in ipairs(REACHES) do
      if furthest <= step[1] then
        return step[2]
      end
    end
    return LARGEST_REACH
  end

  -- A soft hill for all hits together: the height for each column from 0 to w. x_of: ms -> column.
  -- Second value: the highest one
  local function hill(points, field, x_of, w, reach)
    local width = max(px(HILL_WIDTH), w * HILL_WIDTH / reach / 2)
    local beside = ceil(width * 2.6)
    local weights = {}
    for x = -beside, w + beside do
      weights[x] = 0
    end
    for _, point in ipairs(points) do
      local x = x_of(point[field])
      weights[x] = weights[x] + 0.4 + 0.6 * (point.v or 1)
    end
    local shape = {}
    for d = -beside, beside do
      shape[d] = math.exp(-d * d / (2 * width * width))
    end
    local heights, highest = {}, 0
    for x = 0, w do
      heights[x] = 0
    end
    for x = -beside, w + beside do
      local weight = weights[x]
      if weight > 0 then
        for d = -beside, beside do
          local column = x + d
          if column >= 0 and column <= w then
            heights[column] = heights[column] + weight * shape[d]
          end
        end
      end
    end
    for x = 0, w do
      highest = max(highest, heights[x])
    end
    return heights, highest
  end

  -- the colour for hits that are so many ms off. usual: see usual_places
  local function colour_at(ms, usual)
    if not widgets.grid_fits() then
      return C.fx_good
    end
    if usual[1] then
      local nearest = 1e9
      for _, place in ipairs(usual) do
        nearest = min(nearest, abs(ms - place))
      end
      ms = nearest
    end
    local heat = (abs(ms) - panel.doc.set.leave * 0.6) / RED_AFTER
    if heat <= 0 then
      return CALM
    elseif heat < 0.5 then
      return mix(CALM, C.fx_off, heat * 2)
    end
    return mix(C.fx_off, C.fx_bad, min(1, heat * 2 - 1))
  end

  local function average_text(has_feel, is_moved)
    local stats = panel.plan.stats
    local text = widgets.in_ms(stats.after)
    if is_moved then
      text = widgets.in_ms(stats.before) .. " → " .. text
    end
    return text .. (has_feel and " off their usual place" or " off on average")
  end

  -- ---------------- Drawing ----------------
  -- Where things are: the hills stand on `base`, from `left` on and `columns` wide; `centre` is the
  -- line. reach: ms at both ends
  local function place_hills(x, y, w, h, reach)
    local head_h, foot_h = px(17), px(15)
    local columns = w - px(16)
    return {
      left = x + px(8),
      columns = columns,
      centre = columns / 2,
      top = y + head_h,
      inner_h = h - head_h - foot_h,
      base = y + h - foot_h,
      foot_h = foot_h,
      reach = reach,
    }
  end

  -- what Quantize leaves alone
  local function draw_leave(at, leave)
    local half = leave * (at.centre - 2) / at.reach
    U.rect(at.left + floor(at.centre - half), at.top, ceil(2 * half), at.inner_h, WHITE, 0.045)
  end

  -- height: fn(value of the hill) gives pixels
  local function draw_hill_before(at, heights, height)
    local last = 0
    for i = 0, at.columns do
      local tall = floor(height(heights[i]))
      U.rect(at.left + i, at.base - tall, 1, tall, WHITE, 0.09)
      if tall > 0 or last > 0 then
        U.rect(at.left + i, at.base - max(tall, last), 1, max(1, abs(tall - last)), WHITE, 0.34)
      end
      last = tall
    end
  end

  local function draw_hill_now(at, heights, height, usual)
    for i = 0, at.columns do
      local tall = height(heights[i])
      local full = floor(tall)
      if tall > 0.3 then
        local colour = colour_at((i - at.centre) * at.reach / (at.centre - 2), usual)
        U.rect(at.left + i, at.base - full, 1, full, colour, 0.82)
        U.rect(at.left + i, at.base - full - 1, 1, 1, colour, 0.82 * (tall - full))
      end
    end
  end

  -- the line, the marks for the usual places, and the ms at both ends
  local function draw_scale(at, usual, column_of)
    U.rect(at.left, at.base, at.columns, 1, C.fx_pic_line)
    U.rect(at.left + floor(at.centre), at.top, 1, at.inner_h, WHITE, 0.5)
    for _, place in ipairs(usual) do
      local mark = at.left + column_of(place)
      U.rect(mark - px(3), at.top - px(1), 2 * px(3) + 1, max(1, px(2)), C.fx_hand)
      U.rect(mark, at.top, 1, at.inner_h, C.fx_hand, 0.75)
    end
    local half, y = at.columns // 2, at.base + 1
    U.text(at.reach .. " ms early", at.left, y, half, at.foot_h, 10, C.sq_dim)
    U.text(
      at.reach .. " ms late",
      at.left + half,
      y,
      at.columns - half,
      at.foot_h,
      10,
      C.sq_dim,
      "r"
    )
  end

  local function draw_all_hits(x, y, w, h)
    local points, has_feel = hits_to_show()
    -- With a feel all is shown beside the line, and marks tell where the hits usually lie: so the
    -- late snare stays a hill of its own, only narrower
    local before, now, usual = "off", "left", {}
    if has_feel then
      before, now, usual = "off_line", "left_line", usual_places(points)
    end
    local reach = reach_for(points, before, now)
    local at = place_hills(x, y, w, h, reach)
    local function column_of(ms)
      return round(at.centre + max(-reach, min(reach, ms)) * (at.centre - 2) / reach)
    end
    local hill_before, highest_before = hill(points, before, column_of, at.columns, reach)
    local hill_now, highest_now = hill(points, now, column_of, at.columns, reach)
    local highest = max(highest_before, highest_now)
    -- the root keeps the small hills visible beside a high one
    local function height(v)
      return (at.inner_h - px(3)) * (v / highest) ^ 0.6
    end

    local set = panel.doc.set
    if not has_feel and set.quantize and set.on and set.leave > 0 then
      draw_leave(at, set.leave)
    end
    local is_moved = panel.plan.stats.moved > 0
    if is_moved then
      draw_hill_before(at, hill_before, height)
    end
    draw_hill_now(at, hill_now, height, usual)
    draw_scale(at, usual, column_of)
    U.text(average_text(has_feel, is_moved), x, y + px(2), w, px(15), 11, C.sq_text, "c")

    local count = #panel.plan.points
    local tip = count .. panel.plural(count, " hit", " hits") .. ". Faint: as played, strong: now"
    if has_feel then
      tip = tip .. ". Amber: where hits usually lie"
    end
    U.hit("timing", x, y, w, h, tip)
  end

  function timing.draw(x, y, w, h)
    U.box(x, y, w, h, px(5), C.fx_pic)
    local text
    if not panel.is_ready then
      text = "Listening … " .. panel.percent .. " %"
    elseif not panel.plan or #panel.plan.points == 0 then
      text = #panel.hits == 0 and "No hits found" or "No hits inside"
    end
    if text then
      U.text(text, x, y, w, h, 11, C.sq_dim, "c")
    else
      draw_all_hits(x, y, w, h)
    end
  end

  return timing
end
