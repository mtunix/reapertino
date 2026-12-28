-- What the menus, buttons and keys of the Flex panel do. Each command is one undo step. A part of
-- reapertino_panel_flex.lua.
--
-- commands.run holds the commands themselves. Whoever calls one, REAPER is asked first what is
-- selected at this moment.
local r = reaper
local max, min, abs = math.max, math.min, math.abs

local ITEMS_CHANGED = 4 -- a flag for the undo step
-- seconds: regions that sound together for longer than this could be one take
local COULD_BE_ONE_TAKE = 0.1
-- ms: a hit this near to its line is never "off"
local HARDLY_OFF = 5

return function(panel)
  local U, F = panel.ui, panel.engine
  local listen, changes, timeline = panel.Listen, panel.Changes, panel.Timeline
  local is_empty, must_wait, plural = panel.is_empty, panel.must_wait, panel.plural
  local view, size = panel.view, panel.size
  local commands = {}
  local run = {}

  -- ---------------- Points ----------------
  -- the numbers of the selected points, in order
  function commands.selected_points()
    local numbers = {}
    for key in pairs(panel.selected) do
      numbers[#numbers + 1] = panel.number_of[key]
    end
    table.sort(numbers)
    return numbers
  end
  local selected_points = commands.selected_points

  -- Does fn(doc, plan, number) with each selected point. The points go one after another: the
  -- numbers stay those of the plan at the beginning
  local function with_selected(one, many, fn)
    local numbers = selected_points()
    if #numbers > 0 then
      changes.once(plural(#numbers, one, many), function(doc)
        for _, i in ipairs(numbers) do
          fn(doc, panel.work.plan, i)
        end
      end, true)
    end
  end

  -- Moves points of work.plan by so many seconds. One alone stops at its neighbours; several go
  -- together, the engine makes room for them
  function commands.shift_points(doc, numbers, seconds)
    local plan = panel.work.plan
    if #numbers == 1 then
      F.move(doc, plan, numbers[1], plan.points[numbers[1]].t1 + seconds)
      return
    end
    for _, i in ipairs(numbers) do
      local point = plan.points[i]
      local entry = point.entry
      if not entry then
        entry = { t = point.t0 - doc.pos }
        doc.hand[#doc.hand + 1] = entry
      end
      entry.to, entry.gone = point.t1 + seconds - doc.pos, nil
    end
  end

  function run.points_to_grid()
    with_selected("Quantize hit", "Quantize hits", function(doc, plan, i)
      F.move(doc, plan, i, plan.points[i].grid)
    end)
  end

  function run.leave_points()
    with_selected("Leave hit alone", "Leave hits alone", function(doc, plan, i)
      F.move(doc, plan, i, plan.points[i].t0)
    end)
  end

  function run.reset_points()
    with_selected("Reset hit", "Reset hits", F.free)
  end

  function run.remove_points()
    with_selected("Remove flex point", "Remove flex points", F.remove)
  end

  -- a hit that was moved goes back first; one that is where it belongs, and a point set by hand,
  -- goes away
  function run.delete_points()
    local numbers, is_moved = selected_points(), false
    if #numbers == 0 then
      return
    end
    for _, i in ipairs(numbers) do
      local point = panel.plan.points[i]
      if point.entry and point.entry.to and not point.own then
        is_moved = true
      end
    end
    if is_moved then
      run.reset_points()
    else
      run.remove_points()
    end
  end

  function run.reset_all()
    changes.once("Reset all hits", function(doc)
      doc.hand = {}
    end)
  end

  -- moves the selected points by so many ms, for the arrow keys
  function run.nudge(ms)
    local numbers = selected_points()
    if #numbers == 0 or is_empty() then
      return
    end
    if not (panel.work and panel.work.nudged) then
      if not changes.begin(plural(#numbers, "Nudge hit", "Nudge hits")) then
        return
      end
      panel.work.nudged, panel.work.by = numbers, 0
    end
    local work = panel.work
    work.by, work.time = work.by + ms / 1000, r.time_precise()
    changes.preview(function(doc)
      commands.shift_points(doc, work.nudged, work.by)
    end, true)
  end

  -- ---------------- Selecting points ----------------
  function run.select_all()
    panel.selected = {}
    for _, point in ipairs(panel.plan and panel.plan.points or {}) do
      panel.selected[point.key] = true
    end
    U.dirty = true
  end

  function run.select_off()
    panel.selected = {}
    local limit = max(HARDLY_OFF, panel.doc.set.leave)
    for _, point in ipairs(panel.plan and panel.plan.points or {}) do
      if abs(point.left) > limit and not (point.second and point.how ~= "hand") then
        panel.selected[point.key] = true
      end
    end
    if not next(panel.selected) then
      U.say("No hit is further off than " .. limit .. " ms.", false, 4)
    end
    U.dirty = true
  end

  function commands.deselect_all()
    panel.selected = {}
  end

  -- selects one point, and the arrow keys start from it
  function commands.select_only(key)
    panel.selected, panel.last = { [key] = true }, key
  end

  -- for the arrow keys without a selected point: the number of the one beside the playhead, so
  -- that a step in this direction gives the first one behind it
  local function point_beside_playhead(direction)
    local points = panel.plan.points
    local time = max(view.start, min(timeline.time_at(size.w), panel.playhead()))
    if direction > 0 then
      for i, point in ipairs(points) do
        if point.t1 >= time - 1e-6 then
          return i - 1
        end
      end
      return #points
    end
    local number = 1
    for i, point in ipairs(points) do
      if point.t1 <= time + 1e-6 then
        number = i + 1
      end
    end
    return number
  end

  -- selects the point before (-1) or after (1)
  function run.step(direction)
    if is_empty() or #panel.plan.points == 0 then
      return
    end
    changes.flush()
    local points = panel.plan.points
    local number = panel.last and panel.number_of[panel.last] or point_beside_playhead(direction)
    local point = points[max(1, min(#points, number + direction))]
    commands.select_only(point.key)
    timeline.show(point.t1)
  end

  -- ---------------- All selected regions ----------------
  function run.power()
    local text = changes.is_on("on") and "Flex off" or "Flex on"
    if changes.must_wait_for_ear("power", text, run.power) or is_empty() then
      return
    end
    local is_on = not changes.is_on("on")
    changes.every(is_on and "Flex on" or "Flex off", function(doc)
      doc.set.on = is_on
    end, { skip = changes.is_untouched })
  end

  function run.quantize()
    local text = changes.is_on("quantize") and "Quantize off" or "Quantize"
    if changes.must_wait_for_ear("quantize", text, run.quantize) or is_empty() then
      return
    end
    local is_on = not changes.is_on("quantize")
    changes.every(is_on and "Quantize audio" or "Quantize off", function(doc)
      doc.set.quantize = is_on
    end, { takes_over = is_on })
  end

  -- Quantize off, for the menu
  function commands.stop_quantize()
    changes.every("Quantize off", function(doc)
      doc.set.quantize = false
    end, {
      skip = function(doc)
        return not doc.set.quantize
      end,
    })
  end

  function run.clear()
    if changes.must_wait_for_ear("clear", "Remove Flex", run.clear) or is_empty() then
      return
    end
    changes.each("Remove flex", function(doc)
      return F.clear(doc)
    end)
    panel.selected = {}
  end

  -- the grid that fits better. What is not quantized does not move by that
  function run.use_better_grid()
    local better = panel.fit and panel.fit.better
    if better then
      changes.every("Flex grid", function(doc, was_on)
        doc.set.grid, doc.set.swing = better.grid, better.swing
        if not doc.set.quantize then
          doc.set.on = was_on
        end
      end)
    end
  end

  function run.use_default_sound()
    changes.set("sound", "default", "Flex sound")
  end

  -- writes what is shown once more, and all others that need it
  function commands.update()
    local what = panel.sounds .. panel.selection
    changes.look_now()
    if not panel.doc or what ~= panel.sounds .. panel.selection then
      return
    end
    if changes.must_wait_for_ear("again", "the update", commands.update) or not panel.plan then
      return
    end
    changes.each("Update flex", function(doc, plan, entry)
      if plan then
        return F.write(doc, plan)
      end
      if changes.is_untouched(doc) or doc.foreign or doc.mixed then
        return false
      end
      return F.write(doc, F.plan(doc, listen.hits_of(doc, entry.lanes)))
    end)
  end

  -- shows the next entry (1) or the one before (-1) that can be flexed
  function run.show_next(direction)
    local entries = panel.entries
    if #entries < 2 then
      return
    end
    changes.flush()
    local i = panel.shown
    repeat
      i = (i - 1 + direction) % #entries + 1
    until i == panel.shown or listen.is_usable(entries[i])
    if i ~= panel.shown then
      panel.shown = i
      panel.drag, panel.signature = nil, nil
      changes.look()
    end
  end

  -- ---------------- Which regions are one take ----------------
  -- The user knows better than the engine.

  -- the regions of other entries that sound at the same time as the shown one
  function commands.companions()
    local items, doc = {}, panel.doc
    if not doc then
      return items
    end
    for i, entry in ipairs(panel.entries) do
      local other = entry.doc
      if i ~= panel.shown and other then
        local both = min(doc.stop, other.stop) - max(doc.pos, other.pos)
        if both > COULD_BE_ONE_TAKE then
          for _, item in ipairs(entry.set) do
            items[#items + 1] = item
          end
        end
      end
    end
    return items
  end

  -- fn(hits_of) says it to the engine and gives the groups of regions, or false and why not. Then
  -- each group that was flexed before is written anew: its plan may be another one now
  local function decide(name, fn)
    local lane_of, why = {}, nil
    for _, entry in ipairs(panel.entries) do
      for i, member in ipairs(entry.doc and entry.doc.members or {}) do
        lane_of[member.it] = entry.lanes[i]
      end
    end
    local function hits_of(doc)
      local lanes = {}
      for i, member in ipairs(doc.members) do
        lanes[i] = lane_of[member.it]
      end
      return listen.hits_of(doc, lanes)
    end
    U.change(name, function()
      local groups, reason = fn(hits_of)
      if not groups then
        why = reason
        return false
      end
      for _, group in ipairs(groups) do
        local doc = F.read(group)
        if doc and not changes.is_untouched(doc) then
          local plan = F.plan(doc, hits_of(doc))
          if not F.same(doc, plan) or doc.mixed then
            F.write(doc, plan)
          end
        end
      end
      return true
    end, ITEMS_CHANGED)
    panel.signature = nil
    if why then
      U.say(why, true, 6)
    end
  end

  -- groups: each is a player of his own. Without them each region is one
  function run.separate(groups)
    if must_wait() then
      return
    end
    local set = panel.entries[panel.shown].set
    if #set < 2 then
      return
    end
    if not groups then
      groups = {}
      for i, item in ipairs(set) do
        groups[i] = { item }
      end
    end
    decide("Flex separately", function(hits_of)
      local hits = {}
      for i, group in ipairs(groups) do
        local doc = F.read(group)
        hits[i] = doc and hits_of(doc) or {}
      end
      local ok, why = F.apart(groups, hits)
      return ok and groups, why
    end)
  end

  -- the shown regions and those that sound at the same time are one take. Without others it only
  -- answers the question whether these are several players
  function run.together()
    if must_wait() then
      return
    end
    local items, more = { table.unpack(panel.entries[panel.shown].set) }, commands.companions()
    if #more == 0 and not listen.doubtful_groups() then
      return
    end
    for _, item in ipairs(more) do
      items[#items + 1] = item
    end
    decide("Flex together", function()
      local ok, why = F.together(items)
      return ok and { items }, why
    end)
  end

  -- ---------------- Moving whole regions ----------------
  -- does a region of one set follow one of the other without a pause?
  local function do_touch(set, other)
    for _, a in ipairs(set) do
      for _, b in ipairs(other) do
        local are_there = panel.is_alive(a, "MediaItem*") and panel.is_alive(b, "MediaItem*")
        if are_there and F.beside(a, b) then
          return true
        end
      end
    end
    return false
  end

  -- The sets that move together, or there would be a gap: the shown one and the other selected ones
  -- that touch it, or touch one that does. Second value: how many regions that are
  local last_row
  function commands.touching_sets()
    local entries, change = panel.entries, r.GetProjectStateChangeCount(0)
    if
      last_row
      and last_row.entries == entries
      and last_row.shown == panel.shown
      and last_row.change == change
    then
      return last_row.sets, last_row.count
    end
    local first = entries[panel.shown].set
    local sets, is_in, count, i = { first }, { [panel.shown] = true }, #first, 1
    while sets[i] do
      for k, entry in ipairs(entries) do
        if not is_in[k] and do_touch(sets[i], entry.set) then
          is_in[k], sets[#sets + 1], count = true, entry.set, count + #entry.set
        end
      end
      i = i + 1
    end
    last_row =
      { entries = entries, shown = panel.shown, change = change, sets = sets, count = count }
    return sets, count
  end

  -- All hits are early or late by the same: the whole region goes, nothing is stretched. Other
  -- selected ones that do not touch it have hits of their own
  function run.move_to_grid()
    local ms = panel.fit and panel.fit.shift
    if must_wait() or not ms then
      return
    end
    local sets, items = commands.touching_sets(), {}
    for _, set in ipairs(sets) do
      for _, item in ipairs(set) do
        items[#items + 1] = item
      end
    end
    decide("Move region to grid", function()
      local ok, why = F.shift(items, ms)
      return ok and sets, why
    end)
  end

  -- ---------------- Before each command ----------------
  for name, fn in pairs(run) do
    run[name] = function(...)
      changes.look_now(name == "nudge")
      return fn(...)
    end
  end
  commands.run = run
  return commands
end
