-- A loop becomes a region of the project. A part of reapertino_loop_browser.lua, which loads it and
-- hands over its table. The caller makes the undo step.
local LoopBrowser, Sounds = ...
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
local Helpers = dofile(HERE .. "reapertino_loop_helpers.lua")
local base_name, is_action_on = Helpers.base_name, Helpers.is_action_on
local floor, max, abs = math.floor, math.max, math.abs

-- "Options: Toggle locking"
local ACTION_LOCKING = 1135
local LOCK_REGIONS = 2 -- a bit of REAPER's setting "projsellock"
-- "Options: When importing, copy imported media to project media directory"
local ACTION_COPY_IMPORTED_MEDIA = 40263
-- "Options: Trim content behind media items when editing"
local ACTION_TRIM_BEHIND = 41117

local STACK_START, STACK_CLOSED = 1, 2 -- I_FOLDERDEPTH, I_FOLDERCOMPACT
local FREE_MODE_FIXED_LANES = 2 -- I_FREEMODE
-- C_BEATATTACHMODE
local TIMEBASE_BEATS, TIMEBASE_BEATS_POSITION_ONLY = 1, 2
-- I_RECINPUT: all MIDI inputs, all channels
local ALL_MIDI_INPUTS = 4096 | 63 << 5
-- "no pre-echo reduction": the only way of stretching that is not up to 20 ms late when the tempo
-- of the project changes inside the region
local STRETCH_NO_PRE_ECHO_REDUCTION = 5
-- as the new tracks of the control bar
local AUDIO_TRACK_COLOR = r.ColorToNative(52, 120, 212)
local MIDI_TRACK_COLOR = r.ColorToNative(58, 166, 85)

local COPY_BLOCK = 1 << 20

local function track_value(track, name)
  return r.GetMediaTrackInfo_Value(track, name)
end

local function item_value(item, name)
  return r.GetMediaItemInfo_Value(item, name)
end

-- ---------------- Which track ----------------

-- The lock of a track is a line in its state, in front of everything that belongs to its regions
-- and plug-ins.
local function is_locked(track)
  local _, state = r.GetTrackStateChunk(track, "", false)
  local head = state:match("^(.-)\n<") or state
  return head:find("\nLOCK 1") ~= nil
end

-- "audio" or "midi", what its first region is. nil: it has none.
local function content_of(track)
  for i = 0, r.CountTrackMediaItems(track) - 1 do
    local take = r.GetActiveTake(r.GetTrackMediaItem(track, i))
    if take then
      return r.TakeIsMIDI(take) and "midi" or "audio"
    end
  end
end

local function are_regions_locked()
  if not is_action_on(ACTION_LOCKING) or not r.SNM_GetIntConfigVar then
    return false
  end
  return r.SNM_GetIntConfigVar("projsellock", 0) & LOCK_REGIONS ~= 0
end

-- Why this loop cannot go onto this track, or nil.
function LoopBrowser.why_not(track, loop)
  if track == r.GetMasterTrack(0) then
    return "The stereo output holds no regions."
  end
  if track_value(track, "I_FREEZECOUNT") > 0 then
    return "This track is frozen. Unfreeze it first."
  end
  if are_regions_locked() then
    return "Regions are locked in REAPER. Unlock them first."
  end
  local ok, locked = pcall(is_locked, track)
  if ok and locked then
    return "This track is locked. Unlock it first."
  end
  local plays_midi = Sounds.place(track) >= 0
  if loop.midi then
    local sends_midi = track_value(track, "I_MIDIHWOUT") >= 0
    if not plays_midi and not sends_midi and content_of(track) ~= "midi" then
      return "This is a MIDI loop. It needs a track with an instrument."
    end
  elseif plays_midi or content_of(track) == "midi" then
    return "This is an audio loop. It needs an audio track."
  end
end

-- A double click takes the selected track when it is right for the loop: not the head of a stack,
-- nothing that says no. nil: a new track is needed.
function LoopBrowser.track_for(loop)
  local track = r.GetLastTouchedTrack()
  if not (track and r.IsTrackSelected(track)) then
    track = r.GetSelectedTrack(0, 0)
  end
  if not track or track == r.GetMasterTrack(0) then
    return nil
  end
  if track_value(track, "I_FOLDERDEPTH") == STACK_START or LoopBrowser.why_not(track, loop) then
    return nil
  end
  return track
end

-- Does the loop lie on this track at this position already?
function LoopBrowser.is_there(track, loop, position)
  for i = 0, r.CountTrackMediaItems(track) - 1 do
    local item = r.GetTrackMediaItem(track, i)
    local take = r.GetActiveTake(item)
    local is_near = abs(item_value(item, "D_POSITION") - position) < 1e-4
    local is_active = item_value(item, "C_LANEPLAYS") >= 0 -- the track alternative
    if take and is_near and is_active and r.GetTakeName(take) == loop.name then
      return true
    end
  end
  return false
end

