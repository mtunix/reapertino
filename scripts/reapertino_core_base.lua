-- The helpers that all parts of the commands share. reapertino_core.lua loads this file first and
-- hands the table "core" to every other part. Nothing in here is a command.
--
-- Words. The commands speak the language of Logic, REAPER's functions have their own:
--   region (in names and hints)   a media item. The code says item; a "project region" is REAPER's
--                                 coloured range
--   track stack                   a folder track
--   marquee                       razor edit areas
--   cycle, locators               repeat, and the start and end of REAPER's loop points
--   playhead                      the play position while playing, else the edit cursor
--   quarters                      a position in quarter notes from the start of the project
--                                 (REAPER: QN)
--   ppq                           a position in MIDI ticks from the start of the take
-- Numbers such as 1e-6 and 1e-9 next to a time are the room for rounding errors, in seconds.
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")

local core = {}

-- The two names under which REAPER keeps our texts (ExtState and ProjExtState).
-- SAVED: settings, and what belongs to a project
core.SAVED = "ReaPertino"
-- LIVE: notes between our scripts, only for this session of REAPER. The helper that runs in the
-- background (reapertino_control_bar_state.lua) reads and writes them, too
core.LIVE = "ReaPertinoLive"

core.SECTION_MIDI_EDITOR = 32060
core.SECTION_MIDI_EVENT_LIST = 32061

local LIVE = core.LIVE

-- REAPER's actions, by their names in its action list
local ACTION_TOGGLE_ITEM_GROUPING = 1156
local ACTION_TOGGLE_SNAPPING = 1157
local ACTION_RIPPLE_OFF = 40309
local ACTION_RIPPLE_PER_TRACK = 40310
local ACTION_RIPPLE_ALL_TRACKS = 40311
local ACTION_LINK_LOOP_TO_TIME_SELECTION = 40621
local ACTION_MOVE_ITEM_TO_CURSOR = 41205
local ACTION_TRIM_LEFT_EDGE_TO_CURSOR = 41305

-- loads another file of the scripts folder and returns what it returns
function core.load_script(name)
  return dofile(HERE .. name)
end

-- ---------------- The start of a command ----------------

-- the key, button or menu that started this script, as REAPER describes it. A key begins with "key"
local started_by

-- Every command begins here. reaper.defer: only with it does REAPER add no step "ReaScript: Run" of
-- its own, which would also throw Redo away.
-- set_action_options(3) belongs to it: a held key starts the script again while it still runs for
-- this moment, and REAPER would open its "task control" window. With 3 it ends the first run and
-- starts the next one, but does not tell that one about the key. So the first run leaves word.
function core.begin()
  started_by = select(8, r.get_action_context()) or ""
  if started_by == "" then
    started_by = r.GetExtState(LIVE, "again")
  end
  r.DeleteExtState(LIVE, "again", false)

  core.deselect_hidden_items()

  local finished = false
  r.set_action_options(3)
  r.defer(function()
    finished = true
  end)
  r.atexit(function()
    if not finished then
      r.SetExtState(LIVE, "again", started_by, false)
    end
  end)
end

-- false for a menu entry: that one means the regions, also while there is a marquee
function core.started_by_key()
  local source = started_by or select(8, r.get_action_context()) or ""
  return source:find("^key") ~= nil
end

-- ---------------- Actions of REAPER ----------------

local function run_action(id)
  r.Main_OnCommand(id, 0)
end
core.run_action = run_action

local function action_is_on(id)
  return r.GetToggleCommandState(id) == 1
end
core.action_is_on = action_is_on

-- the id of one of our own scripts, 0 when it is not in REAPER's action list. name: "LIBRARY"
function core.own_action(name)
  return r.NamedCommandLookup("_RSREAPERTINO_" .. name)
end

-- ---------------- Undo steps and hints ----------------

-- Runs change() as one undo step "ReaPertino: <name>". When it returns false, nothing was changed
-- and there is no step. The block is closed also when change() fails.
function core.undo_step(name, change)
  r.Undo_BeginBlock2(0)
  r.PreventUIRefresh(1)
  local ok, result = xpcall(change, debug.traceback)
  r.PreventUIRefresh(-1)
  r.UpdateArrange()
  if ok and result == false then
    r.Undo_EndBlock2(0, "", 0)
    return
  end
  r.Undo_EndBlock2(0, "ReaPertino: " .. name, -1)
  if not ok then
    error(result, 0)
  end
