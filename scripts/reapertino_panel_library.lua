-- The library: choose a sound and the selected track plays it, as in Logic. In dark13 it looks
-- like the browser of Logic 13: search, views, and columns with the kinds and their sounds or one
-- list with filters. In classic it looks like the library of Logic 11 and 12. The view "Loops" is
-- the loop browser: it plays loops in the tempo of the project and puts them there with a double
-- click or by dragging.
--
-- This is only the window, drawn with reapertino_ui.lua. Which sounds there are, how they are
-- sorted and how they get into their plug-in is in reapertino_sounds.lua; the same for loops is
-- in reapertino_loop_browser.lua.
--
-- This file puts the window together: what stands where, the keyboard, and the work in the
-- background. The parts share the table Library:
--   reapertino_panel_library_state.lua        options and what is shown; sizes to change
--   reapertino_panel_library_lists.lua        what the lists hold: folders, search, filters, order
--   reapertino_panel_library_navigation.lua   which view, folder and entry is open
--   reapertino_panel_library_track.lua        loads sounds onto the track, saves settings
--   reapertino_panel_library_loops.lua        plays loops and puts them into the project
--   reapertino_panel_library_export.lua       makes loops from regions
--   reapertino_panel_library_menus.lua        all menus, and the user's own folders
--   reapertino_panel_library_rows.lua         draws the columns and the one list
--   reapertino_panel_library_filters.lua      draws the filters
--   reapertino_panel_library_player.lua       draws the player and the head of the loops
--   reapertino_panel_library_bars.lua         draws title, search, navigation, track, last bar
--   reapertino_panel_library_progress.lua     how far a long search is, and the button to stop it
--   reapertino_panel_library_carry.lua        carries a loop into the tracks with the mouse
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
local PARTS = HERE .. "reapertino_panel_library_"
local Library = dofile(PARTS .. "state.lua")
for _, part in ipairs({
  "lists",
  "navigation",
  "track",
  "loops",
  "export",
  "menus",
  "bars",
  "rows",
  "filters",
  "player",
  "progress",
  "carry",
}) do
  assert(loadfile(PARTS .. part .. ".lua"))(Library)
end

local ui, Sounds, Loops = Library.ui, Library.Sounds, Library.Loops
local state, DARK = Library.state, Library.DARK
local colors, mouse, px = ui.c, ui.mouse, ui.px
local floor, max, min = math.floor, math.max, math.min

-- Seconds of work each time the panel runs, for the search for sounds and loops, and for reading
-- the picture of a loop.
local SEARCH_TIME, PICTURE_TIME = 0.008, 0.01
-- seconds without a change in the project until the sound of the track is read again
local QUIET_TIME = 0.6
-- seconds until a loop plays that was chosen with an arrow key
local LOOP_KEY_DELAY = 0.07

-- messages from the other scripts of ReaPertino: ExtStates that do not outlive REAPER
local MESSAGES = "ReaPertinoLive"
-- "Media explorer: Show/hide media explorer"
local ACTION_MEDIA_EXPLORER = 50124

-- ---------------- Keyboard: moving ----------------

