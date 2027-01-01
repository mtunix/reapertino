-- Live Loops: the cells of the project. Each track keeps its own ones as a text (P_EXT), so undo,
-- saving, copies of the track and projects without ReaPertino take care of themselves.
-- Says how a loop, a file or a region becomes a cell. Part of reapertino_live_engine.lua.
--
-- A cell has these fields:
--   name       as it is shown
--   path       the sound file
--   start      where in the file it begins, in seconds
--   sound      how many seconds of the file are heard, behind them the round is silent
--   length     how many seconds of the file a round stands for: it follows the tempo of the project.
--              0: it does not follow, then
--   speed      is how fast the file plays
--   beats      quarter notes in a round
--   semitones  how much higher
--   gain       1 is as loud as the file
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
local Grid = { SCENES = 8 }
local floor, max, min, abs = math.floor, math.max, math.min, math.abs
local NEARLY = 0.001 -- seconds

-- Projects depend on this name and on the text behind it, see write_text
local KEY = "P_EXT:reapertino_live"
local FIRST_LINE = "1" -- the version of the text

local loop_browser -- loaded when it is needed first
-- with the switches Use Project Tempo and Use Project Key as they are in the Loop Browser
local function loops()
  loop_browser = loop_browser or dofile(HERE .. "reapertino_loop_browser.lua")
  loop_browser.opt.tempo = r.GetExtState("ReaPertino", "library_loops_tempo") ~= "0"
  loop_browser.opt.key = r.GetExtState("ReaPertino", "library_loops_key") == "1"
  return loop_browser
end
Grid.loops = loops

-- ---------------- Text and cells ----------------

local NUMBERS = { "start", "sound", "length", "speed", "beats", "semitones", "gain" }

local function escaped(text)
  return (
    text:gsub("[%%\t\r\n\"'`;]", function(sign)
      return ("%%%02X"):format(sign:byte())
    end)
  )
end

local function plain(text)
  return (text:gsub("%%(%x%x)", function(code)
    return string.char(tonumber(code, 16))
  end))
end

local function project_folder()
  local _, project_file = r.EnumProjects(-1)
  local folder = project_file:gsub("\\", "/"):match("^(.*)/")
  return folder and folder .. "/"
end

