-- The time line of the Flex panel: which part of the region is shown, and what lies at a place of the
-- picture. A part of reapertino_panel_flex.lua.
--
-- x is always counted from the left edge of the picture, in pixels.
local r = reaper
local max, min, abs = math.max, math.min, math.abs

-- sizes in pixels at 100%
local MARGIN = 14 -- beside the region when all of it is shown
local LARGEST_SCALE = 6000 -- pixels in a second
local NEAR_A_LINE = 5 -- the mouse grabs a line that is not further away
local NEAR_AN_OLD_PLACE = 3
-- shown_all: the scale may differ by this from the smallest one
local NEARLY = 1.001

return function(panel)
  local U, F = panel.ui, panel.engine
  local px, round = U.px, panel.round
  local view, size = panel.view, panel.size
  local timeline = {}

  -- ---------------- Places ----------------
  function timeline.x_of(time)
    return (time - view.start) * view.scale
  end
  local x_of = timeline.x_of

  function timeline.time_at(x)
    return view.start + x / view.scale
  end

  -- how many seconds are shown
  function timeline.length()
    return size.w / view.scale
  end

  -- ---------------- Zoom ----------------
  function timeline.smallest_scale()
    local length = panel.doc.stop - panel.doc.pos
    return max(1e-3, (size.w - 2 * px(MARGIN)) / max(0.01, length))
  end

  function timeline.largest_scale()
    return max(timeline.smallest_scale() * 1.5, px(LARGEST_SCALE))
  end

  -- keeps the view on the region
  function timeline.keep_inside()
    local doc = panel.doc
    if not doc then
      return
    end
    local smallest, largest = timeline.smallest_scale(), timeline.largest_scale()
    if view.scale <= smallest * NEARLY then
      view.shows_all = true
    end
    if view.shows_all then
      view.scale = smallest
    end
    view.scale = max(smallest, min(largest, view.scale))
    local margin = px(MARGIN) / view.scale
    view.start = max(doc.pos - margin, min(doc.stop + margin - size.w / view.scale, view.start))
  end

  -- x: this place stays where it is, nil: the middle
  function timeline.zoom(scale, x)
    x = x or size.w / 2
    local time = timeline.time_at(x)
    local smallest = timeline.smallest_scale()
    view.scale = max(smallest, min(timeline.largest_scale(), scale))
    view.shows_all = view.scale <= smallest * NEARLY
    view.start = time - x / view.scale
    U.dirty = true
  end

  function timeline.show_all()
    view.shows_all = true
    U.dirty = true
  end

  -- brings a time to the middle when it is not in the view, or right at its edge
  function timeline.show(time)
    local length = timeline.length()
    if time < view.start + length * 0.04 or time > view.start + length * 0.96 then
      view.shows_all = false
      view.start = time - length / 2
    end
    U.dirty = true
  end

  -- ---------------- The grid ----------------
  local kept_lines = {} -- [name] = {key, lines}

  -- The lines of a grid between two times, as F.grid_lines gives them. name: for whom they are kept
  function timeline.grid_lines(name, set, from, to)
    local key = table.concat({
      set.grid,
      set.swing,
      from,
      to,
      panel.Regions.change_read() or 0,
      panel.signature or "",
    }, " ")
    local kept = kept_lines[name]
    if not kept or kept.key ~= key then
      kept = { key = key, lines = F.grid_lines(set, from, to) }
      kept_lines[name] = kept
    end
    return kept.lines
  end

  -- the line of the grid for dragging that is nearest to a time, not further away than reach
  -- seconds, or nil
  function timeline.snapped(time, reach)
    local set = panel.copy(panel.doc.set)
    if panel.snap_grid ~= "" then
      set.grid = panel.snap_grid
      set.swing = 50
    end
    local best
    for _, line in ipairs(F.grid_lines(set, time - reach, time + reach)) do
      local distance = abs(line[1] - time)
      if distance <= reach and (not best or distance < abs(best - time)) then
        best = line[1]
      end
    end
    return best
  end

  -- a time as bars and beats
  function timeline.bars(time)
    local BARS_AND_BEATS = 2
    return r.format_timestr_pos(time + 1e-7, "", BARS_AND_BEATS)
  end

  -- ---------------- What is under the mouse ----------------
  -- the number of the point whose line is there. None where the lines are not drawn
  function timeline.point_at(x)
    if size.is_far then
      return nil
    end
    local points = panel.plan and panel.plan.points or {}
    local time = timeline.time_at(x)
    local before, behind = 0, #points + 1
    while behind - before > 1 do
      local middle = (before + behind) // 2
      if points[middle].t1 <= time then
        before = middle
      else
        behind = middle
      end
    end
    local best, best_distance = nil, px(NEAR_A_LINE) + 0.5
    for _, i in ipairs({ before, behind }) do
      local distance = points[i] and abs(x_of(points[i].t1) - x)
      if distance and distance <= best_distance then
        best, best_distance = i, distance
      end
    end
    return best
  end

  -- the number of the point whose old place, the dashed line, is there
  function timeline.old_place_at(x)
    if size.is_far or not panel.see.ghosts then
      return nil
    end
    local best, best_distance = nil, px(NEAR_AN_OLD_PLACE) + 0.5
    for i = size.first_point or 1, size.last_point or 0 do
      local point = panel.plan.points[i]
      if point and round(x_of(point.t0)) ~= round(x_of(point.t1)) then
        local distance = abs(x_of(point.t0) - x)
        if distance <= best_distance then
          best, best_distance = i, distance
        end
      end
    end
    return best
  end

  -- x of the playhead, or nil when it is not in the view
  function timeline.playhead_x()
    if not panel.doc or not size.y or U.covered then
      return nil
    end
    local x = x_of(panel.playhead())
    if x < 0 or x >= size.w then
      return nil
    end
    return round(x)
  end

  return timeline
end
