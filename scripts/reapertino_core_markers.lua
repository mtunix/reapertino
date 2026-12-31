-- Markers: project markers, and REAPER's project regions as Logic's arrangement markers.
-- Part of reapertino_core.lua.
--
-- As in Logic, a marker lasts until the next one: the marker "at" a place is the last one before
-- it.
local L, core = ...
local r = reaper

local undo_step, suppress_undo_step, show_hint =
  core.undo_step, core.suppress_undo_step, core.show_hint
local playhead, nearest_bar_line = core.playhead, core.nearest_bar_line
local time_to_quarters = core.time_to_quarters

local ACTION_EDIT_MARKER_NEAR_CURSOR = 40614
local COLOUR_IS_SET = 0x1000000 -- REAPER's flag in a colour value

-- ---------------- Markers as sections ----------------

-- all markers and project regions as {from, to}, sorted; a marker lasts until the next one or the
-- project end
local function read_sections()
  local sections = {}
  local _, marker_count, region_count = r.CountProjectMarkers(0)
  for i = 0, marker_count + region_count - 1 do
    local _, is_region, from, to = r.EnumProjectMarkers3(0, i)
    sections[#sections + 1] = { from = from, to = is_region and to or nil }
  end
  table.sort(sections, function(a, b)
    return a.from < b.from
  end)

  local function end_of_marker(index)
    local from = sections[index].from
    for next_index = index + 1, #sections do
      if sections[next_index].from > from + 1e-6 then
        return sections[next_index].from
      end
    end
    local project_end = math.max(r.GetProjectLength(0), from)
    if project_end <= from + 1e-6 then
      return core.bar_start(core.bar_at(from) + 1)
    end
    return project_end
  end
  for index, section in ipairs(sections) do
    if not section.to then
      section.to = end_of_marker(index)
    end
  end
  return sections
end

-- the section at this time (0), the next one (1) or the previous one (-1), or nil
local function find_section(sections, time, direction)
  local found
  for _, section in ipairs(sections) do
    if direction > 0 then
      if section.from > time + 1e-6 then
        return section
      end
    elseif direction < 0 then
      if section.from < time - 1e-6 then
        found = section
      end
    elseif section.from <= time + 1e-6 and time < section.to then
      found = section
    end
  end
  return found
end

-- Sets the locators by a marker. direction: 0 at the playhead, 1 next, -1 previous.
-- move_playhead: to its start, too. cycle_on: also switches the cycle on
function L.marker_locators(direction, move_playhead, cycle_on)
  core.without_undo_step(function()
    local section = find_section(read_sections(), playhead(), direction)
    if not section then
      return false
    end
    core.set_locators(section.from, section.to)
    if move_playhead then
      r.SetEditCurPos2(0, section.from, true, true)
    end
    if cycle_on then
      core.unswap_locators()
      r.GetSetRepeatEx(0, 1)
    end
  end)
end

-- ---------------- Creating ----------------

-- one marker on a beat is enough
local function create_marker(time)
  for i = 0, r.CountProjectMarkers(0) - 1 do
    local _, is_region, from = r.EnumProjectMarkers2(0, i)
    if not is_region and math.abs(time_to_quarters(from) - time_to_quarters(time)) < 0.5 then
      show_hint("There is already a marker here")
      return
    end
  end
  undo_step("Create marker", function()
    r.AddProjectMarker2(0, false, time, 0, "", -1, 0)
  end)
end

function L.marker_rounded()
  create_marker(nearest_bar_line(playhead()))
end

-- one arrangement marker as long as the marquee, or one for every selected region, with its name
-- and colour
function L.marker_selection()
  local exists, new = {}, {}
  local function key(from, to)
    return string.format("%.4f %.4f", from, to)
  end
  for i = 0, r.CountProjectMarkers(0) - 1 do
    local _, is_region, from, to = r.EnumProjectMarkers2(0, i)
    if is_region then
      exists[key(from, to)] = true
    end
  end
  local function add(from, to, name, colour)
    if not exists[key(from, to)] then
      exists[key(from, to)] = true
      new[#new + 1] = { from = from, to = to, name = name, colour = colour }
    end
  end

  local marquee_start, marquee_end = core.marquee_range()
  if marquee_start then
    add(marquee_start, marquee_end, "", 0)
  else
    for _, item in ipairs(core.selected_items()) do
      local take = r.GetActiveTake(item)
      local colour = r.GetDisplayedMediaItemColor(item)
      if colour ~= 0 then
        colour = colour | COLOUR_IS_SET
      end
      add(core.item_start(item), core.item_end(item), take and r.GetTakeName(take) or "", colour)
    end
  end
  if #new == 0 then
    if not marquee_start and r.CountSelectedMediaItems(0) == 0 then
      show_hint("Select regions or a marquee first")
    end
    return
  end
  undo_step("Create marker for selection", function()
    for _, marker in ipairs(new) do
      r.AddProjectMarker2(0, true, marker.from, marker.to, marker.name, -1, marker.colour)
    end
  end)
end

-- ---------------- The marker at the mouse or the playhead ----------------

-- the marker that this place belongs to: its start and its index (not its number, that one may
-- occur twice)
local function marker_at(time)
  local view_start, view_end = r.GetSet_ArrangeView2(0, false, 0, 0, 0, 0)
  -- a click may be a little to the left of the line
  local tolerance = (view_end - view_start) / 400
  local marker_start, index
  for i = 0, r.CountProjectMarkers(0) - 1 do
    local _, is_region, from = r.EnumProjectMarkers2(0, i)
    if not is_region and from <= time + tolerance then
      marker_start, index = from, i
    end
  end
  return marker_start, index
end

-- For the right-click menu of the ruler, at the place of the click. at_playhead: there instead.
-- what: "new", "delete" or "rename"
function L.marker_here(what, at_playhead)
  local time = not at_playhead and core.place_of_menu() or playhead()
  if what == "new" then
    create_marker(nearest_bar_line(time))
    return
  end
  local marker_start, index = marker_at(time)
  if not marker_start then
    show_hint("There is no marker here")
    return
  end
  if what == "delete" then
    undo_step("Delete marker", function()
      return r.DeleteProjectMarkerByIndex(0, index)
    end)
    return
  end
  local cursor = r.GetCursorPosition()
  r.SetEditCurPos2(0, marker_start, false, false)
  core.run_action(ACTION_EDIT_MARKER_NEAR_CURSOR)
  r.SetEditCurPos2(0, cursor, false, false)
end

-- Option-click a marker: the playhead goes there. Up to 6 pixels to the left of its line count, too
function L.marker_click()
  suppress_undo_step()
  local time, pixel = core.time_at_mouse()
  local nearest
  for i = 0, r.CountProjectMarkers(0) - 1 do
    local _, _, from = r.EnumProjectMarkers2(0, i)
    if from <= time + 6 * pixel then
      nearest = math.max(nearest or from, from)
    end
  end
  if nearest then
    r.SetEditCurPos2(0, nearest, false, true)
  end
end

-- asks for the number
function L.goto_marker()
  suppress_undo_step()
  local ok, answer = r.GetUserInputs("Go to marker", 1, "Marker number:", "")
  local wanted = ok and tonumber(answer)
  if not wanted then
    return
  end
  for i = 0, r.CountProjectMarkers(0) - 1 do
    local _, is_region, from, _, _, number = r.EnumProjectMarkers2(0, i)
    if not is_region and number == wanted then
      r.SetEditCurPos2(0, from, true, true)
      return
    end
  end
  show_hint("There is no marker " .. answer)
end
