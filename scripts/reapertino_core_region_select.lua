-- Selecting regions: with the arrow keys, by place, by content, by colour.
-- Part of reapertino_core.lua. No undo steps: the setting "undomask" (reapertino_core_setup.lua)
-- says that a selection is none.
local L, core = ...
local r = reaper

local run_action, without_undo_step, focus_arrange =
  core.run_action, core.without_undo_step, core.focus_arrange
local all_tracks, track_not_hidden, focused_track =
  core.all_tracks, core.track_not_hidden, core.focused_track
local selected_items, items_on_track, select_only_items =
  core.selected_items, core.items_on_track, core.select_only_items
local item_start, item_length, item_end = core.item_start, core.item_length, core.item_end
local keep_piano_roll_following = core.load_script("reapertino_piano_follow.lua")
local time_to_quarters, quarters_to_time = core.time_to_quarters, core.quarters_to_time

local ACTION_SELECT_ALL_ITEMS = 40182
local MIDI_ACTION_SELECT_NOTES_IN_TIME_SELECTION = 40746

-- ---------------- Helpers ----------------

-- calls fn(item) for every item on a track that is not hidden
local function each_visible_item(fn)
  for i = 0, r.CountMediaItems(0) - 1 do
    local item = r.GetMediaItem(0, i)
    if track_not_hidden(r.GetMediaItem_Track(item)) and not core.item_hidden(item) then
      fn(item)
    end
  end
end

-- ---------------- Next, previous, first, last ----------------

-- the selected item that is furthest in this direction, or nil
local function outermost_selected_item(direction)
  local outermost
  for _, item in ipairs(selected_items()) do
    if not outermost or (item_start(item) - item_start(outermost)) * direction > 0 then
      outermost = item
    end
  end
  return outermost
end

-- the item after (1) or before (-1) this one in the list of its track
local function next_in_list(items, item, direction)
  for i, candidate in ipairs(items) do
    if candidate == item then
      return items[i + direction]
    end
  end
end

-- 1: the first item that ends behind this time, -1: the last one that starts before it
local function item_from_time(items, time, direction)
  local found
  for _, item in ipairs(items) do
    if direction > 0 then
      if item_end(item) > time then
        return item
      end
    elseif item_start(item) < time then
      found = item
    end
  end
  return found
end

-- when the item starts outside of the view: it goes near the left edge of the window
local function scroll_to_item(item)
  local view_start, view_end = r.GetSet_ArrangeView2(0, false, 0, 0, 0, 0)
  local width = view_end - view_start
  local start = item_start(item)
  if start < view_start or start > view_end then
    local new_start = math.max(0, start - width * 0.1)
    r.GetSet_ArrangeView2(0, true, 0, 0, new_start, new_start + width)
  end
end

-- For commands that may start without a selected region: selects only these, and the piano roll shows
-- them. An empty list deselects all
local function select_and_show(items)
  if #items > 0 then
    keep_piano_roll_following(items[1])
  end
  select_only_items(items)
end

-- Arrow right (1) and left (-1): the next or previous region on the same track; without a selection
-- the one next to the playhead on the focused track. The playhead stays. add: the old selection
-- stays, too. With a marquee its end moves, with Shift its start
function L.select_item(direction, add)
  if core.step_marquee_edge(add and "start" or "end", direction) then
    return
  end
  without_undo_step(function()
    local from = outermost_selected_item(direction)
    local track = from and r.GetMediaItem_Track(from) or focused_track()
    if not track then
      return false
    end
    local items = from and core.items_in_lane_of(from) or core.items_heard(track)
    local item
    if from then
      item = next_in_list(items, from, direction)
    else
      item = item_from_time(items, core.playhead(), direction)
    end
    if not item then
      return false
    end
    keep_piano_roll_following(item)
    if not add then
      r.SelectAllMediaItems(0, false)
    end
    r.SetMediaItemSelected(item, true)
    focus_arrange()
    scroll_to_item(item)
  end)
end

