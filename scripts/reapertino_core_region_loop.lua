-- Looped regions (key L): the region repeats until the next region on its track or the project end.
-- Part of reapertino_core.lua. Adds core.loop_state for reapertino_core_region_place.lua.
-- (The loop browser is something else: reapertino_loop_browser.lua.)
--
-- What the region was before is a text of the item, P_EXT:reapertino_loop:
--   "<old length> <1: cut to a section> <looped length> <old 'loop source' setting> <start offset>"
-- The right edge may be dragged, as in Logic. When the region was split or its start trimmed in the
-- meantime, the length or the offset does not fit any more: then it counts as a new, not looped
-- region.
local L, core = ...
local r = reaper

local undo_step_keeping_marquee = core.undo_step_keeping_marquee
local item_start, item_length, item_end = core.item_start, core.item_length, core.item_end
local select_only_items, unlocked_selected_items =
  core.select_only_items, core.unlocked_selected_items

local ACTION_TOGGLE_LOOP_SECTION = 40547

local LOOP_KEY = "P_EXT:reapertino_loop"

local function set_loop_text(item, text)
  r.GetSetMediaItemInfo_String(item, LOOP_KEY, text, true)
end

-- old length, "1" when it was cut to a section, old "loop source"; nil when the item is not looped
local function loop_state(item)
  local _, text = r.GetSetMediaItemInfo_String(item, LOOP_KEY, "", false)
  if text == "" then
    return
  end
  local old_length, is_cut, looped_length, old_loop_source, offset =
    text:match("^([%d%.]+) (%d) ([%d%.]+) (%d) ?(%S*)$")
  local take = r.GetActiveTake(item)
  offset = tonumber(offset)
  local same_start = offset
    and take
    and math.abs(r.GetMediaItemTakeInfo_Value(take, "D_STARTOFFS") - offset) < 1e-6
    and r.GetMediaItemInfo_Value(item, "B_LOOPSRC") > 0
    and item_length(item) > tonumber(old_length) + 1e-6
  if looped_length and (same_start or math.abs(item_length(item) - looped_length) < 1e-3) then
    return tonumber(old_length), is_cut, tonumber(old_loop_source)
  end
  set_loop_text(item, "")
end
core.loop_state = loop_state

-- notes outside of the region would be heard when it loops: they are hidden meanwhile
local function hidden_notes()
  return core.load_script("reapertino_loop_notes.lua")
end

-- the corrections of Flex Pitch are repeated as well
local function pitch_envelopes()
  return core.load_script("reapertino_pitch_tune.lua")
end

-- "loop section of audio item source" on or off. The selection changes
local function toggle_section(item)
  select_only_items({ item })
  core.run_action(ACTION_TOGGLE_LOOP_SECTION)
end

local function stop_looping(item, old_length, is_cut, old_loop_source)
  r.SetMediaItemInfo_Value(item, "D_LENGTH", old_length)
  if is_cut == "1" then
    toggle_section(item)
  end
  hidden_notes().restore(item)
  r.SetMediaItemInfo_Value(item, "B_LOOPSRC", old_loop_source)
  if is_cut == "1" then
    pitch_envelopes().unloop(item)
  end
  set_loop_text(item, "")
end

-- to the next region behind it or the project end; when there is no room: two passes
local function end_of_loop(item, project_end)
  local start, length = item_start(item), item_length(item)
  local next_item = core.neighbour_item(item, 1)
  while next_item and item_start(next_item) < start + length - 1e-6 do
    next_item = core.neighbour_item(next_item, 1)
  end
  local stop = next_item and item_start(next_item) or project_end
  if stop <= start + length + 1e-6 then
    stop = start + 2 * length
  end
  return stop
end

-- does the audio item show only a part of its file?
local function shows_part_of_file(item, take)
  local source = r.GetMediaItemTake_Source(take)
  if not source or r.GetMediaSourceType(source, "") == "SECTION" then
    return false
  end
  local shown = item_length(item) * r.GetMediaItemTakeInfo_Value(take, "D_PLAYRATE")
  return shown < r.GetMediaSourceLength(source) - 1e-3
