-- Views of the arrange window: zoom, scrolling, REAPER's window sets.
-- Part of reapertino_core.lua.
local L, core = ...
local r = reaper

local SAVED = core.SAVED
local run_action, without_undo_step = core.run_action, core.without_undo_step
local all_tracks, selected_tracks, track_can_be_seen =
  core.all_tracks, core.selected_tracks, core.track_can_be_seen
local marquee_range, items_range, selected_items =
  core.marquee_range, core.items_range, core.selected_items

local ACTION_SCROLL_VIEW_UP = 40138
local ACTION_SCROLL_VIEW_DOWN = 40139
local ACTION_LOAD_WINDOW_SET_1 = 40454 -- the sets 2 to 10 follow
local ACTION_SAVE_WINDOW_SET_1 = 40474
local ACTION_SCROLL_TO_SELECTED_TRACKS = 40913
local MIDI_ACTION_ZOOM_TO_CONTENT = 40466
local MIDI_ACTION_ZOOM_TO_SELECTED = 40725

local SCROLL_BAR_HEIGHT = 18 -- pixels, inside the arrange window
local SCROLL_STEP = 8 -- pixels that CSurf_OnScroll moves the tracks at once
local LOWEST_TRACK = 24 -- pixels

-- ---------------- Helpers ----------------

local function view_range()
  return r.GetSet_ArrangeView2(0, false, 0, 0, 0, 0)
end

local function set_view_range(from, to)
  r.GetSet_ArrangeView2(0, true, 0, 0, from, to)
end

-- in pixels; nil without SWS
local function arrange_height()
  if not r.BR_Win32_FindWindowEx then
    return nil
  end
  local main_window = r.BR_Win32_HwndToString(r.GetMainHwnd())
  local arrange =
    r.BR_Win32_FindWindowEx(main_window, "0", "REAPERTrackListWindow", "", true, false)
  if not arrange then
    return nil
  end
  local ok, _, top, _, bottom = r.BR_Win32_GetWindowRect(arrange)
  if not ok then
    return nil
  end
  return math.abs(bottom - top) - SCROLL_BAR_HEIGHT
end

-- scrolls until the track is at this height (pixels from the top). REAPER scrolls in steps
local function scroll_track_to(track, height)
  core.suppress_undo_step()
  for _ = 1, 6 do
    local distance = r.GetMediaTrackInfo_Value(track, "I_TCPY") - height
    local steps = math.floor(math.abs(distance) / SCROLL_STEP + 0.5)
    if steps == 0 then
      return
    end
    r.CSurf_OnScroll(0, distance < 0 and -steps or steps)
  end
end

-- ---------------- Zoom to the selection and back (Z) ----------------

-- The first press zooms to the marquee or the selected regions, else to everything; the next one
-- returns to the view before. REAPER's own "toggle zoom to selected items" makes an undo step and
-- loses the old heights when the selection changes in between.
--
-- What the first press leaves behind lasts for this session:
--   "zoom"    <project> <zoomed view from, to> <old view from, to> <old place of the first track>
--             <old track heights>
--   "zoomed"  the track heights that the zoom has set
-- Track heights are written as "guid=height,guid=height,...".

local function height_of(track)
  return math.floor(r.GetMediaTrackInfo_Value(track, "I_HEIGHTOVERRIDE"))
end