-- The first (-1) or last (1) region on the track. With a marquee: it goes on by its own length
function L.select_end(direction)
  local marquee, first, last = core.read_marquee()
  if marquee then
    local start = time_to_quarters(first)
    local length = time_to_quarters(last) - start
    core.shift_marquee(marquee, first, quarters_to_time(start + length * direction) - first)
    return
  end
  without_undo_step(function()
    local item = selected_items()[1]
    local track = item and r.GetMediaItem_Track(item) or focused_track()
    local items = item and core.items_in_lane_of(item) or track and core.items_heard(track) or {}
    if #items == 0 then
      return false
    end
    select_and_show({ direction < 0 and items[1] or items[#items] })
    focus_arrange()
  end)
end

-- the selected regions and all behind them. same_track: only on their own tracks, else on all
function L.select_following(same_track)
  without_undo_step(function()
    local first_on_track = {}
    local first
    for _, item in ipairs(selected_items()) do
      local track, start = r.GetMediaItem_Track(item), item_start(item)
      first_on_track[track] = math.min(first_on_track[track] or start, start)
      first = math.min(first or start, start)
    end
    if not first then
      return false
    end
    each_visible_item(function(item)
      local from = first
      if same_track then
        from = first_on_track[r.GetMediaItem_Track(item)]
      end
      if from and item_start(item) >= from - 1e-9 then
        r.SetMediaItemSelected(item, true)
      end
    end)
    focus_arrange()
  end)
end

-- ---------------- All, muted, inverted, inside the locators ----------------

function L.select_all()
  without_undo_step(function()
    core.clear_marquee()
    run_action(ACTION_SELECT_ALL_ITEMS)
    core.deselect_hidden_items()
    focus_arrange()
  end)
end

function L.select_muted()
  without_undo_step(function()
    local muted = {}
    each_visible_item(function(item)
      if r.GetMediaItemInfo_Value(item, "B_MUTE") > 0 then
        muted[#muted + 1] = item
      end
    end)
    select_and_show(muted)
    focus_arrange()
  end)
end

-- REAPER's own action selects regions on hidden tracks too
function L.select_invert()
  without_undo_step(function()
    core.clear_marquee()
    local others = {}
    each_visible_item(function(item)
      if not r.IsMediaItemSelected(item) then
        others[#others + 1] = item
      end
    end)
    select_only_items(others)
    focus_arrange()
  end)
end

-- REAPER's own action makes an undo step when something in the project changed without one before:
-- then Undo takes that back under a wrong name, and Redo is gone
local function select_items_between(from, to)
  local inside = {}
  each_visible_item(function(item)
    if item_start(item) < to - 1e-6 and item_end(item) > from + 1e-6 then
      inside[#inside + 1] = item
    end
  end)
  select_only_items(inside)
end

-- in the piano roll: the notes there
function L.select_inside(section)
  local take, editor = core.midi_take(section)
  without_undo_step(function()
    return core.with_cycle_as_time_selection(function()
      if take then
        r.MIDIEditor_OnCommand(editor, MIDI_ACTION_SELECT_NOTES_IN_TIME_SELECTION)
      else
        core.clear_marquee()
        select_items_between(core.locators())
        focus_arrange()
      end
    end)
  end)
end

-- where regions on one track overlap, in the same lane: all of them
function L.select_overlapped()
  without_undo_step(function()
    local overlapped = {}
    for _, track in ipairs(all_tracks()) do
      local items = track_not_hidden(track) and items_on_track(track) or {}
      for i, item in ipairs(items) do
        for k = i + 1, #items do
          if item_start(items[k]) >= item_end(item) - 1e-9 then
            break
          end
          if core.is_in_lane_of(item, items[k]) then
            overlapped[#overlapped + 1] = item
            overlapped[#overlapped + 1] = items[k]
          end
        end
      end
    end
    select_and_show(overlapped)
    focus_arrange()
  end)
end

-- ---------------- Regions like the selected ones ----------------

function L.select_same_color()
  without_undo_step(function()
    local wanted = {}
    for _, item in ipairs(selected_items()) do
      wanted[r.GetDisplayedMediaItemColor(item)] = true
    end
    each_visible_item(function(item)
      if wanted[r.GetDisplayedMediaItemColor(item)] then
        r.SetMediaItemSelected(item, true)
      end
    end)
    focus_arrange()
  end)
end

-- the notes of a take as text. exact: with velocity and channel
local function notes_as_text(take, exact)
  local parts = {}
  for _, note in ipairs(core.read_notes(take)) do
    local text = math.floor(note.from) .. " " .. math.floor(note.to) .. " " .. note.pitch
    if exact then
      text = text .. " " .. note.velocity .. " " .. note.channel
    end
    parts[#parts + 1] = text
  end
  return table.concat(parts, ";")
end

-- the audio file behind a take, also behind a section or a reversed one. Without a file: the name
-- of the take
local function file_of_take(take)
  local source = r.GetMediaItemTake_Source(take)
  while source and r.GetMediaSourceParent(source) do
    source = r.GetMediaSourceParent(source)
  end
  local file = source and r.GetMediaSourceFileName(source, "") or ""
  if file == "" then
    return r.GetTakeName(take)
  end
  return file
end

-- a text that is the same for regions which count as the same, see L.select_same
local function fingerprint(item, what)
  if what == "subposition" then
    local _, bar_line = core.bar_at(item_start(item))
    local distance = time_to_quarters(item_start(item)) - time_to_quarters(bar_line)
    return string.format("%.3f", distance)
  end
  local take = r.GetActiveTake(item)
  if not take then
    return ""
  end
  local content
  if r.TakeIsMIDI(take) then
    content = notes_as_text(take, what == "equal")
  else
    content = file_of_take(take)
  end
  if what == "equal" then
    content = content
      .. string.format(
        ";%.4f %.4f %.4f",
        item_length(item),
        r.GetMediaItemTakeInfo_Value(take, "D_STARTOFFS"),
        r.GetMediaItemTakeInfo_Value(take, "D_PLAYRATE")
      )
  end
  return content
end

-- what: "equal": the same content and length. "similar": the same content, or a cut of it.
-- "subposition": the same place inside the bar
function L.select_same(what)
  without_undo_step(function()
    local wanted = {}
    for _, item in ipairs(selected_items()) do
      wanted[fingerprint(item, what)] = true
    end
    if not next(wanted) then
      return
    end
    each_visible_item(function(item)
      if wanted[fingerprint(item, what)] then
        r.SetMediaItemSelected(item, true)
      end
    end)
    focus_arrange()
  end)
end
