-- Tracks: new, delete, rename, solo, hide, heights, track stacks, track icons and the tuner. Part
-- of reapertino_core.lua. The window "New Tracks" (reapertino_newtracks.lua) uses NEW, add_track,
-- dress_track, stack_end, closed_stack and open_library, too.
--
-- A track stack is a folder track. I_FOLDERDEPTH is 1 for the stack itself, 0 for a track inside,
-- and below 0 for the last track in it: -1 when one stack ends there, -2 when two end.
local L, core = ...
local r = reaper

local SAVED = core.SAVED
local run_action, undo_step, without_undo_step =
  core.run_action, core.undo_step, core.without_undo_step
local all_tracks, selected_tracks, track_number =
  core.all_tracks, core.selected_tracks, core.track_number
local track_can_be_seen, focused_track = core.track_can_be_seen, core.focused_track

local ACTION_INSERT_TRACK = 40001
local ACTION_REMOVE_TRACKS = 40005
local ACTION_DUPLICATE_TRACKS = 40062
local ACTION_UNSOLO_ALL = 40340
local ACTION_RENAME_LAST_TOUCHED_TRACK = 40696
local ACTION_SCROLL_TO_SELECTED_TRACKS = 40913
local ACTION_TOUCH_FIRST_SELECTED_TRACK = 40914
local ACTION_MOVE_TRACKS_TO_NEW_FOLDER = 42785

-- the colours of new tracks, as in Logic
local COLOUR_AUDIO = { 52, 120, 212 }
local COLOUR_INSTRUMENT = { 58, 166, 85 }

local FOLDER_CLOSED = 2 -- I_FOLDERCOMPACT
local INPUT_ALL_MIDI = 4096 | 63 << 5 -- I_RECINPUT: every keyboard, every channel
local INPUT_EFFECT = 0x1000000 -- added to the index of a plug-in among the input effects

-- ---------------- Solo ----------------

