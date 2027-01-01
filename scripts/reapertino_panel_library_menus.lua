-- The menus of the library panel, and the user's own folders ("locations") that they handle.
-- An entry of a menu: see ui.menu in reapertino_ui.lua; {"-"} is a line, two of them count as one.
local Library = ...
local r = reaper
local ui, Sounds, Loops, Plugins = Library.ui, Library.Sounds, Library.Loops, Library.Plugins
local state = Library.state
local say, is_track = ui.say, Library.is_track

-- "Media explorer: Show/hide media explorer"
local ACTION_MEDIA_EXPLORER = 50124

local LINE = { "-" }

-- ---------------- The user's folders ----------------

-- Asks for a folder. Without the extension js_ReaScriptAPI the user chooses a file in it.
local function ask_for_folder()
  if r.JS_Dialog_BrowseForFolder then
    local ok, folder = r.JS_Dialog_BrowseForFolder("Folder with sounds", "")
    return ok == 1 and Sounds.slash(folder) or nil
  end
  local ok, file = r.GetUserFileNameForRead("", "Choose any file in the folder with sounds", "")
  return ok and file:match("^(.*)[/\\]") or nil
end

local function say_not_written()
  say("The list of folders cannot be written: " .. Sounds.data, true)
end

local function has_looked_for_loops()
  return Loops.version > 0 or Loops.scanning()
end

local function search_folders_again()
  local is_first_search = Sounds.version == 0
  Sounds.scan(is_first_search)
  if has_looked_for_loops() then
    Library.look_for_loops()
  end
end