end

-- No step "ReaScript: Run" for a command that changes nothing in the project: REAPER adds none for a
-- script that is still there for a moment.
-- Not with an undo block without a name: its end looks for anything that is not in a step yet, makes
-- a step "(Unknown action)" of it and throws Redo away. The text of a track that was written back
-- (reapertino_track_stacks.lua) is such a thing
local function suppress_undo_step()
  r.defer(function() end)
end
core.suppress_undo_step = suppress_undo_step

-- runs fn() without an undo step: for windows, zoom, track heights and the selection
function core.without_undo_step(fn)
  r.PreventUIRefresh(1)
  local ok, result = xpcall(fn, debug.traceback)
  r.PreventUIRefresh(-1)
  suppress_undo_step()
  if not ok then
    error(result, 0)
  end
end

-- says beside the mouse why a command did nothing. The helper takes the hint away again after some
-- seconds
function core.show_hint(text)
  suppress_undo_step()
  local x, y = r.GetMousePosition()
  r.TrackCtl_SetToolTip(text, x + 12, y + 12, true)
  r.SetExtState(LIVE, "Tip", tostring(r.time_precise()), false)
end

-- ---------------- Tracks ----------------

function core.selected_tracks()
  local list = {}
  for i = 0, r.CountSelectedTracks(0) - 1 do
    list[#list + 1] = r.GetSelectedTrack(0, i)
  end
  return list
end

local function all_tracks()
  local list = {}
  for i = 0, r.CountTracks(0) - 1 do
    list[#list + 1] = r.GetTrack(0, i)
  end
  return list
end
core.all_tracks = all_tracks

-- 1 for the first track. As an index for GetTrack it is the track below
function core.track_number(track)
  return math.floor(r.GetMediaTrackInfo_Value(track, "IP_TRACKNUMBER"))
end

-- the track that was touched last, else the first selected one, else the first
function core.focused_track()
  local track = r.GetLastTouchedTrack()
  if track and track ~= r.GetMasterTrack(0) then
    return track
  end
  return r.GetSelectedTrack(0, 0) or r.GetTrack(0, 0)
end

-- the focused track when it is selected, else the first selected one or nil. For commands that change
-- the track: nobody expects that of one that is not selected
function core.focused_selected_track()
  local track = core.focused_track()
  return track and r.IsTrackSelected(track) and track or r.GetSelectedTrack(0, 0)
end

-- a track in a closed stack is not hidden, as in Select All
function core.track_not_hidden(track)
  return r.GetMediaTrackInfo_Value(track, "B_SHOWINTCP") > 0
end

-- in the track list, and not inside a closed stack
function core.track_can_be_seen(track)
  if not r.IsTrackVisible(track, false) then
    return false
  end
  local stack = r.GetParentTrack(track)
  while stack do
    if r.GetMediaTrackInfo_Value(stack, "I_FOLDERCOMPACT") == 2 then
      return false
    end
    stack = r.GetParentTrack(stack)
  end
  return true
end

-- ---------------- Items (regions) ----------------

local function item_start(item)
  return r.GetMediaItemInfo_Value(item, "D_POSITION")
end
core.item_start = item_start

local function item_length(item)
  return r.GetMediaItemInfo_Value(item, "D_LENGTH")
end
core.item_length = item_length

function core.item_end(item)
  return item_start(item) + item_length(item)
end

local function item_locked(item)
  return math.floor(r.GetMediaItemInfo_Value(item, "C_LOCK")) & 1 == 1
end
core.item_locked = item_locked

-- regions in track alternatives that are not shown are not there for any command
local hidden_regions = core.load_script("reapertino_hidden_regions.lua")
local item_hidden = hidden_regions.is_hidden
core.item_hidden = item_hidden
core.deselect_hidden_items = hidden_regions.deselect

-- by track when there are many, because GetSelectedMediaItem gets slow with thousands
local function selected_items()
  local list = {}
  local count = r.CountSelectedMediaItems(0)
  if count == 0 then
    return list
  end
  if count < 50 then
    for i = 0, count - 1 do
      local item = r.GetSelectedMediaItem(0, i)
      if not item_hidden(item) then
        list[#list + 1] = item
      end
    end
    return list
  end
  for i = 0, r.CountTracks(0) - 1 do
    local track = r.GetTrack(0, i)
    for k = 0, r.CountTrackMediaItems(track) - 1 do
      local item = r.GetTrackMediaItem(track, k)
      if r.IsMediaItemSelected(item) and not item_hidden(item) then
        list[#list + 1] = item
      end
    end
  end
  return list
end
core.selected_items = selected_items

-- Is a region selected that REAPER's own actions work on? They take no notice of a selected one on a
-- hidden track. Some then act as if nothing was selected, and cut the regions of all tracks
function core.has_selection_for_actions()
  for _, item in ipairs(selected_items()) do
    if core.track_not_hidden(r.GetMediaItem_Track(item)) then
      return true
    end
  end
  return false
end

function core.unlocked_selected_items()
  local list = {}
  for _, item in ipairs(selected_items()) do
    if not item_locked(item) then
      list[#list + 1] = item
    end
  end
  return list
end

function core.items_on_track(track)
  local list = {}
  for i = 0, r.CountTrackMediaItems(track) - 1 do
    local item = r.GetTrackMediaItem(track, i)
    if not item_hidden(item) then
      list[#list + 1] = item
    end
  end
  return list
end

-- Can this item be a neighbour of the other one on their track? Not in another lane: these lie above
-- each other on purpose, as takes or as track alternatives that are shown
local function is_in_lane_of(item, other)
  local FIXED_LANES = 2
  return r.GetMediaTrackInfo_Value(r.GetMediaItem_Track(item), "I_FREEMODE") ~= FIXED_LANES
    or r.GetMediaItemInfo_Value(item, "I_FIXEDLANE")
      == r.GetMediaItemInfo_Value(other, "I_FIXEDLANE")
end
core.is_in_lane_of = is_in_lane_of

-- the items on the track of this one that lie in the same lane, itself too
function core.items_in_lane_of(item)
  local list = {}
  for _, other in ipairs(core.items_on_track(r.GetMediaItem_Track(item))) do
    if is_in_lane_of(other, item) then
      list[#list + 1] = other
    end
  end
  return list
end

-- the items on this track, without those in lanes that do not play. All when none plays
function core.items_heard(track)
  local all, heard = core.items_on_track(track), {}
  for _, item in ipairs(all) do
    -- a track without lanes says 1
    if r.GetMediaItemInfo_Value(item, "C_LANEPLAYS") > 0 then
      heard[#heard + 1] = item
    end
  end
  return #heard > 0 and heard or all
end

-- the next (1) or previous (-1) item on the same track and in the same lane, or nil
function core.neighbour_item(item, direction)
  local track = r.GetMediaItem_Track(item)
  local index = math.floor(r.GetMediaItemInfo_Value(item, "IP_ITEMNUMBER"))
  local neighbour
  repeat
    index = index + direction
    neighbour = index >= 0 and r.GetTrackMediaItem(track, index) or nil
  until not neighbour or not item_hidden(neighbour) and is_in_lane_of(neighbour, item)
  return neighbour
end

-- The unlocked items that are grouped with the ones in the list, but are not in it themselves:
-- {[item of the list] = {its partners}}. Empty when REAPER's item grouping is off.
local function group_partners(list)
  local partners = {}
  if not action_is_on(ACTION_TOGGLE_ITEM_GROUPING) then
    return partners
  end
  local first_of_group = {}
  local in_list = {}
  for _, item in ipairs(list) do
    local group = r.GetMediaItemInfo_Value(item, "I_GROUPID")
    in_list[item] = true
    if group > 0 and not first_of_group[group] then
      first_of_group[group] = item
      partners[item] = {}
    end
  end
  if not next(first_of_group) then
    return partners
  end
  for i = 0, r.CountMediaItems(0) - 1 do
    local item = r.GetMediaItem(0, i)
    local first = first_of_group[r.GetMediaItemInfo_Value(item, "I_GROUPID")]
    if first and not in_list[item] and not item_locked(item) and not item_hidden(item) then
      table.insert(partners[first], item)
    end
  end
  return partners
end
core.group_partners = group_partners

-- the items of the list and all that are grouped with them
function core.with_group(list)
  local all = { table.unpack(list) }
  for _, partners in pairs(group_partners(list)) do
    for _, item in ipairs(partners) do
      all[#all + 1] = item
    end
  end
  return all
end

-- ---------------- Selection, focus and marquee ----------------

-- cut, copy and delete follow the last click; this points them at the items
function core.focus_arrange()
  r.SetCursorContext(1, nil)
end

-- first start and last end of all marquee areas, or nil
function core.marquee_range()
  local first, last
  for _, track in ipairs(all_tracks()) do
    local _, areas = r.GetSetMediaTrackInfo_String(track, "P_RAZOREDITS", "", false)
    for from, to in areas:gmatch('([%d%.]+) ([%d%.]+) "[^"]*"') do
      from, to = tonumber(from), tonumber(to)
      first = math.min(first or from, from)
      last = math.max(last or to, to)
    end
  end
  return first, last
end

-- For commands after which REAPER drops the marquee: when it does that itself, it makes a step
-- "Clear razor edits"
local function clear_marquee()
  for i = 0, r.CountTracks(0) - 1 do
    local track = r.GetTrack(0, i)
    if select(2, r.GetSetMediaTrackInfo_String(track, "P_RAZOREDITS_EXT", "", false)) ~= "" then
      r.GetSetMediaTrackInfo_String(track, "P_RAZOREDITS_EXT", "", true)
    end
  end
end
core.clear_marquee = clear_marquee

local function select_only_items(list)
  clear_marquee()
  r.SelectAllMediaItems(0, false)
  for _, item in ipairs(list) do
    r.SetMediaItemSelected(item, true)
  end
end
core.select_only_items = select_only_items

-- first start and last end of these items, or nil without any
function core.items_range(list)
  local first, last
  for _, item in ipairs(list) do
    local from = item_start(item)
    local to = from + item_length(item)
    first = math.min(first or from, from)
    last = math.max(last or to, to)
  end
  return first, last
end

-- ---------------- Time, bars and quarter notes ----------------

function core.is_playing()
  return r.GetPlayState() & 1 == 1
end

function core.is_recording()
  return r.GetPlayState() & 4 == 4
end

function core.playhead()
  if r.GetPlayState() & 1 == 1 then
    return r.GetPlayPosition()
  end
  return r.GetCursorPosition()
end

-- number and start time of the bar that holds this time
local function bar_at(time)
  local _, bar = r.TimeMap2_timeToBeats(0, time + 1e-7)
  return bar, r.TimeMap2_beatsToTime(0, 0, bar)
end
core.bar_at = bar_at

local function bar_start(bar)
  return r.TimeMap2_beatsToTime(0, 0, bar)
end
core.bar_start = bar_start

-- the bar line that is nearest to this time
function core.nearest_bar_line(time)
  local bar, this = bar_at(time)
  local next_line = bar_start(bar + 1)
  if time - this < next_line - time then
    return this
  end
  return next_line
end

function core.time_to_quarters(time)
  return r.TimeMap2_timeToQN(0, time)
end

function core.quarters_to_time(quarters)
  return r.TimeMap2_QNToTime(0, quarters)
end

-- REAPER's commands work at the edit cursor. While playing, Logic's playhead is somewhere else: the
-- cursor goes there for a moment, the sound goes on
function core.with_cursor_at_playhead(fn)
  if r.GetPlayState() & 1 == 0 then
    return fn()
  end
  local cursor = r.GetCursorPosition()
  r.SetEditCurPos2(0, r.GetPlayPosition(), false, false)
  local result = fn()
  r.SetEditCurPos2(0, cursor, false, false)
  return result
end

-- ---------------- Cycle and locators ----------------

local function locators()
  local left, right = r.GetSet_LoopTimeRange2(0, false, true, 0, 0, false)
  return left, right
end
core.locators = locators

local function set_time_selection(from, to)
  r.GetSet_LoopTimeRange2(0, true, false, from, to, false)
end
core.set_time_selection = set_time_selection

function core.set_locators(left, right)
  if right <= left then
    return
  end
  -- for the helper: this is no drag in the ruler
  r.SetExtState(LIVE, "Locators", tostring(r.time_precise()), false)
  r.GetSet_LoopTimeRange2(0, true, true, left, right, false)
  if action_is_on(ACTION_LINK_LOOP_TO_TIME_SELECTION) then
    set_time_selection(left, right)
  end
end

-- Runs fn() with the cycle range as time selection, also when REAPER does not link the two. Returns
-- what fn() returns, false without a cycle range
function core.with_cycle_as_time_selection(fn)
  local left, right = locators()
  if right <= left then
    return false
  end
  -- linked: set again afterwards. Cutting a section clears the range, Logic keeps the locators
  if action_is_on(ACTION_LINK_LOOP_TO_TIME_SELECTION) then
    set_time_selection(left, right)
    local result = fn()
    set_time_selection(left, right)
    return result
  end
  local old_from, old_to = r.GetSet_LoopTimeRange2(0, false, false, 0, 0, false)
  set_time_selection(left, right)
  local result = fn()
  set_time_selection(old_from, old_to)
  return result
end

-- ---------------- Moving one item with REAPER's own commands ----------------

local function without_ripple(fn)
  local per_track = action_is_on(ACTION_RIPPLE_PER_TRACK)
  local all = action_is_on(ACTION_RIPPLE_ALL_TRACKS)
  if not (per_track or all) then
    return fn()
  end
  run_action(ACTION_RIPPLE_OFF)
  local ok, result = xpcall(fn, debug.traceback)
  run_action(all and ACTION_RIPPLE_ALL_TRACKS or ACTION_RIPPLE_PER_TRACK)
  if not ok then
    error(result, 0)
  end
  return result
end
core.without_ripple = without_ripple

-- runs an action on this item alone, with the edit cursor at the given time: without its group and
-- without ripple editing. The selection changes
local function run_action_on_item(item, time, action)
  local group = r.GetMediaItemInfo_Value(item, "I_GROUPID")
  local cursor = r.GetCursorPosition()
  r.SetMediaItemInfo_Value(item, "I_GROUPID", 0)
  select_only_items({ item })
  r.SetEditCurPos2(0, time, false, false)
  without_ripple(function()
    run_action(action)
  end)
  r.SetEditCurPos2(0, cursor, false, false)
  r.SetMediaItemInfo_Value(item, "I_GROUPID", group)
end

-- the item starts at this time, its sound stays where it is. With REAPER's own trim: takes, their
-- automation, stretch markers and the snap point all fit afterwards
function core.trim_item_start(item, time)
  run_action_on_item(item, time, ACTION_TRIM_LEFT_EDGE_TO_CURSOR)
end

-- With REAPER's own move: the automation of the track goes along (menu Drag), and over a change of
-- tempo the item keeps its beats
function core.move_item(item, time)
  if math.abs(time - item_start(item)) < 1e-9 then
    return
  end
  -- REAPER would put the snap point there, not the start
  local snap_offset = r.GetMediaItemInfo_Value(item, "D_SNAPOFFSET")
  r.SetMediaItemInfo_Value(item, "D_SNAPOFFSET", 0)
  run_action_on_item(item, time, ACTION_MOVE_ITEM_TO_CURSOR)
  r.SetMediaItemInfo_Value(item, "D_SNAPOFFSET", snap_offset)
end

-- ---------------- The place of the mouse ----------------

-- The time under the mouse, how long one pixel is, and the mouse itself. For scripts that run at a
-- click. snap: to the grid, when snapping is on
function core.time_at_mouse(snap)
  local x, y = r.GetMousePosition()
  local time, next_pixel = r.GetSet_ArrangeView2(0, false, x, x + 1, 0, 0)
  time = math.max(0, time)
  local pixel = next_pixel - time
  if snap and action_is_on(ACTION_TOGGLE_SNAPPING) then
    time = r.SnapToGrid(0, time)
  end
  return time, pixel, x, y
end

-- Time and track where the mouse was when the right-click menu opened, or nil. The helper notes the
-- place, because the mouse is somewhere else when an entry of the menu is chosen
function core.place_of_menu()
  local x, y = r.GetExtState(LIVE, "Mouse"):match("^(-?%d+) (-?%d+)$")
  if not x then
    return
  end
  x, y = math.tointeger(tonumber(x)), math.tointeger(tonumber(y))
  local time = r.GetSet_ArrangeView2(0, false, x, x + 1, 0, 0)
  return math.max(0, time), (r.GetTrackFromPoint(x, y))
end

-- ---------------- MIDI ----------------

-- The take and the window of the piano roll or the event list, when the command was started there.
-- section: the section of the action list that REAPER has started the script from. nil in the
-- arrange window
function core.midi_take(section)
  if section == core.SECTION_MIDI_EDITOR or section == core.SECTION_MIDI_EVENT_LIST then
    local editor = r.MIDIEditor_GetActive()
    return editor and r.MIDIEditor_GetTake(editor), editor
  end
end

-- all notes of a take, by their start: {index, selected, muted, from, to (both in ppq), channel,
-- pitch, velocity}
function core.read_notes(take)
  local list = {}
  local _, count = r.MIDI_CountEvts(take)
  for i = 0, count - 1 do
    local _, selected, muted, from, to, channel, pitch, velocity = r.MIDI_GetNote(take, i)
    list[#list + 1] = {
      index = i,
      selected = selected,
      muted = muted,
      from = from,
      to = to,
      channel = channel,
      pitch = pitch,
      velocity = velocity,
    }
  end
  return list
end

-- ---------------- A key that is held down ----------------

-- A held key starts the command again: first after half a second or a little more, then many times
-- a second. The clock alone does not tell these calls from single presses: a busy machine gets them
-- seconds late and all together. So the script stays for a while and counts the calm time: the
-- turns of REAPER's loop without a pause between them, in which another call would have arrived.
-- (All times in seconds.)
local CALM_KEY_IS_UP = 0.8 -- as long without a call: the key is up, the next call is a press
local CALM_NO_REPEAT = 0.12 -- repeats follow each other faster than this
local CALM_BEFORE_FIRST_REPEAT = { 0.47, 0.7 }
local LONGEST_WATCH = 10
local LONGEST_WAIT = 2
local LONGEST_TURN = 0.1 -- a longer turn is a pause and does not count as calm

-- What is this call? last_kind and calm: what the call before left behind
local function kind_of_call(last_kind, calm)
  if last_kind == "wait" or last_kind == "repeat" and calm < CALM_NO_REPEAT then
    return "repeat"
  end
  -- the first repeat comes alone
  if
    last_kind == "press"
    and calm > CALM_BEFORE_FIRST_REPEAT[1]
    and calm < CALM_BEFORE_FIRST_REPEAT[2]
  then
    return "repeat"
  end
  -- a second press, or a repeat that came late: then the next one follows at once
  return "wait"
end

-- Runs fn() once for a key that is held down, and once for every single press. name: a key of its
-- own for each command. A call that comes early ends this script (see core.begin) and finds what it
-- has noted:
--   when this call came, when it was last alive, its kind, the calm time so far
--   kind: "press" (fn has run), "repeat" (did nothing) or "wait" (not decided yet)
function core.once_per_press(name, fn)
  local call_time = r.time_precise()
  local _, last_alive, last_kind, calm = r.GetExtState(LIVE, name)
    :match("^(%S+) (%S+) (%a+) (%S+)$")
  last_alive, calm = tonumber(last_alive) or -99, tonumber(calm) or 9

  local kind
  if calm >= CALM_KEY_IS_UP or call_time - last_alive > LONGEST_WATCH or call_time < last_alive then
    -- a menu or another script repeats nothing
    if not core.started_by_key() then
      fn()
      return
    end
    kind = "press"
  else
    kind = kind_of_call(last_kind, calm)
  end

  local call_id = string.format("%.6f", call_time)
  local last_turn = call_time
  calm = 0

  local function note()
    local text = string.format("%s %.6f %s %.4f", call_id, r.time_precise(), kind, calm)
    r.SetExtState(LIVE, name, text, false)
  end

  local function watch()
    -- another call has taken over
    if r.GetExtState(LIVE, name):match("^%S+") ~= call_id then
      return
    end
    local now = r.time_precise()
    if now - last_turn < LONGEST_TURN then
      calm = calm + now - last_turn
    end
    last_turn = now
    if kind == "wait" and (calm >= CALM_NO_REPEAT or now - call_time > LONGEST_WAIT) then
      kind = "press"
      note()
      fn()
      last_turn = r.time_precise()
    end
    if now - call_time > LONGEST_WATCH then
      calm = 9
    end
    note()
    if calm < CALM_KEY_IS_UP then
      r.defer(watch)
    end
  end

  if kind == "press" then
    fn()
    last_turn = r.time_precise()
  end
  note()
  r.defer(watch)
end

-- a helper that does not exist, or that a part wants before the part that adds it: say so at once
return setmetatable(core, {
  __index = function(_, name)
    error('reapertino_core: there is no shared helper "' .. tostring(name) .. '"', 2)
  end,
})
