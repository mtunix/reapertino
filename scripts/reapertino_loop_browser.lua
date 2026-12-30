-- The loops of this computer for the library: finds audio and MIDI files, sorts and filters them,
-- plays them and puts them into the project. Without a window, so that it can be tested alone
-- (tests/test_loops.py); the window is reapertino_panel_library.lua.
--
-- This file finds the loops, keeps the list and says how a loop fits into the project. Its parts:
--   reapertino_loop_files.lua     what a file is: loop or one-shot, tempo, beats, key, instrument
--   reapertino_loop_midi.lua      reads and writes MIDI files
--   reapertino_loop_keys.lua      musical keys as numbers
--   reapertino_loop_preview.lua   listening, and the picture of the sound
--   reapertino_loop_place.lua     a loop becomes a region
--   reapertino_loop_export.lua    a region becomes a loop
--   reapertino_loop_helpers.lua   small helpers
--
-- The user's files are only read. The list, the favourites and everything else lie in the data
-- folder of the library. REAPER keeps its waveforms beside an audio file, so the panel reads them
-- through a link in our own folder. A loop that is placed is REAPER's own import: whether the file
-- is copied into the project and where its waveform goes, say REAPER's settings.
--
-- The search itself is one "find" in a process of its own: 50,000 files, folders on a sleeping
-- disk, links in circles and folders without rights never stop REAPER. What is new or changed
-- (size, date) is read afterwards in small steps, the rest comes from the list of the last time.
--
-- A loop in the list has these fields:
--   id, path         where the file is
--   name, by         its name, and the folder it lies in
--   au               true: it is from here, no sound of reapertino_sounds.lua
--   midi             true for a MIDI file, else nil
--   loop             false for a one-shot
--   kind, cat        the instrument: a key of LoopFiles.KINDS, and the same kind among the sounds
--   tempo, beats     of a loop; guess = true: they are guessed
--   num              beats in a bar, nil: 4
--   key              see reapertino_loop_keys.lua
--   len              seconds, nil for MIDI
--   side             true: found in the folder of the project, only shown in its own view
--   low, sort        the text for the search, and the one for the order by name
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
-- reapertino_sounds.lua can be handed over when it is loaded already
local Sounds = ... or dofile(HERE .. "reapertino_sounds.lua")
local Helpers = dofile(HERE .. "reapertino_loop_helpers.lua")
local Keys = dofile(HERE .. "reapertino_loop_keys.lua")
local LoopFiles = dofile(HERE .. "reapertino_loop_files.lua")
local base_name, folder_of, round = Helpers.base_name, Helpers.folder_of, Helpers.round
local read_file, shell_quote = Helpers.read_file, Helpers.shell_quote
local beat_at, time_of_beat, is_action_on =
  Helpers.beat_at, Helpers.time_of_beat, Helpers.is_action_on
local floor, max, min, abs = math.floor, math.max, math.min, math.abs

local HOME, DATA_FOLDER = Sounds.home, Sounds.data
local LIST_FILE = DATA_FOLDER .. "loops.txt"
-- the first line of the list; another number when its lines change
local LIST_HEAD = "ReaPertinoLoops 2"

-- "Options: Toggle snapping"
local ACTION_SNAP = 1157
local PLAYING = 1 -- a bit of GetPlayState

-- how deep the folders are searched
local MAX_DEPTH = 16
-- seconds for the search, then it has failed
local SEARCH_TIMEOUT = 900
-- While files are read, the list is saved again and again: after so many seconds, but never before
-- this many times the seconds that the last time took. So saving takes less than a tenth of the time.
local SAVE_EVERY = 30
local SAVE_PAUSE_FACTOR = 12
-- files of a search that are older were left by a REAPER that was ended in between
local OLD_SEARCH_MINUTES = 1440

local LoopBrowser = {
  -- all loops, sorted by name. version goes up with every new list
  list = {},
  version = 0,
  KINDS = LoopFiles.KINDS,
  kind = {}, -- key -> title
  examine = LoopFiles.examine,
  key_of = Keys.parse,
  key_name = Keys.name,
  shift = Keys.shift,
  fits = Keys.fits,
  -- Use Project Tempo, Use Project Key, Preview Volume
  opt = { tempo = true, key = false, volume = 1 },
  -- the tests make it shorter
  save_every = SAVE_EVERY,
}
for _, kind in ipairs(LoopBrowser.KINDS) do
  local key, title = kind[1], kind[2]
  LoopBrowser.kind[key] = title
end

-- the search runs in a coroutine, a few milliseconds at a time: see LoopBrowser.step
local function pause()
  coroutine.yield()
end

-- ---------------- Places ----------------

-- The part of REAPER's ini file for the Media Explorer.
local function explorer_settings()
  local ini = "\n" .. (read_file(r.get_ini_file()) or ""):gsub("\r", "")
  return ini:match("\n%[reaper_sexplorer%]\n(.-)\n%[")
    or ini:match("\n%[reaper_sexplorer%]\n(.*)$")
    or ""
end

