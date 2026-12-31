-- What part of the notes is seen in the Flex Pitch view, from left to right in time and from top to
-- bottom in pitch. A part of reapertino_panel_pitch.lua. x and y are pixels in the picture (x) and in
-- the lanes (y).
local floor, ceil, max, min = math.floor, math.ceil, math.max, math.min

-- pixels at 100%
local MARGIN = 14 -- beside the region when all of it is shown
local LARGEST_SCALE = 3000 -- for a second
-- height of a semitone: as it fits, and what the user can choose
local ROW_MIN, ROW_MAX, OWN_ROW_MIN, OWN_ROW_MAX = 9, 22, 7, 40

local LOWEST_PITCH, HIGHEST_PITCH = -0.5, 127.5
-- the notes that are shown as long as there are none
local DEFAULT_LOW, DEFAULT_HIGH = 57, 69
local ROWS_BESIDE = 4 -- so many rows are shown more than the notes need

return function(panel)
  local U, E, px = panel.ui, panel.engine, panel.ui.px
  local view, size = panel.view, panel.size
  local canvas = {}

  -- ---------------- Places ----------------
  function canvas.x_of(time)
    return (time - view.start) * view.scale
  end
  local x_of = canvas.x_of

  function canvas.time_at(x)
    return view.start + x / view.scale
  end

  -- the middle of a note is half a row below its upper edge
  function canvas.y_of(pitch)
    return (view.top - pitch) * view.row
  end

  function canvas.pitch_at(y)
    return view.top - y / view.row
  end

  -- fn(note, number, left, right, round) for all notes in the window. A loop plays its notes several
  -- times: round is what is to be added to a time of the source
  function canvas.each_visible(fn)
    local doc = panel.current.doc
    local stop = doc.pos + doc.len
    for _, round in ipairs(doc.rounds) do
      for i, note in ipairs(panel.current.notes) do
        local first, last = doc.heard(note)
        local from = max(doc.pos, doc.time(first + round))
        local to = min(stop, doc.time(last + round))
        if to > from then
          local left, right = x_of(from), x_of(to)
          if right > 0 and left < size.w then
            fn(note, i, left, right, round)
          end
        end
      end
    end
  end

  -- the x of the playhead, nil: it is not in the picture
  function canvas.playhead_x()
    if not panel.current or not size.y or U.covered then
      return nil
    end
    local x = x_of(panel.playhead())
    if x >= 0 and x < size.w then
      return panel.round(x)
    end
  end

  -- ---------------- Limits ----------------
  -- pixels in a second when all of the region is shown
  function canvas.smallest_scale()
    return max(1e-3, (size.w - 2 * px(MARGIN)) / max(0.01, panel.current.doc.len))
  end

  function canvas.largest_scale()
    return max(canvas.smallest_scale() * 1.5, px(LARGEST_SCALE))
  end

  local function limit_time()
    local doc = panel.current.doc
    local smallest, largest = canvas.smallest_scale(), canvas.largest_scale()
    if view.shows_all then
      view.scale = smallest
    end
    view.scale = max(smallest, min(largest, view.scale))
    local margin = px(MARGIN) / view.scale
    local first = doc.pos - margin
    local last = doc.pos + doc.len + margin - size.w / view.scale
    view.start = max(first, min(max(first, last), view.start))
  end

  -- the lowest and the highest note, as sung and where they were put
  local function find_range()
    local current = panel.current
    if not current.is_ready or #current.notes == 0 then
      if not view.low then
        view.low, view.high = DEFAULT_LOW, DEFAULT_HIGH
      end
    elseif not view.low or view.range_of ~= current.sound then
      local low, high = 200, 0
      for _, note in ipairs(current.notes) do
        low, high = min(low, note.p, note.to or 200), max(high, note.p, note.to or 0)
      end
      view.low, view.high, view.range_of = floor(low), ceil(high), current.sound
      view.own_row = nil
    end
  end

  local function limit_pitch()
    find_range()
    local fitting = size.lanes_h / (view.high - view.low + ROWS_BESIDE)
    view.row = view.own_row or max(px(ROW_MIN), min(px(ROW_MAX), fitting))
    local rows = size.lanes_h / view.row
    local has_new_height = view.height ~= size.lanes_h
    view.height = size.lanes_h
    if not view.is_scrolled and (not view.own_row or has_new_height) then
      view.top = (view.high + view.low) / 2 + rows / 2
    end
    local lowest_top = min(rows + LOWEST_PITCH, HIGHEST_PITCH)
    view.top = max(lowest_top, min(HIGHEST_PITCH, view.top))
  end

  -- keeps the view inside the region and the notes there are
  function canvas.keep_inside()
    limit_time()
    limit_pitch()
  end

  -- ---------------- Moving the view ----------------
  -- the time at x stays where it is; without x the one in the middle
  function canvas.zoom(scale, x)
    x = x or size.w / 2
    local time = canvas.time_at(x)
    local smallest = canvas.smallest_scale()
    view.scale = max(smallest, min(canvas.largest_scale(), scale))
    view.shows_all = view.scale <= smallest * 1.001
    view.start = time - x / view.scale
    U.dirty = true
  end

  -- makes the rows higher or lower. The pitch at y stays where it is
  function canvas.zoom_rows(factor, y)
    local pitch = canvas.pitch_at(y)
    view.row = max(px(OWN_ROW_MIN), min(px(OWN_ROW_MAX), view.row * factor))
    view.own_row, view.is_scrolled = view.row, true
    view.top = pitch + y / view.row
  end

  function canvas.scroll_rows(rows)
    view.top, view.is_scrolled = view.top + rows, true
  end

  -- part: of the window
  function canvas.scroll_time(part)
    view.shows_all = false
    view.start = view.start + part * size.w / view.scale
  end

  function canvas.show_all()
    view.shows_all, view.own_row, view.is_scrolled = true, nil, nil
    U.dirty = true
  end

  -- brings a note into the view
  function canvas.show_note(note)
    local doc = panel.current.doc
    local from, to = doc.time(note.a), doc.time(note.b)
    local seconds = size.w and size.w / view.scale or 1
    if from < view.start or to > view.start + seconds then
      view.shows_all = false
      view.start = (from + to) / 2 - seconds / 2
    end
    local pitch, rows = E.goal(doc.set, note), (size.lanes_h or 100) / view.row
    if pitch > view.top - 0.5 then
      view.top, view.is_scrolled = pitch + 1.5, true
    elseif pitch < view.top - rows + 0.5 then
      view.top, view.is_scrolled = pitch + rows - 1.5, true
    end
  end

  return canvas
end
