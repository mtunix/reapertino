-- Windows, panels and menus: our panels, REAPER's windows, the piano roll, the menus of the
-- toolbars and of the display, the tools, the plug-in presets.
-- Part of reapertino_core.lua.
local L, core = ...
local r = reaper

local SAVED, LIVE = core.SAVED, core.LIVE
local run_action, action_is_on, own_action = core.run_action, core.action_is_on, core.own_action
local undo_step, without_undo_step, suppress_undo_step, show_hint =
  core.undo_step, core.without_undo_step, core.suppress_undo_step, core.show_hint
local all_tracks, selected_tracks = core.all_tracks, core.selected_tracks

local ACTION_RENDER_WINDOW = 40015
local ACTION_OPEN_IN_MIDI_EDITOR = 40153
-- The tools of the row above the tracks are REAPER's two overrides of the mouse modifiers; the
-- pointer is what is left without them. reapertino_control_bar_state.lua lights their buttons
local ACTION_MARQUEE_TOOL = 42616 -- "arrange view override mouse modifiers A"
local ACTION_RAZOR_TOOL = 42618 -- "arrange view override mouse modifiers B"
local MIDI_ACTION_CLOSE_WINDOW = 2
local MIDI_ACTION_PIANO_ROLL = 40042
local MIDI_ACTION_EVENT_LIST = 40056
local MIDI_ACTION_NOTATION = 40954

-- ---------------- Our panels ----------------

-- They run until they are closed, see reapertino_ui.lua
function L.panel(name)
  core.load_script("reapertino_panel_" .. name .. ".lua")
end

-- opens the panel when it is closed. name: as in own_action
local function open_panel(name)
  local action = own_action(name)
  if action ~= 0 and not action_is_on(action) then
    run_action(action)
  end
end

-- The list editors. page: "event", "marker", "tempo" or "signature" opens that list, also when the
-- panel is open already. Without a page: shows or hides the panel
function L.lists(page)
  if not page then
    return L.panel("lists")
  end
  suppress_undo_step()
  r.SetExtState(LIVE, "ListsPage", page, false)
  open_panel("LISTS")
end

-- MIDI Transform for the notes of the piano roll. The panel always runs as the command of the
-- arrange window, so that both keys close the same one
function L.midi_transform()
  suppress_undo_step()
  r.SetExtState(LIVE, "TransformScope", "editor", false)
  run_action(own_action("TRANSFORM"))
end

-- The loops are a view of the library: opens it there. Pressed again while the loops are shown: the
-- panel closes
function L.loops()
  suppress_undo_step()
  local library = own_action("LIBRARY")
  if library == 0 then
    return
  end
  if action_is_on(library) and action_is_on(own_action("LOOPS")) then
    run_action(library)
    return
  end
  r.SetExtState(LIVE, "LibraryLoops", "1", false)
  open_panel("LIBRARY")
end

-- what the user calls it: Browser in the look of Logic 13, else Library. Panels have it in
-- ui.look.library
function L.library_name()
  return core.load_script("panels/look.lua").library
end

-- with the instruments in front, whatever it shows now. view "fx": with the effects
function L.open_library(view)
  if own_action("LIBRARY") == 0 then
    return
  end
  r.SetExtState(LIVE, "LibrarySounds", view or "sounds", false)
  open_panel("LIBRARY")
end

-- opens the library if it is closed; what is typed goes into its search field
function L.library_search()
  suppress_undo_step()
  r.SetExtState(LIVE, "LibrarySearch", "1", false)
  open_panel("LIBRARY")
end

-- Flex of the selected regions on or off. The panel does it, it knows their hits; closed, it opens
-- first and only shows them
function L.flex_power()
  suppress_undo_step()
  local flex = own_action("FLEX")
  if flex == 0 then
    return
  end
  if action_is_on(flex) then
    r.SetExtState(LIVE, "FlexPower", tostring(r.time_precise()), false)
  else
    run_action(flex)
  end
end

-- ---------------- Windows of REAPER ----------------