-- The folders and databases of REAPER's Media Explorer.
local function explorer_folders()
  local folders, seen = {}, {}
  local function add(path)
    path = Sounds.slash(path):gsub("/+$", "")
    if Sounds.absolute(path) and #path > 1 and path ~= HOME and not seen[path] then
      seen[path] = true
      folders[#folders + 1] = path
    end
  end
  for shortcut in explorer_settings():gmatch("Shortcut%d+=([^\n]*)") do
    if shortcut:match("%.ReaperFileList$") then
      local path = shortcut
      if not Sounds.absolute(Sounds.slash(path)) then
        path = r.GetResourcePath() .. "/MediaDB/" .. path
      end
      for folder in (read_file(path) or ""):gmatch('PATH "([^"\r\n]*)"') do
        add(folder)
      end
    else
      add(shortcut)
    end
  end
  return folders
end

local function documents_folder()
  for _, root in ipairs(Sounds.roots()) do
    local folder = root[1]:match("^(.*)/SFZ instruments$")
    if folder then
      return folder
    end
  end
  return HOME .. "/Documents"
end

-- where the loops go that the user exports
LoopBrowser.mine = documents_folder() .. "/My Loops"

-- nil also for a project that lies in the home folder itself: everything would be looked through
function LoopBrowser.project_folder()
  local _, project_path = r.EnumProjects(-1)
  local folder = folder_of(Sounds.slash(project_path))
  local holds_home = (HOME .. "/"):sub(1, #folder + 1) == folder .. "/"
  if folder == "" or holds_home then
    return nil
  end
  return folder
end

local function is_same_or_inside(folder, outer)
  return folder == outer or folder:sub(1, #outer + 1) == outer .. "/"
end

local function is_inside_any(folder, outer_folders)
  for _, outer in ipairs(outer_folders) do
    if is_same_or_inside(folder, outer) then
      return true
    end
  end
  return false
end

-- The folders to look into, none inside another one.
function LoopBrowser.places()
  local candidates = { HOME .. "/Samples", HOME .. "/Loops", LoopBrowser.mine }
  for _, folder in ipairs(Sounds.folders()) do
    candidates[#candidates + 1] = folder
  end
  for _, folder in ipairs(explorer_folders()) do
    candidates[#candidates + 1] = folder
  end
  table.sort(candidates, function(a, b)
    return #a < #b
  end)
  local folders = {}
  for _, folder in ipairs(candidates) do
    if not is_inside_any(folder, folders) then
      folders[#folders + 1] = folder
    end
  end
  return folders
end

-- ---------------- The list ----------------

-- path -> "size date" of all files that were looked at
local stamps = {}
-- path -> loop; false: looked at, nothing that can be played. nil before the first list
local loop_by_path
-- LoopBrowser.order keeps the orders it has made, until there is a new list
local orders = {}

-- the same kind among the sounds of the library
local SOUND_CATEGORY = { synth = "syn", fx = "syn_fx" }

local function add_search_fields(loop)
  loop.cat = SOUND_CATEGORY[loop.kind] or loop.kind
  local kind_title = LoopBrowser.kind[loop.kind] or ""
  local midi_word = loop.midi and " midi" or ""
  loop.low = Sounds.fold(loop.name .. " " .. kind_title .. " " .. loop.by .. midi_word)
  -- "Beat 2" comes before "Beat 10"
  loop.sort = loop.name:lower():gsub("%d+", function(digits)
    return ("%06d"):format(min(999999, tonumber(digits)))
  end)
  return loop
end

local function comes_before(a, b)
  if a.sort ~= b.sort then
    return a.sort < b.sort
  end
  return a.path < b.path
end

local function merge(a, b)
  local merged, i, j = {}, 1, 1
  for k = 1, #a + #b do
    local from_a, from_b = a[i], b[j]
    if from_b == nil or from_a and comes_before(from_a, from_b) then
      merged[k] = from_a
      i = i + 1
    else
      merged[k] = from_b
      j = j + 1
    end
    if k % 1000 == 0 then
      pause()
    end
  end
  return merged
end

-- A merge sort: table.sort cannot pause.
local function sort_in_steps(list)
  local RUN_LENGTH = 400
  local runs = {}
  for i = 1, #list, RUN_LENGTH do
    local run = table.move(list, i, min(i + RUN_LENGTH - 1, #list), 1, {})
    table.sort(run, comes_before)
    runs[#runs + 1] = run
    pause()
  end
  while #runs > 1 do
    local longer_runs = {}
    for i = 1, #runs, 2 do
      local a, b = runs[i], runs[i + 1]
      longer_runs[#longer_runs + 1] = b and merge(a, b) or a
    end
    runs = longer_runs
  end
  return runs[1] or {}
end

local function use_list(list, new_stamps)
  local by_path, count = {}, 0
  for path in pairs(new_stamps) do
    by_path[path] = false
    count = count + 1
    if count % 2000 == 0 then
      pause()
    end
  end
  for i, loop in ipairs(list) do
    by_path[loop.path] = loop
    if i % 2000 == 0 then
      pause()
    end
  end
  LoopBrowser.list, LoopBrowser.version = list, LoopBrowser.version + 1
  loop_by_path, stamps, orders = by_path, new_stamps, {}
end

function LoopBrowser.find(id)
  return loop_by_path and loop_by_path[id] or nil
end

-- The search that is going on, or nil:
--   coroutine, result_file
--   is_stopped               it ends as soon as it can, with what it has found
--   open_file                the new list while it is written
--   read_count, file_count   how many of the files that are new or changed have been read, and how
--                            many there are; nil before that
local search

-- ---------------- The list on the disk ----------------
-- One line for each loop, and one for each file that cannot be played: they are not read again.

local function number_text(value)
  if not value then
    return ""
  end
  if value % 1 == 0 then
    return ("%d"):format(value)
  end
  return ("%.9g"):format(value)
end

local function loop_line(loop, stamp)
  local flags = (loop.loop and "l" or "o")
    .. (loop.midi and "m" or "a")
    .. (loop.guess and "g" or "s")
  return table.concat({
    stamp or "0 0",
    flags,
    loop.kind or "",
    number_text(loop.tempo),
    number_text(loop.beats),
    number_text(loop.num),
    number_text(loop.key),
    number_text(loop.len),
    loop.name,
    loop.by,
    loop.path,
  }, "\t")
end

local LOOP_LINE_PATTERN = "^(%d+ %d+)\t(%l%l%l)\t(%l*)\t([%d%.]*)\t(%d*)\t(%d*)\t(%d*)"
  .. "\t([%d%.e%-]*)\t([^\t]+)\t([^\t]*)\t(.+)$"

-- Writes the list in small steps. While a search still reads files, new_list and new_stamps are what
-- it has so far; what it has not looked at yet stays as it was. The file of before stays whole until
-- the new one is.
local function save_list(new_list, new_stamps)
  r.RecursiveCreateDirectory(DATA_FOLDER:sub(1, -2), 0)
  -- a name of its own for each search: one that was given up may still have its file open
  local new_file = search.result_file .. ".list"
  local file = io.open(new_file, "wb")
  if not file then
    return
  end
  search.open_file = file
  local lines, ok = { LIST_HEAD }, true
  local function flush()
    if #lines > 0 then
      ok = ok and file:write(table.concat(lines, "\n"), "\n")
      lines = {}
    end
    pause()
  end
  local count = 0
  local function add(line)
    lines[#lines + 1] = line
    count = count + 1
    if count % 200 == 0 then
      flush()
    end
  end

  local is_written = {}
  for _, loop in ipairs(new_list) do
    is_written[loop.path] = true
    if not loop.side then
      add(loop_line(loop, new_stamps[loop.path]))
    end
  end
  local looked_at = 0
  local function pause_sometimes()
    looked_at = looked_at + 1
    if looked_at % 1000 == 0 then
      pause()
    end
  end
  for path, stamp in pairs(new_stamps) do
    if not is_written[path] then
      add(stamp .. "\t-\t" .. path)
    end
    pause_sometimes()
  end
  -- after a search these are the same stamps, and nothing is left to do
  for path, stamp in pairs(new_stamps ~= stamps and stamps or {}) do
    if not new_stamps[path] then
      local loop = loop_by_path[path]
      if not loop then
        add(stamp .. "\t-\t" .. path)
      elseif not loop.side then
        add(loop_line(loop, stamp))
      end
    end
    pause_sometimes()
  end
  flush()
  search.open_file = nil
  if file:close() and ok and Sounds.files.replace(new_file, LIST_FILE) then
    return
  end
  os.remove(new_file)
end

-- The loop that a line holds and the stamp of its file, or nil when the line is damaged.
local function parse_loop_line(line)
  local stamp, flags, kind, tempo, beats, num, key, len, name, by, path =
    line:match(LOOP_LINE_PATTERN)
  if not stamp or not Sounds.absolute(path) then
    return nil
  end
  local loop = {
    id = path,
    path = path,
    name = Helpers.valid_utf8(name),
    by = Helpers.valid_utf8(by),
    au = true,
    loop = flags:sub(1, 1) == "l",
    midi = flags:sub(2, 2) == "m" or nil,
    guess = flags:sub(3, 3) == "g" or nil,
    kind = LoopBrowser.kind[kind] and kind or nil,
    tempo = LoopFiles.valid_tempo(tonumber(tempo)),
    beats = tonumber(beats),
    num = tonumber(num),
    key = tonumber(key),
    len = tonumber(len),
  }
  if loop.key and loop.key > 35 then
    loop.key = nil
  end
  local has_length = loop.midi or loop.len and loop.len > 0
  local has_beats = loop.tempo and loop.beats and loop.beats > 0
  if has_length and (not loop.loop or has_beats) then
    return loop, stamp
  end
end

local function load_list()
  local text = read_file(LIST_FILE)
  if not text or text:sub(1, #LIST_HEAD + 1) ~= LIST_HEAD .. "\n" then
    return
  end
  local list, new_stamps, line_count = {}, {}, 0
  -- a list that was saved in the middle of a search has no order yet
  local is_sorted = true
  for line in text:gmatch("[^\n]+") do
    local loop, stamp = parse_loop_line(line)
    if loop then
      add_search_fields(loop)
      is_sorted = is_sorted and not (list[1] and comes_before(loop, list[#list]))
      list[#list + 1] = loop
      new_stamps[loop.path] = stamp
    else
      local other_stamp, path = line:match("^(%d+ %d+)\t%-\t(.+)$")
      if other_stamp and Sounds.absolute(path) then
        new_stamps[path] = other_stamp
      end
    end
    line_count = line_count + 1
    if line_count % 40 == 0 then
      pause()
    end
  end
  use_list(is_sorted and list or sort_in_steps(list), new_stamps)
end

-- ---------------- Finding the files ----------------
-- Both ways return one text: for each file "size date<tab>path<zero byte>".

-- An instrument: the samples beside and below it are its parts, no one-shots. Of the XML files only
-- those of drum kits.
local INSTRUMENT_TYPES = { sfz = true, dspreset = true, nki = true, exs = true, xml = true }

local search_count = 0
-- how many files were found so far
local found_count = 0

local function is_wanted_file(name)
  if name:sub(1, 1) == "." then
    return false
  end
  local extension = (name:match("%.(%w+)$") or ""):lower()
  if LoopFiles.TYPES[extension] then
    return true
  end
  if extension == "xml" then
    return name:lower():find("kit.*%.xml$") ~= nil
  end
  return INSTRUMENT_TYPES[extension]
end

-- REAPER gives no dates, so a sum over the beginning and the end of the file stands for it.
local function checksum(file, size)
  local PART = 256
  file:seek("set", 0)
  local bytes = file:read(PART) or ""
  file:seek("set", max(0, size - PART))
  bytes = bytes .. (file:read(PART) or "")
  local sum = 0
  for i = 1, #bytes - 3, 4 do
    sum = (sum * 31 + ("<I4"):unpack(bytes, i)) % 2147483647
  end
  return sum
end

local function files_and_folders_in(folder)
  -- forget what REAPER remembers
  r.EnumerateFiles(folder, -1)
  r.EnumerateSubdirectories(folder, -1)
  local files, folders = {}, {}
  while true do
    local name = r.EnumerateFiles(folder, #files)
    if not name then
      break
    end
    files[#files + 1] = name
    if #files % 500 == 0 then
      pause()
    end
  end
  while true do
    local name = r.EnumerateSubdirectories(folder, #folders)
    if not name then
      break
    end
    folders[#folders + 1] = name
  end
  return files, folders
end

-- Half lists of a REAPER that was ended while it saved. One that is being written stays: Windows
-- removes no open file.
local function remove_old_lists()
  r.EnumerateFiles(DATA_FOLDER, -1)
  local names = {}
  repeat
    local name = r.EnumerateFiles(DATA_FOLDER, #names)
    names[#names + 1] = name
  until not name
  for _, name in ipairs(names) do
    if name:find("^find%-.*%.list$") then
      os.remove(DATA_FOLDER .. name)
    end
  end
end

-- The search on Windows, where there is no find: in small steps.
local function find_with_reaper(roots)
  remove_old_lists()
  local found, todo = {}, {}
  for i, root in ipairs(roots) do
    todo[i] = { path = root, depth = 1 }
  end
  while #todo > 0 and not search.is_stopped do
    local folder = table.remove(todo)
    local files, subfolders = files_and_folders_in(folder.path)
    folder.content = table.concat(files, "\0") .. "\1" .. table.concat(subfolders, "\0")
    -- the same content as a folder above it: a link that leads back
    local same = folder.parent
    while same and same.content ~= folder.content do
      same = same.parent
    end
    if not same or #files == 0 then
      for _, name in ipairs(files) do
        if search.is_stopped then
          break
        end
        local file = is_wanted_file(name) and io.open(folder.path .. "/" .. name, "rb")
        if file then
          local size = file:seek("end") or 0
          if size > 0 then
            local stamp = ("%d %d"):format(size, checksum(file, size))
            found[#found + 1] = ("%s\t%s/%s\0"):format(stamp, folder.path, name)
            found_count = #found
            if #found % 20 == 0 then
              pause()
            end
          end
          file:close()
        end
      end
      if folder.depth < MAX_DEPTH then
        for _, name in ipairs(subfolders) do
          if name:sub(1, 1) ~= "." then
            todo[#todo + 1] =
              { path = folder.path .. "/" .. name, depth = folder.depth + 1, parent = folder }
          end
        end
      end
    end
    pause()
  end
  return table.concat(found)
end

-- The script that writes what it finds into result_file. That file appears at the very end: it says
-- that all went well. The script looks whether its own file is still there: when we take it away,
-- the search is over.
local function search_script(roots, result_file)
  local quoted_roots, names = {}, {}
  for i, root in ipairs(roots) do
    quoted_roots[i] = shell_quote(root)
  end
  for extension in pairs(LoopFiles.TYPES) do
    names[#names + 1] = "-iname '*." .. extension .. "'"
  end
  for extension in pairs(INSTRUMENT_TYPES) do
    local start = extension == "xml" and "*kit*." or "*."
    names[#names + 1] = "-iname '" .. start .. extension .. "'"
  end
  local print_files = "-printf '%s %T@\\t%p\\0'"
  if Sounds.os == "mac" then
    print_files = "-exec stat -L -f '%z %m%t%N' {} + 2>/dev/null | tr '\\n' '\\0'"
  end
  local part_file = shell_quote(result_file .. ".part")
  local script_file = shell_quote(result_file .. ".sh")
  return table.concat({
    "LC_ALL=C; export LC_ALL",
    -- what is left from a REAPER that was ended in between
    ("find %s -maxdepth 1 -name 'find-*' -mmin +%d -exec rm -f {} + 2>/dev/null"):format(
      shell_quote(DATA_FOLDER:sub(1, -2)),
      OLD_SEARCH_MINUTES
    ),
    -- in the background: ends the "find" below when the script is taken away
    "(while [ -e " .. script_file .. " ]; do sleep 1; done; pkill -P $$ find) >/dev/null 2>&1 &",
    "watcher=$!",
    "nice -n 10 find -L "
      .. table.concat(quoted_roots, " ")
      .. (" -mindepth 1 -maxdepth %d"):format(MAX_DEPTH)
      .. " -name '.*' -prune -o -type f -size +0 \\( "
      .. table.concat(names, " -o ")
      .. " \\) "
      .. print_files
      .. " > "
      .. part_file
      .. " 2>/dev/null",
    "kill $watcher",
    ("if [ -e %s ]; then mv %s %s; else rm -f %s; fi"):format(
      script_file,
      part_file,
      shell_quote(result_file),
      part_file
    ),
    "rm -f " .. script_file,
    "",
  }, "\n")
end

-- Counts the files in what the script has written since the last time: how many so far. Returns the
-- place in the file up to which they are counted.
local function count_found(part_file, place)
  local MOST_BYTES = 1 << 20
  local file = io.open(part_file, "rb")
  if not file then
    return place
  end
  file:seek("set", place)
  local text = file:read(MOST_BYTES) or ""
  file:close()
  for _ in text:gmatch("%z") do
    found_count = found_count + 1
  end
  return place + #text
end

local function find_with_shell(roots, result_file)
  local script_file = result_file .. ".sh"
  if not Helpers.write_file(script_file, search_script(roots, result_file)) then
    error("the folder " .. DATA_FOLDER .. " cannot be written", 0)
  end
  r.ExecProcess('/bin/sh "' .. script_file .. '"', -2)
  local started, next_look, counted_to = r.time_precise(), 0, 0
  while not search.is_stopped do
    local now = r.time_precise()
    if now > next_look then
      next_look = now + 0.1
      if r.file_exists(result_file) then
        break
      end
      counted_to = count_found(result_file .. ".part", counted_to)
      if now - started > SEARCH_TIMEOUT then
        error("the search took too long", 0)
      end
    end
    coroutine.yield(true) -- nothing to do now
  end
  if search.is_stopped then
    os.remove(script_file)
  end
  local found = read_file(result_file) or ""
  os.remove(result_file)
  pause()
  return found
end

-- ---------------- Reading what was found ----------------

-- Returns a list of {path, stamp} and the folders that hold an instrument.
local function parse_found(found, is_root)
  local files, instrument_folders = {}, {}
  for size, date, path in found:gmatch("(%d+) (%d+)[%d%.]*\t([^%z]+)%z") do
    local extension = path:match("%.(%w+)$"):lower()
    -- a name over two lines or with other signs that no list can hold
    local is_legal_name = not path:find("%c")
    if is_legal_name and INSTRUMENT_TYPES[extension] then
      local folder = folder_of(path)
      if not is_root[folder] then
        instrument_folders[folder] = true
      end
    elseif is_legal_name then
      files[#files + 1] = { path = path, stamp = size .. " " .. date }
    end
    found_count = found_count + 1
    if found_count % 300 == 0 then
      pause()
    end
  end
  return files, instrument_folders
end

-- Returns a function that says whether a folder belongs to an instrument.
local function instrument_test(instrument_folders, is_root)
  local known = {}
  local function belongs(folder)
    local answer = known[folder]
    if answer == nil then
      answer = instrument_folders[folder] or false
      if not answer and #folder > 1 and not is_root[folder] then
        answer = belongs(folder_of(folder))
      end
      known[folder] = answer
    end
    return answer
  end
  return belongs
end

local function find_root(folder, is_root)
  while not is_root[folder] and #folder > 1 do
    folder = folder_of(folder)
  end
  return folder
end

-- Is this file in the list of before, and has it not changed since?
local function is_known(file)
  return stamps[file.path] == file.stamp and loop_by_path ~= nil and loop_by_path[file.path] ~= nil
end

-- How many of the files must be read.
local function count_unknown(files, belongs_to_instrument)
  local count, is_counted = 0, {}
  for i, file in ipairs(files) do
    local path = file.path
    if
      not is_counted[path]
      and not is_known(file)
      and not belongs_to_instrument(folder_of(path))
    then
      is_counted[path] = true
      count = count + 1
    end
    if i % 500 == 0 then
      pause()
    end
  end
  return count
end

-- Reads the files that are new or have changed. side_root: this root holds only files for the view
-- of the project. Ends early when the search is stopped. Returns the list, its stamps and whether
-- nothing had to be read.
local function read_found_files(files, belongs_to_instrument, is_root, side_root)
  local list, new_stamps, nothing_new = {}, {}, true
  search.file_count = count_unknown(files, belongs_to_instrument)
  search.read_count = 0
  local next_save = r.time_precise() + LoopBrowser.save_every
  for i, file in ipairs(files) do
    if search.is_stopped then
      break
    end
    local path, stamp = file.path, file.stamp
    local folder = folder_of(path)
    local is_duplicate = new_stamps[path]
    if not belongs_to_instrument(folder) and not is_duplicate then
      new_stamps[path] = stamp
      local root = find_root(folder, is_root)
      local loop
      if is_known(file) then
        loop = loop_by_path[path]
      end
      if loop == nil then
        search.read_count = search.read_count + 1
        local size = tonumber((stamp:match("^%d+")))
        loop = LoopBrowser.examine(path, size, is_root[root] and root or folder)
        if loop then
          add_search_fields(loop)
        end
        nothing_new = false
        pause()
      elseif i % 200 == 0 then
        pause()
      end
      if loop then
        list[#list + 1] = loop
        loop.side = root == side_root or nil
      end
      local now = r.time_precise()
      if not nothing_new and now >= next_save then
        save_list(list, new_stamps)
        local saved = r.time_precise()
        next_save = saved + max(LoopBrowser.save_every, SAVE_PAUSE_FACTOR * (saved - now))
      end
    end
  end
  return list, new_stamps, nothing_new
end

-- After a search that was stopped: what was not looked at any more stays as it was, except in
-- folders that are no longer in the list. The next search reads only what is missing.
local function keep_unseen(list, new_stamps, is_root)
  local count = 0
  for path, loop in pairs(loop_by_path or {}) do
    local is_unseen = not new_stamps[path]
    if is_unseen and is_root[find_root(folder_of(path), is_root)] then
      new_stamps[path] = stamps[path]
      if loop then
        list[#list + 1] = loop
      end
    end
    count = count + 1
    if count % 500 == 0 then
      pause()
    end
  end
end

-- ---------------- The search ----------------

local function run_search(quick, side_folder, result_file)
  if quick and LoopBrowser.version == 0 then
    load_list()
    pause()
  end
  local roots = LoopBrowser.places()
  local side_root
  if side_folder and not is_inside_any(side_folder, roots) then
    side_root = side_folder
    roots[#roots + 1] = side_root
  end
  local is_root = {}
  for _, root in ipairs(roots) do
    is_root[root] = true
  end

  r.RecursiveCreateDirectory(DATA_FOLDER:sub(1, -2), 0)
  local found
  if Sounds.os == "win" then
    found = find_with_reaper(roots)
  else
    found = find_with_shell(roots, result_file)
  end
  if search.is_stopped then
    found = ""
  end
  found_count = 0
  local files, instrument_folders = parse_found(found, is_root)
  local belongs_to_instrument = instrument_test(instrument_folders, is_root)
  local list, new_stamps, nothing_new =
    read_found_files(files, belongs_to_instrument, is_root, side_root)
  if search.is_stopped then
    keep_unseen(list, new_stamps, is_root)
  end
  if not nothing_new or #list ~= #LoopBrowser.list or LoopBrowser.version == 0 then
    use_list(sort_in_steps(list), new_stamps)
    pause()
    save_list(LoopBrowser.list, stamps)
  end
end

-- Without its script file "find" ends as well.
local function remove_search_files()
  -- Windows removes no open file
  if search.open_file then
    search.open_file:close()
    search.open_file = nil
  end
  os.remove(search.result_file)
  os.remove(search.result_file .. ".list")
  os.remove(search.result_file .. ".sh")
end

-- Begins to search, LoopBrowser.step does the work. quick: show the list of the last time first.
-- side_folder: also look into this folder (the project), its files are only shown in its own view.
function LoopBrowser.scan(quick, side_folder)
  search_count = search_count + 1
  if search then
    remove_search_files()
  end
  found_count = 0
  local id = ("%d-%d"):format(floor(r.time_precise() * 1000) % 1000000000, search_count)
  local result_file = DATA_FOLDER .. "find-" .. id
  search = {
    result_file = result_file,
    coroutine = coroutine.create(function()
      run_search(quick, side_folder, result_file)
    end),
  }
end

-- How many files were found so far, nil when no search is going on.
function LoopBrowser.scanning()
  return search and found_count or nil
end

-- How far the search is: how many files were found so far; later how many of the new and changed
-- ones have been read, and how many there are. nil when no search is going on.
function LoopBrowser.progress()
  if not search then
    return nil
  elseif search.read_count and search.file_count > 0 then
    return search.read_count, search.file_count
  end
  return found_count
end

-- Stops the search: LoopBrowser.step ends it then, with what it has found.
function LoopBrowser.halt()
  if search then
    search.is_stopped = true
  end
end

-- The search goes on for so many seconds. false when there is nothing to do. When it fails,
-- LoopBrowser.fault says why.
function LoopBrowser.step(seconds)
  if not search then
    return false
  end
  -- quicker as long as there is nothing to see
  local factor = LoopBrowser.version == 0 and 2.5 or 1
  local deadline = r.time_precise() + seconds * factor
  local is_waiting
  repeat
    local ok, result = coroutine.resume(search.coroutine)
    if not ok then
      remove_search_files()
      search = nil
      LoopBrowser.fault = result
      return false
    end
    if coroutine.status(search.coroutine) == "dead" then
      search = nil
      return false
    end
    is_waiting = result == true
  until is_waiting or r.time_precise() >= deadline
  return true
end

r.atexit(function()
  if search then
    remove_search_files()
  end
end)

-- ---------------- What is shown ----------------

function LoopBrowser.type_of(loop)
  if loop.midi then
    return "MIDI Loop"
  end
  return loop.loop and "Audio Loop" or "One-Shot"
end

local TYPE_ORDER = { ["Audio Loop"] = 1, ["MIDI Loop"] = 2, ["One-Shot"] = 3 }

-- column of the table -> the value that it is sorted by
local SORT_VALUE = {
  tempo = function(loop)
    return loop.tempo
  end,
  beats = function(loop)
    return loop.loop and loop.beats or nil
  end,
  bars = function(loop)
    return loop.loop and loop.beats and loop.beats / (loop.num or 4) or nil
  end,
  -- by root, then major, minor, only the root
  key = function(loop)
    return loop.key and loop.key % 12 * 3 + loop.key // 12 or nil
  end,
  type = function(loop)
    return TYPE_ORDER[LoopBrowser.type_of(loop)]
  end,
  kind = function(loop)
    return loop.kind and LoopBrowser.kind[loop.kind]
  end,
}

local function reversed(list)
  local result = {}
  for i = #list, 1, -1 do
    result[#result + 1] = list[i]
  end
  return result
end

-- The list is sorted by name, and stays so within each value.
local function sort_by_value(list, value_of, descending)
  local groups, values, without_value = {}, {}, {}
  for _, loop in ipairs(list) do
    local value = value_of(loop)
    if value == nil then
      without_value[#without_value + 1] = loop
    else
      local group = groups[value]
      if not group then
        group = {}
        groups[value] = group
        values[#values + 1] = value
      end
      group[#group + 1] = loop
    end
  end
  table.sort(values, function(a, b)
    if descending then
      return a > b
    end
    return a < b
  end)
  local result = {}
  for _, value in ipairs(values) do
    table.move(groups[value], 1, #groups[value], #result + 1, result)
  end
  table.move(without_value, 1, #without_value, #result + 1, result)
  return result
end

-- All loops in the order of a column: "name" or a key of SORT_VALUE. Those without a value come
-- last, both ways up.
function LoopBrowser.order(column, descending)
  if column == "name" and not descending or column ~= "name" and not SORT_VALUE[column] then
    return LoopBrowser.list
  end
  local id = column .. tostring(descending)
  if not orders[id] then
    if column == "name" then
      orders[id] = reversed(LoopBrowser.list)
    else
      orders[id] = sort_by_value(LoopBrowser.list, SORT_VALUE[column], descending)
    end
  end
  return orders[id]
end

-- the loops of `list` in the order in which they stand in `ordered`
local function in_order_of(list, ordered)
  local is_wanted, result = {}, {}
  for _, loop in ipairs(list) do
    is_wanted[loop] = true
  end
  for _, loop in ipairs(ordered) do
    if is_wanted[loop] then
      result[#result + 1] = loop
    end
  end
  return result
end

local function favorites_first(list, favorites, descending)
  local first, last = {}, {}
  for _, loop in ipairs(list) do
    local part = favorites[loop.id] and first or last
    part[#part + 1] = loop
  end
  if descending then
    first, last = last, first
  end
  table.move(last, 1, #last, #first + 1, first)
  return first
end

-- The loops that the panel shows.
-- filter: {what = "loops" or "one-shots", type = "Audio Loop" ..., kind =, key =, near = true
--   (related keys too), low =, high = (tempo), fav = true, dir = only below this folder}
-- column: what it is sorted by, also "relevance" or "fav".
-- Returns them, and which kinds and types there are when only the other filters count.
function LoopBrowser.select(text, filter, column, descending)
  local is_column = column and column ~= "relevance" and column ~= "fav"
  local all = is_column and LoopBrowser.order(column, descending) or LoopBrowser.list
  local favorites, available, selected = Sounds.favorites(), {}, {}
  local folder = filter.dir and filter.dir .. "/"
  local folder_length = folder and #folder
  local low, high = filter.low, filter.high
  for _, loop in ipairs(all) do
    if
      (folder and loop.path:sub(1, folder_length) == folder or not folder and not loop.side)
      and (not filter.what or (filter.what == "loops") == loop.loop)
      and (not filter.fav or favorites[loop.id])
      and (not filter.key or Keys.fits(loop.key, filter.key, filter.near))
      and (not low or loop.tempo and loop.tempo >= low - 0.5 and loop.tempo < high + 0.5)
    then
      local type = LoopBrowser.type_of(loop)
      local kind_fits = not filter.kind or loop.kind == filter.kind
      local type_fits = not filter.type or type == filter.type
      if type_fits and loop.kind then
        available[loop.kind] = true
      end
      if kind_fits then
        available[type] = true
      end
      if kind_fits and type_fits then
        selected[#selected + 1] = loop
      end
    end
  end
  if text:find("%S") then
    selected = Sounds.search(selected, text)
    if is_column then
      selected = in_order_of(selected, all)
    end
  end
  if column == "fav" then
    selected = favorites_first(selected, favorites, descending)
  end
  return selected, available
end

-- Loops of the same name: id -> the folder that tells them apart. Other entries of the list are
-- left out.
function LoopBrowser.tell_apart(list)
  local first_with_name, folder_names = {}, {}
  local function name_folder(loop)
    if loop.by ~= "" then
      folder_names[loop.id] = loop.by
    end
  end
  for _, loop in ipairs(list) do
    if loop.au then
      local first = first_with_name[loop.name]
      if first then
        name_folder(first)
        name_folder(loop)
      else
        first_with_name[loop.name] = loop
      end
    end
  end
  return folder_names
end

-- "124", "~124" when it is a guess
function LoopBrowser.tempo_text(loop)
  if not loop.tempo then
    return ""
  end
  local tempo = round(loop.tempo * 10) / 10
  local text = (tempo % 1 == 0 and "%d" or "%.1f"):format(tempo)
  return loop.guess and "~" .. text or text
end

function LoopBrowser.bars_text(loop)
  if not loop.loop or not loop.beats then
    return ""
  end
  local bars = loop.beats / (loop.num or 4)
  if bars % 1 == 0 then
    return ("%d"):format(bars)
  end
  return (("%.2f"):format(bars):gsub("0$", ""))
end

-- ---------------- How a loop fits into the project ----------------

function LoopBrowser.project_key()
  local _, key = r.GetProjExtState(0, "ReaPertino", "key")
  return tonumber(key) or 0
end

local function is_project_playing()
  return r.GetPlayState() & PLAYING ~= 0
end

function LoopBrowser.playhead()
  if is_project_playing() then
    return r.GetPlayPosition()
  end
  return r.GetCursorPosition()
end

-- Where a loop goes: on the grid while the project plays with Snap on.
function LoopBrowser.here()
  local position = LoopBrowser.playhead()
  if is_project_playing() and is_action_on(ACTION_SNAP) then
    return max(0, r.SnapToGrid(0, position))
  end
  return position
end

function LoopBrowser.project_tempo(time)
  return 60 * (beat_at(time + 0.001) - beat_at(time)) / 0.001
end

-- The seconds of the file that the beats fill. Cut to whole bars: the file itself says it best, its
-- tempo is often a rounded number.
function LoopBrowser.filled_length(loop, file_length)
  local by_tempo = loop.beats * 60 / loop.tempo
  local difference = file_length - by_tempo
  -- MP3 adds silence
  if loop.path:lower():match("%.mp3$") and difference > 0 and difference < 0.12 then
    return by_tempo
  end
  if abs(difference) <= max(0.002, by_tempo * 0.006) then
    return file_length
  end
  return by_tempo
end

local function semitones_to_project(loop)
  local has_pitch = loop.kind ~= "drums" and loop.kind ~= "perc"
  if LoopBrowser.opt.key and has_pitch then
    return LoopBrowser.shift(loop.key, LoopBrowser.project_key())
  end
  return 0
end

-- For a loop that begins at this time: its speed, how many seconds of the project it takes, and by
-- how many semitones it is moved. file_length: seconds, when REAPER has read the file.
function LoopBrowser.fit(loop, time, file_length)
  file_length = file_length or loop.len
  local semitones = semitones_to_project(loop)
  if not loop.midi and not loop.loop then
    return 1, file_length, semitones
  end
  local length_in_project = time_of_beat(beat_at(time) + loop.beats) - time
  -- notes follow the project by themselves
  if loop.midi then
    return 1, length_in_project, semitones
  end
  local length = LoopBrowser.filled_length(loop, file_length)
  if not LoopBrowser.opt.tempo then
    return 1, length, semitones
  end
  return length / length_in_project, length_in_project, semitones
end

-- ---------------- The other parts ----------------
-- They add their functions to LoopBrowser.

for _, part in ipairs({ "preview", "place", "export" }) do
  local add_functions = assert(loadfile(HERE .. "reapertino_loop_" .. part .. ".lua"))
  add_functions(LoopBrowser, Sounds)
end

return LoopBrowser
