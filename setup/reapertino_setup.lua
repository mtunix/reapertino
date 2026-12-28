-- ReaPertino Setup: opens the window that installs, changes or removes ReaPertino, and closes
-- REAPER for it. ReaPack brings this script together with the setup program for the system
-- (ci/reapack.py). The files stand side by side. The program is setup/window.py, packed by
-- ci/setup_app.py.

local r = reaper

local TITLE = "ReaPertino Setup"
local HELP = "https://mtunix.github.io/reapertino/#install"
-- How long the window may take until it can be seen
local TIMEOUT_SECONDS = 60
local ACTION_QUIT_REAPER = 40004
local BUTTONS_OK, BUTTONS_OK_CANCEL = 0, 1
local PRESSED_OK = 1

local system = r.GetOS()
local windows = system:match("^Win")
local mac = system:match("^OSX") or system:match("^mac")
local _, this_script = r.get_action_context()
local here = this_script:match("^(.*)[/\\]")
local resource = r.GetResourcePath()
-- The program writes this file as soon as its window is there
local ready = resource .. (windows and "\\" or "/") .. "reapertino-setup-ready.txt"

local function exists(path)
  local file = io.open(path, "rb")
  if not file then
    return false
  end
  file:close()
  return true
end

-- one word of a command line
local function quote(text)
  if windows then
    -- a \ before the closing quotation mark would belong to that mark
    return '"' .. text:gsub("\\+$", "") .. '"'
  end
  return "'" .. text:gsub("'", "'\\''") .. "'"
end

local function sorry(reason)
  local text = reason .. "\n\nYou can also download the setup from\n" .. HELP
  r.ShowMessageBox(text, TITLE, BUTTONS_OK)
end

-- ---------------- Starting the program ----------------
-- Each function returns whether it could be started

local function open_on_windows(program, options)
  local do_not_wait = -1
  return r.ExecProcess(quote(program) .. options, do_not_wait) ~= nil or true
end

-- The app comes as a zip file
local function open_on_mac(zip, options)
  local folder = (os.getenv("TMPDIR") or "/tmp"):gsub("/$", "") .. "/reapertino-setup"
  local app = folder .. "/ReaPertino Setup.app"
  local steps = {
    "rm -rf " .. quote(app),
    "mkdir -p " .. quote(folder),
    "/usr/bin/ditto -x -k " .. quote(zip) .. " " .. quote(folder),
    "/usr/bin/open -n " .. quote(app) .. " --args" .. options,
  }
  return os.execute(table.concat(steps, " && "))
end

local function open_on_linux(program, options)
  local start = "(" .. quote(program) .. options .. " >/dev/null 2>&1 &)"
  return os.execute("chmod +x " .. quote(program) .. " && " .. start)
end

-- Returns whether the program was started, and if not, the reason when it is known
local function open_setup()
  local program, open
  if windows then
    program, open = here .. "\\ReaPertino Setup.exe", open_on_windows
  elseif mac then
    program, open = here .. "/ReaPertino Setup.zip", open_on_mac
  else
    program, open = here .. "/ReaPertino Setup", open_on_linux
  end
  if not exists(program) then
    return false,
      "The setup program is missing beside this script. In ReaPack, right-click the package ReaPertino and choose Reinstall."
  end
  local options = " --resource "
    .. quote(resource)
    .. " --reaper "
    .. quote(r.GetExePath())
    .. " --ready "
    .. quote(ready)
  return open(program, options)
end

-- ---------------- The way through ----------------

local function main()
  local question = "ReaPertino Setup opens in a window of its own.\n\n"
    .. "REAPER has to be closed for it. If your project is not saved yet, REAPER asks you first."
  if r.ShowMessageBox(question, TITLE, BUTTONS_OK_CANCEL) ~= PRESSED_OK then
    return
  end
  os.remove(ready)
  local started, reason = open_setup()
  if not started then
    sorry(
      type(reason) == "string" and reason:match("ReaPack") and reason
        or "The setup program does not start."
    )
    return
  end
  -- REAPER only closes when the setup window is really there
  local limit = r.time_precise() + TIMEOUT_SECONDS
  local function wait()
    if exists(ready) then
      os.remove(ready)
      r.Main_OnCommand(ACTION_QUIT_REAPER, 0)
    elseif r.time_precise() > limit then
      sorry("The setup window did not open.")
    else
      r.defer(wait)
    end
  end
  wait()
end

main()