function Library.add_folder()
  local folder = ask_for_folder()
  if not folder or folder == "" then
    return
  end
  local folders = Sounds.folders()
  for _, known in ipairs(folders) do
    if known == folder then
      say("This folder is in the list already.", false, 5)
      return
    end
  end
  folders[#folders + 1] = folder
  ui.dirty = true
  if not Sounds.set_folders(folders) then
    say_not_written()
    return
  end
  search_folders_again()
  say("Looking for sounds in " .. folder, false, 5)
end

local function remove_folder(folder)
  local folders = Sounds.folders()
  for i, known in ipairs(folders) do
    if known == folder then
      table.remove(folders, i)
      break
    end
  end
  if not Sounds.set_folders(folders) then
    say_not_written()
    return
  end
  if state.folder == folder then
    Library.show_view("sounds")
  end
  search_folders_again()
  ui.dirty = true
end

function Library.folder_name(path)
  return path:match("[^/]+$") or path
end

-- ---------------- Entries that several menus have ----------------

local function remove_entry(folder)
  return {
    "Remove from the " .. ui.look.library,
    function()
      remove_folder(folder)
    end,
  }
end

-- Opens the folder in the file manager; needs the extension SWS.
local function open_folder_entry(folder)
  if not r.CF_ShellExecute then
    return LINE
  end
  return {
    "Show in File Manager",
    function()
      r.CF_ShellExecute(folder)
    end,
  }
end

-- Opens the folder of a file with the file chosen; needs the extension SWS.
local function show_file_entry(path)
  if not path or not r.CF_LocateInExplorer then
    return LINE
  end
  return {
    "Show in File Manager",
    function()
      r.CF_LocateInExplorer(path)
    end,
  }
end

local function favorite_entry(entry)
  return {
    Sounds.favorites()[entry.id] and "Remove from Favorites" or "Add to Favorites",
    function()
      Library.toggle_favorite(entry)
    end,
  }
end

-- An entry that begins a search; while one is going on it ends it instead.
local function search_entry(title, start)
  if Library.is_looking_for_files() then
    return { "Stop the Search", Library.stop_searches }
  end
  return { title, start }
end

local function view_entry(title, page, folder)
  return {
    title,
    function()
      Library.show_view(page, folder)
    end,
    on = state.page == page and state.folder == folder,
  }
end

local function media_explorer_entry()
  return {
    "Media Explorer",
    function()
      r.Main_OnCommand(ACTION_MEDIA_EXPLORER, 0)
    end,
    on = r.GetToggleCommandState(ACTION_MEDIA_EXPLORER) == 1,
  }
end

-- An option of the panel. name: its place in state; saved_name: in REAPER's settings.
local function switch_entry(title, name, saved_name)
  return {
    title,
    function()
      state[name] = Library.save_switch(saved_name, not state[name])
    end,
    on = state[name],
  }
end

-- An option of the loop browser: "tempo" or "key".
local function loop_option_entry(title, name)
  return {
    title,
    function()
      Loops.opt[name] = Library.save_switch("loops_" .. name, not Loops.opt[name])
    end,
    on = Loops.opt[name],
  }
end

local function sort_entry(columns, chosen, descending, sort_by)
  local entries = {}
  for _, column in ipairs(columns) do
    entries[#entries + 1] = {
      Library.SORT_TITLES[column],
      function()
        sort_by(column, descending)
      end,
      on = chosen == column,
    }
    if column == "relevance" then
      entries[#entries + 1] = LINE
    end
  end
  entries[#entries + 1] = LINE
  local has_direction = chosen ~= "relevance"
  for _, direction in ipairs({ "Ascending", "Descending" }) do
    local is_down = direction == "Descending"
    entries[#entries + 1] = {
      direction,
      function()
        sort_by(nil, is_down)
      end,
      on = has_direction and descending == is_down,
      off = not has_direction,
    }
  end
  return { "Sort By", sub = entries }
end

-- "My Locations" with a menu for each folder.
local function locations_entry()
  local entries = {}
  for _, folder in ipairs(Sounds.folders()) do
    entries[#entries + 1] = {
      folder,
      sub = {
        {
          "Show Its Sounds",
          function()
            Library.show_view("loc", folder)
          end,
        },
        remove_entry(folder),
      },
    }
  end
  return { "My Locations", sub = entries }
end

-- The end of both menus "More".
local function add_common_end(menu)
  table.move({
    { "Add Location…", Library.add_folder },
    locations_entry(),
    LINE,
    media_explorer_entry(),
  }, 1, 4, #menu + 1, menu)
  if Library.DARK then
    menu[#menu + 1] = LINE
    menu[#menu + 1] = switch_entry("Use Compact Navigation", "compact", "compact")
  end
end

-- ---------------- Locations ----------------

-- The user's folders, as the folder button of Logic's compact navigation.
function Library.open_locations_menu(x, y)
  local menu = {}
  local project_folder = Loops.project_folder()
  if project_folder then
    menu[1] = view_entry("Folder of This Project", "loc", project_folder)
    menu[1][2] = function()
      Library.show_view("loc", project_folder)
      Library.look_for_loops(project_folder)
    end
    menu[2] = LINE
  end
  for _, folder in ipairs(Sounds.folders()) do
    menu[#menu + 1] = view_entry(Library.folder_name(folder), "loc", folder)
  end
  menu[#menu + 1] = LINE
  if state.page == "loc" then
    menu[#menu + 1] = open_folder_entry(state.folder)
    if state.folder ~= project_folder then
      menu[#menu + 1] = remove_entry(state.folder)
    end
    menu[#menu + 1] = LINE
  end
  menu[#menu + 1] = { "Add Location…", Library.add_folder }
  ui.menu(menu, x, y)
end

function Library.open_location_menu(folder)
  ui.menu({ open_folder_entry(folder), LINE, remove_entry(folder) })
end

-- ---------------- Views in classic ----------------

-- All views; for the sounds also one for each plug-in, for the user's folders one each.
function Library.open_view_menu(x, y)
  local filters = state.filters
  local names, counts = Library.instrument_plugins()
  local menu = {
    {
      "All Sounds",
      function()
        filters.plugin = nil
        Library.show_view("sounds")
        ui.dirty = true
      end,
      on = state.page == "sounds" and not filters.plugin,
    },
    view_entry("Audio Effects", "fx"),
    view_entry("Loops", "loops"),
    view_entry("Everything", "all"),
    LINE,
  }
  for _, name in ipairs(names) do
    menu[#menu + 1] = {
      ("%s (%s)"):format(name, Library.count_text(counts[name])),
      function()
        Library.show_view("sounds")
        state.filters.plugin = name
        state.list_scroll = 0
        ui.dirty = true
      end,
      on = filters.plugin == name,
    }
  end
  menu[#menu + 1] = LINE
  for _, folder in ipairs(Sounds.folders()) do
    menu[#menu + 1] = view_entry(Library.folder_name(folder), "loc", folder)
  end
  menu[#menu + 1] = LINE
  menu[#menu + 1] = media_explorer_entry()
  ui.menu(menu, x, y)
end

-- ---------------- More ----------------

local function open_more_menu_of_loops(x, y)
  local menu = {
    switch_entry("Show Attributes", "loop_table", "loops_attributes"),
    switch_entry("Play Preview on Selection", "play_on_click", "loops_listen"),
    sort_entry(
      { "relevance", "name", "type", "fav", "key", "bars", "tempo" },
      state.loop_sort,
      state.loop_sort_down,
      Library.sort_loops_by
    ),
    LINE,
    loop_option_entry("Use Project Tempo", "tempo"),
    loop_option_entry("Use Project Key", "key"),
    LINE,
    {
      "Add Region to Loops…",
      Library.export_regions,
      off = r.CountSelectedMediaItems(0) == 0,
    },
    LINE,
    search_entry("Search for Loops Again", function()
      Library.look_for_loops()
    end),
  }
  add_common_end(menu)
  ui.menu(menu, x, y)
end

local function search_for_sounds_again()
  local READ_AGAIN = true
  Library.read_settings()
  Plugins.all(READ_AGAIN)
  Library.read_effects()
  state.changes = state.changes + 1
  local is_first_search = Sounds.version == 0
  Sounds.scan(is_first_search)
  if Loops.version > 0 then
    Library.look_for_loops()
  end
end

function Library.open_more_menu(x, y)
  if state.page == "loops" then
    open_more_menu_of_loops(x, y)
    return
  end
  local menu = {}
  if state.page ~= "all" and state.page ~= "loc" then
    menu[1] = {
      "Show Columns",
      function()
        state.columns = Library.save_switch("columns", not state.columns)
        Library.show_current(true)
      end,
      on = state.columns,
    }
  end
  local track = state.track
  local has_instrument = is_track(track) and Sounds.place(track) >= 0
  for _, entry in ipairs({
    switch_entry("Show Attributes", "attributes", "attributes"),
    sort_entry(
      { "relevance", "name", "type", "fav" },
      state.sort,
      state.sort_down,
      Library.sort_by
    ),
    LINE,
    { "Save Channel Strip Setting…", Library.save_setting, off = not Library.can_save() },
    { "Revert to Saved Sound", Library.revert, off = not Library.sound_to_revert() },
    { "Remove Instrument from Track", Library.remove_instrument, off = not has_instrument },
    LINE,
    search_entry("Search for Sounds Again", search_for_sounds_again),
  }) do
    menu[#menu + 1] = entry
  end
  add_common_end(menu)
  ui.menu(menu, x, y)
end

-- ---------------- One sound, one loop ----------------

function Library.toggle_favorite(entry)
  local is_favorite = Sounds.favorites()[entry.id]
  if not Sounds.set_favorite(entry.id, not is_favorite) then
    say("The favorites cannot be written: " .. Sounds.data, true)
  end
  Library.lists_changed()
end

local function open_effect_menu(entry)
  local can_insert = is_track(state.track)
  ui.menu({
    {
      "Insert on " .. (can_insert and Library.track_name(state.track) or "Track"),
      function()
        Library.insert_effect(entry)
      end,
      off = not can_insert,
    },
  })
end

-- For a sound, a setting or an effect, with the words and keys of Logic's browser.
function Library.open_sound_menu(entry)
  if entry.fx then
    open_effect_menu(entry)
    return
  end
  local menu = {
    {
      "Replace Patch",
      function()
        Library.want(entry, 0)
      end,
    },
  }
  if entry.file then
    menu[1][1] = "Load Setting"
    menu[#menu + 1] = {
      "Load Audio FX Only",
      function()
        Library.want(entry, 0, "effects")
      end,
    }
    menu[#menu + 1] = {
      "Replace Everything",
      function()
        Library.want(entry, 0, "all")
      end,
    }
    menu[#menu + 1] = {
      "Add to the Plug-ins of This Track",
      function()
        Library.add_setting(entry)
      end,
      off = not is_track(state.track),
    }
  end
  menu[#menu + 1] = {
    "New Track with Patch",
    function()
      Library.new_track(entry)
    end,
  }
  menu[#menu + 1] = LINE
  if entry.file then
    menu[#menu + 1] = {
      "Delete…",
      function()
        Library.delete_setting(entry)
      end,
    }
    menu[#menu + 1] = show_file_entry(Library.setting_path(entry))
  else
    menu[#menu + 1] = favorite_entry(entry)
    menu[#menu + 1] = LINE
    menu[#menu + 1] = show_file_entry(entry.kind ~= "plugin" and entry.path)
  end
  ui.menu(menu)
end

function Library.open_loop_menu(loop)
  local what = loop.loop and "Loop" or "One-Shot"
  ui.menu({
    {
      "New Track with " .. what,
      function()
        Library.put_loop(loop, true)
      end,
    },
    {
      "Place " .. what .. " at Playhead",
      function()
        Library.put_loop(loop)
      end,
    },
    LINE,
    favorite_entry(loop),
    LINE,
    show_file_entry(loop.path),
  })
end
