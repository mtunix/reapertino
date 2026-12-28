-- Writes the files of the user (folders, favourites, patterns, settings), each one whole or not at all: a crash or a full disk never leaves half of one.
-- The new text goes into a file of its own first, which then takes the place of the old one. On Linux and macOS that is one step. On Windows os.rename refuses when
-- there is a file already, so the old one is put aside, and comes back when the new one cannot take its place.
local r = reaper
local W = {}
local ASIDE = ".before"
local WINDOWS = (os.getenv("REAPERTINO_OS") or r.GetOS()):lower():find("^win") ~= nil
local function there(p) local f, _, code = io.open(p, "rb"); if f then f:close() end return f ~= nil or code ~= 2 end          -- 2: there is no such file. One that cannot be read is there
-- the finished file "new" takes the place of "path". true, or false and why
function W.replace(new, path)
  local ok, why = os.rename(new, path); if ok then return true end
  if not WINDOWS or not there(path) then return false, why end
  local old = path .. ASIDE; os.remove(old)
  if not os.rename(path, old) then return false, "the old file cannot be replaced" end          -- another program has it open, or it is write-protected
  if os.rename(new, path) then os.remove(old) return true end
  os.rename(old, path); return false, "the old file cannot be replaced"
end
function W.write(path, s)                       -- true, or false and why
  local new = path .. ".tmp"; local f, why = io.open(new, "wb"); if not f then return false, why end
  local ok, ended = f:write(s), f:close()       -- closed in any case, Windows removes no open file
  if not ok or not ended then os.remove(new) return false, "the disk may be full" end
  ok, why = W.replace(new, path); if not ok then os.remove(new) end
  return ok, why
end
-- before a file is read, once in each script: REAPER was ended in the moment between the two steps on Windows, the old file still lies aside
local seen = {}
function W.mend(path) if WINDOWS and not seen[path] then seen[path] = true; if not there(path) then os.rename(path .. ASIDE, path) end end end
function W.remove(path) os.remove(path .. ASIDE); return os.remove(path) end
return W
