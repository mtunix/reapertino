-- Regions as a whole: delete, cut, paste, split, join, repeat, lock, names, colours, takes.
-- Part of reapertino_core.lua. Where a region is and how long: reapertino_core_region_place.lua.
local L, core = ...
local r = reaper

local run_action, show_hint, focus_arrange = core.run_action, core.show_hint, core.focus_arrange
local undo_step, undo_step_keeping_marquee = core.undo_step, core.undo_step_keeping_marquee
local alternatives = core.load_script("reapertino_alternatives.lua")
local all_tracks, selected_tracks = core.all_tracks, core.selected_tracks
local selected_items, unlocked_selected_items = core.selected_items, core.unlocked_selected_items
local select_only_items, item_locked = core.select_only_items, core.item_locked
local item_start, item_end = core.item_start, core.item_end
local marquee_range = core.marquee_range

local ACTION_REMOVE_ITEMS = 40006
local ACTION_SPLIT_ITEMS = 40012
local ACTION_CUT = 40059
local ACTION_NEXT_TAKE = 40125
local ACTION_PREVIOUS_TAKE = 40126
local ACTION_DELETE_ACTIVE_TAKE = 40129
local ACTION_CROP_TO_ACTIVE_TAKE = 40131
local ACTION_TRACK_COLOUR_WINDOW = 40357
local ACTION_GLUE_ITEMS = 40362
local ACTION_COPY_TIME_SELECTION_TO_CURSOR = 40397 -- "moving later items"
local ACTION_SHOW_ALL_TAKES = 40435
local ACTION_REMOVE_BY_FOCUS = 40697 -- "Remove items/tracks/envelope points"
local ACTION_ITEM_COLOUR_WINDOW = 40704
local ACTION_DUPLICATE_ITEMS = 41295
local ACTION_PASTE = 42398
local ACTION_PREVIOUS_LANE = 42481
local ACTION_NEXT_LANE = 42482
local MIDI_ACTION_PASTE = 40011

-- where the last click was, as GetCursorContext2 says it
local FOCUS_TRACKS = 0
local FOCUS_ENVELOPES = 2

local FREEMODE_OFF = 0 -- I_FREEMODE
local FREEMODE_FIXED_LANES = 2

-- ---------------- Create ----------------

-- an empty MIDI region, one bar long, at the bar and on the track of the right-click
function L.region_here()
  local time, track = core.place_of_menu()
  time = time or core.playhead()
  track = track or core.focused_track()
  if not track or track == r.GetMasterTrack(0) then
    return
  end
  undo_step("Create empty MIDI region", function()
    local bar, start = core.bar_at(time)
    local stop = core.bar_start(bar + 1)
    -- only the free part of the bar
    for _, item in ipairs(core.items_heard(track)) do
      local from, to = item_start(item), item_end(item)
      if from <= time and time < to then
        show_hint("There is already a region here")
        return false
      end
      if to <= time then
        start = math.max(start, to)
      else
        stop = math.min(stop, from)
      end
    end
    local item = r.CreateNewMIDIItemInProj(track, start, stop, false)
    if not item then
      return false
    end
    alternatives.put_into_active(item)
    select_only_items({ item })
    r.SetOnlyTrackSelected(track)
    focus_arrange()
  end)
end

-- ---------------- Delete ----------------

local function delete_selected_items()
  -- REAPER would make a step also when all of them are locked
  if #unlocked_selected_items() == 0 then
    show_hint("The region is locked")
    return
  end
  undo_step("Delete regions", function()
    for _, item in ipairs(core.with_group(selected_items())) do
      r.SetMediaItemSelected(item, true)
    end
    run_action(ACTION_REMOVE_ITEMS)
    focus_arrange()
  end)
end

local function has_selected_point(envelope)
  -- -1: the line itself, then its automation items
  for automation_item = -1, r.CountAutomationItems(envelope) - 1 do
    for i = 0, r.CountEnvelopePointsEx(envelope, automation_item) - 1 do
      local _, _, _, _, _, selected = r.GetEnvelopePointEx(envelope, automation_item, i)
      if selected then
        return true
      end
    end
  end
  return false
end

-- selected points of the line that has the focus, or selected automation items anywhere
local function automation_is_selected()
  local focused = r.GetSelectedEnvelope(0)
  if focused and has_selected_point(focused) then
    return true
  end
  for _, track in ipairs(all_tracks()) do
    for i = 0, r.CountTrackEnvelopes(track) - 1 do
      local envelope = r.GetTrackEnvelope(track, i)
      for k = 0, r.CountAutomationItems(envelope) - 1 do
        if r.GetSetAutomationItemInfo(envelope, k, "D_UISEL", 0, false) > 0 then
          return true
        end
      end
    end
  end
  return false
