-- The mouse on the ruler and the lanes of the Flex panel. A part of reapertino_panel_flex.lua.
--
--   ruler                   the edit cursor goes there
--   a line                  click: select it, drag: move it, Shift: add it to the selection
--   double or Alt-click     on a line: it goes back, or a point set by hand goes away. On an old
--                           place (the dashed line): the hit goes back there
--   beside the lines        drag: select with a box, double-click: a new point, which can be dragged
--                           at once. From far away it zooms in
--   wheel                   scrolls, with Ctrl it zooms
--
-- panel.drag, by its kind:
--
--   "point"    key = that of the grabbed point, time = where the mouse wants it, mouse_x, line = the
--              line of the grid it jumped to
--   "band"     from, to = the times of the box, before = what was selected already
--   "toggle"   key: a point that was clicked with Shift. It is only known later whether it is
--              dragged
--   "slider"   see reapertino_flex_panel_settings.lua
local r = reaper
local max, min, abs = math.max, math.min, math.abs

local ONE_NOTCH = 120 -- of the wheel
local ZOOM_PER_NOTCH = 1.25
local SCROLL_PER_NOTCH = 0.12 -- of the width
local FINE = 0.1 -- with Shift a point goes so much slower
-- pixels at 100%: from so far a point jumps to the grid, and the edit cursor
local SNAP_POINT, SNAP_CURSOR = 9, 7
-- pixels at 100%: a double-click from far away zooms until the lines are so far from each other
local CLOSE_UP = 30
-- seconds: a new point must not be nearer to the edges of the region
local FROM_EDGE = 0.01