-- One line for each cell: scene, the numbers, name, path, and the path seen from the project when
-- the file lies in its folder. That one is for a project that was moved together with its sounds
local function write_text(cells)
  local lines, folder = { FIRST_LINE }, project_folder()
  for scene = 1, Grid.SCENES do
    local cell = cells[scene]
    if cell then
      local parts = { tostring(scene) }
      for _, name in ipairs(NUMBERS) do
        parts[#parts + 1] = ("%.10g"):format(cell[name])
      end
      parts[#parts + 1] = escaped(cell.name)
      parts[#parts + 1] = escaped(cell.path)
      if folder and cell.path:sub(1, #folder) == folder then
        parts[#parts + 1] = escaped(cell.path:sub(#folder + 1))
      end
      lines[#lines + 1] = table.concat(parts, "\t")
    end
  end
  return #lines > 1 and table.concat(lines, "\n") or ""
end

local function read_text(text)
  local cells = {}
  if text:match("^[^\n]*") ~= FIRST_LINE then
    return cells
  end
  for line in text:gmatch("\n([^\n]+)") do
    local parts = {}
    for part in (line .. "\t"):gmatch("([^\t]*)\t") do
      parts[#parts + 1] = part
    end
    local scene, cell = tonumber(parts[1]), {}
    for i, name in ipairs(NUMBERS) do
      cell[name] = tonumber(parts[1 + i])
    end
    local first_text = #NUMBERS + 2
    local name, path, path_in_project =
      parts[first_text], parts[first_text + 1], parts[first_text + 2]
    if scene and path and cell.gain and cell.beats > 0 then
      cell.name, cell.path = plain(name), plain(path)
      local folder = project_folder()
      if path_in_project and folder and not r.file_exists(cell.path) then
        cell.path = folder .. plain(path_in_project)
      end
      cells[scene] = cell
    end
  end
  return cells
end

local known = {} -- text -> cells
local known_folder

-- The cells of a track: scene -> cell. Only for reading
function Grid.cells(track)
  local _, text = r.GetSetMediaTrackInfo_String(track, KEY, "", false)
  if text == "" then
    return {}
  end
  local folder = project_folder()
  if folder ~= known_folder then
    known, known_folder = {}, folder
  end
  known[text] = known[text] or read_text(text)
  return known[text]
end

-- Puts a cell into the grid, nil empties the place. The caller makes the undo step.
function Grid.set(track, scene, cell)
  local cells = {}
  for i, other in pairs(Grid.cells(track)) do
    cells[i] = other
  end
  cells[scene] = cell
  r.GetSetMediaTrackInfo_String(track, KEY, write_text(cells), true)
end

function Grid.is_empty(track)
  return next(Grid.cells(track)) == nil
end

-- ---------------- Which tracks ----------------

-- Why this track can have no cells, or nil
function Grid.why_not(track)
  if r.GetMediaTrackInfo_Value(track, "I_FREEZECOUNT") > 0 then
    return "This track is frozen. Unfreeze it first."
  end
  if r.TrackFX_GetInstrument(track) >= 0 then
    return "This track has an instrument. Cells play audio, they need an audio track."
  end
end

-- ---------------- New cells ----------------

local function project_place()
  if r.GetPlayState() & 1 == 1 then
    return r.GetPlayPosition()
  end
  return r.GetCursorPosition()
end

local function beats_between(first_time, last_time)
  return r.TimeMap2_timeToQN(0, last_time) - r.TimeMap2_timeToQN(0, first_time)
end

-- So many beats as whole bars, at least one
local function whole_bars(beats, time)
  local _, first, last = r.TimeMap_QNToMeasures(0, r.TimeMap2_timeToQN(0, time) + 0.001)
  local bar = last - first
  return max(1, math.ceil(beats / bar - 0.01)) * bar
end

-- An entry of the Loop Browser (its fields: reapertino_loop_browser.lua) as a cell. nil and why.
function Grid.from_loop(loop)
  if loop.midi then
    return nil, "This is a MIDI loop. Cells play audio."
  end
  local browser = loops()
  local source = r.file_exists(loop.path) and r.PCM_Source_CreateFromFileEx(loop.path, true)
  local seconds = source and r.GetMediaSourceLength(source) or 0
  if source then
    r.PCM_Source_Destroy(source)
  end
  if seconds <= 0 then
    return nil, "REAPER cannot read this file: " .. loop.path:match("[^/\\]+$")
  end
  local path, why = browser.file_for_project(loop.path)
  if not path then
    return nil, why
  end
  local time = project_place()
  local _, _, semitones = browser.fit(loop, time, seconds)
  local cell = {
    name = loop.name,
    path = path,
    start = 0,
    sound = seconds,
    length = 0,
    speed = 1,
    semitones = semitones,
    gain = 1,
  }
  if loop.loop and browser.opt.tempo then
    cell.beats = loop.beats
    cell.length = browser.filled_length(loop, seconds)
    cell.sound = math.min(seconds, cell.length)
  else
    cell.beats = whole_bars(beats_between(time, time + seconds), time)
  end
  return cell
end

-- A sound file as a cell, or nil and why
function Grid.from_file(path)
  path = path:gsub("\\", "/")
  local file = io.open(path, "rb")
  local size = file and file:seek("end")
  if file then
    file:close()
  end
  local loop = size and loops().examine(path, size, path:match("^(.*)/") or "")
  if not loop then
    return nil, "This is no sound file: " .. path:match("[^/]*$")
  end
  return Grid.from_loop(loop)
end

-- The part of a file that a region plays: path, start, length in the file, speed. nil when it is not a
-- plain part of a sound file, and why when there is a better word than "changed"
local function played_part(item, take)
  local source = r.GetMediaItemTake_Source(take)
  local offset, round, is_reversed = 0, r.GetMediaSourceLength(source), false
  local is_section, section_start, section_length, reversed = r.PCM_Source_GetSectionInfo(source)
  if is_section then
    offset, round, is_reversed = section_start, section_length, reversed
    source = r.GetMediaSourceParent(source) or source
  end
  local path = r.GetMediaSourceFileName(source)
  if is_reversed or path == "" then
    return nil
  end
  local speed = r.GetMediaItemTakeInfo_Value(take, "D_PLAYRATE")
  local start = r.GetMediaItemTakeInfo_Value(take, "D_STARTOFFS")
  local seconds = r.GetMediaItemInfo_Value(item, "D_LENGTH") * speed
  if r.GetMediaItemInfo_Value(item, "B_LOOPSRC") == 1 and round > 0 then
    -- it begins anew behind the end of the file. A cell cannot do that inside of its round
    start = start % round
    if round - start < NEARLY then
      start = 0
    end
    if start > NEARLY and start + seconds > round + NEARLY then
      return nil, "This region begins in the middle of its loop. Bounce it in place first."
    end
    -- a region that repeats its file: one round of it
    seconds = min(seconds, round)
  end
  return path, start + offset, seconds, speed
end

-- An audio region as a cell, or nil and why. It plays as it does now, and follows the tempo from
-- then on. Its fades stay behind
function Grid.from_region(item)
  local take = r.GetActiveTake(item)
  if not take or r.TakeIsMIDI(take) then
    return nil, "This is no audio region. Bounce it in place first."
  end
  local is_changed = r.TakeFX_GetCount(take) > 0
    or r.GetTakeNumStretchMarkers(take) > 0
    or r.CountTakeEnvelopes(take) > 0
    or r.GetMediaItemTakeInfo_Value(take, "I_CHANMODE") ~= 0
    or r.GetMediaItemTakeInfo_Value(take, "D_PAN") ~= 0
  local path, start, seconds, speed
  if not is_changed then
    path, start, seconds, speed = played_part(item, take)
  end
  if not path then
    local why = start
    return nil,
      why
        or "This region has Flex, plug-ins, envelopes, a pan or is reversed. Bounce it in place first."
  end
  local position = r.GetMediaItemInfo_Value(item, "D_POSITION")
  local beats = beats_between(position, position + seconds / speed)
  -- a round is whole beats long
  local round = max(1, floor(beats + 0.5))
  if abs(beats - round) > 0.05 then
    round = math.ceil(beats)
  end
  local semitones = r.GetMediaItemTakeInfo_Value(take, "D_PITCH")
  if r.GetMediaItemTakeInfo_Value(take, "B_PPITCH") == 0 then
    semitones = semitones + 12 * math.log(speed, 2)
  end
  local volume = abs(r.GetMediaItemTakeInfo_Value(take, "D_VOL"))
  return {
    name = r.GetTakeName(take):gsub("%.%w+$", ""),
    path = path:gsub("\\", "/"),
    start = start,
    sound = seconds,
    length = seconds * round / beats,
    speed = 1,
    beats = round,
    semitones = semitones,
    gain = volume * r.GetMediaItemInfo_Value(item, "D_VOL"),
  }
end

return Grid