-- Shows or hides one of REAPER's windows (its action). The marker list and the project bay take the
-- keyboard when they open: the next keys would be typed into their filter
function L.window(action)
  run_action(action)
  if not action_is_on(action) then
    return
  end
  if r.BR_Win32_SetFocus then
    r.BR_Win32_SetFocus(r.GetMainHwnd())
  end
  core.focus_arrange()
end

local function first_selected_midi_item()
  for _, item in ipairs(core.selected_items()) do
    local take = r.GetActiveTake(item)
    if take and r.TakeIsMIDI(take) then
      return item
    end
  end
end

local EDITOR_VIEWS = {
  piano = MIDI_ACTION_PIANO_ROLL,
  score = MIDI_ACTION_NOTATION,
  list = MIDI_ACTION_EVENT_LIST,
}

-- docked, but behind another window such as the mixer
local function editor_is_covered(editor)
  return r.DockIsChildOfDock(editor) >= 0
    and r.APIExists("BR_Win32_IsWindowVisible")
    and not r.BR_Win32_IsWindowVisible(editor)
end

-- Opens the selected region in a view: "piano", "score" or "list". toggle: the same key closes it
-- again
function L.editor(view, toggle)
  local view_action = EDITOR_VIEWS[view]
  local editor = r.MIDIEditor_GetActive()
  if editor and editor_is_covered(editor) then
    r.DockWindowActivate(editor)
    r.MIDIEditor_OnCommand(editor, view_action)
    return
  end
  if editor then
    local is_shown = r.GetToggleCommandStateEx(core.SECTION_MIDI_EDITOR, view_action) == 1
      or r.GetToggleCommandStateEx(core.SECTION_MIDI_EVENT_LIST, view_action) == 1
    if is_shown and toggle then
      r.MIDIEditor_OnCommand(editor, MIDI_ACTION_CLOSE_WINDOW)
    else
      r.MIDIEditor_OnCommand(editor, view_action)
    end
    return
  end
  if not first_selected_midi_item() then
    show_hint("Select a MIDI region first")
    return
  end
  run_action(ACTION_OPEN_IN_MIDI_EDITOR)
  editor = r.MIDIEditor_GetActive()
  if editor then
    r.MIDIEditor_OnCommand(editor, view_action)
  end
end

-- Tab: the keys go to the tracks or to the piano roll. where: "next" (the other one) or "main" (the
-- tracks)
function L.key_focus(where, section)
  suppress_undo_step()
  local editor = r.MIDIEditor_GetActive()
  local editor_floats = editor and r.DockIsChildOfDock(editor) < 0
  if where == "main" or core.midi_take(section) or not editor then
    if r.BR_Win32_SetForegroundWindow and editor_floats then
      r.BR_Win32_SetForegroundWindow(r.GetMainHwnd())
    end
    core.focus_arrange()
    return
  end
  if not editor_floats then
    r.DockWindowActivate(editor)
  end
  if r.BR_Win32_SetFocus then
    if editor_floats then
      r.BR_Win32_SetForegroundWindow(editor)
    end
    r.BR_Win32_SetFocus(editor)
  end
end

-- ---------------- Exporting tracks ----------------

-- the bits of RENDER_SETTINGS that say what is rendered
local RENDER_SOURCE_BITS = 1 | 2 | 8 | 32 | 64 | 128 | 4096
local RENDER_SELECTED_TRACKS = 3 -- stems

local function render_window_is_open()
  for _, title in ipairs({ "Render to File", "Rendering to File..." }) do
    if r.BR_Win32_FindWindowEx("0", "0", "", title, false, true) then
      return true
    end
  end
  return false
end