-- Chooses row i of the column that has the arrow keys.
local function open_row(i)
  local view = Library.view()
  local column = view.column
  local rows = state.column_rows[column]
  local row = rows and rows[i]
  if not row then
    return
  end
  view.scroll[column] = Library.reveal(i, #rows, view.scroll[column] or 0)
  if row.entry then
    local is_new = view.chosen ~= row.key
    view.chosen = row.key
    if is_new and state.replace and not row.entry.fx then
      Library.want(row.entry, Library.KEY_DELAY)
    end
  elseif view.path[column] ~= row.key then
    Library.open_folder(column, row.key)
  end
  ui.dirty = true
end

-- Chooses entry i of the one list.
local function choose_entry(i)
  local view, entry = Library.view(), state.items[i]
  local is_new = entry.id ~= view.chosen
  view.chosen = entry.id
  state.list_scroll = Library.reveal(i, #state.items, state.list_scroll)
  if entry.au then
    if is_new and state.play_on_click then
      Library.play_after(entry, LOOP_KEY_DELAY)
    end
  elseif is_new and state.replace and not entry.fx then
    Library.want(entry, Library.KEY_DELAY)
  end
  ui.dirty = true
end

-- The chosen row of the column that has the arrow keys, or nil.
local function chosen_row(view)
  local rows, open_folder = state.column_rows[view.column], view.path[view.column]
  local i = view.chosen and Library.find_row(rows, view.chosen)
  if not i and open_folder then
    i = Library.find_row(rows, open_folder)
  end
  return i
end

-- distance: a number of rows, "first" or "last"
local function move(distance)
  Library.update_lists()
  local view, is_one_list = Library.view(), Library.is_one_list()
  local count, scroll, i
  if is_one_list then
    count, scroll = #state.items, state.list_scroll
    i = view.chosen and state.place_of[view.chosen]
  else
    count, scroll = #(state.column_rows[view.column] or {}), view.scroll[view.column] or 0
    i = count > 0 and chosen_row(view)
  end
  if count == 0 then
    return
  end
  if distance == "first" then
    i = 1
  elseif distance == "last" then
    i = count
  elseif i then
    i = max(1, min(count, i + distance))
  else
    -- nothing is chosen: the first row that is shown
    i = distance > 0 and min(count, scroll + 1) or scroll + 1
  end
  if is_one_list then
    choose_entry(i)
  else
    open_row(i)
  end
end

local function move_left()
  local view = Library.view()
  if view.column > 1 then
    view.column = view.column - 1
    view.chosen = nil
    Library.close_after(view.column)
  end
  ui.dirty = true
end

local function move_right()
  local view = Library.view()
  local next_rows = state.column_rows[view.column + 1]
  if view.path[view.column] and next_rows and #next_rows > 0 then
    view.column = view.column + 1
    if not next_rows[1].entry then
      open_row(1)
    end
  end
  ui.dirty = true
end

-- ---------------- Keyboard: using ----------------

-- Return: with Replace Mode the sound comes onto the track, else onto a new one. Ctrl+Return
-- always replaces, and puts a loop onto a new track.
local function use(entry, with_ctrl)
  if entry.au then
    Library.put_loop(entry, with_ctrl)
  elseif entry.fx then
    Library.insert_effect(entry)
  elseif state.replace or with_ctrl then
    Library.want(entry, 0)
  else
    Library.new_track(entry)
  end
end

-- Escape ends one thing after the other. Returns false when there was nothing to end.
local function handle_escape()
  if state.carried then
    Library.cancel_carrying()
  elseif ui.pop then
    ui.pop = nil
    ui.keep = nil
  elseif Loops.playing() then
    Loops.stop()
  elseif state.query ~= "" or Library.is_filtered() or ui.said() then
    state.query, state.filters = "", {}
    ui.say()
    Library.show_current(true)
  else
    return false
  end
  ui.dirty = true
  return true
end

local KEY = ui.KEY
local KEY_BACKSPACE, KEY_LINE_FEED, KEY_RETURN = 8, 10, 13
local KEY_HOME, KEY_END = 1752132965, 6647396 -- gfx.getchar: "home", "end"

local function rows_of_page()
  return max(1, state.rows_shown - 1)
end

local MOVES = {
  [KEY.up] = function()
    move(-1)
  end,
  [KEY.down] = function()
    move(1)
  end,
  [KEY.pageup] = function()
    move(-rows_of_page())
  end,
  [KEY.pagedown] = function()
    move(rows_of_page())
  end,
  [KEY_HOME] = function()
    move("first")
  end,
  [KEY_END] = function()
    move("last")
  end,
  [KEY.left] = function()
    if not Library.is_one_list() then
      Library.update_lists()
      move_left()
    end
  end,
  [KEY.right] = function()
    if not Library.is_one_list() then
      Library.update_lists()
      move_right()
      return
    end
    local entry = Library.chosen_entry()
    if entry and entry.au then
      Library.play(entry)
    end
  end,
}

-- Returns true when the panel has used the key.
local function handle_key(char)
  if (char == KEY_RETURN or char == KEY_LINE_FEED) and mouse.ctrl and not mouse.alt then
    local entry = Library.chosen_entry()
    if entry then
      use(entry, true)
    end
    return entry ~= nil
  end
  -- meant for the list: in the arrange window it would remove the track or its regions
  if (char == KEY_BACKSPACE or char == KEY.delete) and not mouse.ctrl then
    return true
  end
  if mouse.ctrl or mouse.alt then
    return false
  end
  if MOVES[char] then
    MOVES[char]()
    return true
  elseif char == KEY.escape then
    return handle_escape()
  elseif char ~= KEY.enter then
    return false
  end
  local entry = Library.chosen_entry()
  if entry then
    use(entry)
    return true
  end
  local view = Library.view()
  if not Library.is_one_list() and view.path[view.column] then
    MOVES[KEY.right]()
    return true
  end
  return false
end

-- Return in the search: the chosen entry, else the first one, is played or used.
local function use_search_result()
  ui.finish(true)
  ui.keep = true
  Library.update_lists()
  local entry
  if Library.is_one_list() then
    entry = state.items[state.place_of[Library.view().chosen] or 1]
  end
  if entry then
    Library.view().chosen = entry.id
    if entry.au then
      Library.play(entry)
    elseif entry.fx or entry.id ~= state.current.id or not state.replace then
      use(entry, mouse.ctrl)
    end
  end
  ui.dirty = true
end

-- Puts the keyboard into the search field.
function Library.type_search()
  local function search_at_end(text)
    if text ~= state.query then
      Library.search(text)
    end
  end
  ui.type("search", state.query, search_at_end, Library.search)
  ui.edit.stop = function()
    Library.search("")
  end
  -- the arrows walk through the results while the text stays
  ui.edit.keys = function(char)
    if char == KEY.up or char == KEY.down or char == KEY.pageup or char == KEY.pagedown then
      handle_key(char)
      return true
    elseif char == KEY_RETURN then
      use_search_result()
      return true
    end
  end
end

-- ---------------- Drawing ----------------

-- A click beside a small window closes it and does nothing else, except on the button that opened
-- it: that one must see the click, or it would open the window again.
local function close_popup_on_click()
  local popup = ui.pop
  ui.closed = nil
  if not popup or not mouse.pressed then
    return
  end
  local is_inside = mouse.x >= popup.x
    and mouse.x < popup.x + popup.w
    and mouse.y >= popup.y
    and mouse.y < popup.y + popup.h
  if is_inside then
    return
  end
  ui.pop, ui.closed, ui.dirty = nil, true, true
  -- the filter button beside the search
  local is_on_button = mouse.x >= ui.w - px(8 + Library.BUTTON_WIDTH)
    and mouse.y >= px(38)
    and mouse.y < px(58)
  if not is_on_button then
    mouse.taken = true
  end
end

-- Why nothing is shown.
local function empty_text()
  local is_first_search = Sounds.version == 0 and state.page ~= "fx"
  if is_first_search or state.page == "loc" and Library.is_looking_for_files() then
    return "Looking for sounds …"
  elseif Library.is_searching() then
    return 'Nothing found for "' .. state.query .. '"'
  elseif Library.is_filtered() then
    return "Nothing found with these filters"
  elseif Library.view().path[1] == "set" and not Library.is_one_list() then
    return "Save keeps all plug-ins of a track here, to load them on another."
  elseif state.page == "loc" then
    return "No sounds in this folder."
  end
  return "No sounds found. More, Add Location brings in your own folders."
end

local function draw_empty_text(x, y, w)
  -- in the second column
  if not Library.is_one_list() then
    local first_width = floor(w * state.split)
    x = x + first_width
    w = w - first_width - px(Library.SCROLLBAR_WIDTH)
  end
  local LINE_HEIGHT = 16
  for i, line in ipairs(ui.wrap(empty_text(), 11, w - px(24), 6)) do
    local line_y = y + px(14) + (i - 1) * px(LINE_HEIGHT)
    ui.text(line, x + px(12), line_y, w - px(24), px(LINE_HEIGHT), 11, colors.b_hint, "c")
  end
end

local function draw_lists(x, y, w, bottom)
  local is_empty
  if Library.is_one_list() then
    ui.clip(x, y, w, bottom - y)
    Library.draw_one_list(x, y, w, bottom - y)
    ui.clip()
    is_empty = #state.items == 0
  else
    Library.draw_columns(x, y, bottom - y)
    is_empty = #(state.column_rows[#state.column_rows] or {}) == 0
  end
  if not is_empty then
    return
  end
  if state.page == "loops" and not Library.is_searching() and not Library.is_filtered() then
    Library.draw_no_loops(x, y, w, bottom)
  else
    draw_empty_text(x, y, w)
  end
end

local function draw()
  -- a click elsewhere gives the keyboard back
  ui.keep = ui.keep and not mouse.pressed or ui.pop and true or nil
  gfx.setcursor(0)
  Library.show_pointer()
  close_popup_on_click()

  -- from the top down
  Library.update_lists()
  local y = Library.draw_top()
  y = y + Library.draw_search(y)
  local x = Library.side_width()
  if x > 0 then
    Library.draw_side_navigation(y, x)
  elseif DARK then
    y = y + Library.draw_compact_navigation(y)
  end
  Library.update_lists() -- a button may have changed what is shown
  local w = ui.w - x
  y = y + Library.draw_chosen_filters(x, y, w)
  local two_rows, footer = 2 * px(Library.ROW_HEIGHT), px(Library.FOOTER_HEIGHT)
  if state.page == "loops" then
    -- a very low window: the list first
    local lowest = ui.h - footer - two_rows
    if y + px(33) <= lowest then
      y = y + Library.draw_loop_types(x, y, w)
    end
    if state.loop_table and y + px(22) <= lowest then
      y = y + Library.draw_table_head(x, y, w)
    end
  end

  -- from the bottom up: the last bar, the track or the player, the path, how far a search is
  local strip, path = 0, 0
  if DARK or Library.is_player_shown() then
    strip = px(Library.STRIP_HEIGHT)
  end
  if not Library.is_one_list() then
    path = px(20)
  end
  if ui.h - footer - strip - path - y < two_rows then
    strip, path = 0, 0
  end
  local strip_y = ui.h - footer - strip
  local path_y = strip_y - path
  local progress = 0
  if state.progress and path_y - y >= 2 * two_rows then
    progress = px(28)
  end
  local bottom = path_y - progress
  -- before everything that a message may cover
  ui.note_hit(progress > 0 and bottom or strip_y)
  if bottom - y >= px(Library.ROW_HEIGHT) then
    draw_lists(x, y, w, bottom)
  end
  ui.rect(x, max(y, bottom), w, ui.h, colors.b_foot)
  if progress > 0 then
    Library.draw_progress(x, bottom, w, progress)
  end
  if path > 0 then
    Library.draw_path(x, path_y)
  end
  if strip > 0 then
    if Library.is_player_shown() then
      Library.draw_player(x, strip_y)
    else
      Library.draw_track(x, strip_y)
    end
  end
  Library.draw_footer(x)
  ui.note_draw()
end

-- ---------------- In the background: loops ----------------

-- Reads a message of another script and deletes it; "" without one.
local function take_message(name)
  local message = r.GetExtState(MESSAGES, name)
  if message ~= "" then
    r.DeleteExtState(MESSAGES, name, false)
  end
  return message
end

-- The key O: shows the loops.
local function step_show_loops()
  if take_message("LibraryLoops") == "" then
    return
  end
  if ui.edit then
    ui.finish(true)
  end
  if state.page ~= "loops" then
    Library.show_view("loops")
  end
  ui.focus()
  ui.keep = true
  ui.dirty = true
end

-- The button for the loops in the toolbar is lit while they are shown.
local LOOPS_COMMAND = r.NamedCommandLookup("_RSREAPERTINO_LOOPS")
local loops_lamp -- 1, 0, or nil at first

local function set_loops_lamp(value)
  if value ~= loops_lamp and LOOPS_COMMAND ~= 0 then
    loops_lamp = value
    r.SetToggleCommandState(0, LOOPS_COMMAND, value)
    r.RefreshToolbar2(0, LOOPS_COMMAND)
  end
end
r.atexit(function()
  set_loops_lamp(0)
  Library.setting("last_page", state.page)
end)

local shown_loops_version = -1

-- Loops are searched for when a view needs them for the first time.
local function step_loop_search()
  local page = state.page
  if not Library.has_searched_loops() and (page == "loops" or page == "all" or page == "loc") then
    Library.look_for_loops()
  end
  if Library.has_searched_loops() and Loops.step(SEARCH_TIME) and Loops.version == 0 then
    ui.dirty = true
  end
  if Loops.fault then
    ui.say("The search for loops failed: " .. Loops.fault:match("^[^\n]*"), true)
    Loops.fault = nil
  end
  if Loops.version ~= shown_loops_version then
    shown_loops_version = Loops.version
    ui.dirty = true
  end
end

local function step_playing(now)
  Library.step_waiting_loop(now)
  if Loops.watch() then
    ui.dirty = true
  elseif Loops.playing() and Library.is_player_shown() then
    Library.move_player_line()
  end
  -- another view, another panel
  if Library.is_playing_or_waiting() and (ui.covered or not Library.is_player_shown()) then
    Library.stop_playing()
  end
end

local function step_loops(now)
  step_show_loops()
  set_loops_lamp(state.page == "loops" and not ui.covered and 1 or 0)
  Library.step_dropped()
  step_loop_search()
  Library.step_carrying()
  step_playing(now)
  if Loops.build(PICTURE_TIME) then
    ui.dirty = true
  end
  Loops.finish_peaks(PICTURE_TIME)
  Library.step_export()
end

-- ---------------- In the background: sounds ----------------

local shown_sounds_version = -1

local function step_sound_search()
  Sounds.step(SEARCH_TIME)
  if Sounds.fault then
    ui.say("The search for sounds failed: " .. Sounds.fault:match("^[^\n]*"), true)
    Sounds.fault = nil
  end
  if Sounds.version ~= shown_sounds_version then
    shown_sounds_version = Sounds.version
    local is_first = Sounds.version == 1
    local is_unmarked = state.current.id ~= nil and Library.views.sounds.chosen == nil
    Library.show_current(is_unmarked or is_first)
    ui.dirty = true
  end
end

local last_saved = r.GetExtState(MESSAGES, "SettingSaved")

local function step_messages()
  -- a new track wants to show its instruments or effects
  local page = take_message("LibrarySounds")
  if page ~= "" then
    Library.show_for_new_track(page)
  end
  -- Command-F
  if take_message("LibrarySearch") ~= "" then
    ui.focus()
    Library.type_search()
    ui.dirty = true
  end
  -- a setting was saved elsewhere
  local saved = r.GetExtState(MESSAGES, "SettingSaved")
  if saved ~= last_saved then
    last_saved = saved
    Library.read_settings()
    Library.lists_changed()
  end
end

-- number of changes in the project so far, and when to look what the track plays, or nil
local change_count, look_time

local function show_another_track(track)
  state.track = track
  Library.forget_wanted()
  look_time = nil
  Library.read_sound()
  change_count = r.GetProjectStateChangeCount(0)
  Library.follow_track()
  Library.show_current(state.link)
  ui.dirty = true
end

-- Something was changed: looks again when it has been quiet for a moment. Reading the state of a
-- plug-in while it works is no good idea.
local function step_track_changes(now)
  local count = r.GetProjectStateChangeCount(0)
  if count ~= change_count then
    change_count = count
    look_time = now + QUIET_TIME
  elseif look_time and now > look_time then
    look_time = nil
    local id, name = state.current.id, state.current.name
    Library.read_sound()
    if state.current.id ~= id or state.current.name ~= name then
      Library.show_current(false)
    end
    ui.dirty = true
  end
end

-- Each time the panel runs.
local function step()
  local now = r.time_precise()
  step_loops(now)
  step_sound_search()
  Library.step_progress(now)
  Library.step_keyboard(now)
  step_messages()
  local loading = Library.step_loading(now)
  if loading then
    if loading == "loaded" then
      change_count = r.GetProjectStateChangeCount(0)
    end
    return
  end
  local track = Library.find_track()
  if track ~= state.track then
    show_another_track(track)
  else
    step_track_changes(now)
  end
end

-- What the panel shows beside its own state: when this text changes it is drawn again.
local function signature()
  local parts = {
    tostring(state.track),
    Sounds.version,
    Sounds.version == 0 and Sounds.scanning() or 0,
    r.GetToggleCommandState(ACTION_MEDIA_EXPLORER),
  }
  local function add(value)
    parts[#parts + 1] = value
  end
  if state.page == "loops" or state.page == "all" or state.page == "loc" then
    add(Loops.version == 0 and Loops.scanning() or 0)
    add(state.filters.tempo == "near" and Library.project_tempo() or 0)
  end
  if Library.is_track(state.track) then
    add(Library.track_name(state.track))
    add(r.GetMediaTrackInfo_Value(state.track, "I_CUSTOMCOLOR"))
    add(Library.track_symbol(state.track))
    add(r.TrackFX_GetCount(state.track))
    add(Sounds.place(state.track))
  end
  return table.concat(parts, " ")
end

-- ---------------- Start ----------------

Library.read_settings()
Library.read_effects()
Sounds.scan(true)
ui.run({
  name = "library",
  title = ui.look.library,
  command = "LIBRARY",
  w = 264,
  h = 900,
  dock = 2,
  draw = draw,
  signature = signature,
  key = handle_key,
  step = step,
})
