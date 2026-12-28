-- ReaPertino Setup: opens the window that installs, changes or removes ReaPertino, and closes REAPER for it.
-- ReaPack brings this script together with the setup program for the system (ci/reapack.py). The
-- files stand side by side.
local TITLE = "ReaPertino Setup"
local HELP = "https://mtunix.github.io/reapertino/#install"
local windows, mac =
  reaper.GetOS():match("^Win"), reaper.GetOS():match("^OSX") or reaper.GetOS():match("^mac")
local here = ({ reaper.get_action_context() })[2]:match("^(.*)[/\\]")
local resource = reaper.GetResourcePath()
local ready = resource .. (windows and "\\" or "/") .. "reapertino-setup-ready.txt"

local function exists(p)
  local f = io.open(p, "rb")
  if f then
    f:close()
    return true
  end
end
local function quote(s)
  return windows and '"' .. s:gsub("\\+$", "") .. '"' or "'" .. s:gsub("'", "'\\''") .. "'"
end
local function sorry(why)
  reaper.ShowMessageBox(why .. "\n\nYou can also download the setup from\n" .. HELP, TITLE, 0)
end

local function open_setup()
  local program = here
    .. (
      windows and "\\ReaPertino Setup.exe"
      or mac and "/ReaPertino Setup.zip"
      or "/ReaPertino Setup"
    )
  if not exists(program) then
    return false,
      "The setup program is missing beside this script. In ReaPack, right-click the package ReaPertino and choose Reinstall."
  end
  local words = " --resource "
    .. quote(resource)
    .. " --reaper "
    .. quote(reaper.GetExePath())
    .. " --ready "
    .. quote(ready)
  if windows then
    return reaper.ExecProcess(quote(program) .. words, -1) ~= nil or true
  end
  if mac then
    local folder = (os.getenv("TMPDIR") or "/tmp"):gsub("/$", "") .. "/reapertino-setup"
    local app = quote(folder .. "/ReaPertino Setup.app")
    return os.execute(
      "rm -rf "
        .. app
        .. " && mkdir -p "
        .. quote(folder)
        .. " && /usr/bin/ditto -x -k "
        .. quote(program)
        .. " "
        .. quote(folder)
        .. " && /usr/bin/open -n "
        .. app
        .. " --args"
        .. words
    )
  end
  return os.execute(
    "chmod +x " .. quote(program) .. " && (" .. quote(program) .. words .. " >/dev/null 2>&1 &)"
  )
end

if
  reaper.ShowMessageBox(
    "ReaPertino Setup opens in a window of its own.\n\nREAPER has to be closed for it. If your project is not saved yet, REAPER asks you first.",
    TITLE,
    1
  ) ~= 1
then
  return
end
os.remove(ready)
local ok, why = open_setup()
if not ok then
  sorry(
    type(why) == "string" and why:match("ReaPack") and why or "The setup program does not start."
  )
  return
end
-- REAPER only closes when the setup window is really there
local limit = reaper.time_precise() + 60
local function wait()
  -- File: Quit REAPER
  if exists(ready) then
    os.remove(ready)
    reaper.Main_OnCommand(40004, 0)
    return
  end
  if reaper.time_precise() > limit then
    sorry("The setup window did not open.")
    return
  end
  reaper.defer(wait)
end
wait()