-- Where a new track goes, by the rule of all new tracks (L.add_track in reapertino_core.lua): below
-- the selected one, below all of a closed stack; below the last track of an open stack it is the
-- last one now. Returns the place and the track that hands the end of the stack on.
function LoopBrowser.behind()
  local track = r.GetSelectedTrack(0, r.CountSelectedTracks(0) - 1)
  if not track then
    return r.CountTracks(0)
  end
  local place = floor(track_value(track, "IP_TRACKNUMBER"))
  local depth = track_value(track, "I_FOLDERDEPTH")
  if depth == STACK_START and track_value(track, "I_FOLDERCOMPACT") == STACK_CLOSED then
    while depth > 0 and place < r.CountTracks(0) do
      depth = depth + track_value(r.GetTrack(0, place), "I_FOLDERDEPTH")
      place = place + 1
    end
    return place
  end
  return place, depth < 0 and track or nil
end

local function add_named_track(loop, place, last_of_stack)
  place = place or r.CountTracks(0)
  r.InsertTrackAtIndex(place, true)
  local track = r.GetTrack(0, place)
  r.GetSetMediaTrackInfo_String(track, "P_NAME", loop.name, true)
  if last_of_stack then
    local depth = track_value(last_of_stack, "I_FOLDERDEPTH")
    r.SetMediaTrackInfo_Value(track, "I_FOLDERDEPTH", depth)
    r.SetMediaTrackInfo_Value(last_of_stack, "I_FOLDERDEPTH", 0)
  end
  r.SetTrackColor(track, loop.midi and MIDI_TRACK_COLOR or AUDIO_TRACK_COLOR)
  r.SetMediaTrackInfo_Value(track, "I_RECMON", loop.midi and 1 or 0)
  if loop.midi then
    r.SetMediaTrackInfo_Value(track, "I_RECINPUT", ALL_MIDI_INPUTS)
  end
  r.SetOnlyTrackSelected(track)
  return track
end

LoopBrowser.add_track = add_named_track -- for Live Loops

-- ---------------- The file for the project ----------------

local function has_same_content(file1, file2)
  if file1:seek("end") ~= file2:seek("end") then
    return false
  end
  file1:seek("set")
  file2:seek("set")
  while true do
    local block1, block2 = file1:read(COPY_BLOCK), file2:read(COPY_BLOCK)
    if block1 ~= block2 then
      return false
    end
    if not block1 then
      return true
    end
  end
end

local function is_same_file(path1, path2)
  local file1, file2 = io.open(path1, "rb"), io.open(path2, "rb")
  local same = file1 and file2 and has_same_content(file1, file2) or false
  if file1 then
    file1:close()
  end
  if file2 then
    file2:close()
  end
  return same
end

-- false when it did not work, then nothing is left of the copy.
local function copy_file(from, to)
  local source, target = io.open(from, "rb"), io.open(to, "wb")
  local ok = source and target
  while ok do
    local block = source:read(COPY_BLOCK)
    if not block then
      break
    end
    ok = target:write(block)
  end
  if source then
    source:close()
  end
  if target then
    ok = target:close() and ok
  end
  if not ok then
    os.remove(to)
    return false
  end
  return true
end