end

-- true when a selected track, or a track inside a selected stack, holds items
local function selected_tracks_hold_items()
  for _, track in ipairs(selected_tracks()) do
    if r.CountTrackMediaItems(track) > 0 then
      return true
    end
    if r.GetMediaTrackInfo_Value(track, "I_FOLDERDEPTH") == 1 then
      local stack_depth = r.GetTrackDepth(track)
      local index = core.track_number(track)
      local child = r.GetTrack(0, index)
      while child and r.GetTrackDepth(child) > stack_depth do
        if r.CountTrackMediaItems(child) > 0 then
          return true
        end
        index = index + 1
        child = r.GetTrack(0, index)
      end
    end
  end
  return false
end

-- Delete: marquee first, then points while an envelope has the focus, then regions. Without any of
-- these: the selected tracks, but only when neither they nor their subtracks hold regions
-- (Command-Delete always deletes them)
function L.delete()
  -- a step of ours: a region that is left alone in its group loses the group, REAPER makes a second
  -- step of that
  if marquee_range() then
    undo_step("Delete marquee", function()
      focus_arrange()
      run_action(ACTION_REMOVE_BY_FOCUS)
    end)
    return
  end
  local focus = r.GetCursorContext2(true)
  -- Selected points go at every call. A held key finds none any more, and must not take the regions
  -- then
  if focus == FOCUS_ENVELOPES then
    local had_automation = automation_is_selected()
    if had_automation then
      run_action(ACTION_REMOVE_BY_FOCUS)
    end
    core.once_per_press("Delete", function()
      if not had_automation and r.CountSelectedMediaItems(0) > 0 then
        delete_selected_items()
      end
    end)
    return
  end
  -- focus_arrange in there: pressing Delete once more must not reach the track
  if r.CountSelectedMediaItems(0) > 0 then
    delete_selected_items()
    return
  end
  if
    r.CountSelectedTracks(0) > 0
    and focus == FOCUS_TRACKS
    and not selected_tracks_hold_items()
  then
    L.delete_tracks()
  end
end

-- ---------------- Cut, copy, paste ----------------

