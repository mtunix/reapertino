-- What the lists of the library panel hold: the folders and sounds of the columns, or the one list
-- with search, filters and order.
--
-- An entry is a sound of reapertino_sounds.lua, a loop of reapertino_loop_browser.lua (au = true),
-- a channel strip setting (file = its name) or an effect (fx = the plug-in). All of them have id,
-- name and low, the text for the search; settings and effects also have right, their small text.
-- A row of a column is {key, title, entry}; a folder has no entry.
local Library = ...
local ui, Sounds, Loops, Plugins = Library.ui, Library.Sounds, Library.Loops, Library.Plugins
local state = Library.state
local floor, max, min = math.floor, math.max, math.min

-- ---------------- Settings and effects ----------------

-- the channel strip settings and their folders, and the effects
local settings, effects = {}, {}
Library.settings = settings

function Library.read_settings()
  settings = {}
  Library.settings = settings
  local function add(list, folder)
    for _, item in ipairs(list) do
      if item.sub then
        local path = folder .. "/" .. item.name
        settings[#settings + 1] = { folder = path, title = item.name, above = folder }
        add(item.sub, path)
      else
        settings[#settings + 1] = {
          id = "setting|" .. item.file,
          name = item.name,
          file = item.file,
          folder = folder,
          right = folder:match("[^/]+$") or "",
          low = Sounds.fold(item.file .. " channel strip setting"),
        }
      end
    end
  end
  add(Plugins.settings(), "")
end

local function effect_before(a, b)
  if a.js ~= b.js then
    return b.js
  end
  local name_a, name_b = a.name:lower(), b.name:lower()
  if name_a ~= name_b then
    return name_a < name_b
  end
  return a.id < b.id
end

function Library.read_effects()
  effects = {}
  for _, plugin in ipairs(Plugins.all()) do
    if not plugin.instrument then
      local is_js = plugin.kind == "JS"
      local vendor = is_js and "JSFX" or plugin.vendor
      effects[#effects + 1] = {
        id = "fx|" .. plugin.name .. "|" .. (plugin.ident or ""),
        name = plugin.short:gsub("^.*/", ""),
        fx = plugin,
        right = vendor,
        cat = plugin.category,
        low = Sounds.fold(
          plugin.short .. " " .. vendor .. " " .. table.concat(plugin.categories, " ")
        ),
        js = is_js,
      }
    end
  end
  table.sort(effects, effect_before)
end

-- ---------------- About entries ----------------

local function is_searching()
  return state.query:find("%S") ~= nil
end
Library.is_searching = is_searching

function Library.is_filtered()
  local filters = state.filters
  if
    filters.category
    or filters.plugin
    or filters.favorites
    or filters.mine
    or filters.instrument
    or filters.type
    or filters.key
    or filters.tempo
  then
    return true
  end
  return false
end

-- true: one list, false: columns
function Library.is_one_list()
  local page = state.page
  return not state.columns
    or page == "all"
    or page == "loc"
    or page == "loops"
    or is_searching()
    or Library.is_filtered()
end

-- Is it the user's own: a setting, or in one of his folders?
local function is_own(entry)
  if entry.file then
    return true
  end
  if not entry.path then
    return false
  end
  for _, folder in ipairs(Sounds.folders()) do
    if entry.path:sub(1, #folder + 1) == folder .. "/" then
      return true
    end
  end
  return false
end
Library.is_own = is_own

local function type_of(entry)
  if entry.au then
    return Loops.type_of(entry)
  elseif entry.fx then
    return entry.right
  elseif entry.file then
    return "Channel Strip Setting"
  end
  return Sounds.plug_name(entry)
end
Library.type_of = type_of

-- The categories of effects begin with "fx:" as filters, so that they differ from kinds of sounds.
local function in_category(category, entry)
  if entry.fx then
    return Plugins.is_in(entry.fx, category:match("^fx:(.*)"))
  end
  return not entry.file and Sounds.inside(category, entry)
end

function Library.category_title(key)
  if key == "set" then
    return "My Settings"
  elseif key == "fav" then
    return "Favorites"
  elseif key:sub(1, 4) == "set/" then
    return key:match("[^/]+$")
  elseif Sounds.category[key] then
    return Sounds.category[key].title
  end
  return (key:gsub("^fx:", ""))
end

-- 12,345
function Library.count_text(count)
  if count >= 1000 then
    return ("%d,%03d"):format(count // 1000, count % 1000)
  end
  return tostring(count)
end

-- ---------------- The list of loops ----------------

local function project_tempo()
  return floor(Loops.project_tempo(Loops.playhead()) * 10 + 0.5) / 10
end
Library.project_tempo = project_tempo

-- The lowest and highest tempo that the filter leaves, or nil.
local function tempo_limits()
  local chosen = state.filters.tempo
  if chosen == "near" then
    local tempo = project_tempo()
    return tempo * Library.NEAR_TEMPO[1], tempo * Library.NEAR_TEMPO[2]
  end
  for _, choice in ipairs(Library.TEMPOS) do
    local key, _, lowest, highest = table.unpack(choice, 1, 4)
    if key == chosen then
      return lowest, highest
    end
  end
end

local function only_own(entries)
  local own = {}
  for _, entry in ipairs(entries) do
    if is_own(entry) then
      own[#own + 1] = entry
    end
  end
  return own
end

local function list_of_loops()
  local filters = state.filters
  local lowest, highest = tempo_limits()
  local loops
  loops, state.found = Loops.select(state.query, {
    what = state.loop_type ~= "" and state.loop_type or nil,
    type = filters.type,
    kind = filters.instrument,
    key = filters.key,
    near = filters.related,
    low = lowest,
    high = highest,
    fav = filters.favorites,
  }, state.loop_sort, state.loop_sort_down)
  if filters.mine then
    return only_own(loops)
  end
  return loops
end

-- ---------------- The order of the other views ----------------

-- What an entry is sorted by. fav: the favourites.
local function sort_text(entry, name, fav)
  if state.sort == "type" then
    return type_of(entry):lower()
  elseif state.sort == "fav" then
    return fav[entry.id] and "0" or "1"
  end
  return name
end

-- Sorts everything but loops. Returns the sorted list and entry -> {sort text, name, place before}.
local function sort_sounds(sounds, fav)
  local descending, by_name = state.sort_down, state.sort == "name"
  local sorted, keys = {}, {}
  for i, entry in ipairs(sounds) do
    local name = entry.name:lower()
    sorted[i] = entry
    keys[entry] = { sort_text(entry, name, fav), name, i }
  end
  table.sort(sorted, function(a, b)
    local x, y = keys[a], keys[b]
    if x[1] ~= y[1] then
      if descending then
        return x[1] > y[1]
      end
      return x[1] < y[1]
    end
    if x[2] ~= y[2] then
      if descending and by_name then
        return x[2] > y[2]
      end
      return x[2] < y[2]
    end
    return x[3] < y[3]
  end)
  return sorted, keys
end

-- Sorts the loops with the help of the lists that the loop browser keeps in order.
-- is_wanted: loop -> true
local function sort_loops(is_wanted, fav)
  local by_favorite = state.sort == "fav"
  local column = state.sort == "type" and "type" or "name"
  local sorted = {}
  for _, loop in ipairs(Loops.order(column, state.sort_down and not by_favorite)) do
    if is_wanted[loop] then
      sorted[#sorted + 1] = loop
    end
  end
  if not by_favorite then
    return sorted
  end
  local first, second = {}, {}
  for _, loop in ipairs(sorted) do
    local list = fav[loop.id] and first or second
    list[#list + 1] = loop
  end
  if state.sort_down then
    first, second = second, first
  end
  return table.move(second, 1, #second, #first + 1, first)
end

-- Puts the sorted loops between the sorted sounds. There may be 50,000 loops: they are in order
-- already and are not sorted again.
local function merge(sounds, keys, loops, fav)
  local descending = state.sort_down
  local names_descend = descending and state.sort == "name"
  local merged, next_sound = {}, 1
  for _, loop in ipairs(loops) do
    local name = loop.name:lower()
    local text = sort_text(loop, name, fav)
    while sounds[next_sound] do
      local key = keys[sounds[next_sound]]
      local sound_first
      if key[1] ~= text then
        sound_first = (key[1] < text) ~= descending
      else
        sound_first = key[2] == name or (key[2] < name) ~= names_descend
      end
      if not sound_first then
        break
      end
      merged[#merged + 1] = sounds[next_sound]
      next_sound = next_sound + 1
    end
    merged[#merged + 1] = loop
  end
  return table.move(sounds, next_sound, #sounds, #merged + 1, merged)
end

local function in_order(entries, fav)
  if state.sort == "relevance" then
    return entries
  end
  local sounds, loops, is_loop = {}, {}, {}
  for _, entry in ipairs(entries) do
    if entry.au then
      loops[#loops + 1] = entry
      is_loop[entry] = true
    else
      sounds[#sounds + 1] = entry
    end
  end
  local sorted, keys = sort_sounds(sounds, fav)
  if #loops == 0 then
    return sorted
  end
  return merge(sorted, keys, sort_loops(is_loop, fav), fav)
end

-- ---------------- The one list ----------------

local function append(list, more)
  return table.move(more, 1, #more, #list + 1, list)
end

-- The sounds and loops in one folder of the user.
local function entries_in_folder()
  local start = (state.folder or "") .. "/"
  local entries = {}
  for _, sound in ipairs(Sounds.list) do
    if sound.path and sound.path:sub(1, #start) == start then
      entries[#entries + 1] = sound
    end
  end
  return append(entries, (Loops.select("", { dir = state.folder })))
end

-- Everything in this view, before search and filters.
local function all_entries()
  if state.page == "fx" then
    return effects
  elseif state.page == "loc" then
    return entries_in_folder()
  end
  local entries = {}
  for _, setting in ipairs(settings) do
    if setting.file then
      entries[#entries + 1] = setting
    end
  end
  append(entries, Sounds.list)
  if state.page == "all" then
    append(entries, effects)
    append(entries, (Loops.select("", {})))
  end
  return entries
end

local function only_favorites_or_own(entries, fav)
  local want_favorites, want_own = state.filters.favorites, state.filters.mine
  if not want_favorites and not want_own then
    return entries
  end
  local kept = {}
  for _, entry in ipairs(entries) do
    if (not want_favorites or fav[entry.id]) and (not want_own or is_own(entry)) then
      kept[#kept + 1] = entry
    end
  end
  return kept
end

-- The next three filter the list, and note in state.found which filters would leave something.

local function filter_by_type(entries)
  if state.page == "sounds" then
    return entries
  end
  local wanted, found = state.filters.type, state.found
  local kept = {}
  for _, entry in ipairs(entries) do
    if entry.au then
      local loop_type = Loops.type_of(entry)
      found[loop_type] = true
      if loop_type == wanted then
        kept[#kept + 1] = entry
      end
    end
  end
  return wanted and kept or entries
end

local function filter_by_plugin(entries)
  local wanted, found = state.filters.plugin, state.found
  local kept = {}
  for _, entry in ipairs(entries) do
    if not entry.fx and not entry.file and not entry.au then
      local plugin = Sounds.plug_name(entry)
      if entry.kind ~= "plugin" then
        found["plug:" .. plugin] = true
      end
      if plugin == wanted then
        kept[#kept + 1] = entry
      end
    end
  end
  return wanted and kept or entries
end

local function filter_by_category(entries)
  local wanted, found = state.filters.category, state.found
  for _, entry in ipairs(entries) do
    if entry.cat then
      if entry.fx then
        for _, category in ipairs(entry.fx.categories) do
          found["fx:" .. category] = true
        end
      else
        found[entry.cat] = true
        local parent = Sounds.category[entry.cat].parent
        if parent then
          found[parent] = true
        end
      end
    end
  end
  if not wanted then
    return entries
  end
  local kept = {}
  for _, entry in ipairs(entries) do
    if entry.cat and in_category(wanted, entry) then
      kept[#kept + 1] = entry
    end
  end
  return kept
end

-- The entries of the one list. It also finds out state.found: the kinds, types and plug-ins that
-- the filters leave.
local function read_one_list()
  if state.page == "loops" then
    return list_of_loops()
  end
  local fav = Sounds.favorites()
  local entries = only_favorites_or_own(all_entries(), fav)
  entries = Sounds.search(entries, state.query)
  state.found = {}
  entries = filter_by_type(entries)
  entries = filter_by_plugin(entries)
  entries = filter_by_category(entries)
  return in_order(entries, fav)
end
Library.read_one_list = read_one_list

-- ---------------- The columns ----------------

local function folder_row(key, title)
  return { key = key, title = title }
end
local function entry_row(entry)
  return { key = entry.id, title = entry.name, entry = entry }
end

local function effect_rows(folder)
  local rows = {}
  if folder then
    for _, effect in ipairs(effects) do
      if Plugins.is_in(effect.fx, folder) then
        rows[#rows + 1] = entry_row(effect)
      end
    end
    return rows
  end
  local is_used = {}
  for _, effect in ipairs(effects) do
    for _, category in ipairs(effect.fx.categories) do
      is_used[category] = true
    end
  end
  for _, category in ipairs(Plugins.CATEGORIES) do
    if is_used[category] then
      rows[#rows + 1] = folder_row(category, category)
    end
  end
  return rows
end

-- The kinds that have sounds: key -> true, the kinds above them too.
local function used_categories()
  local is_used = {}
  for _, sound in ipairs(Sounds.list) do
    is_used[sound.cat] = true
    local parent = Sounds.category[sound.cat].parent
    if parent then
      is_used[parent] = true
    end
  end
  return is_used
end
Library.used_categories = used_categories

local function first_column_rows()
  local rows = { folder_row("set", "My Settings") }
  if next(Sounds.favorites()) then
    rows[2] = folder_row("fav", "Favorites")
  end
  local is_used = used_categories()
  for _, category in ipairs(Sounds.CATEGORIES) do
    local key, title, parent = category[1], category[2], category[4]
    if is_used[key] and not parent then
      rows[#rows + 1] = folder_row(key, title)
    end
  end
  return rows
end

-- folder: "" for the top, else "/name/name"
local function setting_rows(folder)
  local rows = {}
  for _, setting in ipairs(settings) do
    if setting.title and setting.above == folder then
      rows[#rows + 1] = folder_row("set" .. setting.folder, setting.title)
    end
  end
  for _, setting in ipairs(settings) do
    if setting.file and setting.folder == folder then
      rows[#rows + 1] = entry_row(setting)
    end
  end
  return rows
end

local function favorite_rows()
  local rows, fav = {}, Sounds.favorites()
  for _, sound in ipairs(Sounds.list) do
    if fav[sound.id] then
      rows[#rows + 1] = entry_row(sound)
    end
  end
  return rows
end

local function category_rows(folder)
  local rows, has_sounds = {}, {}
  for _, sound in ipairs(Sounds.list) do
    has_sounds[sound.cat] = true
  end
  for _, category in ipairs(Sounds.CATEGORIES) do
    local key, title, parent = category[1], category[2], category[4]
    if parent == folder and has_sounds[key] then
      rows[#rows + 1] = folder_row(key, title)
    end
  end
  for _, sound in ipairs(Sounds.list) do
    if sound.cat == folder then
      rows[#rows + 1] = entry_row(sound)
    end
  end
  return rows
end

-- The rows of a folder; nil: of the first column.
local function rows_of_folder(folder)
  if state.page == "fx" then
    return effect_rows(folder)
  elseif not folder then
    return first_column_rows()
  elseif folder:sub(1, 3) == "set" then
    return setting_rows(folder:sub(4))
  elseif folder == "fav" then
    return favorite_rows()
  end
  return category_rows(folder)
end

-- The place of a row in a column and the row, or nothing.
local function find_row(rows, key)
  for i, row in ipairs(rows) do
    if row.key == key then
      return i, row
    end
  end
end
Library.find_row = find_row

-- The first folder that has something.
local function first_folder(rows)
  for _, row in ipairs(rows) do
    if row.key ~= "set" or #settings > 0 then
      return row.key
    end
  end
end

-- Fills the columns along the open folders and returns the entries of the last one. Folders that
-- are gone are taken out of the path.
local function read_columns()
  local view = Library.view()
  local columns = { rows_of_folder() }
  state.column_rows, state.found = columns, {}
  local is_ready = Sounds.version > 0 or state.page == "fx"
  if is_ready and not find_row(columns[1], view.path[1]) then
    view.path = { first_folder(columns[1]) }
  end
  for i, folder in ipairs(view.path) do
    local _, row = find_row(columns[i], folder)
    if not row or row.entry then
      for j = #view.path, i, -1 do
        view.path[j] = nil
      end
      break
    end
    columns[i + 1] = rows_of_folder(folder)
  end
  view.column = max(1, min(#columns, view.column))
  local entries = {}
  for _, row in ipairs(columns[#columns]) do
    if row.entry then
      entries[#entries + 1] = row.entry
    end
  end
  return entries
end

-- ---------------- Up to date ----------------

-- Everything that the lists depend on, as one text.
local function sources()
  local filters = state.filters
  return table.concat({
    state.page,
    state.folder or "",
    state.query,
    tostring(filters.category),
    tostring(filters.plugin),
    tostring(filters.favorites),
    tostring(filters.mine),
    state.loop_type,
    tostring(filters.instrument),
    tostring(filters.type),
    tostring(filters.key),
    tostring(filters.related),
    tostring(filters.tempo),
    filters.tempo == "near" and project_tempo() or 0,
    state.loop_sort,
    tostring(state.loop_sort_down),
    Loops.version,
    Sounds.version,
    state.changes,
    state.sort,
    tostring(state.sort_down),
    tostring(state.columns),
    table.concat(Library.view().path, "\1"),
  }, "\n")
end

-- what the lists were made from
local made_from

-- Makes the lists again when something they depend on has changed:
--   state.items         the entries of the one list, or of the last column
--   state.column_rows   the rows of each column; empty with one list
--   state.place_of      id -> place in items
--   state.apart         id -> what tells an entry from others of its name
--   state.found         the kinds, types and plug-ins that the filters leave
function Library.update_lists()
  if sources() == made_from then
    return
  end
  if Library.is_one_list() then
    state.items, state.column_rows = read_one_list(), {}
  else
    state.items = read_columns()
  end
  state.place_of = {}
  local others = {} -- no loops
  for i, entry in ipairs(state.items) do
    state.place_of[entry.id] = i
    if not entry.au then
      others[#others + 1] = entry
    end
  end
  state.apart = Sounds.tell_apart(others)
  if #others < #state.items then
    for id, text in pairs(Loops.tell_apart(state.items)) do
      state.apart[id] = text
    end
  end
  -- read_columns may have changed the path
  made_from = sources()
end

-- For changes that sources() does not know: favourites and settings.
function Library.lists_changed()
  state.changes = state.changes + 1
  ui.dirty = true
end

-- The entry that is chosen in this view, or nil.
function Library.chosen_entry()
  local chosen = Library.view().chosen
  if chosen then
    return state.items[state.place_of[chosen] or 0]
  end
end

-- How many sounds each instrument plug-in has: the names in order, and name -> count.
function Library.instrument_plugins()
  local names, counts = {}, {}
  for _, sound in ipairs(Sounds.list) do
    if sound.kind ~= "plugin" then
      local name = Sounds.plug_name(sound)
      if not counts[name] then
        counts[name] = 0
        names[#names + 1] = name
      end
      counts[name] = counts[name] + 1
    end
  end
  table.sort(names, function(a, b)
    return a:lower() < b:lower()
  end)
  return names, counts
end