-- The path that the region gets: a copy beside the project when REAPER is set so and the project has
-- a folder. nil and why when it cannot be copied.
local function file_for_project(path)
  local folder = Sounds.slash(r.GetProjectPath())
  local is_there_already = path:sub(1, #folder + 1) == folder .. "/"
  local wants_copy = is_action_on(ACTION_COPY_IMPORTED_MEDIA)
  if not wants_copy or is_there_already or not LoopBrowser.project_folder() then
    return path
  end
  local name, extension = base_name(path):match("^(.*)(%.%w+)$")
  r.RecursiveCreateDirectory(folder, 0)
  for i = 1, 999 do
    local number = i > 1 and " " .. i or ""
    local copy = folder .. "/" .. name .. number .. extension
    if is_same_file(path, copy) then
      return copy
    end
    if not r.file_exists(copy) then
      if copy_file(path, copy) then
        return copy
      end
      return nil, "The loop cannot be copied into the folder of the project: " .. folder
    end
  end
  return path
end
LoopBrowser.file_for_project = file_for_project -- for the cells of Live Loops

-- ---------------- The region ----------------

-- On a track with fixed lanes the first one that plays, else nil.
local function playing_lane(track)
  if track_value(track, "I_FREEMODE") ~= FREE_MODE_FIXED_LANES then
    return nil
  end
  for lane = 0, floor(track_value(track, "I_NUMFIXEDLANES")) - 1 do
    if track_value(track, "C_LANEPLAYS:" .. lane) > 0 then
      return lane
    end
  end
end

-- REAPER's "Trim content behind media items": what lies under the new region goes away.
local function trim_behind(track, new_item, range_start, range_end)
  local NEARLY = 1e-6
  local lane = item_value(new_item, "I_FIXEDLANE")
  local others = {}
  for i = 0, r.CountTrackMediaItems(track) - 1 do
    local item = r.GetTrackMediaItem(track, i)
    local locked = floor(item_value(item, "C_LOCK")) & 1 ~= 0
    if item ~= new_item and not locked and item_value(item, "I_FIXEDLANE") == lane then
      others[#others + 1] = item
    end
  end
  for _, item in ipairs(others) do
    local item_start = item_value(item, "D_POSITION")
    local item_end = item_start + item_value(item, "D_LENGTH")
    if item_end > range_start + 1e-9 and item_start < range_end - 1e-9 then
      if item_end > range_end + NEARLY then
        r.SplitMediaItem(item, range_end)
      end
      if item_start < range_start - NEARLY then
        item = r.SplitMediaItem(item, range_start)
      end
      if item then
        r.DeleteTrackMediaItem(track, item)
      end
    end
  end
end

local function add_region(track, loop, source, source_length, position)
  local rate, length, semitones = LoopBrowser.fit(loop, position, source_length)
  local follows_tempo = loop.midi or loop.loop and LoopBrowser.opt.tempo
  local item = r.AddMediaItemToTrack(track)
  local take = r.AddTakeToMediaItem(item)
  r.SetMediaItemTake_Source(take, source)
  local lane = playing_lane(track)
  if lane then
    r.SetMediaItemInfo_Value(item, "I_FIXEDLANE", lane)
  end
  -- a loop follows the tempo of the project from now on, a one-shot and a loop in its own tempo
  -- only keep their place in the bar
  local timebase = follows_tempo and TIMEBASE_BEATS or TIMEBASE_BEATS_POSITION_ONLY
  r.SetMediaItemInfo_Value(item, "C_BEATATTACHMODE", timebase)
  r.SetMediaItemInfo_Value(item, "D_FADEINLEN", 0)
  r.SetMediaItemInfo_Value(item, "D_FADEOUTLEN", 0)
  r.SetMediaItemInfo_Value(item, "B_LOOPSRC", 0)
  r.SetMediaItemInfo_Value(item, "D_POSITION", position)
  r.SetMediaItemInfo_Value(item, "D_LENGTH", length)
  r.GetSetMediaItemTakeInfo_String(take, "P_NAME", loop.name, true)
  r.SetMediaItemTakeInfo_Value(take, "B_PPITCH", 1)
  r.SetMediaItemTakeInfo_Value(take, "D_PLAYRATE", rate)
  if semitones ~= 0 then
    r.SetMediaItemTakeInfo_Value(take, "D_PITCH", semitones)
  end
  -- REAPER stretches it anew between the changes of the tempo inside the region
  if follows_tempo and not loop.midi then
    r.SetMediaItemInfo_Value(item, "C_AUTOSTRETCH", 1)
    r.SetMediaItemTakeInfo_Value(take, "I_STRETCHFLAGS", STRETCH_NO_PRE_ECHO_REDUCTION)
  end
  if is_action_on(ACTION_TRIM_BEHIND) then
    trim_behind(track, item, position, position + length)
  end
  return item
end

-- The loop as a region at this time (seconds). track nil: on a new track at new_track_place (nil: at
-- the end); last_of_stack: see LoopBrowser.behind. Returns the region, the track and whether it is
-- new, or nil and why.
function LoopBrowser.place(loop, track, position, new_track_place, last_of_stack)
  local why = track and LoopBrowser.why_not(track, loop)
  if why then
    return nil, why
  end
  if not r.file_exists(loop.path) then
    return nil, "This file is gone: " .. base_name(loop.path)
  end
  -- MIDI: the notes themselves come into the project. A region that points to the file would change
  -- the user's file when it is edited
  local path = loop.path
  if not loop.midi then
    path, why = file_for_project(path)
    if not path then
      return nil, why
    end
  end
  local source = r.PCM_Source_CreateFromFileEx(path, false)
  local source_length = source and r.GetMediaSourceLength(source) or 0
  if source_length <= 0 then
    if source then
      r.PCM_Source_Destroy(source)
    end
    return nil, "REAPER cannot read this file: " .. base_name(loop.path)
  end

  local is_new_track = not track
  if is_new_track then
    track = add_named_track(loop, new_track_place, last_of_stack)
  end
  local item = add_region(track, loop, source, source_length, max(0, position))
  r.SelectAllMediaItems(0, false)
  r.SetMediaItemSelected(item, true)
  r.UpdateItemInProject(item)
  if not loop.midi then
    local is_unfinished = r.PCM_Source_BuildPeaks(source, 0) ~= 0
    LoopBrowser.peaks = { source = source, item = item, is_unfinished = is_unfinished }
  end
  return item, track, is_new_track
end

-- Goes on with the waveform of the region that was placed last. true when it is ready.
function LoopBrowser.finish_peaks(seconds)
  local peaks = LoopBrowser.peaks
  if not peaks then
    return false
  end
  if not r.ValidatePtr2(0, peaks.item, "MediaItem*") then
    LoopBrowser.peaks = nil
    return false
  end
  if peaks.is_unfinished and not Helpers.build_peaks(peaks.source, seconds) then
    return false
  end
  LoopBrowser.peaks = nil
  r.UpdateArrange()
  return true
end
