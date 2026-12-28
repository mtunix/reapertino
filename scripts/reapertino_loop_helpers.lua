-- Small helpers of the loop browser: names out of paths, texts, files, time in beats. Used
-- by the other reapertino_loop_*.lua files. Paths have / between their parts, also on Windows.
local r = reaper
local Helpers = {}

function Helpers.round(value)
  return math.floor(value + 0.5)
end

-- ---------------- Paths and texts ----------------

function Helpers.base_name(path)
  return path:match("[^/]+$") or path
end

function Helpers.folder_of(path)
  return path:match("^(.*)/") or ""
end

-- Text that gfx can draw: it wants proper UTF-8.
function Helpers.valid_utf8(text)
  if utf8.len(text) then
    return text
  end
  return (text:gsub("[\x80-\xFF]", "?"))
end

-- One line without double spaces.
function Helpers.tidy(text)
  return (text:gsub("%c", " "):gsub("%s+", " "):gsub("^ ", ""):gsub(" $", ""))
end

function Helpers.shell_quote(text)
  return "'" .. text:gsub("'", "'\\''") .. "'"
end

-- ---------------- Files ----------------

function Helpers.read_file(path)
  local file = io.open(path, "rb")
  if not file then
    return nil
  end
  local content = file:read("a")
  file:close()
  return content
end

function Helpers.write_file(path, content)
  local file = io.open(path, "wb")
  if not file then
    return false
  end
  local ok = file:write(content) and file:close()
  return ok and true or false
end

-- ---------------- The project ----------------

-- Beats (quarter notes) from the start of the project, following its tempo changes.
function Helpers.beat_at(time)
  return r.TimeMap2_timeToQN(0, time)
end

function Helpers.time_of_beat(beat)
  return r.TimeMap2_QNToTime(0, beat)
end

function Helpers.is_action_on(action)
  return r.GetToggleCommandState(action) == 1
end

-- Goes on with REAPER's waveform of a source for so many seconds. true when it is finished. It has
-- to be begun with PCM_Source_BuildPeaks(source, 0).
function Helpers.build_peaks(source, seconds)
  local RUN, FINISH = 1, 2
  local deadline = r.time_precise() + seconds
  while r.PCM_Source_BuildPeaks(source, RUN) > 0 do
    if r.time_precise() > deadline then
      return false
    end
  end
  r.PCM_Source_BuildPeaks(source, FINISH)
  return true
end

return Helpers
