-- Finds the sounds of this computer for the library: looks through the folders of the instruments
-- and the user's own ones, reads what each file is, and keeps the list for the next start. Used by
-- reapertino_sounds.lua.
--
-- Files are only read, never changed, and never run as Lua.
--
-- The search runs in small steps, a few milliseconds at a time, see Sounds.step.
--
-- This file is called with the other parts and adds its functions to Sounds:
--   loadfile("reapertino_sounds_finder.lua")(Sounds, Helpers, Categories, SoundPlugins)
local Sounds, Helpers, Categories, SoundPlugins = ...
local r = reaper
local clean, valid_utf8, stem, base_name =
  Helpers.clean, Helpers.valid_utf8, Helpers.stem, Helpers.base_name
local read_file = Helpers.read_file
local sort_in = Categories.sort_in
local HOME, slash = Helpers.HOME, Helpers.slash
local min = math.min

-- how deep folders are searched, and how many files at most
local MOST_DEPTH, MOST_FILES = 9, 60000
-- presets of REAPER for one plug-in, and the length of their names
local MOST_PRESETS, MOST_PRESET_NAME = 2000, 200

-- files in the data folder
local LIST_FILE, FOLDERS_FILE = "sounds.txt", "folders.txt"
-- the first line of the list; another number when its lines change
local LIST_HEAD = "ReaPertinoSounds 1"

-- all sounds in order; version goes up when the list has changed
Sounds.list, Sounds.version = {}, 0
-- why the last search ended too early; who shows it sets it back to nil
Sounds.fault = nil
-- id -> sound
local sound_by_id = {}

-- Ends one step of the search.
local pause = coroutine.yield

-- ---------------- Folders ----------------

-- The user's folder for documents may have another name.
local function documents_folder()
  local default = HOME .. "/Documents"
  if Helpers.os ~= "linux" then
    return default
  end
  local settings = read_file(HOME .. "/.config/user-dirs.dirs", 5000) or ""
  local folder = settings:match('\nXDG_DOCUMENTS_DIR="([^"\n]*)"')
  if not folder then
    return default
  end
  folder = folder:gsub("^%$HOME", function()
    return HOME
  end)
  -- the home folder itself means: there is none
  if folder:sub(1, 1) ~= "/" or #folder == 1 or folder == HOME .. "/" then
    return default
  end
  return folder
end