-- Option-S: no solo left; the next press brings the same solos back
function L.clear_recall_solo()
  undo_step("Clear/recall solo", function()
    local solos = {}
    for _, track in ipairs(all_tracks()) do
      local solo = r.GetMediaTrackInfo_Value(track, "I_SOLO")
      if solo > 0 then
        solos[#solos + 1] = r.GetTrackGUID(track) .. "=" .. math.floor(solo)
      end
    end
    if #solos > 0 then
      r.SetProjExtState(0, SAVED, "solo", table.concat(solos, " "))
      run_action(ACTION_UNSOLO_ALL)
      return
    end

    local _, remembered = r.GetProjExtState(0, SAVED, "solo")
    local changed = false
    for _, track in ipairs(all_tracks()) do
      local guid_pattern = r.GetTrackGUID(track):gsub("%p", "%%%0")
      local solo = remembered:match(guid_pattern .. "=(%d+)")
      if solo then
        r.SetMediaTrackInfo_Value(track, "I_SOLO", tonumber(solo))
        changed = true
      end
    end
    return changed
  end)
end

-- solo for the tracks of the selected regions, and no other. When it is like that already: solo off
function L.solo_selected()
  undo_step("Solo tracks of selected regions", function()
    local wanted = {}
    for _, item in ipairs(core.selected_items()) do
      wanted[r.GetMediaItem_Track(item)] = true
    end
    local function is_solo(track)
      return r.GetMediaTrackInfo_Value(track, "I_SOLO") > 0
    end

    local already_so, any_solo = true, false
    for _, track in ipairs(all_tracks()) do
      any_solo = any_solo or is_solo(track)
      if is_solo(track) ~= (wanted[track] or false) then
        already_so = false
      end
    end
    if not any_solo and not next(wanted) then
      return false
    end
    if already_so then
      wanted = {}
    end
    for _, track in ipairs(all_tracks()) do
      local solo = wanted[track] or false
      if is_solo(track) ~= solo then
        r.SetMediaTrackInfo_Value(track, "I_SOLO", solo and 2 or 0)
      end
    end
  end)
end

-- ---------------- New tracks ----------------

-- the highest number in names like "Audio 3", 0 without any
local function highest_number(word)
  local highest = 0
  for _, track in ipairs(all_tracks()) do
    local _, name = r.GetTrackName(track)
    highest = math.max(highest, tonumber(name:match("^" .. word .. " (%d+)$") or 0))
  end
  return highest
end

-- a new track gets a name and a colour as in Logic: "Audio 1" is blue, "Inst 1" is green
function L.dress_track(track, is_instrument)
  local word = is_instrument and "Inst" or "Audio"
  local colour = is_instrument and COLOUR_INSTRUMENT or COLOUR_AUDIO
  local name = word .. " " .. math.floor(highest_number(word) + 1)
  r.GetSetMediaTrackInfo_String(track, "P_NAME", name, true)
  r.SetTrackColor(track, r.ColorToNative(table.unpack(colour)))
  r.SetMediaTrackInfo_Value(track, "I_RECMON", is_instrument and 1 or 0)
end

-- the kinds of new tracks, with the names of their undo steps
L.NEW = {
  inst = "New software instrument track",
  midi = "New external MIDI track",
  audio = "New audio track",
}

-- the last track of a closed stack, and how many stacks end with it besides this one
function L.stack_end(stack)
  local last = stack
  local index = track_number(stack)
  local open_stacks = 1
  while open_stacks > 0 and r.GetTrack(0, index) do
    last = r.GetTrack(0, index)
    open_stacks = open_stacks + r.GetMediaTrackInfo_Value(last, "I_FOLDERDEPTH")
    index = index + 1
  end
  return last, math.floor(math.max(0, -open_stacks))
end

function L.closed_stack(track)
  return r.GetMediaTrackInfo_Value(track, "I_FOLDERDEPTH") == 1
    and r.GetMediaTrackInfo_Value(track, "I_FOLDERCOMPACT") == FOLDER_CLOSED
end

-- a track below this one, or below the whole stack when this one is a closed stack
local function insert_track_below(above)
  local is_closed_stack = L.closed_stack(above)
  if is_closed_stack then
    above = L.stack_end(above)
  end
  local index = track_number(above)
  local depth = r.GetMediaTrackInfo_Value(above, "I_FOLDERDEPTH")
  r.InsertTrackAtIndex(index, true)
  local track = r.GetTrack(0, index)
  r.SetOnlyTrackSelected(track)
  -- below the last track of a stack: the new one is the last one now
  if depth < 0 and not is_closed_stack then
    r.SetMediaTrackInfo_Value(above, "I_FOLDERDEPTH", 0)
    r.SetMediaTrackInfo_Value(track, "I_FOLDERDEPTH", depth)
  end
  return track
end

-- REAPER puts it below the track that was touched last, Logic below the selected one
local function insert_track_below_selected()
  if r.CountSelectedTracks(0) > 0 and not r.IsTrackSelected(focused_track()) then
    run_action(ACTION_TOUCH_FIRST_SELECTED_TRACK)
  end
  run_action(ACTION_INSERT_TRACK)
  return r.GetSelectedTrack(0, 0)
end

-- Makes the track without an undo step, also for the New Tracks window. kind: a key of L.NEW.
-- below: goes below this track, as REAPER's action would put it. That action leaves a step of its
-- own even in a block without a name, and the window needs several rounds for one step. false: the
-- project has no track yet. nil: below the selected track, with REAPER's action
function L.add_track(kind, below)
  local track
  if below then
    track = insert_track_below(below)
  elseif below == false then
    r.InsertTrackAtIndex(0, true)
    track = r.GetTrack(0, 0)
    r.SetOnlyTrackSelected(track)
  else
    track = insert_track_below_selected()
    if not track then
      return
    end
  end
  L.dress_track(track, kind ~= "audio")
  if kind ~= "audio" then
    -- plays from every MIDI keyboard while it is selected
    r.SetMediaTrackInfo_Value(track, "I_RECINPUT", INPUT_ALL_MIDI)
    r.SetMediaTrackInfo_Value(track, "I_RECMODE", 0)
    -- in this order, arming switches the automatic off
    r.SetMediaTrackInfo_Value(track, "I_RECARM", 1)
    r.SetMediaTrackInfo_Value(track, "B_AUTO_RECARM", 1)
  end
  return track
end

function L.new_track(kind)
  undo_step(L.NEW[kind], function()
    L.add_track(kind)
  end)
  -- its sound comes from the Library
  if kind == "inst" then
    L.open_library()
  end
end

-- the new track sounds as loud as the old one at the playhead, not at the fader below its
-- automation
local function remove_contents(track)
  local faders = core.faders_at_playhead(track)
  for i = r.CountTrackMediaItems(track) - 1, 0, -1 do
    r.DeleteTrackMediaItem(track, r.GetTrackMediaItem(track, i))
  end
  core.load_script("reapertino_alternatives.lua").forget(track)
  for i = 0, r.CountTrackEnvelopes(track) - 1 do
    local envelope = r.GetTrackEnvelope(track, i)
    core.empty_envelope(envelope)
    core.set_envelope_flag(envelope, "ACTIVE", false)
    core.set_envelope_flag(envelope, "VISIBLE", false)
  end
  r.GetSetMediaTrackInfo_String(track, core.FADERS_KEY, "", true)
  for parameter, value in pairs(faders) do
    r.SetMediaTrackInfo_Value(track, parameter, value)
  end
end

-- Command-D: same channel strip and settings, no regions, no automation
function L.duplicate_track_empty()
  if r.CountSelectedTracks(0) == 0 then
    return
  end
  undo_step("New track with duplicate settings", function()
    local was_there = {}
    for _, track in ipairs(all_tracks()) do
      was_there[track] = true
    end
    run_action(ACTION_DUPLICATE_TRACKS)
    -- several, when a stack brings its subtracks along
    for _, track in ipairs(all_tracks()) do
      if not was_there[track] then
        remove_contents(track)
      end
    end
    r.TrackList_AdjustWindows(false)
  end)
end

-- ---------------- Delete, rename, input monitoring ----------------

-- When the selected tracks were deleted or hidden: selects the track that follows this place
-- (number), else the one before. Never one that you cannot see: the next Delete would take it
local function select_neighbour(number)
  local tracks = all_tracks()
  local neighbour
  for i = number, #tracks do
    if track_can_be_seen(tracks[i]) then
      neighbour = tracks[i]
      break
    end
  end
  if not neighbour then
    for i = math.min(number - 1, #tracks), 1, -1 do
      if track_can_be_seen(tracks[i]) then
        neighbour = tracks[i]
        break
      end
    end
  end
  if neighbour then
    r.SetOnlyTrackSelected(neighbour)
    run_action(ACTION_TOUCH_FIRST_SELECTED_TRACK)
  end
end

local function same_tracks(a, b)
  if #a ~= #b then
    return false
  end
  for i, track in ipairs(a) do
    if track ~= b[i] then
      return false
    end
  end
  return true
end

function L.delete_tracks()
  local tracks = selected_tracks()
  if #tracks == 0 then
    return
  end
  core.once_per_press("DeleteTracks", function()
    -- another track was clicked in the meantime
    if not same_tracks(selected_tracks(), tracks) then
      return
    end
    undo_step("Delete tracks", function()
      local number = track_number(tracks[1])
      run_action(ACTION_REMOVE_TRACKS)
      if r.CountSelectedTracks(0) == 0 then
        select_neighbour(number)
      end
    end)
  end)
end

-- REAPER renames the track that was touched last, and that is not always the selected one: a
-- duplicate, for example
function L.rename_track()
  if r.CountSelectedTracks(0) == 0 then
    return
  end
  -- only when needed: the action can leave an undo step of its own, and Redo is lost
  if not r.IsTrackSelected(r.GetLastTouchedTrack() or r.GetMasterTrack(0)) then
    without_undo_step(function()
      run_action(ACTION_TOUCH_FIRST_SELECTED_TRACK)
    end)
  end
  run_action(ACTION_RENAME_LAST_TOUCHED_TRACK)
end

-- the first selected track decides
function L.toggle_monitor()
  undo_step("Toggle input monitoring", function()
    local tracks = selected_tracks()
    if #tracks == 0 then
      return false
    end
    local monitor = r.GetMediaTrackInfo_Value(tracks[1], "I_RECMON") > 0 and 0 or 1
    for _, track in ipairs(tracks) do
      r.SetMediaTrackInfo_Value(track, "I_RECMON", monitor)
    end
  end)
end

-- ---------------- Track stacks ----------------

-- the new stack gets a name and the colour of its first track, and is selected
function L.create_stack()
  local first = r.GetSelectedTrack(0, 0)
  if not first then
    return
  end
  undo_step("Create track stack", function()
    local old_parent = r.GetParentTrack(first)
    run_action(ACTION_MOVE_TRACKS_TO_NEW_FOLDER)
    local stack = r.GetParentTrack(first)
    if not stack or stack == old_parent then
      return
    end
    local _, name = r.GetSetMediaTrackInfo_String(stack, "P_NAME", "", false)
    if name == "" then
      name = "Stack " .. math.floor(highest_number("Stack") + 1)
      r.GetSetMediaTrackInfo_String(stack, "P_NAME", name, true)
    end
    local colour = r.GetTrackColor(first)
    if colour ~= 0 and r.GetTrackColor(stack) == 0 then
      r.SetTrackColor(stack, colour)
    end
    -- nothing to monitor: a stack has no input
    r.SetMediaTrackInfo_Value(stack, "I_RECMON", 0)
    r.SetOnlyTrackSelected(stack)
    run_action(ACTION_TOUCH_FIRST_SELECTED_TRACK)
  end)
end

-- the selected stacks; for a track inside a stack: the stack around it
local function selected_stacks()
  local stacks, seen = {}, {}
  for _, track in ipairs(selected_tracks()) do
    local stack = track
    if r.GetMediaTrackInfo_Value(track, "I_FOLDERDEPTH") ~= 1 then
      stack = r.GetParentTrack(track)
    end
    if stack and not seen[stack] then
      seen[stack] = true
      stacks[#stacks + 1] = stack
    end
  end
  return stacks
end

-- opens or closes the selected stacks
function L.stack(open)
  without_undo_step(function()
    core.load_script("reapertino_track_stacks.lua").set(selected_stacks(), open)
  end)
end

-- Follow Track Stacks on or off: see reapertino_track_stacks.lua
function L.follow_stacks()
  without_undo_step(core.load_script("reapertino_track_stacks.lua").switch)
end

-- the stack track goes away, its children stay (one level). A stack with regions of its own becomes
-- a normal track
function L.flatten_stack()
  undo_step("Flatten stack", function()
    local changed = false
    for _, stack in ipairs(selected_stacks()) do
      local stack_depth = r.GetTrackDepth(stack)
      local index = track_number(stack)
      local last
      local track = r.GetTrack(0, index)
      while track and r.GetTrackDepth(track) > stack_depth do
        last = track
        index = index + 1
        track = r.GetTrack(0, index)
      end
      -- read before the stack is changed: REAPER corrects it then
      local last_depth = last and r.GetMediaTrackInfo_Value(last, "I_FOLDERDEPTH")
      r.SetMediaTrackInfo_Value(stack, "I_FOLDERDEPTH", 0)
      if last then
        r.SetMediaTrackInfo_Value(last, "I_FOLDERDEPTH", last_depth + 1)
      end
      if r.CountTrackMediaItems(stack) == 0 and last then
        r.DeleteTrack(stack)
      end
      changed = true
    end
    return changed
  end)
end

-- ---------------- Hide ----------------

-- Control-H marks tracks and hides them, H shows or hides all marked tracks, Control-Shift-H
-- forgets the marks. The marks are the GUIDs of the tracks in one text, kept in the project
-- ("hidden").

local function set_track_visible(track, visible)
  r.SetMediaTrackInfo_Value(track, "B_SHOWINTCP", visible)
  r.SetMediaTrackInfo_Value(track, "B_SHOWINMIXER", visible)
end

local function read_hidden_marks()
  local _, marks = r.GetProjExtState(0, SAVED, "hidden")
  return marks
end

local function mark_and_hide_selected()
  local marks = read_hidden_marks()
  local tracks = selected_tracks()
  for _, track in ipairs(tracks) do
    local guid = r.GetTrackGUID(track)
    if not marks:find(guid, 1, true) then
      marks = marks .. guid
    end
    set_track_visible(track, 0)
  end
  r.SetProjExtState(0, SAVED, "hidden", marks)
  return #tracks > 0
end

local function show_all_and_forget_marks()
  local changed = false
  for _, track in ipairs(all_tracks()) do
    changed = changed
      or r.GetMediaTrackInfo_Value(track, "B_SHOWINTCP") == 0
      or r.GetMediaTrackInfo_Value(track, "B_SHOWINMIXER") == 0
    set_track_visible(track, 1)
  end
  r.SetProjExtState(0, SAVED, "hidden", "")
  return changed
end

-- shows the marked tracks when one of them is hidden, else hides them all
local function toggle_marked_tracks()
  local marks = read_hidden_marks()
  local marked = {}
  local visible = 0
  for _, track in ipairs(all_tracks()) do
    if marks:find(r.GetTrackGUID(track), 1, true) then
      marked[#marked + 1] = track
      if r.GetMediaTrackInfo_Value(track, "B_SHOWINTCP") == 0 then
        visible = 1
      end
    end
  end
  for _, track in ipairs(marked) do
    set_track_visible(track, visible)
  end
  return #marked > 0
end

-- what a track can share with its group, as leader or follower. The inspector uses the first three,
-- the others come from REAPER's window for groups
local GROUPED = {
  "VOLUME",
  "MUTE",
  "SOLO",
  "PAN",
  "WIDTH",
  "RECARM",
  "POLARITY",
  "AUTOMODE",
  "VOLUME_VCA",
  "MEDIA_EDIT",
}

local function tracks_of_group(group)
  local bit = 1 << (group - 1)
  local members = {}
  for _, track in ipairs(all_tracks()) do
    local bits = 0
    for _, property in ipairs(GROUPED) do
      bits = bits
        | r.GetSetTrackGroupMembership(track, property .. "_LEAD", 0, 0)
        | r.GetSetTrackGroupMembership(track, property .. "_FOLLOW", 0, 0)
    end
    if bits & bit ~= 0 then
      members[#members + 1] = track
    end
  end
  return members
end

-- Hides all tracks of a group and marks them; when none of them can be seen they are shown and lose
-- their marks. The marks do not decide it: H shows marked tracks, and Undo leaves the marks as they
-- are, so the key would then do nothing that can be seen
local function toggle_group(group)
  local members = tracks_of_group(group)
  local marks = read_hidden_marks()
  local visible = 1
  for _, track in ipairs(members) do
    if r.GetMediaTrackInfo_Value(track, "B_SHOWINTCP") > 0 then
      visible = 0
    end
  end
  for _, track in ipairs(members) do
    -- the braces of a GUID and its hyphens mean something in a pattern
    local guid = r.GetTrackGUID(track)
    marks = marks:gsub(guid:gsub("%p", "%%%0"), "")
    if visible == 0 then
      marks = marks .. guid
    end
    set_track_visible(track, visible)
  end
  r.SetProjExtState(0, SAVED, "hidden", marks)
  return #members > 0
end

-- a hidden track must not stay selected, and no region on it: the next command would change it
-- unseen
local function deselect_what_is_hidden()
  for _, item in ipairs(core.selected_items()) do
    if not core.track_not_hidden(r.GetMediaItem_Track(item)) then
      r.SetMediaItemSelected(item, false)
    end
  end
  local first_deselected
  for _, track in ipairs(selected_tracks()) do
    if not track_can_be_seen(track) then
      first_deselected = first_deselected or track
      r.SetTrackSelected(track, false)
    end
  end
  if first_deselected and r.CountSelectedTracks(0) == 0 then
    select_neighbour(track_number(first_deselected))
  end
end

-- what: "selected", "toggle", "all_off", or the number of a group
function L.hide(what)
  -- An undo step for the toggle, too: REAPER notes the change in any case, and would give it to the
  -- next command
  undo_step("Hide tracks", function()
    local changed
    if what == "selected" then
      changed = mark_and_hide_selected()
    elseif what == "all_off" then
      changed = show_all_and_forget_marks()
    elseif type(what) == "number" then
      changed = toggle_group(what)
      if not changed then
        core.show_hint("No track is in group " .. what)
      end
    else
      changed = toggle_marked_tracks()
    end
    r.TrackList_AdjustWindows(false)
    deselect_what_is_hidden()
    return changed
  end)
end

-- ---------------- Track heights ----------------

local function set_height(track, height)
  r.SetMediaTrackInfo_Value(track, "I_HEIGHTOVERRIDE", height)
end

local function enlarged_height(track)
  return math.max(150, 2 * r.GetMediaTrackInfo_Value(track, "I_TCPH"))
end

-- Enlarges the focused track and gives the one before its old height back. The project remembers
-- "guid=old height"
local function toggle_focused_height()
  local track = focused_track()
  if not track then
    return
  end
  local _, remembered = r.GetProjExtState(0, SAVED, "zoomfocus")
  local enlarged_guid = remembered:match("^(.-)=")
  local old_height = tonumber(remembered:match("=(%d+)") or "") or 0
  if enlarged_guid then
    for _, other in ipairs(all_tracks()) do
      if r.GetTrackGUID(other) == enlarged_guid then
        set_height(other, old_height)
      end
    end
  end
  local guid = r.GetTrackGUID(track)
  if enlarged_guid == guid then
    r.SetProjExtState(0, SAVED, "zoomfocus", "")
  else
    r.TrackList_AdjustWindows(false)
    local height = math.floor(r.GetMediaTrackInfo_Value(track, "I_HEIGHTOVERRIDE"))
    r.SetProjExtState(0, SAVED, "zoomfocus", guid .. "=" .. height)
    set_height(track, enlarged_height(track))
  end
  r.TrackList_AdjustWindows(false)
end

-- what: "focus" (see above), "selected": the same for the selected tracks, "reset": normal height
-- for the selected tracks, "reset_all": for all
function L.track_zoom(what)
  without_undo_step(function()
    if what == "focus" then
      toggle_focused_height()
      return
    end
    for _, track in ipairs(what == "reset_all" and all_tracks() or selected_tracks()) do
      local is_enlarged = r.GetMediaTrackInfo_Value(track, "I_HEIGHTOVERRIDE") > 0
      if what == "selected" and not is_enlarged then
        set_height(track, enlarged_height(track))
      else
        set_height(track, 0)
      end
    end
    r.TrackList_AdjustWindows(false)
  end)
  if what == "focus" then
    run_action(ACTION_SCROLL_TO_SELECTED_TRACKS)
  end
end

-- ---------------- Track icons ----------------

-- Gives the choice back to the names. For a name that says nothing a symbol chosen by hand stays
local function choose_icons_by_name(icons, tracks)
  undo_step("Track icons by name", function()
    local changed = false
    for _, track in ipairs(tracks) do
      local by_name = icons.by_name(track)
      local old, is_reaper_picture = icons.hand(track)
      -- while "icons by name" is switched off the symbol has to stay as if chosen by hand
      local new = ""
      if not icons.on() and by_name then
        new = by_name
      end
      if (by_name or old == "none") and (old ~= new or is_reaper_picture) then
        icons.set_hand(track, new)
        changed = true
      end
      local _, picture = r.GetSetMediaTrackInfo_String(track, "P_ICON", "", false)
      if by_name and picture ~= "" then
        r.GetSetMediaTrackInfo_String(track, "P_ICON", "", true)
        changed = true
      end
    end
    return changed
  end)
end

local function set_icons_by_hand(icons, tracks, symbol)
  undo_step("Choose track icon", function()
    local changed = false
    for _, track in ipairs(tracks) do
      if r.ValidatePtr(track, "MediaTrack*") then
        local old, is_reaper_picture = icons.hand(track)
        if old ~= symbol or is_reaper_picture then
          icons.set_hand(track, symbol)
          changed = true
        end
      end
    end
    return changed
  end)
end

-- the choice by hand that all these tracks have in common, or nil
local function common_choice(icons, tracks)
  local common = icons.hand(tracks[1])
  for _, track in ipairs(tracks) do
    if icons.hand(track) ~= common then
      common = nil
    end
  end
  return common
end

-- shows a menu at the mouse. Returns a symbol, "none", "" (by name) or nil
local function ask_for_icon(icons, current)
  local titles = {}
  for _, symbol in ipairs(icons.names.SYMBOLS) do
    titles[symbol[1]] = symbol[2]
  end
  local entries, symbols = {}, {}
  local function add(symbol, title)
    local tick = symbol == current and "!" or ""
    entries[#entries + 1] = tick .. title
    symbols[#symbols + 1] = symbol
  end
  add("", "By Name")
  add("none", "None|")
  for _, group in ipairs(icons.names.GROUPS) do
    -- ">" opens a submenu. It is an entry of the text, but gets no number
    entries[#entries + 1] = ">" .. group[1]
    for symbol in group[2]:gmatch("%S+") do
      add(symbol, titles[symbol])
    end
    entries[#entries] = "<" .. entries[#entries]
  end
  gfx.x, gfx.y = r.GetMousePosition()
  return symbols[math.floor(gfx.showmenu(table.concat(entries, "|")))]
end

-- see reapertino_track_icons.lua. what: "switch" (icons by name on or off), "by_name" or "choose"
function L.icons(what)
  local icons = core.load_script("reapertino_track_icons.lua")
  icons.ensure()
  if what == "switch" then
    without_undo_step(icons.switch)
    return
  end
  local tracks = selected_tracks()
  if #tracks == 0 then
    return
  end
  if what == "by_name" then
    choose_icons_by_name(icons, tracks)
  else
    local symbol = ask_for_icon(icons, common_choice(icons, tracks))
    if symbol == "" then
      choose_icons_by_name(icons, tracks)
    elseif symbol then
      set_icons_by_hand(icons, tracks, symbol)
    end
  end
  icons.update()
end

-- ---------------- Tuner ----------------

-- "1" or "0": was the track record enabled before the tuner came?
local TUNER_KEY = "P_EXT:reapertino_tuner"

local function find_tuner(track)
  for i = 0, r.TrackFX_GetRecCount(track) - 1 do
    local _, name = r.TrackFX_GetNamedConfigParm(track, INPUT_EFFECT + i, "renamed_name")
    if name == "Tuner" then
      return INPUT_EFFECT + i
    end
  end
end

local function remove_tuner(track, tuner)
  undo_step("Tuner off", function()
    r.TrackFX_Delete(track, tuner)
    local _, was_armed = r.GetSetMediaTrackInfo_String(track, TUNER_KEY, "", false)
    if was_armed == "0" then
      r.SetMediaTrackInfo_Value(track, "I_RECARM", 0)
    end
    r.GetSetMediaTrackInfo_String(track, TUNER_KEY, "", true)
  end)
end

local function add_tuner(track)
  undo_step("Tuner on", function()
    local tuner = r.TrackFX_AddByName(track, "ReaTune", true, -1)
    if tuner < 0 then
      return false
    end
    tuner = tuner % INPUT_EFFECT + INPUT_EFFECT
    r.TrackFX_SetNamedConfigParm(track, tuner, "renamed_name", "Tuner")
    local armed = ("%d"):format(r.GetMediaTrackInfo_Value(track, "I_RECARM"))
    r.GetSetMediaTrackInfo_String(track, TUNER_KEY, armed, true)
    r.SetMediaTrackInfo_Value(track, "I_RECARM", 1)
    r.TrackFX_Show(track, tuner, 3)
  end)
end

-- ReaTune as an input effect of the selected audio track, record enabled so that it hears the input
-- (not monitored, that could howl). Once more: gone, and the track is as before
function L.tuner()
  local found = false
  for _, track in ipairs(all_tracks()) do
    local tuner = find_tuner(track)
    if tuner then
      found = true
      remove_tuner(track, tuner)
    end
  end
  if found then
    return
  end
  local track = r.GetSelectedTrack(0, 0)
  local input = track and r.GetMediaTrackInfo_Value(track, "I_RECINPUT") or -1
  local is_audio_input = input >= 0 and input < 4096
  if not track or not is_audio_input then
    core.show_hint("Select an audio track with an input first")
    return
  end
  if core.is_recording() then
    core.show_hint("Not while recording")
    return
  end
  add_tuner(track)
end
