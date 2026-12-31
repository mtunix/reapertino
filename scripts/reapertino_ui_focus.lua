-- Which window has the keyboard: gives it back to REAPER after a click into a panel, and finds and
-- raises the panel's own window.
--
-- Part of the toolkit reapertino_ui.lua, which documents what a panel uses of it (U.focus, U.front,
-- U.show, U.grab). Windows are asked for with functions of the SWS extension (BR_Win32_...). Without
-- it the keyboard can only be given back to REAPER's main window, and the panel's window is never found.
local r = reaper
local Focus = {
  title = nil, -- of the panel's window
  panel = nil, -- the panel's own window, known once it had the keyboard
  before = nil, -- the window that had the keyboard before the panel
  stays = false, -- true: the window manager does not let a panel give the keyboard back
}

local GW_HWNDFIRST, GW_HWNDNEXT, GW_CHILD = 0, 2, 5
local MOST_WINDOWS = 9999 -- a search gives up after so many
local MOST_PARENTS = 50

local TIME_TO_LEAVE = 0.3 -- seconds that a window manager may need to give the keyboard back
local given_back_at = 0

-- ---------------- Finding windows ----------------

-- goes through REAPER's windows and everything in them, returns the first one that matches
local function find_window(matches)
  local seen = 0
  local function search(window)
    while window and seen < MOST_WINDOWS do
      seen = seen + 1
      if matches(window) then
        return window
      end
      local child = r.BR_Win32_GetWindow(window, GW_CHILD)
      local found = child and search(child)
      if found then
        return found
      end
      window = r.BR_Win32_GetWindow(window, GW_HWNDNEXT)
    end
  end
  return search(r.BR_Win32_GetWindow(r.GetMainHwnd(), GW_HWNDFIRST))
end

-- Looks through all windows: asking BR_Win32_IsWindow about one that was closed crashes REAPER
local function still_exists(wanted)
  return find_window(function(window)
    return window == wanted
  end) ~= nil
end

local function find_panel()
  if not r.BR_Win32_SetFocus then
    return nil
  end
  return find_window(function(window)
    if Focus.panel then
      return window == Focus.panel
    end
    local _, title = r.BR_Win32_GetWindowText(window)
    return title == Focus.title
  end)
end

-- the window if it is there and can be seen, else the main window. Behind another tab keys would
-- change what nobody sees
local function visible_or_main(window)
  local main = r.GetMainHwnd()
  if not window or not still_exists(window) then
    return main
  end
  local parent, steps = window, 0
  while parent and parent ~= main and steps < MOST_PARENTS do
    if not r.BR_Win32_IsWindowVisible(parent) then
      return main
    end
    parent = r.BR_Win32_GetParent(parent)
    steps = steps + 1
  end
  return window
end

local function current()
  return r.BR_Win32_GetFocus and r.BR_Win32_GetFocus()
end

-- ---------------- Moving the keyboard ----------------

-- called at every step: remembers who has the keyboard
function Focus.remember(panel_has_it)
  if not r.BR_Win32_GetFocus then
    return
  end
  if panel_has_it then
    Focus.panel = r.BR_Win32_GetFocus()
  else
    Focus.before = r.BR_Win32_GetFocus()
  end
end

-- For a key that reaches a floating panel after it gave the keyboard back. Some window managers (i3
-- with "focus_on_window_activation urgent") leave the keyboard where the click was. REAPER believes
-- that its main window has it, and no longer tells the panel about Ctrl, Alt and Super. So the panel
-- takes the keyboard for REAPER as well. true: the modifiers are known when REAPER has gone round
-- once more. false: nothing can be done
function Focus.take_for_key()
  local panel = find_panel()
  if not panel then
    return false
  end
  -- a key right after the click may only have been faster than the window manager
  if r.time_precise() - given_back_at > TIME_TO_LEAVE then
    Focus.stays = true
  end
  r.BR_Win32_SetFocus(panel)
  return true
end

-- gives the keyboard back to the window that had it before the panel was clicked
function Focus.give_back()
  given_back_at = r.time_precise()
  if r.BR_Win32_SetFocus then
    r.BR_Win32_SetFocus(visible_or_main(Focus.before))
  else
    r.SetCursorContext(math.max(0, r.GetCursorContext2(true)), nil)
  end
end

-- brings the panel to the front and gives it the keyboard
function Focus.take()
  local panel = find_panel()
  if not panel then
    return
  end
  if r.DockIsChildOfDock(panel) >= 0 then
    r.DockWindowActivate(panel)
  else
    r.BR_Win32_SetForegroundWindow(panel)
  end
  r.BR_Win32_SetFocus(panel)
end

-- makes the panel's tab in the docker the visible one, the keyboard stays where it is
function Focus.raise_tab()
  local panel, focused = find_panel(), current()
  if not panel then
    return
  end
  r.DockWindowActivate(panel)
  if focused then
    r.BR_Win32_SetFocus(visible_or_main(focused))
  end
end

-- brings a panel that is not docked above the other windows, the keyboard stays where it is
function Focus.raise_window()
  local panel, focused = find_panel(), current()
  if panel and panel ~= focused then
    r.BR_Win32_SetForegroundWindow(panel)
    r.BR_Win32_SetFocus(visible_or_main(focused))
  end
end

-- takes the keyboard back from a window that opened by itself. A click into the main window counts,
-- then it stays there
function Focus.take_back()
  if
    Focus.panel
    and r.BR_Win32_GetForegroundWindow() ~= r.GetMainHwnd()
    and still_exists(Focus.panel)
  then
    r.BR_Win32_SetFocus(Focus.panel)
  end
end

return Focus