-- The user's own folders.
function Sounds.folders()
  local folders = {}
  for _, line in ipairs(Helpers.read_lines(FOLDERS_FILE)) do
    local folder = slash(line):gsub("/+$", "")
    if Helpers.absolute(folder) then
      folders[#folders + 1] = folder
    end
  end
  return folders
end

-- Returns false if the list cannot be written.
function Sounds.set_folders(folders)
  return Helpers.can_replace(FOLDERS_FILE) and Helpers.write_lines(FOLDERS_FILE, folders)
end

-- Where the instruments keep their sounds on Linux. add(path, arrangement)
local function add_linux_roots(add, documents)
  local data = os.getenv("XDG_DATA_HOME") or ""
  if data == "" then
    data = HOME .. "/.local/share"
  end
  for _, folder in ipairs({ data, "/usr/share", "/usr/local/share" }) do
    add(folder .. "/surge-xt/patches_factory", "factory")
    add(folder .. "/surge-xt/patches_3rdparty", "author")
  end
  add(documents .. "/Surge XT/Patches", "user")
  add(data .. "/DigitalSuburban/Dexed/Cartridges")
  add(HOME .. "/.u-he", "uhe")
  add(HOME .. "/.vital")
  add(data .. "/vital")
  add(HOME .. "/Music/Vital")
  add(documents .. "/SixSines")
  add(HOME .. "/Samples")
  add(documents .. "/SFZ instruments")
  add(HOME .. "/.config/DecentSampler/Sample Libraries")
end

-- From the manuals of the plug-ins, not tried with the real ones yet.
local function add_mac_and_windows_roots(add, documents)
  local is_mac = Helpers.os == "mac"
  local user_data, common_data
  if is_mac then
    user_data = HOME .. "/Library/Application Support"
    common_data = "/Library/Application Support"
  else
    user_data = slash(os.getenv("APPDATA") or "")
    common_data = slash(os.getenv("ProgramData") or "")
  end
  local local_data = slash(os.getenv("LOCALAPPDATA") or "")
  for _, folder in ipairs({ common_data, user_data, local_data }) do
    if folder ~= "" then
      add(folder .. "/Surge XT/patches_factory", "factory")
      add(folder .. "/Surge XT/patches_3rdparty", "author")
    end
  end
  add(documents .. "/Surge XT/Patches", "user")
  add(user_data .. "/DigitalSuburban/Dexed/Cartridges")
  if is_mac then
    add(HOME .. "/Library/Audio/Presets/u-he", "uhe")
    add("/Library/Audio/Presets/u-he", "uhe")
  else
    add(documents .. "/u-he", "uhe")
  end
  add((is_mac and HOME .. "/Music" or documents) .. "/Vital")
  add(documents .. "/SixSines")
  add(HOME .. "/Samples")
  add(documents .. "/SFZ instruments")
  add(user_data .. "/DecentSampler/Sample Libraries")
end

-- All folders with sounds: {path, arrangement}. Any of them may be missing. The arrangement:
--   "factory"  Surge XT: folders are kinds
--   "author"   Surge XT: folders are authors, kinds below them
--   "user"     Surge XT: the user's own patches
--   "uhe"      u-he: a folder for each plug-in with "Presets" and "UserPresets" below it
--   nil        anything
function Sounds.roots()
  local roots, seen = {}, {}
  local function add(path, arrangement)
    if not seen[path] then
      seen[path] = true
      roots[#roots + 1] = { path, arrangement }
    end
  end
  local add_roots = Helpers.os == "linux" and add_linux_roots or add_mac_and_windows_roots
  add_roots(add, documents_folder())
  for _, folder in ipairs(Sounds.folders()) do
    add(folder)
  end
  return roots
end

-- ---------------- What a file is ----------------

-- A name as it is shown.
local function shown(name)
  return clean(valid_utf8(name))
end

local function shown_folder(folders, i)
  return folders[i] and shown(folders[i]) or nil
end

-- The folders from the last one up to number first: the nearest one says most about the kind.
-- known: what counts before them.
local function hints_from(folders, first, known)
  local hints = known or {}
  for i = #folders, first, -1 do
    hints[#hints + 1] = folders[i]
  end
  return hints
end

-- One function for each file type: function(file, add). It calls add(sound) for each sound in the
-- file. file: {path, folders = the folders between root and file, arrangement, root}.
local READERS = {}

-- Surge XT
function READERS.fxp(file, add)
  local arrangement = file.arrangement
  local is_from_surge = arrangement == "factory" or arrangement == "author"
  if not is_from_surge then
    local start = read_file(file.path, 64)
    if not start or start:sub(17, 20) ~= "cjs3" then
      return
    end
  end
  local name = shown(stem(file.path))
  local author
  if arrangement == "factory" then
    author = "Factory"
  elseif arrangement == "author" then
    author = shown_folder(file.folders, 1)
  elseif arrangement == "user" then
    author = "User"
  end
  local first_kind_folder = arrangement == "author" and 2 or 1
  add({
    kind = "surge",
    name = name,
    path = file.path,
    by = author or valid_utf8(base_name(file.root)),
    cat = sort_in(name, true, hints_from(file.folders, first_kind_folder)),
  })
end

-- A sampled instrument. Its library is the first folder below the root, or the root.
local function add_sampled(kind, file, add)
  local name = Helpers.nice(stem(file.path))
  local library = shown(file.folders[1] or base_name(file.root))
  local hints = hints_from(file.folders, 1)
  hints[#hints + 1] = base_name(file.root)
  local category = sort_in(name, false, hints)
  if category == "other" then
    category = sort_in(library, false)
  end
  add({ kind = kind, name = name, path = file.path, by = library, cat = category })
end

-- DecentSampler. Presets whose notes switch groups on and off (key switches) damage the memory of
-- DecentSampler 1.49 when another one follows: REAPER crashed within 15 changes. They are not in
-- the list.
function READERS.dspreset(file, add)
  local KEY_SWITCH = "<note%s"
  if (read_file(file.path) or ""):find(KEY_SWITCH) then
    return
  end
  add_sampled("ds", file, add)
end

-- folders with parts of an instrument, no sounds
local SFZ_PARTS = { data = true, includes = true, include = true, modules = true, mappings = true }

-- sfizz
function READERS.sfz(file, add)
  for _, folder in ipairs(file.folders) do
    if SFZ_PARTS[folder:lower()] then
      return
    end
  end
  add_sampled("sfz", file, add)
end

-- Dexed: one sound for each voice of the cartridge
function READERS.syx(file, add)
  local voices = SoundPlugins.voices(read_file(file.path, 4200))
  if not voices then
    return
  end
  for i, name in ipairs(voices) do
    if name ~= "" and name:upper() ~= "INIT VOICE" then
      add({
        kind = "dexed",
        name = name,
        path = file.path,
        n = i - 1,
        by = shown((stem(file.path):gsub("_", " "))),
        cat = sort_in(name, true),
      })
    end
  end
end

function READERS.vital(file, add)
  local name = shown(stem(file.path))
  local start = read_file(file.path, 6000) or ""
  local style = start:match('"preset_style"%s*:%s*"([^"]*)"') or ""
  add({
    kind = "vital",
    name = name,
    path = file.path,
    by = shown_folder(file.folders, 1) or "",
    cat = sort_in(name, true, hints_from(file.folders, 1, { style })),
  })
end

-- u-he: .u-he/Diva/Presets/Diva/1 BASS; the "Modules" of Hive are no sounds
function READERS.h2p(file, add)
  local product, group = file.folders[1], file.folders[2]
  if file.arrangement ~= "uhe" or group ~= "Presets" and group ~= "UserPresets" then
    return
  end
  local start = read_file(file.path, 1200) or ""
  local tags = {}
  local tag_line = start:match("[\r\n]Categories:%s*[\r\n]+'([^'\r\n]*)") or ""
  for tag in tag_line:gmatch("[^,]+") do
    tags[#tags + 1] = clean(tag)
  end
  local author = start:match("[\r\n]Author:%s*[\r\n]+'([^'\r\n]*)") or ""
  local name = shown(stem(file.path))
  add({
    kind = "uhe",
    product = product,
    name = name,
    path = file.path,
    by = author ~= "" and shown(author) or "u-he",
    cat = sort_in(name, true, hints_from(file.folders, 3, tags)),
  })
end

-- Six Sines
function READERS.sxsnp(file, add)
  local name = shown(stem(file.path))
  add({
    kind = "six",
    name = name,
    path = file.path,
    by = shown_folder(file.folders, 1) or "User",
    cat = sort_in(name, true, hints_from(file.folders, 1)),
  })
end

-- ---------------- The instruments themselves ----------------

-- Where REAPER keeps the presets of a plug-in.
local function preset_file(ident)
  local file, id = SoundPlugins.parse_ident(ident)
  local format = file:match("%.(vst3)$") or file:match("%.(vst)%.so$") or file:match("%.(clap)$")
  if not format then
    return nil
  end
  local name = file:gsub("%.vst3$", ""):gsub("%.vst%.so$", ""):gsub("%.clap$", "")
  local number = id and "-" .. id or ""
  return ("%s/presets/%s-%s%s.ini"):format(r.GetResourcePath(), format, name, number)
end

-- Adds the instruments, and the presets that REAPER saved for them.
local function add_plugins(add)
  local READ_AGAIN = true
  for _, plugin in ipairs(Sounds.plugins.all(READ_AGAIN)) do
    if plugin.instrument then
      local category = Categories.instrument_kind(plugin.short)
      local function add_sound(sound)
        sound.kind = "plugin"
        sound.path = plugin.ident
        sound.plug = { name = plugin.name, ident = plugin.ident, short = plugin.short }
        add(sound)
      end
      add_sound({ name = plugin.short, by = plugin.vendor, cat = category })
      local file = preset_file(plugin.ident)
      local presets = file and read_file(file) or ""
      local count = 0
      for name in presets:gmatch("\nName=([^\r\n]+)") do
        if #name < MOST_PRESET_NAME then
          count = count + 1
          add_sound({
            name = shown(name),
            preset = name,
            by = "REAPER preset",
            cat = sort_in(name, category == "other", {}),
          })
        end
        if count > MOST_PRESETS then
          break
        end
      end
    end
  end
end

-- ---------------- Order ----------------

local function comes_before(a, b)
  if a.sort ~= b.sort then
    return a.sort < b.sort
  end
  return a.id < b.id
end

local function merge(a, b)
  local merged, next_a, next_b = {}, 1, 1
  for i = 1, #a + #b do
    local x, y = a[next_a], b[next_b]
    if y == nil or x and comes_before(x, y) then
      merged[i] = x
      next_a = next_a + 1
    else
      merged[i] = y
      next_b = next_b + 1
    end
    if i % 1000 == 0 then
      pause()
    end
  end
  return merged
end

-- Sorts by name; numbers in names count as numbers. In small pieces that are merged afterwards:
-- table.sort cannot pause.
local function sorted(sounds)
  local PIECE = 400
  for i, sound in ipairs(sounds) do
    sound.sort = sound.name:lower():gsub("%d+", function(digits)
      return ("%06d"):format(min(999999, tonumber(digits)))
    end)
    if i % 200 == 0 then
      pause()
    end
  end
  local pieces = {}
  for i = 1, #sounds, PIECE do
    local piece = table.move(sounds, i, min(i + PIECE - 1, #sounds), 1, {})
    table.sort(piece, comes_before)
    pieces[#pieces + 1] = piece
    pause()
  end
  while #pieces > 1 do
    local merged = {}
    for i = 1, #pieces, 2 do
      local a, b = pieces[i], pieces[i + 1]
      merged[#merged + 1] = b and merge(a, b) or a
    end
    pieces = merged
  end
  return pieces[1] or {}
end

-- ---------------- The list ----------------

-- Gives a sound its id and the text for the search.
local function complete(sound)
  local voice = sound.n and "#" .. sound.n or ""
  local preset = sound.preset and "#" .. sound.preset or ""
  sound.id = sound.kind .. "|" .. sound.path .. voice .. preset
  if sound.name == "" then
    sound.name = "?"
  end
  local categories = Categories.by_key
  local category = categories[sound.cat] or categories.other
  local parent = category.parent and categories[category.parent].title or ""
  sound.low = Helpers.fold(table.concat({
    sound.name,
    category.title,
    parent,
    SoundPlugins.plugin_of(sound),
    sound.by or "",
  }, " "))
  return sound
end

local function use_list(sounds)
  local by_id = {}
  for i, sound in ipairs(sounds) do
    by_id[sound.id] = sound
    if i % 1000 == 0 then
      pause()
    end
  end
  Sounds.list, Sounds.version, sound_by_id = sounds, Sounds.version + 1, by_id
end

function Sounds.find(id)
  return sound_by_id[id]
end

-- The list is kept with one line for each sound: ready at once the next time, and the search in
-- the background finds out what has changed.
local function save_list(sounds)
  local lines = { LIST_HEAD }
  for i, sound in ipairs(sounds) do
    if sound.kind ~= "plugin" then
      lines[#lines + 1] = table.concat({
        sound.kind,
        sound.cat,
        sound.name,
        sound.by or "",
        sound.n or "",
        sound.product or "",
        sound.path,
      }, "\t")
    end
    if i % 300 == 0 then
      pause()
    end
  end
  Helpers.write_lines(LIST_FILE, lines)
end

-- The sound of a line in the list, or nil if the line is damaged or the plug-in is gone.
local function parse_line(line)
  local kind, category, name, by, voice, product, path =
    line:match("^(%w+)\t([%w_]+)\t([^\t]+)\t([^\t]*)\t(%d*)\t([^\t]*)\t(.+)$")
  if not kind or not Helpers.absolute(path) then
    return nil
  end
  if not SoundPlugins.KINDS[kind] or not Categories.by_key[category] then
    return nil
  end
  if kind == "plugin" or kind == "uhe" and product == "" or kind == "dexed" and voice == "" then
    return nil
  end
  local sound = {
    kind = kind,
    cat = category,
    name = valid_utf8(name),
    by = valid_utf8(by),
    n = tonumber(voice),
    product = product ~= "" and product or nil,
    path = path,
  }
  return SoundPlugins.instrument(SoundPlugins.plugin_of(sound)) and complete(sound) or nil
end

-- Shows the list of the last time.
local function use_saved_list()
  local text = read_file(Helpers.DATA_FOLDER .. LIST_FILE)
  if not text or text:sub(1, #LIST_HEAD + 1) ~= LIST_HEAD .. "\n" then
    return
  end
  local sounds, line_count = {}, 0
  for line in text:gmatch("[^\n]+") do
    sounds[#sounds + 1] = parse_line(line)
    line_count = line_count + 1
    if line_count % 50 == 0 then
      pause()
    end
  end
  add_plugins(function(sound)
    sounds[#sounds + 1] = complete(sound)
  end)
  pause()
  use_list(sorted(sounds))
end

-- ---------------- The search ----------------

-- the search that is going on, or nil: {coroutine, file_count, is_stopped}
local search

-- Reads the files in one folder. add: see READERS
local function read_folder(root, path, folders, seen, add)
  local i = 0
  while true do
    local file_name = r.EnumerateFiles(path, i)
    if not file_name or search.is_stopped then
      return
    end
    i = i + 1
    search.file_count = search.file_count + 1
    local file_type = file_name:match("%.([%w]+)$")
    local reader = file_type and READERS[file_type:lower()]
    local full_path = path .. "/" .. file_name
    local is_odd = file_name:sub(1, 1) == "." or file_name:find("%c")
    if reader and not is_odd and not seen[full_path] then
      seen[full_path] = true
      reader({
        path = full_path,
        folders = folders,
        arrangement = root.arrangement,
        root = root.path,
      }, add)
      pause()
    elseif i % 200 == 0 then
      pause()
    end
  end
end

local function subfolders(path)
  local folders, i = {}, 0
  while true do
    local folder = r.EnumerateSubdirectories(path, i)
    if not folder then
      return folders
    end
    i = i + 1
    if folder:sub(1, 1) ~= "." and not folder:find("%c") then
      folders[#folders + 1] = folder
    end
  end
end

-- What a folder looks like: its first file and its first two folders.
local function appearance(path)
  return table.concat({
    r.EnumerateFiles(path, 0) or "",
    r.EnumerateSubdirectories(path, 0) or "",
    r.EnumerateSubdirectories(path, 1) or "",
  }, "\n")
end

-- Looks through a folder and those below it.
--   root      {path, arrangement}
--   folders   the names of the folders between root and this one
--   above     the appearances of the folders above
local function walk(root, path, folders, above, seen, add)
  local depth = #folders
  if depth > MOST_DEPTH or search.file_count > MOST_FILES or search.is_stopped then
    return
  end
  -- REAPER remembers what it has found in a folder: -1 makes it look again
  r.EnumerateFiles(path, -1)
  r.EnumerateSubdirectories(path, -1)
  local look = appearance(path)
  -- the same as a folder above it: a link that leads back. A folder with nothing but one folder
  -- says too little
  local has_enough = r.EnumerateFiles(path, 0) or r.EnumerateSubdirectories(path, 1)
  if above[look] and has_enough then
    return
  end
  above = setmetatable({ [look] = true }, { __index = above })
  read_folder(root, path, folders, seen, add)
  local below = subfolders(path)
  pause()
  for _, folder in ipairs(below) do
    local has_sounds = true
    if root.arrangement == "uhe" and depth == 1 then
      has_sounds = folder == "Presets" or folder == "UserPresets"
    end
    if has_sounds then
      local folders_below = table.move(folders, 1, depth, 1, {})
      folders_below[depth + 1] = folder
      walk(root, path .. "/" .. folder, folders_below, above, seen, add)
    end
  end
end

-- Without the plug-in there are no sounds.
local function with_installed_plugin(sounds)
  local is_installed, playable = {}, {}
  for _, sound in ipairs(sounds) do
    local can_play = sound.kind == "plugin"
    if not can_play then
      local plugin = SoundPlugins.plugin_of(sound)
      if is_installed[plugin] == nil then
        is_installed[plugin] = SoundPlugins.instrument(plugin) ~= nil
      end
      can_play = is_installed[plugin]
    end
    if can_play then
      playable[#playable + 1] = sound
    end
  end
  return playable
end

local function is_same_list(a, b)
  if #a ~= #b then
    return false
  end
  for i, sound in ipairs(a) do
    local other = b[i]
    if sound.id ~= other.id or sound.cat ~= other.cat or sound.by ~= other.by then
      return false
    end
  end
  return true
end

local function is_below_any(path, roots)
  for _, root in ipairs(roots) do
    local folder = root[1] .. "/"
    if path:sub(1, #folder) == folder then
      return true
    end
  end
  return false
end

-- After a search that was stopped: what was not looked at any more stays as it was, except in
-- folders that are no longer in the list.
local function keep_unseen(sounds, seen, roots)
  for i, sound in ipairs(Sounds.list) do
    if sound.kind ~= "plugin" and not seen[sound.path] and is_below_any(sound.path, roots) then
      sounds[#sounds + 1] = sound
    end
    if i % 500 == 0 then
      pause()
    end
  end
end

local function search_all()
  local sounds, seen = {}, {}
  local function add(sound)
    sounds[#sounds + 1] = complete(sound)
  end
  add_plugins(add)
  pause()
  local roots = Sounds.roots()
  for _, root in ipairs(roots) do
    local path, arrangement = root[1], root[2]
    walk({ path = path, arrangement = arrangement }, path, {}, {}, seen, add)
  end
  if search.is_stopped then
    keep_unseen(sounds, seen, roots)
  end
  sounds = with_installed_plugin(sounds)
  pause()
  sounds = sorted(sounds)
  if not is_same_list(sounds, Sounds.list) then
    use_list(sounds)
    pause()
    save_list(sounds)
  end
end

-- Starts to look for all sounds; Sounds.step does the work. quick: shows the list of the last time
-- first.
function Sounds.scan(quick)
  SoundPlugins.forget_installed()
  search = {
    file_count = 0,
    coroutine = coroutine.create(function()
      if quick then
        use_saved_list()
        pause()
      end
      search_all()
    end),
  }
end

-- How many files the search has seen, or nil when there is no search.
function Sounds.scanning()
  return search and search.file_count or nil
end

-- Stops the search: Sounds.step ends it then, with what it has found.
function Sounds.halt()
  if search then
    search.is_stopped = true
  end
end

-- Goes on for so many seconds. false when there is nothing more to do.
function Sounds.step(seconds)
  if not search then
    return false
  end
  local deadline = r.time_precise() + seconds
  repeat
    local ok, fault = coroutine.resume(search.coroutine)
    if not ok then
      search = nil
      Sounds.fault = fault
      return false
    end
    if coroutine.status(search.coroutine) == "dead" then
      search = nil
      return false
    end
  until r.time_precise() >= deadline
  return true
end