-- replace: {[track] = height} counts instead of the present height
local function heights_as_text(replace)
  local parts = {}
  for _, track in ipairs(all_tracks()) do
    parts[#parts + 1] = r.GetTrackGUID(track) .. "=" .. (replace[track] or height_of(track))
  end
  return table.concat(parts, ",")
end

-- the height of this track in such a text, or nil
local function height_in_text(text, track)
  local guid = r.GetTrackGUID(track)
  local place = text:find(guid .. "=", 1, true)
  return place and tonumber(text:match("^%-?%d+", place + #guid + 1))
end

-- what the last zoom has left behind, or nil: there is none in this project
local function read_last_zoom(project)
  local zoomed_in, from, to, old_from, old_to, old_top, old_heights = r.GetExtState(SAVED, "zoom")
    :match("^(%S+) (%S+) (%S+) (%S+) (%S+) (%S+) (%S*)$")
  if zoomed_in ~= project then
    return nil
  end
  return {
    from = tonumber(from),
    to = tonumber(to),
    old_from = tonumber(old_from),
    old_to = tonumber(old_to),
    old_top = tonumber(old_top),
    old_heights = old_heights,
  }
end

-- the tracks that still have the height of the last zoom, with their height before it: {[track] =
-- height}
local function heights_before_zoom(last_zoom)
  local before = {}
  if not last_zoom then
    return before
  end
  local zoomed_heights = r.GetExtState(SAVED, "zoomed")
  for _, track in ipairs(all_tracks()) do
    local height = height_of(track)
    local old_height = height_in_text(last_zoom.old_heights, track)
    if old_height and old_height ~= height and height_in_text(zoomed_heights, track) == height then
      before[track] = old_height
    end
  end
  return before
end

-- still the same zoom, scrolled perhaps?
local function is_still_zoomed(last_zoom, before)
  if not last_zoom then
    return false
  end
  local view_from, view_to = view_range()
  local width = view_to - view_from
  local tolerance = width * 0.02
  local same_width = math.abs(width - (last_zoom.to - last_zoom.from)) < tolerance
  local same_place = math.abs(view_from - last_zoom.from) < tolerance
  return same_width and (same_place or next(before) ~= nil)
end

local function zoom_back(last_zoom)
  without_undo_step(function()
    for _, track in ipairs(all_tracks()) do
      local height = height_in_text(last_zoom.old_heights, track)
      if height then
        r.SetMediaTrackInfo_Value(track, "I_HEIGHTOVERRIDE", height)
      end
    end
    r.TrackList_AdjustWindows(false)
  end)
  local first_track = r.GetTrack(0, 0)
  if first_track then
    scroll_track_to(first_track, last_zoom.old_top)
  end
  set_view_range(last_zoom.old_from, last_zoom.old_to)
  r.SetExtState(SAVED, "zoom", "", false)
  r.SetExtState(SAVED, "zoomed", "", false)
end

-- the tracks of the marquee, else those of the items, as a set. A closed stack stands for its
-- tracks
local function tracks_of_selection(items)
  local wanted = {}
  local function add(track)
    wanted[track] = true
    local stack = r.GetParentTrack(track)
    while stack do
      if r.GetMediaTrackInfo_Value(stack, "I_FOLDERCOMPACT") == 2 then
        wanted[stack] = true
      end
      stack = r.GetParentTrack(stack)
    end
  end
  for _, areas in ipairs(core.read_marquee() or {}) do
    add(areas.track)
  end
  if not next(wanted) then
    for _, item in ipairs(items) do
      add(r.GetMediaItem_Track(item))
    end
  end
  return wanted
end

-- all tracks that can be seen from the first to the last wanted one; all when none is wanted
local function tracks_to_show(wanted)
  local seen, first, last = {}, nil, nil
  for _, track in ipairs(all_tracks()) do
    if track_can_be_seen(track) then
      seen[#seen + 1] = track
      if wanted[track] or not next(wanted) then
        first = first or #seen
        last = #seen
      end
    end
  end
  if not first then
    return {}
  end
  return table.move(seen, first, last, 1, {})
end

-- the tracks of the selection fill the window. Returns the first of them, or nil when nothing was
-- done
local function zoom_track_heights(items)
  local first
  without_undo_step(function()
    local window_height = arrange_height()
    if not window_height then
      return
    end
    local tracks = tracks_to_show(tracks_of_selection(items))
    if #tracks == 0 then
      return
    end
    -- automation lanes keep their height
    local lanes = 0
    for _, track in ipairs(tracks) do
      lanes = lanes
        + r.GetMediaTrackInfo_Value(track, "I_WNDH")
        - r.GetMediaTrackInfo_Value(track, "I_TCPH")
    end
    local height = math.max(LOWEST_TRACK, math.floor((window_height - lanes) / #tracks))
    for _, track in ipairs(tracks) do
      r.SetMediaTrackInfo_Value(track, "I_HEIGHTOVERRIDE", height)
    end
    r.TrackList_AdjustWindows(false)
    first = tracks[1]
  end)
  return first
end

-- in the piano roll: to the selected notes, the next press to all
local function toggle_piano_roll_zoom(take, editor)
  local any_selected = false
  for _, note in ipairs(core.read_notes(take)) do
    any_selected = any_selected or note.selected
  end
  local zoom = "all"
  if any_selected and r.GetExtState(SAVED, "midizoom") ~= "sel" then
    zoom = "sel"
  end
  r.SetExtState(SAVED, "midizoom", zoom, false)
  if zoom == "sel" then
    r.MIDIEditor_OnCommand(editor, MIDI_ACTION_ZOOM_TO_SELECTED)
  else
    r.MIDIEditor_OnCommand(editor, MIDI_ACTION_ZOOM_TO_CONTENT)
  end
end

function L.toggle_zoom(section)
  local take, editor = core.midi_take(section)
  if take then
    toggle_piano_roll_zoom(take, editor)
    return
  end
  local project = tostring(r.EnumProjects(-1)):gsub("%s", "")
  local last_zoom = read_last_zoom(project)
  local before = heights_before_zoom(last_zoom)
  if is_still_zoomed(last_zoom, before) then
    zoom_back(last_zoom)
    return
  end

  local items = selected_items()
  local from, to = marquee_range()
  if not from then
    from, to = items_range(items)
  end
  if not from then
    from, to = 0, r.GetProjectLength(0)
  end
  if to <= from then
    return
  end
  local old_from, old_to = view_range()
  local old_heights = heights_as_text(before)
  local first_track = r.GetTrack(0, 0)
  local old_top = first_track and math.floor(r.GetMediaTrackInfo_Value(first_track, "I_TCPY")) or 0

  local top_track = zoom_track_heights(items)
  if top_track then
    scroll_track_to(top_track, 0)
  end
  local margin = (to - from) * 0.03
  set_view_range(math.max(0, from - margin), to + margin)

  -- read back: REAPER may have set a slightly different range
  local new_from, new_to = view_range()
  local text = string.format(
    "%s %.6f %.6f %.6f %.6f %d %s",
    project,
    new_from,
    new_to,
    old_from,
    old_to,
    old_top,
    old_heights
  )
  r.SetExtState(SAVED, "zoom", text, false)
  r.SetExtState(SAVED, "zoomed", heights_as_text({}), false)
end

-- ---------------- Scrolling ----------------

-- a whole window further: sideways without changing the zoom, up and down over the tracks. dx, dy:
-- -1, 0 or 1
function L.page(dx, dy)
  if dx ~= 0 then
    local from, to = view_range()
    local distance = math.max(-from, (to - from) * dx)
    set_view_range(from + distance, to + distance)
    return
  end
  local height = arrange_height()
  if height then
    -- two steps less, so that something of the old view stays
    r.CSurf_OnScroll(0, math.max(1, math.floor(height / SCROLL_STEP) - 2) * dy)
  else
    run_action(dy > 0 and ACTION_SCROLL_VIEW_DOWN or ACTION_SCROLL_VIEW_UP)
  end
end

-- scrolls sideways when this range is not all in the window: to its middle, or to its start when it
-- is too long
local function scroll_to_range(from, to)
  local view_from, view_to = view_range()
  if from >= view_from and to <= view_to then
    return
  end
  local width = view_to - view_from
  local new_from = from - width * 0.05
  if to - from < width then
    new_from = (from + to - view_to + view_from) / 2
  end
  new_from = math.max(0, new_from)
  set_view_range(new_from, new_from + view_to - view_from)
end

-- shows the marquee, the selected regions, or without any the selected tracks. The zoom stays
function L.scroll_to_selection()
  local items = selected_items()
  local from, to = marquee_range()
  if not from then
    from, to = items_range(items)
  end
  local track
  if from then
    scroll_to_range(from, to)
    local marquee = core.read_marquee()
    track = marquee and marquee[1].track or r.GetMediaItem_Track(items[1])
  end
  without_undo_step(function()
    if not track then
      run_action(ACTION_SCROLL_TO_SELECTED_TRACKS)
      return
    end
    -- the action knows only selected tracks
    local selection = selected_tracks()
    r.SetOnlyTrackSelected(track)
    run_action(ACTION_SCROLL_TO_SELECTED_TRACKS)
    r.SetTrackSelected(track, false)
    for _, selected in ipairs(selection) do
      r.SetTrackSelected(selected, true)
    end
  end)
end

-- ---------------- Saved zooms and window sets ----------------

-- number: 1 to 3. Only the zoom (time and track height), kept in the project. The track height
-- needs SWS, -1: unknown
function L.zoom_save(number)
  local track_height = -1
  if r.APIExists("SNM_GetIntConfigVar") then
    track_height = r.SNM_GetIntConfigVar("vzoom2", -1)
  end
  r.SetProjExtState(0, SAVED, "zoom" .. number, r.GetHZoomLevel() .. " " .. track_height)
  r.MarkProjectDirty(0)
end

function L.zoom_recall(number)
  local _, text = r.GetProjExtState(0, SAVED, "zoom" .. number)
  local pixels_per_second, track_height = text:match("^(%S+) (%S+)$")
  if not pixels_per_second then
    return
  end
  r.adjustZoom(tonumber(pixels_per_second), 1, true, -1)
  track_height = tonumber(track_height)
  if track_height >= 0 and r.APIExists("SNM_SetIntConfigVar") then
    r.SNM_SetIntConfigVar("vzoom2", math.floor(track_height))
    r.TrackList_AdjustWindows(false)
  end
end

-- 1-9: REAPER's window sets. A number without a set yet stores the current layout (REAPER asks for
-- a name). The preference "auto-save when switching screensets" (set by the installer) keeps the
-- layout you leave, as Logic does
function L.screenset(number)
  local file = io.open(r.GetResourcePath() .. "/reaper-screensets.ini")
  local text = ""
  if file then
    text = file:read("a") or ""
    file:close()
  end
  -- the first set that you store writes all ten, the others empty: their mask is 0
  local section = text:find("[sset" .. number - 1 .. "]", 1, true)
  local mask = section and text:match("\nmask=(%-?%d+)", section) or "0"
  local first = mask ~= "0" and ACTION_LOAD_WINDOW_SET_1 or ACTION_SAVE_WINDOW_SET_1
  run_action(first + number - 1)
end

-- ---------------- Waveforms ----------------

-- Waveform zoom on and off. On it takes the last height that was not normal
function L.waveform_zoom()
  r.defer(function() end)
  local NORMAL = 1.01 -- up to here it counts as normal, 1
  local _, setting = r.get_config_var_string("projpeaksgain")
  local height = tonumber(setting) or 1
  local new_height = 1
  if height > NORMAL then
    r.SetExtState(SAVED, "waveform_zoom", tostring(height), true)
  else
    new_height = tonumber(r.GetExtState(SAVED, "waveform_zoom")) or 3
    if new_height <= NORMAL then
      new_height = 3
    end
  end
  if r.SNM_SetDoubleConfigVar then
    r.SNM_SetDoubleConfigVar("projpeaksgain", new_height)
    r.UpdateArrange()
  end
end
