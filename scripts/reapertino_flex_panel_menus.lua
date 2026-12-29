-- What stands in the menus of the Flex panel. A part of reapertino_panel_flex.lua. An entry is
-- {text, function, on = tick, off = grey, sub = list}, {"-"} is a line; see U.menu.

-- what stands behind the name of a sound
local ABOUT_SOUND = {
  precise = "best for drums, bass, keys and voices",
  default = "as set in the project settings of REAPER",
  balanced = "for very long stretches",
  tonal = "for held notes, attacks get softer",
  rhythmic = "rougher, attacks get blurred",
}

return function(panel)
  local U, F = panel.ui, panel.engine
  local listen, changes, commands = panel.Listen, panel.Changes, panel.Commands
  local widgets, timeline, notes = panel.Widgets, panel.Timeline, panel.Notes
  local run, is_empty, must_wait = commands.run, panel.is_empty, panel.must_wait
  local menus = {}
  local LINE = { "-" }

  -- "Precise: best for drums, bass, keys and voices"
  function menus.sound_text(sound)
    local name, about = widgets.sound_name(sound), ABOUT_SOUND[sound]
    return about and name .. ": " .. about or name
  end

  -- ---------------- Fields ----------------
  -- All grids. now: the one with the tick, choose(grid), first: an entry above them
  function menus.grids(now, choose, first)
    local list = { first, LINE }
    local kind_before = ""
    for _, grid in ipairs(F.GRIDS) do
      local kind = grid:match("%a?$") -- a line between notes, triplets and dotted ones
      if kind ~= kind_before then
        list[#list + 1] = LINE
        kind_before = kind
      end
      list[#list + 1] = {
        widgets.grid_name(grid),
        function()
          choose(grid)
        end,
        on = now == grid,
      }
    end
    return list
  end

  function menus.quantize()
    local set = panel.doc.set
    return menus.grids(set.quantize and set.grid, function(grid)
      changes.set("grid", grid, "Quantize audio")
    end, { "Off", commands.stop_quantize, on = not set.quantize })
  end

  function menus.sounds()
    local list = {}
    for i, sound in ipairs(F.SOUNDS) do
      local name = sound[1]
      list[i] = {
        menus.sound_text(name),
        function()
          changes.set("sound", name, "Flex sound")
        end,
        on = panel.doc.set.sound == name,
      }
    end
    return list
  end

  function menus.snap_grids()
    local function choose(grid)
      panel.snap_grid = grid
      panel.setting("snap_grid", grid)
      U.dirty = true
    end
    return menus.grids(panel.snap_grid, choose, {
      "As Quantize",
      function()
        choose("")
      end,
      on = panel.snap_grid == "",
    })
  end

  -- ---------------- The bar ----------------
  function menus.open_edit(x, y)
    changes.flush()
    local is_off = is_empty()
    local is_none = is_off or #commands.selected_points() == 0
    U.menu({
      { "Select All Hits", run.select_all, off = is_off },
      { "Select Hits That Are Off", run.select_off, off = is_off },
      { "Deselect All", commands.deselect_all, off = is_none },
      LINE,
      { "Quantize Selected Hits", run.points_to_grid, off = is_none },
      { "Leave Selected Hits Alone", run.leave_points, off = is_none },
      LINE,
      { "Reset Selected Hits", run.reset_points, off = is_none },
      { "Remove Selected Points", run.remove_points, off = is_none },
      LINE,
      { "Reset All Hits", run.reset_all, off = is_off or #panel.doc.hand == 0 },
    }, x, y)
  end

  function menus.open_functions(x, y)
    changes.flush()
    local is_off, count = must_wait(), 0
    for _, entry in ipairs(panel.entries) do
      count = count + #entry.set
    end
    local is_one_region = is_off or #panel.entries[panel.shown].set < 2
    local is_alone = is_off or #commands.companions() == 0 and not listen.doubtful_groups()
    U.menu({
      { "Flex", run.power, on = not is_off and changes.is_on("on"), off = is_off },
      { "Quantize", sub = not is_off and menus.quantize() or { { "Off", off = true } } },
      { "Sound", sub = not is_off and menus.sounds() or { { "Default", off = true } } },
      LINE,
      { "Flex Separately", run.separate, off = is_one_region },
      { "Flex Together", run.together, off = is_alone },
      LINE,
      {
        panel.note_search and "Stop Listening for Notes" or "Set Hits Where Notes Begin",
        notes.toggle,
        off = is_off,
      },
      LINE,
      {
        panel.plural(count, "Remove Flex from Region", "Remove Flex from Regions"),
        run.clear,
        off = is_off,
      },
    }, x, y)
  end

  function menus.open_view(x, y)
    local function switch(text, name)
      return {
        text,
        function()
          panel.switch(name)
        end,
        on = panel.see[name],
      }
    end
    local function show_next(text, direction)
      return {
        text,
        function()
          run.show_next(direction)
        end,
        off = #panel.entries < 2,
      }
    end
    U.menu({
      switch("Settings", "side"),
      LINE,
      switch("How Far Hits Are Off", "numbers"),
      switch("Where Hits Were", "ghosts"),
      LINE,
      switch("Catch Playhead", "catch"),
      { "Zoom to Fit", timeline.show_all, on = panel.view.shows_all, off = not panel.doc },
      LINE,
      show_next("Show Next Selected", 1),
      show_next("Show Previous Selected", -1),
    }, x, y)
  end

  -- ---------------- The picture ----------------
  -- at the mouse, for the point with this number
  function menus.open_point(number)
    local key = panel.plan.points[number].key
    if not panel.selected[key] then
      panel.selected = { [key] = true }
    end
    panel.last = key
    local count = #commands.selected_points()
    local function words(one, many)
      return panel.plural(count, one, many)
    end
    U.menu({
      { words("Quantize Only This Hit", "Quantize Only These Hits"), run.points_to_grid },
      { words("Leave This Hit Alone", "Leave These Hits Alone"), run.leave_points },
      LINE,
      { "Reset", run.reset_points },
      { words("Remove Point", "Remove Points"), run.remove_points },
      LINE,
      { "Select All Hits", run.select_all },
      { "Select Hits That Are Off", run.select_off },
    })
  end

  -- at the mouse, where no point is. add: adds one there
  function menus.open_place(add, can_add)
    U.menu({
      { "Add Flex Point Here", add, off = not can_add },
      LINE,
      { "Select All Hits", run.select_all },
      { "Select Hits That Are Off", run.select_off },
      { "Deselect All", commands.deselect_all, off = not next(panel.selected) },
      LINE,
      { "Zoom to Fit", timeline.show_all, on = panel.view.shows_all },
    })
  end

  return menus
end