return function(panel)
  local U, F, px = panel.ui, panel.engine, panel.ui.px
  local M = U.mouse
  local changes, commands, menus = panel.Changes, panel.Commands, panel.Menus
  local timeline, view, size = panel.Timeline, panel.view, panel.size
  local run, copy = commands.run, panel.copy
  local mouse = {}

  -- ---------------- The wheel ----------------
  -- x: of the mouse in the picture
  local function use_wheel(x)
    if M.wheel == 0 and M.hwheel == 0 then
      return
    end
    if M.wheel ~= 0 and M.ctrl then
      timeline.zoom(view.scale * ZOOM_PER_NOTCH ^ (M.wheel / ONE_NOTCH), x)
    else
      local turn = M.wheel ~= 0 and M.wheel or -M.hwheel
      view.shows_all = false
      view.start = view.start - turn / ONE_NOTCH * size.w * SCROLL_PER_NOTCH / view.scale
      U.dirty = true
    end
    M.wheel, M.hwheel = 0, 0
    timeline.keep_inside()
  end

  -- ---------------- The ruler ----------------
  local cursor_time -- where the mouse has put the edit cursor

  local function use_ruler(time)
    local answer = U.hit("ruler", size.x, size.y, size.w, size.ruler_h)
    if answer.held then
      time = max(0, time)
      if panel.see.snap and not M.ctrl then
        time = timeline.snapped(time, px(SNAP_CURSOR) / view.scale) or time
      end
      if time ~= cursor_time then
        cursor_time = time
        r.SetEditCurPos2(0, time, false, answer.press or false)
      end
    end
    if answer.release then
      cursor_time = nil
      if panel.is_playing() then
        r.SetEditCurPos2(0, r.GetCursorPosition(), false, true)
      end
    end
  end

  -- ---------------- Dragging points ----------------
  local function grab(number, mouse_x)
    local point = panel.plan.points[number]
    panel.drag = { kind = "point", key = point.key, time = point.t1, mouse_x = mouse_x }
  end

  -- Adds a point at a time, to be dragged at once: the work goes on. Gives its number, or nil
  local function add_point(time)
    local doc = panel.doc
    if time <= doc.pos + FROM_EDGE or time >= doc.stop - FROM_EDGE then
      return nil
    end
    if not changes.begin("Add flex point") then
      return nil
    end
    local count_before = #panel.plan.points
    local base_time = F.back(panel.plan, time)
    changes.preview(function(new_doc)
      local plan = panel.work.plan
      F.add(new_doc, plan, F.forth(plan, base_time))
    end, true)
    local points, nearest = panel.plan.points, nil
    for i, point in ipairs(points) do
      if not nearest or abs(point.t0 - base_time) < abs(points[nearest].t0 - base_time) then
        nearest = i
      end
    end
    local is_added = #points > count_before
      and nearest
      and abs(points[nearest].t0 - base_time) <= 0.02
    if not is_added then
      changes.cancel()
      return nil
    end
    local work = panel.work
    work.before_adding = { set = work.set, hand = work.hand }
    work.set, work.hand = copy(doc.set), copy(doc.hand)
    commands.select_only(points[nearest].key)
    return nearest
  end

  -- all selected points go with the one under the mouse
  local function drag_points()
    if not panel.work then
      local count = #commands.selected_points()
      if not changes.begin(panel.plural(count, "Move hit", "Move hits")) then
        panel.drag = nil
        return
      end
    end
    local drag = panel.drag
    drag.time = drag.time + (M.x - drag.mouse_x) * (M.shift and FINE or 1) / view.scale
    drag.mouse_x = M.x
    drag.line = nil
    -- Ctrl does the opposite of the switch
    local snaps = panel.see.snap ~= M.ctrl
    if snaps and not M.shift then
      drag.line = timeline.snapped(drag.time, px(SNAP_POINT) / view.scale)
    end
    local time = drag.line or drag.time
    local numbers = {}
    for i, point in ipairs(panel.plan.points) do
      if panel.selected[point.key] then
        numbers[#numbers + 1] = i
      end
      if point.key == drag.key then
        drag.number = i
      end
    end
    changes.preview(function(doc)
      local grabbed = panel.work.plan.points[drag.number]
      commands.shift_points(doc, numbers, time - grabbed.t1)
    end, true)
  end

  -- time: under the mouse
  local function drag_band(time)
    local drag = panel.drag
    local first, last = min(drag.from, time), max(drag.from, time)
    panel.selected = copy(drag.before)
    for _, point in ipairs(panel.plan.points) do
      if point.t1 >= first and point.t1 <= last then
        panel.selected[point.key] = true
      end
    end
    drag.to = time
  end

  -- ---------------- Clicks ----------------
  local function select_unless_selected(key)
    if not panel.selected[key] then
      panel.selected = { [key] = true }
    end
    panel.last = key
  end

  local function press_on_point(number, is_double)
    local point = panel.plan.points[number]
    if M.alt or is_double then
      select_unless_selected(point.key)
      if point.own then
        run.remove_points()
      else
        run.reset_points()
      end
    elseif M.shift then
      panel.drag = { kind = "toggle", key = point.key }
    else
      select_unless_selected(point.key)
      grab(number, M.x)
    end
  end

  -- from far away: closer, so that single lines can be seen
  local function zoom_in(x, time)
    view.scale = max(view.scale * 1.5, px(CLOSE_UP) * size.points_per_second)
    view.shows_all = false
    view.start = time - x / view.scale
    timeline.keep_inside()
  end

  -- gives the number of the point that was pressed, or nil
  local function press(x, time, is_double)
    U.keep = true
    changes.flush()
    local number = timeline.point_at(x)
    local old = not number and (M.alt or is_double) and timeline.old_place_at(x)
    if old then
      commands.select_only(panel.plan.points[old].key)
      run.reset_points()
    elseif number then
      press_on_point(number, is_double)
    elseif is_double and M.y < size.y + size.foot_y then
      if size.is_far then
        zoom_in(x, time)
      else
        -- the second press may drag what it has made
        local new = add_point(time)
        if new then
          grab(new, M.x)
        end
      end
    else
      local before = M.shift and copy(panel.selected) or {}
      panel.drag = { kind = "band", from = time, before = before }
    end
    U.dirty = true
    return number
  end

  local function open_menu(x, time)
    changes.flush()
    local number = timeline.point_at(x)
    if number then
      menus.open_point(number)
      return
    end
    local doc = panel.doc
    menus.open_place(function()
      if add_point(time) then
        changes.commit()
      end
    end, time > doc.pos and time < doc.stop)
  end

  local function drag_on(time)
    if panel.drag.kind == "toggle" then
      -- it is dragged, so it is a part of the selection
      local key = panel.drag.key
      panel.selected[key] = true
      local number = panel.number_of[key]
      if panel.plan.points[number] then
        panel.last = key
        grab(number, M.sx)
      end
    end
    if panel.drag.kind == "point" then
      drag_points()
    elseif panel.drag.kind == "band" then
      drag_band(time)
    end
  end

  -- the button went up without a drag
  local function click()
    local drag = panel.drag
    if drag.kind == "toggle" then
      panel.selected[drag.key] = not panel.selected[drag.key] or nil
      panel.last = drag.key
    elseif drag.kind == "band" and not M.shift then
      panel.selected = {}
    end
  end

  -- ---------------- All of it ----------------
  -- Gives the number of the point under the mouse, or that is dragged, or nil
  function mouse.use()
    local x = M.x - size.x
    if U.inside(size.x, size.y, size.w, size.h) then
      use_wheel(x)
    end
    local time = timeline.time_at(x)
    use_ruler(time)
    if not panel.plan then
      return nil
    end
    local tip
    if size.is_far then
      tip = "Too many hits here to show each one. Double-click: closer"
    end
    local y, h = size.y + size.ruler_h, size.h - size.ruler_h
    local answer = U.hit("lanes", size.x, y, size.w, h, tip)
    local number = answer.over and not panel.drag and timeline.point_at(x) or nil
    if answer.press then
      number = press(x, time, answer.double)
    elseif answer.right then
      open_menu(x, time)
      number = nil
    end
    if answer.held and panel.drag and answer.moved then
      drag_on(time)
    end
    if answer.release and panel.drag and not answer.moved then
      click()
    end
    if panel.drag and panel.drag.kind == "point" then
      return panel.number_of[panel.drag.key]
    end
    return number
  end

  return mouse
end
