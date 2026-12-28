-- What stands in the menus of the list editors: Edit, Functions or Options, View, and the menus of
-- single cells. A part of reapertino_panel_lists.lua.
--
-- An entry is {text, function, on = tick, off = grey, sub = more entries}, {"-"} is a line: see
-- U.menu in reapertino_ui.lua.
return function(panel)
  local r = reaper
  local U, Data, Rows, Edits = panel.ui, panel.data, panel.Rows, panel.Edits
  local Typing = panel.Typing
  local Menus = {}

  local ACTION_TEMPO_TRACK = 41046 -- Toggle show master tempo envelope

  -- the controllers that stand in the menu itself, all others are in its submenu
  local COMMON_CONTROLLERS = { 1, 2, 4, 5, 7, 10, 11, 64, 65, 66, 67, 71, 72, 73, 74, 75, 91, 93 }
  local COMMON_SIGNATURES = {
    { "2/4", "3/4", "4/4", "5/4", "6/4", "7/4" },
    { "3/8", "5/8", "6/8", "7/8", "9/8", "12/8" },
    { "2/2", "3/2", "7/16" },
  }
  local FIRST_MINOR_KEY = 13 -- in Data.KEYS

  local LINE = { "-" }

  local function add_all(entries, more)
    for _, entry in ipairs(more) do
      entries[#entries + 1] = entry
    end
  end

  -- ---------------- Menus of a cell ----------------

  -- number: false without the number in front
  local function controller_entry(row, number)
    local current = Data.get(row, "num")
    local text = tostring(number)
    if Data.CONTROL[number] then
      text = text .. "  " .. Data.CONTROL[number]
    end
    return {
      text,
      function()
        Edits.change(Rows.selected(row), "num", number - current, "same")
      end,
      on = number == current,
    }
  end

  -- The controllers for a controller event.
  function Menus.controllers(row)
    local entries, all = {}, {}
    for _, number in ipairs(COMMON_CONTROLLERS) do
      entries[#entries + 1] = controller_entry(row, number)
    end
    for first = 0, 127, 16 do
      local group = {}
      for number = first, first + 15 do
        group[#group + 1] = controller_entry(row, number)
      end
      all[#all + 1] = { first .. " to " .. first + 15, sub = group }
    end
    add_all(entries, { LINE, { "All Controllers", sub = all } })
    return entries
  end

  function Menus.keys()
    local entries = {}
    for number, name in ipairs(Data.KEYS) do
      if number == FIRST_MINOR_KEY then
        entries[#entries + 1] = LINE
      end
      entries[#entries + 1] = {
        name,
        function()
          Data.set_key(number)
          Rows.load()
        end,
        on = number == Data.key(),
      }
    end
    return entries
  end

  function Menus.signatures(row)
    local entries = {}
    for _, group in ipairs(COMMON_SIGNATURES) do
      for _, signature in ipairs(group) do
        entries[#entries + 1] = {
          signature,
          function()
            Typing.apply(row, "value", signature)
          end,
          on = signature == row.n .. "/" .. row.d,
        }
      end
      entries[#entries + 1] = LINE
    end
    entries[#entries + 1] = {
      "Other...",
      function()
        Typing.begin("value")
      end,
    }
    return entries
  end

  -- How a tempo goes on to the next one. A project without tempo markers has none.
  function Menus.curves(row)
    return {
      {
        "Step: the tempo changes at once",
        function()
          Edits.set_curve(Rows.selected(row), false)
        end,
        on = not row.line,
        off = not row.i,
      },
      {
        "Ramp: slowly to the next tempo",
        function()
          Edits.set_curve(Rows.selected(row), true)
        end,
        on = row.line,
        off = not row.i,
      },
    }
  end

  function Menus.marker_color(row)
    return {
      { "Colour...", Edits.choose_marker_color },
      {
        "Default Colour",
        function()
          Edits.color_markers(Rows.selected(row), 0)
        end,
        off = not row.own,
      },
    }
  end

  -- ---------------- Edit ----------------

  -- This menu also opens with the right mouse button.
  function Menus.edit()
    local list = panel.list()
    local is_events = list == "events"
    local nothing_selected = Rows.is_nothing_selected()
    local is_empty = #panel.rows == 0
    local entries = {
      {
        "Undo",
        function()
          r.Undo_DoUndo2(0)
          Rows.load()
        end,
        off = not r.Undo_CanUndo2(0),
      },
      {
        "Redo",
        function()
          r.Undo_DoRedo2(0)
          Rows.load()
        end,
        off = not r.Undo_CanRedo2(0),
      },
      LINE,
    }
    if is_events then
      add_all(entries, {
        { "Cut", Edits.cut, off = nothing_selected },
        { "Copy", Edits.copy, off = nothing_selected },
        { "Paste at Playhead", Edits.paste_at_playhead, off = not Edits.can_paste() },
        {
          "Paste at Original Position",
          Edits.paste_at_original_position,
          off = not Edits.can_paste(),
        },
      })
    end
    add_all(entries, {
      { "Delete", Edits.delete, off = nothing_selected },
      LINE,
      { "Select All", Edits.select_all, off = is_empty },
      { "Invert Selection", Edits.invert_selection, off = is_empty },
    })
    if is_events then
      add_all(entries, {
        { "Select Equal Events", Edits.select_equal, off = nothing_selected },
      })
    end
    if is_events or list == "regions" then
      add_all(entries, {
        LINE,
        {
          "Mute",
          function()
            Edits.mute(Rows.selected(), true)
          end,
          off = nothing_selected,
        },
        {
          "Unmute",
          function()
            Edits.mute(Rows.selected(), false)
          end,
          off = nothing_selected,
        },
      })
    end
    if list == "marker" then
      add_all(entries, {
        LINE,
        {
          "Rename",
          function()
            Typing.begin("name")
          end,
          off = nothing_selected,
        },
        { "Colour...", Edits.choose_marker_color, off = nothing_selected },
      })
    end
    return entries
  end

  -- ---------------- Functions, or Options ----------------

  local function event_functions()
    local no_events = panel.list() ~= "events"
    local nothing_selected = Rows.is_nothing_selected()
    return {
      { "Move to Playhead", Edits.move_to_playhead, off = nothing_selected },
      LINE,
      { "Quantize", Edits.quantize, off = no_events },
      {
        "Octave Up",
        function()
          Edits.transpose(12)
        end,
        off = no_events or nothing_selected,
      },
      {
        "Octave Down",
        function()
          Edits.transpose(-12)
        end,
        off = no_events or nothing_selected,
      },
      LINE,
      { "Delete Duplicates", Edits.delete_duplicates, off = no_events },
    }
  end

  -- exact: at the playhead, not on the nearest bar line
  local function create_marker(kind, exact)
    return function()
      panel.new_marker_kind = kind
      Edits.create(exact)
    end
  end

  local function marker_functions()
    local nothing_selected = Rows.is_nothing_selected()
    return {
      { "Create at Playhead", create_marker("marker", true) },
      { "Create at the Nearest Bar Line", create_marker("marker", false) },
      { "Create Arrangement Marker", create_marker("area", false) },
      LINE,
      { "Move to Playhead", Edits.move_to_playhead, off = nothing_selected },
      { "Set Cycle to Marker", Edits.set_cycle_to_marker, off = nothing_selected },
      LINE,
      {
        "REAPER's Region/Marker Manager",
        function()
          r.Main_OnCommand(r.NamedCommandLookup("_RSREAPERTINO_MARKER_LIST"), 0)
        end,
      },
    }
  end

  local function tempo_track_functions()
    local lead = panel.rows[panel.lead.index]
    return {
      {
        "Tempo Track",
        function()
          r.Main_OnCommand(ACTION_TEMPO_TRACK, 0)
        end,
        on = r.GetToggleCommandState(ACTION_TEMPO_TRACK) == 1,
      },
      {
        "REAPER's Tempo Dialog...",
        function()
          r.EditTempoTimeSigMarker(0, lead.i)
        end,
        off = not (lead and lead.i),
      },
    }
  end

  local function tempo_functions()
    local lead = panel.rows[panel.lead.index]
    local nothing_selected = Rows.is_nothing_selected()
    local no_curve = nothing_selected or not (lead and lead.i)
    local entries = {
      {
        "Ramp to the Next Tempo",
        function()
          Edits.set_curve(Rows.selected(), true)
        end,
        off = no_curve,
      },
      {
        "Tempo Changes at Once",
        function()
          Edits.set_curve(Rows.selected(), false)
        end,
        off = no_curve,
      },
      LINE,
      { "Move to Playhead", Edits.move_to_playhead, off = nothing_selected },
      LINE,
    }
    add_all(entries, tempo_track_functions())
    return entries
  end

  function Menus.functions()
    if panel.page == "event" then
      return event_functions()
    elseif panel.page == "marker" then
      return marker_functions()
    elseif panel.page == "tempo" then
      return tempo_functions()
    end
    return tempo_track_functions()
  end

  -- ---------------- View ----------------

  -- No kind of event is filtered out any more.
  function Menus.show_all_events()
    for _, kind in ipairs(panel.KINDS) do
      panel.hidden[kind.id] = false
    end
    panel.save_setting("hide", "")
    panel.contents = nil
    U.dirty = true
  end

  -- An entry that turns a setting on or off. field: its name in the table panel, setting: the name
  -- under which it is saved
  local function switch(text, field, setting)
    return {
      text,
      function()
        panel[field] = panel.save_switch(setting, not panel[field])
      end,
      on = panel[field],
    }
  end

  function Menus.view()
    local entries = {}
    if panel.page == "event" then
      add_all(entries, {
        switch("Regions of the Selected Tracks Only", "selected_tracks_only", "tracks"),
        LINE,
      })
    end
    add_all(entries, { switch("Position and Length as Time", "as_time", "time") })
    if panel.page == "event" then
      add_all(entries, {
        switch("Length as Absolute Position", "length_as_position", "absolute"),
        switch("Relative Position", "relative_position", "relative"),
        LINE,
        switch("Filter Buttons", "show_filters", "filters"),
        { "Show All Events", Menus.show_all_events },
      })
    end
    add_all(entries, {
      LINE,
      switch("Follow the Playhead", "follow_playhead", "follow"),
    })
    return entries
  end

  return Menus
end
