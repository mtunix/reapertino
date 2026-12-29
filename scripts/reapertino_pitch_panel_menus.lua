-- What stands in the menus of the Flex Pitch view. A part of reapertino_panel_pitch.lua.
local abs = math.abs

local LINE = { "-" }
-- the notes must sound so clearly like a scale that the menu offers it, 0 to 1
local SURE_ENOUGH = 0.4

return function(panel)
  local U, E, R = panel.ui, panel.engine, panel.region
  local shared, see, view = panel.shared, panel.see, panel.view
  local changes, canvas, run = panel.Changes, panel.Canvas, panel.Commands
  local menus = {}

  -- "C major"
  local function key_name(root, scale)
    return E.NAMES[root] .. " " .. scale
  end

  -- ---------------- Scale ----------------
  local function root_entries(set)
    local entries = {}
    for root = 0, 11 do
      entries[root + 1] = {
        E.NAMES[root],
        function()
          run.set_scale(root)
        end,
        on = set.root == root and set.scale ~= "chromatic",
      }
    end
    return entries
  end

  -- the key of the project, and what these notes sound like
  local function add_known_keys(menu, set)
    local root, scale = R.key()
    if root then
      menu[#menu + 1] = {
        "Key of the Project: " .. key_name(root, scale),
        function()
          run.set_scale(root, scale)
        end,
        on = set.root == root and set.scale == scale,
      }
    end
    local key = panel.current.key
    if key and key.sure > SURE_ENOUGH then
      menu[#menu + 1] = {
        "Key of These Notes: " .. key_name(key.root, key.scale),
        run.use_found_key,
        on = set.root == key.root and set.scale == key.scale,
      }
    end
    if #menu > 0 then
      menu[#menu + 1] = LINE
    end
  end

  local function add_tuning(menu, set)
    local cents = set.tune ~= 0 and set.tune or run.tuning_of(panel.current)
    if cents ~= 0 then
      local side = cents > 0 and "Sharp" or "Flat"
      menu[#menu + 1] = {
        "Allow for " .. abs(cents) .. " Cents " .. side,
        run.toggle_tuning,
        on = set.tune ~= 0,
      }
      menu[#menu + 1] = LINE
    end
  end

  function menus.open_scale(x, y)
    local set, menu = panel.current.doc.set, {}
    add_known_keys(menu, set)
    add_tuning(menu, set)
    menu[#menu + 1] = { "Root", sub = root_entries(set) }
    menu[#menu + 1] = LINE
    for i, scale in ipairs(E.SCALES) do
      local id, name = scale[1], scale[2]
      menu[#menu + 1] = {
        name,
        function()
          run.set_scale(nil, id)
        end,
        on = set.scale == id,
      }
      if i == 1 then
        menu[#menu + 1] = LINE -- the first one is "all notes"
      end
    end
    U.menu(menu, x, y)
  end

  -- ---------------- In the bar ----------------
  function menus.open_edit(x, y)
    changes.flush()
    local is_none, is_empty = #changes.selected_notes() == 0, not panel.is_ready()
    U.menu({
      { "Select All Notes", run.select_all, off = is_empty },
      { "Select Notes That Are Off", run.select_off, off = is_empty },
      { "Select Notes on the Same Pitch", run.select_same, off = not panel.last },
      { "Deselect All", run.deselect_all, off = is_none },
      LINE,
      { "Set to Perfect Pitch", run.set_to_perfect, off = is_none },
      { "Leave as Sung", run.leave_as_sung, off = is_none },
      { "Take Vibrato Out", run.take_vibrato_out, off = is_none },
      LINE,
      { "Join Notes", run.join, off = is_none },
      LINE,
      { "Reset Selected Notes", run.reset, off = is_none },
      { "Reset All Notes", run.reset_all, off = is_empty },
    }, x, y)
  end

  function menus.open_functions(x, y)
    changes.flush()
    local is_ready, has_pitch = panel.is_ready(), false
    for _, entry in ipairs(panel.entries) do
      if entry.doc and entry.doc.text then
        has_pitch = true
      end
    end
    local set = is_ready and panel.current.doc.set
    local remove = panel.plural(
      #panel.entries,
      "Remove Flex Pitch from Region",
      "Remove Flex Pitch from Regions"
    )
    U.menu({
      { "Flex Pitch", run.power, on = is_ready and set.on, off = not is_ready },
      { "Correct Pitch", run.correct, on = is_ready and set.correct > 0, off = not is_ready },
      LINE,
      { "Create MIDI Track from Notes", run.make_midi, off = not is_ready },
      LINE,
      { remove, run.clear, off = not has_pitch },
    }, x, y)
  end

  function menus.open_view(x, y)
    local function switch(text, name)
      return {
        text,
        function()
          shared.switch(name)
        end,
        on = see[name],
      }
    end
    local function show(text, direction)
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
      switch("How Far Notes Are Off", "numbers"),
      switch("Where Notes Were", "ghosts"),
      LINE,
      switch("Catch Playhead", "catch"),
      {
        "Zoom to Fit",
        canvas.show_all,
        on = view.shows_all and not view.own_row,
        off = not panel.current,
      },
      LINE,
      show("Show Next Selected", 1),
      show("Show Previous Selected", -1),
    }, x, y)
  end

  -- ---------------- On the lanes ----------------
  -- time: where the mouse is, in the project
  function menus.open_note(note, time)
    if not panel.selected[note] then
      panel.selected = { [note] = true }
    end
    panel.last = note
    local is_one = #changes.selected_notes() == 1
    U.menu({
      { "Set to Perfect Pitch", run.set_to_perfect },
      { "Leave as Sung", run.leave_as_sung },
      { "Take Vibrato Out", run.take_vibrato_out },
      LINE,
      { "Reset", run.reset },
      LINE,
      {
        "Split Here",
        function()
          run.split(time)
        end,
      },
      { is_one and "Join with Next Note" or "Join Notes", run.join },
      LINE,
      { "Select All Notes", run.select_all },
      { "Select Notes on the Same Pitch", run.select_same },
      { "Select Notes That Are Off", run.select_off },
    })
  end

  function menus.open_lanes()
    U.menu({
      { "Select All Notes", run.select_all },
      { "Select Notes That Are Off", run.select_off },
      { "Deselect All", run.deselect_all, off = not next(panel.selected) },
      LINE,
      { "Zoom to Fit", canvas.show_all },
    })
  end

  return menus
end