end

local function start_looping(item, project_end)
  local old_length = item_length(item)
  local looped_length = end_of_loop(item, project_end) - item_start(item)
  local take = r.GetActiveTake(item)
  local is_cut = 0
  -- repeat what the region shows, not the longer file behind it
  if take and r.TakeIsMIDI(take) then
    select_only_items({ item })
    take = hidden_notes().cut(item, take)
  elseif take and shows_part_of_file(item, take) then
    toggle_section(item)
    is_cut = 1
  end
  local old_loop_source = r.GetMediaItemInfo_Value(item, "B_LOOPSRC")
  r.SetMediaItemInfo_Value(item, "B_LOOPSRC", 1)
  r.SetMediaItemInfo_Value(item, "D_LENGTH", looped_length)
  pitch_envelopes().loop(item, old_length)
  local offset = take and r.GetMediaItemTakeInfo_Value(take, "D_STARTOFFS") or 0
  set_loop_text(
    item,
    string.format(
      "%.14f %d %.14f %d %.14f",
      old_length,
      is_cut,
      looped_length,
      old_loop_source,
      offset
    )
  )
end

-- the first selected region decides: on or off for all
function L.toggle_loop()
  undo_step_keeping_marquee("Loop regions on/off", function()
    local selection = core.selected_items()
    local items = core.with_group(unlocked_selected_items())
    if #items == 0 then
      return false
    end
    local switch_off = loop_state(items[1]) ~= nil
    local project_end = r.GetProjectLength(0)
    for _, item in ipairs(items) do
      local old_length, is_cut, old_loop_source = loop_state(item)
      if switch_off and old_length then
        stop_looping(item, old_length, is_cut, old_loop_source)
      elseif not switch_off and not old_length then
        start_looping(item, project_end)
      end
    end
    select_only_items(selection)
  end)
end

-- cuts a looped item into its passes and adds them to the list
local function split_into_passes(item, take, passes)
  local length, is_cut, old_loop_source = loop_state(item)
  local offset = r.GetMediaItemTakeInfo_Value(take, "D_STARTOFFS")
  -- notes repeat by beats: behind a change of tempo a pass takes another time
  local quarters
  if r.TakeIsMIDI(take) then
    quarters = core.time_to_quarters(item_start(item) + length)
      - core.time_to_quarters(item_start(item))
  end
  set_loop_text(item, "")
  hidden_notes().forget(item)
  while item do
    local stop = item_start(item) + length
    if quarters then
      stop = core.quarters_to_time(core.time_to_quarters(item_start(item)) + quarters)
    end
    local rest
    if item_end(item) > stop + 1e-4 then
      rest = r.SplitMediaItem(item, stop)
    end
    r.SetMediaItemTakeInfo_Value(r.GetActiveTake(item), "D_STARTOFFS", offset)
    -- the section was made for the loop: without it the region shows its whole file again when it
    -- gets longer
    if is_cut == "1" then
      toggle_section(item)
      pitch_envelopes().unloop(item)
    end
    r.SetMediaItemInfo_Value(item, "B_LOOPSRC", old_loop_source)
    passes[#passes + 1] = item
    item = rest
  end
end

-- every pass of a looped region becomes a region of its own
function L.loops_to_regions()
  undo_step_keeping_marquee("Convert loops to regions", function()
    local new_selection = core.selected_items()
    local changed = false
    for _, item in ipairs(unlocked_selected_items()) do
      local take = r.GetActiveTake(item)
      if loop_state(item) and take then
        changed = true
        split_into_passes(item, take, new_selection)
      end
    end
    if changed then
      select_only_items(new_selection)
    else
      core.show_hint("Select a region that is looped with the key L")
    end
    return changed
  end)
end
