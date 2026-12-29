-- Writes the files of the user (folders, favourites, patterns, settings), each one whole or not at
-- all: a crash or a full disk never leaves half of one.
--
-- The new text goes into a file of its own first, which then takes the place of the old one. On
-- Linux and macOS that is one step. On Windows os.rename refuses when there is a file already, so
-- the old one is put aside, and comes back when the new one cannot take its place.
local r = reaper

local Files = {}

local IS_WINDOWS = (os.getenv("REAPERTINO_OS") or r.GetOS()):lower():find("^win") ~= nil

-- a new file until it takes the place of the old one, and an old one that is put aside
local NEW_ENDING, OLD_ENDING = ".tmp", ".before"

local function exists(path)
  local NO_SUCH_FILE = 2
  local file, _, code = io.open(path, "rb")
  if file then
    file:close()
    return true
  end
  -- a file that cannot be read is there
  return code ~= NO_SUCH_FILE
end

-- The finished file new_path takes the place of path. Returns true, or false and why.
function Files.replace(new_path, path)
  local ok, why = os.rename(new_path, path)
  if ok then
    return true
  elseif not IS_WINDOWS or not exists(path) then
    return false, why
  end

  local old_path = path .. OLD_ENDING
  os.remove(old_path)
  -- fails when another program has the file open, or it is write-protected
  if not os.rename(path, old_path) then
    return false, "the old file cannot be replaced"
  end
  if os.rename(new_path, path) then
    os.remove(old_path)
    return true
  end
  os.rename(old_path, path)
  return false, "the old file cannot be replaced"
end

-- Returns true, or false and why.
function Files.write(path, text)
  local new_path = path .. NEW_ENDING
  local file, why = io.open(new_path, "wb")
  if not file then
    return false, why
  end
  local is_written = file:write(text)
  -- closed in any case: Windows removes no open file
  local is_closed = file:close()
  if not is_written or not is_closed then
    os.remove(new_path)
    return false, "the disk may be full"
  end
  local ok
  ok, why = Files.replace(new_path, path)
  if not ok then
    os.remove(new_path)
  end
  return ok, why
end

local mended = {} -- path -> true

-- Call this before a file is read; it works once for each path in each script. When REAPER was
-- ended on Windows in the moment between the two steps, the old file still lies aside.
function Files.mend(path)
  if not IS_WINDOWS or mended[path] then
    return
  end
  mended[path] = true
  if not exists(path) then
    os.rename(path .. OLD_ENDING, path)
  end
end

-- Returns what os.remove returns.
function Files.remove(path)
  os.remove(path .. OLD_ENDING)
  return os.remove(path)
end

return Files