-- Sets the render window to one file per selected track, with the names of the tracks. Returns a
-- function that brings the user's own source and file name back, when they are still ours
local function set_up_stem_render(project)
  local old_settings = math.floor(r.GetSetProjectInfo(project, "RENDER_SETTINGS", 0, false))
  local function set_source(settings, source)
    r.GetSetProjectInfo(project, "RENDER_SETTINGS", settings & ~RENDER_SOURCE_BITS | source, true)
  end
  set_source(old_settings, RENDER_SELECTED_TRACKS)
  local _, old_name = r.GetSetProjectInfo_String(project, "RENDER_PATTERN", "", false)
  local sets_name = not old_name:find("$track", 1, true)
  if sets_name then
    r.GetSetProjectInfo_String(project, "RENDER_PATTERN", "$track", true)
  end

  return function()
    if not r.ValidatePtr(project, "ReaProject*") then
      return
    end
    local settings = math.floor(r.GetSetProjectInfo(project, "RENDER_SETTINGS", 0, false))
    if settings & RENDER_SOURCE_BITS == RENDER_SELECTED_TRACKS then
      set_source(settings, old_settings & RENDER_SOURCE_BITS)
    end
    local _, name = r.GetSetProjectInfo_String(project, "RENDER_PATTERN", "", false)
    if sets_name and name == "$track" then
      r.GetSetProjectInfo_String(project, "RENDER_PATTERN", old_name, true)
    end
  end
end

-- Command-E: the render window, set to one file per selected track, or per track of the project
-- (all). When it closes, your own settings come back (needs SWS)
function L.export_tracks(all)
  suppress_undo_step()
  local old_selection = selected_tracks()
  if all then
    if r.CountTracks(0) == 0 then
      return
    end
    -- not REAPER's "select all": it leaves out hidden tracks, and their files would be missing
    without_undo_step(function()
      for _, track in ipairs(all_tracks()) do
        r.SetTrackSelected(track, true)
      end
    end)
  elseif #old_selection == 0 then
    show_hint("Select tracks first")
    return
  end
  -- without SWS nothing would bring your settings back
  if not r.BR_Win32_FindWindowEx then
    run_action(ACTION_RENDER_WINDOW)
    return
  end

  local project = r.EnumProjects(-1)
  local restore_settings = set_up_stem_render(project)
  local start = r.time_precise()
  run_action(ACTION_RENDER_WINDOW)

  local was_open = false
  local function wait_until_closed()
    local is_open = render_window_is_open()
    was_open = was_open or is_open
    if is_open or not was_open and r.time_precise() - start < 3 then
      r.defer(wait_until_closed)
      return
    end
    -- else the next command would change hidden tracks too. Not when somebody has selected other
    -- tracks since then
    if all and r.EnumProjects(-1) == project and r.CountSelectedTracks(0) == r.CountTracks(0) then
      for _, track in ipairs(all_tracks()) do
        r.SetTrackSelected(track, false)
      end
      for _, track in ipairs(old_selection) do
        if r.ValidatePtr(track, "MediaTrack*") then
          r.SetTrackSelected(track, true)
        end
      end
    end
    restore_settings()
  end
  wait_until_closed()
end

-- ---------------- The menus of the toolbars ----------------

-- the shortest key of an action, "" without any
local function shortest_key(section, action)
  local shortest, shortest_length = "", 999
  for i = 0, r.CountActionShortcuts(section, action) - 1 do
    local ok, key = r.GetActionShortcutDesc(section, action, i)
    local length = #key
    -- a window manager like i3 may own the Super keys; those with Alt work
    if key:find("Logo") and not key:find("Alt") then
      length = length + 50
    end
    if ok and key ~= "" and not key:find("wheel") and length < shortest_length then
      shortest, shortest_length = key, length
    end
  end
  return shortest
end

-- these characters mean something at the start of a menu entry, or everywhere
local function menu_text(text)
  return (text:gsub("[|\t\r\n]", " "):gsub("^([!#<>])", " %1"):gsub("&", "&&"))
end

-- what Undo or Redo would do now: "Undo Move regions". Also whether there is anything
local function undo_menu_text(text)
  local step
  if text == "Undo" then
    step = r.Undo_CanUndo2(0)
  else
    step = r.Undo_CanRedo2(0)
  end
  return text .. " " .. (step or ""):gsub("^ReaPertino: ", ""), step ~= nil
end

-- the action of a menu entry. entry[3]: REAPER's own one, for an installation without our keys. 0:
-- there is none
local function action_of_entry(entry)
  local action = tonumber(entry[1]) or r.NamedCommandLookup(entry[1])
  if action == 0 then
    action = entry[3] or 0
  end
  return action
end

