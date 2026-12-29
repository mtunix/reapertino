-- Dragging a number of the list up and down. A part of reapertino_panel_lists.lua.
--
-- The list shows where it goes, the project changes once, when the mouse lets go: what somebody
-- else does in the meantime, also Undo, stays whole.
--
-- panel.drag =
--   row, rows    the line under the mouse; all lines that go along, this one first
--   moving       the same as {[row] = true}
--   what         which number: see Columns.meaning
--   part         which part of it: see Columns.part_at
--   steps        how many steps the mouse has gone
--   distance     how far that is for the first line, in the unit of the column
--   shown_distance  events only: how far the edit really goes, at the limits it stops
--   how          nil, "past" or "same": see Edits.change
--   events       events only: the region as it was at the beginning
--   list, project   where it began
return function(panel)
  local r = reaper
  local U, Data, Rows, Edits = panel.ui, panel.data, panel.Rows, panel.Edits
  local Numbers, Columns = panel.Numbers, panel.Columns
  local Mouse = U.mouse
  local floor, max, min = math.floor, math.max, math.min
  local Drag = {}

  local SHORTEST = 1 / 960 -- one tick, in quarter notes
  -- a tempo is dragged by whole beats per minute in front of the point, by hundredths behind it
  local FINE_TEMPO_STEP = 0.01

  function Drag.start(row, column, part)
    local what = Columns.meaning(row, column)
    if not what or not Columns.can_be_dragged(row, what) then
      return
    end
    local rows = Rows.selected(row)
    local moving = {}
    for _, other in ipairs(rows) do
      moving[other] = true
    end
    panel.drag = {
      row = row,
      rows = rows,
      moving = moving,
      what = what,
      part = part,
      steps = 0,
      distance = 0,
      events = row.k and panel.events or nil,
      list = panel.list(),
      project = r.EnumProjects(-1),
    }
  end

  -- reason: a sentence for the user
  function Drag.cancel(reason)
    if not panel.drag then
      return
    end
    panel.drag = nil
    Mouse.held = nil
    Rows.load()
    if reason then
      U.say(reason, true)
    end
  end

  -- How many steps a number goes for each pixel (at 100 percent). Shift is finer.
  local function steps_per_pixel()
    local drag = panel.drag
    local what = drag.what
    local is_fine = Mouse.shift and not Mouse.alt
    local is_place = what == "t" or what == "len"
    if what == "info" then
      return is_fine and 1 or 32
    end
    local last_part = panel.as_time and 5 or 4
    if is_place and drag.part >= last_part or what == "bpm" and drag.part == 2 then
      return is_fine and 0.25 or 1
    elseif is_place or what == "value" then
      return 0.15
    end
    return is_fine and 0.1 or 0.5
  end

  -- How far the first line goes with so many steps.
  local function distance_of(steps)
    local drag = panel.drag
    local row, what, part = drag.row, drag.what, drag.part
    if what == "t" and panel.page ~= "signature" then
      if row.k then
        local q = Data.q(drag.events, row.t)
        return Data.way(drag.events, row.t, Numbers.step_position(q, part, steps) - q)
      end
      return Numbers.step_position(row.q, part, steps) - row.q
    elseif what == "len" then
      local end_q = Rows.end_of(row)
      local distance = Numbers.step_end(Rows.start_of(row), end_q, part, steps) - end_q
      if row.k then
        return Data.way(drag.events, row.b, distance)
      end
      return distance
    elseif what == "bpm" and part == 2 then
      return steps * FINE_TEMPO_STEP
    end
    return steps
  end

  -- The way that all lines can go before the first one reaches its limit.
  local function common_distance(distance)
    local what = panel.drag.what
    for _, row in ipairs(panel.drag.rows) do
      if what == "bpm" then
        if distance < 0 then
          distance = max(distance, min(0, Data.SLOWEST - row.bpm))
        else
          distance = min(distance, max(0, Data.FASTEST - row.bpm))
        end
      elseif what == "len" and row.e then
        distance = max(distance, min(0, SHORTEST - (row.e - row.q)))
      elseif what == "t" and panel.page == "signature" then
        distance = max(distance, 1 - row.m)
      elseif what == "t" then
        distance = max(distance, -row.q)
      elseif what == "value" then
        distance = max(distance, 1 - row.n)
      end
    end
    return distance
  end

  -- The mouse has gone so many pixels down since the button was pressed.
  function Drag.move(pixels)
    local drag = panel.drag
    local steps = floor(-pixels / U.k * steps_per_pixel() + 0.5)
    local how
    if Mouse.alt then
      how = Mouse.shift and "same" or "past"
    end
    if steps == drag.steps and how == drag.how then
      return
    end
    drag.steps, drag.how = steps, how
    drag.distance = distance_of(steps)
    U.dirty = true
    if drag.events then
      local obstacle = Data.item_lock_message(drag.events.item)
      if obstacle then
        Drag.cancel(obstacle)
        return
      end
      local edits, distance = Data.plan(drag.events, drag.rows, drag.what, drag.distance, how)
      drag.shown_distance = edits and distance or 0
    elseif not how then
      drag.distance = common_distance(drag.distance)
    end
  end

  -- The button went up: one undo step.
  function Drag.drop()
    local drag = panel.drag
    panel.drag = nil
    if drag.steps == 0 or drag.distance == 0 then
      return
    end
    if drag.events then
      panel.events = drag.events
      Edits.change(drag.rows, drag.what, drag.distance, drag.how)
      if panel.events == drag.events then
        -- stopped at its limit: nothing done
        Rows.load()
      end
      return
    end
    local rows = Data.current_rows(drag.rows, drag.list)
    if not rows then
      Rows.load()
      U.say(Data.GONE, true)
    elseif drag.what == "value" then
      Edits.set_signature(rows, rows[1].n + drag.distance)
    else
      Edits.change(rows, drag.what, drag.distance, drag.how)
    end
  end

  -- Ends a drag when its list is not there any more. To be called before the list is drawn.
  function Drag.check()
    local drag = panel.drag
    if not drag then
      return
    end
    if drag.list ~= panel.list() or drag.project ~= r.EnumProjects(-1) or not Mouse.held then
      Drag.cancel()
    elseif drag.events and not Data.alive(drag.events) then
      -- Undo while the mouse is down
      Drag.cancel(Data.GONE)
    end
  end

  -- How far this number of a line is away from what is in the project.
  function Drag.offset(row, what)
    local drag = panel.drag
    if not drag or drag.what ~= what or not drag.moving[row] then
      return 0
    end
    if drag.how == "same" and row ~= drag.row and not drag.events then
      if what == "t" then
        return drag.row.q + drag.distance - row.q
      elseif what == "bpm" then
        return drag.row.bpm + drag.distance - row.bpm
      end
    end
    return drag.shown_distance or drag.distance
  end

  return Drag
end