-- Cut or copy (REAPER's action). REAPER takes the tracks when a track header was clicked last, even
-- with regions selected: then the regions go first
function L.clipboard(action)
  local is_cut = action == ACTION_CUT
  if marquee_range() then
    if is_cut then
      undo_step("Cut marquee", function()
        focus_arrange()
        run_action(action)
      end)
      return
    end
    focus_arrange()
  elseif r.GetCursorContext2(true) ~= FOCUS_ENVELOPES then
    if r.CountSelectedMediaItems(0) > 0 then
      focus_arrange()
      -- as Delete: the group goes with it, and comes back with Paste
      if is_cut then
        for _, item in ipairs(core.with_group(unlocked_selected_items())) do
          r.SetMediaItemSelected(item, true)
        end
      end
    -- no track with regions goes by a cut
    elseif is_cut and selected_tracks_hold_items() then
      return
    end
  end
  run_action(action)
end

local function paste_replace_notes(take, editor)
  local cursor = r.GetCursorPosition()
  local item = r.GetMediaItemTake_Item(take)
  if cursor < item_start(item) - 1e-6 or cursor >= item_end(item) then
    show_hint("The playhead is outside the region")
    return
  end
  undo_step("Paste replace", function()
    local old_count = #core.read_notes(take)
    r.MIDIEditor_OnCommand(editor, MIDI_ACTION_PASTE)
    r.SetEditCurPos2(0, cursor, false, false)
    local notes = core.read_notes(take)
    if #notes <= old_count then
      return false
    end
    -- REAPER selects what it pastes, and nothing else
    local first, last
    for _, note in ipairs(notes) do
      if note.selected then
        first = math.min(first or note.from, note.from)
        last = math.max(last or note.to, note.to)
      end
    end
    if not first then
      return
    end
    for i = #notes, 1, -1 do
      local note = notes[i]
      if not note.selected and note.from >= first and note.from < last then
        r.MIDI_DeleteNote(take, note.index)
      end
    end
    r.MIDI_Sort(take)
  end)
end

-- removes what lies at the same time as this item on its track and in its lane, except the items in
-- the set keep and locked ones
local function clear_beside(pasted, keep)
  local track = r.GetMediaItem_Track(pasted)
  local from, to = item_start(pasted), item_end(pasted)
  for _, item in ipairs(core.items_in_lane_of(pasted)) do
    local overlaps = item_start(item) < to - 1e-6 and item_end(item) > from + 1e-6
    if not keep[item] and not item_locked(item) and overlaps then
      if item_start(item) < from - 1e-6 then
        item = r.SplitMediaItem(item, from)
      end
      if item and item_end(item) > to + 1e-6 then
        r.SplitMediaItem(item, to)
      end
      if item then
        r.DeleteTrackMediaItem(track, item)
      end
    end
  end
end

local function paste_replace_items()
  local track_count = r.CountTracks(0)
  local cursor = r.GetCursorPosition()
  local is_old = {}
  for i = 0, r.CountMediaItems(0) - 1 do
    is_old[r.GetMediaItem(0, i)] = true
  end
  core.without_ripple(function()
    run_action(ACTION_PASTE)
  end)
  r.SetEditCurPos2(0, cursor, false, false)

  local pasted, is_pasted = {}, {}
  for i = 0, r.CountMediaItems(0) - 1 do
    local item = r.GetMediaItem(0, i)
    if not is_old[item] then
      pasted[#pasted + 1] = item
      is_pasted[item] = true
    end
  end
  if #pasted == 0 then
    -- tracks were in the clipboard
    return r.CountTracks(0) ~= track_count
  end
  for _, item in ipairs(pasted) do
    local track = r.GetMediaItem_Track(item)
    if
      r.GetMediaTrackInfo_Value(track, "I_FREEMODE") == FREEMODE_OFF or alternatives.read(track)
    then
      clear_beside(item, is_pasted)
    end
  end
  select_only_items(pasted)
  focus_arrange()
end

-- pastes and removes what lay there before, only on the tracks and in the time of the pasted
-- regions
function L.paste_replace(section)
  local take, editor = core.midi_take(section)
  if take then
    paste_replace_notes(take, editor)
  else
    undo_step("Paste replace", paste_replace_items)
  end
end

-- ---------------- Split, repeat, lock ----------------

-- selected regions only
function L.split()
  if core.has_selection_for_actions() then
    undo_step("Split regions", function()
      local count = r.CountMediaItems(0)
      run_action(ACTION_SPLIT_ITEMS)
      return r.CountMediaItems(0) ~= count
    end)
  end
end

-- one copy behind the selection; the playhead and the view stay
function L.repeat_items()
  if r.CountSelectedMediaItems(0) == 0 then
    return
  end
  local view_start, view_end = r.GetSet_ArrangeView2(0, false, 0, 0, 0, 0)
  undo_step_keeping_marquee("Repeat regions", function()
    local cursor = r.GetCursorPosition()
    core.clear_marquee()
    run_action(ACTION_DUPLICATE_ITEMS)
    r.SetEditCurPos2(0, cursor, false, false)
  end)
  r.GetSet_ArrangeView2(0, true, 0, 0, view_start, view_end)
end

-- everything between the locators once more right behind them; what follows moves later
function L.repeat_section()
  undo_step("Repeat section between locators", function()
    local left, right = core.locators()
    if right <= left then
      return false
    end
    local cursor = r.GetCursorPosition()
    r.SetEditCurPos2(0, right, false, false)
    core.with_cycle_as_time_selection(function()
      run_action(ACTION_COPY_TIME_SELECTION_TO_CURSOR)
    end)
    r.SetEditCurPos2(0, cursor, false, false)
    core.set_locators(left, right)
  end)
end

-- lock: 1 locks, 0 unlocks
function L.lock(lock)
  undo_step(lock == 1 and "Lock regions" or "Unlock regions", function()
    local changed = false
    for _, item in ipairs(selected_items()) do
      if item_locked(item) ~= (lock == 1) then
        r.SetMediaItemInfo_Value(item, "C_LOCK", lock)
        changed = true
      end
    end
    return changed
  end)
end

-- ---------------- Join ----------------

-- Audio and MIDI of one track do not become one region
local function glue_key(item, take)
  return r.GetTrackGUID(r.GetMediaItem_Track(item)) .. tostring(take and r.TakeIsMIDI(take))
end

-- REAPER's glue calls the result "Kick-glued". Logic keeps the name of the first region
local function glue_selected_items()
  local first = {}
  for _, item in ipairs(selected_items()) do
    local take = r.GetActiveTake(item)
    local key = glue_key(item, take)
    if take and (not first[key] or item_start(item) < first[key].start) then
      first[key] = { start = item_start(item), name = r.GetTakeName(take) }
    end
  end
  run_action(ACTION_GLUE_ITEMS)
  for _, item in ipairs(selected_items()) do
    local take = r.GetActiveTake(item)
    local original = first[glue_key(item, take)]
    if original and take and r.GetTakeName(take):find("glued", 1, true) then
      r.GetSetMediaItemTakeInfo_String(take, "P_NAME", original.name, true)
    end
  end
end

-- two lists of the selected regions: those that can be glued, and those that stay as they are. REAPER
-- glues nothing on a hidden track, but writes an undo step all the same
local function selected_items_to_glue()
  local to_glue, others = {}, {}
  for _, item in ipairs(selected_items()) do
    local stays = item_locked(item) or not core.track_not_hidden(r.GetMediaItem_Track(item))
    local list = stays and others or to_glue
    list[#list + 1] = item
  end
  return to_glue, others
end

-- locked regions stay as they are, and each track alternative keeps its own
function L.join()
  undo_step("Join regions", function()
    local to_glue, left_out = selected_items_to_glue()
    local others = core.load_script("reapertino_alternatives.lua").other_lanes(to_glue)
    if #to_glue == #others then
      return false
    end
    table.move(others, 1, #others, #left_out + 1, left_out)
    for _, item in ipairs(left_out) do
      r.SetMediaItemSelected(item, false)
    end
    glue_selected_items()
    for _, item in ipairs(left_out) do
      r.SetMediaItemSelected(item, true)
    end
  end)
end

-- ---------------- Takes ----------------

-- a region with one take stays
function L.delete_take()
  undo_step_keeping_marquee("Delete take", function()
    local selection = selected_items()
    local with_takes = {}
    for _, item in ipairs(selection) do
      if r.CountTakes(item) > 1 and not item_locked(item) then
        with_takes[#with_takes + 1] = item
      end
    end
    if #with_takes == 0 then
      return false
    end
    select_only_items(with_takes)
    run_action(ACTION_DELETE_ACTIVE_TAKE)
    select_only_items(selection)
  end)
end

-- every region by itself: they are not joined
function L.flatten_merge()
  undo_step_keeping_marquee("Flatten and merge takes", function()
    local items, new_selection = selected_items_to_glue()
    if #items == 0 then
      return false
    end
    for _, item in ipairs(items) do
      select_only_items({ item })
      run_action(ACTION_CROP_TO_ACTIVE_TAKE)
      glue_selected_items()
      new_selection[#new_selection + 1] = r.GetSelectedMediaItem(0, 0)
    end
    select_only_items(new_selection)
  end)
end

local function has_takes_in_lanes(track)
  return r.GetMediaTrackInfo_Value(track, "I_FREEMODE") == FREEMODE_FIXED_LANES
    and not alternatives.read(track)
end

-- the first selected item, and its track; without one the first selected track
local function item_or_track()
  local item = selected_items()[1]
  local track = item and r.GetMediaItem_Track(item) or r.GetSelectedTrack(0, 0)
  return item, track
end

-- the next (1) or previous (-1) take: fixed lanes when the track has them, classic takes otherwise
function L.take(direction)
  local item, track = item_or_track()
  if not track then
    return
  end
  if has_takes_in_lanes(track) then
    local selection = selected_tracks()
    r.SetOnlyTrackSelected(track)
    run_action(direction > 0 and ACTION_NEXT_LANE or ACTION_PREVIOUS_LANE)
    r.SetTrackSelected(track, false)
    for _, selected in ipairs(selection) do
      r.SetTrackSelected(selected, true)
    end
  elseif item then
    run_action(direction > 0 and ACTION_NEXT_TAKE or ACTION_PREVIOUS_TAKE)
  end
end

function L.toggle_take_folder()
  local _, track = item_or_track()
  if track and has_takes_in_lanes(track) then
    undo_step("Un/disclose take folder", function()
      local is_collapsed = r.GetMediaTrackInfo_Value(track, "C_LANESCOLLAPSED") > 0
      r.SetMediaTrackInfo_Value(track, "C_LANESCOLLAPSED", is_collapsed and 0 or 1)
      r.TrackList_AdjustWindows(false)
    end)
  else
    run_action(ACTION_SHOW_ALL_TAKES)
  end
end

-- ---------------- Names and colours ----------------

local function set_take_name(take, name)
  r.GetSetMediaItemTakeInfo_String(take, "P_NAME", name, true)
end

-- Names for several items from what the user typed: "Verse 01" counts up to "Verse 02", "Verse 03"
-- ... Without a number at the end all get the same name
local function names_from(text, count)
  local word, number = text:match("^(.-)(%d+)$")
  local counts_up = count > 1 and number and #number <= 9
  local names = {}
  for i = 1, count do
    if counts_up then
      local format = "%0" .. #number .. "d"
      names[i] = word .. string.format(format, tonumber(number) + i - 1)
    else
      names[i] = text
    end
  end
  return names
end

-- asks for a name
function L.rename_regions()
  local items = {}
  for _, item in ipairs(unlocked_selected_items()) do
    if r.GetActiveTake(item) then
      items[#items + 1] = item
    end
  end
  if #items == 0 then
    if r.CountSelectedMediaItems(0) > 0 then
      show_hint("The region is locked")
    end
    return
  end
  local title = #items == 1 and "Rename region" or "Rename " .. #items .. " regions"
  local old_name = r.GetTakeName(r.GetActiveTake(items[1]))
  local ok, text = r.GetUserInputs(title, 1, "Name:,extrawidth=180,separator=\n", old_name)
  if not ok then
    core.suppress_undo_step()
    return
  end
  local names = names_from(text, #items)
  undo_step("Rename regions", function()
    for i, item in ipairs(items) do
      -- the window was open for a while: the item may be gone
      local take = r.ValidatePtr2(0, item, "MediaItem*") and r.GetActiveTake(item)
      if take then
        set_take_name(take, names[i])
      end
    end
  end)
end

local function name_items_by_track()
  local changed = false
  for _, item in ipairs(unlocked_selected_items()) do
    local take = r.GetActiveTake(item)
    if take then
      local _, track_name = r.GetTrackName(r.GetMediaItem_Track(item))
      if track_name ~= r.GetTakeName(take) then
        set_take_name(take, track_name)
        changed = true
      end
    end
  end
  return changed
end

-- the first selected region of each track gives the name
local function name_tracks_by_item()
  local has_name, changed = {}, false
  for _, item in ipairs(selected_items()) do
    local track, take = r.GetMediaItem_Track(item), r.GetActiveTake(item)
    if take and not has_name[track] then
      has_name[track] = true
      local name = r.GetTakeName(take)
      if name ~= select(2, r.GetSetMediaTrackInfo_String(track, "P_NAME", "", false)) then
        r.GetSetMediaTrackInfo_String(track, "P_NAME", name, true)
        changed = true
      end
    end
  end
  return changed
end

-- what gets a name: "items" (by their track) or "tracks" (by their region)
function L.name(what)
  if what == "items" then
    undo_step("Name regions by track name", name_items_by_track)
  else
    undo_step("Name tracks by region name", name_tracks_by_item)
  end
end

-- key Colors in REAPER before 7.81, which has no command for both: install.py puts it there. The
-- window is REAPER's own
function L.color()
  if r.GetCursorContext2(true) == FOCUS_TRACKS or r.CountSelectedMediaItems(0) == 0 then
    run_action(ACTION_TRACK_COLOUR_WINDOW)
  else
    run_action(ACTION_ITEM_COLOUR_WINDOW)
  end
end

function L.color_tracks()
  undo_step("Color tracks by region color", function()
    -- the last region of a track counts
    local colour_of = {}
    for _, item in ipairs(selected_items()) do
      local colour = r.GetDisplayedMediaItemColor(item)
      if colour ~= 0 then
        colour_of[r.GetMediaItem_Track(item)] = colour & 0xFFFFFF
      end
    end
    local changed = false
    for track, colour in pairs(colour_of) do
      local HAS_COLOUR = 0x1000000
      if r.GetTrackColor(track) ~= colour | HAS_COLOUR then
        r.SetTrackColor(track, colour)
        changed = true
      end
    end
    return changed
  end)
end

-- ---------------- Pattern regions ----------------

-- The selected pattern regions of the Step Sequencer become plain MIDI regions with the same notes
function L.convert_pattern()
  local engine = core.load_script("reapertino_pattern.lua")
  undo_step_keeping_marquee("Convert to MIDI region", function()
    local changed = false
    for _, item in ipairs(unlocked_selected_items()) do
      local take = r.GetActiveTake(item)
      if take and engine.text(take) ~= "" then
        engine.free(take)
        changed = true
      end
    end
    if not changed then
      show_hint("Select a pattern region of the Step Sequencer")
    end
    return changed
  end)
end