-- the text for gfx.showmenu and the actions of its entries. section_id: of the action list
local function build_menu(entries, section_id)
  local section = r.SectionFromUniqueID(section_id)
  local texts, actions = {}, {}
  local function add_line()
    if #texts > 0 and texts[#texts]:sub(-1) ~= "|" then
      texts[#texts] = texts[#texts] .. "|"
    end
  end
  local function add_entry(entry, action)
    local text, is_possible = entry[2], action ~= 0
    local key = ""
    if action ~= 0 then
      key = shortest_key(section, action)
    end
    if text == "Undo" or text == "Redo" then
      text, is_possible = undo_menu_text(text)
    elseif entry[1] == "_RSREAPERTINO_LIBRARY" then
      text = L.library_name()
    end
    local mark = ""
    if not is_possible then
      mark = "#"
    elseif r.GetToggleCommandStateEx(section_id, action) == 1 then
      mark = "!"
    end
    text = mark .. menu_text(text)
    if key ~= "" then
      text = text .. "\t" .. key:gsub("Logo", "Super")
    end
    actions[#actions + 1] = action
    texts[#texts + 1] = text
  end

  for _, entry in ipairs(entries) do
    if not entry then
      add_line()
    else
      local action = action_of_entry(entry)
      local is_ours = tostring(entry[1]):find("^_RSREAPERTINO") ~= nil
      -- one of our scripts that is not installed is left out
      if action ~= 0 or not is_ours then
        add_entry(entry, action)
      end
    end
  end
  return table.concat(texts, "|"), actions
end

-- the toolbar or the control bar under the mouse; needs SWS. Nothing else is that low
local function bar_under_mouse()
  if not r.BR_Win32_WindowFromPoint then
    return nil
  end
  local window = r.BR_Win32_WindowFromPoint(r.GetMousePosition())
  local ok, _, top, _, bottom = r.BR_Win32_GetWindowRect(window)
  if ok and math.abs(bottom - top) <= 100 then
    return window
  end
  return nil
end

local WM_MOUSEMOVE = 0x200
local OUTSIDE = 0xFFFFFFFF -- x and y are -1

-- The drop-down menus of the toolbars. REAPER would number their entries; this one shows the keys
-- and ticks like Logic. name: a list in reapertino_menus.lua, those of the piano roll begin with
-- "midi_"
function L.toolbar_menu(name)
  -- so that REAPER adds no undo step "ReaScript: Run" for the menu itself
  r.defer(function() end)
  local entries = core.load_script("reapertino_menus.lua")[name]
  local editor = name:match("^midi_") and r.MIDIEditor_GetActive()
  local text, actions = build_menu(entries, editor and core.SECTION_MIDI_EDITOR or 0)
  local bar = bar_under_mouse()
  local action = actions[gfx.showmenu(text)]
  -- else the button stays lit until the mouse comes back
  if bar then
    r.BR_Win32_SendMessage(bar, WM_MOUSEMOVE, 0, OUTSIDE)
  end
  if not action then
    return
  end
  if editor then
    r.MIDIEditor_OnCommand(editor, action)
  else
    run_action(action)
  end
end

-- ---------------- The display of the control bar ----------------

-- the number of a key in the project and for the theme: 0 to 11 major, 12 to 23 minor
local KEY_NAMES = {
  { "C", "Db", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B" },
  { "C", "C#", "D", "Eb", "E", "F", "F#", "G", "G#", "A", "Bb", "B" },
}

-- Which key the project is in. That is a note for you: REAPER has no such setting
function L.lcd_key()
  r.defer(function() end)
  local _, setting = r.GetProjExtState(0, SAVED, "key")
  local old_key = tonumber(setting) or 0
  local entries = {}
  for i, mode in ipairs({ " major", " minor" }) do
    for _, name in ipairs(KEY_NAMES[i]) do
      local tick = #entries == old_key and "!" or ""
      local line = #entries == 12 and "|" or ""
      entries[#entries + 1] = line .. tick .. name .. mode
    end
  end
  local new_key = math.floor(gfx.showmenu(table.concat(entries, "|"))) - 1
  if new_key < 0 or new_key == old_key then
    return
  end
  r.SetProjExtState(0, SAVED, "key", tostring(new_key))
  r.MarkProjectDirty(0)
end

-- Show Divisions: the position with its last part
function L.lcd_divisions()
  r.defer(function() end)
  local is_on = r.GetExtState(SAVED, "lcd_divisions") == "1"
  r.SetExtState(SAVED, "lcd_divisions", is_on and "0" or "1", true)
end

-- 0: time, 1: beats. No undo step: Undo would not bring it back, REAPER keeps no settings of the
-- project there
function L.timebase(value)
  undo_step("Time base of the project", function()
    if r.SNM_SetIntConfigVar then
      r.SNM_SetIntConfigVar("itemtimelock", value)
      r.MarkProjectDirty(0)
    end
    return false
  end)
end

-- ---------------- Tools ----------------

-- the letter behind & chooses the entry in the menu
local TOOLS = {
  { title = "Poin&ter Tool" },
  { title = "&Marquee Tool", action = ACTION_MARQUEE_TOOL },
  { title = "&Razor Tool", action = ACTION_RAZOR_TOOL },
}

function L.tool_pointer()
  r.defer(function() end)
  for _, tool in ipairs(TOOLS) do
    if tool.action and action_is_on(tool.action) then
      run_action(tool.action)
    end
  end
end

local function active_tool()
  if action_is_on(ACTION_MARQUEE_TOOL) then
    return 2
  elseif action_is_on(ACTION_RAZOR_TOOL) then
    return 3
  end
  return 1
end

-- returns the number of a tool, 0 when none was chosen
local function ask_for_tool(active)
  local entries = {}
  for i, tool in ipairs(TOOLS) do
    entries[i] = (i == active and "!" or "") .. tool.title
  end
  gfx.x, gfx.y = r.GetMousePosition()
  return math.floor(gfx.showmenu(table.concat(entries, "|")))
end

-- T (0): the tools as a menu; T once more takes the pointer. Alt+Page Up/Down: the tool before (-1)
-- or after (1)
function L.tool(direction)
  suppress_undo_step()
  local active = active_tool()
  local new
  if direction == 0 then
    new = ask_for_tool(active)
    if new < 1 then
      return
    end
  else
    new = (active - 1 + direction) % #TOOLS + 1
  end
  if new == active then
    return
  end
  if TOOLS[active].action then
    run_action(TOOLS[active].action)
  end
  if TOOLS[new].action then
    run_action(TOOLS[new].action)
  end
end

-- ---------------- Plug-in presets ----------------

-- What GetFocusedFX2 returns first is a sum of these
local FOCUS_ON_TRACK = 1
local FOCUS_ON_ITEM = 2

-- the track and the index of the plug-in that L.preset changes: the focused one, else the
-- instrument or the first plug-in on the selected track
local function find_track_plugin(focus, track_number, item_index, plugin)
  if focus & FOCUS_ON_TRACK == FOCUS_ON_TRACK and item_index < 0 then
    if track_number == 0 then
      return r.GetMasterTrack(0), plugin
    end
    return r.GetTrack(0, track_number - 1), plugin
  end
  local track = core.focused_selected_track()
  return track, track and math.max(0, r.TrackFX_GetInstrument(track))
end

-- [ and ]: the previous (-1) or next (1) preset
function L.preset(direction)
  local focus, track_number, item_index, plugin = r.GetFocusedFX2()
  if focus & FOCUS_ON_ITEM == FOCUS_ON_ITEM then
    local track = r.GetTrack(0, track_number - 1)
    local item = track and r.GetTrackMediaItem(track, item_index)
    -- the upper half of the number is the take, the lower half the place in its chain
    local take = item and r.GetTake(item, plugin >> 16)
    if take then
      undo_step("Plug-in preset", function()
        return r.TakeFX_NavigatePresets(take, plugin & 0xFFFF, direction)
      end)
    end
    return
  end
  local track, index = find_track_plugin(focus, track_number, item_index, plugin)
  if not track or r.TrackFX_GetCount(track) == 0 then
    return
  end
  undo_step("Plug-in preset", function()
    return r.TrackFX_NavigatePresets(track, index, direction)
  end)
end

-- ---------------- Nothing ----------------

-- for keys that must do nothing here although REAPER has an action on them
function L.nothing() end
